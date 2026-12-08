"""Design operations: atomic, non-mutating, validated, undoable."""

from typing import Any

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from pydantic import TypeAdapter

from app.engines.geometry import Operation, OperationPolicy, OperationResult, apply_operations
from app.engines.geometry.operations import OperationStatus
from app.schemas.design.models import DesignDocument
from tests.geometry.builders import Raw, clone, find, floor_of, grid_house, rect

OPS = TypeAdapter(list[Operation])


def run(doc: DesignDocument, ops: list[dict[str, Any]], **kw: Any) -> OperationResult:
    return apply_operations(doc, OPS.validate_python(ops), **kw)


@pytest.fixture
def doc() -> DesignDocument:
    return DesignDocument.model_validate(grid_house())


def snapshot(doc: DesignDocument) -> Raw:
    return doc.model_dump(mode="json", by_alias=True)


def undo(result: OperationResult) -> OperationResult:
    after = DesignDocument.model_validate(result.document)
    return apply_operations(after, list(result.inverse))


NEW_ROOM = {
    "id": "study-n",
    "name": "Study",
    "type": "study",
    "boundary": rect(1615, 13615, 5615, 15615),
}


# --- integrity ------------------------------------------------------------------------------


def test_applied_change_leaves_input_untouched_and_undoes_exactly(doc: DesignDocument) -> None:
    before = snapshot(doc)
    result = run(doc, [{"op": "moveRoom", "roomId": "L0-r0-0", "dxMm": 100, "dyMm": 0}])
    assert result.status is OperationStatus.APPLIED and result.applied
    assert snapshot(doc) == before  # the input object was not mutated
    assert find(result.document, "L0-r0-0")["boundary"][0] == {"x": 1715.0, "y": 3115.0}
    assert result.affected_element_ids == ["L0-r0-0"]
    DesignDocument.model_validate(result.document)  # the result is a valid canonical document
    assert result.analysis is not None
    assert undo(result).document == before


@pytest.mark.parametrize(
    ("ops", "code", "index"),
    [
        (
            [
                {"op": "moveRoom", "roomId": "L0-r0-0", "dxMm": 10, "dyMm": 0},
                {"op": "removeWall", "wallId": "nope"},
            ],
            "not_found",
            1,
        ),
        (
            [
                {
                    "op": "addWall",
                    "floorId": "floor-L0",
                    "wall": {
                        "id": "L0-v1",
                        "start": {"x": 0, "y": 0},
                        "end": {"x": 1, "y": 1},
                        "thicknessMm": 100,
                        "kind": "interior",
                    },
                }
            ],
            "duplicate_id",
            0,
        ),
        (
            [{"op": "modifyDimensions", "elementId": "L0-ext-s", "values": {"thicknessMm": 0}}],
            "invalid_result",
            None,
        ),
        (
            [{"op": "modifyDimensions", "elementId": "L0-ext-s", "values": {"kind": 1}}],
            "invalid_input",
            0,
        ),
        (
            [
                {
                    "op": "addOpening",
                    "opening": {
                        "id": "o9",
                        "wallId": "L0-ext-n",
                        "kind": "window",
                        "offsetMm": 7000,
                        "widthMm": 1200,
                        "heightMm": 1000,
                    },
                }
            ],
            "opening_beyond_wall",
            0,
        ),
        (
            [{"op": "moveOpening", "openingId": "L0-d-v1", "offsetMm": 0, "wallId": "L1-v1"}],
            "not_found",
            0,
        ),
        (
            [
                {
                    "op": "resizeRoom",
                    "roomId": "L0-r0-0",
                    "widthMm": 100,
                    "boundary": rect(0, 0, 10, 10),
                }
            ],
            "invalid_input",
            0,
        ),
        ([{"op": "removeRoom", "roomId": "L9"}], "not_found", 0),
    ],
)
def test_failed_operations_preserve_the_original(
    doc: DesignDocument, ops: list[dict[str, Any]], code: str, index: int | None
) -> None:
    before = snapshot(doc)
    result = run(doc, ops)
    assert result.status is OperationStatus.INVALID and not result.applied
    assert result.error is not None and (result.error.code, result.error.operation_index) == (
        code,
        index,
    )
    assert result.document == before and snapshot(doc) == before
    assert result.changes == [] and result.inverse == [] and result.analysis is None


def test_policy_rejects_new_errors_but_returns_the_analysis(doc: DesignDocument) -> None:
    before = snapshot(doc)
    into_setback = [{"op": "moveRoom", "roomId": "L0-r0-0", "dxMm": 0, "dyMm": -1000}]
    rejected = run(doc, into_setback, policy=OperationPolicy.REJECT_NEW_ERRORS)
    assert rejected.status is OperationStatus.REJECTED and not rejected.applied
    assert rejected.document == before
    assert rejected.error is not None and rejected.error.code == "introduces_errors"
    assert "room.outside_buildable" in {d["ruleId"] for d in rejected.error.details}
    assert rejected.analysis is not None and rejected.introduced_issue_ids
    allowed = run(doc, into_setback)  # the editor's default lets the user fix it later
    assert allowed.applied and set(allowed.introduced_issue_ids) == set(
        rejected.introduced_issue_ids
    )


def test_reject_policy_allows_changes_that_add_no_errors(doc: DesignDocument) -> None:
    ok = run(
        doc,
        [{"op": "moveOpening", "openingId": "L0-d-v1", "offsetMm": 1500}],
        policy=OperationPolicy.REJECT_NEW_ERRORS,
    )
    assert ok.applied and ok.introduced_issue_ids == []


def test_operations_are_deterministic(doc: DesignDocument) -> None:
    ops = [{"op": "addRoom", "floorId": "floor-L0", "room": NEW_ROOM, "createWalls": True}]
    assert run(doc, ops).model_dump_json() == run(doc, ops).model_dump_json()


# --- individual operations ------------------------------------------------------------------


def test_add_room_with_walls_then_remove_with_walls_round_trips(doc: DesignDocument) -> None:
    added = run(
        doc, [{"op": "addRoom", "floorId": "floor-L0", "room": NEW_ROOM, "createWalls": True}]
    )
    assert added.applied
    walls = [c for c in added.changes if c.collection == "walls"]
    # The bottom edge already has ext-n; the other three sides get exterior walls.
    assert [c.after["kind"] for c in walls if c.after] == ["exterior"] * 3
    assert {c.id for c in walls} == {"study-n-w-1", "study-n-w-2", "study-n-w-3"}
    removed = run(
        DesignDocument.model_validate(added.document),
        [{"op": "removeRoom", "roomId": "study-n", "removeWalls": True}],
    )
    assert removed.document == snapshot(doc)


def test_move_room_with_its_walls_and_furniture() -> None:
    raw = grid_house()
    floor_of(raw)["rooms"].append(NEW_ROOM)
    floor_of(raw)["furniture"] = [
        {
            "id": "desk",
            "catalogId": "desk",
            "center": {"x": 3000, "y": 14500},
            "widthMm": 1200,
            "depthMm": 600,
            "roomId": "study-n",
        }
    ]
    base = run(
        DesignDocument.model_validate(raw),
        [
            {
                "op": "addRoom",
                "floorId": "floor-L0",
                "room": {**NEW_ROOM, "id": "tmp", "boundary": rect(5615, 13615, 9115, 15615)},
                "createWalls": True,
            }
        ],
    )
    doc = DesignDocument.model_validate(base.document)
    created = {c.id: c.after for c in base.changes if c.collection == "walls" and c.after}
    shared = {wid for wid, w in created.items() if w["start"]["x"] == w["end"]["x"] == 5615}
    assert created[next(iter(shared))]["kind"] == "interior"  # it borders the study
    moved = run(
        doc, [{"op": "moveRoom", "roomId": "tmp", "dxMm": 0, "dyMm": 100, "moveWalls": True}]
    )
    assert moved.applied and find(moved.document, "tmp")["boundary"][0]["y"] == 13715
    # Only walls bounding nothing but this room move; the shared ones stay.
    assert {c.id for c in moved.changes if c.collection == "walls"} == set(created) - shared
    assert find(moved.document, "L0-ext-n") == find(base.document, "L0-ext-n")
    moved_desk = run(doc, [{"op": "moveRoom", "roomId": "study-n", "dxMm": 50, "dyMm": 0}])
    assert find(moved_desk.document, "desk")["center"] == {"x": 3050.0, "y": 14500.0}


def test_resize_rectangle_by_anchor_and_reject_non_rectangles(doc: DesignDocument) -> None:
    result = run(doc, [{"op": "resizeRoom", "roomId": "L0-r0-0", "widthMm": 3000, "anchor": "e"}])
    xs = sorted({p["x"] for p in find(result.document, "L0-r0-0")["boundary"]})
    assert xs == [2615, 5615]  # the east side stayed put
    l_shape = [
        {"x": x, "y": y}
        for x, y in [
            (1615, 13615),
            (5615, 13615),
            (5615, 14615),
            (3615, 14615),
            (3615, 15615),
            (1615, 15615),
        ]
    ]
    raw = grid_house()
    floor_of(raw)["rooms"].append({**NEW_ROOM, "boundary": l_shape})
    bad = run(
        DesignDocument.model_validate(raw),
        [{"op": "resizeRoom", "roomId": "study-n", "widthMm": 1000}],
    )
    assert bad.error is not None and bad.error.code == "not_rectangular"


def test_resize_with_wall_sync_keeps_openings_on_the_new_walls(doc: DesignDocument) -> None:
    added = run(
        doc,
        [
            {"op": "addRoom", "floorId": "floor-L0", "room": NEW_ROOM, "createWalls": True},
            {
                "op": "addOpening",
                "opening": {
                    "id": "win-s",
                    "wallId": "study-n-w-2",
                    "kind": "window",
                    "offsetMm": 1000,
                    "widthMm": 1200,
                    "heightMm": 1200,
                    "sillHeightMm": 900,
                },
            },
        ],
    )
    assert added.applied
    resized = run(
        DesignDocument.model_validate(added.document),
        [{"op": "resizeRoom", "roomId": "study-n", "depthMm": 2500, "syncWalls": True}],
    )
    assert resized.applied, resized.error
    window = find(resized.document, "win-s")
    host = find(resized.document, window["wallId"])
    assert host["start"]["y"] == host["end"]["y"] == 16115  # the moved top wall
    assert undo(resized).document == added.document


def test_modify_dimensions_of_floor_changes_derived_elevations(doc: DesignDocument) -> None:
    result = run(
        doc, [{"op": "modifyDimensions", "elementId": "floor-L0", "values": {"heightMm": 3300}}]
    )
    # The stair's riser no longer divides the rise: a derived consequence, not a stored value.
    assert result.applied and result.analysis is not None
    assert next(f for f in result.analysis.floors if f.level == 1).elevation_mm == 450 + 3300
    assert "stair.riser_mismatch" in {i.rule_id for i in result.analysis.report.issues}
    bad = run(
        doc, [{"op": "modifyDimensions", "elementId": "L0-r0-0", "values": {"thicknessMm": 100}}]
    )
    assert bad.error is not None and "cannot be changed on rooms" in bad.error.message


# --- malformed undo data cannot crash the engine ------------------------------------------


def test_opening_whose_wall_was_removed_earlier_in_the_batch(doc: DesignDocument) -> None:
    wall = find(snapshot(doc), "L0-ext-n")
    ops = [
        {
            "op": "applyChanges",
            "changes": [
                {
                    "action": "remove",
                    "collection": "walls",
                    "floorId": "floor-L0",
                    "id": "L0-ext-n",
                    "index": 2,
                    "before": wall,
                }
            ],
        },
        {"op": "modifyDimensions", "elementId": "L0-win-n0", "values": {"widthMm": 900}},
    ]
    result = run(doc, ops)
    assert result.error is not None and (result.error.code, result.error.operation_index) == (
        "not_found",
        1,
    )


def test_malformed_floor_data_in_apply_changes_is_refused(doc: DesignDocument) -> None:
    floor = snapshot(doc)["building"]["floors"][0]
    broken = {**floor, "furniture": ["not an object"]}
    ops = [
        {
            "op": "applyChanges",
            "changes": [
                {
                    "action": "update",
                    "collection": "floors",
                    "floorId": None,
                    "id": "floor-L0",
                    "index": 0,
                    "after": broken,
                }
            ],
        },
        {"op": "removeRoom", "roomId": "L0-r0-0"},
    ]
    result = run(doc, ops)
    assert result.status is OperationStatus.INVALID and result.document == snapshot(doc)


# --- property: any batch either applies validly and undoes exactly, or changes nothing -----

_BASE = grid_house()
_ROOMS = [r["id"] for f in _BASE["building"]["floors"] for r in f["rooms"]] + ["ghost"]
_WALLS = [w["id"] for f in _BASE["building"]["floors"] for w in f["walls"]] + ["ghost-w"]
_OPENINGS = [o["id"] for f in _BASE["building"]["floors"] for o in f["openings"]] + ["ghost-o"]
_FLOORS = [f["id"] for f in _BASE["building"]["floors"]]


@st.composite
def _op(draw: st.DrawFn) -> dict[str, Any]:
    """One operation of any kind, often referring to missing or unsuitable elements."""

    def mm() -> float:
        return float(draw(st.integers(-3000, 3000)))

    def size() -> float:
        return float(draw(st.integers(1, 9000)))

    def corner() -> tuple[int, int]:
        return draw(st.integers(0, 12000)), draw(st.integers(0, 18000))

    room, wall, opening = (draw(st.sampled_from(ids)) for ids in (_ROOMS, _WALLS, _OPENINGS))
    kind = draw(st.integers(0, 9))
    if kind == 0:
        return {
            "op": "moveRoom",
            "roomId": room,
            "dxMm": mm(),
            "dyMm": mm(),
            "moveWalls": draw(st.booleans()),
        }
    if kind == 1:
        anchor = draw(st.sampled_from(["sw", "center", "ne", "n"]))
        return {
            "op": "resizeRoom",
            "roomId": room,
            "widthMm": size(),
            "depthMm": size(),
            "anchor": anchor,
            "syncWalls": draw(st.booleans()),
        }
    if kind == 2:
        return {"op": "removeRoom", "roomId": room, "removeWalls": draw(st.booleans())}
    if kind == 3:
        (ax, ay), (bx, by) = corner(), corner()
        boundary = rect(min(ax, bx), min(ay, by), max(ax, bx) + 1, max(ay, by) + 1)
        return {
            "op": "addRoom",
            "floorId": draw(st.sampled_from([*_FLOORS, "nope"])),
            "createWalls": draw(st.booleans()),
            "room": {"id": "fz-room", "name": "Fz", "type": "store", "boundary": boundary},
        }
    if kind == 4:
        (ax, ay), (bx, by) = corner(), corner()
        return {
            "op": "addWall",
            "floorId": draw(st.sampled_from(_FLOORS)),
            "wall": {
                "id": "fz-wall",
                "start": {"x": ax, "y": ay},
                "end": {"x": bx, "y": by + 1},
                "thicknessMm": 115,
                "kind": "interior",
            },
        }
    if kind == 5:
        return {"op": "removeWall", "wallId": wall}
    if kind == 6:
        target = draw(st.sampled_from([None, *_WALLS]))
        return {
            "op": "moveOpening",
            "openingId": opening,
            "offsetMm": float(corner()[0]),
            "wallId": target,
        }
    if kind == 7:
        return {"op": "removeOpening", "openingId": opening}
    if kind == 8:
        return {
            "op": "addOpening",
            "opening": {
                "id": "fz-open",
                "wallId": wall,
                "kind": "door",
                "offsetMm": float(corner()[0]),
                "widthMm": 900,
                "heightMm": 2100,
            },
        }
    element = draw(st.sampled_from([*_WALLS, *_OPENINGS, *_FLOORS]))
    field = draw(st.sampled_from(["thicknessMm", "widthMm", "heightMm", "offsetMm"]))
    return {
        "op": "modifyDimensions",
        "elementId": element,
        "values": {field: float(draw(st.integers(-100, 6000)))},
    }


@settings(max_examples=120, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(st.lists(_op(), min_size=1, max_size=4), st.sampled_from(list(OperationPolicy)))
def test_any_operation_batch_is_atomic_and_reversible(
    ops: list[dict[str, Any]], policy: OperationPolicy
) -> None:
    doc = DesignDocument.model_validate(clone(_BASE))
    before = snapshot(doc)
    result = run(doc, ops, policy=policy)  # must never raise
    assert snapshot(doc) == before  # input never mutated
    if not result.applied:
        assert result.document == before and result.changes == [] and result.inverse == []
        assert result.error is not None
        return
    after = DesignDocument.model_validate(result.document)  # always a valid canonical document
    if policy is OperationPolicy.REJECT_NEW_ERRORS:
        assert result.analysis is not None
        assert not any(
            i.severity == "error" and i.id in result.introduced_issue_ids
            for i in result.analysis.report.issues
        )
    if result.inverse:
        assert apply_operations(after, list(result.inverse)).document == before


# --- applyChanges: size limit, duplicate ids, replay ------------------------------------


def _room_update(doc: DesignDocument, height: float) -> dict[str, Any]:
    floor = doc.building.floors[0]
    room = floor.rooms[0].model_dump(mode="json", by_alias=True)
    return {
        "action": "update",
        "collection": "rooms",
        "floorId": floor.id,
        "id": room["id"],
        "index": 0,
        "before": room,
        "after": {**room, "ceilingHeightMm": height},
    }


def test_apply_changes_accepts_up_to_max_elements_changes(doc: DesignDocument) -> None:
    from pydantic import ValidationError

    from app.engines.geometry import MAX_ELEMENTS

    changes = [_room_update(doc, 2000 + k) for k in range(MAX_ELEMENTS)]
    result = run(doc, [{"op": "applyChanges", "changes": changes}])
    assert result.status is OperationStatus.APPLIED
    assert find(result.document, "L0-r0-0")["ceilingHeightMm"] == 2000 + MAX_ELEMENTS - 1
    with pytest.raises(ValidationError, match="at most 2000"):
        OPS.validate_python([{"op": "applyChanges", "changes": [*changes, changes[0]]}])


def test_apply_changes_with_a_duplicate_id_is_refused_by_the_schema(doc: DesignDocument) -> None:
    before = snapshot(doc)
    existing = find(before, "L0-r0-0")
    duplicate = {
        "action": "add",
        "collection": "rooms",
        "floorId": "floor-L1",
        "id": "L0-r0-0",
        "index": 0,
        "after": existing,
    }
    result = run(doc, [{"op": "applyChanges", "changes": [duplicate]}])
    assert result.status is OperationStatus.INVALID and not result.applied
    assert result.error is not None and result.error.code == "invalid_result"
    assert any("used more than once" in d["message"] for d in result.error.details)
    assert result.document == before and snapshot(doc) == before
    assert result.changes == [] and result.inverse == []


def test_failed_apply_changes_rolls_back_earlier_changes_in_the_batch(doc: DesignDocument) -> None:
    before = snapshot(doc)
    ok = _room_update(doc, 2500)
    missing = {
        "action": "remove",
        "collection": "walls",
        "floorId": "floor-L0",
        "id": "nope",
        "index": 0,
    }
    result = run(doc, [{"op": "applyChanges", "changes": [ok, missing]}])
    assert result.status is OperationStatus.INVALID and result.error is not None
    assert result.error.code == "not_found"
    assert result.document == before


def test_mixed_changes_replay_then_undo_and_redo(doc: DesignDocument) -> None:
    before = snapshot(doc)
    edit = run(
        doc,
        [
            {"op": "addRoom", "floorId": "floor-L0", "room": NEW_ROOM, "createWalls": True},
            {"op": "removeOpening", "openingId": "L0-d-v1"},
            {"op": "modifyDimensions", "elementId": "L0-ext-s", "values": {"heightMm": 2900}},
        ],
    )
    assert edit.status is OperationStatus.APPLIED
    assert {c.action.value for c in edit.changes} == {"add", "remove", "update"}
    edited = edit.document
    undone = undo(edit)
    assert undone.status is OperationStatus.APPLIED and undone.document == before
    # Redo: replaying the recorded changes on the original gives the edited design again.
    redo = apply_operations(
        doc,
        OPS.validate_python(
            [{"op": "applyChanges", "changes": [c.model_dump(by_alias=True) for c in edit.changes]}]
        ),
    )
    assert redo.status is OperationStatus.APPLIED and redo.document == edited
    assert undo(redo).document == before


# --- total recorded changes are capped so the inverse is always one valid applyChanges --


def _chair_changes(count: int) -> list[dict[str, Any]]:
    """A chair added and removed alternately on the ground floor."""
    chair = {
        "id": "chair",
        "catalogId": "chair",
        "center": {"x": 3000, "y": 5000},
        "widthMm": 450,
        "depthMm": 450,
    }
    base = {"collection": "furniture", "floorId": "floor-L0", "id": "chair", "index": 0}
    return [
        {**base, "action": "add", "after": chair} if k % 2 == 0 else {**base, "action": "remove"}
        for k in range(count)
    ]


def test_batch_recording_more_than_max_changes_is_refused_cleanly(doc: DesignDocument) -> None:
    """Reported crash: 2,000 replayed changes plus a move raised while building the inverse."""
    before = snapshot(doc)
    ops = [
        {"op": "applyChanges", "changes": _chair_changes(2000)},
        {"op": "moveRoom", "roomId": "L0-r0-0", "dxMm": 10, "dyMm": 0},
    ]
    result = run(doc, ops)  # must not raise
    assert result.status is OperationStatus.INVALID and not result.applied
    assert result.error is not None and result.error.code == "too_many_changes"
    assert "2001" in result.error.message and result.error.operation_index is None
    assert result.document == before and snapshot(doc) == before
    assert result.changes == [] and result.inverse == [] and result.analysis is None


def test_batch_recording_exactly_max_changes_applies_and_undoes(doc: DesignDocument) -> None:
    before = snapshot(doc)
    ops = [
        {"op": "applyChanges", "changes": _chair_changes(1998)},
        {"op": "moveRoom", "roomId": "L0-r0-0", "dxMm": 10, "dyMm": 0},
        {"op": "modifyDimensions", "elementId": "L0-ext-s", "values": {"heightMm": 2900}},
    ]
    result = run(doc, ops)
    assert result.status is OperationStatus.APPLIED
    assert len(result.changes) == 2000
    [inverse] = result.inverse
    assert len(inverse.changes) == 2000
    assert undo(result).document == before

"""Single-floor generation from brief to ranked designs (M3 Stage 4)."""

from __future__ import annotations

import os
import subprocess
import sys
from collections import Counter
from functools import cache
from itertools import combinations
from pathlib import Path
from typing import Any

import pytest

from app.engines.generation import normalize_requirements
from app.engines.generation.layout import engine
from app.engines.generation.layout.engine import generate_layouts
from app.engines.generation.layout.gate import check_quality
from app.engines.generation.layout.models import (
    LayoutCandidate,
    LayoutPattern,
    LayoutRequest,
    LayoutResult,
    LayoutStatus,
)
from app.engines.generation.layout.sizing import SizeReport
from app.engines.generation.scoring import Candidate, evaluate_candidate
from app.engines.geometry import analyze_design
from app.schemas.design.models import DesignDocument
from tests.generation.arrangements import GROUND, rotated_site
from tests.geometry.builders import Raw, site

SMALL: Raw = {
    "bedrooms": 2, "bathrooms": 2, "attachedBathrooms": 1, "dining": "with_living",
    "parking": {"cars": 0},
}  # fmt: skip
ONE_BED: Raw = {**SMALL, "bedrooms": 1, "bathrooms": 1}
MEDIUM: Raw = {
    "bedrooms": 3, "bathrooms": 3, "attachedBathrooms": 2, "parking": {"cars": 1},
}  # fmt: skip
NARROW = site(7000, 22000, (2000, 1000, 1500, 1000))
SNUG = site(9000, 12000, (1500, 1000, 1000, 1000))


def request(
    brief: Raw = SMALL,
    plot: Raw | None = None,
    preferences: Raw | None = None,
    constraints: Raw | None = None,
    floors: int = 1,
    **extra: Any,
) -> LayoutRequest:
    inputs: Raw = {
        "requirements": brief,
        "floors": [{**GROUND, "level": i, "name": f"Floor {i}"} for i in range(floors)],
        "site": plot or site(),
        "preferences": preferences or {},
        "constraints": constraints,
    }
    return LayoutRequest.model_validate({"inputs": inputs, **extra})


def few(evaluations: int = 6) -> Raw:
    """Enough to show the behaviour, and quick."""
    return {"limits": {"max_evaluations": evaluations}, "candidates": 3}


@cache
def small() -> LayoutResult:
    return generate_layouts(request())


@cache
def medium() -> LayoutResult:
    return generate_layouts(request(MEDIUM, site(15000, 20000)))


@cache
def narrow() -> LayoutResult:
    return generate_layouts(request(SMALL, NARROW))


def assert_sound(asked: LayoutRequest, result: LayoutResult) -> None:
    """Checks each design afresh, not what the generator says about it."""
    programme = normalize_requirements(asked.inputs)
    assert result.candidates
    assert [c.score.rank for c in result.candidates] == list(range(1, len(result.candidates) + 1))
    scores = [c.score.preference_score for c in result.candidates]
    assert scores == sorted(scores, reverse=True)
    for c in result.candidates:
        design = DesignDocument.model_validate_json(c.design.model_dump_json())
        analysis = analyze_design(design)
        assert analysis.report.summary.errors == 0
        assert analysis.circulation.unreachable_room_ids == []
        score = evaluate_candidate(programme, Candidate(id="again", design=design))
        assert score.feasible
        assert check_quality(design, analysis, programme, score, SizeReport([], [], [])) == []
        rooms = [r for r in design.building.floors[0].rooms if r.type != "corridor"]
        assert Counter(r.id for r in rooms) == Counter(r.id for r in programme.rooms)
        assert not any(w.load_bearing for f in design.building.floors for w in f.walls)


def room(candidate: LayoutCandidate, room_id: str) -> Any:
    floors = analyze_design(candidate.design).floors
    return next(r for f in floors for r in f.rooms if r.id == room_id)


# --- plots ------------------------------------------------------------------------------------


def test_a_small_house_gets_five_different_layouts() -> None:
    result = small()
    assert result.status is LayoutStatus.COMPLETED
    assert len(result.candidates) == 5
    assert result.reasons == []
    assert len({c.pattern for c in result.candidates}) >= 2
    assert_sound(request(), result)
    assert result.candidates[0].relaxations == []  # the plot is large enough


def test_a_medium_house_with_a_car_and_two_attached_bathrooms() -> None:
    result = medium()
    assert len(result.candidates) >= 3
    assert_sound(request(MEDIUM, site(15000, 20000)), result)
    for c in result.candidates:
        assert room(c, "parking-1").clear.width_mm >= 2699
        for bath, owner in (("bathroom-1", "master_bedroom-1"), ("bathroom-2", "bedroom-2")):
            links = {a.room_id: a.connections for a in room(c, bath).adjacent}
            assert "door" in links[owner]
            assert not any("door" in kinds for rid, kinds in links.items() if rid != owner)


def test_a_narrow_plot_gets_a_side_corridor() -> None:
    result = narrow()
    assert_sound(request(SMALL, NARROW), result)
    assert {c.pattern for c in result.candidates} == {LayoutPattern.SIDE_CORRIDOR}
    assert all(c.relaxations for c in result.candidates)  # 4.8 m of house needs smaller rooms


def test_a_very_small_house_may_open_from_the_living_room() -> None:
    asked = request(ONE_BED, SNUG)
    result = generate_layouts(asked)
    assert_sound(asked, result)
    assert LayoutPattern.LIVING_HUB in {c.pattern for c in result.candidates}
    assert result.status is LayoutStatus.PARTIAL  # fewer than asked for, and it says why
    assert "layout.too_few_different" in {r.code for r in result.reasons}


@pytest.mark.parametrize(
    ("brief", "plot"),
    [
        (SMALL, rotated_site(30, 40)),
        (MEDIUM, site(16000, 20000, roads=(0, 1))),
        ({**SMALL, "dining": "with_kitchen", "parking": {"cars": 2, "twoWheelers": 2}},
         site(16000, 20000)),
        ({**SMALL, "additionalRooms": [{"type": t} for t in ("foyer", "pooja", "utility")]},
         site(14000, 20000)),
        ({**SMALL, "bedrooms": 3, "bathrooms": 3, "attachedBathrooms": 3}, site(14000, 20000)),
        ({**SMALL, "livingRooms": 2, "dining": "separate"}, site(14000, 20000)),
        ({**SMALL, "bedrooms": 0, "bathrooms": 1, "attachedBathrooms": 0}, site()),
    ],
    ids=["rotated", "corner", "two cars", "extra rooms", "all attached", "two living", "no beds"],
)  # fmt: skip
def test_other_briefs_and_plots(brief: Raw, plot: Raw) -> None:
    asked = request(brief, plot, **few())
    assert_sound(asked, generate_layouts(asked))


def test_a_side_on_the_plot_line_gets_no_windows_and_counts_for_no_light() -> None:
    asked = request(SMALL, site(setbacks=(3000, 1500, 1500, 0)), **few())
    result = generate_layouts(asked)
    assert_sound(asked, result)
    for c in result.candidates:
        for o in analyze_design(c.design).floors[0].openings:
            if "outside" in o.connects and o.kind == "window":
                assert o.center.x > 300  # the left side of this plot is the neighbour's


# --- what the user insists on -----------------------------------------------------------------


@pytest.mark.parametrize("relation", ["adjacent", "apart", "connected", "near"])
def test_mandatory_relations_hold(relation: str) -> None:
    wish = {
        "roomType": "kitchen", "otherType": "bedroom", "relation": relation,
        "priority": "mandatory",
    }  # fmt: skip
    asked = request(preferences={"adjacency": [wish]}, **few())
    result = generate_layouts(asked)
    assert_sound(asked, result)
    for c in result.candidates:
        links = {a.room_id: a.connections for a in room(c, "kitchen-1").adjacent}
        if relation == "apart":
            assert "bedroom-2" not in links
        elif relation != "near":
            assert "bedroom-2" in links


def test_an_optional_relation_steers_but_does_not_exclude() -> None:
    wish: Raw = {
        "roomType": "kitchen", "otherType": "living", "relation": "apart", "priority": "optional",
    }  # fmt: skip
    asked = request(preferences={"adjacency": [wish]}, **few())
    result = generate_layouts(asked)
    assert_sound(asked, result)
    assert not any(r.code == "gate.mandatory_unmet" for x in result.rejected for r in x.reasons)


def test_mandatory_sizes_hold_whatever_else_gives_way() -> None:
    sizes: list[Raw] = [
        {"roomType": "living", "minWidthMm": 5000, "priority": "mandatory"},
        {"roomType": "kitchen", "targetAreaM2": 9, "priority": "mandatory"},
        {"roomType": "bathroom", "maxAreaM2": 4, "priority": "mandatory"},
    ]
    asked = request(plot=site(11500, 17000), preferences={"sizes": sizes}, **few(12))
    result = generate_layouts(asked)
    assert_sound(asked, result)
    for c in result.candidates:
        assert max(room(c, "living-1").clear.length_mm, room(c, "living-1").clear.width_mm) >= 4999
        assert room(c, "kitchen-1").clear.area_m2 == pytest.approx(9, abs=0.0101)
        assert room(c, "bathroom-1").clear.area_m2 <= 4.0101
        assert not {"living-1", "kitchen-1"} & {
            r.room_id for r in c.relaxations if r.priority == "mandatory"
        }


def test_a_size_below_the_suggested_minimum_is_kept_and_warned_about() -> None:
    sizes = [{"roomType": "bathroom", "targetAreaM2": 2, "priority": "strong"}]
    result = generate_layouts(request(preferences={"sizes": sizes}, **few()))
    [warning] = [w for w in result.candidates[0].size_warnings if w.room_id == "bathroom-2"]
    assert (warning.requested, warning.suggested_minimum) == (2, 2.52)


def test_area_limits_bound_the_house() -> None:
    cap = {"maxBuiltUpAreaM2": 70, "priority": "mandatory"}
    asked = request(preferences={"construction": cap}, **few())
    result = generate_layouts(asked)
    assert_sound(asked, result)
    for c in result.candidates:
        assert analyze_design(c.design).metrics.total_floor_area_mm2 <= 70e6
    half = request(constraints={"maxGroundCoverageRatio": 0.4}, **few())
    assert_sound(half, generate_layouts(half))


# --- failures are honest ----------------------------------------------------------------------


def codes(result: LayoutResult) -> set[str]:
    return {r.code for r in result.reasons}


def test_rooms_that_cannot_fit_exhaust_the_search_and_prove_nothing() -> None:
    result = generate_layouts(request(SMALL, site(8000, 9000)))
    assert result.status is LayoutStatus.SEARCH_SPACE_EXHAUSTED
    assert codes(result) == {"layout.does_not_fit"}
    assert "does not prove" in result.meaning
    assert not any(r.proves_infeasible for r in result.reasons)


def test_no_daylight_between_two_neighbours_is_explained() -> None:
    result = generate_layouts(request(SMALL, site(6000, 20000, (2000, 0, 1500, 0))))
    assert result.status is LayoutStatus.SEARCH_SPACE_EXHAUSTED
    assert "layout.no_working_order" in codes(result)


def test_conflicting_mandatory_requirements_are_proven_infeasible() -> None:
    sizes = [{"roomType": "living", "minAreaM2": 500, "priority": "mandatory"}]
    result = generate_layouts(request(preferences={"sizes": sizes}))
    assert result.status is LayoutStatus.PROVEN_INFEASIBLE
    assert codes(result) == {"area.insufficient"}


@pytest.mark.parametrize(
    ("changes", "code"),
    [
        ({"floors": 2}, "layout.one_floor_only"),
        ({"brief": {**SMALL, "balconies": 1}}, "layout.no_balconies"),
        ({"brief": {**SMALL, "livingRooms": 0, "dining": "none"}}, "layout.no_living_room"),
        ({"brief": {**SMALL, "bedrooms": 20}, "plot": site(40000, 60000)}, "layout.too_many_rooms"),
        ({"plot": {**site(), "boundary": [{"x": x, "y": y} for x, y in
                                          ((0, 0), (12000, 0), (9000, 18000), (3000, 18000))]}},
         "layout.not_rectangular"),
    ],
)  # fmt: skip
def test_what_is_not_supported_yet_says_so(changes: Raw, code: str) -> None:
    result = generate_layouts(request(**changes))
    assert result.status is LayoutStatus.UNSUPPORTED
    assert code in codes(result)


def test_a_plot_error_is_named_although_part_of_the_plot_can_be_built_on() -> None:
    # An L-shaped plot: two facing setbacks use up the rear arm, not the front one.
    corners = ((0, 0), (30000, 0), (30000, 10000), (14000, 10000), (14000, 30000), (0, 30000))
    plot = {
        **site(),
        "boundary": [{"x": x, "y": y} for x, y in corners],
        "setbacks": {"defaultMm": 0, "perEdge": [
            {"edgeIndex": 3, "distanceMm": 7000}, {"edgeIndex": 5, "distanceMm": 7000},
        ]},
    }  # fmt: skip
    asked = request(SMALL, plot)
    assert normalize_requirements(asked.inputs).feasible
    result = generate_layouts(asked)
    assert result.status is LayoutStatus.UNSUPPORTED
    assert "setback.opposite_exceed_width" in result.reasons[0].message
    assert codes(result) == {"layout.site_error"}


@pytest.mark.parametrize("limit", ["max_search_steps", "max_evaluations"])
def test_reaching_a_limit_is_reported(limit: str) -> None:
    result = generate_layouts(request(limits={limit: 1}))
    assert result.exhausted_limit is not None
    assert "layout.stopped_at_limit" in codes(result)
    if limit == "max_search_steps":
        assert (result.status, result.exhausted_limit) == (LayoutStatus.BUDGET_EXHAUSTED, limit)
        assert "does not prove" in result.meaning
    else:
        assert (result.status, len(result.candidates)) == (LayoutStatus.PARTIAL, 1)


def test_the_caller_can_stop_it() -> None:
    result = generate_layouts(request(), cancelled=lambda: True)
    assert result.status is LayoutStatus.CANCELLED
    assert result.candidates == []


def test_designs_refused_by_the_gate_are_listed_with_their_rules(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Without its daylight cost, the search builds plans that miss a mandatory wish."""
    monkeypatch.setattr("app.engines.generation.layout.search._WEIGHT", Counter[Any]())
    wish = {"roomTypes": ["bedroom", "master_bedroom"], "need": "cross_ventilation",
            "priority": "mandatory"}  # fmt: skip
    result = generate_layouts(request(preferences={"daylight": [wish]}))
    assert result.rejected
    for x in result.rejected:
        assert {r.code for r in x.reasons} == {"gate.mandatory_unmet"}
        assert "daylight.cross_ventilation" in x.reasons[0].message
    offered = {c.score.candidate_id for c in result.candidates}
    assert not offered & {x.candidate_id for x in result.rejected}


# --- different from each other, and the same every time ---------------------------------------


def test_offered_layouts_differ_and_the_others_say_why_they_are_left_out() -> None:
    for result in (small(), medium(), narrow()):
        looks = [engine.fingerprint(_rooms_of(c)) for c in result.candidates]
        for a, b in combinations(looks, 2):
            assert engine.distance(a, b) >= engine.MIN_DISTANCE
        ids = [c.score.candidate_id for c in result.candidates]
        ids += [x.candidate_id for x in result.excluded + result.rejected]
        assert len(ids) == len(set(ids)) <= 24
        assert {r.code for x in result.excluded for r in x.reasons} <= {
            "layout.duplicate", "layout.too_similar", "layout.not_needed",
        }  # fmt: skip


def _rooms_of(candidate: LayoutCandidate) -> Any:
    """The design as an arrangement, read back from its geometry."""
    from app.engines.generation.layout.arrangement import Arrangement, PlacedRoom, Side

    [floor] = candidate.design.building.floors
    left = min(p.x for r in floor.rooms for p in r.boundary)
    front = min(p.y for r in floor.rooms for p in r.boundary)
    rooms: list[PlacedRoom] = []
    for r in floor.rooms:
        xs = [round(p.x - left) for p in r.boundary]
        ys = [round(p.y - front) for p in r.boundary]
        rooms.append(
            PlacedRoom(
                id=r.id, name=r.name, type=r.type, x_mm=min(xs), y_mm=min(ys),
                width_mm=max(xs) - min(xs), depth_mm=max(ys) - min(ys),
            )
        )  # fmt: skip
    links: list[Raw] = []
    for o in analyze_design(candidate.design).floors[0].openings:
        if o.kind != "window":
            a, b = sorted(o.connects, key=lambda c: c == "outside")
            side = Side.FRONT if b == "outside" else None
            links.append({"roomId": a, "to": b, "side": side, "kind": o.kind,
                          "widthMm": 900, "heightMm": 2100})  # fmt: skip
    return Arrangement.model_validate({"rooms": rooms, "openings": links})


def test_output_is_identical_in_every_process_and_input_is_untouched() -> None:
    code = (
        "from tests.generation.test_generate import *\n"
        "print(generate_layouts(request(MEDIUM, site(15000, 20000), **few())).model_dump_json())"
    )
    outputs = {
        subprocess.run(  # noqa: S603
            [sys.executable, "-c", code],
            cwd=Path(__file__).resolve().parents[2],
            env={**os.environ, "PYTHONHASHSEED": seed},
            capture_output=True,
            check=True,
            text=True,
        ).stdout
        for seed in ("0", "1", "4242")
    }
    assert len(outputs) == 1
    asked = request(MEDIUM, site(15000, 20000), **few())
    before = asked.model_copy(deep=True)
    assert generate_layouts(asked).candidates
    assert asked == before


def test_the_candidate_id_is_the_geometry_not_the_names() -> None:
    design = small().candidates[0].design
    raw = design.model_dump(mode="json")
    for r in raw["building"]["floors"][0]["rooms"]:
        r["name"] = "Renamed"
    renamed = DesignDocument.model_validate(raw)
    name = small().candidates[0].score.candidate_id
    assert engine._candidate_id(renamed) == engine._candidate_id(design) == name  # pyright: ignore[reportPrivateUsage]

"""Telling layouts apart, and choosing which to offer (M3 Stage 5)."""

from __future__ import annotations

from collections.abc import Callable
from functools import cache
from itertools import combinations
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.engines.generation.layout import engine
from app.engines.generation.layout.arrangement import Arrangement
from app.engines.generation.layout.diversity import (
    MIN_DISTANCE,
    SAME_PLAN_DISTANCE,
    Fingerprint,
    distance,
    distance_at_one_size,
    fingerprint,
)
from app.engines.generation.layout.models import LayoutResult, LayoutStatus
from tests.generation.arrangements import house, house_with_parking
from tests.generation.calibration import BRIEFS, Pool, arrangement_key
from tests.generation.test_generate import MEDIUM, SMALL, assert_sound, request
from tests.geometry.builders import Raw, site


def plan(doc: Raw) -> Arrangement:
    return Arrangement.model_validate(doc)


def strips(*types: str, width: int = 3000, doors: tuple[tuple[int, int], ...] = ()) -> Raw:
    """Equal rooms from left to right."""
    return {
        "rooms": [
            {"id": f"r-{i}", "name": t, "type": t, "xMm": i * width, "yMm": 0,
             "widthMm": width, "depthMm": 4000}
            for i, t in enumerate(types)
        ],
        "openings": [
            {"roomId": f"r-{a}", "to": f"r-{b}", "kind": "door", "widthMm": 900, "heightMm": 2100}
            for a, b in doors
        ],
    }  # fmt: skip


def renamed(doc: Raw, names: dict[str, str]) -> Raw:
    return {
        "rooms": [{**r, "id": names.get(r["id"], r["id"])} for r in reversed(doc["rooms"])],
        "openings": [
            {
                **o,
                "roomId": names.get(o["roomId"], o["roomId"]),
                **({"to": names.get(o["to"], o["to"])} if "to" in o else {}),
            }
            for o in doc["openings"]
        ],
    }


def mirrored(doc: Raw) -> Raw:
    right = max(r["xMm"] + r["widthMm"] for r in doc["rooms"])
    rooms = [{**r, "xMm": right - r["xMm"] - r["widthMm"]} for r in doc["rooms"]]
    return {**doc, "rooms": rooms}


def stretched(doc: Raw, width: int, depth: int) -> Raw:
    """``width`` and ``depth`` times as large, in percent."""
    rooms: list[Raw] = []
    for r in doc["rooms"]:
        x1, x2 = (x * width // 100 for x in (r["xMm"], r["xMm"] + r["widthMm"]))
        y1, y2 = (y * depth // 100 for y in (r["yMm"], r["yMm"] + r["depthMm"]))
        rooms.append({**r, "xMm": x1, "yMm": y1, "widthMm": x2 - x1, "depthMm": y2 - y1})
    return {**doc, "rooms": rooms}


def both(one: Raw, two: Raw) -> tuple[float, float]:
    a, b = fingerprint(plan(one)), fingerprint(plan(two))
    return distance(a, b), distance_at_one_size(a, b)


# --- what counts as the same plan ---------------------------------------------------------------


def test_room_ids_and_their_order_play_no_part() -> None:
    swapped = renamed(house(), {"bathroom-1": "bathroom-2", "bathroom-2": "bathroom-1"})
    assert both(house(), swapped) == (0, 0)
    # Two bedrooms that change places.
    beds = strips("bedroom", "living", "bedroom", doors=((0, 1), (1, 2)))
    assert both(beds, renamed(beds, {"r-0": "r-2", "r-2": "r-0"})) == (0, 0)


def test_a_mirror_image_is_the_same_plan_but_front_to_rear_is_not() -> None:
    assert both(house(), mirrored(house())) == (0, 0)
    turned = house()
    for r in turned["rooms"]:
        r["yMm"] = 12400 - r["yMm"] - r["depthMm"]
    assert min(both(house(), turned)) >= MIN_DISTANCE  # the road stays where it is


def test_one_plan_at_two_sizes_is_the_same_plan() -> None:
    """The agreed distance alone offered such pairs as different."""
    far, at_one_size = both(house(), stretched(house(), 140, 70))
    assert far >= MIN_DISTANCE
    assert at_one_size == pytest.approx(0, abs=0.001)


def test_other_room_positions_are_another_plan() -> None:
    one = strips("living", "kitchen", "bedroom", "bathroom")
    two = strips("kitchen", "living", "bathroom", "bedroom")
    assert both(one, two) == (0.5, 0.5)


def test_other_connections_are_another_plan() -> None:
    types = ("living", "kitchen", "bedroom", "bathroom")
    through = strips(*types, doors=((0, 1), (1, 2), (2, 3)))
    hub = strips(*types, doors=((0, 1), (0, 2), (0, 3)))
    assert both(through, hub) == (0.4, 0.4)  # 1 of 5 kinds of link is shared
    assert both(through, strips(*types)) == (0.5, 0.5)


def test_rooms_on_another_floor_are_another_plan() -> None:
    day, night = plan(strips("living", "kitchen")), plan(strips("bedroom", "bathroom"))
    two_floors = fingerprint(day, night)
    assert distance(two_floors, fingerprint(day, night)) == 0
    assert distance(two_floors, fingerprint(night, day)) == 0.5


@st.composite
def grids(draw: st.DrawFn) -> Raw:
    """Rooms filling a rectangle, with doors between some neighbours."""
    widths = draw(st.lists(st.integers(2500, 6000), min_size=1, max_size=3))
    depths = draw(st.lists(st.integers(2500, 6000), min_size=1, max_size=3))
    rooms: list[Raw] = []
    openings: list[Raw] = []
    for i, width in enumerate(widths):
        for j, depth in enumerate(depths):
            kind = draw(st.sampled_from(["living", "kitchen", "bedroom", "bathroom"]))
            rooms.append(
                {"id": f"r-{i}-{j}", "name": kind, "type": kind, "xMm": sum(widths[:i]),
                 "yMm": sum(depths[:j]), "widthMm": width, "depthMm": depth}
            )  # fmt: skip
            for before in ([f"r-{i - 1}-{j}"] if i else []) + ([f"r-{i}-{j - 1}"] if j else []):
                if draw(st.booleans()):
                    openings.append({"roomId": f"r-{i}-{j}", "to": before, "kind": "door",
                                     "widthMm": 900, "heightMm": 2100})  # fmt: skip
    return {"rooms": rooms, "openings": openings}


@given(grids(), grids())
def test_the_distance_is_symmetric_and_between_0_and_1(one: Raw, two: Raw) -> None:
    assert both(one, two) == both(two, one)
    assert all(0 <= d <= 1 for d in both(one, two))


@given(grids(), st.integers(0, 5000), st.integers(0, 5000))
def test_names_order_place_and_handedness_never_count(doc: Raw, dx: int, dy: int) -> None:
    other = mirrored(renamed(doc, {r["id"]: f"x-{i}" for i, r in enumerate(doc["rooms"])}))
    for r in other["rooms"]:
        r["xMm"], r["yMm"] = r["xMm"] + dx, r["yMm"] + dy
    assert both(doc, other) == (0, 0)
    assert arrangement_key(plan(doc)) == arrangement_key(plan(other))


@given(grids(), st.integers(60, 180), st.integers(60, 180))
def test_size_never_counts_at_one_size(doc: Raw, width: int, depth: int) -> None:
    assert both(doc, stretched(doc, width, depth))[1] <= 0.005


@given(grids(), st.data())
def test_walls_moved_by_up_to_50_mm_make_the_same_plan(doc: Raw, data: st.DataObject) -> None:
    moved: dict[tuple[str, int], int] = {}

    def at(axis: str, value: int) -> int:
        if value and (axis, value) not in moved:
            moved[axis, value] = value + data.draw(st.integers(-50, 50))
        return moved.get((axis, value), 0)

    rooms: list[Raw] = []
    for r in doc["rooms"]:
        x, y = at("x", r["xMm"]), at("y", r["yMm"])
        x2, y2 = at("x", r["xMm"] + r["widthMm"]), at("y", r["yMm"] + r["depthMm"])
        rooms.append({**r, "xMm": x, "yMm": y, "widthMm": x2 - x, "depthMm": y2 - y})
    assert max(both(doc, {**doc, "rooms": rooms})) < SAME_PLAN_DISTANCE


def test_the_distance_grows_with_the_change() -> None:
    fewer_doors = house()
    fewer_doors["openings"] = [
        o
        for o in fewer_doors["openings"]
        if (o["roomId"], o.get("to")) != ("living-1", "kitchen-1")
    ]
    assert 0 < both(house(), fewer_doors)[0] < both(house(), house_with_parking())[0]


# --- choosing -----------------------------------------------------------------------------------


@cache
def pool(name: str = "2 bed, 12x18") -> Pool:
    return Pool(*BRIEFS[name])


def choose(p: Pool) -> LayoutResult:
    return p.choose(MIN_DISTANCE, "current")


def ids(result: LayoutResult) -> list[str]:
    return [c.score.candidate_id for c in result.candidates]


def test_exactly_the_least_distance_is_enough(monkeypatch: pytest.MonkeyPatch) -> None:
    # Two of three equal rooms agree: half the used area differs, no doors.
    assert both(strips("living", "kitchen", "bedroom"), strips("living", "kitchen", "study")) == (
        MIN_DISTANCE, MIN_DISTANCE,
    )  # fmt: skip

    def always(value: float) -> Callable[[Fingerprint, Fingerprint], float]:
        return lambda _one, _two: value

    monkeypatch.setattr(engine, "distance_at_one_size", always(1.0))
    for apart, offered in ((MIN_DISTANCE, 5), (MIN_DISTANCE - 0.001, 1)):
        monkeypatch.setattr(engine, "distance", always(apart))
        result = choose(pool())
        assert len(result.candidates) == offered
        if offered == 1:
            assert {x.reasons[0].code for x in result.excluded} == {"layout.too_similar"}
            assert "by 0.249; at least 0.25" in result.excluded[0].reasons[0].message


def test_a_layout_is_left_out_only_for_a_better_one() -> None:
    """Selection costs no quality: the best is always offered, and whatever scores higher
    than an offered layout was too like one that is better still."""
    p = pool("4 bed, 16x24")
    result = choose(p)
    good = {n: g.candidate.score for n, g in p.run.good.items()}
    rank = {s.candidate_id: i for i, s in enumerate(engine.order_scores(list(good.values())))}
    offered = ids(result)
    assert [rank[i] for i in offered] == sorted(rank[i] for i in offered)
    assert rank[offered[0]] == 0
    for x in result.excluded:
        better = [i for i in offered if rank[i] < rank[x.candidate_id]]
        apart = {d.candidate_id: d.distance for d in x.differences}
        assert list(apart) == offered
        assert x.preference_score == good[x.candidate_id].preference_score
        [why] = x.reasons
        if why.code == "layout.not_needed":
            assert better == offered
            assert min(apart.values()) >= MIN_DISTANCE
        elif why.code == "layout.too_similar":
            assert min(apart[i] for i in better) < MIN_DISTANCE
        else:
            assert why.code == "layout.duplicate"
            looks = p.looks
            assert any(
                distance_at_one_size(looks[x.candidate_id], looks[i]) < SAME_PLAN_DISTANCE
                for i in better
            )


def test_this_brief_no_longer_offers_one_plan_at_two_widths() -> None:
    p = pool("4 bed, 16x24")
    before, now = ids(p.choose(MIN_DISTANCE, "stage 4")), ids(choose(p))
    assert p.keys[before[0]] == p.keys[before[1]]  # what Stage 4 offered first and second
    assert len({p.keys[i] for i in now}) == len(now) == 5


def test_every_offered_layout_says_how_far_the_others_are() -> None:
    p = pool()
    result = choose(p)
    for c in result.candidates:
        this = c.score.candidate_id
        assert [d.candidate_id for d in c.differences] == [i for i in ids(result) if i != this]
        for d in c.differences:
            assert d.distance == distance(p.looks[this], p.looks[d.candidate_id]) >= MIN_DISTANCE


def test_equal_scores_are_settled_by_id_whatever_the_order_found(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run: Any = pool().run
    found, expected = dict(run.good), ids(choose(pool()))
    monkeypatch.setattr(run, "good", dict(reversed(found.items())))
    assert ids(choose(pool())) == expected
    level = {
        n: engine._Good(  # pyright: ignore[reportPrivateUsage]
            g.candidate.model_copy(
                update={"score": g.candidate.score.model_copy(update={"preference_score": 90.0})}
            ),
            g.look,
        )
        for n, g in found.items()
    }
    chosen: list[list[str]] = []
    for good in (level, dict(reversed(level.items()))):
        monkeypatch.setattr(run, "good", good)
        chosen.append(ids(choose(pool())))
    assert chosen[0] == chosen[1] == sorted(chosen[0])
    assert chosen[0][0] == min(found)


def test_fewer_are_returned_when_fewer_are_different() -> None:
    result = choose(pool("2 bed, narrow, 7x22"))
    assert result.status is LayoutStatus.PARTIAL
    assert len(result.candidates) == 3 < result.requested
    assert "layout.too_few_different" in {r.code for r in result.reasons}


@pytest.mark.parametrize(
    ("brief", "plot"), [(SMALL, site()), (MEDIUM, site(15000, 20000))], ids=["small", "medium"]
)
def test_offered_layouts_are_sound_and_differ(brief: Raw, plot: Raw) -> None:
    p = Pool(brief, plot, {})
    result = choose(p)
    assert_sound(request(brief, plot), result)
    for a, b in combinations(ids(result), 2):
        assert p.keys[a] != p.keys[b]

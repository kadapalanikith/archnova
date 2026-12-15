"""The generator quality gate, the slicing sizes and the diversity measure."""

from __future__ import annotations

from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.engines.generation import normalize_requirements
from app.engines.generation.layout.arrangement import Arrangement
from app.engines.generation.layout.diversity import distance, fingerprint
from app.engines.generation.layout.gate import GATE_RULES, check_quality
from app.engines.generation.layout.measure import clear_outline, stated_width
from app.engines.generation.layout.models import LayoutReason
from app.engines.generation.layout.sizing import RoomDemand, SizeReport, corridor, report_sizes
from app.engines.generation.layout.slicing import Box, Leaf, SlicedPlan, column, row
from app.engines.generation.programme import Source
from app.engines.generation.scoring import Candidate, evaluate_candidate
from app.engines.geometry import analyze_design
from app.schemas.design.models import BuildingDefaults, DesignDocument, RoomType
from tests.generation.arrangements import (
    build,
    entrance,
    house,
    house_with_parking,
    make_request,
    room,
    window,
)
from tests.geometry.builders import Raw


def judge(design: DesignDocument | Raw, *failures: LayoutReason) -> list[LayoutReason]:
    if isinstance(design, dict):
        design = DesignDocument.model_validate(design)
    programme = normalize_requirements(make_request().inputs)
    score = evaluate_candidate(programme, Candidate(id="c", design=design))
    sizes = SizeReport(list(failures), [], [])
    return check_quality(design, analyze_design(design), programme, score, sizes)


def rules(design: DesignDocument | Raw, *failures: LayoutReason) -> set[str]:
    found = judge(design, *failures)
    assert all(r.code in GATE_RULES and r.message and not r.proves_infeasible for r in found)
    return {r.code for r in found}


def without(doc: Raw, room_id: str, kind: str, to: str | None = None) -> Raw:
    doc["openings"] = [
        o
        for o in doc["openings"]
        if not (o["roomId"] == room_id and o["kind"] == kind and to in (None, o.get("to")))
    ]
    return doc


def test_the_rule_ids_are_stable() -> None:
    assert list(GATE_RULES) == [
        "gate.geometry_error", "gate.mandatory_unmet", "gate.size_unusable",
        "gate.room_out_of_proportion", "gate.no_entrance", "gate.entrance_invalid",
        "gate.room_without_access", "gate.room_unreachable", "gate.private_route",
        "gate.door_to_nowhere", "gate.circulation_blocked", "gate.opening_invalid",
        "gate.no_natural_light", "gate.wall_defect", "gate.stair_unusable",
        "gate.unsupported_floor",
    ]  # fmt: skip


def test_a_good_house_passes() -> None:
    assert judge(build(house())) == []


@pytest.mark.parametrize("room_id", ["living-1", "bedroom-2", "master_bedroom-1"])
def test_living_rooms_and_bedrooms_need_daylight(room_id: str) -> None:
    [found] = judge(build(without(house(), room_id, "window")))
    assert (found.code, found.room_ids) == ("gate.no_natural_light", [room_id])
    assert "not a building-code requirement" in found.message


def test_a_kitchen_or_bathroom_may_do_without_daylight() -> None:
    doc = without(without(house(), "kitchen-1", "window"), "bathroom-2", "window")
    assert judge(build(doc)) == []


def test_a_slit_is_not_a_window_to_live_by() -> None:
    doc = without(house(), "bedroom-2", "window")
    doc["openings"].append(
        {"roomId": "bedroom-2", "side": "left", "kind": "window", "widthMm": 600, "heightMm": 600}
    )
    assert rules(build(doc)) == {"gate.no_natural_light"}


def test_a_window_on_the_plot_line_does_not_count_but_one_on_a_road_does() -> None:
    raw = build(without(house(), "kitchen-1", "window")).model_dump(mode="json", by_alias=True)
    # Move the left plot edge to the wall's outer face. The rear window must go too.
    floor = raw["building"]["floors"][0]
    left = min(p["x"] for r in floor["rooms"] for p in r["boundary"]) - 115
    for p in raw["site"]["boundary"]:
        p["x"] = left if p["x"] < left else p["x"]
    raw["site"]["setbacks"]["perEdge"] = [
        e for e in raw["site"]["setbacks"]["perEdge"] if e["edgeIndex"] != 3
    ]
    analysis = analyze_design(DesignDocument.model_validate(raw))
    rear = {
        o.id
        for o in analysis.floors[0].openings
        if o.kind == "window" and "bedroom-2" in o.connects and o.center.x > left + 200
    }
    floor["openings"] = [o for o in floor["openings"] if o["id"] not in rear]
    assert rules(raw) == {"gate.no_natural_light"}
    raw["site"]["roads"].append({"edgeIndex": 3, "widthMm": 6000})
    assert rules(raw) == set()


def courtyard(kind: str, depth: int = 2000) -> Raw:
    """Bedroom 2 looks only into a room of this kind, set in the rear of the house."""
    doc = without(house(), "bedroom-2", "window")
    bedroom = next(r for r in doc["rooms"] if r["id"] == "bedroom-2")
    doc["rooms"].append(
        {**bedroom, "id": "court", "name": "Court", "type": kind, "yMm": 9500, "depthMm": depth}
    )
    doc["openings"].append(
        {"roomId": "bedroom-2", "to": "court", "kind": "window", "widthMm": 1500,
         "heightMm": 1200, "sillMm": 900}
    )  # fmt: skip
    return doc


def test_an_open_courtyard_gives_light_and_covered_parking_does_not() -> None:
    assert "gate.no_natural_light" not in rules(build(courtyard("garden")))
    assert "gate.no_natural_light" in rules(build(courtyard("garden", depth=600)))
    assert "gate.no_natural_light" in rules(build(courtyard("parking")))


@pytest.mark.parametrize(("gap", "lit"), [(400, False), (1500, True)])
def test_a_window_right_in_front_of_another_wing_does_not_count(gap: int, lit: bool) -> None:
    doc = without(without(house(), "bedroom-2", "window"), "bathroom-2", "window")
    doc["openings"].append(window("bedroom-2", "rear", 1200))
    doc["rooms"].append(room("store-1", "Store", "store", 0, 9500 + gap, 5300, 2000))
    assert ("gate.no_natural_light" not in rules(build(doc))) is lit


def test_a_house_needs_a_usable_entrance() -> None:
    raw = build(house()).model_dump(mode="json", by_alias=True)
    doors = [o for o in raw["building"]["floors"][0]["openings"] if o["kind"] == "door"]
    main = next(o for o in doors if o["door"]["isMainEntrance"])
    main["door"]["isMainEntrance"] = False
    assert rules(raw) == {"gate.no_entrance"}
    for o in doors:
        o["door"]["isMainEntrance"] = True
    assert "gate.entrance_invalid" in rules(raw)  # several, and some between rooms
    raw["building"]["floors"][0]["openings"].remove(main)
    assert "gate.no_entrance" in rules(raw)


def test_the_entrance_may_not_open_into_a_bedroom() -> None:
    doc = without(house(), "living-1", "door")
    doc["openings"].append(
        {"roomId": "bedroom-2", "side": "left", "kind": "door", "widthMm": 1000,
         "heightMm": 2100, "offsetMm": 200, "mainEntrance": True}
    )  # fmt: skip
    doc["openings"] = [
        o for o in doc["openings"] if not (o["roomId"] == "bedroom-2" and o.get("side") == "left"
                                           and o["kind"] == "window")
    ]  # fmt: skip
    found = rules(build(doc))
    assert {"gate.entrance_invalid", "gate.private_route"} <= found


def test_every_room_needs_a_way_in_that_is_not_private() -> None:
    closed = build(without(house(), "bathroom-2", "door"))
    assert rules(closed) == {"gate.room_without_access"}
    cut_off = without(without(house(), "master_bedroom-1", "door"), "bedroom-2", "door")
    assert "gate.room_unreachable" in rules(build(cut_off))
    through = without(house(), "bathroom-2", "door")
    through["openings"].append(
        {"roomId": "bathroom-2", "to": "bedroom-2", "kind": "door", "widthMm": 750,
         "heightMm": 2100}
    )  # fmt: skip
    [found] = judge(build(through))  # the common bathroom, not the attached one
    assert (found.code, found.room_ids) == ("gate.private_route", ["bathroom-2"])


def test_openings_must_be_wide_enough_and_properly_set() -> None:
    doc = house()
    next(o for o in doc["openings"] if o["roomId"] == "bathroom-2")["widthMm"] = 600
    assert rules(build(doc)) == {"gate.circulation_blocked"}
    raw = build(house()).model_dump(mode="json", by_alias=True)
    raw["building"]["floors"][0]["openings"][0]["offsetMm"] = 0  # into the corner
    assert "gate.opening_invalid" in rules(raw)


def test_a_corridor_that_is_too_narrow_blocks_the_way() -> None:
    narrow = LayoutReason(code="sizing.too_narrow", message="Corridor", room_ids=["x"])
    small = LayoutReason(code="sizing.too_small", message="Bedroom", room_ids=["y"])
    assert [r.code for r in judge(build(house()), small, narrow)] == [
        "gate.size_unusable", "gate.circulation_blocked",
    ]  # fmt: skip


@pytest.mark.parametrize(("width", "passes"), [(1200, True), (1015, True), (1000, False)])
def test_a_corridor_beside_open_parking_keeps_its_real_width(width: int, passes: bool) -> None:
    """The thick wall of the parking reaches 60 mm past the corridor's end: a step that
    must not count. 115 mm of walls leave 900 mm clear of 1,015."""
    doc: Raw = {
        "rooms": [
            room("living-1", "Living room", "living", 0, 0, 5000, 5600),
            room("parking-1", "Parking", "parking", 5000, 0, 3500, 5600),
            room("master_bedroom-1", "Bedroom", "master_bedroom", 0, 5600, 5060 - width, 4000),
            room("gen-corridor-L0-1", "Corridor", "corridor", 5060 - width, 5600, width, 4000),
            room("study-1", "Study", "study", 5060, 5600, 3440, 4000),
        ],
        "openings": [entrance("living-1", offsetMm=300)],
    }
    design = build(doc)
    analysis = analyze_design(design)
    shape = next(r for r in analysis.floors[0].rooms if r.id == "gen-corridor-L0-1")
    assert len(clear_outline(shape)) > 4  # the step is there
    report = report_sizes([corridor("gen-corridor-L0-1")], analysis)
    assert (report.failures == []) is passes
    assert stated_width(shape, Source.DEFAULT, None) == pytest.approx(width - 115, abs=1)
    assert ("gate.circulation_blocked" not in rules(design, *report.failures)) is passes


def test_phase_4_errors_and_mandatory_misses_are_passed_on() -> None:
    raw = build(house()).model_dump(mode="json", by_alias=True)
    raw["building"]["floors"][0]["rooms"] = [
        r for r in raw["building"]["floors"][0]["rooms"] if r["id"] != "kitchen-1"
    ]
    assert "gate.mandatory_unmet" in rules(raw)
    raw = build(house()).model_dump(mode="json", by_alias=True)
    raw["site"]["setbacks"]["defaultMm"] = 4000
    raw["site"]["setbacks"]["perEdge"] = []
    assert "gate.geometry_error" in rules(raw)


def test_a_room_may_not_be_a_tunnel() -> None:
    doc = house()
    doc["rooms"] = [r for r in doc["rooms"] if r["id"] != "kitchen-1"]
    doc["rooms"].append(
        {"id": "kitchen-1", "name": "Kitchen", "type": "kitchen", "xMm": 5200, "yMm": 0,
         "widthMm": 1400, "depthMm": 4500}
    )  # fmt: skip
    doc["openings"] = [
        o for o in doc["openings"] if not (o["roomId"] == "kitchen-1" and o.get("side") == "right")
    ]
    assert "gate.room_out_of_proportion" in rules(build(doc))


# --- slicing ----------------------------------------------------------------------------------

DEFAULTS = BuildingDefaults()


def demand(
    room_id: str, width: float = 3000, depth: float = 3000, area: float = 0, **extra: Any
) -> RoomDemand:
    return RoomDemand(room_id, width, depth, area, extra.get("cap"), extra.get("side", 0.0))


def test_a_row_is_as_shallow_as_its_rooms_allow() -> None:
    plan = SlicedPlan(
        row([Leaf("a", RoomType.BEDROOM), Leaf("b", RoomType.BEDROOM)]), DEFAULTS, 10000, 20000
    )
    wanted = [demand("a", area=12), demand("b", area=9)]
    boxes = plan.fit(wanted, 7345, 20000)  # 7,000 mm clear beside 345 mm of walls
    assert boxes is not None
    # 12 m² and 9 m² fill 7,000 x 3,000 mm. Half millimetres of wall cost one more.
    assert boxes["a"].depth - 230 == 3001
    assert boxes["a"].width + boxes["b"].width == 7345
    assert plan.fit(wanted, 7345, 3229) is None
    assert plan.fit(wanted, 6000, 20000) is None  # two 3,000 mm rooms and walls do not fit


def test_maximum_areas_and_parking_direction_are_kept() -> None:
    a, b = Leaf("a", RoomType.BEDROOM), Leaf("b", RoomType.BATHROOM)
    plan = SlicedPlan(row([a, b]), DEFAULTS, 20000, 20000)
    capped = [demand("a", cap=12.0), demand("b", 1200, 2100, cap=4.0)]
    assert plan.fit(capped, 12000, 20000) is None  # neither may take the spare width
    boxes = plan.fit([demand("a"), capped[1]], 12000, 20000)
    assert boxes is not None
    assert plan.clear_area("b", boxes["b"]) <= 4.01
    bay = SlicedPlan(Leaf("p", RoomType.PARKING), DEFAULTS, 20000, 20000)
    assert bay.fit([demand("p", 2700, 5400)], 6000, 5399) is None  # a car cannot enter sideways
    assert bay.fit([demand("p", 2700, 5400)], 6000, 5400) == {"p": Box(0, 0, 6000, 5400)}


def test_a_loose_band_steps_back_instead_of_stretching_its_rooms() -> None:
    long = [Leaf("a", RoomType.BEDROOM), Leaf("b", RoomType.BEDROOM), Leaf("c", RoomType.BEDROOM)]
    short = [Leaf("d", RoomType.BATHROOM)]
    wanted = [demand("a"), demand("b"), demand("c"), demand("d", 1200, 2100, cap=6.0)]
    tight = SlicedPlan(row([column(long), column(short)]), DEFAULTS, 20000, 20000)
    assert tight.fit(wanted, 7000, 20000) is None
    stepped = SlicedPlan(row([column(long), column(short, loose=True)]), DEFAULTS, 20000, 20000)
    boxes = stepped.fit(wanted, 7000, 20000)
    assert boxes is not None
    assert boxes["d"].depth < boxes["c"].y + boxes["c"].depth - 230


@settings(max_examples=80, deadline=None)
@given(
    st.lists(
        st.tuples(st.integers(1000, 3500), st.integers(1200, 4000), st.integers(0, 16)),
        min_size=3, max_size=6,
    ),
    st.integers(4000, 14000),
)  # fmt: skip
def test_rooms_fill_the_plan_without_overlap_and_meet_their_demands(
    sizes: list[tuple[int, int, int]], width: int
) -> None:
    ids = [f"r{i}" for i in range(len(sizes))]
    rooms = [Leaf(i, RoomType.BEDROOM) for i in ids]
    plan = SlicedPlan(column([row(rooms[:2]), row(rooms[2:])]), DEFAULTS, 14000, 60000)
    wanted = [demand(i, min(a, b), max(a, b), m) for i, (a, b, m) in zip(ids, sizes, strict=True)]
    boxes = plan.fit(wanted, width, 60000)
    if boxes is None:
        return
    depth = max(b.y + b.depth for b in boxes.values())
    assert sum(b.width * b.depth for b in boxes.values()) == width * depth
    for d in wanted:
        box = boxes[d.room_id]
        clear = sorted((box.width - 230, box.depth - 230))  # walls at their thickest
        roomy = sorted((box.width - 115, box.depth - 115))  # and thinnest
        assert d.depth_mm is not None
        assert roomy[0] >= d.min_width_mm
        assert roomy[1] >= d.depth_mm
        assert plan.clear_area(d.room_id, box) >= d.min_area_m2 - 1e-9
        assert clear[0] * clear[1] / 1e6 <= plan.clear_area(d.room_id, box) + 1e-9
    assert plan.fit(wanted, width, depth - 1) is None  # nothing shallower


# --- diversity --------------------------------------------------------------------------------


def look(doc: Raw) -> Any:
    return fingerprint(Arrangement.model_validate(doc))


def test_swapped_ids_and_mirror_images_are_the_same_layout() -> None:
    plain = look(house())
    swapped = house()
    names = {"bathroom-1": "bathroom-2", "bathroom-2": "bathroom-1"}
    for r in swapped["rooms"]:
        r["id"] = names.get(r["id"], r["id"])
    for o in swapped["openings"]:
        o["roomId"], to = names.get(o["roomId"], o["roomId"]), o.get("to", "outside")
        o["to"] = names.get(to, to)
    mirrored = house()
    for r in mirrored["rooms"]:
        r["xMm"] = 8770 - r["xMm"] - r["widthMm"]
    moved = house()
    for r in moved["rooms"]:
        r["xMm"] += 300
    for other in (swapped, mirrored, moved):
        assert distance(plain, look(other)) == 0


def test_the_distance_is_symmetric_and_grows_with_the_change() -> None:
    plain, parking = look(house()), look(house_with_parking())
    fewer_doors = look(without(house(), "living-1", "passage", "kitchen-1"))
    assert distance(plain, parking) == distance(parking, plain)
    assert 0 < distance(plain, fewer_doors) < distance(plain, parking) <= 1
    back_to_front = house()
    for r in back_to_front["rooms"]:
        r["yMm"] = 12400 - r["yMm"] - r["depthMm"]
    assert distance(plain, look(back_to_front)) > 0.25  # the road stays where it is

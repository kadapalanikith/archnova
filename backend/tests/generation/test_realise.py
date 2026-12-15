"""Arrangement → design document (M3 Stage 2): rooms, walls, openings, refusals."""

import os
import random
import subprocess
import sys
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from pydantic import ValidationError

from app.engines.generation.layout import realise as realiser
from app.engines.generation.layout.arrangement import Arrangement, ArrangementError
from app.engines.generation.programme import normalize_requirements
from app.engines.generation.scoring import Candidate, evaluate_candidate
from app.engines.geometry import DesignAnalysis, analyze_design
from app.schemas.design.migrations import load_document
from app.schemas.design.models import DesignDocument, Floor, Wall
from tests.generation.arrangements import (
    Raw,
    build,
    door,
    entrance,
    envelope_of,
    house,
    house_with_parking,
    make_request,
    room,
    rotated_site,
    window,
)
from tests.geometry.builders import site


def ground(design: DesignDocument) -> Floor:
    [floor] = design.building.floors
    return floor


def clean(design: DesignDocument) -> DesignAnalysis:
    """The Phase 4 analysis, which must have nothing at all to report."""
    analysis = analyze_design(design)
    assert [i.message for i in analysis.report.issues] == []
    return analysis


def two_rooms(*openings: Raw) -> Raw:
    """Living and bedroom side by side, the bedroom 1 m shallower."""
    return {
        "rooms": [
            room("a", "A", "living", 0, 0, 4000, 5000),
            room("b", "B", "bedroom", 4000, 0, 3500, 4000),
        ],
        "openings": [entrance("a"), door("b", "a"), *openings],
    }


def local(wall: Wall) -> tuple[float, float, float, float]:
    """The wall in envelope coordinates (``site()`` puts the origin at 1615, 3115)."""
    return (wall.start.x - 1615, wall.start.y - 3115, wall.end.x - 1615, wall.end.y - 3115)


# --- the whole house --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("arrangement", "raw_site"),
    [
        (house(), site()),
        (house(), rotated_site(90, 0)),
        (house_with_parking(), rotated_site(25, 40)),
        (house_with_parking(), rotated_site(-137.3, 300)),
    ],
)
def test_a_house_has_nothing_for_phase_4_to_report(arrangement: Raw, raw_site: Raw) -> None:
    design = build(arrangement, make_request(raw_site))
    analysis = clean(design)
    assert analysis.circulation.unreachable_room_ids == []
    floor = ground(design)
    assert {r.id for r in floor.rooms} == {r["id"] for r in arrangement["rooms"]}
    assert len(floor.openings) == len(arrangement["openings"])
    assert not any(w.load_bearing for w in floor.walls)
    # The plot, its roads and true north are the request's, untouched.
    assert design.site == make_request(raw_site).inputs.site
    assert load_document(design.model_dump(mode="json", by_alias=True)) == design


def test_the_house_meets_its_programme_in_m2() -> None:
    result = evaluate_candidate(
        normalize_requirements(make_request().inputs), Candidate(id="c", design=build(house()))
    )
    assert result.feasible, [c.message for c in result.hard_violations]


def test_openings_connect_what_the_arrangement_says() -> None:
    design = build(house())
    connects = [sorted(o.connects) for o in clean(design).floors[0].openings]
    wanted = [sorted([o["roomId"], o.get("to", "outside")]) for o in house()["openings"]]
    assert sorted(connects) == sorted(wanted)
    [main] = [o for o in ground(design).openings if o.door and o.door.is_main_entrance]
    wall = next(w for w in ground(design).walls if w.id == main.wall_id)
    assert wall.kind == "exterior"
    assert local(wall) == (0, 0, 8770, 0)  # the front, towards the road
    assert main.offset_mm == 3600


# --- walls ------------------------------------------------------------------------------------


def test_neighbours_share_one_wall_and_outside_walls_run_through() -> None:
    floor = ground(build(two_rooms()))
    walls = {local(w): (w.kind.value, w.thickness_mm) for w in floor.walls}
    assert walls == {
        (0, 0, 7500, 0): ("exterior", 230),  # one front wall for both rooms
        (0, 5000, 4000, 5000): ("exterior", 230),
        (4000, 4000, 7500, 4000): ("exterior", 230),
        (0, 0, 0, 5000): ("exterior", 230),
        (4000, 0, 4000, 4000): ("interior", 115),  # shared, once
        (4000, 4000, 4000, 5000): ("exterior", 230),  # the same line, now outside
        (7500, 0, 7500, 4000): ("exterior", 230),
    }
    assert len(floor.walls) == len(walls)


def test_rooms_and_walls_hold_identical_coordinates_on_a_rotated_plot() -> None:
    floor = ground(build(house(), make_request(rotated_site(33.3, 0))))
    corners = {(p.x, p.y) for r in floor.rooms for p in r.boundary}
    for w in floor.walls:
        assert {(w.start.x, w.start.y), (w.end.x, w.end.y)} <= corners


def test_clear_area_is_exact_where_a_side_is_partly_outside() -> None:
    # A's right side: 4 m behind a 115 mm wall, then 1 m behind a 230 mm one.
    analysis = clean(build(two_rooms()))
    a = next(r for r in analysis.floors[0].rooms if r.id == "a")
    regained = 57.5 * (4000 - 115)  # beside the thinner wall
    assert a.clear.area_mm2 == pytest.approx((4000 - 230) * (5000 - 230) + regained, abs=1)


def test_crossing_walls_are_split_where_they_meet() -> None:
    cells = [(0, 0), (4000, 0), (0, 4000), (4000, 4000)]
    rooms = [room(f"r{i}", f"R{i}", "study", x, y, 4000, 4000) for i, (x, y) in enumerate(cells)]
    doors = [door("r1", "r0"), door("r2", "r0"), door("r3", "r2"), entrance("r0")]
    design = build({"rooms": rooms, "openings": doors})
    clean(design)
    interior = sorted(local(w) for w in ground(design).walls if w.kind == "interior")
    assert interior == [(0, 4000, 8000, 4000), (4000, 0, 4000, 4000), (4000, 4000, 4000, 8000)]


def test_parking_is_open_to_the_outside_but_walled_from_the_house() -> None:
    parking = room("p", "Parking", "parking", 4000, 0, 3500, 4000)
    arrangement = two_rooms()
    arrangement["rooms"][1] = parking
    arrangement["openings"] = [entrance("a"), door("a", "p")]
    design = build(arrangement)
    clean(design)
    walls = {local(w): (w.kind.value, w.thickness_mm) for w in ground(design).walls}
    assert walls[4000, 0, 4000, 4000] == ("interior", 230)
    assert len(walls) == 5  # A's four sides, the right one in two parts


def test_custom_wall_thicknesses_are_used() -> None:
    request = make_request(
        defaults={"exteriorWallThicknessMm": 300, "interiorWallThicknessMm": 150}
    )
    design = build(two_rooms(), request)
    clean(design)
    assert {w.thickness_mm for w in ground(design).walls} == {300, 150}
    assert design.building.defaults == request.defaults


# --- openings ---------------------------------------------------------------------------------


def test_an_opening_without_an_offset_is_centred_between_the_joining_walls() -> None:
    design = build(two_rooms(window("b", "right", 1000)))
    o = next(o for o in ground(design).openings if o.kind == "window")
    # 4,000 mm side, 115 mm taken by a joining wall at each end.
    assert o.offset_mm == (4000 - 1000) / 2
    assert (o.sill_height_mm, o.height_mm) == (900, 1200)


def test_offsets_run_from_the_left_or_front_end_of_the_rooms_own_side() -> None:
    design = build(two_rooms(window("b", "front", 1000, offsetMm=500)))
    o = next(o for o in ground(design).openings if o.kind == "window")
    assert o.offset_mm == 4000 + 500  # on the one front wall, which starts at A


@pytest.mark.parametrize(
    ("first", "second", "swing"),
    [("b", "a", "right"), ("a", "b", "left")],  # the shared wall runs to the rear; A is left
)
def test_doors_swing_into_their_room(first: str, second: str, swing: str) -> None:
    arrangement = two_rooms()
    arrangement["openings"][1] = door(first, second)
    o = next(o for o in ground(build(arrangement)).openings if not o.door.is_main_entrance)  # pyright: ignore
    assert o.door is not None and o.door.swing_side == swing


@pytest.mark.parametrize(("offset", "hinge"), [(200, "start"), (2900, "end")])
def test_doors_hang_from_the_nearer_corner(offset: int, hinge: str) -> None:
    arrangement = two_rooms()
    arrangement["openings"][1]["offsetMm"] = offset
    o = next(o for o in ground(build(arrangement)).openings if not o.door.is_main_entrance)  # pyright: ignore
    assert o.door is not None and o.door.hinge_end == hinge


def test_openings_may_touch_the_joining_wall_but_not_enter_it() -> None:
    # B's front side is 3,500 mm: 57.5 mm of it is behind the wall to A, 115 mm at the corner.
    for offset, fits in ((58, True), (57, False), (2385, True), (2386, False)):
        arrangement = two_rooms(window("b", "front", 1000, offsetMm=offset))
        if fits:
            assert analyze_design(build(arrangement)).report.summary.errors == 0
        else:
            assert codes(arrangement) == ["opening_does_not_fit"]


def test_a_refused_opening_says_where_it_would_fit_on_its_own_side() -> None:
    with pytest.raises(ArrangementError, match=r"offset 57 mm.* from 57\.5 to 3385 mm"):
        build(two_rooms(window("b", "front", 1000, offsetMm=57)))


# --- refusals ---------------------------------------------------------------------------------


def codes(arrangement: Raw) -> list[str]:
    with pytest.raises(ArrangementError) as caught:
        build(arrangement)
    assert all(r.message in str(caught.value) for r in caught.value.reasons)
    assert not any(r.proves_infeasible for r in caught.value.reasons)
    return [r.code.removeprefix("arrangement.") for r in caught.value.reasons]


@pytest.mark.parametrize(
    ("code", "change"),
    [
        ("duplicate_id", {"id": "a"}),
        ("reserved_id", {"id": "gen-wall-L0-1"}),
        ("unsupported_room_type", {"type": "balcony"}),
        ("outside_envelope", {"widthMm": 4771}),
        ("outside_envelope", {"depthMm": 13271}),
        ("rooms_overlap", {"xMm": 3999}),
        ("narrow_gap", {"xMm": 4001}),
        ("narrow_gap", {"xMm": 4229}),
    ],
)
def test_rooms_that_cannot_be_walled_are_refused(code: str, change: Raw) -> None:
    arrangement = two_rooms()
    arrangement["rooms"][1].update(change)
    assert codes(arrangement) == [code]


@pytest.mark.parametrize(
    ("code", "opening"),
    [
        ("unknown_room", door("a", "cellar")),
        ("no_shared_wall", door("a", "c")),  # they meet only at a corner
        ("no_shared_wall", window("a", "right", offsetMm=100) | {"roomId": "b", "side": "left"}),
        ("no_wall", door("p", "outside", side="rear")),
        ("opening_does_not_fit", window("b", "right", 3771)),
        ("opening_does_not_fit", window("b", "right", 1000, offsetMm=3000)),
        ("opening_does_not_fit", window("a", "right", 1000, offsetMm=0)),  # B is there
        ("opening_too_tall", window("b", "right", sillMm=1801)),
        ("openings_overlap", window("a", "front", 900, offsetMm=1000)),
    ],
)
def test_openings_that_cannot_be_built_are_refused_not_dropped(code: str, opening: Raw) -> None:
    arrangement = two_rooms(opening)
    arrangement["rooms"] += [
        room("c", "C", "study", 4000, 5000, 3000, 3000),
        room("p", "Parking", "parking", 0, 5000, 4000, 3000),
    ]
    assert codes(arrangement) == [code]


def test_exactly_one_main_entrance() -> None:
    none, two = two_rooms(), two_rooms(entrance("b"))
    none["openings"].pop(0)
    assert codes(none) == codes(two) == ["main_entrance"]


@pytest.mark.parametrize(
    "change",
    [{"side": None}, {"to": "b"}, {"kind": "window", "sillMm": 900}, {"sillMm": 100}],
)
def test_contradictory_openings_are_refused(change: Raw) -> None:
    arrangement = two_rooms()
    arrangement["openings"][0].update(change)
    with pytest.raises(ValidationError):
        build(arrangement)


@pytest.mark.parametrize(
    ("depth", "refused"), [(4887, True), (4886, False), (5113, True), (5114, False)]
)
def test_rooms_slightly_out_of_line_are_refused(depth: int, refused: bool) -> None:
    arrangement = two_rooms()  # A is 5,000 mm deep
    arrangement["rooms"][1]["depthMm"] = depth
    if refused:
        assert set(codes(arrangement)) == {"walls_collide"}
    else:
        clean(build(arrangement))


def test_walls_meeting_beside_a_thickness_change_are_refused() -> None:
    """C and D meet 10 mm from where the wall on their left turns into a thicker one."""
    arrangement = two_rooms()
    arrangement["rooms"] = [
        room("a", "A", "living", 0, 0, 4000, 4010),
        room("b", "B", "bedroom", 4000, 0, 3500, 4000),
        room("d", "D", "study", 4000, 4000, 3500, 3000),
    ]
    assert codes(arrangement) == ["walls_collide"]


def test_an_out_of_line_wall_beside_open_parking_is_refused() -> None:
    arrangement = two_rooms()
    arrangement["rooms"] = [
        room("a", "A", "living", 0, 0, 4000, 2070),
        room("b", "Parking", "parking", 4000, 0, 3500, 2095),
        room("d", "D", "study", 4000, 2095, 3500, 3000),
    ]
    assert set(codes(arrangement)) == {"walls_collide"}


def test_every_problem_is_reported_at_once() -> None:
    arrangement = two_rooms(door("a", "cellar"), window("b", "right", 9000))
    assert codes(arrangement) == ["unknown_room", "opening_does_not_fit"]


def test_more_floors_or_rooms_than_supported_are_refused() -> None:
    with pytest.raises(ArrangementError, match="only one is supported"):
        build(house(), make_request(floors=2))
    with pytest.raises(ArrangementError, match="the limit is 6"):
        build(house(), make_request(limits={"maxRoomsPerFloor": 6}))


# --- determinism ------------------------------------------------------------------------------


def test_input_order_does_not_matter() -> None:
    expected = build(house()).model_dump_json()
    for seed in range(5):
        shuffled = house()
        random.Random(seed).shuffle(shuffled["rooms"])  # noqa: S311
        random.Random(seed).shuffle(shuffled["openings"])  # noqa: S311
        assert build(shuffled).model_dump_json() == expected


def test_output_is_identical_in_every_process_and_input_is_untouched() -> None:
    code = (
        "from tests.generation.arrangements import *\n"
        "r = make_request(rotated_site(25, 40))\n"
        "print(build(house_with_parking(), r).model_dump_json())"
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
    request, arrangement = make_request(), Arrangement.model_validate(house())
    before = request.model_copy(deep=True), arrangement.model_copy(deep=True)
    realiser.realise(request, envelope_of(request), arrangement)
    assert (request, arrangement) == before


# --- any layout -------------------------------------------------------------------------------

column = st.tuples(
    st.integers(1600, 2900), st.lists(st.integers(1600, 4300), min_size=1, max_size=3)
)


@settings(max_examples=150, deadline=None)
@given(
    columns=st.lists(column, min_size=1, max_size=3),
    degrees=st.floats(-180, 180),
    north=st.floats(0, 359),
)
def test_any_staggered_layout_is_free_of_errors_gaps_and_stray_walls(
    columns: list[tuple[int, list[int]]], degrees: float, north: float
) -> None:
    """Columns of rooms with unrelated depths: tees, steps and offsets of any size."""
    rooms: list[Raw] = []
    openings: list[Raw] = [entrance("r0-0")]
    x = 0
    for i, (width, depths) in enumerate(columns):
        y = 0
        for j, depth in enumerate(depths):
            rooms.append(room(f"r{i}-{j}", f"R{i}{j}", "study", x, y, width, depth))
            if j:
                openings.append(door(f"r{i}-{j}", f"r{i}-{j - 1}"))
            y += depth
        openings.append(window(f"r{i}-{len(depths) - 1}", "rear", 900))
        if i:
            first = min(depths[0], columns[i - 1][1][0])
            openings.append(door(f"r{i}-0", f"r{i - 1}-0", offsetMm=(first - 900) // 2))
        x += width
    request = make_request(rotated_site(degrees, north))
    arrangement: Raw = {"rooms": rooms, "openings": openings}
    try:
        design = build(arrangement, request)
    except ArrangementError as refused:
        assert {r.code for r in refused.reasons} == {"arrangement.walls_collide"}
        # Not refused for nothing: Phase 4 finds the collision when it is built anyway.
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(realiser, "check_walls", lambda *_: [])  # pyright: ignore
            issues = analyze_design(build(arrangement, request)).report.issues
        assert "wall.footprint_overlap" in {i.rule_id for i in issues}
        return
    analysis = analyze_design(design)
    assert analysis.report.summary.errors == 0, [i.message for i in analysis.report.issues]
    assert not {i.rule_id for i in analysis.report.issues} - {"opening.short_wall_segment"}
    assert analysis.circulation.unreachable_room_ids == []
    [floor] = analysis.floors
    assert all(r.wall_coverage_ratio == 1 for r in floor.rooms)
    # No gaps or overlaps: the outline holds exactly the rooms asked for.
    total = sum(r.centreline.area_mm2 for r in floor.rooms)
    assert total == pytest.approx(sum(r["widthMm"] * r["depthMm"] for r in rooms), abs=50)

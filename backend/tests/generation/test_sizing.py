"""Room sizing, Stage 3: minimums, usable space, relaxation and its report."""

import json
from collections.abc import Callable
from typing import Any

import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

from app.engines.generation import (
    PLANNING_DEFAULTS,
    CombinedType,
    DesignPreferences,
    Priority,
    Programme,
    SizeKind,
    Source,
    normalize_requirements,
)
from app.engines.generation.layout.measure import (
    longest_side,
    narrowest,
    rectangle_fits,
    widest,
)
from app.engines.generation.layout.minimums import FUNCTIONAL_MINIMUMS, parking_bays
from app.engines.generation.layout.models import SizeRelaxation
from app.engines.generation.layout.sizing import (
    RoomDemand,
    RoomSizes,
    SizeReport,
    corridor,
    relax,
    report_sizes,
    size_rooms,
)
from app.engines.generation.scoring import Candidate, evaluate_candidate
from app.engines.geometry import analyze_design
from app.engines.geometry import polygon as pg
from app.schemas.design.models import DesignDocument, RoomType
from app.schemas.requirements import ParkingRequirement
from tests.generation.arrangements import (
    GROUND,
    build,
    entrance,
    make_request,
    room,
    sized_house,
)
from tests.generation.candidates import programme
from tests.geometry.builders import Raw, rect, site, wall

XY = tuple[float, float]
CORRIDOR = "gen-corridor-L0-1"
NO_PARKING = ParkingRequirement(cars=0)


def sizes_of(prog: Programme, room_id: str, parking: ParkingRequirement = NO_PARKING) -> RoomSizes:
    return next(r for r in size_rooms(prog, parking) if r.room_id == room_id)


def never(_: list[RoomDemand]) -> bool:
    return False


def living(priority: str, **sizes: float) -> RoomSizes:
    pref = {"roomType": "living", "priority": priority, **sizes}
    return sizes_of(programme({"dining": "none"}, {"sizes": [pref]}), "living-1")


def wants(
    rooms: list[RoomSizes], accept: Callable[[list[RoomDemand]], bool]
) -> list[list[RoomDemand]]:
    """Every demand ``relax`` asks for, in order."""
    seen: list[list[RoomDemand]] = []

    def attempt(demands: list[RoomDemand]) -> bool | None:
        seen.append(demands)
        return True if accept(demands) else None

    relax(rooms, attempt)
    return seen


# --- the approved table --------------------------------------------------------------------


def test_functional_minimums_are_the_approved_ones() -> None:
    assert {t.value: (m.width_mm, m.depth_mm) for t, m in FUNCTIONAL_MINIMUMS.items()} == {
        "living": (3000, 3500),
        "living_with_dining": (3000, 5300),
        "dining": (2400, 2400),
        "kitchen": (1800, 2700),
        "kitchen_with_dining": (2400, 4500),
        "master_bedroom": (3000, 3300),
        "bedroom": (2700, 3150),
        "guest_bedroom": (2700, 3150),
        "children_bedroom": (2400, 3100),
        "bathroom": (1200, 2100),
        "toilet": (900, 1300),
        "pooja": (900, 1350),
        "study": (1800, 2100),
        "utility": (1300, 1500),
        "store": (1100, 1200),
        "foyer": (1200, 1500),
        "balcony": (900, 1500),
        "other": (1800, 2000),
    }
    assert {t for t, m in FUNCTIONAL_MINIMUMS.items() if m.uncertain} == {
        RoomType.KITCHEN,
        CombinedType.KITCHEN_WITH_DINING,
        RoomType.POOJA,
        RoomType.OTHER,
    }


def test_every_default_can_shrink_to_its_functional_minimum() -> None:
    assert FUNCTIONAL_MINIMUMS.keys() == PLANNING_DEFAULTS.keys()
    for kind, (width, area, target) in PLANNING_DEFAULTS.items():
        minimum = FUNCTIONAL_MINIMUMS[kind]
        assert minimum.width_mm <= width and minimum.area_m2 <= area <= target, kind


@pytest.mark.parametrize(
    ("cars", "bikes", "bays"),
    [
        (1, 0, (2700, 5400)),
        (2, 0, (5400, 5400)),  # side by side: neither car blocks the other
        (1, 1, (3900, 5400)),
        (1, 3, (5100, 5400)),
        (0, 2, (2400, 2000)),
    ],
)
def test_parking_holds_a_bay_for_every_vehicle(
    cars: int, bikes: int, bays: tuple[int, int]
) -> None:
    assert parking_bays(cars, bikes) == bays


def test_parking_never_gives_way() -> None:
    parking = ParkingRequirement(cars=2)
    prog = programme({"parking": {"cars": 2}})
    for demands in wants(size_rooms(prog, parking), never):
        bay = next(d for d in demands if d.room_id == "parking-1")
        assert (bay.min_width_mm, bay.depth_mm) == (5400, 5400)
        assert bay.min_area_m2 == pytest.approx(29.16)


# --- usable space --------------------------------------------------------------------------


def l_shape(a: float, b: float, cut_a: float, cut_b: float) -> list[XY]:
    """a x b with the rear right corner cut away."""
    return [(0, 0), (a, 0), (a, b - cut_b), (a - cut_a, b - cut_b), (a - cut_a, b), (0, b)]


def corners(raw: list[Raw]) -> list[XY]:
    return [(p["x"], p["y"]) for p in raw]


def test_a_rectangle_fits_exactly_and_not_two_millimetres_over() -> None:
    outline = corners(rect(0, 0, 3000, 3500))
    assert rectangle_fits(outline, 3000, 3500)
    assert rectangle_fits(outline, 3500, 3000)  # either way round
    assert not rectangle_fits(outline, 3002, 3500)
    assert not rectangle_fits(outline, 3000, 3502)


def test_a_thin_l_shape_has_the_bounding_box_but_not_the_space() -> None:
    thin = l_shape(4000, 4000, 3000, 3000)  # two arms, 1 m wide
    x1, y1, x2, y2 = pg.bounding_box(thin)
    assert rectangle_fits(corners(rect(x1, y1, x2, y2)), 3000, 3500)
    assert not rectangle_fits(thin, 3000, 3500)
    assert widest(thin, 3500) == 1000
    assert longest_side(thin) == 4000  # with no depth asked for, an arm is enough
    roomy = l_shape(5000, 4000, 1500, 1000)
    assert rectangle_fits(roomy, 3000, 3500)
    assert widest(roomy, 3500) == 4000  # 4 m wide, 3.5 m deep: not a square
    assert widest(roomy, 3600) == 3500


def test_rooms_with_sloping_sides() -> None:
    triangle: list[XY] = [(0, 0), (4000, 0), (0, 4000)]
    assert rectangle_fits(triangle, 1990, 1990)
    assert not rectangle_fits(triangle, 2100, 2100)
    tapered: list[XY] = [(0, 0), (4000, 0), (3000, 5000), (0, 5000)]
    assert rectangle_fits(tapered, 3000, 5000)
    assert not rectangle_fits(tapered, 3100, 5000)
    assert rectangle_fits(tapered, 3400, 2900)
    assert widest(tapered, 3000) == pytest.approx(5000, abs=1)
    assert widest(tapered, 4000) == pytest.approx(3200, abs=1)
    assert widest(tapered, 6000) == pytest.approx(3333, abs=1)  # nothing that deep: a square
    assert longest_side(tapered) == pytest.approx(5099, abs=1)  # along the sloping side
    for outline in (triangle, tapered):
        assert rectangle_fits(pg.rotate(outline, 33), 1900, 1900)


def test_a_room_with_many_corners_gives_the_same_answer_by_searching() -> None:
    steps = 12  # 26 corners: 300 mm steps down from the rear left
    outline: list[XY] = [(0, 0), (steps * 300, 0)]
    for i in range(steps, 0, -1):
        outline += [(i * 300, 2000 + (steps - i) * 300), ((i - 1) * 300, 2000 + (steps - i) * 300)]
    outline = [p for i, p in enumerate(outline) if i not in pg.collinear_vertices(outline)]
    assert len(outline) > 16 and pg.is_simple(outline)
    assert longest_side(outline) == pytest.approx(5300, abs=1)
    assert widest(outline, 2000) == pytest.approx(3600, abs=1)


def test_a_corridor_is_as_wide_as_its_narrowest_part() -> None:
    assert narrowest(corners(rect(0, 0, 900, 8000))) == 900
    # An L-shaped corridor is as wide as its arms.
    assert narrowest(l_shape(6000, 5000, 4900, 3900)) == pytest.approx(1100, abs=1)
    # One wide end does not make up for a 600 mm neck.
    neck: list[XY] = [
        (0, 0), (3000, 0), (3000, 700), (5000, 700), (5000, 0), (6000, 0),
        (6000, 2000), (5000, 2000), (5000, 1300), (3000, 1300), (3000, 2000), (0, 2000),
    ]  # fmt: skip
    assert narrowest(neck) == pytest.approx(600, abs=1)


def stepped(width: int, length: int, step: int, deep: int, at: int = 0) -> list[XY]:
    """A corridor with a block ``step`` wide and ``deep`` long standing on its left side,
    ``at`` from the front end."""
    front: list[XY] = [(step, at), (0, at), (0, 0)] if at else [(step, 0)]
    rear: list[XY] = [(width, 0), (width, length), (0, length)]
    return [*front, *rear, (0, at + deep), (step, at + deep)]


@pytest.mark.parametrize("width", [900, 1165])
@pytest.mark.parametrize("turn", [0, 90, 33])
def test_a_small_step_in_the_end_wall_does_not_narrow_a_corridor(width: int, turn: float) -> None:
    for step in (60, width // 2, width - 60):  # thicker wall over part of the end
        outline = pg.rotate(stepped(width, 6000, step, 58), turn)
        assert narrowest(outline) == pytest.approx(width, abs=1)


@pytest.mark.parametrize(
    ("deep", "at"),
    [(3000, 1500), (58, 3000), (58, 1000), (400, 0)],
    ids=["long narrow stretch", "thin pinch on the way", "pinch near the end", "deep end"],
)
def test_a_step_that_narrows_the_way_still_counts(deep: int, at: int) -> None:
    assert narrowest(stepped(1000, 6000, 200, deep, at)) == pytest.approx(800, abs=1)


def test_an_undersized_corridor_is_undersized_with_or_without_a_step() -> None:
    assert narrowest(corners(rect(0, 0, 850, 6000))) == 850
    assert narrowest(stepped(850, 6000, 300, 58)) == pytest.approx(850, abs=1)


_MM = st.integers(800, 6000)


@settings(max_examples=150, deadline=None)
# Two shapes for which Shapely's overlay alone gives the wrong answer, one each way.
@example(a=1332, b=1330, part=(0.5, 0.25), w=800, d=800, degrees=0.4999059302050699)
@example(a=5200, b=3300, part=(0.5, 0.646), w=5000, d=2300, degrees=10)
@given(a=_MM, b=_MM, part=st.tuples(st.floats(0.1, 0.9), st.floats(0.1, 0.9)), w=_MM, d=_MM,
       degrees=st.floats(-180, 180))  # fmt: skip
def test_fitting_in_any_l_shape_matches_the_formula(
    a: int, b: int, part: tuple[float, float], w: int, d: int, degrees: float
) -> None:
    cut_a, cut_b = round(a * part[0]), round(b * part[1])
    boxes = [(a - cut_a, b), (a, b - cut_b)]  # the two largest rectangles in an L
    spare = max(min(x - p, y - q) for x, y in boxes for p, q in ((w, d), (d, w)))
    if abs(spare) <= 2:
        return  # within tolerance: either answer is right
    outline = pg.rotate(l_shape(a, b, cut_a, cut_b), degrees)
    assert rectangle_fits(outline, w, d) is (spare > 0)


def test_a_thin_l_shaped_bedroom_is_caught_by_the_default_width_and_the_size_check() -> None:
    """4 x 4 m overall, but only 1 m arms: the bounding box would pass both."""
    outline = l_shape(4230, 4230, 3000, 3000)  # 1 m arms inside the walls
    walls = [wall(f"w{i}", p, q, "exterior") for i, (p, q) in enumerate(pg.edges(outline))]
    boundary = [{"x": x, "y": y} for x, y in outline]
    bedroom = {"id": "master_bedroom-1", "name": "M", "type": "master_bedroom"}
    design = DesignDocument.model_validate(
        {
            "schemaVersion": "1.0.0",
            "metadata": {"name": "L", "provenance": "manual"},
            "site": site(),
            "building": {
                "floors": [
                    {**GROUND, "id": "f", "rooms": [{**bedroom, "boundary": boundary}],
                     "walls": walls}
                ]
            },
        }
    )  # fmt: skip
    prog = programme({"dining": "none"})
    checks = evaluate_candidate(prog, Candidate(id="c", design=design)).checks
    width = next(c for c in checks if c.rule_id == "size.min_width")
    assert not width.met and "clear width 1000 mm" in width.message
    report = report_sizes([sizes_of(prog, "master_bedroom-1")], analyze_design(design))
    [failure] = [f for f in report.failures if f.code == "sizing.too_small"]
    assert "3000 x 3300 mm" in failure.message and "usable width of 1000 mm" in failure.message


# --- what is asked for, and in which order it gives way --------------------------------------


def test_defaults_are_asked_for_first_then_give_way_in_equal_steps() -> None:
    rooms = [sizes_of(programme({"dining": "none"}), "living-1")]
    asked = [(d.min_width_mm, d.min_area_m2) for [d] in wants(rooms, never)]
    assert asked == [
        (3600, 18),  # the target
        (3600, 14),  # the default minimum
        (3450, 13.125),
        (3300, 12.25),
        (3150, 11.375),
        (3000, 10.5),  # the functional minimum, and no further
    ]


def test_order_is_defaults_then_optional_then_strong_and_mandatory_never() -> None:
    prog = programme(
        {"dining": "separate"},
        {
            "sizes": [
                {"roomType": "living", "minAreaM2": 20, "priority": "strong"},
                {"roomType": "kitchen", "minAreaM2": 12, "priority": "optional"},
                {"roomType": "dining", "minAreaM2": 13, "priority": "mandatory"},
            ]
        },
    )
    asked = [
        {d.room_id: d.min_area_m2 for d in demands}
        for demands in wants(size_rooms(prog, NO_PARKING), never)
    ]
    first_cut = {
        rid: next((i for i, d in enumerate(asked) if d[rid] < asked[0][rid]), None)
        for rid in asked[0]
    }
    assert first_cut["master_bedroom-1"] == 1
    assert first_cut["kitchen-1"] == 6 and first_cut["living-1"] == 10
    assert first_cut["dining-1"] is None
    # Each tier is at its smallest before the next one starts.
    assert asked[6]["master_bedroom-1"] == asked[-1]["master_bedroom-1"] == 9.9
    assert asked[10]["kitchen-1"] == asked[-1]["kitchen-1"] == 4.86
    assert asked[-1]["living-1"] == 10.5 and len(asked) == 14


def test_a_mandatory_width_is_asked_for_on_one_side_only() -> None:
    for [demand] in wants([living("mandatory", minWidthMm=5000)], never):
        assert demand.side_mm == 5000
        # Apart from it, only the functional rectangle: no depth goes with the 5,000 mm.
        assert (demand.min_width_mm, demand.depth_mm) == (3000, 3500)


def test_a_mandatory_target_is_kept_exactly_and_a_maximum_is_a_limit() -> None:
    for [d] in wants([living("mandatory", targetAreaM2=16)], never):
        assert (d.min_area_m2, d.max_area_m2) == (16, 16)
    for [d] in wants([living("optional", maxAreaM2=15)], never):
        assert d.max_area_m2 == 15 and d.min_area_m2 <= 15  # the default target makes way


def test_sizes_that_contradict_a_maximum_make_way_before_other_rooms_shrink() -> None:
    prog = programme(
        {"customRooms": [{"name": "Gym", "approxAreaSqm": 12}]},
        {"sizes": [{"roomType": "other", "maxAreaM2": 8, "priority": "mandatory"}]},
    )
    [first] = wants(size_rooms(prog, NO_PARKING), lambda demands: True)
    gym = next(d for d in first if d.room_id == "custom-1")
    assert (gym.min_area_m2, gym.max_area_m2) == (8, 8)


def test_an_optional_maximum_gives_way_to_the_vehicles() -> None:
    pref = {"sizes": [{"roomType": "parking", "maxAreaM2": 10, "priority": "optional"}]}
    prog = programme({"parking": {"cars": 1}}, pref)
    rooms = sizes_of(prog, "parking-1", ParkingRequirement(cars=1))
    assert rooms.max_area_m2 is None and rooms.min_area_m2 == pytest.approx(14.58)
    pref["sizes"][0]["priority"] = "mandatory"
    kept = sizes_of(programme({"parking": {"cars": 1}}, pref), "parking-1", ParkingRequirement())
    assert kept.max_area_m2 == 10  # contradictory: nothing can fit, nothing is bent


def test_a_size_below_the_minimum_is_kept_and_warned_about() -> None:
    for priority in Priority:
        room = living(priority.value, maxAreaM2=8)
        assert room.min_area_m2 == 8 and room.max_area_m2 == 8
        assert room.min_width_mm * (room.depth_mm or 0) == pytest.approx(8e6)  # same proportions
        [warning] = room.warnings
        assert (warning.requested, warning.suggested_minimum) == (8, 10.5)
        assert warning.priority is priority and "Your size is kept" in warning.message
    [narrow] = living("mandatory", minWidthMm=2500).warnings
    assert narrow.kind is SizeKind.MIN_WIDTH_MM and narrow.suggested_minimum == 3000
    assert living("mandatory", minWidthMm=3000, minAreaM2=10.5).warnings == ()


def test_only_what_is_needed_gives_way() -> None:
    """Space for 40 m²: the bedroom's strong size stays, the rest shares the loss."""
    prog = programme(
        {"dining": "none"},
        {"sizes": [{"roomType": "master_bedroom", "minAreaM2": 16, "priority": "strong"}]},
    )
    rooms = size_rooms(prog, NO_PARKING)

    def attempt(demands: list[RoomDemand]) -> float | None:
        total = sum(d.min_area_m2 for d in demands)
        return total if total <= 40 else None

    found = relax(rooms, attempt)
    assert found is not None
    total, demands = found
    assert total == sum(d.min_area_m2 for d in demands) <= 40
    by_id = {d.room_id: d for d in demands}
    assert by_id["master_bedroom-1"].min_area_m2 == 16
    assert all(d.min_width_mm == PLANNING_DEFAULTS[r.type][0]
               for d, r in zip(demands, prog.rooms, strict=True))  # fmt: skip
    # No single size can be put back to the target without running out of space.
    for d, r in zip(demands, prog.rooms, strict=True):
        target = max(PLANNING_DEFAULTS[r.type][2], d.min_area_m2)
        assert target == d.min_area_m2 or total - d.min_area_m2 + target > 40


_AREA = st.floats(1, 40).map(lambda v: round(v, 1))
_PREF = st.fixed_dictionaries(
    {"priority": st.sampled_from(["mandatory", "strong", "optional"])},
    optional={"minAreaM2": _AREA, "targetAreaM2": _AREA, "maxAreaM2": _AREA,
              "minWidthMm": st.integers(800, 6000)},
).filter(lambda p: len(p) > 1)  # fmt: skip


@settings(max_examples=150, deadline=None)
@given(
    prefs=st.dictionaries(st.sampled_from(["living", "kitchen", "bathroom", "other"]), _PREF),
    space=st.floats(10, 90),
)
def test_relaxation_respects_every_limit_for_any_preferences(
    prefs: dict[str, Raw], space: float
) -> None:
    prog = programme(
        {"customRooms": [{"name": "Gym", "approxAreaSqm": 2}]},
        {"sizes": [{"roomType": t, **p} for t, p in prefs.items()]},
    )
    rooms = size_rooms(prog, NO_PARKING)
    calls: list[list[RoomDemand]] = []

    def attempt(demands: list[RoomDemand]) -> bool | None:
        calls.append(demands)
        return True if sum(d.min_area_m2 for d in demands) <= space else None

    found = relax(rooms, attempt)
    for demands in calls:
        for r, d in zip(rooms, demands, strict=True):
            assert d.min_area_m2 >= r.min_area_m2 and d.min_width_mm >= r.min_width_mm
            for t in next(p for p in prog.rooms if p.id == r.room_id).sizes:
                if t.priority is not Priority.MANDATORY:
                    continue
                if t.kind is SizeKind.MIN_WIDTH_MM:
                    assert d.side_mm >= t.value
                elif t.kind is SizeKind.MAX_AREA_M2:
                    assert d.max_area_m2 is not None and d.max_area_m2 <= t.value
                else:
                    assert d.min_area_m2 >= t.value
    assert len(calls) <= 14 + 4 * sum(len(r.sizes) for r in rooms)
    if found is None:  # only when the smallest sizes allowed do not fit either
        assert sum(d.min_area_m2 for d in calls[-1]) > space
    again = list(calls)
    calls.clear()
    assert relax(rooms, attempt) == found and calls == again


# --- built designs -------------------------------------------------------------------------


def sized(
    width: int, depth: int, preferences: Raw | None = None
) -> tuple[Programme, DesignDocument, SizeReport]:
    request = make_request(site(width, depth))
    prefs = DesignPreferences.model_validate(preferences or {})
    request.inputs.preferences = prefs
    design, rooms = sized_house(request)
    return (
        normalize_requirements(request.inputs),
        design,
        report_sizes(rooms, analyze_design(design)),
    )


def test_a_roomy_plot_needs_no_relaxation() -> None:
    _, design, report = sized(14000, 20000)
    assert analyze_design(design).report.issues == []
    assert (report.failures, report.relaxations, report.warnings) == ([], [], [])


@pytest.mark.parametrize(("width", "depth"), [(12000, 17000), (13500, 12800)])
def test_a_tight_plot_relaxes_defaults_and_reports_each_one(width: int, depth: int) -> None:
    prog, design, report = sized(width, depth)
    analysis = analyze_design(design)
    assert analysis.report.issues == [] and report.failures == []
    assert report.relaxations
    clear = {r.id: r.clear for r in analysis.floors[0].rooms}
    for r in report.relaxations:
        assert r.source is Source.DEFAULT and r.priority is Priority.OPTIONAL
        built = clear[r.room_id]
        assert r.final == (built.width_mm if r.kind is SizeKind.MIN_WIDTH_MM else built.area_m2)
        assert r.lowest_allowed is not None and r.lowest_allowed <= r.final < r.original
    # M2 marks down exactly the sizes that fell short, so a relaxed room costs score.
    score = evaluate_candidate(prog, Candidate(id="c", design=design))
    assert score.feasible
    short = {
        (c.room_ids[0], c.rule_id.removeprefix("size."))
        for c in score.unmet
        if c.rule_id in ("size.min_width", "size.min_area")
    }
    assert short == {
        (r.room_id, r.kind.value.removesuffix("_mm").removesuffix("_m2"))
        for r in report.relaxations
        if r.kind is not SizeKind.TARGET_AREA_M2 and r.room_id != CORRIDOR
    }
    assert all(c.satisfaction < 1 for c in score.unmet)


def test_a_mandatory_size_is_kept_at_the_expense_of_defaults() -> None:
    prefs = {"sizes": [{"roomType": "bedroom", "minWidthMm": 7000, "priority": "mandatory"}]}
    prog, design, report = sized(12000, 17000, preferences=prefs)
    clear = {r.id: r.clear for r in analyze_design(design).floors[0].rooms}
    assert clear["bedroom-2"].length_mm >= 6999
    assert report.failures == [] and report.relaxations
    assert "bedroom-2" not in {r.room_id for r in report.relaxations}
    assert evaluate_candidate(prog, Candidate(id="c", design=design)).feasible


def test_a_relaxed_preference_is_told_apart_from_a_default() -> None:
    prefs = {"sizes": [{"roomType": "bedroom", "minWidthMm": 8000, "priority": "strong"}]}
    _, _, report = sized(12000, 17000, preferences=prefs)
    [mine] = [r for r in report.relaxations if r.source is Source.PREFERENCE]
    assert (mine.room_id, mine.kind, mine.original) == ("bedroom-2", SizeKind.MIN_WIDTH_MM, 8000)
    assert mine.priority is Priority.STRONG and 6000 < mine.final < 8000
    assert mine.reason == "not_enough_space" and mine.reduction_percent > 0
    assert any(r.source is Source.DEFAULT for r in report.relaxations)


def one_room(width: int, depth: int, rtype: str = "bathroom") -> Any:
    """Clear size of a single room between 230 mm walls."""
    placed = room(f"{rtype}-1", "Room", rtype, 0, 0, width + 230, depth + 230)
    return analyze_design(build({"rooms": [placed], "openings": [entrance(placed["id"])]}))


@pytest.mark.parametrize(
    ("width", "depth", "ok"),
    [(1200, 2100, True), (2100, 1200, True), (1197, 2100, False), (1200, 2097, False)],
)
def test_a_room_at_exactly_the_functional_minimum_passes_and_below_fails(
    width: int, depth: int, ok: bool
) -> None:
    bathroom = sizes_of(programme(), "bathroom-1")
    report = report_sizes([bathroom], one_room(width, depth))
    assert [f.code for f in report.failures] == ([] if ok else ["sizing.too_small"])
    if ok:
        final = {r.kind: (r.original, r.final, r.lowest_allowed) for r in report.relaxations}
        assert final == {
            SizeKind.MIN_WIDTH_MM: (1500, 1200, 1200),
            SizeKind.MIN_AREA_M2: (3.5, 2.52, 2.52),
            SizeKind.TARGET_AREA_M2: (4.5, 2.52, 2.52),
        }


def test_a_small_room_the_user_asked_for_is_built_warned_about_and_not_a_failure() -> None:
    prefs = {"sizes": [{"roomType": "bathroom", "maxAreaM2": 2, "priority": "mandatory"}]}
    bathroom = sizes_of(programme({}, prefs), "bathroom-1")
    report = report_sizes([bathroom], one_room(1070, 1872))
    assert report.failures == [] and [w.requested for w in report.warnings] == [2]
    reasons = {r.kind: r.reason.value for r in report.relaxations}
    assert reasons[SizeKind.MIN_AREA_M2] == reasons[SizeKind.TARGET_AREA_M2] == "your_size_first"
    assert all(r.source is Source.DEFAULT for r in report.relaxations)


def test_a_missed_mandatory_size_or_a_missing_room_is_a_failure() -> None:
    prefs = {"sizes": [{"roomType": "bathroom", "minAreaM2": 4, "priority": "mandatory"}]}
    prog = programme({}, prefs)
    report = report_sizes(
        [sizes_of(prog, "bathroom-1"), sizes_of(prog, "living-1")], one_room(1500, 2300)
    )
    assert [(f.code, f.room_ids) for f in report.failures] == [
        ("sizing.mandatory_size_missed", ["bathroom-1"]),
        ("sizing.room_missing", ["living-1"]),
    ]
    assert not any(f.proves_infeasible for f in report.failures)


def test_an_exceeded_maximum_is_reported() -> None:
    pref = {"sizes": [{"roomType": "parking", "maxAreaM2": 10, "priority": "optional"}]}
    prog = programme({"parking": {"cars": 1}}, pref)
    rooms = [
        room("parking-1", "Parking", "parking", 0, 0, 2815, 5515),
        room("living-1", "Living", "living", 2815, 0, 4000, 5515),
    ]
    analysis = analyze_design(build({"rooms": rooms, "openings": [entrance("living-1")]}))
    report = report_sizes([sizes_of(prog, "parking-1", ParkingRequirement(cars=1))], analysis)
    [relaxed] = report.relaxations
    assert relaxed.kind is SizeKind.MAX_AREA_M2 and relaxed.reason == "needed_space"
    assert relaxed.reduction_percent < 0 and report.failures == []


def test_corridors_are_relaxed_to_900_and_reported() -> None:
    placed = room(CORRIDOR, "Corridor", "corridor", 0, 0, 1230, 5000)
    rooms = [corridor(CORRIDOR)]
    for width, relaxed, codes in (
        (1280, 0, []),
        (1230, 1, []),
        (1130, 1, []),
        (1120, 0, ["sizing.too_narrow"]),
    ):
        placed["widthMm"] = width
        opening = entrance(CORRIDOR, "left")
        report = report_sizes(
            rooms, analyze_design(build({"rooms": [placed], "openings": [opening]}))
        )
        assert (len(report.relaxations), [f.code for f in report.failures]) == (relaxed, codes)


def test_the_whole_result_is_repeatable() -> None:
    def run() -> str:
        _, design, report = sized(12000, 17000)
        return design.model_dump_json() + json.dumps(
            [r.model_dump(mode="json") for r in report.relaxations]
        )

    assert run() == run()


def test_a_relaxation_round_trips_to_json() -> None:
    _, _, report = sized(12000, 17000)
    raw = report.relaxations[0].model_dump(mode="json")
    percent = raw.pop("reductionPercent")
    assert SizeRelaxation.model_validate(raw).reduction_percent == percent

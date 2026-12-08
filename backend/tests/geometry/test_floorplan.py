"""Floor geometry: rooms, walls, openings and their consistency checks."""

import pytest

from app.engines.geometry import AnalysisOptions, RestrictionZone, RoomDimensionRule
from app.engines.geometry.issues import IssueCategory, Severity
from app.engines.geometry.models import (
    ConnectionKind,
    DesignAnalysis,
    JunctionKind,
    RoomGeometry,
    RuleSource,
    WallGeometry,
)
from app.schemas.design.models import DesignDocument, Point, RoomType
from tests.geometry.builders import (
    Raw,
    analyze,
    find,
    floor_of,
    grid_house,
    issues_of,
    rect,
    rule_ids,
    wall,
)

# grid_house() ground floor, centrelines: xs = 1615, 5615, 9115; ys = 3115, 7115, 10115, 13615.
# r0-0 living, r1-0 kitchen, r0-1 dining, r1-1 stair, r0-2 bedroom, r1-2 bathroom.


def room_geom(analysis: DesignAnalysis, room_id: str, level: int = 0) -> RoomGeometry:
    floor = next(f for f in analysis.floors if f.level == level)
    return next(r for r in floor.rooms if r.id == room_id)


def wall_geom(analysis: DesignAnalysis, wall_id: str, level: int = 0) -> WallGeometry:
    floor = next(f for f in analysis.floors if f.level == level)
    return next(w for w in floor.walls if w.id == wall_id)


def add_room(
    doc: Raw,
    room_id: str,
    room_type: str,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    level: int = 0,
) -> None:
    floor_of(doc, level)["rooms"].append(
        {"id": room_id, "name": room_id, "type": room_type, "boundary": rect(x0, y0, x1, y1)}
    )


# --- the reference layout is clean ---------------------------------------------------------


def test_grid_house_has_no_issues() -> None:
    a = analyze(grid_house())
    assert a.report.issues == []
    assert a.report.geometry_valid
    assert a.circulation.unreachable_room_ids == []


def test_room_dimensions_centreline_clear_and_external() -> None:
    living = room_geom(analyze(grid_house()), "L0-r0-0")
    assert living.rectangular and living.simple and not living.open_space
    assert (living.centreline.width_mm, living.centreline.length_mm) == (4000, 4000)
    # Exterior walls 230 (half 115) on two sides, interior 115 (half 57.5) on two.
    assert (living.clear.width_mm, living.clear.length_mm) == (3827.5, 3827.5)
    assert living.clear.area_mm2 == round(3827.5**2)
    assert living.external.width_mm == 4172.5
    assert living.wall_coverage_ratio == 1
    assert living.within_plot and living.within_buildable
    first = living.clear_boundary[0]
    assert (first.x, first.y) == (1730.0, 3230.0)


def test_adjacency_records_doors_and_walls() -> None:
    living = room_geom(analyze(grid_house()), "L0-r0-0")
    by_room = {adj.room_id: adj for adj in living.adjacent}
    assert set(by_room) == {"L0-r1-0", "L0-r0-1"}
    kitchen = by_room["L0-r1-0"]
    assert kitchen.shared_length_mm == 4000
    assert kitchen.connections == [ConnectionKind.DOOR, ConnectionKind.WALL]
    assert kitchen.opening_ids == ["L0-d-v1"]


# --- rooms ---------------------------------------------------------------------------------


def test_overlapping_rooms_reported_with_area() -> None:
    doc = grid_house()
    add_room(doc, "extra", "study", 5000, 4000, 6000, 5000)  # 615 x 1000 over the living room
    a = analyze(doc)
    overlaps = issues_of(a, "room.overlap")
    pairs = {tuple(sorted(e.id for e in i.elements)) for i in overlaps}
    assert ("L0-r0-0", "extra") in pairs and ("L0-r1-0", "extra") in pairs
    living_overlap = next(i for i in overlaps if {e.id for e in i.elements} == {"L0-r0-0", "extra"})
    assert (
        living_overlap.severity is Severity.ERROR
        and living_overlap.category is IssueCategory.GEOMETRY
    )
    assert living_overlap.measurements[0].value == 615 * 1000
    assert not a.report.geometry_valid


def test_rooms_sharing_only_an_edge_do_not_overlap() -> None:
    doc = grid_house()
    # Exactly on the living room's top edge, nudged by less than the 0.5 mm tolerance.
    find(doc, "L0-r0-1")["boundary"] = rect(1615, 7115.3, 5615, 10115)
    assert "room.overlap" not in rule_ids(analyze(doc))


def test_room_outside_buildable_area_and_plot() -> None:
    doc = grid_house()
    add_room(doc, "porch", "foyer", 2000, 1000, 4000, 3115)  # in the 3 m front setback
    add_room(doc, "shed", "store", 11000, 5000, 13000, 7000)  # past the 12 m plot edge
    a = analyze(doc)
    setback = issues_of(a, "room.outside_buildable")
    assert [i.elements[0].id for i in setback] == ["porch"]
    assert setback[0].severity is Severity.ERROR
    assert {m.name: m.value for m in setback[0].measurements}["depthIntoSetback"] == 2000
    outside = issues_of(a, "room.outside_plot")
    assert [i.elements[0].id for i in outside] == ["shed"]
    assert {m.name: m.value for m in outside[0].measurements}["maxDistanceOutside"] == 1000
    assert not room_geom(a, "porch").within_buildable and not room_geom(a, "shed").within_plot


@pytest.mark.parametrize(
    ("room_type", "severity"),
    [
        ("garden", Severity.INFO),
        ("parking", Severity.INFO),
        ("balcony", Severity.WARNING),
        ("study", Severity.ERROR),
    ],
)
def test_setback_severity_depends_on_room_type(room_type: str, severity: Severity) -> None:
    doc = grid_house()
    add_room(doc, "front", room_type, 2000, 500, 4000, 2500)
    [issue] = issues_of(analyze(doc), "room.outside_buildable")
    assert issue.severity is severity


def test_room_in_restriction_zone_is_outside_buildable() -> None:
    zone = RestrictionZone(
        id="well",
        label="Well",
        boundary=[
            Point(x=x, y=y) for x, y in [(1000, 3000), (3000, 3000), (3000, 5000), (1000, 5000)]
        ],
    )
    a = analyze(grid_house(), AnalysisOptions(restrictions=[zone]))
    assert "L0-r0-0" in {i.elements[0].id for i in issues_of(a, "room.outside_buildable")}
    assert a.buildable.restricted_area_mm2 == 2000 * 2000


def test_self_intersecting_room_is_reported_without_crashing() -> None:
    doc = grid_house()
    # Positive shoelace area (the schema accepts it), but edges 1 and 3 cross.
    floor_of(doc)["rooms"].append(
        {
            "id": "bow",
            "name": "Bow",
            "type": "other",
            "boundary": [
                {"x": x, "y": y}
                for x, y in [
                    (2000, 14000),
                    (6000, 14000),
                    (6000, 16000),
                    (4000, 13500),
                    (2000, 16000),
                ]
            ],
        }
    )
    a = analyze(doc)
    [issue] = issues_of(a, "room.self_intersecting")
    assert issue.elements[0].id == "bow" and issue.location is not None
    assert not room_geom(a, "bow").simple and not room_geom(a, "bow").rectangular


def test_room_with_no_clear_space() -> None:
    doc = grid_house()
    add_room(doc, "duct", "utility", 5000, 14000, 5100, 15000)
    floor_of(doc)["walls"] += [
        wall("dw", (5000, 14000), (5000, 15000), "exterior"),
        wall("de", (5100, 15000), (5100, 14000), "exterior"),
    ]
    assert "room.no_clear_space" in rule_ids(analyze(doc))


def test_room_minimum_dimensions_user_and_regulation() -> None:
    rules = [
        RoomDimensionRule(room_types=[RoomType.BEDROOM], min_clear_width_mm=3400),
        RoomDimensionRule(
            room_types=[RoomType.KITCHEN],
            min_clear_area_m2=20,
            source=RuleSource.REGULATION,
            reference="Bye-law 4.2",
        ),
    ]
    a = analyze(grid_house(), AnalysisOptions(room_rules=rules))
    found = {(i.elements[0].id, i.category) for i in issues_of(a, "room.min_dimension")}
    # Bedrooms are 3500 deep on centrelines -> 3385 clear (walls 115/2 + 230/2) < 3400.
    # Kitchens are 3500 x 4000 -> about 12.9 m2 clear < 20 m2. Rules apply on every floor.
    assert found == {
        ("L0-r0-2", IssueCategory.USER_REQUIREMENT),
        ("L1-r0-2", IssueCategory.USER_REQUIREMENT),
        ("L0-r1-0", IssueCategory.REGULATION),
        ("L1-r1-0", IssueCategory.REGULATION),
    }
    kitchen = next(i for i in issues_of(a, "room.min_dimension") if i.elements[0].id == "L0-r1-0")
    assert "Bye-law 4.2" in kitchen.message


def test_room_side_without_wall_and_room_without_access() -> None:
    doc = grid_house()
    floor = floor_of(doc)
    floor["walls"] = [w for w in floor["walls"] if w["id"] != "L0-ext-n"]
    floor["openings"] = [o for o in floor["openings"] if o["wallId"] != "L0-ext-n"]
    floor["openings"] = [o for o in floor["openings"] if o["id"] != "L0-d-h1-1"]  # kitchen -> stair
    a = analyze(doc)
    assert {i.elements[0].id for i in issues_of(a, "room.edge_without_wall")} == {
        "L0-r0-2",
        "L0-r1-2",
    }
    # The bedroom and bathroom now open to the outside, so they are reachable without doors.
    assert "room.no_access" not in rule_ids(a)
    floor["openings"] = [o for o in floor["openings"] if o["id"] not in {"L0-d-v1"}]
    doc2 = grid_house()
    f2 = floor_of(doc2)
    f2["openings"] = [o for o in f2["openings"] if o["id"] not in {"L0-d-v1", "L0-d-h1-1"}]
    assert [i.elements[0].id for i in issues_of(analyze(doc2), "room.no_access")] == ["L0-r1-0"]


# --- walls ---------------------------------------------------------------------------------


def test_junction_kinds() -> None:
    a = analyze(grid_house())
    ext_s = wall_geom(a, "L0-ext-s")
    kinds = {j.wall_id: j.kind for j in ext_s.junctions}
    assert kinds["L0-ext-e"] is JunctionKind.CORNER and kinds["L0-ext-w"] is JunctionKind.CORNER
    assert kinds["L0-v1"] is JunctionKind.TEE
    assert next(j for j in ext_s.junctions if j.wall_id == "L0-v1").at_end is None
    v1 = wall_geom(a, "L0-v1")
    assert v1.shared and not v1.faces_outside
    assert v1.left_room_ids == ["L0-r0-0", "L0-r0-1", "L0-r0-2"]
    assert ext_s.faces_outside and not ext_s.shared


def test_crossing_walls_are_invalid_intersections() -> None:
    doc = grid_house()
    floor_of(doc)["walls"].append(wall("x", (3000, 5000), (8000, 5000), "interior"))
    a = analyze(doc)
    crossing = issues_of(a, "wall.crossing")
    assert [sorted(e.id for e in i.elements) for i in crossing] == [["L0-v1", "x"]]
    assert crossing[0].location == Point(x=5615, y=5000)


def test_duplicated_and_colliding_walls() -> None:
    doc = grid_house()
    floor_of(doc)["walls"] += [
        wall("dup", (2000, 3115), (4000, 3115), "exterior"),  # on top of ext-s
        wall("near", (6000, 10200), (8000, 10200), "interior"),  # 85 mm from h2-1, bodies touch
    ]
    a = analyze(doc)
    assert [sorted(e.id for e in i.elements) for i in issues_of(a, "wall.collinear_overlap")] == [
        ["L0-ext-s", "dup"]
    ]
    assert [sorted(e.id for e in i.elements) for i in issues_of(a, "wall.footprint_overlap")] == [
        ["L0-h2-1", "near"]
    ]


def test_free_end_off_boundary_and_kind_mismatch() -> None:
    doc = grid_house()
    floor = floor_of(doc)
    floor["walls"].append(wall("stub", (3000, 5000), (3000, 6000), "interior"))
    find(doc, "L0-v1")["kind"] = "exterior"
    find(doc, "L0-ext-s")["kind"] = "interior"
    a = analyze(doc)
    free = issues_of(a, "wall.free_end")
    assert sorted(i.elements[0].id for i in free) == ["stub", "stub"]
    assert [i.elements[0].id for i in issues_of(a, "wall.not_on_room_boundary")] == ["stub"]
    assert sorted(i.elements[0].id for i in issues_of(a, "wall.kind_mismatch")) == [
        "L0-ext-s",
        "L0-v1",
    ]


def test_wall_body_in_setback_and_outside_plot() -> None:
    doc = grid_house()
    # Left setback 1500 -> 1600: the outer face of ext-w (x = 1500) is now 100 mm in it.
    doc["site"]["setbacks"]["perEdge"][3]["distanceMm"] = 1600
    a = analyze(doc)
    found = issues_of(a, "wall.outside_buildable")
    assert sorted(i.elements[0].id for i in found) == ["L0-ext-w", "L1-ext-w"]
    issue = found[0]
    assert {m.name: m.value for m in issue.measurements}["depthIntoSetback"] == pytest.approx(
        100, abs=0.1
    )
    doc2 = grid_house()
    floor_of(doc2)["walls"].append(wall("fence", (11950, 1000), (11950, 2000), "parapet"))
    assert [i.elements[0].id for i in issues_of(analyze(doc2), "wall.outside_plot")] == ["fence"]


# --- openings ------------------------------------------------------------------------------


def test_opening_beyond_wall_is_refused_by_schema_and_reported_by_engine() -> None:
    doc = grid_house()
    find(doc, "L0-win-n0")["offsetMm"] = 7000  # 7000 + 1200 > 7500 mm wall
    with pytest.raises(ValueError, match="extends past the end of wall"):
        DesignDocument.model_validate(doc)
    # Defence in depth: a document mutated after validation is still checked.
    valid = DesignDocument.model_validate(grid_house())
    valid.building.floors[0].openings[-1].offset_mm = 7000
    from app.engines.geometry import analyze_design

    [issue] = [i for i in analyze_design(valid).report.issues if i.rule_id == "opening.beyond_wall"]
    assert {m.name: m.value for m in issue.measurements} == {"openingEnd": 8200, "wallLength": 7500}


def test_opening_taller_than_wall_reported_by_engine() -> None:
    valid = DesignDocument.model_validate(grid_house())
    valid.building.floors[0].openings[0].height_mm = 3500
    from app.engines.geometry import analyze_design

    assert "opening.taller_than_wall" in {i.rule_id for i in analyze_design(valid).report.issues}


def test_overlapping_openings() -> None:
    doc = grid_house()
    floor_of(doc)["openings"].append(
        {
            "id": "w2",
            "wallId": "L0-ext-n",
            "kind": "window",
            "offsetMm": 5500,
            "widthMm": 1000,
            "heightMm": 1200,
            "sillHeightMm": 900,
        }
    )
    [issue] = issues_of(analyze(doc), "opening.overlap")
    assert {e.id for e in issue.elements} == {"L0-win-n0", "w2"}
    assert issue.measurements[0].value == 600  # win-n0 spans 4900-6100


def test_opening_cutting_into_joining_wall_and_short_pier() -> None:
    doc = grid_house()
    find(doc, "L0-d-h1-0")["offsetMm"] = 50  # ext-w body occupies the first 115 mm
    find(doc, "L0-d-h2-0")["offsetMm"] = 150  # leaves a 35 mm pier
    a = analyze(doc)
    [cut] = issues_of(a, "opening.at_junction")
    assert {e.id for e in cut.elements} == {"L0-d-h1-0", "L0-ext-w"}
    assert cut.measurements[0].value == 65
    piers = {i.elements[0].id: i for i in issues_of(a, "opening.short_wall_segment")}
    assert {m.name: m.value for m in piers["L0-d-h2-0"].measurements}["segment"] == 35
    assert piers["L0-d-h2-0"].severity is Severity.WARNING
    # The threshold is an adjustable default.
    assert "opening.short_wall_segment" not in rule_ids(
        analyze(doc, AnalysisOptions(min_wall_segment_mm=0))
    )


def test_window_between_rooms_and_misplaced_doors() -> None:
    doc = grid_house(floors=2)
    floor_of(doc, 0)["openings"].append(
        {
            "id": "borrowed",
            "wallId": "L0-v1",
            "kind": "window",
            "offsetMm": 5000,
            "widthMm": 600,
            "heightMm": 900,
            "sillHeightMm": 1200,
        }
    )
    floor_of(doc, 1)["openings"].append(
        {
            "id": "void",
            "wallId": "L1-ext-e",
            "kind": "door",
            "offsetMm": 1000,
            "widthMm": 900,
            "heightMm": 2100,
        }
    )
    find(doc, "L0-d-v1")["door"] = {"isMainEntrance": True}
    a = analyze(doc)
    [borrowed] = issues_of(a, "opening.window_on_interior_wall")
    assert borrowed.severity is Severity.INFO and borrowed.elements[0].id == "borrowed"
    assert [i.elements[0].id for i in issues_of(a, "opening.door_to_void")] == ["void"]
    assert [i.elements[0].id for i in issues_of(a, "opening.main_entrance_not_exterior")] == [
        "L0-d-v1"
    ]
    floor0 = next(f for f in a.floors if f.level == 0)
    entrance = next(o for o in floor0.openings if o.id == "L0-entrance")
    assert entrance.connects == ["L0-r0-0", "outside"]
    assert (entrance.start.x, entrance.end.x, entrance.head_height_mm) == (3115, 4115, 2100)


def test_short_pier_between_two_openings_is_reported_once() -> None:
    doc = grid_house()  # L0-ext-s has the entrance door at 1500-2500
    floor_of(doc)["openings"] += [
        {
            "id": "wa",
            "wallId": "L0-ext-s",
            "kind": "window",
            "offsetMm": 2550,
            "widthMm": 900,
            "heightMm": 1200,
            "sillHeightMm": 900,
        },
        {
            "id": "wb",
            "wallId": "L0-ext-s",
            "kind": "window",
            "offsetMm": 3500,
            "widthMm": 900,
            "heightMm": 1200,
            "sillHeightMm": 900,
        },
    ]
    piers = issues_of(analyze(doc), "opening.short_wall_segment")
    assert sorted(sorted(e.id for e in i.elements) for i in piers) == [
        ["L0-entrance", "L0-ext-s", "wa"],
        ["L0-ext-s", "wa", "wb"],
    ]
    assert sorted(m.value for i in piers for m in i.measurements if m.name == "segment") == [50, 50]

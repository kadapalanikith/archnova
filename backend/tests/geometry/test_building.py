"""Building geometry: stairs, multi-floor consistency, circulation, limits, brief."""

import pytest

from app.engines.geometry.issues import IssueCategory, Severity
from app.engines.geometry.models import DesignAnalysis, StairGeometry
from app.schemas.requirements import BuildingRequirements
from tests.geometry.builders import (
    analyze,
    find,
    floor_of,
    grid_house,
    issues_of,
    rect,
    rule_ids,
    wall,
)

# grid_house(): stair cell r1-1 is x 5615-9115 (3500), y 7115-10115 (3000); a U-shaped
# stair 1000 wide, 17 risers of 3000/17 mm and 250 mm treads, on every floor but the top.


def stair_of(analysis: DesignAnalysis, level: int = 0) -> StairGeometry:
    return next(f for f in analysis.floors if f.level == level).staircases[0]


def test_stair_geometry_of_a_clean_house() -> None:
    s = stair_of(analyze(grid_house()))
    assert (s.from_level, s.to_level, s.rise_mm, s.risers, s.treads) == (0, 1, 3000, 17, 16)
    assert s.total_going_mm == 4000 and s.fits is True
    assert s.arrival_room_ids == ["L1-r1-1"]
    assert s.footprint_area_mm2 == 3500 * 3000


def test_riser_height_that_does_not_divide_the_rise() -> None:
    doc = grid_house()
    find(doc, "L0-stair")["riserHeightMm"] = 180
    [issue] = issues_of(analyze(doc), "stair.riser_mismatch")
    values = {m.name: m.value for m in issue.measurements}
    assert values == {"rise": 3000, "riserHeight": 180, "evenRiser": 176.5, "risers": 17}


def test_straight_stair_that_does_not_fit_is_an_exact_error() -> None:
    doc = grid_house()
    find(doc, "L0-stair")["type"] = "straight"  # 16 treads x 250 = 4000 > 3500
    [issue] = issues_of(analyze(doc), "stair.does_not_fit")
    assert issue.severity is Severity.ERROR
    assert stair_of(analyze(doc)).fits is False


def test_u_shaped_misfit_is_an_approximate_warning() -> None:
    doc = grid_house()
    find(doc, "L0-stair")["widthMm"] = 1600  # two flights of 1600 do not fit 3000 or 3500
    [issue] = issues_of(analyze(doc), "stair.does_not_fit")
    assert issue.severity is Severity.WARNING and "approximate" in issue.message


def test_stair_skipping_a_level() -> None:
    doc = grid_house(floors=3)
    find(doc, "L0-stair")["toLevel"] = 2
    a = analyze(doc)
    assert [i.elements[0].id for i in issues_of(a, "stair.skips_level")] == ["L0-stair"]
    assert stair_of(a).rise_mm == 6000


def test_stair_to_missing_floor_is_refused_by_schema() -> None:
    doc = grid_house()
    find(doc, "L0-stair")["toLevel"] = 5
    with pytest.raises(ValueError, match="not another floor"):
        analyze(doc)


def test_invalid_stair_connections_into_and_through_rooms() -> None:
    doc = grid_house()
    find(doc, "L1-r1-1")["type"] = "bedroom"  # the stair now rises into a bedroom
    find(doc, "L0-r1-1")["type"] = "store"  # and starts inside a store room
    a = analyze(doc)
    [arrival] = issues_of(a, "stair.arrival_blocked")
    assert {(e.kind.value, e.id) for e in arrival.elements} == {
        ("staircase", "L0-stair"),
        ("room", "L1-r1-1"),
    }
    [overlap] = issues_of(a, "stair.overlaps_room")
    assert {e.id for e in overlap.elements} == {"L0-stair", "L0-r1-1"}


def test_floors_without_stairs_and_unreachable_floor() -> None:
    doc = grid_house()
    floor_of(doc, 0)["staircases"] = []
    a = analyze(doc)
    assert "floor.no_stairs" in rule_ids(a)
    assert set(a.circulation.unreachable_room_ids) == {
        f"L1-r{i}-{j}" for i in range(2) for j in range(3)
    }

    doc3 = grid_house(floors=3)
    floor_of(doc3, 1)["staircases"] = []
    a3 = analyze(doc3)
    assert [i.elements[0].id for i in issues_of(a3, "floor.unreachable")] == ["floor-L2"]


def test_empty_upper_floor() -> None:
    doc = grid_house()
    upper = floor_of(doc, 1)
    upper["rooms"], upper["walls"], upper["openings"] = [], [], []
    a = analyze(doc)
    [empty] = issues_of(a, "floor.empty")
    assert empty.severity is Severity.INFO and empty.elements[0].id == "floor-L1"


# --- multi-floor consistency ---------------------------------------------------------------


def test_elevations_and_basements() -> None:
    a = analyze(grid_house(basements=1))
    assert a.report.issues == []
    elevations = {f.level: (f.elevation_mm, f.top_elevation_mm) for f in a.floors}
    assert elevations == {-1: (-2550, 450), 0: (450, 3450), 1: (3450, 6450)}
    assert (a.metrics.basements, a.metrics.floors_at_or_above_ground) == (1, 2)
    assert a.metrics.height_mm == 450 + 2 * 3000 + 1000  # plinth + floors + parapet


def test_overhang_enclosed_and_balcony_only() -> None:
    doc = grid_house()
    floor_of(doc, 1)["rooms"].append(
        {
            "id": "bal",
            "name": "Balcony",
            "type": "balcony",
            "boundary": rect(1615, 13615, 5615, 15000),
        }
    )
    [info] = issues_of(analyze(doc), "structure.overhang")
    assert info.severity is Severity.INFO and "balconies or terraces only" in info.message
    find(doc, "bal")["type"] = "study"
    [warning] = issues_of(analyze(doc), "structure.overhang")
    assert warning.severity is Severity.WARNING and warning.category is IssueCategory.STRUCTURAL


def test_load_bearing_wall_without_support() -> None:
    doc = grid_house()
    floor_of(doc, 1)["walls"].append(
        wall("lb", (3615, 3115), (3615, 7115), "interior", loadBearing=True)
    )
    [issue] = issues_of(analyze(doc), "structure.unsupported_load_bearing_wall")
    assert issue.elements[0].id == "lb"
    assert {m.name: m.value for m in issue.measurements}[
        "unsupportedLength"
    ] == 4000 - 115.5 - 58  # minus wall bodies below (+0.5 tolerance)


# --- metrics and limits ------------------------------------------------------------------


def test_coverage_and_floor_area_ratio() -> None:
    a = analyze(grid_house())
    outer = (9115 + 115 - (1615 - 115)) * (13615 + 115 - (3115 - 115))  # to outer wall faces
    assert a.metrics.ground_coverage_mm2 == outer
    assert a.metrics.total_floor_area_mm2 == 2 * outer
    assert a.metrics.ground_coverage_ratio == round(outer / (12000 * 18000), 6)
    assert a.metrics.floor_area_ratio == round(2 * outer / (12000 * 18000), 6)
    ground = next(f for f in a.floors if f.level == 0)
    assert ground.gross_area_mm2 == ground.enclosed_area_mm2 == outer


@pytest.mark.parametrize(
    ("source", "category"),
    [("user", IssueCategory.USER_REQUIREMENT), ("regulation", IssueCategory.REGULATION)],
)
def test_user_limits(source: str, category: IssueCategory) -> None:
    doc = grid_house()
    doc["constraints"] = {
        "source": source,
        "maxFloors": 1,
        "maxHeightMm": 7000,
        "maxGroundCoverageRatio": 0.3,
        "maxFloorAreaRatio": 0.5,
    }
    a = analyze(doc)
    limits = [i for i in a.report.issues if i.rule_id.startswith("limit.")]
    assert {i.rule_id for i in limits} == {
        "limit.max_floors",
        "limit.max_height",
        "limit.ground_coverage",
        "limit.floor_area_ratio",
    }
    assert {i.category for i in limits} == {category}
    # Exactly at the limit is not a breach.
    doc["constraints"] = {"maxHeightMm": 7450, "maxFloors": 2}
    assert not any(i.rule_id.startswith("limit.") for i in analyze(doc).report.issues)


# --- circulation, brief and furniture -------------------------------------------------------


def test_no_entrance_and_unreachable_room() -> None:
    doc = grid_house()
    f0 = floor_of(doc)
    f0["openings"] = [o for o in f0["openings"] if o["id"] != "L0-entrance"]
    assert "circulation.no_entrance" in rule_ids(analyze(doc))

    doc2 = grid_house()
    f2 = floor_of(doc2)
    f2["openings"] = [o for o in f2["openings"] if o["id"] != "L0-d-h2-0"]  # dining -> bedroom
    a2 = analyze(doc2)
    # The bedroom has no other door, so it has no access (reported once, not twice).
    assert [i.elements[0].id for i in issues_of(a2, "room.no_access")] == ["L0-r0-2"]
    assert "circulation.unreachable" not in rule_ids(a2)
    assert "L0-r0-2" in a2.circulation.unreachable_room_ids


def test_programme_compared_with_the_brief() -> None:
    brief = BuildingRequirements(bedrooms=4)
    found = {
        i.message for i in issues_of(analyze(grid_house(), brief=brief), "programme.room_count")
    }
    # The two-storey grid house has 2 bedrooms and no parking (the default brief has a car).
    assert found == {
        "The brief asks for 4 bedrooms; the design has 2.",
        "The brief asks for 1 parking areas; the design has 0.",
    }
    assert "programme.room_count" not in rule_ids(analyze(grid_house()))  # no brief, no check


def test_furniture_outside_its_room() -> None:
    doc = grid_house()
    floor_of(doc)["furniture"] = [
        {
            "id": "sofa",
            "catalogId": "sofa-3",
            "center": {"x": 2000, "y": 5000},
            "widthMm": 2000,
            "depthMm": 900,
            "roomId": "L0-r0-0",
        },
        {
            "id": "bed",
            "catalogId": "bed-q",
            "center": {"x": 3500, "y": 5000},
            "rotationDeg": 90,
            "widthMm": 1600,
            "depthMm": 2000,
            "roomId": "L0-r0-0",
        },
    ]
    assert [i.elements[0].id for i in issues_of(analyze(doc), "furniture.outside_room")] == ["sofa"]

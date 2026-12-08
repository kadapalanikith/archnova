# Shapely's stubs leave some parameters unannotated (as in the engine modules).
# pyright: reportUnknownMemberType=false
"""Plot geometry and buildable area."""

import math
from collections.abc import Mapping, Sequence
from typing import Any

import pytest
import shapely
from hypothesis import given, settings
from hypothesis import strategies as st

from app.engines.geometry import (
    AnalysisOptions,
    RestrictionZone,
    analyze_site,
    polygon_plot,
    rectangular_plot,
    tapered_plot,
)
from app.engines.geometry.models import BuildableStatus, PlotSide
from app.engines.geometry.site import compute_buildable
from app.schemas.design.models import DesignConstraints, Site

Raw = dict[str, Any]


def make_site(
    pts: Sequence[tuple[float, float]],
    setbacks: Mapping[int, float] | None = None,
    default: float = 0,
    roads: list[int] | None = None,
    north: float = 0,
) -> Site:
    return Site.model_validate(
        {
            "boundary": [{"x": x, "y": y} for x, y in pts],
            "northAngleDeg": north,
            "roads": [{"edgeIndex": e, "widthMm": 9000} for e in (roads or [])],
            "setbacks": {
                "defaultMm": default,
                "perEdge": [{"edgeIndex": e, "distanceMm": d} for e, d in (setbacks or {}).items()],
            },
        }
    )


def rect_site(w: float, d: float, **kwargs: Any) -> Site:
    return make_site(rectangular_plot(w, d).boundary, **kwargs)


def rule_ids(analysis: Any) -> list[str]:
    return [i.rule_id for i in analysis.report.issues]


# --- shape builders ------------------------------------------------------------------


def test_rectangular_and_tapered_builders_follow_app_convention() -> None:
    r = rectangular_plot(9000, 15000)
    assert r.boundary == [(0, 0), (9000, 0), (9000, 15000), (0, 15000)]
    assert r.labels == ["Front", "Right side", "Rear", "Left side"]
    t = tapered_plot(9000, 12000, 20000, -1500)
    assert t.boundary == [(0, 0), (9000, 0), (10500, 20000), (-1500, 20000)]
    with pytest.raises(ValueError):
        rectangular_plot(0, 10)
    with pytest.raises(ValueError):
        tapered_plot(10, 10, -1)


def test_polygon_builder_reorients_and_maps_edges() -> None:
    shape = polygon_plot([(0, 0), (0, 10_000), (10_000, 10_000), (10_000, 0)])
    assert shape.reoriented
    assert shape.boundary == [(0, 0), (10_000, 0), (10_000, 10_000), (0, 10_000)]
    assert shape.source_edges == [3, 2, 1, 0]
    with pytest.raises(ValueError, match="cross"):
        polygon_plot([(0, 0), (10, 10), (10, 0), (0, 10)])
    with pytest.raises(ValueError, match="coincide"):
        polygon_plot([(0, 0), (0, 0.1), (10, 10)])
    with pytest.raises(ValueError, match="three"):
        polygon_plot([(0, 0), (1, 1)])


# --- plot analysis -------------------------------------------------------------------


def test_rectangle_plot_edges_sides_and_bearings() -> None:
    a = analyze_site(rect_site(9000, 15000, roads=[0], north=30))
    plot = a.plot
    assert plot.area_m2 == 135 and plot.perimeter_mm == 48000 and plot.convex
    assert [e.side for e in plot.edges] == [
        PlotSide.FRONT,
        PlotSide.RIGHT,
        PlotSide.REAR,
        PlotSide.LEFT,
    ]
    assert [e.facing for e in plot.edges] == ["SE", "NE", "NW", "SW"]
    assert plot.edges[0].outward_bearing_deg == 150
    assert [e.depth_mm for e in plot.edges] == [15000, 9000, 15000, 9000]
    assert plot.edges[0].road_facing and not plot.edges[1].road_facing
    # The true-north frame rotates the boundary; area is unchanged.
    tn = [(p.x, p.y) for p in plot.true_north_boundary]
    # Coordinates are reported to 0.1 mm: area may move by up to perimeter x 0.05 mm.
    assert shapely.Polygon(tn).area == pytest.approx(135e6, abs=48000 * 0.05)


def test_corner_plot_with_two_roads_uses_wider_road_as_front() -> None:
    site = Site.model_validate(
        {
            "boundary": [{"x": x, "y": y} for x, y in rectangular_plot(12000, 15000).boundary],
            "roads": [{"edgeIndex": 0, "widthMm": 6000}, {"edgeIndex": 1, "widthMm": 9000}],
        }
    )
    plot = analyze_site(site).plot
    assert plot.front_edge_index == 1
    assert plot.edges[1].side is PlotSide.FRONT
    assert plot.edges[3].side is PlotSide.REAR
    # Sides are named as seen from the front road looking into the plot (as the
    # rectangle's edge 1 is "right"): facing west from the east road, south is left.
    assert plot.edges[0].road_facing and plot.edges[0].side is PlotSide.LEFT
    assert plot.edges[2].side is PlotSide.RIGHT


def test_self_intersecting_plot_is_reported_and_buildable_not_computed() -> None:
    # The schema accepts this (positive shoelace area) but it crosses itself.
    site = make_site([(0, 0), (10000, 0), (10000, 10000), (3000, -2000), (0, 10000)])
    a = analyze_site(site)
    assert not a.plot.simple
    assert "plot.self_intersecting" in rule_ids(a)
    assert a.buildable.status is BuildableStatus.INVALID_PLOT
    assert not a.report.geometry_valid


def test_collinear_vertex_and_duplicate_road() -> None:
    site = Site.model_validate(
        {
            "boundary": [
                {"x": 0, "y": 0},
                {"x": 5000, "y": 0},
                {"x": 10000, "y": 0},
                {"x": 10000, "y": 8000},
                {"x": 0, "y": 8000},
            ],
            "roads": [{"edgeIndex": 0, "widthMm": 6000}, {"edgeIndex": 0, "widthMm": 6000}],
        }
    )
    ids = rule_ids(analyze_site(site))
    assert "plot.collinear_vertex" in ids and "site.duplicate_road" in ids


# --- buildable area -------------------------------------------------------------------


def test_rectangle_setbacks_give_exact_inner_rectangle() -> None:
    a = analyze_site(rect_site(9000, 15000, setbacks={0: 3000}, default=1000))
    b = a.buildable
    assert b.status is BuildableStatus.OK
    assert b.area_m2 == 77
    assert [(p.x, p.y) for p in b.regions[0].boundary] == [
        (1000, 3000),
        (8000, 3000),
        (8000, 14000),
        (1000, 14000),
    ]
    assert b.plot_ratio == pytest.approx(77 / 135, abs=1e-6)
    assert a.report.issues == []


def test_tapered_plot_buildable_area() -> None:
    shape = tapered_plot(9000, 12000, 20000, -1500)
    a = analyze_site(make_site(shape.boundary, setbacks={0: 3000}, default=1000))
    assert a.buildable.status is BuildableStatus.OK
    assert len(a.buildable.regions) == 1
    # Exact: inner trapezoid between y=3000 and y=19000, sides moved 1 m inward.
    plot = shapely.Polygon(shape.boundary)
    assert a.buildable.area_mm2 < plot.area
    assert a.buildable.area_m2 == pytest.approx(138.31, abs=0.01)


def test_narrow_plot_setbacks_exceeding_width() -> None:
    a = analyze_site(rect_site(3000, 20000, setbacks={1: 1600, 3: 1500}))
    ids = rule_ids(a)
    assert "setback.opposite_exceed_width" in ids
    assert "buildable.empty" in ids
    assert a.buildable.status is BuildableStatus.EMPTY and a.buildable.regions == []
    issue = next(i for i in a.report.issues if i.rule_id == "setback.opposite_exceed_width")
    assert {m.name: m.value for m in issue.measurements}["distanceBetweenEdges"] == 3000


def test_single_setback_deeper_than_plot() -> None:
    ids = rule_ids(analyze_site(rect_site(9000, 5000, setbacks={0: 6000})))
    assert "setback.exceeds_plot_depth" in ids and "buildable.empty" in ids


def test_narrow_region_warning_uses_adjustable_threshold() -> None:
    site = rect_site(3000, 20000, setbacks={1: 1000, 3: 1000})  # 1 m wide strip
    assert "buildable.narrow" in rule_ids(
        analyze_site(site, options=AnalysisOptions(min_usable_width_mm=1500))
    )
    assert "buildable.narrow" not in rule_ids(
        analyze_site(site, options=AnalysisOptions(min_usable_width_mm=900))
    )


def test_dumbbell_plot_gives_disconnected_regions() -> None:
    # Two 10 m squares joined by a 2 m wide neck; 1.5 m setbacks close the neck.
    pts = [
        (0, 0),
        (10000, 0),
        (10000, 4000),
        (14000, 4000),
        (14000, 0),
        (24000, 0),
        (24000, 10000),
        (14000, 10000),
        (14000, 6000),
        (10000, 6000),
        (10000, 10000),
        (0, 10000),
    ]
    a = analyze_site(make_site(pts, default=1500))
    assert len(a.buildable.regions) == 2
    assert "buildable.disconnected" in rule_ids(a)
    # 7 m x 7 m, plus the bulge toward the neck around its two reflex corners
    # (distance to the edge segments): 2 * (1500*1000 - int_0^1000 sqrt(1500^2 - d^2)).
    r, d = 1500.0, 1000.0
    disc = d / 2 * math.sqrt(r * r - d * d) + r * r / 2 * math.asin(d / r)
    expected = 49 + 2 * (r * d - disc) / 1e6
    assert a.buildable.regions[0].area_m2 == pytest.approx(expected, abs=0.001)


def test_l_shaped_plot_reflex_corner_is_rounded_by_distance() -> None:
    pts = [(0, 0), (20000, 0), (20000, 8000), (8000, 8000), (8000, 20000), (0, 20000)]
    a = analyze_site(make_site(pts, default=2000))
    region = shapely.Polygon([(p.x, p.y) for p in a.buildable.regions[0].boundary])
    reflex = shapely.Point(8000, 8000)
    # Every buildable point keeps 2 m from the reflex corner too.
    assert region.distance(reflex) == pytest.approx(2000, abs=1)


def test_restriction_zone_and_outside_warning() -> None:
    zone = RestrictionZone.model_validate(
        {
            "id": "well",
            "label": "Well",
            "boundary": [
                {"x": 4000, "y": 5000},
                {"x": 6000, "y": 5000},
                {"x": 6000, "y": 7000},
                {"x": 4000, "y": 7000},
            ],
        }
    )
    outside = RestrictionZone.model_validate(
        {
            "id": "easement",
            "label": "Easement",
            "boundary": [
                {"x": 8000, "y": 0},
                {"x": 10000, "y": 0},
                {"x": 10000, "y": 1000},
                {"x": 8000, "y": 1000},
            ],
        }
    )
    a = analyze_site(rect_site(9000, 15000), options=AnalysisOptions(restrictions=[zone, outside]))
    assert a.buildable.restricted_area_mm2 == 4e6 + 1e6
    assert a.buildable.area_m2 == 135 - 5
    assert len(a.buildable.regions[0].holes) == 1
    assert rule_ids(a) == ["restriction.outside_plot"]


def test_coverage_and_far_caps() -> None:
    constraints = DesignConstraints(max_ground_coverage_ratio=0.5, max_floor_area_ratio=1.75)
    b = analyze_site(
        rect_site(9000, 15000, setbacks={0: 3000}, default=1000), constraints
    ).buildable
    assert b.max_ground_coverage_mm2 == 67.5e6
    assert b.max_footprint_mm2 == 67.5e6  # coverage is tighter than the 77 m² buildable
    assert b.max_total_floor_area_mm2 == 236.25e6


def test_large_plot() -> None:
    a = analyze_site(rect_site(400_000, 250_000, default=10_000))
    assert a.buildable.area_m2 == 380 * 230


# --- properties ------------------------------------------------------------------------


@settings(max_examples=60, deadline=None)
@given(
    st.floats(6000, 40000),
    st.floats(6000, 40000),
    st.lists(st.floats(0, 4000), min_size=4, max_size=4),
)
def test_buildable_respects_every_setback(w: float, d: float, setbacks: list[float]) -> None:
    site = rect_site(w, d, setbacks=dict(enumerate(setbacks)))
    result = compute_buildable(site)
    plot = shapely.Polygon(rectangular_plot(w, d).boundary)
    assert result.geometry.difference(plot.buffer(0.01)).is_empty  # inside the plot
    edges = rectangular_plot(w, d).boundary
    for i, dist in enumerate(setbacks):
        a, b = edges[i], edges[(i + 1) % 4]
        edge = shapely.LineString([a, b])
        if not result.geometry.is_empty:
            assert result.geometry.distance(edge) >= dist - 0.01
    expected = max(0.0, w - setbacks[1] - setbacks[3]) * max(0.0, d - setbacks[0] - setbacks[2])
    if expected > 1e4:  # ignore sub-tolerance slivers
        assert result.area.area_mm2 == pytest.approx(expected, rel=1e-6, abs=1)


@settings(max_examples=40, deadline=None)
@given(st.floats(0, 3000), st.floats(0, 3000))
def test_buildable_area_never_grows_with_setbacks(s1: float, s2: float) -> None:
    pts = tapered_plot(9000, 12000, 20000, -1500).boundary
    small, large = sorted((s1, s2))
    a_small = compute_buildable(make_site(pts, default=small)).area.area_mm2
    a_large = compute_buildable(make_site(pts, default=large)).area.area_mm2
    assert a_large <= a_small + 1


# --- irregular plots ----------------------------------------------------------------------


def test_rotated_rectangle_plot_keeps_exact_setback_area() -> None:
    """A 12 x 20 m plot drawn at 30° in plan: setbacks act on its own edges."""
    rotated = [
        shapely.affinity.rotate(shapely.Point(p), 30, origin=(0, 0))
        for p in rectangular_plot(12000, 20000).boundary
    ]
    pts = [(float(p.x), float(p.y)) for p in rotated]
    a = analyze_site(make_site(pts, setbacks={0: 3000, 1: 1000, 2: 2000, 3: 1000}))
    assert a.buildable.status is BuildableStatus.OK
    assert a.buildable.area_mm2 == pytest.approx(10000 * 15000, abs=2)
    assert a.plot.edges[0].length_mm == 12000 and a.plot.edges[1].length_mm == 20000
    # The front still faces away from the plot: its outward bearing turned with the plot.
    assert a.plot.edges[0].outward_bearing_deg == pytest.approx(150, abs=1e-3)


def test_concave_pentagon_with_road_on_a_slanted_edge() -> None:
    pts = [(0, 0), (16000, 0), (16000, 14000), (8000, 6000), (0, 14000)]
    a = analyze_site(make_site(pts, default=1000, roads=[2]))
    assert a.plot.front_edge_index == 2 and a.plot.edges[2].side is PlotSide.FRONT
    assert not a.plot.convex and a.plot.vertices[3].reflex
    region = shapely.Polygon([(p.x, p.y) for p in a.buildable.regions[0].boundary])
    plot = shapely.Polygon(pts)
    for i in range(5):
        edge = shapely.LineString([pts[i], pts[(i + 1) % 5]])
        assert region.distance(edge) == pytest.approx(1000, abs=0.5)
    assert region.within(plot)


def test_restriction_can_split_the_buildable_area() -> None:
    strip = RestrictionZone.model_validate(
        {
            "id": "drain",
            "label": "Storm drain",
            "boundary": [
                {"x": 0, "y": 9000},
                {"x": 9000, "y": 9000},
                {"x": 9000, "y": 10000},
                {"x": 0, "y": 10000},
            ],
        }
    )
    a = analyze_site(
        rect_site(9000, 20000, default=1000), options=AnalysisOptions(restrictions=[strip])
    )
    assert [r.area_m2 for r in a.buildable.regions] == [7 * 9, 7 * 8]  # largest first
    assert "buildable.disconnected" in rule_ids(a)
    [issue] = [i for i in a.report.issues if i.rule_id == "buildable.disconnected"]
    assert [m.name for m in issue.measurements] == ["regions", "region1Area", "region2Area"]


def test_restrictions_covering_everything_leave_nothing() -> None:
    everything = RestrictionZone.model_validate(
        {
            "id": "all",
            "label": "Whole plot",
            "boundary": [
                {"x": -100, "y": -100},
                {"x": 9100, "y": -100},
                {"x": 9100, "y": 15100},
                {"x": -100, "y": 15100},
            ],
        }
    )
    a = analyze_site(rect_site(9000, 15000), options=AnalysisOptions(restrictions=[everything]))
    assert a.buildable.status is BuildableStatus.EMPTY and a.buildable.regions == []
    assert {"buildable.empty", "restriction.outside_plot"} <= set(rule_ids(a))


@settings(max_examples=40, deadline=None)
@given(st.floats(0, 359.9), st.floats(-50_000, 50_000), st.floats(-50_000, 50_000))
def test_buildable_area_is_invariant_under_rigid_motion(angle: float, dx: float, dy: float) -> None:
    """Moving or turning an irregular plot in plan never changes what can be built."""
    base = [(0.0, 0.0), (18000.0, 0.0), (21000.0, 9000.0), (12000.0, 16000.0), (2000.0, 12000.0)]
    moved = [
        (float(p.x) + dx, float(p.y) + dy)
        for p in (shapely.affinity.rotate(shapely.Point(q), angle, origin=(0, 0)) for q in base)
    ]
    setbacks = {0: 3000, 1: 1500, 2: 1000, 3: 1500, 4: 2000}
    before = analyze_site(make_site(base, setbacks=setbacks))
    after = analyze_site(make_site(moved, setbacks=setbacks))
    assert after.buildable.area_mm2 == pytest.approx(before.buildable.area_mm2, rel=1e-6)
    assert after.plot.area_mm2 == pytest.approx(before.plot.area_mm2, rel=1e-9)
    assert [r.rule_id for r in after.report.issues] == [r.rule_id for r in before.report.issues]

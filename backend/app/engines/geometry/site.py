# Shapely's type stubs (types-shapely) leave some parameters unannotated, so
# strict mode reports every buffer()/difference() call as partially unknown.
# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false
# pyright: reportUnknownArgumentType=false
"""Plot geometry and buildable area.

Plot shapes follow the app's conventions (``apps/mobile/src/lib/project/
plot.ts``): rectangles and tapered plots are drawn front-first, so edge 0 is
the front (facing plan -y), then right, rear and left.

Buildable area semantics: a point may be built on when its distance to every
boundary edge ``i`` is at least that edge's setback ``d_i`` (distance to the
edge *segment*). Computed as ``plot - union(buffer(edge_i, d_i)) - restrictions``.
At right-angled and acute corners this gives the familiar sharp offset
corner; at obtuse corners with unequal setbacks and at reflex corners the
setback boundary is an arc (approximated by 64 segments per quarter circle,
error < 0.03 % of the setback). The result may be several regions.

Nothing here encodes a jurisdiction's rules: setbacks, coverage and floor
area limits are the values the user entered.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import shapely
from shapely import Polygon
from shapely.geometry.base import BaseGeometry

from app.engines.geometry import polygon as pg
from app.engines.geometry.issues import (
    ElementKind,
    ElementRef,
    Issue,
    build_report,
    count,
    make_issue,
    mm,
    mm2,
)
from app.engines.geometry.models import (
    AnalysisOptions,
    Bounds,
    BuildableArea,
    BuildableRegion,
    BuildableStatus,
    PlotEdge,
    PlotGeometry,
    PlotSide,
    PlotVertex,
    SiteAnalysis,
)
from app.engines.geometry.polygon import XY
from app.engines.geometry.shapes import (
    hole_points,
    point,
    polygons_of,
    ring_points,
    segment,
    significant,
    width_of,
    xys,
)
from app.engines.geometry.tolerance import (
    LENGTH_EPS_MM,
    area_m2,
    round_angle,
    round_area,
    round_length,
    round_ratio,
)
from app.schemas.design.models import DesignConstraints, Site

ARC_SEGMENTS = 64
FRONT_SIDE_LABELS = ["Front", "Right side", "Rear", "Left side"]


# --------------------------------------------------------------------------
# Plot shape builders
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class PlotShape:
    boundary: list[XY]
    """Counter-clockwise, ready for ``site.boundary``."""
    source_edges: list[int]
    """For each edge of ``boundary``, the edge index in the caller's order."""
    labels: list[str]
    reoriented: bool


def rectangular_plot(width_mm: float, depth_mm: float) -> PlotShape:
    if width_mm <= 0 or depth_mm <= 0:
        raise ValueError("width and depth must be greater than zero")
    pts: list[XY] = [(0.0, 0.0), (width_mm, 0.0), (width_mm, depth_mm), (0.0, depth_mm)]
    return PlotShape(pts, [0, 1, 2, 3], list(FRONT_SIDE_LABELS), False)


def tapered_plot(
    front_width_mm: float, rear_width_mm: float, depth_mm: float, rear_offset_mm: float = 0.0
) -> PlotShape:
    """Front edge on y = 0 from x = 0; rear edge on y = depth starting at
    ``rear_offset_mm`` (negative shifts the rear to the left)."""
    if front_width_mm <= 0 or rear_width_mm <= 0 or depth_mm <= 0:
        raise ValueError("widths and depth must be greater than zero")
    pts: list[XY] = [
        (0.0, 0.0),
        (front_width_mm, 0.0),
        (rear_offset_mm + rear_width_mm, depth_mm),
        (rear_offset_mm, depth_mm),
    ]
    return PlotShape(pts, [0, 1, 2, 3], list(FRONT_SIDE_LABELS), False)


def polygon_plot(points: Sequence[XY]) -> PlotShape:
    """Custom corners in either winding. Raises ``ValueError`` if the corners
    do not form a simple polygon with area."""
    if len(points) < 3:
        raise ValueError("a plot needs at least three corners")
    for i, (a, b) in enumerate(pg.edges(points)):
        if pg.distance(a, b) < LENGTH_EPS_MM:
            raise ValueError(f"corners {i} and {(i + 1) % len(points)} coincide")
    crossings = pg.self_intersections(points)
    if crossings:
        c = crossings[0]
        raise ValueError(f"sides {c.edge_a} and {c.edge_b} cross; check the corner order")
    if abs(pg.signed_area(points)) < LENGTH_EPS_MM**2:
        raise ValueError("the plot has no area")
    ccw, source = pg.orient_ccw(points)
    n = len(points)
    letter = [chr(65 + i % 26) + (str(i // 26) if i >= 26 else "") for i in range(n)]
    labels = [f"Side {letter[s]}–{letter[(s + 1) % n]}" for s in source]  # noqa: RUF001 (en dash, as the app)
    return PlotShape(ccw, source, labels, ccw != list(points))


# --------------------------------------------------------------------------
# Plot analysis
# --------------------------------------------------------------------------


def resolved_setbacks(site: Site) -> list[float]:
    per_edge = {s.edge_index: s.distance_mm for s in site.setbacks.per_edge}
    return [per_edge.get(i, site.setbacks.default_mm) for i in range(len(site.boundary))]


def _primary_front(site: Site) -> int:
    if not site.roads:
        return 0
    best = max(site.roads, key=lambda r: (r.width_mm, -r.edge_index))
    return best.edge_index


def _edge_depths(pts: Sequence[XY]) -> list[float]:
    depths: list[float] = []
    for a, b in pg.edges(pts):
        inward = pg.left_normal(pg.unit(pg.sub(b, a)))
        depths.append(max(pg.dot(pg.sub(v, a), inward) for v in pts))
    return depths


def _classify(normal: XY, front: XY) -> PlotSide:
    c = pg.dot(normal, front)
    limit = math.cos(math.radians(45)) - 1e-9
    if c >= limit:
        return PlotSide.FRONT
    if c <= -limit:
        return PlotSide.REAR
    right = pg.left_normal(front)  # front rotated 90° counter-clockwise
    return PlotSide.RIGHT if pg.dot(normal, right) > 0 else PlotSide.LEFT


def analyze_plot(site: Site) -> tuple[PlotGeometry, list[Issue]]:
    pts = xys(site.boundary)
    issues: list[Issue] = []
    site_ref = ElementRef(kind=ElementKind.SITE, id="site")

    crossings = pg.self_intersections(pts)
    for c in crossings:
        issues.append(
            make_issue(
                "plot.self_intersecting",
                [site_ref],
                f"Plot edges {c.edge_a} and {c.edge_b} cross or touch.",
                location=point(c.point),
                suggestion="Check the order of the plot corners.",
                key=f"{c.edge_a}-{c.edge_b}",
            )
        )
    for v in pg.collinear_vertices(pts):
        issues.append(
            make_issue(
                "plot.collinear_vertex",
                [site_ref],
                f"Plot corner {v} is on a straight line between its neighbours.",
                location=point(pts[v]),
                suggestion="Remove the corner unless it marks a change of setback or road.",
                key=str(v),
            )
        )
    road_edges = [r.edge_index for r in site.roads]
    for edge in sorted({e for e in road_edges if road_edges.count(e) > 1}):
        issues.append(
            make_issue(
                "site.duplicate_road",
                [ElementRef(kind=ElementKind.PLOT_EDGE, id=str(edge))],
                f"Edge {edge} is listed as a road {road_edges.count(edge)} times.",
                suggestion="Keep one entry per road edge.",
            )
        )

    setbacks = resolved_setbacks(site)
    roads = {r.edge_index: r.width_mm for r in site.roads}
    front_index = _primary_front(site)
    segs = pg.edges(pts)
    normals = [pg.right_normal(pg.unit(pg.sub(b, a))) for a, b in segs]
    front_normal = normals[front_index]
    depths = _edge_depths(pts)
    angles = pg.interior_angles(pts)
    min_x, min_y, max_x, max_y = pg.bounding_box(pts)

    plot_edges: list[PlotEdge] = []
    for i, (a, b) in enumerate(segs):
        bearing = pg.bearing_of(normals[i], site.north_angle_deg)
        plot_edges.append(
            PlotEdge(
                index=i,
                start=point(a),
                end=point(b),
                length_mm=round_length(pg.distance(a, b)),
                outward_bearing_deg=round_angle(bearing),
                facing=pg.compass_point(bearing),
                side=_classify(normals[i], front_normal),
                road_facing=i in roads,
                road_width_mm=roads.get(i),
                setback_mm=round_length(setbacks[i]),
                depth_mm=round_length(depths[i]),
            )
        )

    geometry = PlotGeometry(
        boundary=[point(p) for p in pts],
        simple=not crossings,
        convex=not crossings and pg.is_convex(pts),
        area_mm2=round_area(abs(pg.signed_area(pts))),
        area_m2=area_m2(abs(pg.signed_area(pts))),
        perimeter_mm=round_length(pg.perimeter(pts)),
        bounds=Bounds(
            min_x=round_length(min_x),
            min_y=round_length(min_y),
            max_x=round_length(max_x),
            max_y=round_length(max_y),
            width_mm=round_length(max_x - min_x),
            depth_mm=round_length(max_y - min_y),
        ),
        north_angle_deg=site.north_angle_deg,
        front_edge_index=front_index,
        vertices=[
            PlotVertex(
                index=i,
                point=point(p),
                interior_angle_deg=round_angle(angles[i]),
                reflex=angles[i] > 180.0 + 1e-9,
            )
            for i, p in enumerate(pts)
        ],
        edges=plot_edges,
        true_north_boundary=[point(pg.plan_to_world(p, site.north_angle_deg)) for p in pts],
    )
    return geometry, issues


# --------------------------------------------------------------------------
# Buildable area
# --------------------------------------------------------------------------


@dataclass
class BuildableResult:
    area: BuildableArea
    geometry: BaseGeometry
    """The buildable region(s) as one Shapely geometry (empty if none)."""
    plot: BaseGeometry
    issues: list[Issue]


def _setback_issues(pts: list[XY], setbacks: list[float]) -> list[Issue]:
    issues: list[Issue] = []
    depths = _edge_depths(pts)
    segs = pg.edges(pts)
    normals = [pg.right_normal(pg.unit(pg.sub(b, a))) for a, b in segs]
    for i, d in enumerate(setbacks):
        if d > 0 and d >= depths[i] - LENGTH_EPS_MM:
            issues.append(
                make_issue(
                    "setback.exceeds_plot_depth",
                    [ElementRef(kind=ElementKind.PLOT_EDGE, id=str(i))],
                    f"The setback on edge {i} ({d:g} mm) is at least the plot's depth from "
                    f"that edge ({round_length(depths[i]):g} mm).",
                    measurements=[mm("setback", d), mm("plotDepth", depths[i])],
                    suggestion="Check the setback value and its unit.",
                )
            )
    n = len(pts)
    for i in range(n):
        for j in range(i + 1, n):
            if setbacks[i] <= 0 or setbacks[j] <= 0:
                continue
            if pg.dot(normals[i], normals[j]) > -(1 - 1e-9):
                continue  # not parallel and opposite
            gap = abs(pg.dot(pg.sub(segs[j][0], segs[i][0]), normals[i]))
            # Only edges that face each other across the plot.
            ti = sorted(pg.project_param(p, *segs[i]) for p in segs[j])
            li = pg.distance(*segs[i])
            if ti[1] < 0 or ti[0] > li:
                continue
            total = setbacks[i] + setbacks[j]
            if total >= gap - LENGTH_EPS_MM:
                issues.append(
                    make_issue(
                        "setback.opposite_exceed_width",
                        [
                            ElementRef(kind=ElementKind.PLOT_EDGE, id=str(i)),
                            ElementRef(kind=ElementKind.PLOT_EDGE, id=str(j)),
                        ],
                        f"Setbacks on opposite edges {i} and {j} add up to {total:g} mm, but "
                        f"the edges are only {round_length(gap):g} mm apart.",
                        measurements=[
                            mm("setbackA", setbacks[i]),
                            mm("setbackB", setbacks[j]),
                            mm("distanceBetweenEdges", gap),
                        ],
                        suggestion="Reduce one of the two setbacks.",
                    )
                )
    return issues


def compute_buildable(
    site: Site,
    constraints: DesignConstraints | None = None,
    options: AnalysisOptions | None = None,
) -> BuildableResult:
    options = options or AnalysisOptions()
    constraints = constraints or DesignConstraints()
    pts = xys(site.boundary)
    plot_area = abs(pg.signed_area(pts))
    setbacks = resolved_setbacks(site)
    issues: list[Issue] = []

    coverage_cap = (
        constraints.max_ground_coverage_ratio * plot_area
        if constraints.max_ground_coverage_ratio is not None
        else None
    )
    far_cap = (
        constraints.max_floor_area_ratio * plot_area
        if constraints.max_floor_area_ratio is not None
        else None
    )

    if pg.self_intersections(pts):
        empty = shapely.Polygon()
        return BuildableResult(
            area=BuildableArea(
                status=BuildableStatus.INVALID_PLOT,
                method="not computed: the plot boundary crosses itself",
                regions=[],
                area_mm2=0.0,
                area_m2=0.0,
                plot_ratio=0.0,
                restricted_area_mm2=0.0,
                max_ground_coverage_mm2=round_area(coverage_cap) if coverage_cap else None,
                max_footprint_mm2=0.0,
                max_total_floor_area_mm2=round_area(far_cap) if far_cap else None,
            ),
            geometry=empty,
            plot=shapely.make_valid(Polygon(pts)),
            issues=issues,
        )

    plot = Polygon(pts)
    issues.extend(_setback_issues(pts, setbacks))
    strips = [
        segment(a, b).buffer(d, quad_segs=ARC_SEGMENTS)
        for (a, b), d in zip(pg.edges(pts), setbacks, strict=True)
        if d > 0
    ]
    buildable: BaseGeometry = plot.difference(shapely.union_all(strips)) if strips else plot

    restricted_area = 0.0
    if options.restrictions:
        zones: list[BaseGeometry] = []
        for zone in options.restrictions:
            zone_poly = shapely.make_valid(Polygon(xys(zone.boundary)))
            outside = zone_poly.difference(plot)
            if significant(outside):
                issues.append(
                    make_issue(
                        "restriction.outside_plot",
                        [ElementRef(kind=ElementKind.RESTRICTION, id=zone.id)],
                        f"Restriction “{zone.label}” extends {round_area(outside.area) / 1e6:g} m² "
                        "outside the plot.",
                        measurements=[mm2("areaOutside", outside.area)],
                    )
                )
            zones.append(zone_poly)
        restriction = shapely.union_all(zones).intersection(plot)
        restricted_area = restriction.area
        buildable = buildable.difference(restriction)

    regions = [p for p in polygons_of(buildable) if significant(p)]
    buildable = shapely.union_all(regions) if regions else shapely.Polygon()
    area = sum(p.area for p in regions)

    region_models = [
        BuildableRegion(
            boundary=ring_points(p),
            holes=hole_points(p),
            area_mm2=round_area(p.area),
            area_m2=area_m2(p.area),
            width_mm=round_length(width_of(p)),
        )
        for p in regions
    ]
    site_ref = ElementRef(kind=ElementKind.SITE, id="site")
    if not regions:
        issues.append(
            make_issue(
                "buildable.empty",
                [site_ref],
                "Nothing is left to build on after setbacks"
                + (" and restrictions." if options.restrictions else "."),
                measurements=[mm2("plotArea", plot_area)],
                suggestion="Reduce the setbacks or restrictions.",
            )
        )
    elif len(regions) > 1:
        issues.append(
            make_issue(
                "buildable.disconnected",
                [site_ref],
                f"The buildable area is split into {len(regions)} separate regions.",
                measurements=[count("regions", len(regions))]
                + [mm2(f"region{k + 1}Area", p.area) for k, p in enumerate(regions)],
                suggestion="A single building must fit in one region; check the setbacks.",
            )
        )
    for k, (p, model) in enumerate(zip(regions, region_models, strict=True)):
        if model.width_mm < options.min_usable_width_mm:
            issues.append(
                make_issue(
                    "buildable.narrow",
                    [site_ref],
                    f"Buildable region {k + 1} is at most {model.width_mm:g} mm wide, below "
                    f"the {options.min_usable_width_mm:g} mm usable-width threshold.",
                    measurements=[mm("width", model.width_mm), mm2("area", p.area)],
                    location=point((p.centroid.x, p.centroid.y)),
                    key=str(k),
                )
            )

    statuses = BuildableStatus.OK if regions else BuildableStatus.EMPTY
    max_footprint = area if coverage_cap is None else min(area, coverage_cap)
    return BuildableResult(
        area=BuildableArea(
            status=statuses,
            method=(
                "plot minus, for each edge, every point closer to that edge than its "
                "setback; minus restriction zones"
            ),
            regions=region_models,
            area_mm2=round_area(area),
            area_m2=area_m2(area),
            plot_ratio=round_ratio(area / plot_area) if plot_area else 0.0,
            restricted_area_mm2=round_area(restricted_area),
            max_ground_coverage_mm2=round_area(coverage_cap) if coverage_cap is not None else None,
            max_footprint_mm2=round_area(max_footprint),
            max_total_floor_area_mm2=round_area(far_cap) if far_cap is not None else None,
        ),
        geometry=buildable,
        plot=plot,
        issues=issues,
    )


def analyze_site(
    site: Site,
    constraints: DesignConstraints | None = None,
    options: AnalysisOptions | None = None,
) -> SiteAnalysis:
    plot, plot_issues = analyze_plot(site)
    result = compute_buildable(site, constraints, options)
    return SiteAnalysis(
        plot=plot, buildable=result.area, report=build_report(plot_issues + result.issues)
    )

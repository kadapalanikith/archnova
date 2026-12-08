"""Entry point: analyse a whole design document.

``analyze_design`` is a pure function of its inputs (document, options,
optional brief): no I/O, no clock, no randomness, no LLM. Equal inputs give
byte-identical JSON results.
"""

from __future__ import annotations

from app.engines.geometry.building import (
    FloorData,
    analyze_stairs,
    circulation,
    floor_footprints,
    furniture_issues,
    metrics,
    programme_issues,
    vertical_issues,
)
from app.engines.geometry.floorplan import (
    analyze_openings,
    analyze_rooms,
    analyze_walls,
    build_context,
)
from app.engines.geometry.issues import Issue, build_report
from app.engines.geometry.models import (
    AnalysisOptions,
    BuildableRegion,
    BuildableStatus,
    DesignAnalysis,
    FloorGeometry,
    OpeningGeometry,
    WallGeometry,
)
from app.engines.geometry.shapes import hole_points, polygons_of, ring_points, width_of
from app.engines.geometry.site import analyze_plot, compute_buildable
from app.engines.geometry.tolerance import area_m2, round_area, round_length
from app.schemas.design.models import DesignDocument
from app.schemas.requirements import BuildingRequirements

# Input budget. Bounds the CPU one request may use (the schema caps a polygon
# at 512 vertices but not how many elements a floor holds, and a 5 MiB body
# fits ~10,000 rooms). Several times the largest representative house in the
# benchmark (4 floors x 36 rooms: ~600 elements, ~700 vertices). Measured at
# the limits: ~0.7-1.6 s for 2,000 elements, ~1.2-2.4 s for 5,000 vertices of
# adversarial 512-vertex rooms (docs/DEVELOPMENT_PROGRESS.md). Not a time limit.
MAX_ELEMENTS = 2_000
MAX_VERTICES = 5_000


class DesignTooLargeError(ValueError):
    """The design exceeds the engine's input budget."""


def check_size(design: DesignDocument) -> None:
    floors = design.building.floors
    elements = sum(
        len(f.rooms) + len(f.walls) + len(f.openings) + len(f.staircases) + len(f.furniture)
        for f in floors
    )
    vertices = (
        len(design.site.boundary)
        + sum(len(r.boundary) for f in floors for r in f.rooms)
        + sum(len(s.boundary) for f in floors for s in f.staircases)
    )
    if elements > MAX_ELEMENTS:
        raise DesignTooLargeError(
            f"The design has {elements} elements; the geometry engine accepts at most "
            f"{MAX_ELEMENTS}."
        )
    if vertices > MAX_VERTICES:
        raise DesignTooLargeError(
            f"The design's boundaries have {vertices} corners in total; the geometry engine "
            f"accepts at most {MAX_VERTICES}."
        )


def analyze_design(
    design: DesignDocument,
    options: AnalysisOptions | None = None,
    brief: BuildingRequirements | None = None,
) -> DesignAnalysis:
    """Raises ``DesignTooLargeError`` beyond the input budget (``check_size``)."""
    check_size(design)
    options = options or AnalysisOptions()
    issues: list[Issue] = []

    plot, plot_issues = analyze_plot(design.site)
    issues += plot_issues
    site = compute_buildable(design.site, design.constraints, options)
    issues += site.issues
    # Containment is checked against the buildable area only when it exists;
    # an empty or invalid buildable area is already reported.
    buildable = site.geometry if site.area.status is BuildableStatus.OK else None

    floors: dict[int, FloorData] = {}
    floor_parts: dict[int, tuple[list[WallGeometry], list[OpeningGeometry]]] = {}
    for floor in design.building.floors:
        ctx = build_context(floor)
        walls, wall_issues = analyze_walls(ctx, site.plot, buildable)
        openings, opening_issues = analyze_openings(ctx, options)
        rooms = analyze_rooms(ctx, site.plot, buildable, options)
        issues += wall_issues + opening_issues + rooms.issues + furniture_issues(ctx)
        gross, enclosed = floor_footprints(ctx, rooms)
        floors[floor.level] = FloorData(ctx, rooms, gross, enclosed)
        floor_parts[floor.level] = (walls, openings)

    stairs, stair_issues, links = analyze_stairs(design, floors)
    issues += stair_issues
    issues += vertical_issues(design, floors, links)
    circ, circ_issues = circulation(floors, links)
    issues += circ_issues
    building_metrics, limit_issues = metrics(design, floors, abs(plot.area_mm2))
    issues += limit_issues
    if brief is not None:
        issues += programme_issues(design, brief)

    floor_models: list[FloorGeometry] = []
    for floor in design.building.floors:
        data = floors[floor.level]
        walls, openings = floor_parts[floor.level]
        elevation = design.building.floor_elevation_mm(floor.level)
        floor_models.append(
            FloorGeometry(
                id=floor.id,
                level=floor.level,
                name=floor.name,
                elevation_mm=round_length(elevation),
                height_mm=floor.height_mm,
                top_elevation_mm=round_length(elevation + floor.height_mm),
                gross_area_mm2=round_area(data.gross.area),
                enclosed_area_mm2=round_area(data.enclosed.area),
                footprint=[
                    BuildableRegion(
                        boundary=ring_points(p),
                        holes=hole_points(p),
                        area_mm2=round_area(p.area),
                        area_m2=area_m2(p.area),
                        width_mm=round_length(width_of(p)),
                    )
                    for p in polygons_of(data.gross)
                ],
                rooms=data.rooms.rooms,
                walls=walls,
                openings=openings,
                staircases=stairs.get(floor.id, []),
            )
        )

    return DesignAnalysis(
        schema_version=design.schema_version,
        plot=plot,
        buildable=site.area,
        floors=floor_models,
        metrics=building_metrics,
        circulation=circ,
        report=build_report(issues),
    )

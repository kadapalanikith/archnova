"""Inputs (options) and outputs of the geometry engine.

All derived values here are computed, never stored in the design document
(ARCHITECTURE §2). Lengths in mm, areas in mm² with an m² convenience value,
angles in degrees.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import Field

from app.engines.geometry.issues import EngineModel, ValidationReport
from app.schemas.design.models import (
    EntityId,
    OpeningKind,
    Point,
    RoomType,
    StairType,
    WallKind,
)
from app.schemas.design.models import Polygon as SchemaPolygon

# --------------------------------------------------------------------------
# Options
# --------------------------------------------------------------------------


class RuleSource(StrEnum):
    USER = "user"
    REGULATION = "regulation"


class RoomDimensionRule(EngineModel):
    """A minimum room size supplied with the request.

    ArchNova ships no minimum sizes of its own: values come from the user or
    from a regulation the user cites in ``reference``.
    """

    room_types: list[RoomType] = Field(
        default_factory=list[RoomType], description="Empty means every room type."
    )
    min_clear_width_mm: float | None = Field(default=None, gt=0, le=100_000)
    min_clear_length_mm: float | None = Field(default=None, gt=0, le=100_000)
    min_clear_area_m2: float | None = Field(default=None, gt=0, le=10_000)
    source: RuleSource = RuleSource.USER
    reference: str | None = Field(default=None, max_length=200)


class RestrictionZone(EngineModel):
    """Part of the plot the user excludes from building (easement, well, tree…)."""

    id: EntityId
    label: str = Field(min_length=1, max_length=80)
    boundary: SchemaPolygon


class AnalysisOptions(EngineModel):
    min_wall_segment_mm: float = Field(
        default=100,
        ge=0,
        le=5000,
        description="ArchNova default: shortest wall pier left beside an opening.",
    )
    min_usable_width_mm: float = Field(
        default=1000,
        ge=0,
        le=50_000,
        description="ArchNova default: buildable regions narrower than this are flagged.",
    )
    room_rules: list[RoomDimensionRule] = Field(
        default_factory=list[RoomDimensionRule], max_length=50
    )
    restrictions: list[RestrictionZone] = Field(
        default_factory=list[RestrictionZone], max_length=50
    )


# --------------------------------------------------------------------------
# Plot and buildable area
# --------------------------------------------------------------------------


class PlotSide(StrEnum):
    FRONT = "front"
    REAR = "rear"
    LEFT = "left"
    RIGHT = "right"


class Bounds(EngineModel):
    min_x: float
    min_y: float
    max_x: float
    max_y: float
    width_mm: float
    depth_mm: float


class PlotVertex(EngineModel):
    index: int
    point: Point
    interior_angle_deg: float
    reflex: bool


class PlotEdge(EngineModel):
    index: int
    start: Point
    end: Point
    length_mm: float
    outward_bearing_deg: float = Field(description="True-north bearing the edge faces.")
    facing: str = Field(description="Nearest of N, NE, E, SE, S, SW, W, NW.")
    side: PlotSide
    road_facing: bool
    road_width_mm: float | None
    setback_mm: float
    depth_mm: float = Field(description="Plot depth measured inward, perpendicular to the edge.")


class PlotGeometry(EngineModel):
    boundary: list[Point]
    simple: bool
    convex: bool
    area_mm2: float
    area_m2: float
    perimeter_mm: float
    bounds: Bounds
    north_angle_deg: float
    front_edge_index: int
    vertices: list[PlotVertex]
    edges: list[PlotEdge]
    true_north_boundary: list[Point] = Field(
        description="The boundary in (east, north) coordinates: x = east, y = true north."
    )


class BuildableStatus(StrEnum):
    OK = "ok"
    EMPTY = "empty"
    INVALID_PLOT = "invalid_plot"


class BuildableRegion(EngineModel):
    boundary: list[Point]
    holes: list[list[Point]]
    area_mm2: float
    area_m2: float
    width_mm: float = Field(description="Diameter of the largest circle that fits.")


class BuildableArea(EngineModel):
    status: BuildableStatus
    method: str
    regions: list[BuildableRegion]
    area_mm2: float
    area_m2: float
    plot_ratio: float = Field(description="Buildable area / plot area.")
    restricted_area_mm2: float
    max_ground_coverage_mm2: float | None = Field(
        description="maxGroundCoverageRatio x plot area, when a limit is set."
    )
    max_footprint_mm2: float = Field(
        description="The smaller of the buildable area and the coverage limit."
    )
    max_total_floor_area_mm2: float | None = Field(
        description="maxFloorAreaRatio x plot area, when a limit is set."
    )


class SiteAnalysis(EngineModel):
    plot: PlotGeometry
    buildable: BuildableArea
    report: ValidationReport


# --------------------------------------------------------------------------
# Floor contents
# --------------------------------------------------------------------------


class Dimensions(EngineModel):
    width_mm: float = Field(description="Shorter side of the bounding rectangle on the room axis.")
    length_mm: float
    area_mm2: float
    area_m2: float


class ConnectionKind(StrEnum):
    DOOR = "door"
    PASSAGE = "passage"
    OPEN = "open"
    WALL = "wall"


class Adjacency(EngineModel):
    room_id: str
    shared_length_mm: float
    connections: list[ConnectionKind]
    opening_ids: list[str]


class RoomGeometry(EngineModel):
    id: str
    name: str
    type: RoomType
    simple: bool
    rectangular: bool
    open_space: bool = Field(description="Garden, parking, balcony or terrace.")
    axis_deg: float = Field(description="Plan angle of the room's longest side.")
    perimeter_mm: float
    centreline: Dimensions = Field(description="As drawn: room boundaries follow wall centrelines.")
    clear: Dimensions = Field(description="Inside wall faces (carpet area).")
    external: Dimensions = Field(description="Outside wall faces.")
    clear_boundary: list[Point]
    wall_coverage_ratio: float = Field(description="Share of the boundary that has walls.")
    within_plot: bool
    within_buildable: bool
    adjacent: list[Adjacency]


class JunctionKind(StrEnum):
    CORNER = "corner"
    TEE = "tee"
    CONTINUATION = "continuation"


class WallJunction(EngineModel):
    wall_id: str
    kind: JunctionKind
    at: Point
    at_end: str | None = Field(description="'start' or 'end' of this wall, or null if mid-wall.")


class WallGeometry(EngineModel):
    id: str
    kind: WallKind
    length_mm: float
    thickness_mm: float
    height_mm: float
    angle_deg: float
    footprint: list[Point]
    left_room_ids: list[str]
    right_room_ids: list[str]
    faces_outside: bool
    shared: bool
    junctions: list[WallJunction]
    opening_ids: list[str]


class OpeningGeometry(EngineModel):
    id: str
    wall_id: str
    kind: OpeningKind
    start_offset_mm: float
    end_offset_mm: float
    width_mm: float
    sill_height_mm: float
    head_height_mm: float
    start: Point
    end: Point
    center: Point
    connects: list[str] = Field(description="Room ids on either side; 'outside' for the exterior.")


class StairGeometry(EngineModel):
    id: str
    type: StairType
    from_level: int
    to_level: int
    rise_mm: float | None
    risers: int | None
    actual_riser_mm: float | None
    treads: int | None
    total_going_mm: float | None
    footprint_area_mm2: float
    fits: bool | None = Field(description="Flights fit the footprint (null if not checkable).")
    arrival_room_ids: list[str]


class FloorGeometry(EngineModel):
    id: str
    level: int
    name: str
    elevation_mm: float
    height_mm: float
    top_elevation_mm: float
    gross_area_mm2: float = Field(description="Union of rooms and wall bodies.")
    enclosed_area_mm2: float = Field(
        description="As gross, excluding balconies, terraces, gardens and parking."
    )
    footprint: list[BuildableRegion]
    rooms: list[RoomGeometry]
    walls: list[WallGeometry]
    openings: list[OpeningGeometry]
    staircases: list[StairGeometry]


class BuildingMetrics(EngineModel):
    floors_at_or_above_ground: int
    basements: int
    height_mm: float = Field(
        description="Ground to top of the top floor plus parapet (flat roof) — eaves for "
        "sloped roofs, whose ridge is not modelled."
    )
    ground_coverage_mm2: float = Field(
        description="Area covered by the enclosed parts of any floor at or above ground."
    )
    ground_coverage_ratio: float | None
    total_floor_area_mm2: float = Field(
        description="Sum of enclosed areas of the floors at or above ground."
    )
    floor_area_ratio: float | None
    definitions: str


class CirculationSummary(EngineModel):
    checked: bool
    reachable_room_ids: list[str]
    unreachable_room_ids: list[str]


class DesignAnalysis(EngineModel):
    schema_version: str
    plot: PlotGeometry
    buildable: BuildableArea
    floors: list[FloorGeometry]
    metrics: BuildingMetrics
    circulation: CirculationSummary
    report: ValidationReport

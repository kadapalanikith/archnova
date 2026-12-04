"""Canonical ArchNova design document — schema version 1.0.0.

This module is the single source of truth for the design schema. The JSON
Schema in ``packages/design-schema/schema`` and the TypeScript types in
``packages/design-schema/src`` are generated from it
(``pnpm schema:generate``). Never edit the generated files by hand.

Conventions (see docs/DESIGN_SCHEMA.md):

* All lengths are millimetres (floats; tools snap to whole millimetres).
* Plan coordinates: +x points to the plot's "right", +y to the plot's "up".
  ``site.northAngleDeg`` is the clockwise angle from +y to true north, so
  0 means +y is true north.
* Polygons are a list of vertices in counter-clockwise order, without
  repeating the first vertex at the end. Edge ``i`` runs from vertex ``i``
  to vertex ``(i + 1) % n``.
* Room boundaries follow wall centrelines; clear (carpet) dimensions are
  derived by the geometry engine, never stored.
* Floor elevations are derived from ``building.plinthHeightMm`` and the
  heights of the floors below, never stored.

The validators here enforce *structural* integrity only (types, ranges,
references, polygon orientation). Geometric validation — overlaps,
containment within setbacks, wall/room consistency — belongs to the geometry
engine (``app/engines``), which reports issues instead of rejecting input so
that a user can open and repair an imperfect design.
"""

from __future__ import annotations

import math
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator
from pydantic.alias_generators import to_camel

DESIGN_SCHEMA_VERSION = "1.0.0"

# Largest coordinate or length accepted: 1 km. Guards against unit mix-ups
# (e.g. metres entered as millimetres scaled twice) and float blow-ups.
_MAX_MM = 1_000_000.0
# Lengths below this are treated as zero (sub-millimetre noise).
_EPSILON_MM = 0.5

Coordinate = Annotated[float, Field(ge=-_MAX_MM, le=_MAX_MM)]
LengthMm = Annotated[float, Field(gt=0, le=_MAX_MM)]
NonNegativeMm = Annotated[float, Field(ge=0, le=_MAX_MM)]
EntityId = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")]
AngleDeg = Annotated[float, Field(ge=0, lt=360)]


class SchemaModel(BaseModel):
    """Base for every schema object: camelCase JSON, unknown keys rejected."""

    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        extra="forbid",
        allow_inf_nan=False,
    )


# --------------------------------------------------------------------------
# Geometry primitives
# --------------------------------------------------------------------------


class Point(SchemaModel):
    x: Coordinate
    y: Coordinate


def signed_area(vertices: list[Point]) -> float:
    """Shoelace formula. Positive for counter-clockwise polygons (mm²)."""
    total = 0.0
    for i, a in enumerate(vertices):
        b = vertices[(i + 1) % len(vertices)]
        total += a.x * b.y - b.x * a.y
    return total / 2.0


def _validate_polygon(vertices: list[Point]) -> list[Point]:
    for i, a in enumerate(vertices):
        b = vertices[(i + 1) % len(vertices)]
        if math.hypot(b.x - a.x, b.y - a.y) < _EPSILON_MM:
            raise ValueError(
                f"polygon vertices {i} and {(i + 1) % len(vertices)} coincide; "
                "do not repeat the first vertex at the end"
            )
    area = signed_area(vertices)
    if abs(area) < _EPSILON_MM**2:
        raise ValueError("polygon has zero area")
    if area < 0:
        raise ValueError("polygon vertices must be in counter-clockwise order")
    return vertices


Polygon = Annotated[
    list[Point],
    Field(min_length=3, max_length=512),
    AfterValidator(_validate_polygon),
]


# --------------------------------------------------------------------------
# Site
# --------------------------------------------------------------------------


class RoadFrontage(SchemaModel):
    """A road running along one edge of the site boundary."""

    edge_index: int = Field(ge=0)
    width_mm: LengthMm
    name: str | None = Field(default=None, max_length=120)


class EdgeSetback(SchemaModel):
    edge_index: int = Field(ge=0)
    distance_mm: NonNegativeMm


class Setbacks(SchemaModel):
    """Required open distance from each boundary edge.

    ``perEdge`` overrides ``defaultMm`` for the listed edges.
    """

    default_mm: NonNegativeMm = 0
    per_edge: list[EdgeSetback] = Field(default_factory=list[EdgeSetback])

    @model_validator(mode="after")
    def _unique_edges(self) -> Self:
        edges = [s.edge_index for s in self.per_edge]
        if len(edges) != len(set(edges)):
            raise ValueError("setbacks.perEdge lists the same edge more than once")
        return self


class ConstraintSource(StrEnum):
    USER = "user"
    REGULATION = "regulation"


class DesignConstraints(SchemaModel):
    """Limits the design must respect. All optional; unset means unconstrained.

    ``source`` records whether the values came from the user or from a
    (user-confirmed) local regulation, so the UI can explain them.
    """

    source: ConstraintSource = ConstraintSource.USER
    max_floors: int | None = Field(default=None, ge=1, le=10)
    max_height_mm: LengthMm | None = None
    max_ground_coverage_ratio: float | None = Field(default=None, gt=0, le=1)
    max_floor_area_ratio: float | None = Field(default=None, gt=0, le=20)


class Site(SchemaModel):
    boundary: Polygon
    north_angle_deg: AngleDeg = 0
    roads: list[RoadFrontage] = Field(default_factory=list[RoadFrontage])
    setbacks: Setbacks = Field(default_factory=Setbacks)

    @model_validator(mode="after")
    def _edge_indices_in_range(self) -> Self:
        n = len(self.boundary)
        for road in self.roads:
            if road.edge_index >= n:
                raise ValueError(f"road edgeIndex {road.edge_index} out of range (0..{n - 1})")
        for setback in self.setbacks.per_edge:
            if setback.edge_index >= n:
                raise ValueError(
                    f"setback edgeIndex {setback.edge_index} out of range (0..{n - 1})"
                )
        return self


# --------------------------------------------------------------------------
# Floor contents
# --------------------------------------------------------------------------


class RoomType(StrEnum):
    LIVING = "living"
    DINING = "dining"
    KITCHEN = "kitchen"
    MASTER_BEDROOM = "master_bedroom"
    BEDROOM = "bedroom"
    GUEST_BEDROOM = "guest_bedroom"
    CHILDREN_BEDROOM = "children_bedroom"
    BATHROOM = "bathroom"
    TOILET = "toilet"
    POOJA = "pooja"
    STUDY = "study"
    UTILITY = "utility"
    STORE = "store"
    FOYER = "foyer"
    CORRIDOR = "corridor"
    STAIRCASE = "staircase"
    BALCONY = "balcony"
    TERRACE = "terrace"
    PARKING = "parking"
    GARDEN = "garden"
    OTHER = "other"


class Room(SchemaModel):
    id: EntityId
    name: str = Field(min_length=1, max_length=80)
    type: RoomType
    boundary: Polygon
    ceiling_height_mm: LengthMm | None = None


class WallKind(StrEnum):
    EXTERIOR = "exterior"
    INTERIOR = "interior"
    PARAPET = "parapet"


class Wall(SchemaModel):
    """A straight wall segment along its centreline."""

    id: EntityId
    start: Point
    end: Point
    thickness_mm: LengthMm
    kind: WallKind
    height_mm: LengthMm | None = Field(
        default=None, description="Overrides the floor height when set."
    )
    load_bearing: bool = False

    @property
    def length_mm(self) -> float:
        return math.hypot(self.end.x - self.start.x, self.end.y - self.start.y)

    @model_validator(mode="after")
    def _non_degenerate(self) -> Self:
        if self.length_mm < _EPSILON_MM:
            raise ValueError(f"wall {self.id} has zero length")
        return self


class OpeningKind(StrEnum):
    DOOR = "door"
    WINDOW = "window"
    PASSAGE = "passage"  # an opening with no leaf, e.g. an arch


class DoorOperation(StrEnum):
    HINGED_SINGLE = "hinged_single"
    HINGED_DOUBLE = "hinged_double"
    SLIDING = "sliding"
    FOLDING = "folding"


class WallEnd(StrEnum):
    START = "start"
    END = "end"


class WallSide(StrEnum):
    """Side of a wall when walking from its start to its end."""

    LEFT = "left"
    RIGHT = "right"


class DoorSpec(SchemaModel):
    operation: DoorOperation = DoorOperation.HINGED_SINGLE
    hinge_end: WallEnd = WallEnd.START
    swing_side: WallSide = WallSide.LEFT
    is_main_entrance: bool = False


class WindowOperation(StrEnum):
    CASEMENT = "casement"
    SLIDING = "sliding"
    FIXED = "fixed"
    LOUVERED = "louvered"


class WindowSpec(SchemaModel):
    operation: WindowOperation = WindowOperation.CASEMENT


class Opening(SchemaModel):
    """A door, window or passage hosted by a wall.

    ``offsetMm`` is measured along the wall from its start point to the
    opening's near edge.
    """

    id: EntityId
    wall_id: EntityId
    kind: OpeningKind
    offset_mm: NonNegativeMm
    width_mm: LengthMm
    height_mm: LengthMm
    sill_height_mm: NonNegativeMm = 0
    door: DoorSpec | None = None
    window: WindowSpec | None = None

    @model_validator(mode="after")
    def _spec_matches_kind(self) -> Self:
        if self.kind is OpeningKind.DOOR and self.door is None:
            self.door = DoorSpec()
        if self.kind is OpeningKind.WINDOW and self.window is None:
            self.window = WindowSpec()
        if self.kind is not OpeningKind.DOOR and self.door is not None:
            raise ValueError(f"opening {self.id}: 'door' is only valid when kind is 'door'")
        if self.kind is not OpeningKind.WINDOW and self.window is not None:
            raise ValueError(f"opening {self.id}: 'window' is only valid when kind is 'window'")
        return self


class StairType(StrEnum):
    STRAIGHT = "straight"
    L_SHAPED = "l_shaped"
    U_SHAPED = "u_shaped"
    SPIRAL = "spiral"


class Staircase(SchemaModel):
    """A stair whose footprint lies on this floor and rises to ``toLevel``."""

    id: EntityId
    type: StairType
    boundary: Polygon
    to_level: int
    width_mm: LengthMm
    riser_height_mm: LengthMm
    tread_depth_mm: LengthMm


class FurnitureItem(SchemaModel):
    id: EntityId
    catalog_id: str = Field(min_length=1, max_length=80)
    label: str | None = Field(default=None, max_length=80)
    center: Point
    rotation_deg: AngleDeg = 0
    width_mm: LengthMm
    depth_mm: LengthMm
    height_mm: LengthMm | None = None
    room_id: EntityId | None = None


class Floor(SchemaModel):
    id: EntityId
    level: int = Field(ge=-3, le=10, description="0 is the ground floor; negative is basement.")
    name: str = Field(min_length=1, max_length=80)
    height_mm: LengthMm = Field(description="Floor-to-floor height.")
    rooms: list[Room] = Field(default_factory=list[Room])
    walls: list[Wall] = Field(default_factory=list[Wall])
    openings: list[Opening] = Field(default_factory=list[Opening])
    staircases: list[Staircase] = Field(default_factory=list[Staircase])
    furniture: list[FurnitureItem] = Field(default_factory=list[FurnitureItem])

    @model_validator(mode="after")
    def _references_resolve(self) -> Self:
        walls = {w.id: w for w in self.walls}
        for opening in self.openings:
            wall = walls.get(opening.wall_id)
            if wall is None:
                raise ValueError(
                    f"opening {opening.id} references wall {opening.wall_id}, "
                    f"which is not on floor {self.id}"
                )
            if opening.offset_mm + opening.width_mm > wall.length_mm + _EPSILON_MM:
                raise ValueError(
                    f"opening {opening.id} extends past the end of wall {wall.id} "
                    f"(offset {opening.offset_mm:g} + width {opening.width_mm:g} "
                    f"> length {wall.length_mm:g} mm)"
                )
            wall_height = wall.height_mm or self.height_mm
            if opening.sill_height_mm + opening.height_mm > wall_height + _EPSILON_MM:
                raise ValueError(
                    f"opening {opening.id} is taller than wall {wall.id} "
                    f"({opening.sill_height_mm:g} + {opening.height_mm:g} > {wall_height:g} mm)"
                )
        room_ids = {r.id for r in self.rooms}
        for item in self.furniture:
            if item.room_id is not None and item.room_id not in room_ids:
                raise ValueError(
                    f"furniture {item.id} references room {item.room_id}, "
                    f"which is not on floor {self.id}"
                )
        return self


# --------------------------------------------------------------------------
# Building and document
# --------------------------------------------------------------------------


class RoofType(StrEnum):
    FLAT = "flat"
    SHED = "shed"
    GABLE = "gable"
    HIP = "hip"


class Roof(SchemaModel):
    type: RoofType = RoofType.FLAT
    parapet_height_mm: NonNegativeMm = 1000
    pitch_deg: float | None = Field(default=None, gt=0, lt=60)

    @model_validator(mode="after")
    def _pitch_required_for_sloped(self) -> Self:
        if self.type is RoofType.FLAT and self.pitch_deg is not None:
            raise ValueError("a flat roof has no pitchDeg")
        if self.type is not RoofType.FLAT and self.pitch_deg is None:
            raise ValueError(f"a {self.type.value} roof needs pitchDeg")
        return self


class BuildingDefaults(SchemaModel):
    """Defaults applied when generating or adding new elements."""

    exterior_wall_thickness_mm: LengthMm = 230
    interior_wall_thickness_mm: LengthMm = 115
    floor_height_mm: LengthMm = 3000


class Building(SchemaModel):
    plinth_height_mm: NonNegativeMm = 450
    defaults: BuildingDefaults = Field(default_factory=BuildingDefaults)
    roof: Roof = Field(default_factory=Roof)
    floors: list[Floor] = Field(min_length=1, max_length=14)

    @model_validator(mode="after")
    def _floors_form_a_stack(self) -> Self:
        levels = [f.level for f in self.floors]
        if levels != sorted(levels):
            raise ValueError("floors must be ordered by level, lowest first")
        if len(levels) != len(set(levels)):
            raise ValueError("two floors share the same level")
        if levels != list(range(levels[0], levels[0] + len(levels))):
            raise ValueError("floor levels must be consecutive (no gaps)")
        if 0 not in levels:
            raise ValueError("a building needs a ground floor (level 0)")
        level_set = set(levels)
        for floor in self.floors:
            for stair in floor.staircases:
                if stair.to_level == floor.level or stair.to_level not in level_set:
                    raise ValueError(
                        f"staircase {stair.id} on level {floor.level} leads to "
                        f"level {stair.to_level}, which is not another floor"
                    )
        return self

    def floor_elevation_mm(self, level: int) -> float:
        """Finished-floor elevation relative to ground (derived, never stored).

        The ground floor sits on the plinth; basements stack downwards from it.
        """
        heights = {f.level: f.height_mm for f in self.floors}
        if level not in heights:
            raise KeyError(level)
        if level >= 0:
            return self.plinth_height_mm + sum(heights[lv] for lv in range(0, level))
        return self.plinth_height_mm - sum(heights[lv] for lv in range(level, 0))


class DisplayUnits(StrEnum):
    METRIC = "metric"
    IMPERIAL = "imperial"


class Provenance(StrEnum):
    MANUAL = "manual"
    GENERATOR = "generator"
    ASSISTANT = "assistant"
    IMPORT = "import"


class DesignMetadata(SchemaModel):
    name: str = Field(min_length=1, max_length=120)
    display_units: DisplayUnits = DisplayUnits.METRIC
    provenance: Provenance = Provenance.MANUAL
    generator_version: str | None = Field(default=None, max_length=40)


class DesignDocument(SchemaModel):
    """Root of a design. Drives 2D, 3D, Vastu analysis, AI edits and export."""

    schema_version: Literal["1.0.0"]
    metadata: DesignMetadata
    site: Site
    constraints: DesignConstraints = Field(default_factory=DesignConstraints)
    building: Building

    @model_validator(mode="after")
    def _ids_unique(self) -> Self:
        seen: set[str] = set()
        for floor in self.building.floors:
            ids = [floor.id]
            ids += [r.id for r in floor.rooms]
            ids += [w.id for w in floor.walls]
            ids += [o.id for o in floor.openings]
            ids += [s.id for s in floor.staircases]
            ids += [f.id for f in floor.furniture]
            for entity_id in ids:
                if entity_id in seen:
                    raise ValueError(f"id {entity_id!r} is used more than once")
                seen.add(entity_id)
        return self

"""Design preferences: what the user wants beyond the brief's room counts.

Every preference carries an explicit :class:`Priority`. The normaliser keeps
it as given: a preference is never promoted to a mandatory constraint
(ARCHITECTURE ADR-027). Preferences name rooms by :class:`RoomType` and apply
to every room of that type in the programme.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Self

from pydantic import Field, model_validator

from app.engines.geometry.issues import EngineModel
from app.schemas.design.models import RoomType

MAX_PREFERENCES = 50


class Priority(StrEnum):
    """How firmly an item must be met.

    mandatory: a candidate that misses it is not offered.
    strong / optional: scored; strong weighs more than optional.
    """

    MANDATORY = "mandatory"
    STRONG = "strong"
    OPTIONAL = "optional"


class SizePreference(EngineModel):
    """Sizes for every room of one type. At least one value is required."""

    room_type: RoomType
    min_width_mm: float | None = Field(default=None, gt=0, le=50_000)
    min_area_m2: float | None = Field(default=None, gt=0, le=2_000)
    target_area_m2: float | None = Field(default=None, gt=0, le=2_000)
    max_area_m2: float | None = Field(default=None, gt=0, le=2_000)
    priority: Priority

    @model_validator(mode="after")
    def _has_a_value(self) -> Self:
        values = (self.min_width_mm, self.min_area_m2, self.target_area_m2, self.max_area_m2)
        if all(v is None for v in values):
            raise ValueError("give at least one of minWidthMm, minAreaM2, targetAreaM2, maxAreaM2")
        return self


class Relation(StrEnum):
    ADJACENT = "adjacent"  # share a wall
    CONNECTED = "connected"  # a door between them
    NEAR = "near"  # a short walk apart
    APART = "apart"  # do not share a wall


class AdjacencyPreference(EngineModel):
    """Every room of ``room_type`` relates to a room of ``other_type``.

    For ``apart`` it is every pair. The same type on both sides means rooms of
    that type relative to each other (e.g. bedrooms apart).
    """

    room_type: RoomType
    other_type: RoomType
    relation: Relation
    priority: Priority


class FloorPreference(EngineModel):
    """The levels on which rooms of one type may be placed."""

    room_type: RoomType
    levels: list[int] = Field(min_length=1, max_length=14)
    priority: Priority

    @model_validator(mode="after")
    def _unique_levels(self) -> Self:
        if len(set(self.levels)) != len(self.levels):
            raise ValueError("levels must be unique")
        self.levels = sorted(self.levels)
        return self


class DaylightNeed(StrEnum):
    EXTERIOR_WINDOW = "exterior_window"
    CROSS_VENTILATION = "cross_ventilation"  # windows on two different sides


class DaylightPreference(EngineModel):
    room_types: list[RoomType] = Field(min_length=1, max_length=21)
    need: DaylightNeed
    priority: Priority


class AccessibilityPreference(EngineModel):
    step_free_entrance: bool = False
    bedroom_on_entrance_floor: bool = False
    min_door_width_mm: float | None = Field(default=None, ge=600, le=2_000)
    priority: Priority


class Direction(StrEnum):
    """A zone of the plot relative to true north (Vastu's eight zones + centre)."""

    NORTH = "N"
    NORTH_EAST = "NE"
    EAST = "E"
    SOUTH_EAST = "SE"
    SOUTH = "S"
    SOUTH_WEST = "SW"
    WEST = "W"
    NORTH_WEST = "NW"
    CENTRE = "C"


class DirectionPreference(EngineModel):
    """Rooms of this type in one of ``zones``: a preference the user states."""

    room_type: RoomType
    zones: list[Direction] = Field(min_length=1, max_length=9)
    priority: Priority


class EntrancePreference(EngineModel):
    zones: list[Direction] = Field(min_length=1, max_length=9)
    priority: Priority


class VastuPreferences(EngineModel):
    """Only the user's own direction preferences; ArchNova ships no Vastu rules."""

    enabled: bool = False
    placements: list[DirectionPreference] = Field(
        default_factory=list[DirectionPreference], max_length=MAX_PREFERENCES
    )
    entrance: EntrancePreference | None = None


class ConstructionLimit(EngineModel):
    """A cap on total built-up area, given directly or as budget / cost rate."""

    max_built_up_area_m2: float | None = Field(default=None, gt=0, le=100_000)
    budget_amount: float | None = Field(default=None, gt=0)
    cost_per_m2: float | None = Field(default=None, gt=0)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    priority: Priority

    @model_validator(mode="after")
    def _complete(self) -> Self:
        if (self.budget_amount is None) != (self.cost_per_m2 is None):
            raise ValueError("budgetAmount and costPerM2 must be given together")
        if self.max_built_up_area_m2 is None and self.budget_amount is None:
            raise ValueError("give maxBuiltUpAreaM2, or budgetAmount with costPerM2")
        return self


class DesignPreferences(EngineModel):
    sizes: list[SizePreference] = Field(
        default_factory=list[SizePreference], max_length=MAX_PREFERENCES
    )
    adjacency: list[AdjacencyPreference] = Field(
        default_factory=list[AdjacencyPreference], max_length=MAX_PREFERENCES
    )
    floors: list[FloorPreference] = Field(
        default_factory=list[FloorPreference], max_length=MAX_PREFERENCES
    )
    daylight: list[DaylightPreference] = Field(
        default_factory=list[DaylightPreference], max_length=MAX_PREFERENCES
    )
    accessibility: AccessibilityPreference | None = None
    privacy: Priority | None = Field(
        default=None,
        description="Keep bedrooms and their bathrooms away from the entrance and living areas.",
    )
    vastu: VastuPreferences = Field(default_factory=VastuPreferences)
    construction: ConstructionLimit | None = None

    @model_validator(mode="after")
    def _one_per_room_type(self) -> Self:
        # Two size (or floor) preferences for one room type would need the
        # engine to pick between them; the caller must send one.
        for label, types in (
            ("sizes", [p.room_type for p in self.sizes]),
            ("floors", [p.room_type for p in self.floors]),
            ("vastu.placements", [p.room_type for p in self.vastu.placements]),
        ):
            if len(types) != len(set(types)):
                raise ValueError(f"{label}: one entry per room type")
        pairs = [(frozenset((p.room_type, p.other_type)), p.relation) for p in self.adjacency]
        if len(pairs) != len(set(pairs)):
            raise ValueError("adjacency: one entry per pair of room types and relation")
        return self

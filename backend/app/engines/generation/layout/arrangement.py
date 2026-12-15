"""An arrangement: exactly where rooms and openings go, before any walls exist.

Coordinates are whole millimetres in the envelope's own axes: x from the left
along the front, y from the front to the rear. Room rectangles follow wall
centrelines, as in the design schema.
"""

from __future__ import annotations

import re
from collections import Counter
from enum import StrEnum
from itertools import combinations
from typing import Self

from pydantic import Field, model_validator

from app.engines.generation.layout.envelope import Envelope
from app.engines.generation.layout.models import LayoutReason
from app.engines.geometry.floorplan import OUTSIDE
from app.engines.geometry.issues import EngineModel
from app.schemas.design.models import EntityId, OpeningKind, RoomType

# Ids this package or Phase 4 gives a meaning to.
_RESERVED_ID = re.compile(r"outside|floor-.*|gen-(wall|door|window|passage)-.*")
# These need parapets, which arrive with upper floors (Stage 6).
_UNSUPPORTED_TYPES = frozenset({RoomType.BALCONY, RoomType.TERRACE})


class Side(StrEnum):
    FRONT = "front"
    RIGHT = "right"
    REAR = "rear"
    LEFT = "left"


class PlacedRoom(EngineModel):
    id: EntityId
    name: str = Field(min_length=1, max_length=80)
    type: RoomType
    x_mm: int = Field(ge=0)
    y_mm: int = Field(ge=0)
    width_mm: int = Field(gt=0)
    depth_mm: int = Field(gt=0)

    @property
    def x2_mm(self) -> int:
        return self.x_mm + self.width_mm

    @property
    def y2_mm(self) -> int:
        return self.y_mm + self.depth_mm


class PlacedOpening(EngineModel):
    """A door, window or passage from ``room_id`` to another room or outside.

    ``side`` says which side of the room faces outside; between two rooms it
    follows from where they meet. ``offset_mm`` runs from the left or front end
    of the room's side to the opening's near edge; without one the opening is
    centred on the longest wall available. Doors swing into ``room_id``.
    """

    room_id: EntityId
    to: EntityId = OUTSIDE
    side: Side | None = None
    kind: OpeningKind
    offset_mm: int | None = Field(default=None, ge=0)
    width_mm: int = Field(gt=0)
    height_mm: int = Field(gt=0)
    sill_mm: int = Field(default=0, ge=0)
    main_entrance: bool = False

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if (self.side is not None) != (self.to == OUTSIDE):
            raise ValueError("give a side for an opening to the outside, and only then")
        if self.kind is not OpeningKind.WINDOW and self.sill_mm:
            raise ValueError("only windows have a sill")
        if self.main_entrance and not (self.kind is OpeningKind.DOOR and self.to == OUTSIDE):
            raise ValueError("the main entrance must be a door to the outside")
        return self

    @property
    def label(self) -> str:
        target = f"outside ({self.side})" if self.side else self.to
        return f"{self.kind.value.capitalize()} from {self.room_id} to {target}"


class Arrangement(EngineModel):
    rooms: list[PlacedRoom] = Field(min_length=1)
    openings: list[PlacedOpening]


class ArrangementError(ValueError):
    """The arrangement cannot be built as given. Nothing was adjusted or dropped."""

    def __init__(self, reasons: list[LayoutReason]) -> None:
        super().__init__("; ".join(r.message for r in reasons))
        self.reasons = reasons


def reason(code: str, message: str, *room_ids: str) -> LayoutReason:
    return LayoutReason(code=f"arrangement.{code}", message=message, room_ids=list(room_ids))


def check_rooms(
    rooms: list[PlacedRoom], envelope: Envelope, exterior_wall_mm: float, max_rooms: int
) -> list[LayoutReason]:
    """Everything that would stop the rooms from getting consistent walls."""
    found: list[LayoutReason] = []
    if len(rooms) > max_rooms:
        found.append(reason("too_many_rooms", f"{len(rooms)} rooms; the limit is {max_rooms}."))
    for room_id, count in sorted(Counter(r.id for r in rooms).items()):
        if count > 1:
            found.append(reason("duplicate_id", f"{count} rooms have the id {room_id}.", room_id))
    for r in rooms:
        if _RESERVED_ID.fullmatch(r.id):
            found.append(reason("reserved_id", f"The id {r.id} is reserved.", r.id))
        if r.type in _UNSUPPORTED_TYPES:
            found.append(
                reason("unsupported_room_type", f"{r.id}: {r.type} is not supported yet.", r.id)
            )
        past = max(r.x2_mm - envelope.width_mm, r.y2_mm - envelope.depth_mm)
        if past > 0:
            found.append(
                reason("outside_envelope", f"{r.id} is {past} mm outside the envelope.", r.id)
            )
    for a, b in combinations(rooms, 2):
        dx = max(a.x_mm, b.x_mm) - min(a.x2_mm, b.x2_mm)  # negative: they overlap in x
        dy = max(a.y_mm, b.y_mm) - min(a.y2_mm, b.y2_mm)
        if dx < 0 and dy < 0:
            found.append(
                reason(
                    "rooms_overlap", f"{a.id} and {b.id} overlap by {-dx} x {-dy} mm.", a.id, b.id
                )
            )
        elif min(dx, dy) < 0 < max(dx, dy) < exterior_wall_mm:
            found.append(
                reason(
                    "narrow_gap",
                    f"{a.id} and {b.id} are {max(dx, dy)} mm apart: too close for two walls, "
                    "and not touching.",
                    a.id,
                    b.id,
                )
            )
    return found

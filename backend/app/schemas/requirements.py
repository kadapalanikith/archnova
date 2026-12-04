"""Building requirements: what the user wants in the house (the brief).

This is project *input*, not design geometry, so it is not part of the
canonical design document. Room vocabulary reuses the design schema's
``RoomType`` so requirements and designs speak the same language.
"""

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Self

from pydantic import AfterValidator, Field, model_validator

from app.schemas.common import APIModel
from app.schemas.design.models import RoomType


def _not_blank(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("must not be blank")
    return value


class KitchenStyle(StrEnum):
    CLOSED = "closed"
    SEMI_OPEN = "semi_open"
    OPEN = "open"


class DiningArrangement(StrEnum):
    SEPARATE = "separate"
    WITH_LIVING = "with_living"
    WITH_KITCHEN = "with_kitchen"
    NONE = "none"


class StaircaseKind(StrEnum):
    INTERNAL = "internal"
    EXTERNAL = "external"
    NONE = "none"


# Rooms that can be requested in addition to the core programme.
ADDITIONAL_ROOM_TYPES: frozenset[RoomType] = frozenset(
    {
        RoomType.GUEST_BEDROOM,
        RoomType.CHILDREN_BEDROOM,
        RoomType.POOJA,
        RoomType.STUDY,
        RoomType.UTILITY,
        RoomType.STORE,
        RoomType.FOYER,
        RoomType.TOILET,
    }
)


class KitchenRequirement(APIModel):
    count: int = Field(default=1, ge=0, le=3)
    style: KitchenStyle = KitchenStyle.CLOSED


class ParkingRequirement(APIModel):
    cars: int = Field(default=1, ge=0, le=10)
    two_wheelers: int = Field(default=0, ge=0, le=20)
    covered: bool = True


class AdditionalRoom(APIModel):
    type: RoomType
    count: int = Field(default=1, ge=1, le=10)

    @model_validator(mode="after")
    def _allowed_type(self) -> Self:
        if self.type not in ADDITIONAL_ROOM_TYPES:
            allowed = ", ".join(sorted(t.value for t in ADDITIONAL_ROOM_TYPES))
            raise ValueError(f"'{self.type.value}' cannot be added as an extra room ({allowed})")
        return self


class CustomRoom(APIModel):
    name: Annotated[str, Field(min_length=1, max_length=80), AfterValidator(_not_blank)]
    count: int = Field(default=1, ge=1, le=10)
    approx_area_sqm: float | None = Field(default=None, gt=0, le=500)


class BuildingRequirements(APIModel):
    """The brief. Counts are for the whole building, across all floors."""

    bedrooms: int = Field(default=2, ge=0, le=20)
    bathrooms: int = Field(default=2, ge=0, le=20)
    attached_bathrooms: int = Field(default=1, ge=0, le=20)
    kitchen: KitchenRequirement = Field(default_factory=KitchenRequirement)
    living_rooms: int = Field(default=1, ge=0, le=5)
    dining: DiningArrangement = DiningArrangement.SEPARATE
    parking: ParkingRequirement = Field(default_factory=ParkingRequirement)
    balconies: int = Field(default=0, ge=0, le=20)
    staircase: StaircaseKind = StaircaseKind.INTERNAL
    additional_rooms: list[AdditionalRoom] = Field(
        default_factory=list[AdditionalRoom], max_length=8
    )
    custom_rooms: list[CustomRoom] = Field(default_factory=list[CustomRoom], max_length=20)
    notes: str = Field(default="", max_length=4000)

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.attached_bathrooms > self.bathrooms:
            raise ValueError("attachedBathrooms cannot exceed bathrooms")
        if self.attached_bathrooms > self.bedrooms:
            raise ValueError("attachedBathrooms cannot exceed bedrooms")
        types = [room.type for room in self.additional_rooms]
        if len(types) != len(set(types)):
            raise ValueError("each additional room type may appear only once; use count")
        return self


class RequirementsIn(APIModel):
    requirements: BuildingRequirements


class RequirementsOut(RequirementsIn):
    updated_at: datetime

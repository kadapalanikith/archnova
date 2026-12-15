"""The smallest sizes ArchNova shrinks its own defaults to. Change them only here.

These are design heuristics: sums of typical furniture, fixtures and room to move,
in clear millimetres inside the walls. They are not building-code requirements, no
architect or published standard has confirmed them, and a plan that meets them
must not be described as compliant with anything.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

from app.engines.generation.programme import (
    CombinedType,
    PlanningType,
    ProgrammeRoom,
    SizeKind,
    Source,
)
from app.schemas.design.models import RoomType


@dataclass(frozen=True)
class MinimumSize:
    """A clear rectangle that must fit in the room, either way round."""

    width_mm: float
    depth_mm: float
    assumption: str
    uncertain: bool = False  # depends most on how a household lives: review first

    @property
    def area_m2(self) -> float:
        return self.width_mm * self.depth_mm / 1e6


_BEDROOM = MinimumSize(
    2700, 3150, "W: bed 1500, 600 each side. D: bed 1950, wardrobe 600, gap 600."
)

FUNCTIONAL_MINIMUMS: dict[PlanningType, MinimumSize] = {
    RoomType.LIVING: MinimumSize(
        3000,
        3500,
        "W: sofa 900, gap 400, table 600, walkway 700, TV unit 400. "
        "D: sofa 2100, armchair 800, passage 600.",
    ),
    CombinedType.LIVING_WITH_DINING: MinimumSize(
        3000, 5300, "Living 3500 and dining 2400 deep, sharing one 600 walkway."
    ),
    RoomType.DINING: MinimumSize(
        2400, 2400, "Table for four, 1200 x 800. W: 800 each side for chairs. D: 600 at each end."
    ),
    RoomType.KITCHEN: MinimumSize(
        1800,
        2700,
        "W: counter 600, standing space 1200. D: sink 800, worktop 700, hob 600, fridge 600.",
        uncertain=True,
    ),
    CombinedType.KITCHEN_WITH_DINING: MinimumSize(
        2400,
        4500,
        "Kitchen 2700 and dining 2400 deep, sharing one 600 walkway.",
        uncertain=True,
    ),
    RoomType.MASTER_BEDROOM: MinimumSize(
        3000, 3300, "W: bed 1800, 600 each side. D: bed 2000, wardrobe 600, gap 700."
    ),
    RoomType.BEDROOM: _BEDROOM,
    RoomType.GUEST_BEDROOM: _BEDROOM,
    RoomType.CHILDREN_BEDROOM: MinimumSize(
        2400, 3100, "W: two 900 beds, gap 600. D: bed 1900, desk 600, gap 600."
    ),
    RoomType.BATHROOM: MinimumSize(
        1200, 2100, "W: WC 650, space in front 550. D: shower 800, WC 700, basin 600."
    ),
    RoomType.TOILET: MinimumSize(900, 1300, "W: WC space. D: WC 700, space in front 600."),
    RoomType.POOJA: MinimumSize(
        900, 1350, "One person seated. D: altar 450, sitting space 900.", uncertain=True
    ),
    RoomType.STUDY: MinimumSize(
        1800, 2100, "W: desk 1200, passage 600. D: desk 600, chair 900, shelf or passage 600."
    ),
    RoomType.UTILITY: MinimumSize(
        1300, 1500, "W: washing machine 700, sink 600. D: machine 600, standing space 900."
    ),
    RoomType.STORE: MinimumSize(
        1100, 1200, "W: shelf 400, standing space 700. D: a 1200 run of shelving."
    ),
    RoomType.FOYER: MinimumSize(
        1200, 1500, "A 1000 entrance door, its swing and room to step aside."
    ),
    RoomType.BALCONY: MinimumSize(900, 1500, "One chair and a door opening onto the balcony."),
    RoomType.OTHER: MinimumSize(
        1800, 2000, "The use is not known, so this is only a guess.", uncertain=True
    ),
}


def functional_size(room: ProgrammeRoom) -> MinimumSize:
    """The minimum for this room. A smaller area from the user shrinks the rectangle,
    keeping its proportions."""
    minimum = FUNCTIONAL_MINIMUMS[room.planning_type]
    stated = [
        t.value
        for t in room.sizes
        if t.kind is not SizeKind.MIN_WIDTH_MM and t.source in (Source.PREFERENCE, Source.BRIEF)
    ]
    scale = math.sqrt(min([1.0, *(value / minimum.area_m2 for value in stated)]))
    return replace(minimum, width_mm=minimum.width_mm * scale, depth_mm=minimum.depth_mm * scale)


# Corridors are added by ArchNova, so the programme has no sizes for them.
CORRIDOR_MIN_WIDTH_MM = 900  # one person passing
CORRIDOR_TARGET_WIDTH_MM = 1050

CAR_BAY_MM = (2700, 5400)
TWO_WHEELER_BAY_MM = (1200, 2000)


def parking_bays(cars: int, two_wheelers: int) -> tuple[int, int]:
    """Width and depth for cars side by side, so that none blocks another, with
    two-wheelers beside them, two to a car's length."""
    car_width, car_depth = CAR_BAY_MM
    width, depth = TWO_WHEELER_BAY_MM
    if not cars:
        return two_wheelers * width, depth
    return cars * car_width + -(-two_wheelers // 2) * width, car_depth

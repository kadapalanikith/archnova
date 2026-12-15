"""Room sizes: what each room needs, what gives way when space is short, and
what gave way (ADR-030, Stage 3).

ArchNova's defaults give way first, then the user's optional sizes, then their
strong ones. Mandatory sizes never do, and nothing goes below the functional
minimum unless the user asked for less. Rooms are never dropped or merged.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from enum import IntEnum

from app.engines.generation.layout.measure import clear_outline, rectangle_fits, stated_width
from app.engines.generation.layout.minimums import (
    CORRIDOR_MIN_WIDTH_MM,
    CORRIDOR_TARGET_WIDTH_MM,
    FUNCTIONAL_MINIMUMS,
    functional_size,
    parking_bays,
)
from app.engines.generation.layout.models import (
    LayoutReason,
    RelaxationReason,
    SizeRelaxation,
    SizeWarning,
)
from app.engines.generation.preferences import Priority
from app.engines.generation.programme import Programme, ProgrammeRoom, SizeKind, Source
from app.engines.generation.scoring import AREA_TOL_M2, LENGTH_TOL_MM
from app.engines.geometry.models import DesignAnalysis
from app.schemas.design.models import RoomType
from app.schemas.requirements import ParkingRequirement

FULL_STEPS = 4  # equal steps from a size to the smallest it may become

# Design heuristics for ``Shape``, not requirements of any code.
_LARGEST_ROOM = 2.0  # times the largest area asked for
_LONGEST_ROOM = 2.5
_LONGEST_SMALL_ROOM = 4.5  # bathrooms and stores are often strips
_SMALL_ROOM_M2 = 6.0


class Tier(IntEnum):
    """The order in which sizes give way."""

    DEFAULT = 0
    OPTIONAL = 1
    STRONG = 2
    NEVER = 3


@dataclass(frozen=True)
class Size:
    kind: SizeKind
    stated: float
    """As in the programme: what a report compares with."""
    full: float
    """What is asked for first: below ``stated`` if a size from the user leaves less room."""
    lowest: float
    priority: Priority
    source: Source

    @property
    def tier(self) -> Tier:
        if self.priority is Priority.MANDATORY:
            return Tier.NEVER
        if self.source is Source.DEFAULT:
            return Tier.DEFAULT
        return Tier.STRONG if self.priority is Priority.STRONG else Tier.OPTIONAL

    @property
    def is_default_target(self) -> bool:
        return self.tier is Tier.DEFAULT and self.kind is SizeKind.TARGET_AREA_M2

    def after(self, steps: int) -> float:
        if self.is_default_target and steps:
            return self.lowest  # the default minimum area takes over
        return self.full - (self.full - self.lowest) * steps / FULL_STEPS


@dataclass(frozen=True)
class RoomSizes:
    room_id: str
    name: str
    sizes: tuple[Size, ...]
    min_width_mm: float
    depth_mm: float | None
    """Depth of the rectangle that must fit. None: only a width is known."""
    min_area_m2: float
    max_area_m2: float | None
    warnings: tuple[SizeWarning, ...] = ()


@dataclass(frozen=True)
class Shape:
    """The largest and longest a room may get before it is no longer a sensible room.
    An ArchNova design heuristic: M2 only lowers the score a little for such rooms."""

    max_area_m2: float
    max_ratio: float | None
    """Longer clear side to shorter. None: the user stated a width, so it is theirs."""

    def suits(self, width_mm: float, depth_mm: float) -> bool:
        short, long = sorted((width_mm, depth_mm))
        return width_mm * depth_mm / 1e6 <= self.max_area_m2 + AREA_TOL_M2 and (
            self.max_ratio is None or long <= self.max_ratio * short + LENGTH_TOL_MM
        )


def sensible_shapes(programme: Programme) -> dict[str, Shape]:
    """By room id. Parking is sized by its bays, and corridors are long by nature."""
    found: dict[str, Shape] = {}
    for room in programme.rooms:
        areas = [t.value for t in room.sizes if t.kind is not SizeKind.MIN_WIDTH_MM]
        if room.type is RoomType.PARKING or not areas:
            continue
        own_width = any(
            t.kind is SizeKind.MIN_WIDTH_MM and t.source is Source.PREFERENCE for t in room.sizes
        )
        ratio = _LONGEST_SMALL_ROOM if max(areas) < _SMALL_ROOM_M2 else _LONGEST_ROOM
        found[room.id] = Shape(_LARGEST_ROOM * max(areas), None if own_width else ratio)
    return found


@dataclass(frozen=True)
class RoomDemand:
    """Clear sizes to build a room to at one point of the relaxation."""

    room_id: str
    min_width_mm: float
    depth_mm: float | None
    min_area_m2: float
    max_area_m2: float | None
    side_mm: float = 0.0
    """The user's minimum width: either side at least this long, the other free."""


def size_rooms(programme: Programme, parking: ParkingRequirement) -> list[RoomSizes]:
    """``parking`` is the brief's: the programme keeps only its total area."""
    return [_room(r, parking) for r in programme.rooms]


def corridor(room_id: str) -> RoomSizes:
    width = Size(
        SizeKind.MIN_WIDTH_MM,
        CORRIDOR_TARGET_WIDTH_MM,
        CORRIDOR_TARGET_WIDTH_MM,
        CORRIDOR_MIN_WIDTH_MM,
        Priority.OPTIONAL,
        Source.DEFAULT,
    )
    return RoomSizes(room_id, "Corridor", (width,), CORRIDOR_MIN_WIDTH_MM, None, 0.0, None)


def _room(room: ProgrammeRoom, parking: ParkingRequirement) -> RoomSizes:
    from_user = [t for t in room.sizes if t.source in (Source.PREFERENCE, Source.BRIEF)]
    areas = [t.value for t in from_user if t.kind is not SizeKind.MIN_WIDTH_MM]
    widths = [t.value for t in from_user if t.kind is SizeKind.MIN_WIDTH_MM]
    firm_area = max(
        (
            t.value
            for t in room.sizes
            if t.kind is SizeKind.MIN_AREA_M2 and t.priority is Priority.MANDATORY
        ),
        default=0.0,
    )
    warnings: list[SizeWarning] = []
    if room.type is RoomType.PARKING:
        # Bays are for the vehicles asked for: a need, whatever else is stated.
        width, depth = map(float, parking_bays(parking.cars, parking.two_wheelers))
        area = max(width * depth / 1e6, firm_area)
    else:
        minimum = FUNCTIONAL_MINIMUMS[room.planning_type]
        smallest = functional_size(room)
        depth = smallest.depth_mm
        area = min([minimum.area_m2, *areas])  # exactly as stated, not recalculated
        width = min([smallest.width_mm, *widths])
        for t in from_user:
            least = minimum.width_mm if t.kind is SizeKind.MIN_WIDTH_MM else minimum.area_m2
            if t.value < least:
                warnings.append(_warning(room, t.kind, t.value, least, t.priority))

    cap = _cap(room, max(area, firm_area))
    # ArchNova's defaults also make way for a smaller target.
    asked = min(
        [cap or math.inf, *(t.value for t in from_user if t.kind is SizeKind.TARGET_AREA_M2)]
    )
    sizes: list[Size] = []
    for t in room.sizes:
        is_width = t.kind is SizeKind.MIN_WIDTH_MM
        lowest = width if is_width else area
        full = t.value
        if t.source is Source.DEFAULT:
            full = max(min(full, math.sqrt(asked) * 1000 if is_width else asked), lowest)
        elif (
            cap is not None
            and t.kind in (SizeKind.MIN_AREA_M2, SizeKind.TARGET_AREA_M2)
            and t.priority is not Priority.MANDATORY
        ):
            full = min(full, cap)
        sizes.append(Size(t.kind, t.value, full, min(lowest, full), t.priority, t.source))
    return RoomSizes(room.id, room.name, tuple(sizes), width, depth, area, cap, tuple(warnings))


def _cap(room: ProgrammeRoom, needed: float) -> float | None:
    """A mandatory target is met only exactly, so it is a maximum too. A maximum the
    user does not insist on gives way to what the room cannot do without."""
    caps = [
        t.value
        for t in room.sizes
        if (t.kind is SizeKind.TARGET_AREA_M2 and t.priority is Priority.MANDATORY)
        or (
            t.kind is SizeKind.MAX_AREA_M2
            and (t.priority is Priority.MANDATORY or t.value >= needed)
        )
    ]
    return min(caps, default=None)


def _warning(
    room: ProgrammeRoom, kind: SizeKind, value: float, least: float, priority: Priority
) -> SizeWarning:
    unit = "mm wide" if kind is SizeKind.MIN_WIDTH_MM else "m²"
    return SizeWarning(
        room_id=room.id,
        kind=kind,
        requested=value,
        suggested_minimum=round(least, 2),
        priority=priority,
        message=f"{room.name}: you asked for {value:g} {unit}. ArchNova suggests at least "
        f"{least:g} {unit} for everyday use. Your size is kept.",
    )


# --------------------------------------------------------------------------
# Relaxation
# --------------------------------------------------------------------------

# How many steps each tier has given way, in the order tried. A default target goes
# in the first step and leaves the default minimums, which then shrink in four.
_LADDER = (
    [(0, 0, 0)]
    + [(step, 0, 0) for step in range(1, FULL_STEPS + 2)]
    + [(FULL_STEPS + 1, step, 0) for step in range(1, FULL_STEPS + 1)]
    + [(FULL_STEPS + 1, FULL_STEPS, step) for step in range(1, FULL_STEPS + 1)]
)

_State = dict[tuple[str, int], int]


def _steps(size: Size, rung: tuple[int, int, int]) -> int:
    if size.tier is Tier.NEVER or size.kind is SizeKind.MAX_AREA_M2:
        return 0
    steps = rung[size.tier]
    if size.tier is Tier.DEFAULT:
        return min(steps, 1) if size.is_default_target else max(steps - 1, 0)
    return steps


def demands(rooms: Iterable[RoomSizes], state: _State) -> list[RoomDemand]:
    found: list[RoomDemand] = []
    for room in rooms:
        widths, sides, areas = [room.min_width_mm], [0.0], [room.min_area_m2]
        for i, size in enumerate(room.sizes):
            value = size.after(state.get((room.room_id, i), 0))
            if size.kind is SizeKind.MIN_WIDTH_MM:
                (sides if size.source is Source.PREFERENCE else widths).append(value)
            elif size.kind is not SizeKind.MAX_AREA_M2:
                areas.append(value)
        found.append(
            RoomDemand(
                room.room_id, max(widths), room.depth_mm, max(areas), room.max_area_m2, max(sides)
            )
        )
    return found


def smallest_demands(rooms: list[RoomSizes]) -> list[RoomDemand]:
    """The end of the relaxation: rooms that do not fit at these sizes never will."""
    last = _LADDER[-1]
    return demands(
        rooms, {(r.room_id, i): _steps(s, last) for r in rooms for i, s in enumerate(r.sizes)}
    )


def relax[T](
    rooms: list[RoomSizes], attempt: Callable[[list[RoomDemand]], T | None]
) -> tuple[T, list[RoomDemand]] | None:
    """The first layout ``attempt`` finds, at sizes reduced as little as needed.

    Sizes give way for all rooms together, step by step, until something fits. Then
    each is put back as far as it will go, the user's before ArchNova's and the most
    reduced first. None means that ``attempt`` found nothing even at the smallest
    sizes allowed, not that no layout exists. ``attempt`` must be deterministic and
    count its own work; it is called at most 14 + 4 x sizes times.
    """
    items = {(r.room_id, i): s for r in rooms for i, s in enumerate(r.sizes)}
    tried: set[tuple[RoomDemand, ...]] = set()
    for rung in _LADDER:
        state = {key: _steps(size, rung) for key, size in items.items()}
        wanted = demands(rooms, state)
        if tuple(wanted) in tried:
            continue  # nothing in this tier to give way
        tried.add(tuple(wanted))
        layout = attempt(wanted)
        if layout is not None:
            break
    else:
        return None

    def lost(key: tuple[str, int]) -> float:
        size = items[key]
        return 1 - size.after(state[key]) / size.full

    order = sorted(
        (key for key, steps in state.items() if steps),
        key=lambda k: (-items[k].tier, items[k].is_default_target, -lost(k), k),
    )
    for key in order:
        for steps in range(state[key]):
            closer = demands(rooms, {**state, key: steps})
            # Equal: another size asks for as much already.
            better = layout if closer == wanted else attempt(closer)
            if better is not None:
                layout, wanted, state = better, closer, {**state, key: steps}
                break
    return layout, wanted


# --------------------------------------------------------------------------
# Checking and reporting a finished design
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class SizeReport:
    failures: list[LayoutReason]
    """Too small to offer: a mandatory size missed, or below the smallest allowed."""
    relaxations: list[SizeRelaxation]
    warnings: list[SizeWarning]


def report_sizes(rooms: list[RoomSizes], analysis: DesignAnalysis) -> SizeReport:
    """Compares the sizes asked for with what Phase 4 measured, room by room."""
    built = {r.id: r for f in analysis.floors for r in f.rooms}
    report = SizeReport([], [], [w for r in rooms for w in r.warnings])
    for room in rooms:
        if room.room_id not in built:
            report.failures.append(
                _failure("room_missing", f"{room.name} is missing.", room.room_id)
            )
            continue
        shape = built[room.room_id]
        outline = clear_outline(shape)
        area = shape.clear.area_m2
        width = stated_width(shape, Source.DEFAULT, room.depth_mm)
        if room.depth_mm is not None and (
            area + AREA_TOL_M2 < room.min_area_m2
            or not outline
            or not rectangle_fits(outline, room.min_width_mm, room.depth_mm)
        ):
            report.failures.append(
                _failure(
                    "too_small",
                    f"{room.name} must hold a clear rectangle of {room.min_width_mm:.0f} x "
                    f"{room.depth_mm:.0f} mm and {room.min_area_m2:.2f} m²; it has "
                    f"{area:.2f} m² and a usable width of {width:.0f} mm.",
                    room.room_id,
                )
            )
        elif room.depth_mm is None and width + LENGTH_TOL_MM < room.min_width_mm:
            report.failures.append(
                _failure(
                    "too_narrow",
                    f"{room.name} must be {room.min_width_mm:.0f} mm wide throughout; it is "
                    f"{width:.0f} mm at its narrowest.",
                    room.room_id,
                )
            )
        for size in room.sizes:
            final = area
            if size.kind is SizeKind.MIN_WIDTH_MM:
                final = stated_width(shape, size.source, room.depth_mm)
            if not _missed(size, final):
                continue
            if size.tier is Tier.NEVER:
                report.failures.append(
                    _failure(
                        "mandatory_size_missed",
                        f"{room.name}: {size.kind.value} must be {size.stated:g}; it is {final:g}.",
                        room.room_id,
                    )
                )
            elif size.kind is SizeKind.MAX_AREA_M2 or final >= size.lowest - _slack(size.kind):
                report.relaxations.append(_relaxation(room, size, final))
    return report


def _slack(kind: SizeKind) -> float:
    return LENGTH_TOL_MM if kind is SizeKind.MIN_WIDTH_MM else AREA_TOL_M2


def _missed(size: Size, final: float) -> bool:
    short = final + _slack(size.kind) < size.stated
    over = final > size.stated + _slack(size.kind)
    if size.kind is SizeKind.MAX_AREA_M2:
        return over
    if size.kind is SizeKind.TARGET_AREA_M2 and size.tier is Tier.NEVER:
        return short or over  # as M2 checks it
    return short


def _failure(code: str, message: str, room_id: str) -> LayoutReason:
    return LayoutReason(code=f"sizing.{code}", message=message, room_ids=[room_id])


def _relaxation(room: RoomSizes, size: Size, final: float) -> SizeRelaxation:
    if size.kind is SizeKind.MAX_AREA_M2:
        why = RelaxationReason.NEEDED_SPACE
    elif size.full < size.stated and final >= size.full - _slack(size.kind):
        why = RelaxationReason.YOUR_SIZE_FIRST
    else:
        why = RelaxationReason.NOT_ENOUGH_SPACE
    return SizeRelaxation(
        room_id=room.room_id,
        kind=size.kind,
        source=size.source,
        priority=size.priority,
        original=size.stated,
        final=final,
        # Within tolerance of the lowest counts as the lowest.
        lowest_allowed=None if size.kind is SizeKind.MAX_AREA_M2 else min(size.lowest, final),
        reason=why,
    )

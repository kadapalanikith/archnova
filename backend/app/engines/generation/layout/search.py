"""Circulation-first search for room arrangements (ADR-030).

1. Choose how people move: a corridor across or along the house, or a living room
   that everything opens from.
2. Give each room to a band of that pattern, largest first. A branch ends as soon as
   the rooms placed so far cannot fit even at their smallest sizes.
3. Order the rooms within each band, next to the rooms they belong with.

The order is fixed, work is counted and nothing is random. Only arrangements made by
cutting a rectangle into bands can be found: interlocking ("pinwheel") plans, rooms
that are not rectangles and houses around a courtyard are never tried.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass, replace
from enum import StrEnum
from itertools import pairwise, product

from app.engines.generation.layout.arrangement import Arrangement, PlacedRoom, Side
from app.engines.generation.layout.envelope import Envelope
from app.engines.generation.layout.fittings import fit_openings
from app.engines.generation.layout.gate import LIGHT_TYPES, faces_open_ground
from app.engines.generation.layout.models import LayoutPattern, LayoutReason, LayoutRequest
from app.engines.generation.layout.sizing import (
    RoomDemand,
    RoomSizes,
    corridor,
    demands,
    sensible_shapes,
    smallest_demands,
)
from app.engines.generation.layout.slicing import Box, Leaf, Node, SlicedPlan, column, row
from app.engines.generation.preferences import DaylightNeed, Priority, Relation
from app.engines.generation.programme import BEDROOM_TYPES, Programme, ProgrammeRoom, SizeKind
from app.engines.geometry.models import PlotGeometry
from app.schemas.design.models import RoomType

CORRIDOR_ID = "gen-corridor-L0-1"
# What missing a preference costs an arrangement in the search.
_WEIGHT = {Priority.MANDATORY: 20.0, Priority.STRONG: 3.0, Priority.OPTIONAL: 1.0}
_WIDTH_SHARES = (1.0, 0.82, 0.67, 0.55)
_SMALLEST_WIDTH_MM = 4000
_ORDERS_TRIED_PER_BAND = 400
_ORDERS_KEPT_PER_BAND = 3
_PLANS_PER_ASSIGNMENT = 3
_ENOUGH_PER_JOB = 8  # with this many first choices, second ones are not worth sizing


class OutOfStepsError(Exception):
    """This part of the search has used its share of the budget."""


class CancelledError(Exception):
    """The caller asked to stop."""


class Budget:
    """Counts work and never looks at a clock, so equal requests stop at equal points."""

    def __init__(self, steps: int, cancelled: Callable[[], bool] | None = None):
        self.left = steps
        self.keep = 0
        """Steps reserved for later work."""
        self._cancelled = cancelled
        self._unchecked = 0

    def spend(self, steps: int = 1) -> None:
        self.left -= steps
        self._unchecked += steps
        if self._cancelled is not None and self._unchecked >= 100:
            self._unchecked = 0
            if self._cancelled():
                raise CancelledError
        if self.left < self.keep:
            raise OutOfStepsError


def _steps(cuts_sized: int) -> int:
    """One sizing evaluation is one step, and more for a plan with many bands."""
    return 1 + cuts_sized // 8


class Band(StrEnum):
    HEAD = "head"  # across the front, before a corridor that runs to the rear
    FRONT = "front"  # across the house, with the rear band behind it
    REAR = "rear"
    LEFT = "left"  # front to rear, beside the corridor or living room
    RIGHT = "right"


@dataclass(frozen=True)
class _Shape:
    pattern: LayoutPattern
    bands: tuple[Band, ...]
    corridor: bool


_SHAPES = (
    _Shape(LayoutPattern.CENTRAL_CORRIDOR, (Band.FRONT, Band.REAR), corridor=True),
    _Shape(LayoutPattern.FRONT_HALL, (Band.HEAD, Band.LEFT, Band.RIGHT), corridor=True),
    _Shape(LayoutPattern.SIDE_CORRIDOR, (Band.HEAD, Band.RIGHT), corridor=True),
    _Shape(LayoutPattern.DEEP_CORRIDOR, (Band.LEFT, Band.RIGHT), corridor=True),
    _Shape(LayoutPattern.LIVING_HUB, (Band.FRONT, Band.REAR), corridor=False),
    _Shape(LayoutPattern.DEEP_LIVING_HUB, (Band.LEFT, Band.RIGHT), corridor=False),
)

# Rooms that may lie in a front hall, away from the corridor behind it.
_HALL_TYPES = frozenset(
    {
        RoomType.PARKING, RoomType.LIVING, RoomType.DINING, RoomType.KITCHEN, RoomType.FOYER,
        RoomType.POOJA, RoomType.STUDY, RoomType.TOILET, RoomType.OTHER, RoomType.STORE,
    }
)  # fmt: skip
_OPEN_PLAN = frozenset({RoomType.LIVING, RoomType.DINING, RoomType.FOYER})
# Rooms that must reach the road side of the house.
_AT_FRONT = frozenset({RoomType.PARKING, RoomType.FOYER})

Cell = tuple[str, ...]
"""One room, or two behind each other: the one by the outside wall, then the one by
the corridor."""


@dataclass(frozen=True)
class _Unit:
    """Rooms that must stay side by side: a bedroom and its own bathroom."""

    cells: tuple[Cell, ...]
    kind: tuple[object, ...]
    """Equal for units that could change places without anyone noticing."""


_Bands = dict[Band, tuple[_Unit, ...]]


@dataclass(frozen=True)
class Found:
    """An arrangement worth building: who is next to whom, not yet the final sizes."""

    pattern: LayoutPattern
    envelope: Envelope
    plan: SlicedPlan
    width_mm: int
    max_depth_mm: int
    sizes: list[RoomSizes]
    cost: float
    order: tuple[int, int, int]
    """Job, assignment and turn within it: settles ties."""


class Search:
    """Finds arrangements in every envelope and keeps a varied selection."""

    def __init__(
        self,
        request: LayoutRequest,
        programme: Programme,
        sizes: list[RoomSizes],
        plot: PlotGeometry,
        max_area_mm2: float,
        budget: Budget,
    ):
        self.request, self.programme, self.budget = request, programme, budget
        self.sizes, self.plot, self.max_area = sizes, plot, max_area_mm2
        self.rooms = {r.id: r for r in programme.rooms}
        self.living = next(r.id for r in programme.rooms if r.type is RoomType.LIVING)
        self.pairs = _wanted_pairs(programme)
        self.target = {
            r.id: next((t.value for t in r.sizes if t.kind is SizeKind.TARGET_AREA_M2), None)
            for r in programme.rooms
        }
        # A little less than the gate allows: walls can turn out thinner than assumed.
        self.shapes = {
            rid: replace(shape, max_area_m2=0.92 * shape.max_area_m2)
            for rid, shape in sensible_shapes(programme).items()
        }
        self._open: dict[tuple[float, float, int, int], frozenset[Side]] = {}
        self.found: list[Found] = []
        self.out_of_steps = False
        self.dropped = 0
        """Buildable arrangements not kept, or room orders not tried."""
        self.too_big = 0
        """Branches given up: the rooms did not fit at their smallest sizes."""
        self.misshapen = 0
        """Arrangements that fit only with a room far too large or too long."""
        self.no_order = 0
        """Assignments where no order gave every room the daylight or the way in it needs."""
        self.unjoined = 0
        """Arrangements with a room that nothing opens into, or that can have no window."""

    def run(self, envelopes: list[Envelope], reserve: int) -> None:
        """Leaves ``reserve`` steps of the budget for sizing what it finds."""
        jobs = [
            (envelope, shape, width)
            for envelope in envelopes
            for width in _widths(envelope)
            for shape in _SHAPES
        ]
        for i, (envelope, shape, width) in enumerate(jobs):
            # An equal share of what is left, so no pattern starves the later ones.
            share = max(0, self.budget.left - reserve) // (len(jobs) - i)
            self.budget.keep = self.budget.left - share
            job = _Job(self, envelope, shape, width, i)
            try:
                job.run()
            except OutOfStepsError:
                self.out_of_steps = True
            self.found += job.items
        self.budget.keep = 0
        self._select()

    def _select(self) -> None:
        """The best of each pattern in turn, and the best order of every assignment
        before the second of any, so that what is kept is varied."""
        turns: dict[LayoutPattern, int] = {}
        keyed: list[tuple[int, Found]] = []
        for f in sorted(self.found, key=lambda f: (f.order[2], f.cost, f.order)):
            turns[f.pattern] = turns.get(f.pattern, 0) + 1
            keyed.append((turns[f.pattern], f))
        keyed.sort(key=lambda k: (k[0], k[1].cost, k[1].order))
        limit = self.request.limits.max_arrangements_per_floor
        self.dropped += max(0, len(keyed) - limit)
        self.found = [f for _, f in keyed[:limit]]

    def attempt(self, found: Found, wanted: list[RoomDemand]) -> dict[str, Box] | None:
        before = found.plan.work
        boxes = found.plan.fit(wanted, found.width_mm, found.max_depth_mm)
        self.budget.spend(_steps(found.plan.work - before))
        return boxes

    def arrange(
        self, found: Found, boxes: dict[str, Box], *, windows: bool = True
    ) -> tuple[Arrangement | None, list[LayoutReason]]:
        """Rooms centred in the envelope, against its front, with their openings."""
        left = (found.envelope.width_mm - found.width_mm) // 2
        rooms: list[PlacedRoom] = []
        for rid, box in sorted(boxes.items()):
            room = self.rooms.get(rid)
            rooms.append(
                PlacedRoom(
                    id=rid,
                    name=room.name if room else "Corridor",
                    type=room.type if room else RoomType.CORRIDOR,
                    x_mm=left + box.x,
                    y_mm=box.y,
                    width_mm=box.width,
                    depth_mm=box.depth,
                )
            )
        depth = max(b.y + b.depth for b in boxes.values())
        openings, problems = fit_openings(
            rooms,
            self.programme,
            self.open_sides(found.envelope, found.width_mm, depth),
            self.request.defaults,
            windows=windows,
        )
        return (None if problems else Arrangement(rooms=rooms, openings=openings)), problems

    def open_sides(self, envelope: Envelope, width: int, depth: int) -> frozenset[Side]:
        """Sides of a centred house that look onto open ground or a road throughout."""
        key = (envelope.origin.x, envelope.origin.y, width, depth)
        if key not in self._open:
            self._open[key] = self._look_around(envelope, width, depth)
        return self._open[key]

    def _look_around(self, envelope: Envelope, width: int, depth: int) -> frozenset[Side]:
        half = self.request.defaults.exterior_wall_thickness_mm / 2
        left = (envelope.width_mm - width) // 2
        x1, x2, y1, y2 = left - half, left + width + half, -half, depth + half
        faces = {
            Side.FRONT: ((x1, y1), (x2, y1), (0, -1)),
            Side.RIGHT: ((x2, y1), (x2, y2), (1, 0)),
            Side.REAR: ((x1, y2), (x2, y2), (0, 1)),
            Side.LEFT: ((x1, y1), (x1, y2), (-1, 0)),
        }
        found: set[Side] = set()
        for side, ((ax, ay), (bx, by), (ox, oy)) in faces.items():
            points = [(ax + (bx - ax) * t, ay + (by - ay) * t) for t in (0.1, 0.5, 0.9)]
            placed = envelope.to_plan([*points, *((x + ox, y + oy) for x, y in points)])
            if all(
                faces_open_ground(self.plot, at, (to[0] - at[0], to[1] - at[1]))
                for at, to in zip(placed[:3], placed[3:], strict=True)
            ):
                found.add(side)
        return frozenset(found)


def _widths(envelope: Envelope) -> list[int]:
    """The full width, then narrower houses for plots larger than the brief needs."""
    widths = [int(envelope.width_mm * s) for s in _WIDTH_SHARES]
    return [w for i, w in enumerate(widths) if i == 0 or w >= _SMALLEST_WIDTH_MM]


def _wanted_pairs(programme: Programme) -> list[tuple[RoomType, RoomType, float]]:
    """Types that gain from a shared wall, with a weight; below zero to keep apart.
    This only steers the search. M2 does the scoring."""
    pairs: list[tuple[RoomType, RoomType, float]] = [
        (RoomType.KITCHEN, RoomType.DINING, 3),
        (RoomType.DINING, RoomType.LIVING, 2),
        (RoomType.UTILITY, RoomType.KITCHEN, 1),
        (RoomType.FOYER, RoomType.LIVING, 3),
    ]
    if any(r.includes_dining and r.type is RoomType.LIVING for r in programme.rooms):
        pairs.append((RoomType.KITCHEN, RoomType.LIVING, 3))
    for p in programme.relations:
        if p.relation in (Relation.ADJACENT, Relation.CONNECTED):
            pairs.append((p.room_type, p.other_type, _WEIGHT[p.priority]))
        elif p.relation is Relation.APART:
            pairs.append((p.room_type, p.other_type, -_WEIGHT[p.priority]))
    return pairs


class _Job:
    """One pattern at one width in one envelope."""

    def __init__(self, search: Search, envelope: Envelope, shape: _Shape, width: int, number: int):
        self.search, self.envelope, self.shape = search, envelope, shape
        self.width, self.number = width, number
        wall = search.request.defaults.exterior_wall_thickness_mm
        self.depth = min(envelope.depth_mm, int(search.max_area / (width + wall) - wall))
        # How deep the house will be is not known yet, so assume it leaves a rear
        # yard; ``Search.arrange`` looks again.
        self.open = search.open_sides(envelope, width, 1000)
        sides = {Side.LEFT, Side.RIGHT} & self.open
        self.symmetric = len(sides) != 1  # otherwise a mirror image is another plan
        self.bands = shape.bands
        if shape.pattern is LayoutPattern.SIDE_CORRIDOR and sides == {Side.LEFT}:
            self.bands = (Band.HEAD, Band.LEFT)  # the corridor takes the side without light
        self.hub = shape.pattern is LayoutPattern.DEEP_LIVING_HUB
        self.sizes = [*search.sizes, *([corridor(CORRIDOR_ID)] if shape.corridor else [])]
        self.full, self.smallest = demands(self.sizes, {}), smallest_demands(self.sizes)
        self.items: list[Found] = []
        self._assignments = 0
        self._later: list[tuple[float, tuple[int, int], dict[Band, list[Cell]]]] = []
        self._orders: dict[tuple[Band, tuple[_Unit, ...]], list[tuple[float, list[Cell]]]] = {}
        self._fitting: dict[tuple[tuple[Cell, ...], ...], bool] = {}

    def run(self) -> None:
        if self.depth > 0:
            for units in self._groupings():
                self._assign(units, {b: () for b in self.bands}, {})
            self._later.sort(key=lambda t: t[:2])
            if len(self.items) >= _ENOUGH_PER_JOB:
                self.search.dropped += len(self._later)
                return
            for cost, (assignment, turn), cells in self._later:
                self._try(cells, cost, (self.number, assignment, turn))

    def _type(self, room_id: str) -> RoomType:
        return self.search.rooms[room_id].type

    def _is_living(self, cell: Cell) -> bool:
        """The living room the house is entered through, not a second one."""
        return cell == (self.search.living,)

    # --- rooms into units -----------------------------------------------------

    def _groupings(self) -> list[list[_Unit]]:
        """Own bathrooms beside their bedrooms, or two bathrooms back to back: the one
        behind opens from the bedroom beside it, the one in front from the corridor."""
        programme = self.search.programme
        rooms = [r for r in programme.rooms if not (self.hub and r.id == self.search.living)]
        attached = [r for r in rooms if r.attached_to]
        common = [
            r for r in rooms if not r.attached_to and r.type in (RoomType.BATHROOM, RoomType.TOILET)
        ]
        found: list[list[_Unit]] = []
        for with_common, with_each_other in product((False, True), repeat=2):
            front = {a.id: c for a, c in zip(attached, common, strict=False) if with_common}
            lone = [a for a in attached if a.id not in front]
            pairs = list(zip(lone[::2], lone[1::2], strict=False)) if with_each_other else []
            units = self._units(rooms, front, pairs)
            if units not in found:
                found.append(units)
        return found

    def _units(
        self,
        rooms: list[ProgrammeRoom],
        front: dict[str, ProgrammeRoom],
        pairs: list[tuple[ProgrammeRoom, ProgrammeRoom]],
    ) -> list[_Unit]:
        bathroom = {r.attached_to: r.id for r in rooms if r.attached_to}
        units: list[tuple[Cell, ...]] = [
            ((str(a.attached_to),), (a.id, b.id), (str(b.attached_to),)) for a, b in pairs
        ]
        used = {rid for unit in units for c in unit for rid in c} | {c.id for c in front.values()}
        for r in rooms:
            if r.id in used or r.attached_to:
                continue
            own = bathroom.get(r.id)
            if own is None:
                units.append(((r.id,),))
            else:
                before = front.get(own)
                units.append(((r.id,), (own, before.id) if before else (own,)))
        size = {d.room_id: d.min_area_m2 for d in self.full}

        def order(unit: tuple[Cell, ...]) -> tuple[bool, float, tuple[Cell, ...]]:
            ids = [rid for c in unit for rid in c]
            return (self.search.living not in ids, -sum(size[i] for i in ids), unit)

        return [_Unit(unit, self._kind(unit)) for unit in sorted(units, key=order)]

    def _kind(self, unit: tuple[Cell, ...]) -> tuple[object, ...]:
        if self._is_living(unit[0]):
            return unit
        return tuple(tuple(self.search.rooms[rid].planning_type for rid in c) for c in unit)

    # --- units into bands -----------------------------------------------------

    def _assign(self, units: list[_Unit], bands: _Bands, last: dict[object, int]) -> None:
        placed = sum(map(len, bands.values()))
        if placed == len(units):
            if all(bands.values()):
                self._build(bands)
            return
        unit = units[placed]
        for i, band in enumerate(self.bands):
            self.search.budget.spend()
            if i < last.get(unit.kind, 0):
                continue  # the same as swapping it with an identical room
            if self.symmetric and band is Band.RIGHT and bands.get(Band.LEFT) == ():
                continue  # the mirror image of filling the left band first
            if not self._allowed(unit, band, bands):
                continue
            more = {**bands, band: (*bands[band], unit)}
            if not self._can_fit(more):
                self.search.too_big += 1
                continue
            self._assign(units, more, {**last, unit.kind: i})

    def _allowed(self, unit: _Unit, band: Band, bands: _Bands) -> bool:
        types = {self._type(rid) for c in unit.cells for rid in c}
        needs_front = self._is_living(unit.cells[0]) or bool(types & _AT_FRONT)
        if band is Band.FRONT:
            return True
        if band is Band.HEAD:
            return len(unit.cells) == 1 and types <= _HALL_TYPES
        if band is Band.REAR or Band.HEAD in bands:
            return not needs_front
        # Only one room of a side band reaches the front.
        return not needs_front or not any(
            self._is_living(u.cells[0]) or self._type(u.cells[0][0]) in _AT_FRONT
            for u in bands[band]
        )

    def _can_fit(self, bands: _Bands) -> bool:
        cells = {b: [c for u in units for c in u.cells] for b, units in bands.items()}
        key = tuple(tuple(sorted(c)) for c in cells.values())
        if key not in self._fitting:
            plan = self._plan(cells)
            self._fitting[key] = plan.fits(self.smallest, self.width, self.depth)
            self.search.budget.spend(_steps(plan.work))
        return self._fitting[key]

    def _plan(self, cells: dict[Band, list[Cell]], *, stepped: bool = False) -> SlicedPlan:
        def band(name: Band) -> list[Node]:
            """The rooms of one band as a single row or column, or nothing."""
            across = name in (Band.HEAD, Band.FRONT, Band.REAR)
            parts: list[Node] = []
            for cell in cells.get(name, []):
                # The outside wall comes first on the front and left, last elsewhere.
                ids = reversed(cell) if name in (Band.REAR, Band.RIGHT) else cell
                rooms = [Leaf(rid, self._type(rid)) for rid in ids]
                parts.append(column(rooms) if across else row(rooms))
            if not parts:
                return []
            # A front hall must stay whole: the rooms behind it open from it.
            loose = stepped and name is not Band.HEAD
            return [row(parts, loose=loose) if across else column(parts, loose=loose)]

        middle: list[Node] = []
        if self.shape.corridor:
            middle = [Leaf(CORRIDOR_ID, RoomType.CORRIDOR)]
        elif self.hub:
            middle = [Leaf(self.search.living, RoomType.LIVING)]
        if Band.FRONT in self.bands:
            root = column([*band(Band.FRONT), *middle, *band(Band.REAR)])
        else:
            body = row([*band(Band.LEFT), *middle, *band(Band.RIGHT)])
            root = column([*band(Band.HEAD), body])
        return SlicedPlan(
            root, self.search.request.defaults, self.width, self.depth, self.search.shapes
        )

    # --- order within bands ---------------------------------------------------

    def _build(self, bands: _Bands) -> None:
        options = [self._ordered(b, units) for b, units in bands.items()]
        if not all(options):
            self.search.no_order += 1
            return
        self._assignments += 1
        choices = sorted(
            (sum(cost for cost, _ in choice), i, [cells for _, cells in choice])
            for i, choice in enumerate(product(*options))
        )
        self.search.dropped += max(0, len(choices) - _PLANS_PER_ASSIGNMENT)
        for turn, (cost, _, orders) in enumerate(choices[:_PLANS_PER_ASSIGNMENT]):
            cells = dict(zip(bands, orders, strict=True))
            if turn:
                self._later.append((cost, (self._assignments, turn), cells))
            else:
                self._try(cells, cost, (self.number, self._assignments, turn))

    def _ordered(self, band: Band, units: tuple[_Unit, ...]) -> list[tuple[float, list[Cell]]]:
        """The best orders of one band, as (cost, cells). Empty if none can work."""
        key = (band, units)
        if key in self._orders:
            return self._orders[key]
        found: list[tuple[float, list[Cell]]] = []
        for tried, cells in enumerate(_orders(list(units), [])):
            if tried >= _ORDERS_TRIED_PER_BAND:
                self.search.dropped += 1
                break
            self.search.budget.spend()
            if band is Band.FRONT and self.symmetric and cells[0] > cells[-1]:
                continue  # its mirror image comes up too
            cost = self._cost(band, cells)
            if cost is not None:
                found.append((cost, cells))
        found.sort()
        self.search.dropped += max(0, len(found) - _ORDERS_KEPT_PER_BAND)
        self._orders[key] = found[:_ORDERS_KEPT_PER_BAND]
        return self._orders[key]

    def _cost(self, band: Band, cells: list[Cell]) -> float | None:
        """How far the order is from what the rooms want; None if it cannot work."""
        types = [[self._type(rid) for rid in c] for c in cells]
        across = band in (Band.HEAD, Band.FRONT, Band.REAR)
        last = len(cells) - 1
        cost = 0.0
        for i, kinds in enumerate(types):
            sides = {Side.FRONT if band is Band.HEAD else Side(band.value)}
            if i == 0 and (across or Band.HEAD not in self.bands):
                sides.add(Side.LEFT if across else Side.FRONT)
            if i == last:
                sides.add(Side.RIGHT if across else Side.REAR)
            if kinds[0] in LIGHT_TYPES and not sides & self.open:
                return None
            if not across and i and (kinds[0] in _AT_FRONT or self._is_living(cells[i])):
                return None
            if kinds[0] is RoomType.PARKING and 0 < i < last:
                return None  # it would cut the house in two
            for wish in self.search.programme.daylight:
                windows = 2 if wish.need is DaylightNeed.CROSS_VENTILATION else 1
                if kinds[0] in wish.room_types and len(sides & self.open) < windows:
                    cost += _WEIGHT[wish.priority]
            if band is Band.FRONT and kinds[0] in BEDROOM_TYPES:
                cost += 0.5
        no_corridor = band is Band.HEAD or (band is Band.FRONT and not self.shape.corridor)
        if no_corridor and not _hall_is_joined(types):
            return None
        for one, two, weight in self.search.pairs:
            for i, kinds in enumerate(types):
                beside = [t for j in (i - 1, i + 1) if 0 <= j <= last for t in types[j]]
                met = two in beside
                for _ in range(kinds.count(one)):
                    if weight < 0:
                        cost += -weight if met else 0
                    elif not met and not (self.hub and RoomType.LIVING in (one, two)):
                        cost += weight
        return cost

    def _try(self, cells: dict[Band, list[Cell]], cost: float, order: tuple[int, int, int]) -> None:
        """A plain rectangle if the rooms can fill it, or else one with steps in it."""
        if not any(self._keep(cells, cost, order, stepped=s) for s in (False, True)):
            self.search.misshapen += 1

    def _keep(
        self,
        cells: dict[Band, list[Cell]],
        cost: float,
        order: tuple[int, int, int],
        *,
        stepped: bool,
    ) -> bool:
        """Whether the rooms could be given sensible sizes."""
        found = Found(
            pattern=self.shape.pattern,
            envelope=self.envelope,
            plan=self._plan(cells, stepped=stepped),
            width_mm=self.width,
            max_depth_mm=self.depth,
            sizes=self.sizes,
            cost=cost,
            order=order,
        )
        boxes = self.search.attempt(found, self.full)
        if boxes is None:
            cost += 2
            boxes = self.search.attempt(found, self.smallest)
        if boxes is None:  # it was checked to fit, so it is the shapes
            return False
        arrangement, _ = self.search.arrange(found, boxes, windows=False)
        if arrangement is None:
            self.search.unjoined += 1
            return True
        cost += self._shape_cost(found.plan, boxes)
        self.items.append(replace(found, cost=round(cost, 6)))
        return True

    def _shape_cost(self, plan: SlicedPlan, boxes: dict[str, Box]) -> float:
        """Rooms far from their target size, or long and thin, and gaps in the outline."""
        filled = sum(b.width * b.depth for b in boxes.values())
        depth = max(b.y + b.depth for b in boxes.values())
        cost = 4 * (1 - filled / (self.width * depth))
        for room_id, target in self.search.target.items():
            box = boxes[room_id]
            if target is not None:
                cost += 0.5 * min(1.0, abs(plan.clear_area(room_id, box) / target - 1))
            if self._type(room_id) in LIGHT_TYPES:
                aspect = max(box.width, box.depth) / min(box.width, box.depth)
                cost += max(0.0, aspect - 1.8)
        return cost


def _orders(units: list[_Unit], before: list[Cell]) -> Iterator[list[Cell]]:
    """Every order of the units, each either way round, without repeating any that
    differ only in which of two identical rooms comes first."""
    if not units:
        yield before
        return
    tried: set[object] = set()
    for i, unit in enumerate(units):
        if unit.kind in tried:
            continue
        tried.add(unit.kind)
        rest = units[:i] + units[i + 1 :]
        yield from _orders(rest, [*before, *unit.cells])
        if len(unit.cells) > 1:
            yield from _orders(rest, [*before, *reversed(unit.cells)])


def _hall_is_joined(types: list[list[RoomType]]) -> bool:
    """In a band without a corridor beside it, whether each room opens from a living
    space next to it, and the living spaces from each other."""
    open_plan = [i for i, kinds in enumerate(types) if kinds[0] in _OPEN_PLAN]
    if any(b - a > 1 for a, b in pairwise(open_plan)):
        return False
    return all(
        i in open_plan or kinds[0] is RoomType.PARKING or i - 1 in open_plan or i + 1 in open_plan
        for i, kinds in enumerate(types)
    )

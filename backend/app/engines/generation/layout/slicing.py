"""Slicing trees: a building cut into rows and columns until each piece is a room.

The tree says how rooms lie next to each other; this module works out exact sizes.
Everything is in whole millimetres between wall centrelines, except a room's
demand, which is clear space inside its walls.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Iterator
from dataclasses import dataclass

from app.engines.generation.layout.sizing import AREA_TOL_M2, RoomDemand, Shape
from app.schemas.design.models import BuildingDefaults, RoomType

NO_FIT = 10**9


@dataclass(frozen=True)
class Leaf:
    room_id: str
    type: RoomType


@dataclass(frozen=True)
class Cut:
    across: bool
    """True: parts side by side, left to right. False: one behind another, front first."""
    parts: tuple[Node, ...]
    loose: bool = False
    """Its parts may end early and leave the rest open: a step in the outer wall."""


type Node = Leaf | Cut


@dataclass(frozen=True)
class Box:
    x: int
    y: int
    width: int
    depth: int


def row(parts: Iterable[Node], *, loose: bool = False) -> Node:
    return _cut(True, tuple(parts), loose)


def column(parts: Iterable[Node], *, loose: bool = False) -> Node:
    return _cut(False, tuple(parts), loose)


def _cut(across: bool, parts: tuple[Node, ...], loose: bool) -> Node:
    return parts[0] if len(parts) == 1 and not loose else Cut(across, parts, loose)


def leaves(node: Node) -> Iterator[Leaf]:
    if isinstance(node, Leaf):
        yield node
    else:
        for part in node.parts:
            yield from leaves(part)


# Share of any spare space a room takes; corridors never take any.
_GROWTH = {
    RoomType.LIVING: 4,
    RoomType.DINING: 3,
    RoomType.KITCHEN: 2,
    RoomType.MASTER_BEDROOM: 3,
    RoomType.BEDROOM: 3,
    RoomType.GUEST_BEDROOM: 3,
    RoomType.CHILDREN_BEDROOM: 3,
    RoomType.STUDY: 2,
    RoomType.CORRIDOR: 0,
}
_SMALL_ROOM_GROWTH = 1


@dataclass(frozen=True)
class _Walls:
    """What lies beyond each side: nothing, an inner wall or an outer-thickness wall."""

    left: str
    right: str
    front: str
    rear: str


@dataclass(frozen=True, slots=True)
class _Ready:
    """Everything about one room that sizing asks for again and again."""

    short: float
    long: float | None
    side: float
    area_mm2: float
    ratio: float | None
    parking: bool
    insets: dict[bool, float]
    """Wall taken from its size, across (True) and along the depth (False)."""


class SlicedPlan:
    """One tree with its wall allowances; sizes it for any set of demands.

    Results are kept between calls, because relaxation changes one room at a time.
    """

    def __init__(
        self,
        root: Node,
        defaults: BuildingDefaults,
        max_width: int,
        max_depth: int,
        shapes: dict[str, Shape] | None = None,
    ):
        self.root = root
        self._shapes = shapes or {}
        self._shortest_step = defaults.exterior_wall_thickness_mm
        self._limit = {True: max_width, False: max_depth}
        outer, inner = (
            defaults.exterior_wall_thickness_mm / 2,
            defaults.interior_wall_thickness_mm / 2,
        )
        self._half = {"outside": outer, "thick": outer, "inner": inner}
        self._insets: dict[str, dict[bool, float]] = {}
        self._parking = {x.room_id for x in leaves(root) if x.type is RoomType.PARKING}
        self._ready: dict[str, _Ready] = {}
        self._rooms: dict[int, tuple[str, ...]] = {}
        self._known: dict[tuple[int, bool, int, tuple[RoomDemand, ...]], int] = {}
        self._wanted: dict[str, RoomDemand] = {}
        self._signature: dict[int, tuple[RoomDemand, ...]] = {}
        self.work = 0
        """Cuts sized so far: the unit the search budget counts."""
        self._measure(root, _Walls("outside", "outside", "outside", "outside"))

    def _measure(self, node: Node, walls: _Walls) -> None:
        self._rooms[id(node)] = tuple(leaf.room_id for leaf in leaves(node))
        if isinstance(node, Leaf):
            sides = (walls.left, walls.right, walls.front, walls.rear)
            if node.type is RoomType.PARKING:  # open towards the outside
                taken = [0.0 if s == "outside" else self._half["thick"] for s in sides]
            else:
                taken = [self._half[s] for s in sides]
            self._insets[node.room_id] = {True: taken[0] + taken[1], False: taken[2] + taken[3]}
            return
        # An outer wall may stand there: beside open parking, or where a band ends early.
        open_sided = [
            (isinstance(p, Cut) and p.loose) or any(x.type is RoomType.PARKING for x in leaves(p))
            for p in node.parts
        ]
        for i, part in enumerate(node.parts):
            before = after = None
            if i:
                before = "thick" if open_sided[i - 1] else "inner"
            if i + 1 < len(node.parts):
                after = "thick" if open_sided[i + 1] else "inner"
            if node.across:
                inner = _Walls(before or walls.left, after or walls.right, walls.front, walls.rear)
            else:
                inner = _Walls(walls.left, walls.right, before or walls.front, after or walls.rear)
            self._measure(part, inner)

    # --- sizing ---------------------------------------------------------------

    def fits(self, wanted: list[RoomDemand], width: int, max_depth: int) -> bool:
        """Whether the rooms in the tree fit, maximum areas aside."""
        self._want(wanted)
        return self._need(self.root, width, known_across=True) <= max_depth

    def _want(self, wanted: list[RoomDemand]) -> None:
        self._wanted = {d.room_id: d for d in wanted}
        for room_id, d in self._wanted.items():
            shape = self._shapes.get(room_id)
            if room_id in self._insets:  # the tree may hold only some of the rooms yet
                self._ready[room_id] = _Ready(
                    d.min_width_mm,
                    d.depth_mm,
                    d.side_mm,
                    d.min_area_m2 * 1e6,
                    shape.max_ratio if shape else None,
                    room_id in self._parking,
                    self._insets[room_id],
                )
        self._signature = {
            key: tuple(self._wanted[r] for r in rooms) for key, rooms in self._rooms.items()
        }

    def fit(self, wanted: list[RoomDemand], width: int, max_depth: int) -> dict[str, Box] | None:
        """The shallowest building ``width`` wide whose rooms all meet their demands."""
        self._want(wanted)
        depth = self._need(self.root, width, known_across=True)
        if depth > max_depth:
            return None
        boxes: dict[str, Box] = {}
        if not self._place(self.root, Box(0, 0, width, depth), boxes):
            return None
        return boxes

    def _need(self, node: Node, size: int, *, known_across: bool) -> int:
        """Smallest size in the other direction, maximum areas aside; NO_FIT if none."""
        if isinstance(node, Leaf):
            return self._need_room(node, size, known_across)
        key = (id(node), known_across, size, self._signature[id(node)])
        found = self._known.get(key)
        if found is None:
            self.work += 1
            found = self._need_cut(node, size, known_across)
            self._known[key] = found
        return found

    def _need_cut(self, node: Cut, size: int, known_across: bool) -> int:
        if node.across != known_across:
            total = 0
            for part in node.parts:
                total += self._need(part, size, known_across=known_across)
                if total >= NO_FIT:
                    return NO_FIT
            return total

        def fits(other: int) -> bool:
            total = 0
            for part in node.parts:  # the innermost loop: rooms skip a call
                if isinstance(part, Leaf):
                    total += self._need_room(part, other, not known_across)
                else:
                    total += self._need(part, other, known_across=not known_across)
                if total > size:
                    return False
            return True

        # A room needs less the larger its other side, until it would get too thin, so
        # the sizes that fit run from a smallest to a largest.
        # shortcut: steps of an eighth could jump over a very short run. That loses an
        # arrangement and never accepts a wrong one; take finer steps if it matters.
        limit = self._limit[not known_across]
        area = sum(d.min_area_m2 for d in self._signature[id(node)])
        low = min(int(area * 1e6 / size) - 1, limit - 1)  # too little for the areas alone
        high = low
        while not fits(high):
            if high == limit:
                return NO_FIT
            low, high = high, min(limit, high + max(200, high // 8))
        while high - low > 1:
            middle = (low + high) // 2
            if fits(middle):
                high = middle
            else:
                low = middle
        return high

    def _need_room(self, leaf: Leaf, size: int, known_across: bool) -> int:
        room = self._ready[leaf.room_id]
        clear = size - room.insets[known_across]
        if clear <= 0:
            return NO_FIT
        short, long = room.short, room.long
        if long is None:
            return math.ceil(short + room.insets[not known_across])
        if room.parking:
            # Vehicles drive in from the front, so the bays cannot be turned.
            mine, other = (short, long) if known_across else (long, short)
            if clear < mine:
                return NO_FIT
        elif clear >= long:
            other = short
        elif clear >= short:
            other = long
        else:
            return NO_FIT
        if clear < room.side and other < room.side:
            other = room.side
        if room.area_mm2 > other * clear:
            other = room.area_mm2 / clear
        if room.ratio is not None:
            if other > room.ratio * clear:
                return NO_FIT
            if other * room.ratio < clear:
                other = clear / room.ratio
        return math.ceil(other + room.insets[not known_across])

    # --- placing --------------------------------------------------------------

    def _place(self, node: Node, box: Box, boxes: dict[str, Box]) -> bool:
        if isinstance(node, Leaf):
            boxes[node.room_id] = box
            insets = self._insets[node.room_id]
            clear = (box.width - insets[True], box.depth - insets[False])
            shape = self._shapes.get(node.room_id)
            largest = self._wanted[node.room_id].max_area_m2
            return (shape is None or shape.suits(*clear)) and (
                largest is None or clear[0] * clear[1] / 1e6 <= largest + AREA_TOL_M2
            )
        along, other = (box.width, box.depth) if node.across else (box.depth, box.width)
        sizes = [self._need(p, other, known_across=not node.across) for p in node.parts]
        spare = along - sum(sizes)
        if spare < 0:
            return False
        left = _share(
            spare,
            sizes,
            [
                self._most(p, size, size + spare, other, node.across)
                for p, size in zip(node.parts, sizes, strict=True)
            ],
            [max(_GROWTH.get(x.type, _SMALL_ROOM_GROWTH) for x in leaves(p)) for p in node.parts],
        )
        if left and not (node.loose and left >= self._shortest_step):
            return False
        at = box.x if node.across else box.y
        for part, size in zip(node.parts, sizes, strict=True):
            piece = (
                Box(at, box.y, size, box.depth) if node.across else Box(box.x, at, box.width, size)
            )
            if not self._place(part, piece, boxes):
                return False
            at += size
        return True

    def clear_area(self, room_id: str, box: Box) -> float:
        insets = self._insets[room_id]
        return (box.width - insets[True]) * (box.depth - insets[False]) / 1e6

    def _most(self, node: Node, low: int, high: int, other: int, across: bool) -> int:
        """Largest size from ``low`` to ``high`` in the given direction that keeps the
        rooms within their maximum areas and sensible shapes."""
        if isinstance(node, Cut):
            if node.across == across:
                return high  # its own parts share it out when it is placed
            while high - low > 1:  # ``low`` works
                middle = (low + high + 1) // 2
                if self._need(node, middle, known_across=across) <= other:
                    low = middle
                else:
                    high = middle
            return high if self._need(node, high, known_across=across) <= other else low
        if node.type is RoomType.CORRIDOR:
            return self._need_room(node, other, not across)
        insets = self._insets[node.room_id]
        clear = other - insets[not across]
        shape, largest = self._shapes.get(node.room_id), self._wanted[node.room_id].max_area_m2
        most = float(NO_FIT)
        if largest is not None:
            most = largest * 1e6 / clear
        if shape is not None:
            most = min(most, shape.max_area_m2 * 1e6 / clear)
            if shape.max_ratio is not None:
                most = min(most, shape.max_ratio * clear)
        return math.floor(most + insets[across])


def _share(spare: int, sizes: list[int], most: list[int], growth: list[int]) -> int:
    """Add ``spare`` to the sizes by growth share, within their maximums. Returns what
    is left over."""
    while spare:
        open_ = [i for i, s in enumerate(sizes) if growth[i] and s < most[i]]
        if not open_:
            return spare
        total, left = sum(growth[i] for i in open_), spare
        for i in open_:
            extra = min(max(spare * growth[i] // total, 1), most[i] - sizes[i], left)
            sizes[i] += extra
            left -= extra
        spare = left
    return 0

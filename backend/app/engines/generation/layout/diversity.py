"""How different two layouts are.

Room ids never count: swapping bedroom-2 and bedroom-3 gives the same layout. Nor
does a left-right mirror image. A front-rear one does: the road stays in front.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from app.engines.generation.layout.arrangement import Arrangement, PlacedRoom
from app.engines.geometry.floorplan import OUTSIDE
from app.schemas.design.models import OpeningKind

# Both calibrated in Stage 5: ``python -m tests.generation.calibration``.
MIN_DISTANCE = 0.25
SAME_PLAN_DISTANCE = 0.12
"""Below this, at one size, two layouts are one plan with its walls moved."""

_ONE_SIZE = 10_000
_Boxes = dict[tuple[int, str], list[tuple[int, int, int, int]]]


@dataclass(frozen=True)
class _Look:
    """Where each room type lies on each floor, from the building's front left corner."""

    boxes: _Boxes
    mirrored: _Boxes
    area: int


@dataclass(frozen=True)
class Fingerprint:
    actual: _Look
    one_size: _Look
    """The same with the building stretched to a fixed width and depth."""
    links: Counter[tuple[int, str, str]]
    """Which room types are joined on each floor, and how often."""


def fingerprint(*floors: Arrangement) -> Fingerprint:
    """Of one layout, given floor by floor from the lowest."""
    rooms = [(level, r) for level, floor in enumerate(floors) for r in floor.rooms]
    links: Counter[tuple[int, str, str]] = Counter()
    for level, floor in enumerate(floors):
        types: dict[str, str] = {r.id: r.type.value for r in floor.rooms} | {OUTSIDE: OUTSIDE}
        joined = {
            (min(o.room_id, o.to), max(o.room_id, o.to))
            for o in floor.openings
            if o.kind is not OpeningKind.WINDOW
        }
        for a, b in joined:
            links[level, min(types[a], types[b]), max(types[a], types[b])] += 1
    return Fingerprint(_look(rooms), _look(rooms, _ONE_SIZE), links)


def distance(one: Fingerprint, two: Fingerprint) -> float:
    """0 (the same) to 1: half for floor area used differently, half for joined rooms.

    Rounded to three decimals, so that what is compared is what is shown."""
    return _distance(one.actual, two.actual, one, two)


def distance_at_one_size(one: Fingerprint, two: Fingerprint) -> float:
    """The same, but blind to how wide and deep the building is."""
    return _distance(one.one_size, two.one_size, one, two)


def _distance(a: _Look, b: _Look, one: Fingerprint, two: Fingerprint) -> float:
    # Either may be mirrored, or both: that lines up the right sides, not the left ones,
    # which matters when one building is wider.
    shared = max(_shared(x, y) for x in (a.boxes, a.mirrored) for y in (b.boxes, b.mirrored))
    area = 1 - shared / (a.area + b.area - shared)
    either = (one.links | two.links).total()
    links = 1 - (one.links & two.links).total() / either if either else 0.0
    return round((area + links) / 2, 3)


def _look(rooms: list[tuple[int, PlacedRoom]], size: int | None = None) -> _Look:
    left, right = min(r.x_mm for _, r in rooms), max(r.x2_mm for _, r in rooms)
    front, rear = min(r.y_mm for _, r in rooms), max(r.y2_mm for _, r in rooms)
    width, depth = right - left, rear - front
    to_width, to_depth = size or width, size or depth
    boxes: _Boxes = {}
    mirrored: _Boxes = {}
    area = 0
    for level, r in rooms:
        x1, x2 = (round((x - left) * to_width / width) for x in (r.x_mm, r.x2_mm))
        y1, y2 = (round((y - front) * to_depth / depth) for y in (r.y_mm, r.y2_mm))
        boxes.setdefault((level, r.type), []).append((x1, y1, x2, y2))
        mirrored.setdefault((level, r.type), []).append((to_width - x2, y1, to_width - x1, y2))
        area += (x2 - x1) * (y2 - y1)
    return _Look(boxes, mirrored, area)


def _shared(one: _Boxes, two: _Boxes) -> int:
    """Area that both use for the same room type. Rooms of one plan never overlap."""
    total = 0
    for key, boxes in one.items():
        for ax1, ay1, ax2, ay2 in boxes:
            for bx1, by1, bx2, by2 in two.get(key, ()):
                w, d = min(ax2, bx2) - max(ax1, bx1), min(ay2, by2) - max(ay1, by1)
                if w > 0 and d > 0:
                    total += w * d
    return total

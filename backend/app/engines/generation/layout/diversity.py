"""How different two layouts are.

Room ids never count: swapping bedroom-2 and bedroom-3 gives the same layout. Nor
does a left-right mirror image. A front-rear one does: the road stays in front.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from app.engines.generation.layout.arrangement import Arrangement
from app.engines.geometry.floorplan import OUTSIDE
from app.schemas.design.models import OpeningKind

MIN_DISTANCE = 0.25  # starting value from ADR-030, to be calibrated in Stage 5
DUPLICATE_DISTANCE = 0.02  # the same plan, give or take a wall moved a little

_Boxes = dict[str, list[tuple[int, int, int, int]]]


@dataclass(frozen=True)
class Fingerprint:
    """Where each room type lies, seen from the building's front left corner, and
    which types are joined."""

    boxes: _Boxes
    mirrored: _Boxes
    area: int
    links: Counter[tuple[str, str]]


def fingerprint(arrangement: Arrangement) -> Fingerprint:
    rooms = arrangement.rooms
    left, right = min(r.x_mm for r in rooms), max(r.x2_mm for r in rooms)
    front = min(r.y_mm for r in rooms)
    boxes: _Boxes = {}
    mirrored: _Boxes = {}
    for r in rooms:
        y1, y2 = r.y_mm - front, r.y2_mm - front
        boxes.setdefault(r.type, []).append((r.x_mm - left, y1, r.x2_mm - left, y2))
        mirrored.setdefault(r.type, []).append((right - r.x2_mm, y1, right - r.x_mm, y2))
    types: dict[str, str] = {r.id: r.type.value for r in rooms} | {OUTSIDE: OUTSIDE}
    joined = {
        (min(o.room_id, o.to), max(o.room_id, o.to))
        for o in arrangement.openings
        if o.kind is not OpeningKind.WINDOW
    }
    links = Counter((min(types[a], types[b]), max(types[a], types[b])) for a, b in joined)
    return Fingerprint(boxes, mirrored, sum(r.width_mm * r.depth_mm for r in rooms), links)


def distance(one: Fingerprint, two: Fingerprint) -> float:
    """0 (the same) to 1: half for floor area used differently, half for joined rooms."""
    shared = max(_shared(one.boxes, two.boxes), _shared(one.mirrored, two.boxes))
    area = 1 - shared / (one.area + two.area - shared)
    either = (one.links | two.links).total()
    links = 1 - (one.links & two.links).total() / either if either else 0.0
    return (area + links) / 2


def _shared(one: _Boxes, two: _Boxes) -> int:
    """Area that both use for the same room type. Rooms of one plan never overlap."""
    total = 0
    for room_type, boxes in one.items():
        for ax1, ay1, ax2, ay2 in boxes:
            for bx1, by1, bx2, by2 in two.get(room_type, ()):
                w, d = min(ax2, bx2) - max(ax1, bx1), min(ay2, by2) - max(ay1, by1)
                if w > 0 and d > 0:
                    total += w * d
    return total

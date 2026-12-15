"""Usable size of a room of any shape, from its clear outline.

Phase 4's clear width comes from the room's bounding box, so a thin L-shape can
look wide. These look for real space instead.
"""

# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false
# (Shapely's stubs leave some parameters unknown.)

from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Sequence
from itertools import combinations, pairwise

import shapely
from shapely.geometry import MultiPoint, Polygon, box

from app.engines.generation.programme import Source
from app.engines.geometry import polygon as pg
from app.engines.geometry.models import RoomGeometry
from app.engines.geometry.polygon import XY
from app.engines.geometry.tolerance import LENGTH_EPS_MM, round_length

# Without a grid, GEOS can lose the whole answer when edges nearly coincide.
_GRID_MM = 1e-3
_MAX_LISTED_CORNERS = 16
# An end this shallow holds nothing one must walk to: a step where a wall gets thicker.
_NICHE_MM = 150


def rectangle_fits(outline: Sequence[XY], width_mm: float, depth_mm: float) -> bool:
    """Whether a rectangle fits, either way round, along any of the room's sides.

    shortcut: only directions of the sides are tried. A rectangle that fits at some
    other angle is missed, which can refuse an odd-shaped room but never accept one.
    """
    known = _rectangles(outline)
    if known is not None:
        short, long = sorted((width_mm, depth_mm))
        slack = 2 * LENGTH_EPS_MM
        return any(short <= a + slack and long <= b + slack for a, b in known)
    angles = {
        round(math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 90, 3) % 90
        for a, b in pg.edges(outline)
        if pg.distance(a, b) > LENGTH_EPS_MM
    }
    # Half a millimetre a side, so that an exact fit counts.
    w, d = (max(v - 2 * LENGTH_EPS_MM, LENGTH_EPS_MM) for v in (width_mm, depth_mm))
    return any(
        _has_place(turned, *size)
        for angle in sorted(angles)
        for turned in [pg.rotate(outline, -angle)]
        for size in ((w, d), (d, w))
    )


def _has_place(outline: list[XY], w: float, d: float) -> bool:
    """Look for the rectangle's lower left corner anywhere in the room except where
    the rectangle would touch a side."""
    blocked = [
        MultiPoint([(x - i, y - j) for x, y in edge for i in (0, w) for j in (0, d)]).convex_hull
        for edge in pg.edges(outline)
    ]
    room = Polygon(outline)
    taken = shapely.union_all(blocked, grid_size=_GRID_MM)
    free = room.difference(taken, grid_size=_GRID_MM)
    # Rounding can leave slivers that are not really free, so try a place in each.
    walls = room.buffer(10 * _GRID_MM, join_style="mitre")
    places = [g.representative_point() for g in shapely.get_parts(free) if not g.is_empty]
    return any(walls.covers(box(p.x, p.y, p.x + w, p.y + d)) for p in places)


def clear_outline(room: RoomGeometry) -> list[XY]:
    """The corners inside the walls, or none if they do not form a proper shape."""
    points = [(p.x, p.y) for p in room.clear_boundary]
    if len(points) < 3 or not Polygon(points).is_valid:
        return []
    redundant = set(pg.collinear_vertices(points))
    return [p for i, p in enumerate(points) if i not in redundant]


def stated_width(room: RoomGeometry, source: Source, depth_mm: float | None) -> float:
    """The room's width, in the sense of whoever stated the minimum it must meet.

    * The user gives a width and no depth, so either side of the room may provide it.
    * ArchNova's own widths go with the documented depth of the room type. Corridors
      have none: the narrowest part of the way through counts.
    * A vehicle bay needs its width across the shorter side.
    """
    outline = clear_outline(room)
    if source is Source.PRACTICAL or not outline:
        return room.clear.width_mm
    if source is not Source.DEFAULT:
        return longest_side(outline)
    return narrowest(outline) if depth_mm is None else widest(outline, depth_mm)


def longest_side(outline: Sequence[XY]) -> float:
    """The longest straight stretch of clear floor along the room's sides."""
    known = _rectangles(outline)
    if known is not None:
        return max(long for _, long in known)
    return _largest(outline, lambda width: rectangle_fits(outline, width, 0))


def widest(outline: Sequence[XY], depth_mm: float) -> float:
    """The longest side of a rectangle at least this deep. Where nothing is that deep,
    the side of the largest square."""
    known = _rectangles(outline)
    if known is not None:
        depth = depth_mm - 2 * LENGTH_EPS_MM
        deep = [long if depth <= short else short for short, long in known if depth <= long]
        return max(deep or [short for short, _ in known])
    if rectangle_fits(outline, 0, depth_mm):
        return _largest(outline, lambda width: rectangle_fits(outline, width, depth_mm))
    return _largest(outline, lambda width: rectangle_fits(outline, width, width))


def narrowest(outline: Sequence[XY]) -> float:
    """The widest anyone can be and still walk to every part of the corridor. A pinch on
    the way counts however short it is; a shallow niche at an end does not."""
    known = _rectangles(outline)
    if known is not None and len(outline) == 4:
        return known[0][0]
    return _largest(outline, lambda width: _this_wide_everywhere(outline, width))


def _rectangles(outline: Sequence[XY]) -> list[tuple[float, float]] | None:
    """(shorter, longer) side of every rectangle between the corner lines of a room
    with only square corners, which is nearly every room. None for other shapes, and
    for rooms with so many corners that a search is quicker."""
    if len(outline) > _MAX_LISTED_CORNERS:
        return None
    a, b = max(pg.edges(outline), key=lambda e: pg.distance(*e))
    turned = pg.rotate(outline, -math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])))
    if any(min(abs(p[0] - q[0]), abs(p[1] - q[1])) > LENGTH_EPS_MM for p, q in pg.edges(turned)):
        return None
    xs, ys = (_lines(p[axis] for p in turned) for axis in (0, 1))
    room = Polygon(turned)
    inside = [
        [bool(shapely.contains_xy(room, (x1 + x2) / 2, (y1 + y2) / 2)) for y1, y2 in pairwise(ys)]
        for x1, x2 in pairwise(xs)
    ]
    found: list[tuple[float, float]] = []
    for i, j in combinations(range(len(xs)), 2):
        for k, m in combinations(range(len(ys)), 2):
            if all(all(column[k:m]) for column in inside[i:j]):
                sides = sorted((xs[j] - xs[i], ys[m] - ys[k]))
                found.append((round_length(sides[0]), round_length(sides[1])))
    return found or None


def _lines(values: Iterable[float]) -> list[float]:
    kept: list[float] = []
    for value in sorted(values):
        if not kept or value - kept[-1] > LENGTH_EPS_MM:
            kept.append(value)
    return kept


def _this_wide_everywhere(outline: Sequence[XY], width: float) -> bool:
    """Shrinking by half the width loses every narrower part, and splits the room at a
    pinch. One piece, grown back, must reach everything but shallow niches."""
    room, reach = Polygon(outline), max(width / 2 - LENGTH_EPS_MM, 0)
    for piece in shapely.get_parts(room.buffer(-reach, join_style="mitre")):
        reached = piece.buffer(reach + _NICHE_MM, join_style="mitre")
        if room.difference(reached, grid_size=_GRID_MM).is_empty:
            return True
    return False


def _largest(outline: Sequence[XY], ok: Callable[[float], bool]) -> float:
    """The largest whole millimetre that passes, or 0."""
    x1, y1, x2, y2 = pg.bounding_box(outline)
    low, high = 0, int(math.hypot(x2 - x1, y2 - y1)) + 2  # longer than anything inside
    while high - low > 1:
        middle = (low + high) // 2
        low, high = (middle, high) if ok(middle) else (low, middle)
    return float(low)

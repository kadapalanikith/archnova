"""Usable size of a room of any shape, from its clear outline.

Phase 4's clear width comes from the room's bounding box, so a thin L-shape can
look wide. These look for real space instead.
"""

# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false
# (Shapely's stubs leave some parameters unknown.)

from __future__ import annotations

import math
from collections.abc import Callable, Sequence

import shapely
from shapely.geometry import MultiPoint, Polygon, box

from app.engines.geometry import polygon as pg
from app.engines.geometry.polygon import XY
from app.engines.geometry.tolerance import LENGTH_EPS_MM

# Without a grid, GEOS can lose the whole answer when edges nearly coincide.
_GRID_MM = 1e-3


def rectangle_fits(outline: Sequence[XY], width_mm: float, depth_mm: float) -> bool:
    """Whether a rectangle fits, either way round, along any of the room's sides.

    shortcut: only directions of the sides are tried. A rectangle that fits at some
    other angle is missed, which can refuse an odd-shaped room but never accept one.
    """
    if len(outline) == 4 and all(abs(a - 90) < 0.01 for a in pg.interior_angles(outline)):
        a, b = sorted(pg.distance(*e) for e in pg.edges(outline)[:2])  # most rooms
        short, long = sorted((width_mm, depth_mm))
        return short <= a + 2 * LENGTH_EPS_MM and long <= b + 2 * LENGTH_EPS_MM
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


def usable_width(outline: Sequence[XY], clear_width_mm: float, depth_mm: float | None) -> float:
    """Phase 4's clear width, cut down where the shape does not really offer it.

    With a depth: the widest rectangle of that depth. Without one, no depth is
    assumed: the width of the narrowest part.
    """

    def ok(width: float) -> bool:
        if depth_mm is None:
            return _this_wide_everywhere(outline, width)
        return rectangle_fits(outline, width, depth_mm)

    if ok(clear_width_mm):
        return clear_width_mm
    return _largest(ok, int(clear_width_mm))


def _this_wide_everywhere(outline: Sequence[XY], width: float) -> bool:
    """Shrinking by half the width and growing back loses every narrower part."""
    room, reach = Polygon(outline), max(width / 2 - LENGTH_EPS_MM, 0)
    kept = room.buffer(-reach, join_style="mitre").buffer(reach + LENGTH_EPS_MM, join_style="mitre")
    return room.difference(kept, grid_size=_GRID_MM).is_empty


def _largest(ok: Callable[[float], bool], too_big: int) -> float:
    """The largest whole millimetre that passes, or 0."""
    low, high = 0, too_big
    while high - low > 1:
        middle = (low + high) // 2
        low, high = (middle, high) if ok(middle) else (low, middle)
    return float(low)

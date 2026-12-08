# Shapely's type stubs (types-shapely) leave some parameters unannotated, so
# strict mode reports every buffer()/difference() call as partially unknown.
# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false
# pyright: reportUnknownArgumentType=false
"""Bridge between schema points and Shapely geometries.

Everything leaving this module is deterministic: regions are sorted, rings
start at a canonical vertex and coordinates are rounded.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

import shapely
from shapely import LineString, MultiPolygon, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.geometry.polygon import orient

from app.engines.geometry.polygon import XY
from app.engines.geometry.tolerance import LENGTH_EPS_MM, round_length
from app.schemas.design.models import Point


def xy(p: Point) -> XY:
    return (p.x, p.y)


def xys(points: Iterable[Point]) -> list[XY]:
    return [(p.x, p.y) for p in points]


def point(p: XY) -> Point:
    """Rounded schema point (built without re-validation)."""
    return Point.model_construct(x=round_length(p[0]), y=round_length(p[1]))


def segment(a: XY, b: XY) -> LineString:
    return LineString([a, b])


def polygons_of(geom: BaseGeometry) -> list[Polygon]:
    """Polygonal parts of any geometry, largest first, ties by position."""
    parts: list[Polygon] = []
    if isinstance(geom, Polygon):
        parts = [geom]
    elif isinstance(geom, MultiPolygon):
        parts = list(geom.geoms)
    elif hasattr(geom, "geoms"):
        for g in shapely.get_parts(geom):
            parts.extend(polygons_of(g))
    parts = [p for p in parts if not p.is_empty and p.area > 0]
    return sorted(
        parts, key=lambda p: (-round(p.area), round(p.bounds[0], 3), round(p.bounds[1], 3))
    )


def significant(geom: BaseGeometry, tol: float = LENGTH_EPS_MM) -> bool:
    """True when an areal geometry is thicker than the tolerance somewhere.

    Slivers produced by floating-point noise along shared edges have area but
    no thickness; eroding by the tolerance removes them.
    """
    if geom.is_empty or geom.area <= 0:
        return False
    # Every point of a region no thicker than tol lies within tol of its
    # boundary, so its area is at most 2·tol·perimeter + π·tol². Larger areas
    # are certainly significant; only small ones need the erosion test.
    if geom.area > 2 * tol * geom.length + 4 * tol * tol:
        return True
    return not geom.buffer(-tol, join_style="mitre").is_empty


def _canonical_ring(coords: Sequence[XY]) -> list[XY]:
    ring = list(coords[:-1]) if coords and coords[0] == coords[-1] else list(coords)
    if not ring:
        return ring
    start = min(range(len(ring)), key=lambda i: (round(ring[i][1], 3), round(ring[i][0], 3)))
    return ring[start:] + ring[:start]


def ring_points(poly: Polygon) -> list[Point]:
    """Exterior ring, counter-clockwise, starting at the lowest-then-leftmost vertex."""
    oriented = orient(poly, 1.0)
    coords: list[XY] = [(float(c[0]), float(c[1])) for c in oriented.exterior.coords]
    ring = _canonical_ring(coords)
    out: list[Point] = []
    for p in ring:
        pt = point(p)
        if not out or (pt.x, pt.y) != (out[-1].x, out[-1].y):
            out.append(pt)
    return out


def hole_points(poly: Polygon) -> list[list[Point]]:
    oriented = orient(poly, 1.0)
    holes: list[list[Point]] = []
    for interior in oriented.interiors:
        coords: list[XY] = [(float(c[0]), float(c[1])) for c in interior.coords]
        holes.append([point(p) for p in _canonical_ring(coords)])
    return sorted(holes, key=lambda h: (h[0].y, h[0].x) if h else (0.0, 0.0))


def max_outside_distance(part: BaseGeometry, container: BaseGeometry) -> float:
    """Furthest distance of ``part`` from ``container`` (attained at a vertex)."""
    best = 0.0
    for poly in polygons_of(part):
        for c in poly.exterior.coords:
            best = max(best, container.distance(shapely.Point(c)))
    return best


def representative(geom: BaseGeometry) -> XY:
    p = geom.representative_point()
    return (float(p.x), float(p.y))


def width_of(poly: Polygon | MultiPolygon) -> float:
    """Diameter of the largest circle that fits inside (a robust 'width')."""
    if poly.is_empty:
        return 0.0
    radius_line = shapely.maximum_inscribed_circle(poly, tolerance=2.0)
    return 2.0 * float(radius_line.length)

"""Pure-Python polygon maths on ``(x, y)`` tuples in millimetres.

Kept free of Shapely on purpose: these functions are small, exact enough,
give precise diagnostics (which edges cross, where) and are what the
property-based tests exercise directly. Boolean operations on regions
(setbacks, overlaps, unions) use Shapely in ``shapes.py``.

Conventions match the design schema: polygons are vertex lists without a
closing duplicate; counter-clockwise (positive signed area) is canonical;
edge ``i`` runs from vertex ``i`` to vertex ``(i + 1) % n``; the outward
normal of a counter-clockwise edge points to its right.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from app.engines.geometry.tolerance import LENGTH_EPS_MM

XY = tuple[float, float]


# --- vectors ----------------------------------------------------------------


def sub(a: XY, b: XY) -> XY:
    return (a[0] - b[0], a[1] - b[1])


def add(a: XY, b: XY) -> XY:
    return (a[0] + b[0], a[1] + b[1])


def scale(a: XY, k: float) -> XY:
    return (a[0] * k, a[1] * k)


def dot(a: XY, b: XY) -> float:
    return a[0] * b[0] + a[1] * b[1]


def cross(a: XY, b: XY) -> float:
    return a[0] * b[1] - a[1] * b[0]


def length(a: XY) -> float:
    return math.hypot(a[0], a[1])


def distance(a: XY, b: XY) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def unit(a: XY) -> XY:
    n = length(a)
    if n == 0:
        raise ValueError("zero-length vector")
    return (a[0] / n, a[1] / n)


def left_normal(d: XY) -> XY:
    """``d`` rotated 90° counter-clockwise."""
    return (-d[1], d[0])


def right_normal(d: XY) -> XY:
    """``d`` rotated 90° clockwise (outward for a counter-clockwise polygon)."""
    return (d[1], -d[0])


# --- polygon measures ---------------------------------------------------------


def signed_area(pts: Sequence[XY]) -> float:
    """Shoelace formula; positive when counter-clockwise (mm²)."""
    total = 0.0
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        total += x1 * y2 - x2 * y1
    return total / 2.0


def is_ccw(pts: Sequence[XY]) -> bool:
    return signed_area(pts) > 0


def perimeter(pts: Sequence[XY]) -> float:
    return sum(distance(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts)))


def edges(pts: Sequence[XY]) -> list[tuple[XY, XY]]:
    n = len(pts)
    return [(pts[i], pts[(i + 1) % n]) for i in range(n)]


def bounding_box(pts: Sequence[XY]) -> tuple[float, float, float, float]:
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return (min(xs), min(ys), max(xs), max(ys))


def interior_angles(pts: Sequence[XY]) -> list[float]:
    """Interior angle at each vertex of a counter-clockwise polygon, degrees.

    Angles above 180 mark reflex (inward-pointing) corners.
    """
    n = len(pts)
    out: list[float] = []
    for i in range(n):
        prev, cur, nxt = pts[i - 1], pts[i], pts[(i + 1) % n]
        a = sub(prev, cur)
        b = sub(nxt, cur)
        # Angle swept counter-clockwise from b to a is the interior angle for CCW.
        angle = math.degrees(math.atan2(cross(b, a), dot(b, a)))
        out.append(angle % 360.0)
    return out


def is_convex(pts: Sequence[XY]) -> bool:
    return all(a <= 180.0 + 1e-9 for a in interior_angles(pts))


def collinear_vertices(pts: Sequence[XY], tol: float = LENGTH_EPS_MM) -> list[int]:
    """Vertices lying (within ``tol``) on the segment joining their neighbours."""
    n = len(pts)
    out: list[int] = []
    for i in range(n):
        prev, cur, nxt = pts[i - 1], pts[i], pts[(i + 1) % n]
        if point_segment_distance(cur, prev, nxt) <= tol:
            out.append(i)
    return out


# --- segments -------------------------------------------------------------------


def point_segment_distance(p: XY, a: XY, b: XY) -> float:
    ab = sub(b, a)
    denom = dot(ab, ab)
    if denom == 0:
        return distance(p, a)
    t = max(0.0, min(1.0, dot(sub(p, a), ab) / denom))
    return distance(p, add(a, scale(ab, t)))


def point_line_distance(p: XY, a: XY, b: XY) -> float:
    """Distance from ``p`` to the infinite line through ``a`` and ``b``."""
    return abs(cross(sub(b, a), sub(p, a))) / length(sub(b, a))


def project_param(p: XY, a: XY, b: XY) -> float:
    """Distance along ``a→b`` of ``p``'s projection (may be <0 or >|ab|)."""
    d = sub(b, a)
    return dot(sub(p, a), d) / length(d)


@dataclass(frozen=True)
class SegmentContact:
    """How two segments meet. ``point`` is set for a single crossing/touch;
    ``overlap`` for collinear segments sharing a stretch."""

    kind: str  # "none" | "point" | "overlap"
    point: XY | None = None
    overlap: tuple[XY, XY] | None = None


def segment_contact(a1: XY, a2: XY, b1: XY, b2: XY, tol: float = LENGTH_EPS_MM) -> SegmentContact:
    # Fast reject: bounding boxes (grown by tol) do not meet.
    if (
        max(a1[0], a2[0]) + tol < min(b1[0], b2[0])
        or max(b1[0], b2[0]) + tol < min(a1[0], a2[0])
        or max(a1[1], a2[1]) + tol < min(b1[1], b2[1])
        or max(b1[1], b2[1]) + tol < min(a1[1], a2[1])
    ):
        return SegmentContact("none")
    da = sub(a2, a1)
    db = sub(b2, b1)
    la, lb = length(da), length(db)
    if la == 0 or lb == 0:
        return SegmentContact("none")
    # Fast reject: one segment lies wholly on one side of the other's line,
    # further than tol from it, so no point of it comes within tol.
    for d, n, p, q1, q2 in ((da, la, a1, b1, b2), (db, lb, b1, a1, a2)):
        c1, c2 = cross(d, sub(q1, p)), cross(d, sub(q2, p))
        if (c1 > tol * n and c2 > tol * n) or (c1 < -tol * n and c2 < -tol * n):
            return SegmentContact("none")
    denom = cross(da, db)
    collinear = point_line_distance(b1, a1, a2) <= tol and point_line_distance(b2, a1, a2) <= tol
    if collinear or abs(denom / (la * lb)) < 1e-12:
        if not collinear:
            return SegmentContact("none")  # parallel, apart
        # Collinear: overlap of parameter intervals along a.
        t1 = project_param(b1, a1, a2)
        t2 = project_param(b2, a1, a2)
        lo = max(0.0, min(t1, t2))
        hi = min(la, max(t1, t2))
        if hi - lo > tol:
            ua = unit(da)
            return SegmentContact(
                "overlap", overlap=(add(a1, scale(ua, lo)), add(a1, scale(ua, hi)))
            )
        if hi - lo > -tol:
            ua = unit(da)
            mid = (lo + hi) / 2
            return SegmentContact("point", point=add(a1, scale(ua, mid)))
        return SegmentContact("none")
    t = cross(sub(b1, a1), db) / denom
    u = cross(sub(b1, a1), da) / denom
    # Allow touching within tolerance (converted to parameter space).
    ta, ub = tol / la, tol / lb
    if -ta <= t <= 1 + ta and -ub <= u <= 1 + ub:
        return SegmentContact("point", point=add(a1, scale(da, min(1.0, max(0.0, t)))))
    # Near misses at endpoints: an endpoint within tol of the other segment.
    for p, s1, s2 in ((a1, b1, b2), (a2, b1, b2), (b1, a1, a2), (b2, a1, a2)):
        if point_segment_distance(p, s1, s2) <= tol:
            return SegmentContact("point", point=p)
    return SegmentContact("none")


@dataclass(frozen=True)
class SelfIntersection:
    edge_a: int
    edge_b: int
    point: XY


def self_intersections(pts: Sequence[XY], tol: float = LENGTH_EPS_MM) -> list[SelfIntersection]:
    """Every pair of edges that cross, touch or overlap where they should not.

    Adjacent edges legitimately share a vertex; they are reported only if they
    fold back onto each other (collinear overlap). Edges are swept in x order,
    so only pairs whose bounding boxes meet are compared; results are sorted
    by edge pair.
    """
    n = len(pts)
    found: list[SelfIntersection] = []
    segs = edges(pts)
    boxes = [
        (min(a[0], b[0]) - tol, max(a[0], b[0]) + tol, min(a[1], b[1]) - tol, max(a[1], b[1]) + tol)
        for a, b in segs
    ]
    order = sorted(range(n), key=lambda k: boxes[k][0])
    pairs: list[tuple[int, int]] = []
    for pos, k in enumerate(order):
        _, x_hi, y_lo, y_hi = boxes[k]
        for m in order[pos + 1 :]:
            bx_lo, _, by_lo, by_hi = boxes[m]
            if bx_lo > x_hi:
                break
            if by_lo <= y_hi and y_lo <= by_hi:
                pairs.append((min(k, m), max(k, m)))
    for i, j in sorted(pairs):
        (a1, a2), (b1, b2) = segs[i], segs[j]
        adjacent = j == i + 1 or (i == 0 and j == n - 1)
        contact = segment_contact(a1, a2, b1, b2, tol)
        if contact.kind == "none":
            continue
        if adjacent:
            if contact.kind == "overlap" and contact.overlap is not None:
                # Folding back: the shared stretch is longer than a point.
                o1, o2 = contact.overlap
                if distance(o1, o2) > tol:
                    found.append(SelfIntersection(i, j, o1))
            continue
        if contact.point is not None:
            found.append(SelfIntersection(i, j, contact.point))
        elif contact.overlap is not None:
            found.append(SelfIntersection(i, j, contact.overlap[0]))
    return found


def is_simple(pts: Sequence[XY]) -> bool:
    return len(pts) >= 3 and not self_intersections(pts) and abs(signed_area(pts)) > 0


# --- orientation and transforms -------------------------------------------------


def orient_ccw(pts: Sequence[XY]) -> tuple[list[XY], list[int]]:
    """Counter-clockwise copy of ``pts`` and, for each *new* edge index, the
    original edge index it came from (so per-edge data can be remapped).

    Vertex 0 is kept; when reversed, the remaining vertices are reversed as the
    app does (``apps/mobile/src/lib/project/plot.ts``).
    """
    n = len(pts)
    if signed_area(pts) >= 0:
        return list(pts), list(range(n))
    reversed_pts = [pts[0], *reversed(pts[1:])]
    # New edge k joins new vertices k and k+1 = old vertices (n-k)%n and n-k-1,
    # i.e. old edge n-1-k.
    return reversed_pts, [n - 1 - k for k in range(n)]


def translate(pts: Sequence[XY], dx: float, dy: float) -> list[XY]:
    return [(x + dx, y + dy) for x, y in pts]


def rotate(pts: Sequence[XY], degrees_ccw: float, origin: XY = (0.0, 0.0)) -> list[XY]:
    a = math.radians(degrees_ccw)
    c, s = math.cos(a), math.sin(a)
    ox, oy = origin
    return [(ox + (x - ox) * c - (y - oy) * s, oy + (x - ox) * s + (y - oy) * c) for x, y in pts]


# --- true north ------------------------------------------------------------------


def plan_to_world(p: XY, north_angle_deg: float) -> XY:
    """Plan coordinates → (east, north) coordinates.

    ``north_angle_deg`` is the schema's ``site.northAngleDeg``: the clockwise
    angle from plan +y to true north. True north in plan is
    ``(sin a, cos a)`` and east is ``(cos a, -sin a)``.
    """
    a = math.radians(north_angle_deg)
    x, y = p
    return (x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a))


def world_to_plan(p: XY, north_angle_deg: float) -> XY:
    a = math.radians(north_angle_deg)
    e, nn = p
    return (e * math.cos(a) + nn * math.sin(a), -e * math.sin(a) + nn * math.cos(a))


def bearing_of(direction: XY, north_angle_deg: float) -> float:
    """True-north bearing (clockwise from north, 0-360) of a plan direction."""
    plan_angle = math.degrees(math.atan2(direction[0], direction[1]))
    return (plan_angle - north_angle_deg) % 360.0


_COMPASS_8 = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]


def compass_point(bearing: float) -> str:
    """Nearest of the eight principal directions."""
    return _COMPASS_8[round((bearing % 360.0) / 45.0) % 8]


# --- offsets ----------------------------------------------------------------------


def _line_intersection(p: XY, d: XY, q: XY, e: XY) -> XY | None:
    denom = cross(d, e)
    if abs(denom) < 1e-12:
        return None
    t = cross(sub(q, p), e) / denom
    return add(p, scale(d, t))


def offset_edges(pts: Sequence[XY], distances: Sequence[float]) -> list[XY] | None:
    """Move every edge of a counter-clockwise polygon inward by its own
    distance (negative moves it outward) and re-intersect neighbouring edges.

    Gives exact sharp corners (convex and reflex). Returns ``None`` when the
    result is not a valid counter-clockwise simple polygon — offsets too large
    for the shape — so callers can fall back to a region-based method.
    """
    n = len(pts)
    lines: list[tuple[XY, XY]] = []
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        d = unit(sub(b, a))
        inward = left_normal(d)
        lines.append((add(a, scale(inward, distances[i])), d))
    out: list[XY] = []
    for i in range(n):
        p_prev, d_prev = lines[i - 1]
        p_cur, d_cur = lines[i]
        corner = _line_intersection(p_prev, d_prev, p_cur, d_cur)
        if corner is None:
            # Consecutive collinear edges: keep both offset positions at the vertex.
            v = pts[i]
            inward_prev = left_normal(d_prev)
            inward_cur = left_normal(d_cur)
            first = add(v, scale(inward_prev, distances[i - 1]))
            second = add(v, scale(inward_cur, distances[i]))
            out.append(first)
            if distance(first, second) > 1e-9:
                out.append(second)
            continue
        out.append(corner)
    if len(out) < 3 or signed_area(out) <= 0:
        return None
    # Each offset edge must keep its direction (no inverted edges).
    m = len(out)
    if m == n:
        for i in range(n):
            new_d = sub(out[(i + 1) % n], out[i])
            if dot(new_d, sub(pts[(i + 1) % n], pts[i])) <= 0:
                return None
    if self_intersections(out, tol=1e-6):
        return None
    return out

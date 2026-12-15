"""Working envelopes: the rectangle, in its own axes, that rooms are arranged in.

Only rectangular buildable regions (at any rotation) have one so far; tapered
and irregular regions come in Stage 7.
"""

from __future__ import annotations

import math
from collections.abc import Iterable

from app.engines.generation.layout.models import LayoutLimits
from app.engines.geometry import SiteAnalysis
from app.engines.geometry import polygon as pg
from app.engines.geometry.issues import EngineModel
from app.engines.geometry.polygon import XY
from app.engines.geometry.shapes import xys
from app.engines.geometry.tolerance import LENGTH_EPS_MM
from app.schemas.design.models import Point


class Envelope(EngineModel):
    """Room boundaries are wall centrelines, so this is the buildable rectangle
    less half an exterior wall. x runs along the front, y away from it."""

    origin: Point
    angle_deg: float
    width_mm: int
    depth_mm: int

    def to_plan(self, points: Iterable[XY]) -> list[XY]:
        turned = pg.rotate(list(points), self.angle_deg)
        return pg.translate(turned, self.origin.x, self.origin.y)


def rectangular_envelopes(
    site: SiteAnalysis, exterior_wall_mm: float, limits: LayoutLimits
) -> list[Envelope]:
    """One envelope per rectangular buildable region, largest first.

    Coverage and floor-area limits are not applied: they bound how much of an
    envelope is used, not where it is. Empty when no region is a rectangle.
    """
    front = site.plot.edges[site.plot.front_edge_index]
    along = pg.unit((front.end.x - front.start.x, front.end.y - front.start.y))
    found: list[Envelope] = []
    for region in site.buildable.regions:
        if region.holes:
            continue
        envelope = _fit(xys(region.boundary), along, exterior_wall_mm)
        if envelope is not None:
            found.append(envelope)
    return found[: limits.max_envelopes]


def _fit(ring: list[XY], along: XY, wall: float) -> Envelope | None:
    # Rounding can list one corner twice, which would make both look redundant.
    ring = [p for i, p in enumerate(ring) if pg.distance(p, ring[i - 1]) > LENGTH_EPS_MM]
    redundant = set(pg.collinear_vertices(ring))
    corners = [p for i, p in enumerate(ring) if i not in redundant]
    if len(corners) != 4:
        return None
    sides = [pg.sub(b, a) for a, b in pg.edges(corners)]
    front = max(range(4), key=lambda i: pg.dot(pg.unit(sides[i]), along))
    # Corners are rounded to 0.1 mm, so the longest side gives the truest angle;
    # each side of a counter-clockwise rectangle turns 90 degrees from the last.
    longest = max(range(4), key=lambda i: pg.length(sides[i]))
    x, y = sides[longest]
    angle = (math.degrees(math.atan2(y, x)) + 90 * (front - longest)) % 360
    # In the region's own axes, counter-clockwise from the front-left corner.
    a, b, c, d = pg.rotate(corners[front:] + corners[:front], -angle)
    gaps = (a[0] - d[0], b[0] - c[0], a[1] - b[1], d[1] - c[1])
    if any(abs(gap) > LENGTH_EPS_MM for gap in gaps):
        return None
    # The innermost corners, so rounding in the analysis never pushes a wall out.
    left, right = max(a[0], d[0]), min(b[0], c[0])
    near, far = max(a[1], b[1]), min(c[1], d[1])
    # The nudge keeps 9,770 mm from becoming 9,769 through rotation noise.
    width = math.floor(right - left - wall + 1e-6)
    depth = math.floor(far - near - wall + 1e-6)
    if width <= 0 or depth <= 0:
        return None
    [(x, y)] = pg.rotate([(left + wall / 2, near + wall / 2)], angle)
    return Envelope(origin=Point(x=x, y=y), angle_deg=angle, width_mm=width, depth_mm=depth)

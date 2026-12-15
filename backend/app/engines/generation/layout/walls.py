"""Walls from rooms: each stretch between two rooms, or between a room and the
outside, gets exactly one wall."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from itertools import combinations, pairwise

from app.engines.generation.layout.arrangement import PlacedRoom, reason
from app.engines.generation.layout.models import LayoutReason
from app.engines.geometry.tolerance import LENGTH_EPS_MM
from app.schemas.design.models import BuildingDefaults, RoomType, WallKind

# Open at the sides: no wall towards the outside or each other.
OPEN_SIDED = frozenset({RoomType.PARKING, RoomType.GARDEN})


@dataclass(frozen=True)
class Stretch:
    """Part of one line with the same room (or none) along each side."""

    horizontal: bool
    line: int
    lo: int
    hi: int
    low: PlacedRoom | None
    """The room in front of a horizontal line, or left of a vertical one."""
    high: PlacedRoom | None


@dataclass(frozen=True)
class WallRun:
    """One straight wall, from its low end to its high end."""

    horizontal: bool
    line: int
    lo: int
    hi: int
    kind: WallKind
    thickness: float


def find_stretches(rooms: Iterable[PlacedRoom]) -> list[Stretch]:
    """Every stretch of room boundary once, ordered by direction, line and position."""
    sides: dict[tuple[bool, int], tuple[list[PlacedRoom], list[PlacedRoom]]] = {}
    for r in rooms:
        for horizontal, start, end in ((True, r.y_mm, r.y2_mm), (False, r.x_mm, r.x2_mm)):
            sides.setdefault((horizontal, end), ([], []))[0].append(r)
            sides.setdefault((horizontal, start), ([], []))[1].append(r)

    out: list[Stretch] = []
    for (horizontal, line), (lows, highs) in sorted(sides.items(), key=lambda s: s[0]):
        cuts = sorted({c for r in lows + highs for c in _span(r, horizontal)})
        for lo, hi in pairwise(cuts):
            low, high = _covering(lows, horizontal, lo), _covering(highs, horizontal, lo)
            if low or high:
                out.append(Stretch(horizontal, line, lo, hi, low, high))
    return out


def _span(r: PlacedRoom, horizontal: bool) -> tuple[int, int]:
    return (r.x_mm, r.x2_mm) if horizontal else (r.y_mm, r.y2_mm)


def _covering(rooms: list[PlacedRoom], horizontal: bool, at: int) -> PlacedRoom | None:
    for r in rooms:
        lo, hi = _span(r, horizontal)
        if lo <= at < hi:
            return r
    return None


def wall_type(s: Stretch, defaults: BuildingDefaults) -> tuple[WallKind, float] | None:
    """Kind and thickness of the wall along a stretch, or None for an open side."""
    rooms = [r for r in (s.low, s.high) if r is not None]
    open_sided = [r for r in rooms if r.type in OPEN_SIDED]
    if len(open_sided) == len(rooms):
        return None
    if len(rooms) == 1:
        return WallKind.EXTERIOR, defaults.exterior_wall_thickness_mm
    # Phase 4 calls a wall with rooms on both sides interior, even towards an
    # open-sided one; there it still gets an exterior wall's thickness.
    if open_sided:
        return WallKind.INTERIOR, defaults.exterior_wall_thickness_mm
    return WallKind.INTERIOR, defaults.interior_wall_thickness_mm


def build_walls(stretches: list[Stretch], defaults: BuildingDefaults) -> list[WallRun]:
    """Join stretches end to end into the longest walls of one type. Where walls
    cross, the horizontal one runs through and the vertical one is split."""
    walled = [(s, t) for s in stretches if (t := wall_type(s, defaults)) is not None]
    starts = {(s.lo, s.line) for s, _ in walled if s.horizontal}
    ends = {(s.hi, s.line) for s, _ in walled if s.horizontal}
    crossings = starts & ends
    runs: list[WallRun] = []
    for s, (kind, thickness) in walled:
        last = runs[-1] if runs else None
        if (
            last is not None
            and (last.horizontal, last.line, last.hi) == (s.horizontal, s.line, s.lo)
            and (last.kind, last.thickness) == (kind, thickness)
            and (s.horizontal or (s.line, s.lo) not in crossings)
        ):
            runs[-1] = WallRun(s.horizontal, s.line, last.lo, s.hi, kind, thickness)
        else:
            runs.append(WallRun(s.horizontal, s.line, s.lo, s.hi, kind, thickness))
    return runs


def check_walls(runs: list[WallRun], stretches: list[Stretch]) -> list[LayoutReason]:
    """Walls that do not meet must not run into each other. They do where rooms are
    out of line by less than the walls' thickness."""
    found: list[LayoutReason] = []
    for a, b in combinations(runs, 2):
        if _meet(a, b):
            continue
        (ax1, ay1, ax2, ay2), (bx1, by1, bx2, by2) = _body(a), _body(b)
        x1, y1, x2, y2 = max(ax1, bx1), max(ay1, by1), min(ax2, bx2), min(ay2, by2)
        if min(x2 - x1, y2 - y1) > 2 * LENGTH_EPS_MM:  # thinner is noise to Phase 4 too
            found.append(
                reason(
                    "walls_collide",
                    f"Two walls run into each other near x {x1:g}, y {y1:g} mm. "
                    "Line the rooms up there, or move them further apart.",
                    *sorted(_rooms_along(a, stretches) | _rooms_along(b, stretches)),
                )
            )
    return found


def _meet(a: WallRun, b: WallRun) -> bool:
    if a.horizontal == b.horizontal:
        return a.line == b.line and (a.hi == b.lo or b.hi == a.lo)
    return a.lo <= b.line <= a.hi and b.lo <= a.line <= b.hi


def _body(w: WallRun) -> tuple[float, float, float, float]:
    near, far = w.line - w.thickness / 2, w.line + w.thickness / 2
    return (w.lo, near, w.hi, far) if w.horizontal else (near, w.lo, far, w.hi)


def _rooms_along(w: WallRun, stretches: list[Stretch]) -> set[str]:
    return {
        r.id
        for s in stretches
        if (s.horizontal, s.line) == (w.horizontal, w.line) and w.lo <= s.lo < w.hi
        for r in (s.low, s.high)
        if r is not None
    }

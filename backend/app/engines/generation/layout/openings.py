"""Doors, windows and passages: find each one's wall and check that it fits."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import pairwise

from app.engines.generation.layout.arrangement import PlacedOpening, PlacedRoom, Side, reason
from app.engines.generation.layout.models import LayoutReason
from app.engines.generation.layout.walls import Stretch, WallRun
from app.engines.geometry.floorplan import OUTSIDE
from app.schemas.design.models import WallEnd, WallSide


@dataclass(frozen=True)
class HostedOpening:
    placed: PlacedOpening
    wall: int
    """Index into the wall runs."""
    offset: int
    hinge: WallEnd
    swing: WallSide


def place_openings(
    openings: list[PlacedOpening],
    rooms: dict[str, PlacedRoom],
    stretches: list[Stretch],
    walls: list[WallRun],
    floor_height_mm: float,
) -> tuple[list[HostedOpening], list[LayoutReason]]:
    """Openings in wall order, and the reasons for every one that cannot be built."""
    hosted: list[HostedOpening] = []
    problems: list[LayoutReason] = []
    for o in openings:
        result = _place(o, rooms, stretches, walls, floor_height_mm)
        if isinstance(result, HostedOpening):
            hosted.append(result)
        else:
            problems.append(result)
    hosted.sort(key=lambda h: (h.wall, h.offset, h.placed.kind))
    for a, b in pairwise(hosted):
        overlap = a.offset + a.placed.width_mm - b.offset
        if a.wall == b.wall and overlap > 0:
            problems.append(
                reason(
                    "openings_overlap",
                    f"{a.placed.label} and {b.placed.label} overlap by {overlap} mm.",
                    *sorted({a.placed.room_id, b.placed.room_id}),
                )
            )
    entrances = sum(o.main_entrance for o in openings)
    if entrances != 1:
        problems.append(
            reason("main_entrance", f"There must be one main entrance, not {entrances}.")
        )
    return hosted, problems


def _place(
    o: PlacedOpening,
    rooms: dict[str, PlacedRoom],
    stretches: list[Stretch],
    walls: list[WallRun],
    floor_height_mm: float,
) -> HostedOpening | LayoutReason:
    refs = [o.room_id] + ([o.to] if o.to != OUTSIDE else [])
    missing = [r for r in refs if r not in rooms]
    if missing:
        return reason("unknown_room", f"{o.label}: there is no room {missing[0]}.", *missing)
    if o.sill_mm + o.height_mm > floor_height_mm:
        return reason(
            "opening_too_tall",
            f"{o.label} reaches {o.sill_mm + o.height_mm} mm; the wall is {floor_height_mm:g} mm.",
            *refs,
        )
    candidates = [s for s in stretches if _joins(s, o)]
    if not candidates:
        where = "has no outside wall there" if o.side else f"does not share a side with {o.to}"
        return reason("no_shared_wall", f"{o.label}: {o.room_id} {where}.", *refs)

    room = rooms[o.room_id]
    side_start = room.x_mm if candidates[0].horizontal else room.y_mm
    lo = side_start + (o.offset_mm or 0)
    if o.offset_mm is None:
        s = max(candidates, key=lambda c: c.hi - c.lo)  # the first of equals
    else:
        # An offset outside every stretch is measured against the last one it passes.
        s = next((c for c in reversed(candidates) if c.lo <= lo), candidates[0])
    host = next(
        (
            i
            for i, w in enumerate(walls)
            if (w.horizontal, w.line) == (s.horizontal, s.line) and w.lo <= s.lo and s.hi <= w.hi
        ),
        None,
    )
    if host is None:
        return reason("no_wall", f"{o.label}: that side is open and has no wall.", *refs)

    free_lo, free_hi = s.lo + _joining(walls, s, s.lo), s.hi - _joining(walls, s, s.hi)
    if o.offset_mm is None:
        lo = int((free_lo + free_hi - o.width_mm) // 2)
    if lo < free_lo or lo + o.width_mm > free_hi:
        return reason(
            "opening_does_not_fit",
            f"{o.label}: {o.width_mm} mm wide at offset {lo - side_start} mm, but the wall is "
            f"free only from {free_lo - side_start:g} to {free_hi - side_start:g} mm.",
            *refs,
        )
    room_is_high = s.high is not None and s.high.id == o.room_id
    return HostedOpening(
        placed=o,
        wall=host,
        offset=lo - walls[host].lo,
        # Hinged at the nearer corner, so an open door rests against a wall.
        hinge=WallEnd.START if lo - s.lo <= s.hi - lo - o.width_mm else WallEnd.END,
        # A wall's left is the rear of a horizontal one but the left of a vertical one.
        swing=WallSide.LEFT if room_is_high == s.horizontal else WallSide.RIGHT,
    )


def _joins(s: Stretch, o: PlacedOpening) -> bool:
    low, high = s.low.id if s.low else OUTSIDE, s.high.id if s.high else OUTSIDE
    if o.side is None:
        return {low, high} == {o.room_id, o.to}
    on_high_side = o.side in (Side.FRONT, Side.LEFT)
    return (
        s.horizontal == (o.side in (Side.FRONT, Side.REAR))
        and (high if on_high_side else low) == o.room_id
        and (low if on_high_side else high) == OUTSIDE
    )


def _joining(walls: list[WallRun], s: Stretch, at: int) -> float:
    """Half the thickness of the thickest wall meeting the stretch's line at ``at``."""
    return max(
        (
            w.thickness / 2
            for w in walls
            if w.horizontal != s.horizontal and w.line == at and w.lo <= s.line <= w.hi
        ),
        default=0.0,
    )

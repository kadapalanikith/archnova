"""Doors, passages and windows for rooms already placed.

Every room gets one way in, from the circulation where it can. A room that cannot
be joined is reported, never left out; the realiser and the gate judge the rest.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Set

from app.engines.generation.layout.arrangement import PlacedOpening, PlacedRoom, Side
from app.engines.generation.layout.gate import LIGHT_TYPES
from app.engines.generation.layout.models import LayoutReason
from app.engines.generation.layout.openings import joining
from app.engines.generation.layout.walls import Stretch, build_walls, find_stretches
from app.engines.generation.preferences import Relation
from app.engines.generation.programme import Programme, ProgrammeRoom
from app.engines.geometry.models import AnalysisOptions
from app.schemas.design.models import BuildingDefaults, OpeningKind, RoomType

_PIER_MM = math.ceil(AnalysisOptions().min_wall_segment_mm)
_DOOR_HEIGHT_MM = 2100
_SERVICE_TYPES = frozenset(
    {RoomType.BATHROOM, RoomType.TOILET, RoomType.STORE, RoomType.POOJA, RoomType.UTILITY}
)
# Wide openings without a door between living spaces: (widest, narrowest worth having).
_PASSAGE_MM = (1500, 800)

# Where a room is best entered from, first choice first.
_HALLS = (RoomType.CORRIDOR, RoomType.LIVING, RoomType.DINING, RoomType.FOYER)
_WAYS_IN: dict[RoomType, tuple[RoomType, ...]] = {
    RoomType.LIVING: _HALLS,
    RoomType.DINING: (RoomType.LIVING, RoomType.CORRIDOR, RoomType.FOYER),
    RoomType.KITCHEN: (RoomType.DINING, *_HALLS),
    RoomType.UTILITY: (RoomType.KITCHEN, *_HALLS),
    RoomType.STORE: (*_HALLS, RoomType.KITCHEN),
    RoomType.FOYER: (RoomType.LIVING, RoomType.CORRIDOR),
}


def _key(s: Stretch) -> tuple[bool, int, int]:
    return (s.horizontal, s.line, s.lo)


class _Fitter:
    def __init__(self, rooms: list[PlacedRoom], defaults: BuildingDefaults):
        self.rooms = {r.id: r for r in rooms}
        self.stretches = find_stretches(rooms)
        walls = build_walls(self.stretches, defaults)
        # What is left of each wall once the walls meeting it and the openings are out.
        self.free: dict[tuple[bool, int, int], list[tuple[int, int]]] = {}
        for s in self.stretches:
            lo = s.lo + math.ceil(joining(walls, s, s.lo))
            self.free[_key(s)] = [(lo, s.hi - math.ceil(joining(walls, s, s.hi)))]
        self.openings: list[PlacedOpening] = []
        self.joined: set[frozenset[str]] = set()

    def between(self, a: str, b: str) -> list[Stretch]:
        return [s for s in self.stretches if s.low and s.high and {s.low.id, s.high.id} == {a, b}]

    def outer(self, room_id: str, side: Side) -> list[Stretch]:
        horizontal = side in (Side.FRONT, Side.REAR)
        first = side in (Side.FRONT, Side.LEFT)
        room = self.rooms[room_id]
        return [
            s
            for s in self.stretches
            if s.horizontal == horizontal
            and (s.high if first else s.low) is room
            and (s.low if first else s.high) is None
        ]

    def cut(
        self, stretches: list[Stretch], widths: tuple[int, int], align: str = "centre"
    ) -> tuple[int, int] | None:
        """Take space for an opening as near ``widths[0]`` wide as fits, at least
        ``widths[1]``: its start and width. It fills a gap too small for piers."""
        widest, narrowest = widths
        options = [(hi - lo, -lo, _key(s)) for s in stretches for lo, hi in self.free[_key(s)]]
        if not options:
            return None
        room, at, key = max(options, key=lambda o: o[:2])
        lo, hi = -at, room - at
        if room < narrowest:
            return None
        if room - 2 * _PIER_MM >= narrowest:
            width = min(widest, room - 2 * _PIER_MM)
            start = {
                "low": lo + _PIER_MM,
                "centre": (lo + hi - width) // 2,
                "high": hi - _PIER_MM - width,
            }[align]
        elif room <= widest:
            start, width = lo, room  # wall to wall
        else:
            return None
        self.free[key].remove((lo, hi))
        self.free[key] += [
            (a, b) for a, b in ((lo, start - _PIER_MM), (start + width + _PIER_MM, hi)) if b > a
        ]
        return start, width

    def join(self, room_id: str, to: str, kind: OpeningKind, widths: tuple[int, int]) -> bool:
        pair = frozenset((room_id, to))
        if pair in self.joined:
            return True
        stretches = self.between(room_id, to)
        found = self.cut(stretches, widths, "low" if kind is OpeningKind.DOOR else "centre")
        if found is None:
            return False
        self._add(room_id, stretches[0].horizontal, found, to=to, kind=kind)
        self.joined.add(pair)
        return True

    def _add(self, room_id: str, horizontal: bool, found: tuple[int, int], **extra: object) -> None:
        room = self.rooms[room_id]
        start, width = found
        self.openings.append(
            PlacedOpening.model_validate(
                {
                    "room_id": room_id,
                    "offset_mm": start - (room.x_mm if horizontal else room.y_mm),
                    "width_mm": width,
                    "height_mm": _DOOR_HEIGHT_MM,
                    **extra,
                }
            )
        )

    def entrance(self, room_id: str, side: Side) -> bool:
        stretches = self.outer(room_id, side)
        found = self.cut(stretches, (1000, 900), "low")
        if found is None:
            return False
        self._add(
            room_id,
            stretches[0].horizontal,
            found,
            side=side,
            kind=OpeningKind.DOOR,
            main_entrance=True,
        )
        return True

    def window(self, room_id: str, side: Side) -> bool:
        kind = self.rooms[room_id].type
        small = kind in _SERVICE_TYPES
        widths = (600, 450) if small or kind is RoomType.CORRIDOR else (1800, 750)
        stretches = self.outer(room_id, side)
        found = self.cut(stretches, widths)
        if found is None:
            return False
        self._add(
            room_id,
            stretches[0].horizontal,
            found,
            side=side,
            kind=OpeningKind.WINDOW,
            height_mm=600 if small else 1200,
            sill_mm=1500 if small else 900,
        )
        return True


def fit_openings(
    rooms: list[PlacedRoom],
    programme: Programme,
    open_sides: Set[Side],
    defaults: BuildingDefaults,
    *,
    windows: bool = True,
) -> tuple[list[PlacedOpening], list[LayoutReason]]:
    """``open_sides``: those of the building that face open ground or a road. Without
    ``windows`` it only finds out whether the rooms can be joined and lit."""
    fit = _Fitter(rooms, defaults)
    problems: list[LayoutReason] = []
    by_type: dict[RoomType, list[str]] = {}
    for r in rooms:
        by_type.setdefault(r.type, []).append(r.id)
    brief = {r.id: r for r in programme.rooms}
    access = programme.accessibility
    least_door = math.ceil(access.min_door_width_mm or 0) if access else 0

    def door(a: str, b: str) -> bool:
        types = {fit.rooms[a].type, fit.rooms[b].type}
        usual = 750 if types & _SERVICE_TYPES else 900
        wanted = max(usual, least_door)
        return fit.join(a, b, OpeningKind.DOOR, (wanted, wanted)) or (
            # Too tight for the width asked for: M2 reports that, not a missing door.
            least_door > usual and fit.join(a, b, OpeningKind.DOOR, (usual, usual))
        )

    def connect(a: str, b: str) -> bool:
        """Open between living spaces, a door otherwise."""
        if {fit.rooms[a].type, fit.rooms[b].type} <= {
            RoomType.LIVING, RoomType.DINING, RoomType.CORRIDOR, RoomType.FOYER, RoomType.KITCHEN,
        }:  # fmt: skip
            return fit.join(a, b, OpeningKind.PASSAGE, _PASSAGE_MM)
        return door(a, b)

    entered = False
    for rid in by_type.get(RoomType.FOYER, []) + by_type.get(RoomType.LIVING, [])[:1]:
        for side in (Side.FRONT, Side.LEFT, Side.RIGHT):
            if not entered and side in open_sides and fit.outer(rid, side):
                entered = fit.entrance(rid, side)
    if not entered:
        problems.append(
            _problem("no_entrance_place", "No foyer or living room wall faces open ground.")
        )

    # Attached rooms first: their only door must not lose its place to another.
    for r in sorted(rooms, key=lambda r: (_owner(brief, r.id) is None, r.id)):
        if r.type in (RoomType.CORRIDOR, RoomType.PARKING):
            continue
        owner = _owner(brief, r.id)
        if owner is not None:
            ok = door(r.id, owner)
        else:
            first_living = by_type.get(RoomType.LIVING, [""])[0] == r.id
            halls = [o for t in _WAYS_IN.get(r.type, _HALLS) for o in by_type.get(t, ())]
            # The first living room is where the house is entered: it needs a way on
            # only if there is a corridor.
            if first_living:
                halls = by_type.get(RoomType.CORRIDOR, [])
            ok = any(connect(r.id, o) for o in halls if o != r.id) or (first_living and not halls)
        if not ok:
            problems.append(
                _problem("no_access_place", f"{r.name} touches nothing to open from.", r.id)
            )
        if r.type in LIGHT_TYPES and not any(fit.outer(r.id, s) for s in open_sides):
            problems.append(_problem("no_window_place", f"{r.name} faces no open ground.", r.id))
    _social_links(fit, programme, by_type, connect)

    for r in rooms if windows else ():
        if r.type is RoomType.PARKING:
            continue
        sides = [s for s in Side if s in open_sides and fit.outer(r.id, s)]
        sides.sort(key=lambda s: -max(x.hi - x.lo for x in fit.outer(r.id, s)))
        most = 2 if r.type not in _SERVICE_TYPES else 1
        for side in sides:
            if most and fit.window(r.id, side):
                most -= 1
    return fit.openings, problems


def _owner(brief: dict[str, ProgrammeRoom], room_id: str) -> str | None:
    return brief[room_id].attached_to if room_id in brief else None


def _social_links(
    fit: _Fitter,
    programme: Programme,
    by_type: dict[RoomType, list[str]],
    connect: Callable[[str, str], bool],
) -> None:
    """Extra openings people expect or asked for, where the rooms share a wall."""
    pairs = [(RoomType.KITCHEN, RoomType.DINING), (RoomType.DINING, RoomType.LIVING)]
    if any(r.includes_dining and r.type is RoomType.LIVING for r in programme.rooms):
        pairs.append((RoomType.KITCHEN, RoomType.LIVING))
    pairs += [(RoomType.FOYER, RoomType.LIVING)]
    asked = [
        (p.room_type, p.other_type) for p in programme.relations if p.relation is Relation.CONNECTED
    ]
    for one, two in pairs + asked:
        for a in by_type.get(one, ()):
            if any(frozenset((a, b)) in fit.joined for b in by_type.get(two, ())):
                continue
            for b in by_type.get(two, ()):
                if a != b and fit.between(a, b) and connect(a, b):
                    break


def _problem(code: str, message: str, *room_ids: str) -> LayoutReason:
    return LayoutReason(code=f"search.{code}", message=message, room_ids=list(room_ids))

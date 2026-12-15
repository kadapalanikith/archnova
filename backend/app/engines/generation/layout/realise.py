"""Arrangement → canonical design document (ADR-030, Stage 2).

Adds nothing the arrangement does not say and changes nothing it does: an
arrangement that cannot be built raises :class:`ArrangementError` with every
reason found. Whether the result is sound is for Phase 4 to judge.
"""

from __future__ import annotations

from app.engines.generation.layout.arrangement import (
    Arrangement,
    ArrangementError,
    PlacedRoom,
    check_rooms,
    reason,
)
from app.engines.generation.layout.envelope import Envelope
from app.engines.generation.layout.models import LayoutRequest
from app.engines.generation.layout.openings import HostedOpening, place_openings
from app.engines.generation.layout.walls import (
    Stretch,
    build_walls,
    check_walls,
    find_stretches,
    wall_type,
)
from app.engines.generation.programme import GENERATOR_VERSION
from app.schemas.design.models import (
    DESIGN_SCHEMA_VERSION,
    Building,
    BuildingDefaults,
    DesignConstraints,
    DesignDocument,
    DesignMetadata,
    DoorSpec,
    Floor,
    Opening,
    OpeningKind,
    Point,
    Provenance,
    Room,
    Wall,
)


class _Corners:
    """Plan coordinates, worked out once per corner so that rooms and walls
    meeting at a corner hold exactly the same numbers."""

    def __init__(self, envelope: Envelope) -> None:
        self._envelope = envelope
        self._known: dict[tuple[int, int], Point] = {}

    def at(self, x: int, y: int) -> Point:
        if (x, y) not in self._known:
            [(px, py)] = self._envelope.to_plan([(x, y)])
            # 0.1 micrometre: drops rotation noise, far below any tolerance. + 0.0: no -0.0.
            self._known[x, y] = Point(x=round(px, 4) + 0.0, y=round(py, 4) + 0.0)
        return self._known[x, y]


def realise(request: LayoutRequest, envelope: Envelope, arrangement: Arrangement) -> DesignDocument:
    """``envelope`` must be one of the request's site, made for its exterior walls."""
    inputs, defaults = request.inputs, request.defaults
    if inputs.site is None:
        raise ValueError("the request has no site")  # LayoutRequest refuses this
    if len(inputs.floors) != 1:
        message = f"{len(inputs.floors)} floors were asked for; only one is supported yet."
        raise ArrangementError([reason("one_floor_only", message)])
    [floor] = inputs.floors
    rooms = sorted(arrangement.rooms, key=lambda r: (r.y_mm, r.x_mm, r.id))
    problems = check_rooms(
        rooms, envelope, defaults.exterior_wall_thickness_mm, request.limits.max_rooms_per_floor
    )
    if problems:
        raise ArrangementError(problems)

    stretches = find_stretches(rooms)
    runs = build_walls(stretches, defaults)
    openings, problems = place_openings(
        arrangement.openings, {r.id: r for r in rooms}, stretches, runs, floor.height_mm
    )
    problems = check_walls(runs, stretches) + problems
    if problems:
        raise ArrangementError(problems)

    corners = _Corners(envelope)
    walls = [
        Wall(
            id=f"gen-wall-L{floor.level}-{i}",
            start=corners.at(*((w.lo, w.line) if w.horizontal else (w.line, w.lo))),
            end=corners.at(*((w.hi, w.line) if w.horizontal else (w.line, w.hi))),
            thickness_mm=w.thickness,
            kind=w.kind,
        )
        for i, w in enumerate(runs, 1)
    ]
    return DesignDocument(
        schema_version=DESIGN_SCHEMA_VERSION,
        metadata=DesignMetadata(
            name="Generated layout",
            provenance=Provenance.GENERATOR,
            generator_version=GENERATOR_VERSION,
        ),
        site=inputs.site,
        constraints=inputs.constraints or DesignConstraints(),
        building=Building(
            defaults=defaults,
            floors=[
                Floor(
                    id=f"floor-L{floor.level}",
                    level=floor.level,
                    name=floor.name,
                    height_mm=floor.height_mm,
                    rooms=[
                        Room(
                            id=r.id,
                            name=r.name,
                            type=r.type,
                            boundary=[corners.at(*p) for p in _outline(r, stretches, defaults)],
                        )
                        for r in rooms
                    ],
                    walls=walls,
                    openings=[
                        _opening(o, f"L{floor.level}-{i}", walls) for i, o in enumerate(openings, 1)
                    ],
                )
            ],
        ),
    )


def _outline(
    room: PlacedRoom, stretches: list[Stretch], defaults: BuildingDefaults
) -> list[tuple[int, int]]:
    """The room's corners, counter-clockwise from the front left, plus a point
    wherever the wall along a side changes thickness: Phase 4 takes one
    thickness per edge, so without it the clear area would be wrong."""

    def side(horizontal: bool, on_high_side: bool, line: int) -> list[tuple[int, int]]:
        parts = [
            s
            for s in stretches
            if (s.horizontal, s.line) == (horizontal, line)
            and (s.high if on_high_side else s.low) is room
        ]
        thickness = [t[1] if (t := wall_type(s, defaults)) else 0.0 for s in parts]
        changes = [s.lo for i, s in enumerate(parts) if i and thickness[i] != thickness[i - 1]]
        return [(c, line) if horizontal else (line, c) for c in changes]

    x1, x2, y1, y2 = room.x_mm, room.x2_mm, room.y_mm, room.y2_mm
    return [
        (x1, y1),
        *side(True, True, y1),
        (x2, y1),
        *side(False, False, x2),
        (x2, y2),
        *reversed(side(True, False, y2)),
        (x1, y2),
        *reversed(side(False, True, x1)),
    ]


def _opening(hosted: HostedOpening, number: str, walls: list[Wall]) -> Opening:
    o = hosted.placed
    return Opening(
        id=f"gen-{o.kind.value}-{number}",
        wall_id=walls[hosted.wall].id,
        kind=o.kind,
        offset_mm=hosted.offset,
        width_mm=o.width_mm,
        height_mm=o.height_mm,
        sill_height_mm=o.sill_mm,
        door=DoorSpec(
            hinge_end=hosted.hinge, swing_side=hosted.swing, is_main_entrance=o.main_entrance
        )
        if o.kind is OpeningKind.DOOR
        else None,
    )

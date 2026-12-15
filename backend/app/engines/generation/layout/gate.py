"""The generator quality gate: is a plan good enough to offer?

Separate from Phase 4 (is the geometry sound?) and M2 (does it meet the brief, and
how well?). It is stricter than both and changes neither. These are ArchNova
design-quality rules. They are not building-code requirements, and passing them
says nothing about compliance.
"""

from __future__ import annotations

import math

from shapely.geometry import LineString, Polygon
from shapely.geometry import Point as GeoPoint

from app.engines.generation.layout.models import LayoutReason
from app.engines.generation.layout.sizing import SizeReport, sensible_shapes
from app.engines.generation.programme import BEDROOM_TYPES, Programme
from app.engines.generation.scoring import CandidateScore
from app.engines.geometry import DesignAnalysis, Issue, Severity
from app.engines.geometry.floorplan import OUTSIDE
from app.engines.geometry.models import ConnectionKind, OpeningGeometry, PlotGeometry
from app.engines.geometry.polygon import XY
from app.engines.geometry.shapes import xys
from app.schemas.design.models import DesignDocument, OpeningKind, RoomType

# Stable ids: renaming one is a breaking change (tests pin them).
GATE_RULES: dict[str, str] = {
    "gate.geometry_error": "Phase 4 finds no errors.",
    "gate.mandatory_unmet": "Every mandatory requirement is met (M2's hard checks).",
    "gate.size_unusable": "Every room keeps its mandatory and smallest usable sizes.",
    "gate.room_out_of_proportion": "No room is far larger than asked for, or very long and narrow.",
    "gate.no_entrance": "There is a main entrance from outside.",
    "gate.entrance_invalid": "One main entrance leads from open ground into a living room, "
    "foyer, dining room or corridor.",
    "gate.room_without_access": "Every room has a door, passage or open side.",
    "gate.room_unreachable": "Every room can be reached from the entrance.",
    "gate.private_route": "No room is reached only through a bedroom or bathroom, except one "
    "attached to it.",
    "gate.door_to_nowhere": "Every door leads somewhere.",
    "gate.circulation_blocked": "Corridors, doors and passages are wide enough to use.",
    "gate.opening_invalid": "Every opening sits properly in its wall.",
    "gate.no_natural_light": "Every bedroom and living room has a window to open ground or an "
    "open-to-sky courtyard.",
    "gate.wall_defect": "Every wall joins the others along a room's side.",
    "gate.stair_unusable": "Stairs fit and arrive in a clear space.",
    "gate.unsupported_floor": "No floor area hangs over nothing.",
}

# Phase 4 findings that the gate refuses, whatever their severity there.
_PHASE_4: dict[str, str] = {
    "circulation.no_entrance": "gate.no_entrance",
    "circulation.unreachable": "gate.room_unreachable",
    "room.no_access": "gate.room_without_access",
    "opening.door_to_void": "gate.door_to_nowhere",
    "opening.main_entrance_not_exterior": "gate.entrance_invalid",
    "opening.missing_wall": "gate.opening_invalid",
    "opening.beyond_wall": "gate.opening_invalid",
    "opening.taller_than_wall": "gate.opening_invalid",
    "opening.overlap": "gate.opening_invalid",
    "opening.at_junction": "gate.opening_invalid",
    "wall.free_end": "gate.wall_defect",
    "wall.not_on_room_boundary": "gate.wall_defect",
    "stair.does_not_fit": "gate.stair_unusable",
    "stair.arrival_blocked": "gate.stair_unusable",
    "structure.overhang": "gate.unsupported_floor",
}

LIGHT_TYPES = BEDROOM_TYPES | {RoomType.LIVING}
PRIVATE_TYPES = BEDROOM_TYPES | {RoomType.BATHROOM, RoomType.TOILET}
_ENTRY_TYPES = frozenset({RoomType.LIVING, RoomType.FOYER, RoomType.DINING, RoomType.CORRIDOR})
_PASSABLE = {ConnectionKind.DOOR, ConnectionKind.PASSAGE, ConnectionKind.OPEN}

# ArchNova design heuristics, not building-code requirements.
OPEN_GROUND_MM = 600  # clear ground in front of a window or entrance, unless a road
MIN_LIGHT_WINDOW_M2 = 0.8
MIN_PASSAGE_MM = 700


def faces_open_ground(plot: PlotGeometry, at: XY, outward: XY) -> bool:
    """Whether ``at``, on an outer wall face, looks onto open ground of this plot or a
    road. A wall on the plot line faces a neighbour, who may build against it."""
    x, y = at[0] + outward[0] * OPEN_GROUND_MM, at[1] + outward[1] * OPEN_GROUND_MM
    if Polygon(xys(plot.boundary)).distance(GeoPoint(x, y)) <= 1:
        return True
    inside = (at[0] - outward[0], at[1] - outward[1])  # 1 mm in: a face may be on the edge
    return any(
        e.road_facing and _cross(inside, (x, y), (e.start.x, e.start.y), (e.end.x, e.end.y))
        for e in plot.edges
    )


def _cross(a: XY, b: XY, c: XY, d: XY) -> bool:
    def side(p: XY, q: XY, r: XY) -> float:
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    return side(a, b, c) * side(a, b, d) <= 0 and side(c, d, a) * side(c, d, b) <= 0


def check_quality(
    design: DesignDocument,
    analysis: DesignAnalysis,
    programme: Programme,
    score: CandidateScore,
    sizes: SizeReport,
) -> list[LayoutReason]:
    """Every reason not to offer the plan, in the order of ``GATE_RULES``."""
    found = [r for issue in analysis.report.issues if (r := _from_phase_4(issue)) is not None]
    found += [
        _reason("gate.mandatory_unmet", f"{c.rule_id}: {c.message}", c.room_ids)
        for c in score.hard_violations
        if c.rule_id != "geometry.error"  # reported above, as Phase 4 words it
    ]
    for failure in sizes.failures:
        narrow = failure.code == "sizing.too_narrow"  # only corridors have no depth to keep
        rule = "gate.circulation_blocked" if narrow else "gate.size_unusable"
        found.append(_reason(rule, failure.message, failure.room_ids))
    plan = _Plan(design, analysis, programme)
    found += plan.proportions(programme)
    found += plan.entrance() + plan.narrow_openings() + plan.private_routes() + plan.light()
    order = list(GATE_RULES)
    return sorted(found, key=lambda r: (order.index(r.code), r.room_ids, r.message))


def _reason(code: str, message: str, room_ids: list[str]) -> LayoutReason:
    return LayoutReason(code=code, message=message, room_ids=room_ids)


def _from_phase_4(issue: Issue) -> LayoutReason | None:
    code = _PHASE_4.get(issue.rule_id)
    if code is None and issue.severity is Severity.ERROR:
        code = "gate.geometry_error"
    if code is None:
        return None
    rooms = [e.id for e in issue.elements if e.kind.value == "room"]
    return _reason(code, f"{issue.rule_id}: {issue.message}", rooms)


class _Plan:
    def __init__(self, design: DesignDocument, analysis: DesignAnalysis, programme: Programme):
        self.plot = analysis.plot
        self.rooms = {r.id: r for f in analysis.floors for r in f.rooms}
        self.walls = {w.id: w for f in analysis.floors for w in f.walls}
        self.openings = [o for f in analysis.floors for o in f.openings]
        floors = design.building.floors
        self.outline = {r.id: Polygon(xys(r.boundary)) for f in floors for r in f.rooms}
        self.main = {
            o.id
            for f in floors
            for o in f.openings
            if o.door is not None and o.door.is_main_entrance
        }
        self.owner = {r.id: r.attached_to for r in programme.rooms if r.attached_to}

    def proportions(self, programme: Programme) -> list[LayoutReason]:
        found: list[LayoutReason] = []
        for rid, shape in sensible_shapes(programme).items():
            room = self.rooms.get(rid)
            if room is None or shape.suits(room.clear.width_mm, room.clear.length_mm):
                continue
            ratio = f" and {shape.max_ratio:g} times as long as wide" if shape.max_ratio else ""
            found.append(
                _reason(
                    "gate.room_out_of_proportion",
                    f"{room.name} is {room.clear.width_mm:.0f} x {room.clear.length_mm:.0f} mm; "
                    f"ArchNova allows up to {shape.max_area_m2:g} m²{ratio} (a design rule).",
                    [rid],
                )
            )
        return found

    def entrance(self) -> list[LayoutReason]:
        doors = [o for o in self.openings if o.id in self.main]
        if not doors:
            return [_reason("gate.no_entrance", "No door is marked as the main entrance.", [])]
        found: list[LayoutReason] = []

        def invalid(message: str, *room_ids: str) -> None:
            found.append(_reason("gate.entrance_invalid", message, list(room_ids)))

        if len(doors) > 1:
            invalid(f"{len(doors)} doors are marked as the main entrance.")
        for door in doors:
            inside = [r for r in door.connects if r in self.rooms]
            for rid in inside:
                if self.rooms[rid].type not in _ENTRY_TYPES:
                    invalid(f"The main entrance opens into {self.rooms[rid].name}.", rid)
            if OUTSIDE in door.connects and inside and not self._open_to_sky(door, inside[0]):
                invalid("The main entrance faces a neighbour's plot, not open ground.", *inside)
        return found

    def narrow_openings(self) -> list[LayoutReason]:
        return [
            _reason(
                "gate.circulation_blocked",
                f"The {o.kind.value} {o.id} is {o.width_mm:.0f} mm wide; at least "
                f"{MIN_PASSAGE_MM} mm is needed to walk through.",
                [r for r in o.connects if r in self.rooms],
            )
            for o in self.openings
            if o.kind is not OpeningKind.WINDOW and o.width_mm < MIN_PASSAGE_MM - 1
        ]

    def private_routes(self) -> list[LayoutReason]:
        """Rooms that can be reached, but only by walking through a private one."""
        doors = {
            rid: {a.room_id for a in r.adjacent if _PASSABLE & set(a.connections)}
            for rid, r in self.rooms.items()
        }
        entered = {
            rid
            for o in self.openings
            if o.kind is not OpeningKind.WINDOW and OUTSIDE in o.connects
            for rid in o.connects
            if rid in self.rooms
        }

        def reach(*, through_private: bool) -> set[str]:
            seen, queue = set(entered), list(entered)
            while queue:
                at = queue.pop()
                stop = self.rooms[at].type in PRIVATE_TYPES and not through_private
                for nxt in doors[at] - seen:
                    if not stop or self.owner.get(nxt) == at:
                        seen.add(nxt)
                        queue.append(nxt)
            return seen

        return [
            _reason(
                "gate.private_route",
                f"{self.rooms[rid].name} can be reached only through a bedroom or bathroom.",
                [rid],
            )
            for rid in sorted(reach(through_private=True) - reach(through_private=False))
        ]

    def light(self) -> list[LayoutReason]:
        area: dict[str, float] = {}
        for o in self.openings:
            if o.kind is OpeningKind.WINDOW:
                for rid in o.connects:
                    if rid in self.rooms and self._open_to_sky(o, rid):
                        size = o.width_mm * (o.head_height_mm - o.sill_height_mm) / 1e6
                        area[rid] = area.get(rid, 0.0) + size
        return [
            _reason(
                "gate.no_natural_light",
                f"{r.name} has {area.get(rid, 0.0):.2f} m² of window facing open ground or a "
                f"courtyard; ArchNova asks for at least {MIN_LIGHT_WINDOW_M2} m² (a design "
                "rule, not a building-code requirement).",
                [rid],
            )
            for rid, r in sorted(self.rooms.items())
            if r.type in LIGHT_TYPES and area.get(rid, 0.0) < MIN_LIGHT_WINDOW_M2 - 1e-6
        ]

    def _open_to_sky(self, o: OpeningGeometry, room_id: str) -> bool:
        """Whether the far side of the opening, seen from the room, is open ground."""
        wall, room = self.walls[o.wall_id], self.outline[room_id]
        normal = math.radians(wall.angle_deg + 90)
        nx, ny = math.cos(normal), math.sin(normal)
        half = wall.thickness_mm / 2

        def beyond(sign: int, distance: float) -> XY:
            return (o.center.x + sign * nx * distance, o.center.y + sign * ny * distance)

        near = [room.distance(GeoPoint(beyond(sign, half + 10))) for sign in (1, -1)]
        sign = 1 if near[0] > near[1] else -1
        if OUTSIDE in o.connects:
            # Another wing of the house may stand right in front.
            ahead = LineString([beyond(sign, half + 10), beyond(sign, half + OPEN_GROUND_MM)])
            if any(
                ahead.intersects(shape)
                for rid, shape in self.outline.items()
                if rid != room_id and self.rooms[rid].type is not RoomType.GARDEN
            ):
                return False
            return faces_open_ground(self.plot, beyond(sign, half), (sign * nx, sign * ny))
        # A garden within the house is an open-to-sky courtyard. Parking, balconies
        # and terraces may be roofed, so they do not count.
        probe = GeoPoint(beyond(sign, half + OPEN_GROUND_MM))
        return any(
            other != room_id
            and self.rooms[other].type is RoomType.GARDEN
            and self.outline[other].distance(probe) <= 1
            for other in o.connects
        )

# Shapely's type stubs (types-shapely) leave some parameters unannotated, so
# strict mode reports every buffer()/difference() call as partially unknown.
# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false
# pyright: reportUnknownArgumentType=false
"""Geometry of one floor: walls, openings and rooms, and their consistency.

Conventions (DESIGN_SCHEMA.md): room boundaries follow wall centrelines, so
a room's *clear* (carpet) outline is its boundary moved inward by half the
thickness of the wall on each side, and its *external* outline is moved
outward by the same amount. A wall's left side is on the left when walking
from its start to its end.

Work order per floor: walls (sides, junctions) → openings (positions, what
they connect) → rooms (dimensions, adjacency, containment).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field

import shapely
from shapely import LineString, Polygon, STRtree
from shapely.geometry.base import BaseGeometry

from app.engines.geometry import polygon as pg
from app.engines.geometry.issues import (
    ElementKind,
    ElementRef,
    Issue,
    IssueCategory,
    Measurement,
    Severity,
    make_issue,
    mm,
    mm2,
)
from app.engines.geometry.models import (
    Adjacency,
    AnalysisOptions,
    ConnectionKind,
    Dimensions,
    JunctionKind,
    OpeningGeometry,
    RoomGeometry,
    RuleSource,
    WallGeometry,
    WallJunction,
)
from app.engines.geometry.polygon import XY
from app.engines.geometry.shapes import (
    max_outside_distance,
    point,
    polygons_of,
    representative,
    ring_points,
    significant,
    xy,
    xys,
)
from app.engines.geometry.tolerance import (
    LENGTH_EPS_MM,
    MIN_SHARED_EDGE_MM,
    SIDE_PROBE_MM,
    area_m2,
    round_angle,
    round_area,
    round_length,
    round_ratio,
)
from app.schemas.design.models import (
    Floor,
    OpeningKind,
    Room,
    RoomType,
    Wall,
    WallKind,
)

OUTSIDE = "outside"

# Rooms that are normally open to the air on at least one side.
OPEN_SPACE_TYPES = frozenset(
    {RoomType.BALCONY, RoomType.TERRACE, RoomType.GARDEN, RoomType.PARKING}
)
# Open spaces allowed inside setbacks without comment (reported as info).
SETBACK_FRIENDLY_TYPES = frozenset({RoomType.GARDEN, RoomType.PARKING})


def _ref_room(room_id: str, floor_id: str) -> ElementRef:
    return ElementRef(kind=ElementKind.ROOM, id=room_id, floor_id=floor_id)


def _ref_wall(wall_id: str, floor_id: str) -> ElementRef:
    return ElementRef(kind=ElementKind.WALL, id=wall_id, floor_id=floor_id)


def _ref_opening(opening_id: str, floor_id: str) -> ElementRef:
    return ElementRef(kind=ElementKind.OPENING, id=opening_id, floor_id=floor_id)


# --------------------------------------------------------------------------
# Context
# --------------------------------------------------------------------------


@dataclass
class RoomShape:
    room: Room
    pts: list[XY]
    simple: bool
    poly: BaseGeometry
    open_space: bool


@dataclass
class WallShape:
    wall: Wall
    a: XY
    b: XY
    length: float
    direction: XY
    left: XY
    line: LineString
    footprint: Polygon
    height: float

    def at(self, s: float) -> XY:
        return pg.add(self.a, pg.scale(self.direction, s))


@dataclass
class Junction:
    other: str
    kind: JunctionKind
    at: XY
    at_end: str | None
    """Which end of *this* wall, or None when the other wall meets mid-wall."""
    other_ends_here: bool
    """True when the other wall ends at this point (it abuts this wall)."""


@dataclass
class EdgeCover:
    """Wall coverage of one room edge."""

    a: XY
    b: XY
    length: float
    thickness: float
    """Thickness of the wall covering most of the edge (0 if none)."""
    covered: list[tuple[float, float]]
    uncovered: list[tuple[float, float]]


@dataclass
class FloorContext:
    floor: Floor
    rooms: list[RoomShape]
    walls: list[WallShape]
    room_by_id: dict[str, RoomShape]
    wall_by_id: dict[str, WallShape]
    room_tree: STRtree
    wall_tree: STRtree
    junctions: dict[str, list[Junction]] = field(default_factory=dict[str, list[Junction]])
    wall_sides: dict[str, tuple[list[str], list[str], bool]] = field(
        default_factory=dict[str, tuple[list[str], list[str], bool]]
    )
    opening_connects: dict[str, list[str]] = field(default_factory=dict[str, list[str]])
    edge_covers: dict[str, list[EdgeCover]] = field(default_factory=dict[str, list[EdgeCover]])

    def rooms_at(self, p: XY) -> list[str]:
        probe = shapely.Point(p)
        hits = sorted(int(i) for i in self.room_tree.query(probe))
        return sorted(self.rooms[i].room.id for i in hits if self.rooms[i].poly.covers(probe))

    def room_candidates(self, geom: BaseGeometry, pad: float = 0.0) -> list[RoomShape]:
        """Rooms whose bounding boxes come within ``pad`` of ``geom``'s (id order)."""
        hits = self.room_tree.query(_padded_box(geom, pad))
        return [self.rooms[i] for i in sorted(int(i) for i in hits)]

    def wall_candidates(self, geom: BaseGeometry, pad: float = 0.0) -> list[WallShape]:
        hits = self.wall_tree.query(_padded_box(geom, pad))
        return [self.walls[i] for i in sorted(int(i) for i in hits)]


def _padded_box(geom: BaseGeometry, pad: float) -> BaseGeometry:
    if pad == 0:
        return geom
    min_x, min_y, max_x, max_y = geom.bounds
    return shapely.box(min_x - pad, min_y - pad, max_x + pad, max_y + pad)


def build_context(floor: Floor) -> FloorContext:
    rooms: list[RoomShape] = []
    for room in floor.rooms:
        pts = xys(room.boundary)
        simple = not pg.self_intersections(pts)
        poly: BaseGeometry = Polygon(pts)
        if not poly.is_valid:
            poly = shapely.make_valid(poly)
        rooms.append(RoomShape(room, pts, simple, poly, room.type in OPEN_SPACE_TYPES))
    walls: list[WallShape] = []
    for wall in floor.walls:
        a, b = xy(wall.start), xy(wall.end)
        d = pg.unit(pg.sub(b, a))
        line = LineString([a, b])
        walls.append(
            WallShape(
                wall=wall,
                a=a,
                b=b,
                length=pg.distance(a, b),
                direction=d,
                left=pg.left_normal(d),
                line=line,
                footprint=line.buffer(wall.thickness_mm / 2, cap_style="flat"),
                height=wall.height_mm or floor.height_mm,
            )
        )
    return FloorContext(
        floor=floor,
        rooms=rooms,
        walls=walls,
        room_by_id={r.room.id: r for r in rooms},
        wall_by_id={w.wall.id: w for w in walls},
        room_tree=STRtree([r.poly for r in rooms]),
        wall_tree=STRtree([w.line for w in walls]),
    )


# --------------------------------------------------------------------------
# Walls
# --------------------------------------------------------------------------


def _end_name(w: WallShape, p: XY) -> str | None:
    if pg.distance(p, w.a) <= LENGTH_EPS_MM:
        return "start"
    if pg.distance(p, w.b) <= LENGTH_EPS_MM:
        return "end"
    return None


def _find_junctions(ctx: FloorContext) -> list[Issue]:
    fid = ctx.floor.id
    issues: list[Issue] = []
    junctions: dict[str, list[Junction]] = {w.wall.id: [] for w in ctx.walls}
    for w1 in ctx.walls:
        for w2 in ctx.wall_candidates(w1.line, LENGTH_EPS_MM):
            if w2.wall.id <= w1.wall.id:
                continue
            contact = pg.segment_contact(w1.a, w1.b, w2.a, w2.b)
            pair = [_ref_wall(w1.wall.id, fid), _ref_wall(w2.wall.id, fid)]
            if contact.kind == "overlap" and contact.overlap is not None:
                o1, o2 = contact.overlap
                issues.append(
                    make_issue(
                        "wall.collinear_overlap",
                        pair,
                        f"Walls {w1.wall.id} and {w2.wall.id} overlap along "
                        f"{round_length(pg.distance(o1, o2)):g} mm.",
                        measurements=[mm("overlapLength", pg.distance(o1, o2))],
                        location=point(((o1[0] + o2[0]) / 2, (o1[1] + o2[1]) / 2)),
                        suggestion="Delete the duplicate or shorten one wall so they only meet "
                        "end to end.",
                    )
                )
                continue
            if contact.kind != "point" or contact.point is None:
                continue
            p = contact.point
            e1, e2 = _end_name(w1, p), _end_name(w2, p)
            if e1 and e2:
                parallel = abs(pg.cross(w1.direction, w2.direction)) < 1e-6
                kind = JunctionKind.CONTINUATION if parallel else JunctionKind.CORNER
                junctions[w1.wall.id].append(Junction(w2.wall.id, kind, p, e1, True))
                junctions[w2.wall.id].append(Junction(w1.wall.id, kind, p, e2, True))
            elif e1 or e2:
                # A tee: one wall ends on the other's side.
                junctions[w1.wall.id].append(
                    Junction(w2.wall.id, JunctionKind.TEE, p, e1, other_ends_here=e2 is not None)
                )
                junctions[w2.wall.id].append(
                    Junction(w1.wall.id, JunctionKind.TEE, p, e2, other_ends_here=e1 is not None)
                )
            else:
                issues.append(
                    make_issue(
                        "wall.crossing",
                        pair,
                        f"Walls {w1.wall.id} and {w2.wall.id} cross away from their ends.",
                        location=point(p),
                        suggestion="Split both walls at the crossing point so they meet at "
                        "junctions.",
                    )
                )
    for wall_id in junctions:
        junctions[wall_id].sort(key=lambda j: (j.other, j.at))
    ctx.junctions = junctions

    # Bodies of walls that are not joined must not collide. The tree holds
    # centrelines, so pad the query by the thickest wall's half thickness.
    reach = max((w.wall.thickness_mm for w in ctx.walls), default=0.0) / 2
    for w1 in ctx.walls:
        joined = {j.other for j in junctions[w1.wall.id]}
        for w2 in ctx.wall_candidates(w1.footprint, reach):
            if w2.wall.id <= w1.wall.id or w2.wall.id in joined:
                continue
            if pg.segment_contact(w1.a, w1.b, w2.a, w2.b).kind != "none":
                continue  # crossing/overlap already reported
            inter = w1.footprint.intersection(w2.footprint)
            if significant(inter):
                issues.append(
                    make_issue(
                        "wall.footprint_overlap",
                        [_ref_wall(w1.wall.id, fid), _ref_wall(w2.wall.id, fid)],
                        f"The bodies of walls {w1.wall.id} and {w2.wall.id} overlap by "
                        f"{round_area(inter.area) / 1e6:g} m² without meeting at a junction.",
                        measurements=[mm2("overlapArea", inter.area)],
                        location=point(representative(inter)),
                        suggestion="Move the walls apart, or join them at their centrelines.",
                    )
                )
    return issues


def probe_sides(ctx: FloorContext, w: WallShape, s: float) -> tuple[list[str], list[str]]:
    reach = w.wall.thickness_mm / 2 + SIDE_PROBE_MM
    base = w.at(s)
    return (
        ctx.rooms_at(pg.add(base, pg.scale(w.left, reach))),
        ctx.rooms_at(pg.add(base, pg.scale(w.left, -reach))),
    )


def analyze_walls(
    ctx: FloorContext, plot: BaseGeometry, buildable: BaseGeometry | None
) -> tuple[list[WallGeometry], list[Issue]]:
    fid = ctx.floor.id
    issues = _find_junctions(ctx)
    has_rooms = bool(ctx.rooms)
    openings_by_wall: dict[str, list[str]] = {}
    for o in ctx.floor.openings:
        openings_by_wall.setdefault(o.wall_id, []).append(o.id)

    out: list[WallGeometry] = []
    for w in ctx.walls:
        ref = _ref_wall(w.wall.id, fid)
        left: set[str] = set()
        right: set[str] = set()
        outside_samples = 0
        both_samples = 0
        for t in (0.25, 0.5, 0.75):
            ls, rs = probe_sides(ctx, w, w.length * t)
            left.update(ls)
            right.update(rs)
            if not ls or not rs:
                outside_samples += 1
            if ls and rs:
                both_samples += 1
        faces_outside = outside_samples > 0
        ctx.wall_sides[w.wall.id] = (sorted(left), sorted(right), faces_outside)

        # Containment, measured on the wall body (to its outer face).
        outside_plot = w.footprint.difference(plot)
        if significant(outside_plot):
            issues.append(
                make_issue(
                    "wall.outside_plot",
                    [ref],
                    f"Wall {w.wall.id} extends up to "
                    f"{round_length(max_outside_distance(outside_plot, plot)):g} mm outside the "
                    "plot.",
                    measurements=[
                        mm("maxDistanceOutside", max_outside_distance(outside_plot, plot)),
                        mm2("areaOutside", outside_plot.area),
                    ],
                    location=point(representative(outside_plot)),
                    suggestion="Move the wall inside the plot boundary.",
                )
            )
        elif buildable is not None:
            outside_b = w.footprint.difference(buildable)
            if significant(outside_b):
                depth = max_outside_distance(outside_b, buildable)
                issues.append(
                    make_issue(
                        "wall.outside_buildable",
                        [ref],
                        f"Wall {w.wall.id} reaches {round_length(depth):g} mm into a setback "
                        "(measured to its outer face).",
                        measurements=[mm("depthIntoSetback", depth), mm2("area", outside_b.area)],
                        location=point(representative(outside_b)),
                        suggestion=f"Move the wall inward by {math.ceil(depth):g} mm or reduce "
                        "its thickness.",
                    )
                )

        if has_rooms and w.wall.kind is not WallKind.PARAPET:
            loose, loose_at = _off_room_boundary(ctx, w)
            if loose > 2 * LENGTH_EPS_MM:
                issues.append(
                    make_issue(
                        "wall.not_on_room_boundary",
                        [ref],
                        f"{round_length(loose):g} mm of wall {w.wall.id} is not on any "
                        "room boundary.",
                        measurements=[mm("lengthOffBoundary", loose)],
                        location=point(loose_at),
                        suggestion="Align room boundaries with the wall centreline, or remove "
                        "the wall.",
                    )
                )
            if w.wall.kind is WallKind.EXTERIOR and both_samples == 3:
                issues.append(
                    make_issue(
                        "wall.kind_mismatch",
                        [ref],
                        f"Wall {w.wall.id} is marked exterior but has rooms on both sides.",
                        suggestion="Mark it interior (and check its thickness).",
                    )
                )
            elif w.wall.kind is WallKind.INTERIOR and outside_samples >= 2:
                issues.append(
                    make_issue(
                        "wall.kind_mismatch",
                        [ref],
                        f"Wall {w.wall.id} is marked interior but faces the outside.",
                        suggestion="Mark it exterior (and check its thickness).",
                    )
                )

        joined_ends = {j.at_end for j in ctx.junctions[w.wall.id] if j.at_end}
        for end_name, end_point in (("start", w.a), ("end", w.b)):
            if end_name not in joined_ends and w.wall.kind is not WallKind.PARAPET:
                issues.append(
                    make_issue(
                        "wall.free_end",
                        [ref],
                        f"The {end_name} of wall {w.wall.id} does not meet another wall.",
                        location=point(end_point),
                        suggestion="Extend the wall to the nearest wall, or confirm it is a "
                        "free-standing wall.",
                        key=end_name,
                    )
                )

        out.append(
            WallGeometry(
                id=w.wall.id,
                kind=w.wall.kind,
                length_mm=round_length(w.length),
                thickness_mm=w.wall.thickness_mm,
                height_mm=w.height,
                angle_deg=round_angle(math.degrees(math.atan2(w.direction[1], w.direction[0]))),
                footprint=[point(c) for c in _rect(w)],
                left_room_ids=sorted(left),
                right_room_ids=sorted(right),
                faces_outside=faces_outside,
                shared=bool(left) and bool(right) and not faces_outside,
                junctions=[
                    WallJunction(wall_id=j.other, kind=j.kind, at=point(j.at), at_end=j.at_end)
                    for j in ctx.junctions[w.wall.id]
                ],
                opening_ids=sorted(openings_by_wall.get(w.wall.id, [])),
            )
        )
    return out, issues


def _off_room_boundary(ctx: FloorContext, w: WallShape) -> tuple[float, XY]:
    """Length of the wall centreline not on any room boundary, and a point on it."""
    spans: list[tuple[float, float]] = []
    for rs in ctx.room_candidates(w.line, LENGTH_EPS_MM):
        for a, b in pg.edges(rs.pts):
            span = _overlap_params(w.a, w.b, a, b)
            if span is not None:
                spans.append(span)
    cursor, loose, at = 0.0, 0.0, None
    for lo, hi in _merge(spans):
        if lo > cursor:
            loose += lo - cursor
            at = at or w.at((cursor + lo) / 2)
        cursor = max(cursor, hi)
    if w.length > cursor:
        loose += w.length - cursor
        at = at or w.at((cursor + w.length) / 2)
    return loose, at or w.at(w.length / 2)


def _rect(w: WallShape) -> list[XY]:
    h = w.wall.thickness_mm / 2
    off = pg.scale(w.left, h)
    return [pg.sub(w.a, off), pg.sub(w.b, off), pg.add(w.b, off), pg.add(w.a, off)]


# --------------------------------------------------------------------------
# Openings
# --------------------------------------------------------------------------


def _blocked_intervals(ctx: FloorContext, w: WallShape) -> list[tuple[float, float, str]]:
    """Stretches of ``w`` occupied by the bodies of walls that join it."""
    blocked: list[tuple[float, float, str]] = []
    for j in ctx.junctions.get(w.wall.id, []):
        if j.kind is JunctionKind.CONTINUATION:
            continue
        other = ctx.wall_by_id[j.other]
        # Width the other wall occupies along this one depends on the angle.
        sin = abs(pg.cross(w.direction, other.direction))
        half = other.wall.thickness_mm / 2 / max(sin, 1e-6)
        s = pg.project_param(j.at, w.a, w.b)
        if j.at_end == "start":
            blocked.append((0.0, min(w.length, half), j.other))
        elif j.at_end == "end":
            blocked.append((max(0.0, w.length - half), w.length, j.other))
        else:
            blocked.append((max(0.0, s - half), min(w.length, s + half), j.other))
    return sorted(blocked)


def analyze_openings(
    ctx: FloorContext, options: AnalysisOptions
) -> tuple[list[OpeningGeometry], list[Issue]]:
    fid = ctx.floor.id
    level = ctx.floor.level
    issues: list[Issue] = []
    out: list[OpeningGeometry] = []
    by_wall: dict[str, list[tuple[float, float, str]]] = {}

    for o in ctx.floor.openings:
        ref = _ref_opening(o.id, fid)
        w = ctx.wall_by_id.get(o.wall_id)
        if w is None:
            issues.append(
                make_issue(
                    "opening.missing_wall",
                    [ref],
                    f"Opening {o.id} is on wall {o.wall_id}, which is not on this floor.",
                    suggestion="Attach the opening to an existing wall or remove it.",
                )
            )
            continue
        start, end = o.offset_mm, o.offset_mm + o.width_mm
        if end > w.length + LENGTH_EPS_MM:
            issues.append(
                make_issue(
                    "opening.beyond_wall",
                    [ref, _ref_wall(w.wall.id, fid)],
                    f"Opening {o.id} ends {round_length(end - w.length):g} mm past the end of "
                    f"wall {w.wall.id}.",
                    measurements=[mm("openingEnd", end), mm("wallLength", w.length)],
                    suggestion=f"Use an offset of at most {round_length(w.length - o.width_mm):g}"
                    " mm or a narrower opening.",
                )
            )
        if o.sill_height_mm + o.height_mm > w.height + LENGTH_EPS_MM:
            issues.append(
                make_issue(
                    "opening.taller_than_wall",
                    [ref, _ref_wall(w.wall.id, fid)],
                    f"Opening {o.id} reaches {o.sill_height_mm + o.height_mm:g} mm but wall "
                    f"{w.wall.id} is {w.height:g} mm high.",
                    measurements=[
                        mm("headHeight", o.sill_height_mm + o.height_mm),
                        mm("wallHeight", w.height),
                    ],
                )
            )
        by_wall.setdefault(w.wall.id, []).append((start, end, o.id))

        mid = w.at(min(w.length, (start + min(end, w.length)) / 2))
        reach = w.wall.thickness_mm / 2 + SIDE_PROBE_MM
        left = ctx.rooms_at(pg.add(mid, pg.scale(w.left, reach))) or [OUTSIDE]
        right = ctx.rooms_at(pg.add(mid, pg.scale(w.left, -reach))) or [OUTSIDE]
        connects = sorted(set(left) | set(right))
        ctx.opening_connects[o.id] = connects

        is_passable = o.kind in (OpeningKind.DOOR, OpeningKind.PASSAGE)
        if is_passable and level != 0 and OUTSIDE in connects:
            issues.append(
                make_issue(
                    "opening.door_to_void",
                    [ref],
                    f"{o.kind.value.capitalize()} {o.id} on level {level} leads outside the "
                    "building.",
                    location=point(mid),
                    suggestion="Add the balcony or terrace it opens onto, or make it a window.",
                )
            )
        if o.kind is OpeningKind.WINDOW and OUTSIDE not in connects and len(connects) >= 2:
            issues.append(
                make_issue(
                    "opening.window_on_interior_wall",
                    [ref],
                    f"Window {o.id} is between {connects[0]} and {connects[1]}.",
                    location=point(mid),
                )
            )
        if (
            o.door is not None
            and o.door.is_main_entrance
            and (level != 0 or OUTSIDE not in connects)
        ):
            issues.append(
                make_issue(
                    "opening.main_entrance_not_exterior",
                    [ref],
                    f"Main entrance {o.id} does not open to the outside on the ground floor.",
                    location=point(mid),
                )
            )
        out.append(
            OpeningGeometry(
                id=o.id,
                wall_id=o.wall_id,
                kind=o.kind,
                start_offset_mm=round_length(start),
                end_offset_mm=round_length(end),
                width_mm=o.width_mm,
                sill_height_mm=o.sill_height_mm,
                head_height_mm=round_length(o.sill_height_mm + o.height_mm),
                start=point(w.at(start)),
                end=point(w.at(min(end, w.length))),
                center=point(mid),
                connects=connects,
            )
        )

    for wall_id, spans in sorted(by_wall.items()):
        w = ctx.wall_by_id[wall_id]
        spans.sort()
        # Overlaps between openings.
        for i, (s1, e1, id1) in enumerate(spans):
            for s2, e2, id2 in spans[i + 1 :]:
                overlap = min(e1, e2) - max(s1, s2)
                if overlap > LENGTH_EPS_MM:
                    issues.append(
                        make_issue(
                            "opening.overlap",
                            [_ref_opening(id1, fid), _ref_opening(id2, fid)],
                            f"Openings {id1} and {id2} overlap by {round_length(overlap):g} mm "
                            f"in wall {wall_id}.",
                            measurements=[mm("overlap", overlap)],
                            location=point(w.at(max(s1, s2))),
                            suggestion="Move one opening along the wall.",
                        )
                    )
        # Openings cutting into joining walls.
        blocked = _blocked_intervals(ctx, w)
        for s, e, oid in spans:
            for bs, be, other in blocked:
                overlap = min(e, be) - max(s, bs)
                if overlap > LENGTH_EPS_MM:
                    issues.append(
                        make_issue(
                            "opening.at_junction",
                            [_ref_opening(oid, fid), _ref_wall(other, fid)],
                            f"Opening {oid} cuts {round_length(overlap):g} mm into wall {other}, "
                            f"which joins wall {wall_id}.",
                            measurements=[mm("overlap", overlap)],
                            location=point(w.at(max(s, bs))),
                            suggestion=(
                                f"Move the opening {math.ceil(overlap):g} mm away from the "
                                "junction."
                            ),
                        )
                    )
        # Short wall pieces left between obstacles.
        if options.min_wall_segment_mm > 0:
            issues.extend(_short_segments(w, spans, blocked, options.min_wall_segment_mm, fid))
    return out, issues


def _short_segments(
    w: WallShape,
    spans: Sequence[tuple[float, float, str]],
    blocked: Sequence[tuple[float, float, str]],
    minimum: float,
    fid: str,
) -> list[Issue]:
    """Gaps beside each opening, to the next opening, joining wall face or end.

    A pier is identified by the two things bounding it, so a pier between two
    openings is reported once, naming both."""
    issues: list[Issue] = []
    reported: set[tuple[str, str]] = set()
    for s, e, oid in spans:
        # Nearest obstacle on each side: (position, label, identity, opening id or None).
        before: tuple[float, str, str, str | None] = (0.0, "the wall start", "end:start", None)
        after: tuple[float, str, str, str | None] = (w.length, "the wall end", "end:end", None)
        for bs, be, other in blocked:
            if be <= s + LENGTH_EPS_MM and be > before[0]:
                before = (be, f"wall {other}", f"wall:{other}", None)
            if bs >= e - LENGTH_EPS_MM and bs < after[0]:
                after = (bs, f"wall {other}", f"wall:{other}", None)
        for s2, e2, other in spans:
            if other == oid:
                continue
            if e2 <= s + LENGTH_EPS_MM and e2 > before[0]:
                before = (e2, f"opening {other}", f"opening:{other}", other)
            if s2 >= e - LENGTH_EPS_MM and s2 < after[0]:
                after = (s2, f"opening {other}", f"opening:{other}", other)
        for gap, (_, label, ident, other_opening) in (
            (s - before[0], before),
            (after[0] - e, after),
        ):
            if not -LENGTH_EPS_MM < gap < minimum - LENGTH_EPS_MM:
                continue
            first, second = sorted((f"opening:{oid}", ident))
            if (first, second) in reported:
                continue
            reported.add((first, second))
            refs = [_ref_opening(oid, fid), _ref_wall(w.wall.id, fid)]
            if other_opening is not None:
                refs.append(_ref_opening(other_opening, fid))
            issues.append(
                make_issue(
                    "opening.short_wall_segment",
                    refs,
                    f"Only {round_length(max(gap, 0.0)):g} mm of wall is left between "
                    f"opening {oid} and {label}.",
                    measurements=[mm("segment", max(gap, 0.0)), mm("minimum", minimum)],
                    suggestion="Move the opening so the pier is at least "
                    f"{minimum:g} mm, or join the openings into one.",
                    key=f"{first}|{second}",
                )
            )
    return issues


# --------------------------------------------------------------------------
# Rooms
# --------------------------------------------------------------------------


def _merge(intervals: list[tuple[float, float]]) -> list[tuple[float, float]]:
    merged: list[tuple[float, float]] = []
    for lo, hi in sorted(intervals):
        if merged and lo <= merged[-1][1] + LENGTH_EPS_MM:
            merged[-1] = (merged[-1][0], max(merged[-1][1], hi))
        else:
            merged.append((lo, hi))
    return merged


def edge_cover(ctx: FloorContext, a: XY, b: XY) -> EdgeCover:
    """Which stretches of the segment a→b have a wall along them."""
    length = pg.distance(a, b)
    pieces: list[tuple[float, float, float]] = []
    for w in ctx.wall_candidates(LineString([a, b]), LENGTH_EPS_MM):
        contact = pg.segment_contact(a, b, w.a, w.b)
        if contact.kind != "overlap" or contact.overlap is None:
            continue
        lo = pg.project_param(contact.overlap[0], a, b)
        hi = pg.project_param(contact.overlap[1], a, b)
        lo, hi = max(0.0, min(lo, hi)), min(length, max(lo, hi))
        if hi - lo > LENGTH_EPS_MM:
            pieces.append((lo, hi, w.wall.thickness_mm))
    covered = _merge([(lo, hi) for lo, hi, _ in pieces])
    uncovered: list[tuple[float, float]] = []
    cursor = 0.0
    for lo, hi in covered:
        if lo - cursor > LENGTH_EPS_MM:
            uncovered.append((cursor, lo))
        cursor = max(cursor, hi)
    if length - cursor > LENGTH_EPS_MM:
        uncovered.append((cursor, length))
    thickness = 0.0
    if pieces:
        thickness = max(pieces, key=lambda p: (p[1] - p[0], p[2]))[2]
    return EdgeCover(a, b, length, thickness, covered, uncovered)


def _dimensions(geom: BaseGeometry, axis_deg: float) -> Dimensions:
    if geom.is_empty:
        return Dimensions(width_mm=0.0, length_mm=0.0, area_mm2=0.0, area_m2=0.0)
    rotated = shapely.affinity.rotate(geom, -axis_deg, origin=(0.0, 0.0))
    min_x, min_y, max_x, max_y = rotated.bounds
    along, across = max_x - min_x, max_y - min_y
    return Dimensions(
        width_mm=round_length(min(along, across)),
        length_mm=round_length(max(along, across)),
        area_mm2=round_area(geom.area),
        area_m2=area_m2(geom.area),
    )


def _offset_region(rs: RoomShape, covers: list[EdgeCover], sign: float) -> BaseGeometry:
    """Room outline moved by half the wall thickness per edge: inward
    (sign = +1, clear outline) or outward (sign = -1, external outline)."""
    distances = [sign * c.thickness / 2 for c in covers]
    if rs.simple and pg.is_ccw(rs.pts):
        exact = pg.offset_edges(rs.pts, distances)
        if exact is not None:
            return Polygon(exact)
    # Fallback for awkward shapes: strip-based, slightly rounded at reflex corners.
    strips = [
        LineString([c.a, c.b]).buffer(c.thickness / 2, cap_style="flat")
        for c in covers
        if c.thickness > 0
    ]
    if not strips:
        return rs.poly
    walls = shapely.union_all(strips)
    return rs.poly.difference(walls) if sign > 0 else rs.poly.union(walls)


def _is_rectangle(pts: list[XY]) -> bool:
    redundant = set(pg.collinear_vertices(pts))
    keep = [p for i, p in enumerate(pts) if i not in redundant]
    if len(keep) != 4:
        return False
    return all(abs(a - 90.0) < 0.01 for a in pg.interior_angles(keep))


@dataclass
class RoomResult:
    rooms: list[RoomGeometry]
    external: dict[str, BaseGeometry]
    open_links: list[tuple[str, str]]
    """Room pairs (or room/outside) joined by a boundary stretch without a wall."""
    issues: list[Issue]


def analyze_rooms(
    ctx: FloorContext,
    plot: BaseGeometry,
    buildable: BaseGeometry | None,
    options: AnalysisOptions,
) -> RoomResult:
    fid = ctx.floor.id
    issues: list[Issue] = []
    has_walls = bool(ctx.walls)
    external: dict[str, BaseGeometry] = {}
    open_links: set[tuple[str, str]] = set()
    rooms_out: list[RoomGeometry] = []

    covers_by_room = {
        rs.room.id: [edge_cover(ctx, a, b) for a, b in pg.edges(rs.pts)] for rs in ctx.rooms
    }
    ctx.edge_covers = covers_by_room
    kinds_by_opening = {o.id: o.kind for o in ctx.floor.openings}
    openings_by_room: dict[str, set[str]] = {}
    for oid, conn in ctx.opening_connects.items():
        for rid in conn:
            openings_by_room.setdefault(rid, set()).add(oid)

    # Pairwise relations first (overlap, adjacency).
    adjacency: dict[str, list[Adjacency]] = {r.room.id: [] for r in ctx.rooms}
    for rs in ctx.rooms:
        for other in ctx.room_candidates(rs.poly, LENGTH_EPS_MM):
            if other.room.id <= rs.room.id:
                continue
            inter = rs.poly.intersection(other.poly)
            if significant(inter):
                issues.append(
                    make_issue(
                        "room.overlap",
                        [_ref_room(rs.room.id, fid), _ref_room(other.room.id, fid)],
                        f"{rs.room.name} and {other.room.name} overlap by "
                        f"{area_m2(inter.area):g} m².",
                        measurements=[mm2("overlapArea", inter.area)],
                        location=point(representative(inter)),
                        suggestion="Move or resize one room so they only share an edge.",
                    )
                )
            shared, unwalled = _shared_lengths(rs, other, covers_by_room[rs.room.id])
            if shared < MIN_SHARED_EDGE_MM:
                continue
            kinds: set[ConnectionKind] = set()
            opening_ids = sorted(
                openings_by_room.get(rs.room.id, set()) & openings_by_room.get(other.room.id, set())
            )
            for oid in opening_ids:
                if kinds_by_opening[oid] is OpeningKind.DOOR:
                    kinds.add(ConnectionKind.DOOR)
                elif kinds_by_opening[oid] is OpeningKind.PASSAGE:
                    kinds.add(ConnectionKind.PASSAGE)
            if unwalled >= MIN_SHARED_EDGE_MM:
                kinds.add(ConnectionKind.OPEN)
                open_links.add((rs.room.id, other.room.id))
            if shared - unwalled >= MIN_SHARED_EDGE_MM:
                kinds.add(ConnectionKind.WALL)
            for a_id, b_id in ((rs.room.id, other.room.id), (other.room.id, rs.room.id)):
                adjacency[a_id].append(
                    Adjacency(
                        room_id=b_id,
                        shared_length_mm=round_length(shared),
                        connections=sorted(kinds, key=lambda k: k.value),
                        opening_ids=opening_ids,
                    )
                )

    for rs in ctx.rooms:
        room = rs.room
        ref = _ref_room(room.id, fid)
        if not rs.simple:
            crossing = pg.self_intersections(rs.pts)[0]
            issues.append(
                make_issue(
                    "room.self_intersecting",
                    [ref],
                    f"The boundary of {room.name} crosses itself (edges {crossing.edge_a} and "
                    f"{crossing.edge_b}).",
                    location=point(crossing.point),
                    suggestion="Check the order of the room's corners.",
                )
            )
        covers = covers_by_room[room.id]
        clear = _offset_region(rs, covers, +1.0)
        ext = _offset_region(rs, covers, -1.0)
        external[room.id] = ext
        longest = max(pg.edges(rs.pts), key=lambda e: pg.distance(*e))
        axis = math.degrees(
            math.atan2(longest[1][1] - longest[0][1], longest[1][0] - longest[0][0])
        )
        clear_dims = _dimensions(clear, axis)
        total = sum(c.length for c in covers)
        covered = sum(hi - lo for c in covers for lo, hi in c.covered)

        if rs.simple and clear_dims.area_mm2 <= 0:
            issues.append(
                make_issue(
                    "room.no_clear_space",
                    [ref],
                    f"The walls around {room.name} leave no clear floor area.",
                    suggestion="Enlarge the room or use thinner walls.",
                )
            )

        within_plot = not significant(rs.poly.difference(plot))
        if not within_plot:
            outside = rs.poly.difference(plot)
            issues.append(
                make_issue(
                    "room.outside_plot",
                    [ref],
                    f"{room.name} extends up to "
                    f"{round_length(max_outside_distance(outside, plot)):g} mm outside the plot.",
                    measurements=[
                        mm("maxDistanceOutside", max_outside_distance(outside, plot)),
                        mm2("areaOutside", outside.area),
                    ],
                    location=point(representative(outside)),
                    suggestion="Move the room inside the plot.",
                )
            )
        within_buildable = True
        if buildable is not None and within_plot:
            outside_b = rs.poly.difference(buildable)
            if significant(outside_b):
                within_buildable = False
                depth = max_outside_distance(outside_b, buildable)
                severity: Severity | None = None
                note = ""
                if room.type in SETBACK_FRIENDLY_TYPES:
                    severity = Severity.INFO
                    note = " Open spaces like this are often allowed in setbacks; check locally."
                elif room.type is RoomType.BALCONY:
                    severity = Severity.WARNING
                    note = " Some authorities allow limited balcony projections; check locally."
                issues.append(
                    make_issue(
                        "room.outside_buildable",
                        [ref],
                        f"{room.name} reaches {round_length(depth):g} mm into a setback "
                        f"({area_m2(outside_b.area):g} m²).{note}",
                        measurements=[mm("depthIntoSetback", depth), mm2("area", outside_b.area)],
                        location=point(representative(outside_b)),
                        severity=severity,
                        suggestion=f"Move the room inward by {math.ceil(depth):g} mm or reduce it.",
                    )
                )

        issues.extend(_room_rules(room, clear_dims, options, fid))

        if has_walls and rs.simple:
            issues.extend(_unwalled_sides(ctx, rs, covers, open_links))

        rooms_out.append(
            RoomGeometry(
                id=room.id,
                name=room.name,
                type=room.type,
                simple=rs.simple,
                rectangular=rs.simple and _is_rectangle(rs.pts),
                open_space=rs.open_space,
                axis_deg=round_angle(axis),
                perimeter_mm=round_length(total),
                centreline=_dimensions(rs.poly, axis),
                clear=clear_dims,
                external=_dimensions(ext, axis),
                clear_boundary=[point(c) for c in _exterior_coords(clear)],
                wall_coverage_ratio=round_ratio(covered / total) if total else 0.0,
                within_plot=within_plot,
                within_buildable=within_buildable,
                adjacent=sorted(adjacency[room.id], key=lambda a: a.room_id),
            )
        )

    # Rooms with no way in: enclosed, walled all round, no door/passage.
    if has_walls:
        linked = {rid for link in open_links for rid in link}
        for rs in ctx.rooms:
            if rs.open_space or not rs.simple:
                continue
            rid = rs.room.id
            passable = any(
                kinds_by_opening[oid] in (OpeningKind.DOOR, OpeningKind.PASSAGE)
                for oid in openings_by_room.get(rid, ())
            )
            open_side = rid in linked
            if not passable and not open_side:
                issues.append(
                    make_issue(
                        "room.no_access",
                        [_ref_room(rid, fid)],
                        f"{rs.room.name} has no door, passage or open side.",
                        location=point(representative(rs.poly)),
                        suggestion="Add a door to a neighbouring room or corridor.",
                    )
                )
    return RoomResult(rooms_out, external, sorted(open_links), issues)


def _overlap_params(a1: XY, a2: XY, b1: XY, b2: XY) -> tuple[float, float] | None:
    """Stretch of segment a (as distances from a1) that runs along segment b."""
    contact = pg.segment_contact(a1, a2, b1, b2)
    if contact.kind != "overlap" or contact.overlap is None:
        return None
    lo = pg.project_param(contact.overlap[0], a1, a2)
    hi = pg.project_param(contact.overlap[1], a1, a2)
    return (min(lo, hi), max(lo, hi))


def _shared_lengths(a: RoomShape, b: RoomShape, covers: list[EdgeCover]) -> tuple[float, float]:
    """(shared boundary length, part of it without a wall) — exact, edge by edge."""
    shared = unwalled = 0.0
    for k, (a1, a2) in enumerate(pg.edges(a.pts)):
        for b1, b2 in pg.edges(b.pts):
            span = _overlap_params(a1, a2, b1, b2)
            if span is None:
                continue
            lo, hi = span
            shared += hi - lo
            for ulo, uhi in covers[k].uncovered:
                unwalled += max(0.0, min(hi, uhi) - max(lo, ulo))
    return shared, unwalled


def _exterior_coords(geom: BaseGeometry) -> list[XY]:
    parts = polygons_of(geom)
    if not parts:
        return []
    return [(p.x, p.y) for p in ring_points(parts[0])]


def _room_rules(room: Room, dims: Dimensions, options: AnalysisOptions, fid: str) -> list[Issue]:
    issues: list[Issue] = []
    for index, rule in enumerate(options.room_rules):
        if rule.room_types and room.type not in rule.room_types:
            continue
        category = (
            IssueCategory.REGULATION
            if rule.source is RuleSource.REGULATION
            else IssueCategory.USER_REQUIREMENT
        )
        cite = f" ({rule.reference})" if rule.reference else ""
        checks: list[tuple[str, float | None, float, str]] = [
            ("clear width", rule.min_clear_width_mm, dims.width_mm, "mm"),
            ("clear length", rule.min_clear_length_mm, dims.length_mm, "mm"),
            (
                "clear area",
                rule.min_clear_area_m2,
                dims.area_m2,
                "m²",
            ),
        ]
        for label, minimum, actual, unit in checks:
            if minimum is None or actual >= minimum - (1e-4 if unit == "m²" else LENGTH_EPS_MM):
                continue
            issues.append(
                make_issue(
                    "room.min_dimension",
                    [_ref_room(room.id, fid)],
                    f"{room.name}: {label} {actual:g} {unit} is below the minimum "
                    f"{minimum:g} {unit}{cite}.",
                    measurements=[
                        mm(f"actual {label}", actual)
                        if unit == "mm"
                        else _m2(f"actual {label}", actual),
                        mm(f"minimum {label}", minimum)
                        if unit == "mm"
                        else _m2(f"minimum {label}", minimum),
                    ],
                    category=category,
                    suggestion=f"Enlarge the room to at least {minimum:g} {unit} {label}.",
                    key=f"{index}:{label}",
                )
            )
    return issues


def _m2(name: str, value: float) -> Measurement:
    return Measurement(name=name, value=round(value, 4) + 0.0, unit="m2")


def _unwalled_sides(
    ctx: FloorContext,
    rs: RoomShape,
    covers: list[EdgeCover],
    open_links: set[tuple[str, str]],
) -> list[Issue]:
    """Report boundary stretches with no wall; record open links."""
    fid = ctx.floor.id
    issues: list[Issue] = []
    exterior_length = 0.0
    location: XY | None = None
    for c in covers:
        d = pg.unit(pg.sub(c.b, c.a))
        outward = pg.right_normal(d)
        for lo, hi in c.uncovered:
            mid = pg.add(c.a, pg.scale(d, (lo + hi) / 2))
            beyond = ctx.rooms_at(pg.add(mid, pg.scale(outward, SIDE_PROBE_MM)))
            beyond = [b for b in beyond if b != rs.room.id]
            if beyond:
                continue  # open plan onto another room; recorded with adjacency
            open_links.add((rs.room.id, OUTSIDE))
            exterior_length += hi - lo
            location = location or mid
    if exterior_length > MIN_SHARED_EDGE_MM and not rs.open_space:
        issues.append(
            make_issue(
                "room.edge_without_wall",
                [_ref_room(rs.room.id, fid)],
                f"{round_length(exterior_length):g} mm of the outside of {rs.room.name} has "
                "no wall.",
                measurements=[mm("unwalledLength", exterior_length)],
                location=point(location) if location else None,
                suggestion="Add exterior walls along the room's open sides.",
            )
        )
    return issues

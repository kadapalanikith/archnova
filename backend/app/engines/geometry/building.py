# Shapely's type stubs (types-shapely) leave some parameters unannotated, so
# strict mode reports every buffer()/difference() call as partially unknown.
# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false
# pyright: reportUnknownArgumentType=false
"""Building-level geometry: floors, stairs, circulation, limits and the brief.

Structural checks here are *continuity observations* only (is there a floor
or wall beneath?). They never replace an engineer's analysis.
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass

import shapely
from shapely import Polygon
from shapely.geometry.base import BaseGeometry

from app.engines.geometry import polygon as pg
from app.engines.geometry.floorplan import OUTSIDE, FloorContext, RoomResult
from app.engines.geometry.issues import (
    ElementKind,
    ElementRef,
    Issue,
    IssueCategory,
    Severity,
    count,
    make_issue,
    mm,
    mm2,
    ratio,
)
from app.engines.geometry.models import BuildingMetrics, CirculationSummary, StairGeometry
from app.engines.geometry.shapes import point, representative, significant, xys
from app.engines.geometry.tolerance import (
    LENGTH_EPS_MM,
    round_area,
    round_length,
    round_ratio,
)
from app.schemas.design.models import (
    ConstraintSource,
    DesignDocument,
    OpeningKind,
    RoofType,
    RoomType,
    Staircase,
    StairType,
)
from app.schemas.requirements import BuildingRequirements, DiningArrangement, StaircaseKind

# Rooms a stair may sit in or arrive into without comment.
STAIR_FRIENDLY_TYPES = frozenset(
    {RoomType.STAIRCASE, RoomType.CORRIDOR, RoomType.FOYER, RoomType.LIVING, RoomType.DINING}
)
ENCLOSED_EXCLUDED = frozenset(
    {RoomType.BALCONY, RoomType.TERRACE, RoomType.GARDEN, RoomType.PARKING}
)
BEDROOM_TYPES = frozenset(
    {
        RoomType.MASTER_BEDROOM,
        RoomType.BEDROOM,
        RoomType.GUEST_BEDROOM,
        RoomType.CHILDREN_BEDROOM,
    }
)

METRIC_DEFINITIONS = (
    "Enclosed area: rooms other than balconies, terraces, gardens and parking, measured "
    "to the outer faces of their walls. Ground coverage: the area covered by the enclosed "
    "parts of any floor at or above ground. Floor area ratio: the sum of the enclosed areas "
    "of floors at or above ground, divided by the plot area. Height: plinth plus floor "
    "heights at or above ground plus the parapet of a flat roof (eaves for sloped roofs). "
    "Local definitions vary; these are ArchNova's."
)


@dataclass
class FloorData:
    ctx: FloorContext
    rooms: RoomResult
    gross: BaseGeometry
    enclosed: BaseGeometry


def floor_footprints(ctx: FloorContext, rooms: RoomResult) -> tuple[BaseGeometry, BaseGeometry]:
    parts: list[BaseGeometry] = [rooms.external[r.room.id] for r in ctx.rooms]
    parts += [w.footprint for w in ctx.walls]
    gross = shapely.union_all(parts) if parts else Polygon()
    enclosed_parts = [
        rooms.external[r.room.id] for r in ctx.rooms if r.room.type not in ENCLOSED_EXCLUDED
    ]
    enclosed = shapely.union_all(enclosed_parts) if enclosed_parts else Polygon()
    return gross, enclosed


def _stair_ref(stair_id: str, floor_id: str) -> ElementRef:
    return ElementRef(kind=ElementKind.STAIRCASE, id=stair_id, floor_id=floor_id)


def _frame_dims(pts: list[tuple[float, float]]) -> tuple[float, float]:
    """(long, short) sides of the footprint in the frame of its longest edge."""
    a, b = max(pg.edges(pts), key=lambda e: pg.distance(*e))
    angle = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
    rotated = pg.rotate(pts, -angle)
    min_x, min_y, max_x, max_y = pg.bounding_box(rotated)
    w, h = max_x - min_x, max_y - min_y
    return max(w, h), min(w, h)


def _stair_fit(
    stair: Staircase, treads: int, long_side: float, short_side: float
) -> tuple[bool, bool]:
    """(fits, exact). Exact only for straight flights."""
    width, going = stair.width_mm, stair.tread_depth_mm
    eps = LENGTH_EPS_MM
    if stair.type is StairType.STRAIGHT:
        return width <= short_side + eps and treads * going <= long_side + eps, True
    if stair.type is StairType.L_SHAPED:
        ok = (
            width <= short_side + eps
            and treads * going <= (long_side - width) + (short_side - width) + eps
        )
        return ok, False
    if stair.type is StairType.U_SHAPED:
        per_flight = math.ceil(treads / 2) * going + width
        ok = (2 * width <= short_side + eps and per_flight <= long_side + eps) or (
            2 * width <= long_side + eps and per_flight <= short_side + eps
        )
        return ok, False
    return 2 * width <= short_side + eps, False  # spiral: diameter ≈ two stair widths


def analyze_stairs(
    design: DesignDocument, floors: dict[int, FloorData]
) -> tuple[
    dict[str, list[StairGeometry]], list[Issue], list[tuple[int, int, list[str], list[str]]]
]:
    """Per-floor stair geometry, issues, and stair links
    (from level, to level, rooms at the bottom, rooms at the top)."""
    building = design.building
    levels = {f.level for f in building.floors}
    issues: list[Issue] = []
    out: dict[str, list[StairGeometry]] = {}
    links: list[tuple[int, int, list[str], list[str]]] = []

    for floor in building.floors:
        data = floors[floor.level]
        result: list[StairGeometry] = []
        for stair in floor.staircases:
            ref = _stair_ref(stair.id, floor.id)
            pts = xys(stair.boundary)
            footprint = Polygon(pts)
            if not footprint.is_valid:
                footprint = shapely.make_valid(footprint)
            here = _rooms_over(data.ctx, footprint)
            rise = risers = treads = None
            actual = going_total = None
            fits: bool | None = None
            arrival: list[str] = []
            if stair.to_level not in levels or stair.to_level == floor.level:
                issues.append(
                    make_issue(
                        "stair.target_missing",
                        [ref],
                        f"Staircase {stair.id} on level {floor.level} leads to level "
                        f"{stair.to_level}, which is not another floor.",
                        suggestion="Point the stair at an existing floor or remove it.",
                    )
                )
            else:
                lo, hi = sorted((floor.level, stair.to_level))
                if hi - lo > 1:
                    issues.append(
                        make_issue(
                            "stair.skips_level",
                            [ref],
                            f"Staircase {stair.id} connects levels {lo} and {hi}, skipping "
                            f"{hi - lo - 1} floor(s).",
                            suggestion="Stop the stair at each floor it passes.",
                        )
                    )
                rise = abs(
                    building.floor_elevation_mm(stair.to_level)
                    - building.floor_elevation_mm(floor.level)
                )
                exact = rise / stair.riser_height_mm
                risers = max(1, round(exact))
                actual = rise / risers
                treads = risers - 1
                going_total = treads * stair.tread_depth_mm
                if abs(actual - stair.riser_height_mm) > 1.0:
                    issues.append(
                        make_issue(
                            "stair.riser_mismatch",
                            [ref],
                            f"A rise of {rise:g} mm is {exact:.2f} risers of "
                            f"{stair.riser_height_mm:g} mm, not a whole number.",
                            measurements=[
                                mm("rise", rise),
                                mm("riserHeight", stair.riser_height_mm),
                                mm("evenRiser", actual),
                                count("risers", risers),
                            ],
                            suggestion=f"Use {risers} risers of {actual:.1f} mm.",
                        )
                    )
                long_side, short_side = _frame_dims(pts)
                fits, exact_fit = _stair_fit(stair, treads, long_side, short_side)
                if not fits:
                    issues.append(
                        make_issue(
                            "stair.does_not_fit",
                            [ref],
                            f"A {stair.type.value.replace('_', '-')} stair {stair.width_mm:g} mm "
                            f"wide with {treads} treads of {stair.tread_depth_mm:g} mm "
                            f"({going_total:g} mm of going) does not fit its "
                            f"{round_length(long_side):g} x {round_length(short_side):g} mm "
                            "footprint" + ("." if exact_fit else " (approximate check)."),
                            measurements=[
                                mm("footprintLong", long_side),
                                mm("footprintShort", short_side),
                                mm("totalGoing", going_total),
                                mm("stairWidth", stair.width_mm),
                                count("treads", treads),
                            ],
                            severity=None if exact_fit else Severity.WARNING,
                            suggestion="Enlarge the footprint, or use a different stair type.",
                        )
                    )
                target = floors[stair.to_level]
                arrival = _rooms_over(target.ctx, footprint)
                blocked = [
                    rid
                    for rid in arrival
                    if target.ctx.room_by_id[rid].room.type not in STAIR_FRIENDLY_TYPES
                ]
                for rid in blocked:
                    issues.append(
                        make_issue(
                            "stair.arrival_blocked",
                            [
                                ref,
                                ElementRef(
                                    kind=ElementKind.ROOM, id=rid, floor_id=target.ctx.floor.id
                                ),
                            ],
                            f"Staircase {stair.id} rises into "
                            f"{target.ctx.room_by_id[rid].room.name} on level {stair.to_level}.",
                            suggestion="Add a staircase or landing room above the stair.",
                        )
                    )
                links.append((floor.level, stair.to_level, here, arrival))
            for rid in here:
                if data.ctx.room_by_id[rid].room.type not in STAIR_FRIENDLY_TYPES:
                    issues.append(
                        make_issue(
                            "stair.overlaps_room",
                            [ref, ElementRef(kind=ElementKind.ROOM, id=rid, floor_id=floor.id)],
                            f"Staircase {stair.id} overlaps {data.ctx.room_by_id[rid].room.name}.",
                            suggestion="Put the stair in a staircase room, hall or corridor.",
                        )
                    )
            result.append(
                StairGeometry(
                    id=stair.id,
                    type=stair.type,
                    from_level=floor.level,
                    to_level=stair.to_level,
                    rise_mm=round_length(rise) if rise is not None else None,
                    risers=risers,
                    actual_riser_mm=round(actual, 2) if actual is not None else None,
                    treads=treads,
                    total_going_mm=round_length(going_total) if going_total is not None else None,
                    footprint_area_mm2=round_area(footprint.area),
                    fits=fits,
                    arrival_room_ids=arrival,
                )
            )
        out[floor.id] = result
    return out, issues, links


def _rooms_over(ctx: FloorContext, geom: BaseGeometry) -> list[str]:
    return sorted(
        r.room.id for r in ctx.room_candidates(geom) if significant(r.poly.intersection(geom))
    )


def vertical_issues(
    design: DesignDocument,
    floors: dict[int, FloorData],
    links: list[tuple[int, int, list[str], list[str]]],
) -> list[Issue]:
    issues: list[Issue] = []
    building = design.building
    with_rooms = sorted(level for level, d in floors.items() if d.ctx.rooms)
    any_rooms = bool(with_rooms)

    for floor in building.floors:
        data = floors[floor.level]
        fref = ElementRef(kind=ElementKind.FLOOR, id=floor.id)
        if any_rooms and not data.ctx.rooms:
            issues.append(make_issue("floor.empty", [fref], f"{floor.name} has no rooms yet."))
        # Overhangs: parts of this floor not above the floor below.
        below = floors.get(floor.level - 1)
        if floor.level >= 1 and below is not None and data.ctx.rooms and below.ctx.rooms:
            overhang = data.gross.difference(below.gross.buffer(LENGTH_EPS_MM))
            if significant(overhang):
                enclosed_overhang = overhang.intersection(data.enclosed)
                only_open = not significant(enclosed_overhang)
                issues.append(
                    make_issue(
                        "structure.overhang",
                        [fref],
                        f"{round_area(overhang.area) / 1e6:g} m² of {floor.name} is not above "
                        f"the floor below"
                        + (" (balconies or terraces only)." if only_open else "."),
                        measurements=[mm2("overhangArea", overhang.area)],
                        location=point(representative(overhang)),
                        severity=Severity.INFO if only_open else None,
                        suggestion="Confirm the cantilever or support with a structural engineer.",
                    )
                )
        # Load-bearing walls need something beneath them.
        if below is not None and below.ctx.walls:
            support = shapely.union_all([w.footprint for w in below.ctx.walls]).buffer(
                LENGTH_EPS_MM
            )
            for w in data.ctx.walls:
                if not w.wall.load_bearing:
                    continue
                loose = w.line.difference(support)
                if loose.length > 2 * LENGTH_EPS_MM:
                    issues.append(
                        make_issue(
                            "structure.unsupported_load_bearing_wall",
                            [ElementRef(kind=ElementKind.WALL, id=w.wall.id, floor_id=floor.id)],
                            f"{round_length(loose.length):g} mm of load-bearing wall {w.wall.id} "
                            f"has no wall beneath it on level {floor.level - 1}.",
                            measurements=[
                                mm("unsupportedLength", loose.length),
                                mm("wallLength", w.length),
                            ],
                            location=point(representative(loose)),
                            suggestion="Align it over a wall below, or have a beam designed by a "
                            "structural engineer.",
                        )
                    )

    # Vertical circulation: every floor with rooms reachable from level 0 by stairs.
    if len(with_rooms) > 1:
        if not links:
            issues.append(
                make_issue(
                    "floor.no_stairs",
                    [ElementRef(kind=ElementKind.BUILDING, id="building")],
                    f"{len(with_rooms)} floors have rooms but there are no staircases.",
                    measurements=[count("floorsWithRooms", len(with_rooms))],
                    suggestion="Add a staircase (an external stair also needs to be drawn).",
                )
            )
        else:
            graph: dict[int, set[int]] = {lv: set() for lv in floors}
            for lo, hi, _, _ in links:
                graph[lo].add(hi)
                graph[hi].add(lo)
            seen = _reach(graph, 0)
            for level in with_rooms:
                if level not in seen:
                    f = floors[level].ctx.floor
                    issues.append(
                        make_issue(
                            "floor.unreachable",
                            [ElementRef(kind=ElementKind.FLOOR, id=f.id)],
                            f"No staircase connects {f.name} to the ground floor.",
                            suggestion="Add a staircase that reaches this floor.",
                        )
                    )
    return issues


def _reach[T](graph: dict[T, set[T]], start: T) -> set[T]:
    seen: set[T] = {start} if start in graph else set()
    queue: deque[T] = deque(seen)
    while queue:
        node = queue.popleft()
        for nxt in sorted(graph[node], key=str):
            if nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)
    return seen


def circulation(
    floors: dict[int, FloorData],
    links: list[tuple[int, int, list[str], list[str]]],
) -> tuple[CirculationSummary, list[Issue]]:
    """Which rooms can be walked to from an entrance (doors, passages, open
    sides, stairs). Windows do not count."""
    graph: dict[str, set[str]] = {OUTSIDE: set()}
    no_access: set[str] = set()
    all_rooms: list[tuple[str, str]] = []
    for level, data in sorted(floors.items()):
        ctx = data.ctx
        for r in ctx.rooms:
            graph.setdefault(r.room.id, set())
            all_rooms.append((r.room.id, ctx.floor.id))
        kinds = {o.id: o.kind for o in ctx.floor.openings}
        for oid, conn in ctx.opening_connects.items():
            if kinds[oid] is OpeningKind.WINDOW:
                continue
            nodes = [c for c in conn if c != OUTSIDE or level == 0]
            for a in nodes:
                for b in nodes:
                    if a != b:
                        graph[a].add(b)
        for a, b in data.rooms.open_links:
            if b == OUTSIDE and level != 0:
                continue
            graph[a].add(b)
            graph[b].add(a)
        no_access.update(
            i.elements[0].id for i in data.rooms.issues if i.rule_id == "room.no_access"
        )
    for _, _, bottom, top in links:
        for a in bottom:
            for b in top:
                graph[a].add(b)
                graph[b].add(a)
    if not all_rooms:
        return CirculationSummary(checked=False, reachable_room_ids=[], unreachable_room_ids=[]), []

    issues: list[Issue] = []
    reachable = _reach(graph, OUTSIDE) - {OUTSIDE}
    unreachable = sorted(rid for rid, _ in all_rooms if rid not in reachable)
    ground = floors.get(0)
    if not graph[OUTSIDE] and ground is not None and ground.ctx.rooms:
        issues.append(
            make_issue(
                "circulation.no_entrance",
                [ElementRef(kind=ElementKind.FLOOR, id=ground.ctx.floor.id)],
                "No door, passage or open side leads into the ground floor from outside.",
                suggestion="Add an entrance door in an exterior wall.",
            )
        )
    else:
        floor_of = dict(all_rooms)
        for rid in unreachable:
            if rid in no_access:
                continue
            issues.append(
                make_issue(
                    "circulation.unreachable",
                    [ElementRef(kind=ElementKind.ROOM, id=rid, floor_id=floor_of[rid])],
                    f"Room {rid} cannot be reached from an entrance.",
                    suggestion="Add a door or passage that links it to the rest of the house.",
                )
            )
    return (
        CirculationSummary(
            checked=True,
            reachable_room_ids=sorted(reachable),
            unreachable_room_ids=unreachable,
        ),
        issues,
    )


def metrics(
    design: DesignDocument, floors: dict[int, FloorData], plot_area: float
) -> tuple[BuildingMetrics, list[Issue]]:
    building = design.building
    constraints = design.constraints
    above = [f for f in building.floors if f.level >= 0]
    basements = [f for f in building.floors if f.level < 0]
    height = building.plinth_height_mm + sum(f.height_mm for f in above)
    if building.roof.type is RoofType.FLAT:
        height += building.roof.parapet_height_mm
    covered_parts = [
        floors[f.level].enclosed for f in above if not floors[f.level].enclosed.is_empty
    ]
    coverage = shapely.union_all(covered_parts).area if covered_parts else 0.0
    total = sum(floors[f.level].enclosed.area for f in above)
    coverage_ratio = coverage / plot_area if plot_area else None
    far = total / plot_area if plot_area else None

    category = (
        IssueCategory.REGULATION
        if constraints.source is ConstraintSource.REGULATION
        else IssueCategory.USER_REQUIREMENT
    )
    whose = (
        "the regulation limit you entered (not verified by ArchNova)"
        if category is IssueCategory.REGULATION
        else "your limit"
    )
    bref = [ElementRef(kind=ElementKind.BUILDING, id="building")]
    issues: list[Issue] = []
    if constraints.max_floors is not None and len(above) > constraints.max_floors:
        issues.append(
            make_issue(
                "limit.max_floors",
                bref,
                f"{len(above)} floors at or above ground; {whose} is {constraints.max_floors}.",
                measurements=[count("floors", len(above)), count("limit", constraints.max_floors)],
                category=category,
                suggestion="Remove a floor or revisit the limit.",
            )
        )
    if constraints.max_height_mm is not None and height > constraints.max_height_mm + LENGTH_EPS_MM:
        issues.append(
            make_issue(
                "limit.max_height",
                bref,
                f"The building is {height:g} mm high; {whose} is {constraints.max_height_mm:g} mm.",
                measurements=[mm("height", height), mm("limit", constraints.max_height_mm)],
                category=category,
                suggestion="Lower the floor heights, plinth or parapet, or remove a floor.",
            )
        )
    if (
        constraints.max_ground_coverage_ratio is not None
        and coverage_ratio is not None
        and coverage_ratio > constraints.max_ground_coverage_ratio + 1e-6
    ):
        issues.append(
            make_issue(
                "limit.ground_coverage",
                bref,
                f"Ground coverage is {coverage_ratio:.1%}; {whose} is "
                f"{constraints.max_ground_coverage_ratio:.1%}.",
                measurements=[
                    ratio("coverage", coverage_ratio),
                    ratio("limit", constraints.max_ground_coverage_ratio),
                    mm2("coveredArea", coverage),
                ],
                category=category,
                suggestion="Reduce the footprint.",
            )
        )
    if (
        constraints.max_floor_area_ratio is not None
        and far is not None
        and far > constraints.max_floor_area_ratio + 1e-6
    ):
        issues.append(
            make_issue(
                "limit.floor_area_ratio",
                bref,
                f"Floor area ratio is {far:.2f}; {whose} is {constraints.max_floor_area_ratio:g}.",
                measurements=[
                    ratio("floorAreaRatio", far),
                    ratio("limit", constraints.max_floor_area_ratio),
                    mm2("totalFloorArea", total),
                ],
                category=category,
                suggestion="Reduce the enclosed floor area.",
            )
        )
    return (
        BuildingMetrics(
            floors_at_or_above_ground=len(above),
            basements=len(basements),
            height_mm=round_length(height),
            ground_coverage_mm2=round_area(coverage),
            ground_coverage_ratio=round_ratio(coverage_ratio)
            if coverage_ratio is not None
            else None,
            total_floor_area_mm2=round_area(total),
            floor_area_ratio=round_ratio(far) if far is not None else None,
            definitions=METRIC_DEFINITIONS,
        ),
        issues,
    )


def programme_issues(design: DesignDocument, brief: BuildingRequirements) -> list[Issue]:
    """Compare room counts with the project's brief (only once rooms exist)."""
    types = [r.type for f in design.building.floors for r in f.rooms]
    if not types:
        return []
    have = {t: types.count(t) for t in RoomType}
    extras = {a.type: a.count for a in brief.additional_rooms}
    wanted: list[tuple[str, int, int]] = [
        (
            "bedrooms",
            brief.bedrooms
            + extras.get(RoomType.GUEST_BEDROOM, 0)
            + extras.get(RoomType.CHILDREN_BEDROOM, 0),
            sum(have[t] for t in BEDROOM_TYPES),
        ),
        (
            "bathrooms and toilets",
            brief.bathrooms + extras.get(RoomType.TOILET, 0),
            have[RoomType.BATHROOM] + have[RoomType.TOILET],
        ),
        ("kitchens", brief.kitchen.count, have[RoomType.KITCHEN]),
        ("living rooms", brief.living_rooms, have[RoomType.LIVING]),
        ("balconies", brief.balconies, have[RoomType.BALCONY]),
    ]
    if brief.dining is DiningArrangement.SEPARATE:
        wanted.append(("dining rooms", 1, have[RoomType.DINING]))
    if brief.parking.cars or brief.parking.two_wheelers:
        wanted.append(("parking areas", 1, have[RoomType.PARKING]))
    for room_type in (
        RoomType.POOJA,
        RoomType.STUDY,
        RoomType.UTILITY,
        RoomType.STORE,
        RoomType.FOYER,
    ):
        if room_type in extras:
            wanted.append(
                (room_type.value.replace("_", " ") + " rooms", extras[room_type], have[room_type])
            )
    floors_with_rooms = sum(1 for f in design.building.floors if f.rooms)
    if brief.staircase is StaircaseKind.INTERNAL and floors_with_rooms > 1:
        stairs = sum(len(f.staircases) for f in design.building.floors)
        wanted.append(("internal staircases", 1, stairs))
    issues: list[Issue] = []
    for label, requested, found in wanted:
        if found < requested:
            issues.append(
                make_issue(
                    "programme.room_count",
                    [ElementRef(kind=ElementKind.BUILDING, id="building")],
                    f"The brief asks for {requested} {label}; the design has {found}.",
                    measurements=[count("requested", requested), count("found", found)],
                    key=label,
                )
            )
    return issues


def furniture_issues(ctx: FloorContext) -> list[Issue]:
    issues: list[Issue] = []
    for item in ctx.floor.furniture:
        if item.room_id is None or item.room_id not in ctx.room_by_id:
            continue
        w, d = item.width_mm / 2, item.depth_mm / 2
        corners = pg.rotate([(-w, -d), (w, -d), (w, d), (-w, d)], item.rotation_deg)
        rect = Polygon(pg.translate(corners, item.center.x, item.center.y))
        outside = rect.difference(ctx.room_by_id[item.room_id].poly)
        if significant(outside):
            issues.append(
                make_issue(
                    "furniture.outside_room",
                    [ElementRef(kind=ElementKind.FURNITURE, id=item.id, floor_id=ctx.floor.id)],
                    f"{item.label or item.catalog_id} extends outside room {item.room_id}.",
                    measurements=[mm2("areaOutside", outside.area)],
                    location=point(representative(outside)),
                )
            )
    return issues

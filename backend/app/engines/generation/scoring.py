"""Candidate evaluation: relationship rules, hard constraints and soft scores.

A candidate is a design document whose rooms use the programme's room ids
(the generator in M3 produces these). It is analysed by the Phase 4 geometry
engine, then every programme item and relationship rule becomes a *check*:

* a check whose priority is ``mandatory`` is a hard constraint: met or not;
* ``strong`` and ``optional`` checks have a satisfaction in [0, 1] and feed
  a criterion score, weighted by priority.

Ranking is lexicographic (ADR-029): candidates with no hard violation come
first, then fewer violations, then the higher preference score, then the id.
No preference score can make up for a hard violation. Pure and deterministic.
"""

from __future__ import annotations

import hashlib
import math
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from typing import Self

from pydantic import Field, field_validator, model_validator
from shapely import make_valid
from shapely.geometry import LineString, Point, Polygon

from app.engines.generation.layout.measure import stated_width
from app.engines.generation.layout.minimums import functional_size
from app.engines.generation.preferences import DaylightNeed, Priority, Relation
from app.engines.generation.programme import (
    BEDROOM_TYPES,
    Programme,
    ProgrammeRoom,
    SizeKind,
    Source,
)
from app.engines.geometry import analyze_design
from app.engines.geometry.issues import EngineModel, Severity
from app.engines.geometry.models import (
    ConnectionKind,
    DesignAnalysis,
    OpeningGeometry,
    RoomGeometry,
)
from app.engines.geometry.tolerance import SIDE_PROBE_MM
from app.schemas.design.models import DesignDocument, OpeningKind, RoomType

MAX_CANDIDATES = 10
AREA_TOL_M2 = 0.01
LENGTH_TOL_MM = 1.0
PASSABLE = frozenset({ConnectionKind.DOOR, ConnectionKind.PASSAGE, ConnectionKind.OPEN})


class Criterion(StrEnum):
    PROGRAMME = "programme"
    GEOMETRY = "geometry"
    SIZES = "sizes"
    PLACEMENT = "placement"
    RELATIONSHIPS = "relationships"
    CIRCULATION = "circulation"
    PRIVACY = "privacy"
    DAYLIGHT = "daylight"
    ACCESSIBILITY = "accessibility"
    CONSTRUCTION = "construction"
    UTILISATION = "utilisation"


class RuleSpec(EngineModel):
    id: str
    title: str
    description: str
    criterion: Criterion
    default_priority: Priority | None = Field(
        description="ArchNova default for its own rules; null when the priority comes "
        "from the programme item being checked."
    )


def _rule(
    rule_id: str,
    criterion: Criterion,
    title: str,
    description: str,
    default: Priority | None = None,
) -> RuleSpec:
    return RuleSpec(
        id=rule_id,
        title=title,
        description=description,
        criterion=criterion,
        default_priority=default,
    )


# Stable ids: renaming one is a breaking change (tests pin them).
SCORING_RULES: dict[str, RuleSpec] = {
    r.id: r
    for r in [
        _rule(
            "programme.room_present",
            Criterion.PROGRAMME,
            "Room from the brief is present",
            "Every programme room appears in the candidate with its type.",
        ),
        _rule(
            "geometry.error",
            Criterion.GEOMETRY,
            "No geometry engine errors",
            "Any error from the Phase 4 geometry engine (geometry, the user's limits) is a "
            "hard violation.",
        ),
        _rule(
            "geometry.warnings",
            Criterion.GEOMETRY,
            "Few geometry warnings",
            "Each Phase 4 warning lowers the score by 10%.",
            Priority.OPTIONAL,
        ),
        _rule(
            "size.min_width",
            Criterion.SIZES,
            "Minimum clear width",
            "A clear (inside-wall) side of the room meets the stated minimum, whichever way "
            "round and on its real shape. A width the user states implies no depth. ArchNova's "
            "defaults go with the room type's functional depth. Vehicle bays use the shorter "
            "side.",
        ),
        _rule(
            "size.min_area",
            Criterion.SIZES,
            "Minimum clear area",
            "The room's clear (carpet) area meets the stated minimum.",
        ),
        _rule(
            "size.max_area",
            Criterion.SIZES,
            "Maximum clear area",
            "The room's clear area is within the stated maximum.",
        ),
        _rule(
            "size.target_area",
            Criterion.SIZES,
            "Close to the target area",
            "Met within 0.01 m² of the target; beyond that, satisfaction falls linearly "
            "with the relative difference.",
        ),
        _rule(
            "placement.level",
            Criterion.PLACEMENT,
            "Room on an allowed floor",
            "The room is on one of the levels the programme allows.",
        ),
        _rule(
            "relation.attached_bathroom",
            Criterion.RELATIONSHIPS,
            "Attached bathroom opens from its bedroom",
            "A door, passage or open side joins an attached bathroom to its bedroom.",
        ),
        _rule(
            "relation.staircase_connects_floors",
            Criterion.RELATIONSHIPS,
            "Stairs connect every floor",
            "Each pair of consecutive levels is joined by a staircase.",
        ),
        _rule(
            "relation.kitchen_dining",
            Criterion.RELATIONSHIPS,
            "Kitchen opens to dining",
            "Kitchen joined to the dining room (or the living room holding the dining "
            "area): 1 when connected, 0.5 when only sharing a wall.",
            Priority.STRONG,
        ),
        _rule(
            "relation.living_dining",
            Criterion.RELATIONSHIPS,
            "Living next to dining",
            "Dining room joined to a living room: 1 connected, 0.5 sharing a wall.",
            Priority.OPTIONAL,
        ),
        _rule(
            "relation.entrance_living",
            Criterion.RELATIONSHIPS,
            "Entrance leads to the living room",
            "The main entrance opens into a living room (1), or into a foyer or another "
            "room connected to one (0.5).",
            Priority.STRONG,
        ),
        _rule(
            "relation.utility_kitchen",
            Criterion.RELATIONSHIPS,
            "Utility next to kitchen",
            "Utility joined to a kitchen: 1 connected, 0.5 sharing a wall.",
            Priority.OPTIONAL,
        ),
        _rule(
            "relation.parking_road_access",
            Criterion.RELATIONSHIPS,
            "Parking reaches a road",
            "The parking area is within the setback plus 1 m of a road-facing plot edge.",
            Priority.STRONG,
        ),
        _rule(
            "relation.preference",
            Criterion.RELATIONSHIPS,
            "Room relationship preference",
            "A relationship the user asked for: adjacent (shares a wall), connected (door, "
            "passage or open side), near (a walk through at most one room, same floor), apart "
            "(no shared wall). Satisfaction is the share of rooms that meet it.",
        ),
        _rule(
            "privacy.bedroom_entrance",
            Criterion.PRIVACY,
            "Bedrooms away from the entrance",
            "A bedroom does not open directly from the room the main entrance opens into.",
            Priority.OPTIONAL,
        ),
        _rule(
            "daylight.exterior_window",
            Criterion.DAYLIGHT,
            "Window to the outside",
            "Share of the rooms that have a window in an exterior wall.",
        ),
        _rule(
            "daylight.cross_ventilation",
            Criterion.DAYLIGHT,
            "Cross ventilation",
            "Share of the rooms with exterior windows facing two directions at least 45° apart.",
        ),
        _rule(
            "accessibility.bedroom_on_entrance_floor",
            Criterion.ACCESSIBILITY,
            "Bedroom on the entrance floor",
            "At least one bedroom is on level 0.",
        ),
        _rule(
            "accessibility.door_width",
            Criterion.ACCESSIBILITY,
            "Door widths",
            "Share of doors at least the stated width.",
        ),
        _rule(
            "accessibility.step_free_entrance",
            Criterion.ACCESSIBILITY,
            "Step-free entrance",
            "Not evaluated: ramps are not modelled yet.",
        ),
        _rule(
            "construction.max_area",
            Criterion.CONSTRUCTION,
            "Within the construction limit",
            "Total floor area at or above ground is within the limit.",
        ),
        _rule(
            "circulation.reachable",
            Criterion.CIRCULATION,
            "Rooms reachable from the entrance",
            "Share of rooms reachable from the main entrance through doors, passages, open "
            "sides and stairs.",
            Priority.STRONG,
        ),
        _rule(
            "utilisation.footprint",
            Criterion.UTILISATION,
            "Use of the buildable area",
            "Ground coverage as a share of the buildable footprint.",
            Priority.OPTIONAL,
        ),
    ]
}


# --------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------


class RuleOverride(EngineModel):
    """Change one of ArchNova's own rules. Rules checking the brief or the
    user's preferences take their priority from the programme instead."""

    rule_id: str
    enabled: bool = True
    priority: Priority | None = None

    @model_validator(mode="after")
    def _own_rule(self) -> Self:
        rule = SCORING_RULES.get(self.rule_id)
        if rule is None:
            raise ValueError(f"unknown rule {self.rule_id!r}")
        if rule.default_priority is None:
            raise ValueError(
                f"{self.rule_id} checks the programme; change the brief or preference instead"
            )
        if self.priority is Priority.MANDATORY:
            raise ValueError("ArchNova's own rules can be strong or optional, not mandatory")
        return self


DEFAULT_CRITERION_WEIGHTS: dict[Criterion, float] = {
    Criterion.PROGRAMME: 1,
    Criterion.GEOMETRY: 1,
    Criterion.SIZES: 2,
    Criterion.PLACEMENT: 1,
    Criterion.RELATIONSHIPS: 3,
    Criterion.CIRCULATION: 2,
    Criterion.PRIVACY: 1,
    Criterion.DAYLIGHT: 1,
    Criterion.ACCESSIBILITY: 1,
    Criterion.CONSTRUCTION: 1,
    Criterion.UTILISATION: 1,
}


class ScoringConfig(EngineModel):
    criterion_weights: dict[Criterion, float] = Field(
        default_factory=lambda: dict(DEFAULT_CRITERION_WEIGHTS)
    )
    strong_weight: float = Field(default=3, gt=0, le=100)
    optional_weight: float = Field(default=1, gt=0, le=100)
    rules: list[RuleOverride] = Field(default_factory=list[RuleOverride], max_length=50)

    @field_validator("criterion_weights", mode="after")
    @classmethod
    def _merge_defaults(cls, given: dict[Criterion, float]) -> dict[Criterion, float]:
        # A partial dict changes only the criteria it names.
        return {**DEFAULT_CRITERION_WEIGHTS, **given}

    @model_validator(mode="after")
    def _valid(self) -> Self:
        if any(w < 0 or not math.isfinite(w) for w in self.criterion_weights.values()):
            raise ValueError("criterion weights must be finite and non-negative")
        if self.strong_weight < self.optional_weight:
            raise ValueError("strongWeight must be at least optionalWeight")
        ids = [r.rule_id for r in self.rules]
        if len(ids) != len(set(ids)):
            raise ValueError("one override per rule")
        return self


# --------------------------------------------------------------------------
# Results
# --------------------------------------------------------------------------


class Check(EngineModel):
    rule_id: str
    key: str = Field(description="Distinguishes checks of one rule (room id, pair, ...).")
    criterion: Criterion
    priority: Priority
    source: Source
    evaluated: bool = True
    satisfaction: float = Field(ge=0, le=1, description="1 = fully met.")
    message: str
    room_ids: list[str] = Field(default_factory=list[str])

    @property
    def met(self) -> bool:
        return self.satisfaction >= 1


class CriterionScore(EngineModel):
    criterion: Criterion
    weight: float
    score: float = Field(description="0-100, priority-weighted mean of soft checks.")
    checks: int


class CandidateScore(EngineModel):
    candidate_id: str
    rank: int
    feasible: bool = Field(description="Meets every mandatory constraint.")
    hard_violations: list[Check]
    preference_score: float = Field(description="0-100; only compares feasible candidates.")
    criteria: list[CriterionScore]
    unmet: list[Check] = Field(description="Soft checks not fully met, worst first.")
    checks: list[Check]


class Candidate(EngineModel):
    id: str = Field(min_length=1, max_length=80)
    design: DesignDocument


class Ranking(EngineModel):
    candidates: list[CandidateScore]
    rules: list[RuleSpec]


# --------------------------------------------------------------------------
# Evaluation
# --------------------------------------------------------------------------


class _Plan:
    """Lookups over one candidate's analysis."""

    def __init__(self, design: DesignDocument, analysis: DesignAnalysis) -> None:
        self.design = design
        self.analysis = analysis
        self.rooms: dict[str, RoomGeometry] = {}
        self.level: dict[str, int] = {}
        self.openings: list[OpeningGeometry] = []
        for floor in analysis.floors:
            for room in floor.rooms:
                self.rooms[room.id] = room
                self.level[room.id] = floor.level
            self.openings += floor.openings
        self.boundary = {r.id: r.boundary for f in design.building.floors for r in f.rooms}
        main_ids = {
            o.id
            for f in design.building.floors
            for o in f.openings
            if o.door is not None and o.door.is_main_entrance
        }
        self.entrance_rooms = sorted(
            {
                rid
                for o in self.openings
                if o.id in main_ids
                for rid in o.connects
                if rid != "outside"
            }
        )
        # Adjacent room -> 1 connected (door, passage, open side), 0.5 wall only.
        # The geometry engine lists each neighbour once, so this is exact; it
        # keeps relation checks O(neighbours) instead of O(rooms) per pair.
        self.links: dict[str, dict[str, float]] = {
            rid: {
                adj.room_id: 1.0 if PASSABLE & set(adj.connections) else 0.5
                for adj in room.adjacent
            }
            for rid, room in self.rooms.items()
        }
        # Room -> plan angles its exterior windows face (outward).
        self.walls = {w.id: w for f in analysis.floors for w in f.walls}
        self.window_angles: dict[str, list[float]] = {}
        for o in self.openings:
            if o.kind is OpeningKind.WINDOW and "outside" in o.connects:
                for rid in o.connects:
                    if rid != "outside":
                        self.window_angles.setdefault(rid, []).append(self._facing(o, rid))

    def _facing(self, window: OpeningGeometry, room_id: str) -> float:
        """The direction from the room out through the window, in plan degrees."""
        wall = self.walls[window.wall_id]
        left = math.radians(wall.angle_deg + 90)
        reach = wall.thickness_mm / 2 + SIDE_PROBE_MM  # where Phase 4 looks for the room
        probe = Point(
            window.center.x + reach * math.cos(left), window.center.y + reach * math.sin(left)
        )
        room = make_valid(Polygon([(p.x, p.y) for p in self.boundary[room_id]]))
        return wall.angle_deg + (-90 if room.covers(probe) else 90)

    def of_type(self, types: Iterable[RoomType]) -> list[RoomGeometry]:
        wanted = set(types)
        return sorted((r for r in self.rooms.values() if r.type in wanted), key=lambda r: r.id)

    def link(self, a: str, b: str) -> float:
        """1 connected, 0.5 sharing a wall only, 0 not adjacent."""
        return self.links[a].get(b, 0.0)

    def neighbours(self, a: str) -> set[str]:
        return {b for b, v in self.links[a].items() if v == 1.0}

    def near(self, a: str) -> set[str]:
        """Rooms reachable from ``a`` through at most one room in between."""
        first = self.neighbours(a)
        return (first | {c for b in first if b in self.links for c in self.neighbours(b)}) - {a}


class _Evaluator:
    def __init__(self, programme: Programme, plan: _Plan, config: ScoringConfig) -> None:
        self.programme = programme
        self.plan = plan
        self.overrides = {o.rule_id: o for o in config.rules}
        self.checks: list[Check] = []

    def add(
        self,
        rule_id: str,
        key: str,
        priority: Priority,
        source: Source,
        satisfaction: float,
        message: str,
        room_ids: Iterable[str] = (),
        *,
        evaluated: bool = True,
    ) -> None:
        rule = SCORING_RULES[rule_id]
        self.checks.append(
            Check(
                rule_id=rule_id,
                key=key,
                criterion=rule.criterion,
                priority=priority,
                source=source,
                evaluated=evaluated,
                satisfaction=round(min(1.0, max(0.0, satisfaction)), 6),
                message=message,
                room_ids=sorted(room_ids),
            )
        )

    def own(self, rule_id: str) -> Priority | None:
        """Priority of an ArchNova rule after overrides; None when disabled."""
        override = self.overrides.get(rule_id)
        if override is not None and not override.enabled:
            return None
        if override is not None and override.priority is not None:
            return override.priority
        return SCORING_RULES[rule_id].default_priority

    # --- programme ----------------------------------------------------------

    def programme_rooms(self) -> list[ProgrammeRoom]:
        present: list[ProgrammeRoom] = []
        for room in self.programme.rooms:
            found = self.plan.rooms.get(room.id)
            ok = found is not None and found.type is room.type
            self.add(
                "programme.room_present",
                room.id,
                room.priority,
                room.source,
                1.0 if ok else 0.0,
                f"{room.name} is present."
                if ok
                else f"{room.name} ({room.type.value}) is missing"
                + ("" if found is None else f" (room {room.id} is a {found.type.value})")
                + ".",
                [room.id],
            )
            if ok:
                present.append(room)
        return present

    def geometry(self) -> None:
        report = self.plan.analysis.report
        for issue in report.issues:
            if issue.severity is Severity.ERROR:
                self.add(
                    "geometry.error",
                    issue.id,
                    Priority.MANDATORY,
                    Source.PRACTICAL,
                    0.0,
                    f"{issue.rule_id}: {issue.message}",
                    [e.id for e in issue.elements],
                )
        priority = self.own("geometry.warnings")
        if priority is not None:
            warnings = report.summary.warnings
            self.add(
                "geometry.warnings",
                "all",
                priority,
                Source.DEFAULT,
                1 - 0.1 * warnings,
                f"{warnings} geometry warning(s).",
            )

    def sizes(self, rooms: list[ProgrammeRoom]) -> None:
        for room in rooms:
            shape = self.plan.rooms[room.id]
            clear = shape.clear
            for target in room.sizes:
                key = f"{room.id}|{target.source.value}"
                if target.kind is SizeKind.MIN_WIDTH_MM:
                    depth = (
                        functional_size(room).depth_mm if target.source is Source.DEFAULT else None
                    )
                    actual, rule = stated_width(shape, target.source, depth), "size.min_width"
                    ok = actual + LENGTH_TOL_MM >= target.value
                    sat = 1.0 if ok else actual / target.value
                    text = (
                        f"{room.name}: clear width {actual:.0f} mm (minimum {target.value:.0f} mm)."
                    )
                elif target.kind is SizeKind.MIN_AREA_M2:
                    actual, rule = clear.area_m2, "size.min_area"
                    ok = actual + AREA_TOL_M2 >= target.value
                    sat = 1.0 if ok else actual / target.value
                    text = f"{room.name}: {actual:.2f} m² (minimum {target.value:.2f} m²)."
                elif target.kind is SizeKind.MAX_AREA_M2:
                    actual, rule = clear.area_m2, "size.max_area"
                    ok = actual <= target.value + AREA_TOL_M2
                    sat = 1.0 if ok else target.value / actual
                    text = f"{room.name}: {actual:.2f} m² (maximum {target.value:.2f} m²)."
                else:
                    actual, rule = clear.area_m2, "size.target_area"
                    off = max(0.0, abs(actual - target.value) - AREA_TOL_M2)
                    sat = 1 - min(1.0, off / target.value)
                    text = f"{room.name}: {actual:.2f} m² (target {target.value:.2f} m²)."
                self.add(rule, key, target.priority, target.source, sat, text, [room.id])

    def placement(self, rooms: list[ProgrammeRoom]) -> None:
        for room in rooms:
            level = self.plan.level[room.id]
            for placement in room.placements:
                ok = level in placement.levels
                self.add(
                    "placement.level",
                    f"{room.id}|{placement.source.value}",
                    placement.priority,
                    placement.source,
                    1.0 if ok else 0.0,
                    f"{room.name} is on level {level} (allowed: {placement.levels}).",
                    [room.id],
                )

    # --- relationships --------------------------------------------------------

    def attached_bathrooms(self, rooms: list[ProgrammeRoom]) -> None:
        for room in rooms:
            owner = room.attached_to
            if owner is None or owner not in self.plan.rooms:
                continue  # a missing bedroom is reported by programme.room_present
            ok = self.plan.link(room.id, owner) == 1.0
            self.add(
                "relation.attached_bathroom",
                room.id,
                room.priority,
                room.source,
                1.0 if ok else 0.0,
                f"{room.name} {'opens' if ok else 'does not open'} from {owner}.",
                [room.id, owner],
            )

    def staircase(self) -> None:
        need = self.programme.staircase
        if not need.required:
            return
        stairs = [s for f in self.plan.analysis.floors for s in f.staircases]
        for lower, upper in zip(need.levels, need.levels[1:], strict=False):
            ok = any(s.from_level <= lower and s.to_level >= upper for s in stairs)
            self.add(
                "relation.staircase_connects_floors",
                f"{lower}-{upper}",
                Priority.MANDATORY,
                Source.BRIEF,
                1.0 if ok else 0.0,
                f"Levels {lower} and {upper} are {'' if ok else 'not '}joined by a staircase.",
            )

    def pair_rule(
        self, rule_id: str, rooms: list[RoomGeometry], others: list[RoomGeometry], what: str
    ) -> None:
        priority = self.own(rule_id)
        if priority is None or not rooms or not others:
            return
        for room in rooms:
            best = max(
                ((self.plan.link(room.id, o.id), o.id) for o in others if o.id != room.id),
                default=(0.0, ""),
            )
            state = {1.0: "connected to", 0.5: "shares a wall with", 0.0: "is not next to"}[best[0]]
            self.add(
                rule_id,
                room.id,
                priority,
                Source.DEFAULT,
                best[0],
                f"{room.name} {state} {what}.",
                [room.id, *([best[1]] if best[1] else [])],
            )

    def default_relations(self) -> None:
        plan = self.plan
        kitchens = plan.of_type([RoomType.KITCHEN])
        dining = plan.of_type([RoomType.DINING])
        living = plan.of_type([RoomType.LIVING])
        with_dining = {r.id for r in self.programme.rooms if r.includes_dining}
        # Kitchen-dining: n/a for a kitchen that holds the dining area itself.
        dining_spaces = dining or [r for r in living if r.id in with_dining]
        self.pair_rule(
            "relation.kitchen_dining",
            [k for k in kitchens if k.id not in with_dining],
            dining_spaces,
            "the dining area",
        )
        self.pair_rule("relation.living_dining", dining, living, "a living room")
        self.pair_rule(
            "relation.utility_kitchen", plan.of_type([RoomType.UTILITY]), kitchens, "a kitchen"
        )
        self.entrance_living(living)
        self.parking()

    def entrance_living(self, living: list[RoomGeometry]) -> None:
        priority = self.own("relation.entrance_living")
        if priority is None or not living:
            return
        living_ids = {r.id for r in living}
        entered = self.plan.entrance_rooms
        if living_ids & set(entered):
            sat, text = 1.0, "The main entrance opens into the living room."
        elif any(
            living_ids & set(self.plan.neighbours(r)) for r in entered if r in self.plan.rooms
        ):
            sat, text = 0.5, "The main entrance opens into a room next to the living room."
        elif entered:
            sat, text = 0.0, "The main entrance is not near the living room."
        else:
            sat, text = 0.0, "There is no main entrance."
        self.add(
            "relation.entrance_living",
            "main",
            priority,
            Source.DEFAULT,
            sat,
            text,
            [*entered, *sorted(living_ids)],
        )

    def parking(self) -> None:
        priority = self.own("relation.parking_road_access")
        roads = [e for e in self.plan.analysis.plot.edges if e.road_facing]
        if priority is None or not roads:
            return
        for room in self.plan.of_type([RoomType.PARKING]):
            shape = Polygon([(p.x, p.y) for p in self.plan.boundary[room.id]])
            gaps = [
                LineString([(e.start.x, e.start.y), (e.end.x, e.end.y)]).distance(shape)
                - e.setback_mm
                for e in roads
            ]
            gap = min(gaps)
            ok = gap <= 1000 + LENGTH_TOL_MM
            self.add(
                "relation.parking_road_access",
                room.id,
                priority,
                Source.DEFAULT,
                1.0 if ok else 0.0,
                f"{room.name} is {max(gap, 0.0):.0f} mm beyond the road setback line.",
                [room.id],
            )

    def preferences(self) -> None:
        for rel in self.programme.relations:
            rooms = self.plan.of_type([rel.room_type])
            others = self.plan.of_type([rel.other_type])
            if not rooms:
                continue
            other_ids = {o.id for o in others}
            met: list[str] = []
            for room in rooms:
                links = self.plan.links[room.id]
                touching = {o for o in links if o in other_ids and o != room.id}
                if rel.relation is Relation.APART:
                    ok = not touching
                elif rel.relation is Relation.ADJACENT:
                    ok = bool(touching)
                elif rel.relation is Relation.CONNECTED:
                    ok = any(links[o] == 1.0 for o in touching)
                else:
                    level = self.plan.level[room.id]
                    ok = any(
                        o in other_ids and self.plan.level[o] == level
                        for o in self.plan.near(room.id)
                    )
                if ok:
                    met.append(room.id)
            self.add(
                "relation.preference",
                f"{rel.room_type.value}|{rel.other_type.value}|{rel.relation.value}",
                rel.priority,
                rel.source,
                len(met) / len(rooms),
                f"{len(met)} of {len(rooms)} {rel.room_type.value} room(s) are "
                f"{rel.relation.value} {'to' if rel.relation is not Relation.APART else 'from'} "
                f"{rel.other_type.value}.",
                [r.id for r in rooms],
            )

    # --- privacy, daylight, accessibility, area ------------------------------

    def privacy(self) -> None:
        if self.programme.privacy is not None:
            priority, source = self.programme.privacy, Source.PREFERENCE
        else:
            own = self.own("privacy.bedroom_entrance")
            if own is None:
                return
            priority, source = own, Source.DEFAULT
        entered = set(self.plan.entrance_rooms)
        for room in self.plan.of_type(BEDROOM_TYPES):
            exposed = room.id in entered or bool(entered & set(self.plan.neighbours(room.id)))
            self.add(
                "privacy.bedroom_entrance",
                room.id,
                priority,
                source,
                0.0 if exposed else 1.0,
                f"{room.name} {'opens' if exposed else 'does not open'} directly from the "
                "entrance room.",
                [room.id],
            )

    def daylight(self) -> None:
        for i, pref in enumerate(self.programme.daylight):
            rooms = self.plan.of_type(pref.room_types)
            if not rooms:
                continue
            met = [r.id for r in rooms if self._daylit(r.id, pref.need)]
            # The index keeps (rule_id, key) unique: daylight preferences may repeat.
            types = "|".join(sorted(t.value for t in pref.room_types))
            rule = (
                "daylight.exterior_window"
                if pref.need is DaylightNeed.EXTERIOR_WINDOW
                else "daylight.cross_ventilation"
            )
            self.add(
                rule,
                f"{i}|{types}",
                pref.priority,
                Source.PREFERENCE,
                len(met) / len(rooms),
                f"{len(met)} of {len(rooms)} room(s) meet '{pref.need.value}'.",
                [r.id for r in rooms],
            )

    def _daylit(self, room_id: str, need: DaylightNeed) -> bool:
        angles = self.plan.window_angles.get(room_id, [])
        if need is DaylightNeed.EXTERIOR_WINDOW:
            return bool(angles)
        # Rounded: wall angles carry 3 decimals, and exactly 45 degrees counts.
        return any(abs(round((a - b + 180) % 360 - 180, 3)) >= 45 for a in angles for b in angles)

    def accessibility(self) -> None:
        pref = self.programme.accessibility
        if pref is None:
            return
        if pref.bedroom_on_entrance_floor:
            bedrooms = self.plan.of_type(BEDROOM_TYPES)
            ok = any(self.plan.level[r.id] == 0 for r in bedrooms)
            self.add(
                "accessibility.bedroom_on_entrance_floor",
                "level-0",
                pref.priority,
                Source.PREFERENCE,
                1.0 if ok else 0.0,
                f"{'A' if ok else 'No'} bedroom is on the entrance floor.",
            )
        if pref.min_door_width_mm is not None:
            doors = [o for o in self.plan.openings if o.kind is OpeningKind.DOOR]
            wide = [o for o in doors if o.width_mm + LENGTH_TOL_MM >= pref.min_door_width_mm]
            self.add(
                "accessibility.door_width",
                "doors",
                pref.priority,
                Source.PREFERENCE,
                len(wide) / len(doors) if doors else 1.0,
                f"{len(wide)} of {len(doors)} doors are at least {pref.min_door_width_mm:.0f} mm.",
            )
        if pref.step_free_entrance:
            # Not counted for or against: shown so the user knows it was not checked.
            self.add(
                "accessibility.step_free_entrance",
                "entrance",
                pref.priority,
                Source.PREFERENCE,
                1.0,
                "Not evaluated: ramps and level thresholds are not modelled yet.",
                evaluated=False,
            )

    def area(self) -> None:
        metrics = self.plan.analysis.metrics
        total = metrics.total_floor_area_mm2 / 1e6
        for i, cap in enumerate(self.programme.construction):
            ok = total <= cap.max_built_up_area_m2 + AREA_TOL_M2
            self.add(
                "construction.max_area",
                str(i),
                cap.priority,
                Source.PREFERENCE,
                1.0 if ok else cap.max_built_up_area_m2 / total,
                f"Total floor area {total:.1f} m² (limit {cap.max_built_up_area_m2:.1f} m², "
                f"{cap.derivation}).",
            )
        circulation = self.plan.analysis.circulation
        priority = self.own("circulation.reachable")
        if priority is not None and circulation.checked:
            reach = len(circulation.reachable_room_ids)
            every = reach + len(circulation.unreachable_room_ids)
            self.add(
                "circulation.reachable",
                "all",
                priority,
                Source.DEFAULT,
                reach / every if every else 1.0,
                f"{reach} of {every} rooms are reachable from the main entrance.",
                circulation.unreachable_room_ids,
            )
        priority = self.own("utilisation.footprint")
        footprint = self.plan.analysis.buildable.max_footprint_mm2
        if priority is not None and footprint > 0:
            ratio = metrics.ground_coverage_mm2 / footprint
            self.add(
                "utilisation.footprint",
                "ground",
                priority,
                Source.DEFAULT,
                ratio,
                f"Ground coverage is {ratio:.0%} of the buildable footprint.",
            )

    def run(self) -> list[Check]:
        rooms = self.programme_rooms()
        self.geometry()
        self.sizes(rooms)
        self.placement(rooms)
        self.attached_bathrooms(rooms)
        self.staircase()
        self.default_relations()
        self.preferences()
        self.privacy()
        self.daylight()
        self.accessibility()
        self.area()
        return sorted(self.checks, key=lambda c: (c.rule_id, c.key))


def _digest(design: DesignDocument) -> str:
    return hashlib.sha256(design.model_dump_json().encode()).hexdigest()


@dataclass(frozen=True)
class CandidateAnalysis:
    """A Phase 4 analysis tied to the design it came from. Build it with
    :func:`analyze_candidate`, so the pairing is never the caller's claim."""

    design_digest: str
    analysis: DesignAnalysis


def analyze_candidate(candidate: Candidate) -> CandidateAnalysis:
    """Analyse once, then inspect the result and pass it to :func:`evaluate_candidate`."""
    analysis = analyze_design(candidate.design)  # raises DesignTooLargeError past the budget
    return CandidateAnalysis(_digest(candidate.design), analysis)


def evaluate_candidate(
    programme: Programme,
    candidate: Candidate,
    config: ScoringConfig | None = None,
    analyzed: CandidateAnalysis | None = None,
) -> CandidateScore:
    """Evaluate one candidate (rank is 1 until :func:`rank_candidates` orders them).

    ``analyzed`` avoids a second geometry analysis. ``ValueError`` if it came from
    another design, or if the design changed since.
    """
    config = config or ScoringConfig()
    if analyzed is None:
        analysis = analyze_design(candidate.design)  # raises DesignTooLargeError past the budget
    elif analyzed.design_digest == _digest(candidate.design):
        analysis = analyzed.analysis
    else:
        raise ValueError(f"the analysis is not of candidate {candidate.id!r}'s design")
    checks = _Evaluator(programme, _Plan(candidate.design, analysis), config).run()
    hard = [c for c in checks if c.priority is Priority.MANDATORY and c.evaluated and not c.met]
    weight = {Priority.STRONG: config.strong_weight, Priority.OPTIONAL: config.optional_weight}
    criteria: list[CriterionScore] = []
    total = weights = 0.0
    for criterion in Criterion:
        soft = [
            c
            for c in checks
            if c.criterion is criterion and c.priority is not Priority.MANDATORY and c.evaluated
        ]
        if not soft:
            continue
        score = sum(weight[c.priority] * c.satisfaction for c in soft) / sum(
            weight[c.priority] for c in soft
        )
        w = config.criterion_weights.get(criterion, 0.0)
        criteria.append(
            CriterionScore(
                criterion=criterion, weight=w, score=round(100 * score, 2), checks=len(soft)
            )
        )
        total += w * score
        weights += w
    unmet = sorted(
        (c for c in checks if c.priority is not Priority.MANDATORY and c.evaluated and not c.met),
        key=lambda c: (c.satisfaction, c.priority is Priority.OPTIONAL, c.rule_id, c.key),
    )
    return CandidateScore(
        candidate_id=candidate.id,
        rank=1,
        feasible=not hard,
        hard_violations=hard,
        preference_score=round(100 * total / weights, 2) if weights else 100.0,
        criteria=criteria,
        unmet=unmet,
        checks=checks,
    )


def order_scores(scores: list[CandidateScore]) -> list[CandidateScore]:
    """Rank: feasible first, then fewer hard violations, then score, then id.

    Feasibility comes first in the key, so no preference score can lift a
    candidate with a hard violation above one without (ADR-029).
    """
    ordered = sorted(
        scores,
        key=lambda s: (
            not s.feasible,
            len(s.hard_violations),
            -s.preference_score,
            s.candidate_id,
        ),
    )
    return [s.model_copy(update={"rank": i + 1}) for i, s in enumerate(ordered)]


def rank_candidates(
    programme: Programme,
    candidates: list[Candidate],
    config: ScoringConfig | None = None,
) -> Ranking:
    """Feasible first, then fewer hard violations, then preference score, then id."""
    if len(candidates) > MAX_CANDIDATES:
        raise ValueError(f"at most {MAX_CANDIDATES} candidates can be ranked at once")
    ids = [c.id for c in candidates]
    if len(ids) != len(set(ids)):
        raise ValueError("candidate ids must be unique")
    scores = order_scores([evaluate_candidate(programme, c, config) for c in candidates])
    return Ranking(
        candidates=scores,
        rules=list(SCORING_RULES.values()),
    )

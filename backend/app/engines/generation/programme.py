"""Requirements normalisation: brief + preferences + site → a room programme.

The programme is what the layout generator works from: the rooms to place,
each with its size targets and allowed levels, the relationships between room
types, and the user's other preferences, every item tagged with a priority and
where it came from. Conflicts are reported, never resolved here: the caller
(or the user) decides. Pure and deterministic, like the geometry engine.
"""

from __future__ import annotations

from collections import Counter
from enum import StrEnum
from typing import Self

from pydantic import Field, computed_field, model_validator

from app.engines.generation.preferences import (
    AccessibilityPreference,
    AdjacencyPreference,
    ConstructionLimit,
    DaylightPreference,
    DesignPreferences,
    Priority,
    Relation,
    VastuPreferences,
)
from app.engines.geometry import analyze_site
from app.engines.geometry.issues import EngineModel, Severity
from app.engines.geometry.models import BuildableStatus
from app.schemas.design.models import DesignConstraints, RoomType, Site
from app.schemas.project import FloorIn, FloorsIn
from app.schemas.requirements import (
    BuildingRequirements,
    DiningArrangement,
    KitchenStyle,
    StaircaseKind,
)

GENERATOR_VERSION = "0.2.0"


class Source(StrEnum):
    BRIEF = "brief"  # the project's building requirements
    PREFERENCE = "preference"  # a design preference the user gave
    PRACTICAL = "practical"  # follows from how the room is used (cars reach parking by road)
    DEFAULT = "archnova_default"  # ArchNova planning default: a starting size, never a rule


class SizeKind(StrEnum):
    MIN_WIDTH_MM = "min_width_mm"
    MIN_AREA_M2 = "min_area_m2"
    TARGET_AREA_M2 = "target_area_m2"
    MAX_AREA_M2 = "max_area_m2"


class CombinedType(StrEnum):
    """Rooms planned with a dining area inside. Only the programme knows them: in a
    design, and for preferences, they are still a living room and a kitchen."""

    LIVING_WITH_DINING = "living_with_dining"
    KITCHEN_WITH_DINING = "kitchen_with_dining"


PlanningType = RoomType | CombinedType

# ArchNova planning defaults (min width mm, min area m², target area m²): the
# generator's starting sizes when the user gives none. They are not building
# regulations or validation rules (ADR-023), are always `optional`, and are
# replaced by any size the user states.
PLANNING_DEFAULTS: dict[PlanningType, tuple[float, float, float]] = {
    RoomType.LIVING: (3600, 14.0, 18.0),
    CombinedType.LIVING_WITH_DINING: (3600, 18.0, 24.0),
    RoomType.DINING: (3000, 9.0, 11.0),
    RoomType.KITCHEN: (2400, 7.0, 9.0),
    CombinedType.KITCHEN_WITH_DINING: (2700, 12.0, 15.0),
    RoomType.MASTER_BEDROOM: (3300, 12.0, 15.0),
    RoomType.BEDROOM: (3000, 9.5, 12.0),
    RoomType.GUEST_BEDROOM: (3000, 9.5, 11.0),
    RoomType.CHILDREN_BEDROOM: (3000, 9.5, 11.0),
    RoomType.BATHROOM: (1500, 3.5, 4.5),
    RoomType.TOILET: (1000, 1.5, 2.0),
    RoomType.POOJA: (1200, 2.0, 3.0),
    RoomType.STUDY: (2400, 6.5, 8.0),
    RoomType.UTILITY: (1500, 3.0, 4.0),
    RoomType.STORE: (1200, 2.5, 3.5),
    RoomType.FOYER: (1500, 3.0, 4.5),
    RoomType.BALCONY: (1200, 3.0, 4.5),
    RoomType.OTHER: (2400, 6.0, 9.0),
}
CAR_SPACE_M2 = 2.7 * 5.4  # one car bay (min width 2,700 mm)
TWO_WHEELER_SPACE_M2 = 1.2 * 2.0
STAIR_AREA_M2 = 2.4 * 4.5  # a dog-leg stair per floor, for capacity estimates only

BEDROOM_TYPES = frozenset(
    {
        RoomType.MASTER_BEDROOM,
        RoomType.BEDROOM,
        RoomType.GUEST_BEDROOM,
        RoomType.CHILDREN_BEDROOM,
    }
)


# --------------------------------------------------------------------------
# Output
# --------------------------------------------------------------------------


class SizeTarget(EngineModel):
    kind: SizeKind
    value: float
    priority: Priority
    source: Source


class LevelPlacement(EngineModel):
    levels: list[int]
    priority: Priority
    source: Source


class ProgrammeRoom(EngineModel):
    id: str = Field(description="Stable within the programme, e.g. 'bedroom-2'.")
    type: RoomType
    name: str
    priority: Priority = Field(description="Rooms from the brief are mandatory.")
    source: Source
    attached_to: str | None = Field(
        default=None, description="Bedroom id an attached bathroom opens from."
    )
    kitchen_style: KitchenStyle | None = None
    includes_dining: bool = False
    sizes: list[SizeTarget]
    placements: list[LevelPlacement]

    @computed_field(description="What the room is sized as: its type, or a combined type.")
    @property
    def planning_type(self) -> PlanningType:
        if self.includes_dining and self.type is RoomType.LIVING:
            return CombinedType.LIVING_WITH_DINING
        if self.includes_dining and self.type is RoomType.KITCHEN:
            return CombinedType.KITCHEN_WITH_DINING
        return self.type


class StaircaseNeed(EngineModel):
    kind: StaircaseKind
    required: bool
    levels: list[int]


class RelationTarget(EngineModel):
    room_type: RoomType
    other_type: RoomType
    relation: Relation
    priority: Priority
    source: Source


class ConstructionCap(EngineModel):
    max_built_up_area_m2: float
    priority: Priority
    derivation: str


class AreaSummary(EngineModel):
    """Net room areas (walls and circulation not included)."""

    mandatory_min_area_m2: float = Field(description="Sum of mandatory minimum areas only.")
    estimated_min_area_m2: float = Field(
        description="Every room at its smallest stated or default size, plus stairs."
    )
    target_area_m2: float
    buildable_footprint_m2: float | None = None
    floor_area_capacity_m2: float | None = Field(
        default=None,
        description="Footprint x floors at or above ground, within any floor-area limit.",
    )


class ProgrammeIssue(EngineModel):
    code: str
    severity: Severity = Field(description="error: mandatory items conflict; generation stops.")
    message: str
    refs: list[str] = Field(default_factory=list[str])


class Programme(EngineModel):
    generator_version: str
    floors: list[FloorIn]
    rooms: list[ProgrammeRoom]
    staircase: StaircaseNeed
    relations: list[RelationTarget]
    daylight: list[DaylightPreference]
    accessibility: AccessibilityPreference | None
    privacy: Priority | None
    vastu: VastuPreferences
    construction: list[ConstructionCap]
    area: AreaSummary
    notes: str = Field(description="Free text from the brief, not interpreted yet.")
    issues: list[ProgrammeIssue]
    feasible: bool = Field(description="No error issues: generation may start.")


class NormalizeRequest(EngineModel):
    requirements: BuildingRequirements
    preferences: DesignPreferences = Field(default_factory=DesignPreferences)
    floors: list[FloorIn] = Field(min_length=1, max_length=14)
    site: Site | None = None
    constraints: DesignConstraints | None = None

    @model_validator(mode="after")
    def _floor_stack(self) -> Self:
        FloorsIn(floors=self.floors)  # same rules as a project's floors
        self.floors = sorted(self.floors, key=lambda f: f.level)
        return self


# --------------------------------------------------------------------------
# Normalisation
# --------------------------------------------------------------------------


class _Issues:
    def __init__(self) -> None:
        self.items: list[ProgrammeIssue] = []

    def add(self, code: str, severity: Severity, message: str, *refs: str) -> None:
        self.items.append(
            ProgrammeIssue(code=code, severity=severity, message=message, refs=list(refs))
        )

    def conflict(self, code: str, firm: bool, message: str, *refs: str) -> None:
        """An error when every side is mandatory, otherwise a warning."""
        self.add(code, Severity.ERROR if firm else Severity.WARNING, message, *refs)


def _rooms(brief: BuildingRequirements) -> list[ProgrammeRoom]:
    """The brief's room counts as individual rooms (all mandatory)."""
    rooms: list[ProgrammeRoom] = []
    numbers: Counter[str] = Counter()

    def add(room_type: RoomType, name: str, **extra: object) -> ProgrammeRoom:
        key = room_type.value if room_type is not RoomType.OTHER else "custom"
        numbers[key] += 1
        room = ProgrammeRoom.model_validate(
            {
                # "Bedroom 2" is bedroom-2: the master bedroom is bedroom 1.
                "id": f"{key}-{numbers[key] + (key == 'bedroom')}",
                "type": room_type,
                "name": name,
                "priority": Priority.MANDATORY,
                "source": Source.BRIEF,
                "sizes": [],
                "placements": [],
                **extra,
            }
        )
        rooms.append(room)
        return room

    def numbered(base: str, index: int, total: int) -> str:
        return base if total == 1 else f"{base} {index + 1}"

    for i in range(brief.living_rooms):
        add(
            RoomType.LIVING,
            numbered("Living room", i, brief.living_rooms),
            includes_dining=brief.dining is DiningArrangement.WITH_LIVING and i == 0,
        )
    if brief.dining is DiningArrangement.SEPARATE:
        add(RoomType.DINING, "Dining")
    for i in range(brief.kitchen.count):
        add(
            RoomType.KITCHEN,
            numbered("Kitchen", i, brief.kitchen.count),
            kitchen_style=brief.kitchen.style,
            includes_dining=brief.dining is DiningArrangement.WITH_KITCHEN and i == 0,
        )
    bedrooms: list[ProgrammeRoom] = []
    for i in range(brief.bedrooms):
        if i == 0:
            bedrooms.append(add(RoomType.MASTER_BEDROOM, "Master bedroom"))
        else:
            bedrooms.append(add(RoomType.BEDROOM, f"Bedroom {i + 1}"))
    extras = {a.type: a.count for a in brief.additional_rooms}
    for room_type, label in (
        (RoomType.GUEST_BEDROOM, "Guest bedroom"),
        (RoomType.CHILDREN_BEDROOM, "Children's bedroom"),
    ):
        for i in range(extras.get(room_type, 0)):
            bedrooms.append(add(room_type, numbered(label, i, extras[room_type])))
    for i in range(brief.attached_bathrooms):
        owner = bedrooms[i]
        add(RoomType.BATHROOM, f"{owner.name} bathroom", attached_to=owner.id)
    common = brief.bathrooms - brief.attached_bathrooms
    for i in range(common):
        add(RoomType.BATHROOM, numbered("Common bathroom", i, common))
    for room_type, label in (
        (RoomType.TOILET, "Toilet"),
        (RoomType.POOJA, "Pooja room"),
        (RoomType.STUDY, "Study"),
        (RoomType.UTILITY, "Utility"),
        (RoomType.STORE, "Store"),
        (RoomType.FOYER, "Foyer"),
    ):
        for i in range(extras.get(room_type, 0)):
            add(room_type, numbered(label, i, extras[room_type]))
    for i in range(brief.balconies):
        add(RoomType.BALCONY, numbered("Balcony", i, brief.balconies))
    for custom in brief.custom_rooms:
        for i in range(custom.count):
            room = add(RoomType.OTHER, numbered(custom.name, i, custom.count))
            if custom.approx_area_sqm is not None:
                # The brief says "approximate": a target, never a minimum.
                room.sizes.append(
                    SizeTarget(
                        kind=SizeKind.TARGET_AREA_M2,
                        value=custom.approx_area_sqm,
                        priority=Priority.OPTIONAL,
                        source=Source.BRIEF,
                    )
                )
    parking = brief.parking
    if parking.cars or parking.two_wheelers:
        area = parking.cars * CAR_SPACE_M2 + parking.two_wheelers * TWO_WHEELER_SPACE_M2
        add(
            RoomType.PARKING,
            "Parking",
            sizes=[
                SizeTarget(
                    kind=SizeKind.MIN_AREA_M2,
                    value=round(area, 2),
                    priority=Priority.MANDATORY,
                    source=Source.PRACTICAL,
                ),
            ]
            + (
                [
                    SizeTarget(
                        kind=SizeKind.MIN_WIDTH_MM,
                        value=2700,
                        priority=Priority.MANDATORY,
                        source=Source.PRACTICAL,
                    )
                ]
                if parking.cars
                else []
            ),
            placements=[
                LevelPlacement(levels=[0], priority=Priority.MANDATORY, source=Source.PRACTICAL)
            ],
        )
    return rooms


def _apply_sizes(rooms: list[ProgrammeRoom], prefs: DesignPreferences, issues: _Issues) -> None:
    by_type = {p.room_type: p for p in prefs.sizes}
    present = {r.type for r in rooms}
    for pref in prefs.sizes:
        if pref.room_type not in present:
            issues.add(
                "preference.unknown_room",
                Severity.WARNING,
                f"A size is given for {pref.room_type.value} rooms, but the brief has none; "
                "it is ignored (no room is added).",
                pref.room_type.value,
            )
            continue
        firm = pref.priority is Priority.MANDATORY
        lo = pref.min_area_m2
        if pref.min_width_mm is not None and pref.max_area_m2 is not None:
            lo = max(lo or 0, (pref.min_width_mm / 1000) ** 2)
        for low, label in ((lo, "minimum"), (pref.target_area_m2, "target")):
            if low is not None and pref.max_area_m2 is not None and low > pref.max_area_m2:
                issues.conflict(
                    "size.inconsistent",
                    firm,
                    f"{pref.room_type.value}: the {label} area ({low:.1f} m²) is above the "
                    f"maximum ({pref.max_area_m2:.1f} m²).",
                    pref.room_type.value,
                )
        if (
            pref.target_area_m2 is not None
            and pref.min_area_m2 is not None
            and pref.target_area_m2 < pref.min_area_m2
        ):
            issues.conflict(
                "size.inconsistent",
                firm,
                f"{pref.room_type.value}: the target area is below the minimum.",
                pref.room_type.value,
            )
    for room in rooms:
        stated = {t.kind for t in room.sizes}
        pref = by_type.get(room.type)
        if pref is not None:
            for kind, value in (
                (SizeKind.MIN_WIDTH_MM, pref.min_width_mm),
                (SizeKind.MIN_AREA_M2, pref.min_area_m2),
                (SizeKind.TARGET_AREA_M2, pref.target_area_m2),
                (SizeKind.MAX_AREA_M2, pref.max_area_m2),
            ):
                if value is None:
                    continue
                practical = [
                    t for t in room.sizes if t.kind is kind and t.source is Source.PRACTICAL
                ]
                # Keep the practical minimum; the user's value is added beside it.
                if (
                    practical
                    and kind in (SizeKind.MIN_AREA_M2, SizeKind.MIN_WIDTH_MM)
                    and value < practical[0].value
                ):
                    issues.add(
                        "size.below_practical",
                        Severity.WARNING,
                        f"{room.name}: the {kind.value} given ({value:g}) is below what "
                        f"the requested vehicles need ({practical[0].value:g}).",
                        room.id,
                    )
                room.sizes.append(
                    SizeTarget(
                        kind=kind, value=value, priority=pref.priority, source=Source.PREFERENCE
                    )
                )
                stated.add(kind)
        defaults = PLANNING_DEFAULTS.get(room.planning_type)
        if defaults is not None:
            width, min_area, target = defaults
            for kind, value in (
                (SizeKind.MIN_WIDTH_MM, width),
                (SizeKind.MIN_AREA_M2, min_area),
                (SizeKind.TARGET_AREA_M2, target),
            ):
                if kind not in stated:
                    room.sizes.append(
                        SizeTarget(
                            kind=kind,
                            value=value,
                            priority=Priority.OPTIONAL,
                            source=Source.DEFAULT,
                        )
                    )
        room.sizes.sort(key=lambda t: (list(SizeKind).index(t.kind), t.source.value))


def _apply_floors(
    rooms: list[ProgrammeRoom], prefs: DesignPreferences, levels: list[int], issues: _Issues
) -> None:
    present = {r.type for r in rooms}
    for pref in prefs.floors:
        if pref.room_type not in present:
            issues.add(
                "preference.unknown_room",
                Severity.WARNING,
                f"A floor is given for {pref.room_type.value} rooms, but the brief has none; "
                "it is ignored.",
                pref.room_type.value,
            )
            continue
        firm = pref.priority is Priority.MANDATORY
        valid = [lv for lv in pref.levels if lv in levels]
        unknown = [lv for lv in pref.levels if lv not in levels]
        if unknown:
            issues.conflict(
                "preference.unknown_level",
                firm and not valid,
                f"{pref.room_type.value}: level(s) {unknown} are not floors of this project.",
                pref.room_type.value,
            )
        if not valid:
            continue
        for room in rooms:
            if room.type is not pref.room_type:
                continue
            for other in room.placements:
                if not set(other.levels) & set(valid):
                    issues.conflict(
                        "floor.conflict",
                        firm and other.priority is Priority.MANDATORY,
                        f"{room.name}: preferred level(s) {valid} exclude level(s) "
                        f"{other.levels} required because it is {other.source.value}.",
                        room.id,
                    )
            room.placements.append(
                LevelPlacement(levels=valid, priority=pref.priority, source=Source.PREFERENCE)
            )


def _relations(
    rooms: list[ProgrammeRoom], prefs: list[AdjacencyPreference], issues: _Issues
) -> list[RelationTarget]:
    counts = Counter(r.type for r in rooms)
    kept: list[RelationTarget] = []
    for pref in prefs:
        missing = [t.value for t in (pref.room_type, pref.other_type) if not counts[t]]
        if missing:
            issues.add(
                "preference.unknown_room",
                Severity.WARNING,
                f"An adjacency preference names {', '.join(sorted(set(missing)))}, which the brief "
                "does not include; it is ignored.",
                *sorted(set(missing)),
            )
            continue
        if pref.room_type is pref.other_type and counts[pref.room_type] < 2:
            issues.add(
                "preference.needs_two_rooms",
                Severity.WARNING,
                f"{pref.room_type.value} {pref.relation.value} {pref.room_type.value} needs at "
                "least two such rooms; it is ignored.",
                pref.room_type.value,
            )
            continue
        kept.append(
            RelationTarget(
                room_type=pref.room_type,
                other_type=pref.other_type,
                relation=pref.relation,
                priority=pref.priority,
                source=Source.PREFERENCE,
            )
        )
    for i, one in enumerate(kept):
        for two in kept[i + 1 :]:
            same_pair = {one.room_type, one.other_type} == {two.room_type, two.other_type}
            if same_pair and (one.relation is Relation.APART) != (two.relation is Relation.APART):
                issues.conflict(
                    "adjacency.contradictory",
                    one.priority is Priority.MANDATORY and two.priority is Priority.MANDATORY,
                    f"{one.room_type.value} and {one.other_type.value} are asked to be both "
                    f"'{one.relation.value}' and '{two.relation.value}'.",
                    one.room_type.value,
                    one.other_type.value,
                )
    return kept


def _known_types(
    rooms: list[ProgrammeRoom], types: list[RoomType], what: str, issues: _Issues
) -> list[RoomType]:
    present = {r.type for r in rooms}
    for t in types:
        if t not in present:
            issues.add(
                "preference.unknown_room",
                Severity.WARNING,
                f"A {what} preference names {t.value}, which the brief does not include; "
                "it is ignored for that room type.",
                t.value,
            )
    return [t for t in types if t in present]


def _construction(limit: ConstructionLimit | None) -> list[ConstructionCap]:
    if limit is None:
        return []
    caps: list[ConstructionCap] = []
    if limit.max_built_up_area_m2 is not None:
        caps.append(
            ConstructionCap(
                max_built_up_area_m2=limit.max_built_up_area_m2,
                priority=limit.priority,
                derivation="maximum built-up area given",
            )
        )
    if limit.budget_amount is not None and limit.cost_per_m2 is not None:
        currency = f" {limit.currency}" if limit.currency else ""
        caps.append(
            ConstructionCap(
                max_built_up_area_m2=round(limit.budget_amount / limit.cost_per_m2, 2),
                priority=limit.priority,
                derivation=(
                    f"budget {limit.budget_amount:g}{currency} / cost {limit.cost_per_m2:g}"
                    f"{currency} per m² (the user's rate; ArchNova does not estimate costs)"
                ),
            )
        )
    return caps


def _min_area(room: ProgrammeRoom, *, mandatory_only: bool) -> float:
    lows = [
        t.value
        for t in room.sizes
        if t.kind is SizeKind.MIN_AREA_M2
        and (not mandatory_only or t.priority is Priority.MANDATORY)
    ]
    if mandatory_only:
        widths = [
            t.value
            for t in room.sizes
            if t.kind is SizeKind.MIN_WIDTH_MM and t.priority is Priority.MANDATORY
        ]
        lows += [(w / 1000) ** 2 for w in widths]  # a room is at least as deep as it is wide
        return max(lows, default=0.0)
    # Estimate: the largest stated minimum (practical, brief or user), else the default.
    stated = [
        t.value
        for t in room.sizes
        if t.kind is SizeKind.MIN_AREA_M2 and t.source is not Source.DEFAULT
    ]
    return max(stated) if stated else min(lows, default=0.0)


def _target_area(room: ProgrammeRoom) -> float:
    for source in (Source.PREFERENCE, Source.BRIEF, Source.DEFAULT):
        values = [
            t.value for t in room.sizes if t.kind is SizeKind.TARGET_AREA_M2 and t.source is source
        ]
        if values:
            return max(values[0], _min_area(room, mandatory_only=False))
    return _min_area(room, mandatory_only=False)


def normalize_requirements(request: NormalizeRequest) -> Programme:
    brief = request.requirements
    prefs = request.preferences
    floors = request.floors
    levels = [f.level for f in floors]
    issues = _Issues()

    rooms = _rooms(brief)
    _apply_sizes(rooms, prefs, issues)
    _apply_floors(rooms, prefs, levels, issues)
    relations = _relations(rooms, prefs.adjacency, issues)
    daylight = [
        p.model_copy(update={"room_types": kept})
        for p in prefs.daylight
        if (kept := _known_types(rooms, p.room_types, "daylight", issues))
    ]

    multi = len(levels) > 1
    if multi and brief.staircase is StaircaseKind.NONE:
        issues.add(
            "staircase.missing",
            Severity.ERROR,
            f"The project has {len(levels)} floors but the brief asks for no staircase; "
            "the upper floors could not be reached.",
        )
    staircase = StaircaseNeed(
        kind=brief.staircase,
        required=multi and brief.staircase is not StaircaseKind.NONE,
        levels=levels if multi else [],
    )

    accessibility = prefs.accessibility
    if accessibility is not None and accessibility.bedroom_on_entrance_floor:
        bedrooms = [r for r in rooms if r.type in BEDROOM_TYPES]
        if not bedrooms:
            issues.add(
                "accessibility.no_bedroom",
                Severity.WARNING,
                "A bedroom on the entrance floor is asked for, but the brief has no bedrooms.",
            )
        elif all(
            any(p.priority is Priority.MANDATORY and 0 not in p.levels for p in r.placements)
            for r in bedrooms
        ):
            issues.conflict(
                "accessibility.bedroom_floor",
                accessibility.priority is Priority.MANDATORY,
                "A bedroom on the entrance floor is asked for, but every bedroom is required "
                "on another floor.",
                *(r.id for r in bedrooms),
            )

    vastu = prefs.vastu
    if not vastu.enabled and (vastu.placements or vastu.entrance):
        issues.add(
            "vastu.disabled",
            Severity.WARNING,
            "Vastu direction preferences were given but Vastu is not enabled; they are ignored.",
        )
        vastu = VastuPreferences()
    elif vastu.enabled:
        kept_types = set(
            _known_types(rooms, [p.room_type for p in vastu.placements], "Vastu", issues)
        )
        vastu = vastu.model_copy(
            update={"placements": [p for p in vastu.placements if p.room_type in kept_types]}
        )
        issues.add(
            "vastu.user_preferences_only",
            Severity.INFO,
            "Vastu guidance here is only the direction preferences you gave. ArchNova does "
            "not yet ship sourced Vastu rules, and Vastu is not a safety or regulatory standard.",
        )
        if request.site is not None and request.site.north_angle_deg == 0:
            issues.add(
                "vastu.check_north",
                Severity.INFO,
                "The plot's north angle is 0° (plan up = true north). Directions depend on it; "
                "check it before relying on direction preferences.",
            )

    if brief.notes.strip():
        issues.add(
            "notes.not_interpreted",
            Severity.INFO,
            "The free-text notes are kept but not interpreted: no AI provider is configured. "
            "Add them as structured preferences to have them used.",
        )

    if any(lv < 0 for lv in levels):
        issues.add(
            "floors.basement_not_counted",
            Severity.INFO,
            "Basement levels are not counted in the floor-area capacity.",
        )
    above = [lv for lv in levels if lv >= 0]
    constraints = request.constraints
    if (
        constraints is not None
        and constraints.max_floors is not None
        and len(above) > constraints.max_floors
    ):
        issues.add(
            "floors.exceed_limit",
            Severity.ERROR,
            f"The project has {len(above)} floors at or above ground; the limit is "
            f"{constraints.max_floors}.",
        )

    stair_area = STAIR_AREA_M2 * len(above) if staircase.required else 0.0
    mandatory_min = sum(_min_area(r, mandatory_only=True) for r in rooms)
    estimated_min = sum(_min_area(r, mandatory_only=False) for r in rooms) + stair_area
    target = sum(_target_area(r) for r in rooms) + stair_area
    footprint: float | None = None
    capacity: float | None = None
    if request.site is not None:
        site = analyze_site(request.site, constraints)
        buildable = site.buildable
        if buildable.status is not BuildableStatus.OK:
            issues.add(
                "site.no_buildable_area",
                Severity.ERROR,
                f"The plot has no buildable area ({buildable.status.value}); see the site "
                "analysis for the reason.",
            )
            footprint = capacity = 0.0
        else:
            footprint = buildable.max_footprint_mm2 / 1e6
            capacity = footprint * len(above)
            if buildable.max_total_floor_area_mm2 is not None:
                capacity = min(capacity, buildable.max_total_floor_area_mm2 / 1e6)
        if buildable.status is not BuildableStatus.OK:
            pass  # one cause, one error: site.no_buildable_area above
        elif mandatory_min > capacity:
            issues.add(
                "area.insufficient",
                Severity.ERROR,
                f"The mandatory minimum room areas ({mandatory_min:.1f} m²) exceed the floor "
                f"area available ({capacity:.1f} m²).",
            )
        elif estimated_min > capacity:
            issues.add(
                "area.tight",
                Severity.WARNING,
                f"At their smallest sizes the rooms need about {estimated_min:.1f} m², more "
                f"than the {capacity:.1f} m² available, before walls and circulation.",
            )
        parking_rooms = [r.id for r in rooms if r.type is RoomType.PARKING]
        if parking_rooms and not request.site.roads:
            issues.add(
                "parking.no_road",
                Severity.WARNING,
                "Parking is requested but the plot has no road frontage set.",
                *parking_rooms,
            )
    construction = _construction(prefs.construction)
    for cap in construction:
        if mandatory_min > cap.max_built_up_area_m2:
            issues.conflict(
                "area.exceeds_construction_limit",
                cap.priority is Priority.MANDATORY,
                f"The mandatory minimum room areas ({mandatory_min:.1f} m²) exceed the "
                f"construction limit ({cap.max_built_up_area_m2:.1f} m², {cap.derivation}).",
            )
        elif estimated_min > cap.max_built_up_area_m2:
            issues.add(
                "area.tight",
                Severity.WARNING,
                f"At their smallest sizes the rooms need about {estimated_min:.1f} m², more "
                f"than the construction limit ({cap.max_built_up_area_m2:.1f} m²).",
            )

    order = {Severity.ERROR: 0, Severity.WARNING: 1, Severity.INFO: 2}
    ordered = sorted(issues.items, key=lambda i: (order[i.severity], i.code, i.message))
    return Programme(
        generator_version=GENERATOR_VERSION,
        floors=floors,
        rooms=rooms,
        staircase=staircase,
        relations=relations,
        daylight=daylight,
        accessibility=accessibility,
        privacy=prefs.privacy,
        vastu=vastu,
        construction=construction,
        area=AreaSummary(
            mandatory_min_area_m2=round(mandatory_min, 2),
            estimated_min_area_m2=round(estimated_min, 2),
            target_area_m2=round(target, 2),
            buildable_footprint_m2=None if footprint is None else round(footprint, 2),
            floor_area_capacity_m2=None if capacity is None else round(capacity, 2),
        ),
        notes=brief.notes,
        issues=ordered,
        feasible=not any(i.severity is Severity.ERROR for i in ordered),
    )

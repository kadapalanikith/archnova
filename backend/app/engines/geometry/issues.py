"""Validation results: one shape for every check the engine performs.

Each check is a *rule* registered in ``RULES`` with a stable identifier, a
category and a default severity, so the same problem is always reported the
same way. Categories keep different kinds of finding apart:

* ``geometry`` — the geometry itself is invalid or inconsistent (a fact).
* ``user_requirement`` — the design breaks something the user entered:
  setbacks, limits, minimum room sizes, the brief.
* ``design`` — an architectural design concern (circulation, short wall
  piers). Some use ArchNova defaults, which are adjustable and say so.
* ``regulation`` — a limit the user marked as coming from a regulation.
  ArchNova only compares against the value entered; it does not know or
  verify any jurisdiction's rules.
* ``structural`` — continuity observations (overhangs, unsupported
  load-bearing walls). These are prompts for an engineer, never an
  engineering check.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable, Sequence
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from app.schemas.design.models import Point

ENGINE_VERSION = "1.0.0"

DISCLAIMER = (
    "Geometric validation only. ArchNova checks the geometry and the limits you "
    "entered. It does not know or check any jurisdiction's building regulations, "
    "and its results are not architectural or structural approval. Have the "
    "design reviewed by a licensed architect and a structural engineer."
)


class EngineModel(BaseModel):
    """Base for engine results: camelCase JSON like the design schema."""

    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        extra="forbid",
        serialize_by_alias=True,
    )


class Severity(StrEnum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


_SEVERITY_ORDER = {Severity.ERROR: 0, Severity.WARNING: 1, Severity.INFO: 2}


class IssueCategory(StrEnum):
    GEOMETRY = "geometry"
    USER_REQUIREMENT = "user_requirement"
    DESIGN = "design"
    REGULATION = "regulation"
    STRUCTURAL = "structural"


class Basis(StrEnum):
    """Where a rule's threshold comes from."""

    GEOMETRIC_FACT = "geometric_fact"
    USER_INPUT = "user_input"
    ARCHNOVA_DEFAULT = "archnova_default"


class ElementKind(StrEnum):
    SITE = "site"
    PLOT_EDGE = "plot_edge"
    RESTRICTION = "restriction"
    BUILDING = "building"
    FLOOR = "floor"
    ROOM = "room"
    WALL = "wall"
    OPENING = "opening"
    STAIRCASE = "staircase"
    FURNITURE = "furniture"


class ElementRef(EngineModel):
    kind: ElementKind
    id: str
    floor_id: str | None = None


class Measurement(EngineModel):
    name: str
    value: float
    unit: str = Field(description="mm, mm2, m2, deg, ratio, count")


class Rule(EngineModel):
    id: str
    category: IssueCategory
    severity: Severity
    basis: Basis
    title: str
    description: str


class Issue(EngineModel):
    id: str = Field(description="Stable for the same rule and elements; used to diff reports.")
    rule_id: str
    severity: Severity
    category: IssueCategory
    elements: list[ElementRef]
    message: str
    measurements: list[Measurement] = Field(default_factory=list[Measurement])
    suggestion: str | None = None
    location: Point | None = Field(default=None, description="Where to show a marker, if any.")


class ValidationSummary(EngineModel):
    errors: int
    warnings: int
    infos: int
    by_category: dict[str, int]


class ValidationReport(EngineModel):
    engine_version: str = ENGINE_VERSION
    geometry_valid: bool = Field(
        description="No geometry errors. Says nothing about regulations or structure."
    )
    summary: ValidationSummary
    issues: list[Issue]
    disclaimer: str = DISCLAIMER


# --------------------------------------------------------------------------
# Rule catalogue
# --------------------------------------------------------------------------

_G, _U, _D, _R, _S = (
    IssueCategory.GEOMETRY,
    IssueCategory.USER_REQUIREMENT,
    IssueCategory.DESIGN,
    IssueCategory.REGULATION,
    IssueCategory.STRUCTURAL,
)
_E, _W, _I = Severity.ERROR, Severity.WARNING, Severity.INFO
_FACT, _USER, _DEFAULT = Basis.GEOMETRIC_FACT, Basis.USER_INPUT, Basis.ARCHNOVA_DEFAULT

_LIMIT_NOTE = (
    " Category is 'regulation' when the limits are marked as coming from a "
    "regulation, otherwise 'user_requirement'; either way only the entered value is used."
)

_RULE_ROWS: list[tuple[str, IssueCategory, Severity, Basis, str, str]] = [
    # --- plot and buildable area ---
    (
        "plot.self_intersecting",
        _G,
        _E,
        _FACT,
        "Plot boundary crosses itself",
        "Two edges of the plot boundary cross or touch. Areas and setbacks cannot be computed.",
    ),
    (
        "plot.collinear_vertex",
        _G,
        _I,
        _FACT,
        "Redundant plot corner",
        "A plot corner lies on the straight line between its neighbours.",
    ),
    (
        "site.duplicate_road",
        _G,
        _W,
        _FACT,
        "Road listed twice",
        "The same plot edge is listed as a road more than once.",
    ),
    (
        "setback.exceeds_plot_depth",
        _U,
        _E,
        _USER,
        "Setback deeper than the plot",
        "A setback is at least as deep as the plot measured from that edge.",
    ),
    (
        "setback.opposite_exceed_width",
        _U,
        _E,
        _USER,
        "Opposite setbacks use the whole plot",
        "Setbacks on two parallel, opposite edges add up to at least the distance between them.",
    ),
    (
        "buildable.empty",
        _U,
        _E,
        _USER,
        "No buildable area",
        "After setbacks and restrictions nothing of the plot is left to build on.",
    ),
    (
        "buildable.disconnected",
        _G,
        _W,
        _FACT,
        "Buildable area is split",
        "Setbacks split the buildable area into separate regions.",
    ),
    (
        "buildable.narrow",
        _D,
        _W,
        _DEFAULT,
        "Narrow buildable region",
        "A buildable region is narrower than the usable-width threshold "
        "(ArchNova default, adjustable with minUsableWidthMm).",
    ),
    (
        "restriction.outside_plot",
        _G,
        _W,
        _FACT,
        "Restriction outside the plot",
        "A user restriction zone lies partly or wholly outside the plot.",
    ),
    # --- rooms ---
    (
        "room.self_intersecting",
        _G,
        _E,
        _FACT,
        "Room boundary crosses itself",
        "Two edges of a room boundary cross or touch.",
    ),
    (
        "room.outside_plot",
        _G,
        _E,
        _FACT,
        "Room outside the plot",
        "Part of the room lies outside the plot boundary.",
    ),
    (
        "room.outside_buildable",
        _U,
        _E,
        _USER,
        "Room inside a setback",
        "Part of the room lies outside the buildable area (setbacks or restrictions). "
        "Reported as info for gardens and open parking.",
    ),
    (
        "room.overlap",
        _G,
        _E,
        _FACT,
        "Rooms overlap",
        "Two rooms on the same floor cover the same area.",
    ),
    (
        "room.no_clear_space",
        _G,
        _E,
        _FACT,
        "Walls fill the room",
        "Half the thickness of the surrounding walls leaves no clear floor area.",
    ),
    (
        "room.min_dimension",
        _U,
        _E,
        _USER,
        "Room below a minimum size",
        "A room is smaller than a minimum supplied with the request (by the user, or "
        "from a regulation the user cited).",
    ),
    (
        "room.edge_without_wall",
        _D,
        _W,
        _FACT,
        "Room side without a wall",
        "Part of a room boundary has no wall. Info when the side opens onto another room "
        "(open plan) or the room is an open space.",
    ),
    (
        "room.no_access",
        _D,
        _W,
        _FACT,
        "Room without a way in",
        "An enclosed room has no door, passage or open side.",
    ),
    (
        "circulation.unreachable",
        _D,
        _W,
        _FACT,
        "Room cannot be reached",
        "No route of doors, passages, open sides and stairs leads to the room from an entrance.",
    ),
    (
        "circulation.no_entrance",
        _D,
        _W,
        _FACT,
        "No entrance",
        "The ground floor has rooms but no door or opening to the outside.",
    ),
    # --- walls ---
    (
        "wall.outside_plot",
        _G,
        _E,
        _FACT,
        "Wall outside the plot",
        "Part of the wall's footprint (including its thickness) lies outside the plot.",
    ),
    (
        "wall.outside_buildable",
        _U,
        _E,
        _USER,
        "Wall inside a setback",
        "Part of the wall's footprint, measured to its outer face, lies outside the "
        "buildable area.",
    ),
    (
        "wall.crossing",
        _G,
        _E,
        _FACT,
        "Walls cross without a junction",
        "Two wall centrelines cross away from their ends. Split them at the crossing.",
    ),
    (
        "wall.collinear_overlap",
        _G,
        _E,
        _FACT,
        "Walls overlap",
        "Two walls lie on the same line and overlap (a duplicated wall).",
    ),
    (
        "wall.footprint_overlap",
        _G,
        _E,
        _FACT,
        "Wall bodies collide",
        "The bodies of two walls that are not joined overlap.",
    ),
    (
        "wall.free_end",
        _D,
        _W,
        _FACT,
        "Wall end not connected",
        "A wall end does not meet another wall.",
    ),
    (
        "wall.not_on_room_boundary",
        _D,
        _W,
        _FACT,
        "Wall not on a room boundary",
        "Room boundaries follow wall centrelines, but this wall is not on any room boundary.",
    ),
    (
        "wall.kind_mismatch",
        _D,
        _W,
        _FACT,
        "Wall kind does not match its sides",
        "An exterior wall has rooms on both sides, or an interior wall faces the outside.",
    ),
    # --- openings ---
    (
        "opening.missing_wall",
        _G,
        _E,
        _FACT,
        "Opening without its wall",
        "The opening's wall does not exist on the opening's floor.",
    ),
    (
        "opening.beyond_wall",
        _G,
        _E,
        _FACT,
        "Opening runs past its wall",
        "The opening extends beyond the end of its wall.",
    ),
    (
        "opening.taller_than_wall",
        _G,
        _E,
        _FACT,
        "Opening taller than its wall",
        "Sill height plus opening height exceeds the wall height.",
    ),
    (
        "opening.overlap",
        _G,
        _E,
        _FACT,
        "Openings overlap",
        "Two openings in the same wall overlap.",
    ),
    (
        "opening.at_junction",
        _G,
        _E,
        _FACT,
        "Opening cuts into a joining wall",
        "The opening overlaps the body of another wall that joins its wall.",
    ),
    (
        "opening.short_wall_segment",
        _D,
        _W,
        _DEFAULT,
        "Very short wall pier",
        "A piece of wall between openings, or between an opening and a wall end or "
        "junction, is shorter than the minimum (ArchNova default, adjustable with "
        "minWallSegmentMm).",
    ),
    (
        "opening.door_to_void",
        _D,
        _W,
        _FACT,
        "Door opens onto nothing",
        "A door or passage on an upper floor leads outside the building.",
    ),
    (
        "opening.window_on_interior_wall",
        _D,
        _I,
        _FACT,
        "Window between two rooms",
        "A window is in a wall with rooms on both sides (borrowed light).",
    ),
    (
        "opening.main_entrance_not_exterior",
        _D,
        _W,
        _FACT,
        "Main entrance not to the outside",
        "The door marked as main entrance does not lead outside on the ground floor.",
    ),
    # --- floors and stairs ---
    (
        "stair.target_missing",
        _G,
        _E,
        _FACT,
        "Stair leads to a missing floor",
        "The staircase leads to a level that does not exist.",
    ),
    (
        "stair.skips_level",
        _D,
        _W,
        _FACT,
        "Stair skips a floor",
        "The staircase connects levels that are not next to each other.",
    ),
    (
        "stair.riser_mismatch",
        _D,
        _W,
        _FACT,
        "Risers do not divide the rise",
        "The floor-to-floor rise is not a whole number of the given riser height.",
    ),
    (
        "stair.does_not_fit",
        _G,
        _E,
        _FACT,
        "Stair does not fit its footprint",
        "The flights needed for the rise (risers, treads, width) do not fit the stair "
        "footprint. Exact for straight stairs; approximate (warning) for other types.",
    ),
    (
        "stair.overlaps_room",
        _D,
        _W,
        _FACT,
        "Stair overlaps a room",
        "The stair footprint overlaps a room that is not a staircase.",
    ),
    (
        "stair.arrival_blocked",
        _D,
        _W,
        _FACT,
        "Stair rises into a room",
        "On the level the stair reaches, its footprint is covered by a room that is not a "
        "staircase, so there is no opening in the floor.",
    ),
    (
        "floor.no_stairs",
        _D,
        _W,
        _FACT,
        "No stairs between floors",
        "The building has several floors with rooms but no staircases.",
    ),
    (
        "floor.unreachable",
        _D,
        _W,
        _FACT,
        "Floor cannot be reached by stairs",
        "No chain of staircases connects this floor to the ground floor.",
    ),
    ("floor.empty", _D, _I, _FACT, "Floor has no rooms", "The floor has no rooms yet."),
    (
        "structure.overhang",
        _S,
        _W,
        _FACT,
        "Floor area without a floor beneath",
        "Part of this floor is not above the floor below (an overhang or cantilever). "
        "Needs a structural engineer; ArchNova performs no structural analysis.",
    ),
    (
        "structure.unsupported_load_bearing_wall",
        _S,
        _W,
        _FACT,
        "Load-bearing wall with nothing beneath",
        "A wall marked load-bearing has no wall directly below it on the floor beneath. "
        "Needs a structural engineer; ArchNova performs no structural analysis.",
    ),
    # --- user limits ---
    (
        "limit.max_floors",
        _U,
        _E,
        _USER,
        "More floors than the limit",
        "Floors at or above ground exceed constraints.maxFloors." + _LIMIT_NOTE,
    ),
    (
        "limit.max_height",
        _U,
        _E,
        _USER,
        "Taller than the height limit",
        "Building height (ground to top of the roof parapet or eaves) exceeds "
        "constraints.maxHeightMm." + _LIMIT_NOTE,
    ),
    (
        "limit.ground_coverage",
        _U,
        _E,
        _USER,
        "Ground coverage above the limit",
        "Covered footprint divided by plot area exceeds constraints.maxGroundCoverageRatio."
        + _LIMIT_NOTE,
    ),
    (
        "limit.floor_area_ratio",
        _U,
        _E,
        _USER,
        "Floor area ratio above the limit",
        "Total enclosed floor area divided by plot area exceeds "
        "constraints.maxFloorAreaRatio." + _LIMIT_NOTE,
    ),
    # --- brief ---
    (
        "programme.room_count",
        _U,
        _W,
        _USER,
        "Design differs from the brief",
        "The design has fewer rooms of a kind than the project's requirements ask for.",
    ),
    # --- furniture ---
    (
        "furniture.outside_room",
        _G,
        _W,
        _FACT,
        "Furniture outside its room",
        "A furniture item extends outside the room it belongs to.",
    ),
]

RULES: dict[str, Rule] = {
    row[0]: Rule(
        id=row[0], category=row[1], severity=row[2], basis=row[3], title=row[4], description=row[5]
    )
    for row in _RULE_ROWS
}


def make_issue(
    rule_id: str,
    elements: Sequence[ElementRef],
    message: str,
    *,
    measurements: Iterable[Measurement] = (),
    suggestion: str | None = None,
    location: Point | None = None,
    severity: Severity | None = None,
    category: IssueCategory | None = None,
    key: str = "",
) -> Issue:
    """Build an issue for a registered rule. ``key`` disambiguates several
    issues of one rule on the same elements (it feeds the stable id)."""
    rule = RULES[rule_id]
    refs = sorted(elements, key=lambda r: (r.kind.value, r.floor_id or "", r.id))
    digest_source = "|".join([rule_id, key, *(f"{r.kind}:{r.floor_id}:{r.id}" for r in refs)])
    issue_id = hashlib.sha1(digest_source.encode(), usedforsecurity=False).hexdigest()[:16]
    return Issue(
        id=issue_id,
        rule_id=rule_id,
        severity=severity or rule.severity,
        category=category or rule.category,
        elements=refs,
        message=message,
        measurements=list(measurements),
        suggestion=suggestion,
        location=location,
    )


def mm(name: str, value: float) -> Measurement:
    return Measurement(name=name, value=round(value, 1) + 0.0, unit="mm")


def mm2(name: str, value: float) -> Measurement:
    return Measurement(name=name, value=round(value) + 0.0, unit="mm2")


def ratio(name: str, value: float) -> Measurement:
    return Measurement(name=name, value=round(value, 6) + 0.0, unit="ratio")


def count(name: str, value: int) -> Measurement:
    return Measurement(name=name, value=float(value), unit="count")


def _sort_key(issue: Issue) -> tuple[int, str, str, str, str]:
    first = issue.elements[0] if issue.elements else None
    return (
        _SEVERITY_ORDER[issue.severity],
        issue.category.value,
        issue.rule_id,
        f"{first.floor_id or ''}:{first.id}" if first else "",
        issue.id,
    )


def build_report(issues: Iterable[Issue]) -> ValidationReport:
    ordered = sorted(issues, key=_sort_key)
    # Keep ids unique even if a check reported the same thing twice.
    seen: dict[str, int] = {}
    unique: list[Issue] = []
    for issue in ordered:
        n = seen.get(issue.id, 0)
        seen[issue.id] = n + 1
        unique.append(issue if n == 0 else issue.model_copy(update={"id": f"{issue.id}-{n + 1}"}))
    by_category: dict[str, int] = {c.value: 0 for c in IssueCategory}
    for issue in unique:
        by_category[issue.category.value] += 1
    return ValidationReport(
        geometry_valid=not any(
            i.severity is Severity.ERROR and i.category is IssueCategory.GEOMETRY for i in unique
        ),
        summary=ValidationSummary(
            errors=sum(i.severity is Severity.ERROR for i in unique),
            warnings=sum(i.severity is Severity.WARNING for i in unique),
            infos=sum(i.severity is Severity.INFO for i in unique),
            by_category=by_category,
        ),
        issues=unique,
    )

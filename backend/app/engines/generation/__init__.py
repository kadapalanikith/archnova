"""Floor-plan generation (Phase 5): requirements → programme → layouts.

Deterministic and pure like the geometry engine; the LLM layer (later
milestone) only proposes inputs and never writes geometry.
"""

from app.engines.generation.preferences import (
    AccessibilityPreference,
    AdjacencyPreference,
    ConstructionLimit,
    DaylightNeed,
    DaylightPreference,
    DesignPreferences,
    Direction,
    DirectionPreference,
    EntrancePreference,
    FloorPreference,
    Priority,
    Relation,
    SizePreference,
    VastuPreferences,
)
from app.engines.generation.programme import (
    GENERATOR_VERSION,
    PLANNING_DEFAULTS,
    CombinedType,
    NormalizeRequest,
    PlanningType,
    Programme,
    ProgrammeIssue,
    ProgrammeRoom,
    SizeKind,
    Source,
    normalize_requirements,
)

__all__ = [
    "GENERATOR_VERSION",
    "PLANNING_DEFAULTS",
    "AccessibilityPreference",
    "AdjacencyPreference",
    "CombinedType",
    "ConstructionLimit",
    "DaylightNeed",
    "DaylightPreference",
    "DesignPreferences",
    "Direction",
    "DirectionPreference",
    "EntrancePreference",
    "FloorPreference",
    "NormalizeRequest",
    "PlanningType",
    "Priority",
    "Programme",
    "ProgrammeIssue",
    "ProgrammeRoom",
    "Relation",
    "SizeKind",
    "SizePreference",
    "Source",
    "VastuPreferences",
    "normalize_requirements",
]

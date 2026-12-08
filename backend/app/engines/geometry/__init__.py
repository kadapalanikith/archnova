"""ArchNova geometry engine (Phase 4).

Deterministic, provider-independent computational geometry over the
canonical design document (schema 1.0.0, millimetres). Used by the API
today, and by the layout generator (Phase 5), 2D editor (Phase 6), 3D
renderer (Phase 9) and AI tools (Phase 8) through the same functions.

Public entry points:

* ``analyze_site`` — plot geometry and buildable area for a ``Site``.
* ``analyze_design`` — full derived geometry and validation of a design.
* ``apply_operations`` — validated, atomic, undoable edits.
* ``RULES`` — the catalogue of every check the engine can report.

See docs/ARCHITECTURE.md (ADR-021…024) and docs/DESIGN_SCHEMA.md.
"""

from app.engines.geometry.analysis import (
    MAX_ELEMENTS,
    MAX_VERTICES,
    DesignTooLargeError,
    analyze_design,
)
from app.engines.geometry.issues import (
    DISCLAIMER,
    ENGINE_VERSION,
    RULES,
    Issue,
    IssueCategory,
    Rule,
    Severity,
    ValidationReport,
)
from app.engines.geometry.models import (
    AnalysisOptions,
    DesignAnalysis,
    RestrictionZone,
    RoomDimensionRule,
    SiteAnalysis,
)
from app.engines.geometry.operations import (
    Operation,
    OperationPolicy,
    OperationResult,
    apply_operations,
)
from app.engines.geometry.site import (
    PlotShape,
    analyze_site,
    polygon_plot,
    rectangular_plot,
    tapered_plot,
)

__all__ = [
    "DISCLAIMER",
    "ENGINE_VERSION",
    "MAX_ELEMENTS",
    "MAX_VERTICES",
    "RULES",
    "AnalysisOptions",
    "DesignAnalysis",
    "DesignTooLargeError",
    "Issue",
    "IssueCategory",
    "Operation",
    "OperationPolicy",
    "OperationResult",
    "PlotShape",
    "RestrictionZone",
    "RoomDimensionRule",
    "Rule",
    "Severity",
    "SiteAnalysis",
    "ValidationReport",
    "analyze_design",
    "analyze_site",
    "apply_operations",
    "polygon_plot",
    "rectangular_plot",
    "tapered_plot",
]

"""Geometry engine endpoints.

Stateless endpoints take a document or site in the request and return the
engine's results; nothing is saved. Project-scoped endpoints analyse stored
data and follow the usual ownership rules (404 for other users' projects).
All require authentication: they are CPU work, not public content.
"""

import uuid
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Body
from pydantic import Field

from app.api.deps import CurrentPrincipal, ProjectServiceDep
from app.core.errors import UnprocessableError
from app.engines.geometry import (
    DISCLAIMER,
    ENGINE_VERSION,
    RULES,
    AnalysisOptions,
    DesignAnalysis,
    Operation,
    OperationPolicy,
    OperationResult,
    Rule,
    SiteAnalysis,
    analyze_design,
    analyze_site,
    apply_operations,
    polygon_plot,
    rectangular_plot,
    tapered_plot,
)
from app.schemas.common import APIModel
from app.schemas.design.models import Coordinate, DesignConstraints, LengthMm, Point, Site
from app.services.geometry import analyze_project_site, analyze_project_version, engine_limits
from app.services.projects import validate_design

MAX_OPERATIONS = 20

router = APIRouter(prefix="/geometry", tags=["geometry"])
project_router = APIRouter(prefix="/projects", tags=["geometry"])


class RulesOut(APIModel):
    engine_version: str
    disclaimer: str
    rules: list[Rule]


class CornerIn(APIModel):
    x: Coordinate
    y: Coordinate


class PlotShapeIn(APIModel):
    """Build a canonical plot boundary. Rectangle: widthMm, depthMm.
    Tapered: widthMm (front), rearWidthMm, depthMm, rearOffsetMm.
    Polygon: corners in either winding."""

    shape: Literal["rectangle", "tapered", "polygon"]
    width_mm: LengthMm | None = None
    depth_mm: LengthMm | None = None
    rear_width_mm: LengthMm | None = None
    rear_offset_mm: Coordinate = 0
    corners: list[CornerIn] | None = Field(default=None, min_length=3, max_length=512)


class PlotShapeOut(APIModel):
    boundary: list[Point] = Field(description="Counter-clockwise; use as site.boundary.")
    source_edges: list[int] = Field(
        description="For each boundary edge, the edge number in the order given."
    )
    edge_labels: list[str]
    reoriented: bool


class SiteAnalysisIn(APIModel):
    site: Site
    constraints: DesignConstraints = Field(default_factory=DesignConstraints)
    options: AnalysisOptions = Field(default_factory=AnalysisOptions)


class DesignAnalysisIn(APIModel):
    document: dict[str, Any]
    options: AnalysisOptions = Field(default_factory=AnalysisOptions)


class OperationsIn(APIModel):
    document: dict[str, Any]
    # Each operation can rebuild a floor's geometry, so the batch length is
    # capped as well as the design size (ADR-025). This reduces worst-case
    # work; it is not a time limit (20 ops on a design at the element budget
    # measured 3.5-7 s; on the large benchmark house ~0.55 s).
    operations: list[Operation] = Field(min_length=1, max_length=MAX_OPERATIONS)
    policy: OperationPolicy = OperationPolicy.ALLOW
    options: AnalysisOptions = Field(default_factory=AnalysisOptions)


@router.get("/rules", response_model=RulesOut)
def list_rules(_: CurrentPrincipal) -> RulesOut:
    """Every check the engine can report, with its category and basis."""
    return RulesOut(
        engine_version=ENGINE_VERSION,
        disclaimer=DISCLAIMER,
        rules=sorted(RULES.values(), key=lambda r: r.id),
    )


@router.post("/plot-shape", response_model=PlotShapeOut)
def build_plot_shape(body: PlotShapeIn, _: CurrentPrincipal) -> PlotShapeOut:
    try:
        if body.shape == "rectangle":
            if body.width_mm is None or body.depth_mm is None:
                raise ValueError("a rectangle needs widthMm and depthMm")
            shape = rectangular_plot(body.width_mm, body.depth_mm)
        elif body.shape == "tapered":
            if body.width_mm is None or body.depth_mm is None or body.rear_width_mm is None:
                raise ValueError("a tapered plot needs widthMm, rearWidthMm and depthMm")
            shape = tapered_plot(
                body.width_mm, body.rear_width_mm, body.depth_mm, body.rear_offset_mm
            )
        else:
            if body.corners is None:
                raise ValueError("a polygon plot needs corners")
            shape = polygon_plot([(c.x, c.y) for c in body.corners])
    except ValueError as exc:
        raise UnprocessableError(str(exc), code="invalid_plot") from exc
    return PlotShapeOut(
        boundary=[Point(x=x, y=y) for x, y in shape.boundary],
        source_edges=shape.source_edges,
        edge_labels=shape.labels,
        reoriented=shape.reoriented,
    )


@router.post("/site", response_model=SiteAnalysis)
def analyze_site_route(body: SiteAnalysisIn, _: CurrentPrincipal) -> SiteAnalysis:
    """Plot geometry (edges, sides, bearings) and the buildable area."""
    return analyze_site(body.site, body.constraints, body.options)


@router.post("/analyze", response_model=DesignAnalysis)
def analyze_design_route(body: DesignAnalysisIn, _: CurrentPrincipal) -> DesignAnalysis:
    """Derived geometry and validation report for a design document."""
    document = validate_design(body.document)
    with engine_limits():
        return analyze_design(document, body.options)


@router.post("/operations", response_model=OperationResult)
def apply_operations_route(body: OperationsIn, _: CurrentPrincipal) -> OperationResult:
    """Apply operations to a copy of the document (atomically). Always 200 for a
    well-formed request: ``status`` says whether the change was applied,
    rejected by the policy, or invalid (and the original document is returned)."""
    document = validate_design(body.document)
    with engine_limits():
        return apply_operations(
            document, list(body.operations), policy=body.policy, options=body.options
        )


@project_router.get("/{project_id}/site/analysis", response_model=SiteAnalysis)
def project_site_analysis(project_id: uuid.UUID, service: ProjectServiceDep) -> SiteAnalysis:
    """Plot geometry and buildable area of the project's saved site."""
    return analyze_project_site(service, project_id)


@project_router.get("/{project_id}/versions/{version_id}/analysis", response_model=DesignAnalysis)
def project_version_analysis(
    project_id: uuid.UUID,
    version_id: uuid.UUID,
    service: ProjectServiceDep,
) -> DesignAnalysis:
    """Analyse a saved design version. If the project has requirements, room
    counts are compared with them (``programme.room_count``)."""
    return analyze_project_version(service, project_id, version_id)


@project_router.post("/{project_id}/versions/{version_id}/analysis", response_model=DesignAnalysis)
def project_version_analysis_with_options(
    project_id: uuid.UUID,
    version_id: uuid.UUID,
    service: ProjectServiceDep,
    options: Annotated[AnalysisOptions, Body(embed=True)],
) -> DesignAnalysis:
    """As the GET, with analysis options (room minimums, restrictions, thresholds)."""
    return analyze_project_version(service, project_id, version_id, options)

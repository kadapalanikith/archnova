"""Geometry engine use-cases that need stored project data.

The engine itself (``app/engines/geometry``) never touches the database;
this service loads the inputs and calls it.
"""

import uuid
from collections.abc import Generator
from contextlib import contextmanager

from app.core.errors import NotFoundError, UnprocessableError
from app.engines.geometry import AnalysisOptions, DesignAnalysis, DesignTooLargeError, SiteAnalysis
from app.engines.geometry import analyze_design as engine_analyze_design
from app.engines.geometry import analyze_site as engine_analyze_site
from app.schemas.requirements import BuildingRequirements
from app.services.projects import ProjectService, site_out


@contextmanager
def engine_limits() -> Generator[None]:
    """Turn the engine's input-budget error into a 422 ``design_too_large``."""
    try:
        yield
    except DesignTooLargeError as exc:
        raise UnprocessableError(str(exc), code="design_too_large") from exc


def analyze_project_site(
    projects: ProjectService, project_id: uuid.UUID, options: AnalysisOptions | None = None
) -> SiteAnalysis:
    stored = projects.get_site(project_id)
    if stored is None:
        raise NotFoundError("This project has no site yet.", code="site_not_set")
    site = site_out(stored)
    return engine_analyze_site(site.site, site.constraints, options)


def analyze_project_version(
    projects: ProjectService,
    project_id: uuid.UUID,
    version_id: uuid.UUID,
    options: AnalysisOptions | None = None,
) -> DesignAnalysis:
    """Analyse a saved version; the project's brief (if any) is compared too."""
    _, _, document = projects.get_version(project_id, version_id)
    record = projects.get_requirements(project_id)
    brief = BuildingRequirements.model_validate(record.data) if record is not None else None
    with engine_limits():
        return engine_analyze_design(document, options, brief)

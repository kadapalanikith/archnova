import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.deps import ProjectServiceDep
from app.core.errors import NotFoundError
from app.models import DesignVersion, Project, ProjectStatus
from app.repositories.projects import list_owned_projects
from app.schemas.common import Page
from app.schemas.project import (
    FloorOut,
    FloorsIn,
    FloorsOut,
    ProjectCreate,
    ProjectDuplicate,
    ProjectOut,
    ProjectSort,
    ProjectUpdate,
    SiteIn,
    SiteOut,
    VersionCreate,
    VersionOut,
    VersionRestore,
    VersionSummary,
)
from app.schemas.requirements import RequirementsIn, RequirementsOut
from app.services.projects import project_out, requirements_out, site_out

router = APIRouter(prefix="/projects", tags=["projects"])

Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0, le=100_000)]


def _summary(project: Project, version: DesignVersion) -> VersionSummary:
    return VersionSummary(
        id=version.id,
        version_number=version.version_number,
        parent_version_id=version.parent_version_id,
        restored_from_version_id=version.restored_from_version_id,
        schema_version=version.schema_version,
        source=version.source,
        message=version.message,
        created_by=version.created_by,
        created_at=version.created_at,
        is_current=project.current_version_id == version.id,
    )


# --- projects -----------------------------------------------------------------


@router.get("", response_model=Page[ProjectOut])
def list_projects(
    service: ProjectServiceDep,
    limit: Limit = 20,
    offset: Offset = 0,
    status_filter: Annotated[ProjectStatus | None, Query(alias="status")] = None,
    q: Annotated[
        str | None, Query(max_length=120, description="Search name and description")
    ] = None,
    sort: ProjectSort = ProjectSort.UPDATED,
) -> Page[ProjectOut]:
    items, total = list_owned_projects(
        service.db,
        service.user.id,
        limit=limit,
        offset=offset,
        status=status_filter,
        search=q.strip() if q else None,
        sort=sort,
    )
    return Page(items=[project_out(p) for p in items], total=total, limit=limit, offset=offset)


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(body: ProjectCreate, service: ProjectServiceDep) -> ProjectOut:
    return project_out(service.create(body))


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(project_id: uuid.UUID, service: ProjectServiceDep) -> ProjectOut:
    return project_out(service.get(project_id))


@router.patch("/{project_id}", response_model=ProjectOut)
def update_project(
    project_id: uuid.UUID, body: ProjectUpdate, service: ProjectServiceDep
) -> ProjectOut:
    return project_out(service.update(project_id, body))


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: uuid.UUID, service: ProjectServiceDep) -> None:
    service.delete(project_id)


@router.post(
    "/{project_id}/duplicate", response_model=ProjectOut, status_code=status.HTTP_201_CREATED
)
def duplicate_project(
    project_id: uuid.UUID, body: ProjectDuplicate, service: ProjectServiceDep
) -> ProjectOut:
    return project_out(service.duplicate(project_id, body.name))


# --- site ---------------------------------------------------------------------


@router.get("/{project_id}/site", response_model=SiteOut)
def get_site(project_id: uuid.UUID, service: ProjectServiceDep) -> SiteOut:
    site = service.get_site(project_id)
    if site is None:
        raise NotFoundError("This project has no site yet.", code="site_not_set")
    return site_out(site)


@router.put("/{project_id}/site", response_model=SiteOut)
def put_site(project_id: uuid.UUID, body: SiteIn, service: ProjectServiceDep) -> SiteOut:
    return site_out(service.put_site(project_id, body))


# --- requirements -------------------------------------------------------------


@router.get("/{project_id}/requirements", response_model=RequirementsOut)
def get_requirements(project_id: uuid.UUID, service: ProjectServiceDep) -> RequirementsOut:
    record = service.get_requirements(project_id)
    if record is None:
        raise NotFoundError("This project has no requirements yet.", code="requirements_not_set")
    return requirements_out(record)


@router.put("/{project_id}/requirements", response_model=RequirementsOut)
def put_requirements(
    project_id: uuid.UUID, body: RequirementsIn, service: ProjectServiceDep
) -> RequirementsOut:
    return requirements_out(service.put_requirements(project_id, body.requirements))


# --- floors -------------------------------------------------------------------


@router.get("/{project_id}/floors", response_model=FloorsOut)
def get_floors(project_id: uuid.UUID, service: ProjectServiceDep) -> FloorsOut:
    floors = service.get_floors(project_id)
    return FloorsOut(floors=[FloorOut.model_validate(f) for f in floors])


@router.put("/{project_id}/floors", response_model=FloorsOut)
def put_floors(project_id: uuid.UUID, body: FloorsIn, service: ProjectServiceDep) -> FloorsOut:
    floors = service.put_floors(project_id, body)
    return FloorsOut(floors=[FloorOut.model_validate(f) for f in floors])


# --- design versions ------------------------------------------------------------


@router.get("/{project_id}/versions", response_model=Page[VersionSummary])
def list_versions(
    project_id: uuid.UUID, service: ProjectServiceDep, limit: Limit = 20, offset: Offset = 0
) -> Page[VersionSummary]:
    project, items, total = service.list_versions(project_id, limit=limit, offset=offset)
    return Page(
        items=[_summary(project, v) for v in items], total=total, limit=limit, offset=offset
    )


@router.post(
    "/{project_id}/versions", response_model=VersionSummary, status_code=status.HTTP_201_CREATED
)
def create_version(
    project_id: uuid.UUID, body: VersionCreate, service: ProjectServiceDep
) -> VersionSummary:
    version = service.create_version(
        project_id,
        base_version_id=body.base_version_id,
        raw_document=body.document,
        source=body.source,
        message=body.message,
    )
    return _summary(service.get(project_id), version)


@router.get("/{project_id}/versions/{version_id}", response_model=VersionOut)
def get_version(
    project_id: uuid.UUID, version_id: uuid.UUID, service: ProjectServiceDep
) -> VersionOut:
    project, version, document = service.get_version(project_id, version_id)
    return VersionOut(
        **_summary(project, version).model_dump(),
        document=document.model_dump(mode="json", by_alias=True),
    )


@router.post(
    "/{project_id}/versions/{version_id}/restore",
    response_model=VersionSummary,
    status_code=status.HTTP_201_CREATED,
)
def restore_version(
    project_id: uuid.UUID, version_id: uuid.UUID, body: VersionRestore, service: ProjectServiceDep
) -> VersionSummary:
    version = service.restore_version(
        project_id, version_id, base_version_id=body.base_version_id, message=body.message
    )
    return _summary(service.get(project_id), version)

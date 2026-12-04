"""Project queries. Every read is scoped to an owner here, in one place.

A project that does not exist, is soft-deleted, or belongs to someone else is
indistinguishable to the caller: all three raise ``NotFoundError`` (HTTP 404),
so the API never confirms that another user's project exists.
"""

import uuid
from collections.abc import Sequence

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.orm.interfaces import ORMOption

from app.core.errors import NotFoundError
from app.models import DesignVersion, Project, ProjectStatus
from app.schemas.project import ProjectSort


def _owned(owner_id: uuid.UUID) -> Select[tuple[Project]]:
    return select(Project).where(Project.owner_id == owner_id, Project.deleted_at.is_(None))


def escape_like(text: str) -> str:
    """Make LIKE wildcards in user text match literally (escape character: backslash)."""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _with_setup() -> tuple[ORMOption, ...]:
    """Eager-load what ``ProjectOut`` reports (site, floors, requirements)."""
    return (
        selectinload(Project.site),
        selectinload(Project.floors),
        selectinload(Project.requirements),
    )


def get_owned_project(
    db: Session, owner_id: uuid.UUID, project_id: uuid.UUID, *, for_update: bool = False
) -> Project:
    query = _owned(owner_id).where(Project.id == project_id)
    if for_update:
        # Serialises writers on one project (e.g. two saves racing for the next version).
        query = query.with_for_update(of=Project)
    project = db.scalars(query.options(*_with_setup())).one_or_none()
    if project is None:
        raise NotFoundError("Project not found.")
    return project


def list_owned_projects(
    db: Session,
    owner_id: uuid.UUID,
    *,
    limit: int,
    offset: int,
    status: ProjectStatus | None = None,
    search: str | None = None,
    sort: ProjectSort = ProjectSort.UPDATED,
) -> tuple[Sequence[Project], int]:
    query = _owned(owner_id)
    if status is not None:
        query = query.where(Project.status == status)
    if search:
        # Case-insensitive substring match on name or description.
        pattern = f"%{escape_like(search)}%"
        query = query.where(
            or_(
                Project.name.ilike(pattern, escape="\\"),
                Project.description.ilike(pattern, escape="\\"),
            )
        )
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    order = {
        ProjectSort.UPDATED: (Project.updated_at.desc(), Project.created_at.desc()),
        ProjectSort.CREATED: (Project.created_at.desc(),),
        ProjectSort.NAME: (func.lower(Project.name), Project.created_at.desc()),
    }[sort]
    items = db.scalars(
        query.options(*_with_setup()).order_by(*order, Project.id).limit(limit).offset(offset)
    ).all()
    return items, total


def get_project_version(db: Session, project_id: uuid.UUID, version_id: uuid.UUID) -> DesignVersion:
    version = db.scalars(
        select(DesignVersion).where(
            DesignVersion.id == version_id, DesignVersion.project_id == project_id
        )
    ).one_or_none()
    if version is None:
        raise NotFoundError("Design version not found.")
    return version

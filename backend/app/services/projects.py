"""Projects, their site and floor programme, and design versions."""

import uuid
from typing import Any

from pydantic import ValidationError
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, UnprocessableError, validation_details
from app.core.security import utcnow
from app.models import (
    DesignVersion,
    Project,
    ProjectFloor,
    ProjectRequirements,
    Site,
    User,
    VersionSource,
)
from app.repositories.projects import get_owned_project, get_project_version
from app.schemas.design import (
    DESIGN_SCHEMA_VERSION,
    DesignDocument,
    UnsupportedSchemaVersionError,
    load_document,
)
from app.schemas.project import (
    FloorsIn,
    ProjectCreate,
    ProjectOut,
    ProjectUpdate,
    SiteIn,
    SiteOut,
)
from app.schemas.requirements import BuildingRequirements, RequirementsOut


def project_out(project: Project) -> ProjectOut:
    return ProjectOut(
        id=project.id,
        name=project.name,
        description=project.description,
        status=project.status,
        current_version_id=project.current_version_id,
        has_site=project.site is not None,
        has_requirements=project.requirements is not None,
        floor_count=len(project.floors),
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


def site_out(site: Site) -> SiteOut:
    return SiteOut.model_validate(
        {
            "site": {
                "boundary": site.boundary,
                "northAngleDeg": site.north_angle_deg,
                "roads": site.roads,
                "setbacks": site.setbacks,
            },
            "constraints": site.constraints,
            "updatedAt": site.updated_at,
        }
    )


def _touch(project: Project) -> None:
    project.updated_at = utcnow()


def validate_design(raw: dict[str, Any]) -> DesignDocument:
    """Upgrade and validate against the canonical schema, or raise 422 ``invalid_design``."""
    try:
        return load_document(raw)
    except UnsupportedSchemaVersionError as exc:
        raise UnprocessableError(str(exc), code="invalid_design") from exc
    except ValidationError as exc:
        raise UnprocessableError(
            "The design document is not valid.",
            code="invalid_design",
            details=validation_details(list(exc.errors())),
        ) from exc


class ProjectService:
    def __init__(self, db: Session, user: User) -> None:
        self.db = db
        self.user = user

    def _get(self, project_id: uuid.UUID, *, for_update: bool = False) -> Project:
        return get_owned_project(self.db, self.user.id, project_id, for_update=for_update)

    def _refresh(self, project: Project) -> Project:
        self.db.refresh(project)
        return project

    # --- projects -------------------------------------------------------------

    def create(self, data: ProjectCreate) -> Project:
        project = Project(
            owner_id=self.user.id, name=data.name.strip(), description=data.description
        )
        self.db.add(project)
        self.db.commit()
        return self._get(project.id)

    def get(self, project_id: uuid.UUID) -> Project:
        return self._get(project_id)

    def update(self, project_id: uuid.UUID, data: ProjectUpdate) -> Project:
        project = self._get(project_id, for_update=True)
        changes = data.model_dump(exclude_unset=True)
        if changes.get("name") is not None:
            project.name = changes["name"].strip()
        if "description" in changes:
            project.description = changes["description"]
        if changes.get("status") is not None:
            project.status = changes["status"]
        _touch(project)
        self.db.commit()
        return self._refresh(project)

    def delete(self, project_id: uuid.UUID) -> None:
        """Soft delete: the project disappears from the API; data is retained."""
        project = self._get(project_id, for_update=True)
        project.deleted_at = utcnow()
        self.db.commit()

    def duplicate(self, project_id: uuid.UUID, name: str | None) -> Project:
        source = self._get(project_id)
        copy = Project(
            owner_id=self.user.id,
            name=(name or f"{source.name} (copy)")[:120].strip(),
            description=source.description,
        )
        self.db.add(copy)
        self.db.flush()
        if source.site is not None:
            s = source.site
            self.db.add(
                Site(
                    project_id=copy.id,
                    boundary=s.boundary,
                    north_angle_deg=s.north_angle_deg,
                    roads=s.roads,
                    setbacks=s.setbacks,
                    constraints=s.constraints,
                )
            )
        for floor in source.floors:
            self.db.add(
                ProjectFloor(
                    project_id=copy.id,
                    level=floor.level,
                    name=floor.name,
                    height_mm=floor.height_mm,
                )
            )
        if source.requirements is not None:
            self.db.add(
                ProjectRequirements(project_id=copy.id, data=dict(source.requirements.data))
            )
        if source.current_version_id is not None:
            current = get_project_version(self.db, source.id, source.current_version_id)
            document = validate_design(current.document)
            version = self._insert_version(
                copy,
                document,
                source=VersionSource.DUPLICATE,
                message=f"Duplicated from “{source.name}” version {current.version_number}",
            )
            copy.current_version_id = version.id
        self.db.commit()
        return self._get(copy.id)

    # --- site -------------------------------------------------------------------

    def get_site(self, project_id: uuid.UUID) -> Site | None:
        return self._get(project_id).site

    def put_site(self, project_id: uuid.UUID, data: SiteIn) -> Site:
        project = self._get(project_id, for_update=True)
        dumped = data.site.model_dump(mode="json", by_alias=True)
        values = {
            "boundary": dumped["boundary"],
            "north_angle_deg": dumped["northAngleDeg"],
            "roads": dumped["roads"],
            "setbacks": dumped["setbacks"],
            "constraints": data.constraints.model_dump(mode="json", by_alias=True),
        }
        if project.site is None:
            project.site = Site(project_id=project.id, **values)
        else:
            for key, value in values.items():
                setattr(project.site, key, value)
        _touch(project)
        self.db.commit()
        self.db.refresh(project.site)
        return project.site

    # --- floors -----------------------------------------------------------------

    def put_floors(self, project_id: uuid.UUID, data: FloorsIn) -> list[ProjectFloor]:
        project = self._get(project_id, for_update=True)
        self.db.execute(delete(ProjectFloor).where(ProjectFloor.project_id == project.id))
        self.db.flush()
        for floor in sorted(data.floors, key=lambda f: f.level):
            self.db.add(
                ProjectFloor(
                    project_id=project.id,
                    level=floor.level,
                    name=floor.name.strip(),
                    height_mm=floor.height_mm,
                )
            )
        _touch(project)
        self.db.commit()
        self.db.expire(project)
        return list(self._get(project.id).floors)

    def get_floors(self, project_id: uuid.UUID) -> list[ProjectFloor]:
        return list(self._get(project_id).floors)

    # --- requirements -----------------------------------------------------------

    def get_requirements(self, project_id: uuid.UUID) -> ProjectRequirements | None:
        return self._get(project_id).requirements

    def put_requirements(
        self, project_id: uuid.UUID, requirements: BuildingRequirements
    ) -> ProjectRequirements:
        project = self._get(project_id, for_update=True)
        # Stored in canonical form: every field present, camelCase keys.
        data = requirements.model_dump(mode="json", by_alias=True)
        if project.requirements is None:
            project.requirements = ProjectRequirements(project_id=project.id, data=data)
        else:
            project.requirements.data = data
            project.requirements.updated_at = utcnow()
        _touch(project)
        self.db.commit()
        self.db.refresh(project.requirements)
        return project.requirements

    # --- design versions --------------------------------------------------------

    def _check_base(self, project: Project, base_version_id: uuid.UUID | None) -> None:
        if base_version_id != project.current_version_id:
            raise ConflictError(
                "The design changed since you loaded it. Reload and apply your changes again.",
                code="version_conflict",
                details=[
                    {
                        "currentVersionId": str(project.current_version_id)
                        if project.current_version_id
                        else None
                    }
                ],
            )

    def _insert_version(
        self,
        project: Project,
        document: DesignDocument,
        *,
        source: VersionSource,
        message: str | None,
        restored_from: uuid.UUID | None = None,
    ) -> DesignVersion:
        latest = self.db.scalar(
            select(func.max(DesignVersion.version_number)).where(
                DesignVersion.project_id == project.id
            )
        )
        version = DesignVersion(
            project_id=project.id,
            version_number=(latest or 0) + 1,
            parent_version_id=project.current_version_id,
            restored_from_version_id=restored_from,
            schema_version=DESIGN_SCHEMA_VERSION,
            document=document.model_dump(mode="json", by_alias=True),
            source=source,
            message=message,
            created_by=self.user.id,
        )
        self.db.add(version)
        self.db.flush()
        return version

    def create_version(
        self,
        project_id: uuid.UUID,
        *,
        base_version_id: uuid.UUID | None,
        raw_document: dict[str, Any],
        source: VersionSource,
        message: str | None,
    ) -> DesignVersion:
        project = self._get(project_id, for_update=True)
        self._check_base(project, base_version_id)
        document = validate_design(raw_document)
        version = self._insert_version(project, document, source=source, message=message)
        project.current_version_id = version.id
        _touch(project)
        self.db.commit()
        return version

    def restore_version(
        self,
        project_id: uuid.UUID,
        version_id: uuid.UUID,
        *,
        base_version_id: uuid.UUID | None,
        message: str | None,
    ) -> DesignVersion:
        """Make an old version current again by copying it into a NEW version."""
        project = self._get(project_id, for_update=True)
        self._check_base(project, base_version_id)
        old = get_project_version(self.db, project.id, version_id)
        document = validate_design(old.document)  # upgrades older schema versions
        version = self._insert_version(
            project,
            document,
            source=VersionSource.RESTORE,
            message=message or f"Restored version {old.version_number}",
            restored_from=old.id,
        )
        project.current_version_id = version.id
        _touch(project)
        self.db.commit()
        return version

    def list_versions(
        self, project_id: uuid.UUID, *, limit: int, offset: int
    ) -> tuple[Project, list[DesignVersion], int]:
        project = self._get(project_id)
        base = select(DesignVersion).where(DesignVersion.project_id == project.id)
        total = self.db.scalar(select(func.count()).select_from(base.subquery())) or 0
        items = self.db.scalars(
            base.order_by(DesignVersion.version_number.desc()).limit(limit).offset(offset)
        ).all()
        return project, list(items), total

    def get_version(
        self, project_id: uuid.UUID, version_id: uuid.UUID
    ) -> tuple[Project, DesignVersion, DesignDocument]:
        project = self._get(project_id)
        version = get_project_version(self.db, project.id, version_id)
        return project, version, load_document(version.document)


def requirements_out(record: ProjectRequirements) -> RequirementsOut:
    return RequirementsOut.model_validate(
        {"requirements": record.data, "updatedAt": record.updated_at}
    )

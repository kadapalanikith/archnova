import uuid
from datetime import datetime
from enum import StrEnum
from typing import Annotated, Any, Self

from pydantic import Field, model_validator

from app.models import ProjectStatus, VersionSource
from app.schemas.common import APIModel
from app.schemas.design.models import DesignConstraints, Site

ProjectName = Annotated[str, Field(min_length=1, max_length=120)]
Description = Annotated[str, Field(max_length=2000)]


class ProjectCreate(APIModel):
    name: ProjectName
    description: Description | None = None


class ProjectUpdate(APIModel):
    name: ProjectName | None = None
    description: Description | None = None
    status: ProjectStatus | None = None


class ProjectOut(APIModel):
    id: uuid.UUID
    name: str
    description: str | None
    status: ProjectStatus
    current_version_id: uuid.UUID | None
    has_site: bool
    has_requirements: bool
    floor_count: int
    created_at: datetime
    updated_at: datetime


class ProjectSort(StrEnum):
    UPDATED = "updated"
    CREATED = "created"
    NAME = "name"


class ProjectDuplicate(APIModel):
    name: ProjectName | None = None


# --- site -------------------------------------------------------------------


class SiteIn(APIModel):
    """The plot. ``site`` uses the canonical design schema's ``Site`` model,
    so the same validation applies here and in saved designs."""

    site: Site
    constraints: DesignConstraints = Field(default_factory=DesignConstraints)


class SiteOut(SiteIn):
    updated_at: datetime


# --- floors -----------------------------------------------------------------


class FloorIn(APIModel):
    level: int = Field(ge=-3, le=10)
    name: str = Field(min_length=1, max_length=80)
    height_mm: float = Field(gt=0, le=10000)


class FloorsIn(APIModel):
    """The complete floor programme; replaces the previous one."""

    floors: list[FloorIn] = Field(min_length=1, max_length=14)

    @model_validator(mode="after")
    def _stack(self) -> Self:
        levels = sorted(f.level for f in self.floors)
        if len(levels) != len(set(levels)):
            raise ValueError("two floors share the same level")
        if 0 not in levels:
            raise ValueError("a ground floor (level 0) is required")
        if levels != list(range(levels[0], levels[0] + len(levels))):
            raise ValueError("floor levels must be consecutive (no gaps)")
        return self


class FloorOut(FloorIn):
    id: uuid.UUID


class FloorsOut(APIModel):
    floors: list[FloorOut]


# --- design versions ----------------------------------------------------------


class VersionCreate(APIModel):
    """Save a new design version.

    ``baseVersionId`` must be the project's current version (``null`` for the
    first save). If someone saved in between, the request fails with 409 and
    nothing is overwritten.
    """

    base_version_id: uuid.UUID | None
    document: dict[str, Any]
    message: str | None = Field(default=None, max_length=500)
    source: VersionSource = VersionSource.MANUAL

    @model_validator(mode="after")
    def _client_sources_only(self) -> Self:
        if self.source in (VersionSource.RESTORE, VersionSource.DUPLICATE):
            raise ValueError(f"source {self.source.value!r} is set by the server")
        return self


class VersionRestore(APIModel):
    base_version_id: uuid.UUID | None
    message: str | None = Field(default=None, max_length=500)


class VersionSummary(APIModel):
    id: uuid.UUID
    version_number: int
    parent_version_id: uuid.UUID | None
    restored_from_version_id: uuid.UUID | None
    schema_version: str = Field(description="Schema version the document was saved with.")
    source: VersionSource
    message: str | None
    created_by: uuid.UUID | None
    created_at: datetime
    is_current: bool


class VersionOut(VersionSummary):
    document: dict[str, Any] = Field(
        description="The design, upgraded to the current schema version."
    )

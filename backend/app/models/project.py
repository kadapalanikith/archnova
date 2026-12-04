import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.security import utcnow
from app.models.base import Timestamps, UUIDPrimaryKey, str_enum
from app.models.requirements import ProjectRequirements


class ProjectStatus(StrEnum):
    DRAFT = "draft"
    ACTIVE = "active"
    ARCHIVED = "archived"


class VersionSource(StrEnum):
    MANUAL = "manual"
    GENERATOR = "generator"
    ASSISTANT = "assistant"
    IMPORT = "import"
    RESTORE = "restore"
    DUPLICATE = "duplicate"


class Project(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "projects"
    __table_args__ = (
        # Dashboard query: a user's live projects, most recently changed first.
        Index("ix_projects_owner_updated", "owner_id", "updated_at"),
    )

    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[ProjectStatus] = mapped_column(
        str_enum(ProjectStatus, "project_status"), default=ProjectStatus.DRAFT, nullable=False
    )
    current_version_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey(
            "design_versions.id",
            use_alter=True,
            name="fk_projects_current_version_id_design_versions",
        )
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    site: Mapped["Site | None"] = relationship(
        back_populates="project", cascade="all, delete-orphan", uselist=False
    )
    floors: Mapped[list["ProjectFloor"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="ProjectFloor.level",
    )
    requirements: Mapped["ProjectRequirements | None"] = relationship(
        back_populates="project", cascade="all, delete-orphan", uselist=False
    )


class Site(Base):
    """The plot, as entered by the user. Shapes follow the design schema's ``Site``."""

    __tablename__ = "sites"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True
    )
    boundary: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    north_angle_deg: Mapped[float] = mapped_column(Float, nullable=False)
    roads: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    setbacks: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    constraints: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        onupdate=utcnow,
        server_default=func.now(),
        nullable=False,
    )

    project: Mapped[Project] = relationship(back_populates="site")


class ProjectFloor(UUIDPrimaryKey, Base):
    """A floor the user plans to build. Generated designs follow this programme."""

    __tablename__ = "project_floors"
    __table_args__ = (
        UniqueConstraint("project_id", "level", name="uq_project_floors_project_level"),
        CheckConstraint("level BETWEEN -3 AND 10", name="level_range"),
        CheckConstraint("height_mm > 0 AND height_mm <= 10000", name="height_range"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    level: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    height_mm: Mapped[float] = mapped_column(Float, nullable=False)

    project: Mapped[Project] = relationship(back_populates="floors")


class DesignVersion(UUIDPrimaryKey, Base):
    """An immutable snapshot of a validated design document.

    A database trigger rejects every UPDATE of this table (migration 0001).
    """

    __tablename__ = "design_versions"
    __table_args__ = (
        UniqueConstraint("project_id", "version_number", name="uq_design_versions_project_version"),
        CheckConstraint("version_number >= 1", name="version_number_positive"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    parent_version_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("design_versions.id", ondelete="SET NULL"), index=True
    )
    restored_from_version_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("design_versions.id", ondelete="SET NULL")
    )
    schema_version: Mapped[str] = mapped_column(String(16), nullable=False)
    document: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    source: Mapped[VersionSource] = mapped_column(
        str_enum(VersionSource, "version_source"), nullable=False
    )
    message: Mapped[str | None] = mapped_column(String(500))
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), nullable=False
    )

"""SQLAlchemy models. Importing this package registers every table on Base.metadata."""

from app.models.contact import ContactMessage, ContactTopic
from app.models.project import (
    DesignVersion,
    Project,
    ProjectFloor,
    ProjectStatus,
    Site,
    VersionSource,
)
from app.models.requirements import ProjectRequirements
from app.models.user import AuthSession, PasswordResetToken, PreferredUnits, User, UserStatus

__all__ = [
    "AuthSession",
    "ContactMessage",
    "ContactTopic",
    "DesignVersion",
    "PasswordResetToken",
    "PreferredUnits",
    "Project",
    "ProjectFloor",
    "ProjectRequirements",
    "ProjectStatus",
    "Site",
    "User",
    "UserStatus",
    "VersionSource",
]

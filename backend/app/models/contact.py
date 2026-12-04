from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.security import utcnow
from app.models.base import UUIDPrimaryKey, str_enum


class ContactTopic(StrEnum):
    GENERAL = "general"
    EARLY_ACCESS = "early_access"
    PROFESSIONAL = "professional"
    PRIVACY = "privacy"
    SUPPORT = "support"


class ContactMessage(UUIDPrimaryKey, Base):
    """A message sent through the website's contact form. Write-only from the API."""

    __tablename__ = "contact_messages"

    name: Mapped[str] = mapped_column(String(80), nullable=False)
    email: Mapped[str] = mapped_column(String(254), nullable=False)
    topic: Mapped[ContactTopic] = mapped_column(
        str_enum(ContactTopic, "contact_topic"), nullable=False
    )
    message: Mapped[str] = mapped_column(Text, nullable=False)
    user_agent: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        server_default=func.now(),
        nullable=False,
        index=True,
    )

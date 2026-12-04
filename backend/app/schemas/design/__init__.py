"""Canonical design schema. See docs/DESIGN_SCHEMA.md."""

from app.schemas.design.migrations import (
    UnsupportedSchemaVersionError,
    load_document,
    upgrade_document,
)
from app.schemas.design.models import DESIGN_SCHEMA_VERSION, DesignDocument

__all__ = [
    "DESIGN_SCHEMA_VERSION",
    "DesignDocument",
    "UnsupportedSchemaVersionError",
    "load_document",
    "upgrade_document",
]

"""Upgrades stored design documents to the current schema version.

Every stored design keeps the ``schemaVersion`` it was written with. When the
schema changes:

1. Bump ``DESIGN_SCHEMA_VERSION`` and the ``schema_version`` literal.
2. Register a function here that upgrades a raw document from the previous
   version to the next one (pure dict -> dict, no I/O).
3. Add a fixture of the old version under ``packages/design-schema/fixtures``
   and a test that it upgrades and validates.

Documents are upgraded on read; the original version row is never mutated.
"""

from collections.abc import Callable
from typing import Any

from app.schemas.design.models import DESIGN_SCHEMA_VERSION, DesignDocument

RawDocument = dict[str, Any]
Upgrader = Callable[[RawDocument], RawDocument]

# from_version -> (to_version, upgrader). Empty while 1.0.0 is the only version.
_UPGRADERS: dict[str, tuple[str, Upgrader]] = {}


class UnsupportedSchemaVersionError(ValueError):
    pass


def upgrade_document(raw: RawDocument) -> RawDocument:
    """Return a copy of ``raw`` upgraded to ``DESIGN_SCHEMA_VERSION``."""
    version = raw.get("schemaVersion")
    if not isinstance(version, str):
        raise UnsupportedSchemaVersionError("design document has no schemaVersion")
    document = dict(raw)
    while version != DESIGN_SCHEMA_VERSION:
        step = _UPGRADERS.get(version)
        if step is None:
            raise UnsupportedSchemaVersionError(
                f"no upgrade path from schemaVersion {version!r} to {DESIGN_SCHEMA_VERSION!r}"
            )
        version, upgrader = step
        document = upgrader(document)
        document["schemaVersion"] = version
    return document


def load_document(raw: RawDocument) -> DesignDocument:
    """Upgrade then validate a raw (JSON-decoded) design document."""
    return DesignDocument.model_validate(upgrade_document(raw))

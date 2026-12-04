from typing import Literal

from fastapi import APIRouter
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.deps import DbSession
from app.core.errors import ServiceUnavailableError
from app.schemas.common import APIModel
from app.schemas.design import DESIGN_SCHEMA_VERSION

router = APIRouter(tags=["system"])


class HealthResponse(APIModel):
    status: Literal["ok"]
    design_schema_version: str


class ReadinessResponse(APIModel):
    status: Literal["ok"]
    database: Literal["ok"]


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Liveness probe: the process is up. Does not touch the database."""
    return HealthResponse(status="ok", design_schema_version=DESIGN_SCHEMA_VERSION)


@router.get("/health/ready", response_model=ReadinessResponse)
def ready(db: DbSession) -> ReadinessResponse:
    """Readiness probe: the database answers."""
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise ServiceUnavailableError("Database unavailable.", code="database_unavailable") from exc
    return ReadinessResponse(status="ok", database="ok")

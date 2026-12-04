from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from app.schemas.design import DESIGN_SCHEMA_VERSION

router = APIRouter(tags=["system"])


class HealthResponse(BaseModel):
    status: Literal["ok"]
    design_schema_version: str


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Liveness probe. Database/Redis readiness checks are added in Phase 2."""
    return HealthResponse(status="ok", design_schema_version=DESIGN_SCHEMA_VERSION)

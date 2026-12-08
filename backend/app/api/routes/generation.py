"""Floor-plan generation endpoints (Phase 5).

Stateless for now: the caller sends the brief, preferences, floors and
(optionally) the site, and gets the normalised programme back. Nothing is
saved. Authenticated because it runs the geometry engine.
"""

from fastapi import APIRouter

from app.api.deps import CurrentPrincipal
from app.engines.generation import NormalizeRequest, Programme, normalize_requirements

router = APIRouter(prefix="/generation", tags=["generation"])


@router.post("/normalize", response_model=Programme)
def normalize_route(body: NormalizeRequest, _: CurrentPrincipal) -> Programme:
    """Turn the brief and preferences into a room programme with conflicts listed.

    `feasible` is false when mandatory items conflict; the conflicts are
    reported, never resolved by the server.
    """
    return normalize_requirements(body)

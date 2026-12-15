"""What the layout generator is asked for, what it may spend and what it returns."""

from __future__ import annotations

from enum import StrEnum
from typing import Literal, Self

from pydantic import Field, computed_field, model_validator

from app.engines.generation.programme import NormalizeRequest, SizeKind
from app.engines.generation.scoring import MAX_CANDIDATES, CandidateScore, ScoringConfig
from app.engines.geometry.issues import EngineModel
from app.schemas.design.models import BuildingDefaults, DesignDocument


def _limit(ceiling: int, description: str) -> int:
    """The default is also the ceiling: a request can lower a limit, never raise it."""
    return Field(default=ceiling, ge=1, le=ceiling, description=description)


class LayoutLimits(EngineModel):
    """Bounds on size and work, never on time: equal requests must stop at the
    same point on any machine (ADR-030). Starting values, to be tuned on
    measurements in Stage 8."""

    max_rooms: int = _limit(60, "Programme rooms in the building.")
    max_rooms_per_floor: int = _limit(24, "Placements on one floor: the search depth.")
    max_envelopes: int = _limit(4, "Working envelopes tried.")
    max_floor_allocations: int = _limit(12, "Ways of distributing rooms over floors tried.")
    max_search_steps: int = _limit(50_000, "Placements, backtracks and sizing evaluations.")
    max_arrangements_per_floor: int = _limit(40, "Arrangements kept for one floor.")
    max_evaluations: int = _limit(24, "Designs built, analysed and scored.")
    max_room_corners: int = _limit(8, "Corners of one room's boundary.")
    max_elements: int = _limit(1_000, "Elements in one design (half of Phase 4's budget).")
    max_corners: int = _limit(2_500, "Corners in one design (half of Phase 4's budget).")


class LayoutRequest(EngineModel):
    """The inputs of M1, not its programme: that omits the site and covered parking."""

    inputs: NormalizeRequest
    candidates: int = Field(default=5, ge=1, le=MAX_CANDIDATES)
    defaults: BuildingDefaults = Field(default_factory=BuildingDefaults)
    scoring: ScoringConfig = Field(default_factory=ScoringConfig)
    limits: LayoutLimits = Field(default_factory=LayoutLimits)

    @model_validator(mode="after")
    def _has_a_site(self) -> Self:
        if self.inputs.site is None:
            raise ValueError("inputs.site is required to generate layouts")
        return self


class SizeRelaxation(EngineModel):
    """An ArchNova default size that had to give way. Sizes the user states are
    never relaxed, and no size goes below its functional minimum."""

    room_id: str
    kind: Literal[SizeKind.MIN_WIDTH_MM, SizeKind.MIN_AREA_M2, SizeKind.TARGET_AREA_M2]
    default: float = Field(gt=0)
    used: float = Field(gt=0)
    functional_minimum: float = Field(
        gt=0, description="ArchNova planning value, not a building-code requirement."
    )

    @computed_field
    @property
    def reduction_percent(self) -> float:
        return round(100 * (1 - self.used / self.default), 1)

    @model_validator(mode="after")
    def _within_bounds(self) -> Self:
        if not self.functional_minimum <= self.used < self.default:
            raise ValueError("used must be below the default and at least the functional minimum")
        return self


class LayoutCandidate(EngineModel):
    design: DesignDocument
    score: CandidateScore = Field(description="Carries the candidate's id and rank.")
    relaxations: list[SizeRelaxation] = Field(default_factory=list[SizeRelaxation])


class LayoutStatus(StrEnum):
    COMPLETED = "completed"
    PARTIAL = "partial"
    PROVEN_INFEASIBLE = "proven_infeasible"
    SEARCH_SPACE_EXHAUSTED = "search_space_exhausted"
    BUDGET_EXHAUSTED = "budget_exhausted"
    UNSUPPORTED = "unsupported"
    CANCELLED = "cancelled"


STATUS_MEANING: dict[LayoutStatus, str] = {
    LayoutStatus.COMPLETED: "The requested number of distinct layouts was found.",
    LayoutStatus.PARTIAL: "Fewer distinct layouts were found than requested.",
    LayoutStatus.PROVEN_INFEASIBLE: "No layout can meet the mandatory requirements; "
    "the reasons say why.",
    LayoutStatus.SEARCH_SPACE_EXHAUSTED: "Every arrangement ArchNova can express was tried and "
    "none worked. This does not prove that no layout exists.",
    LayoutStatus.BUDGET_EXHAUSTED: "The search stopped at a work limit before finding a layout. "
    "This does not prove that no layout exists.",
    LayoutStatus.UNSUPPORTED: "The request is outside what ArchNova can generate. "
    "This does not prove that no layout exists.",
    LayoutStatus.CANCELLED: "The caller stopped the search. A repeat may stop elsewhere.",
}


class LayoutReason(EngineModel):
    code: str = Field(pattern=r"^[a-z_]+\.[a-z_]+$", description="Stable id.")
    message: str
    room_ids: list[str] = Field(default_factory=list[str])
    proves_infeasible: bool = Field(
        default=False, description="Rules out every layout, not only those ArchNova can express."
    )


class LayoutResult(EngineModel):
    status: LayoutStatus
    requested: int = Field(ge=1, le=MAX_CANDIDATES)
    candidates: list[LayoutCandidate] = Field(default_factory=list[LayoutCandidate])
    reasons: list[LayoutReason] = Field(default_factory=list[LayoutReason])
    exhausted_limit: str | None = Field(
        default=None, description="The LayoutLimits field that stopped the search, if any."
    )

    @computed_field
    @property
    def meaning(self) -> str:
        return STATUS_MEANING[self.status]

    @model_validator(mode="after")
    def _status_is_honest(self) -> Self:
        found, status = len(self.candidates), self.status
        if status is LayoutStatus.COMPLETED:
            count_ok = found == self.requested
        elif status is LayoutStatus.PARTIAL:
            count_ok = 0 < found < self.requested
        elif status is LayoutStatus.CANCELLED:
            count_ok = found < self.requested
        else:
            count_ok = found == 0
        if not count_ok:
            raise ValueError(f"{status.value} does not fit {found} of {self.requested} candidates")
        if status is not LayoutStatus.COMPLETED and not self.reasons:
            raise ValueError(f"{status.value} needs a reason")
        proven = any(r.proves_infeasible for r in self.reasons)
        if proven != (status is LayoutStatus.PROVEN_INFEASIBLE):
            raise ValueError("proven_infeasible needs a proof, and only it may claim one")
        if self.exhausted_limit is None:
            if status is LayoutStatus.BUDGET_EXHAUSTED:
                raise ValueError("budget_exhausted must name the limit")
        elif self.exhausted_limit not in LayoutLimits.model_fields:
            raise ValueError(f"unknown limit {self.exhausted_limit!r}")
        elif status not in (LayoutStatus.BUDGET_EXHAUSTED, LayoutStatus.PARTIAL):
            raise ValueError(f"{status.value} does not stop at a limit")
        return self

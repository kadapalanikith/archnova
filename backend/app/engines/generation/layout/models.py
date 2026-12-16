"""What the layout generator is asked for, what it may spend and what it returns."""

from __future__ import annotations

from enum import StrEnum
from typing import Self

from pydantic import Field, computed_field, model_validator

from app.engines.generation.preferences import Priority
from app.engines.generation.programme import NormalizeRequest, SizeKind, Source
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


class RelaxationReason(StrEnum):
    NOT_ENOUGH_SPACE = "not_enough_space"  # the rooms did not fit at their full sizes
    YOUR_SIZE_FIRST = "your_size_first"  # it made way for another size the user stated
    NEEDED_SPACE = "needed_space"  # a maximum gave way to what the room must hold


class SizeRelaxation(EngineModel):
    """A size that gave way: an ArchNova default, or one the user did not mark
    mandatory. ``source`` and ``priority`` tell them apart."""

    room_id: str
    kind: SizeKind
    source: Source
    priority: Priority
    original: float = Field(gt=0)
    final: float = Field(gt=0, description="As built: usable width or clear area.")
    lowest_allowed: float | None = Field(
        gt=0,
        description="The smallest the size could become: an ArchNova planning value, not a "
        "building-code requirement, or less if the user asked for less. Null for a maximum.",
    )
    reason: RelaxationReason

    @computed_field(description="Negative when a maximum was exceeded.")
    @property
    def reduction_percent(self) -> float:
        return round(100 * (1 - self.final / self.original), 1)

    @model_validator(mode="after")
    def _within_bounds(self) -> Self:
        if self.priority is Priority.MANDATORY:
            raise ValueError("a mandatory size is never relaxed")
        if self.kind is SizeKind.MAX_AREA_M2:
            if self.final <= self.original or self.lowest_allowed is not None:
                raise ValueError("a relaxed maximum is exceeded and has no lowest value")
        elif self.lowest_allowed is None or not self.lowest_allowed <= self.final < self.original:
            raise ValueError("final must be below the original and at least the lowest allowed")
        return self


class SizeWarning(EngineModel):
    """The user asked for less than ArchNova suggests. Their size is kept."""

    room_id: str
    kind: SizeKind
    requested: float = Field(gt=0)
    suggested_minimum: float = Field(
        gt=0, description="ArchNova planning value, not a building-code requirement."
    )
    priority: Priority
    message: str


class LayoutPattern(StrEnum):
    """How people move through the house: the first choice the search makes."""

    CENTRAL_CORRIDOR = "central_corridor"  # corridor across, rooms before and behind it
    FRONT_HALL = "front_hall"  # living spaces across the front, then a corridor to the rear
    SIDE_CORRIDOR = "side_corridor"  # the same, with rooms on one side of the corridor only
    DEEP_CORRIDOR = "deep_corridor"  # corridor from front to rear, rooms on both sides
    LIVING_HUB = "living_hub"  # no corridor: rooms open from a living room in front
    DEEP_LIVING_HUB = "deep_living_hub"  # no corridor: rooms on both sides of the living room


class Difference(EngineModel):
    """How far a layout is from an offered one."""

    candidate_id: str
    distance: float = Field(
        ge=0, le=1, description="0 is the same plan, 1 has nothing in common (ADR-030)."
    )


class LayoutCandidate(EngineModel):
    design: DesignDocument
    pattern: LayoutPattern
    score: CandidateScore = Field(description="Carries the candidate's id and rank.")
    relaxations: list[SizeRelaxation] = Field(default_factory=list[SizeRelaxation])
    size_warnings: list[SizeWarning] = Field(default_factory=list[SizeWarning])
    differences: list[Difference] = Field(
        default_factory=list[Difference], description="From each other offered layout."
    )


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


class SetAside(EngineModel):
    """A layout that was built but is not offered, and why."""

    candidate_id: str
    pattern: LayoutPattern
    preference_score: float | None = Field(
        default=None, description="M2's score. Null if the design was too large to score."
    )
    differences: list[Difference] = Field(
        default_factory=list[Difference],
        description="From each offered layout. Empty if the layout failed the quality gate.",
    )
    reasons: list[LayoutReason] = Field(
        min_length=1,
        description="What left it out. ``layout.too_similar`` is the diversity threshold, "
        "``layout.duplicate`` the same plan again, ``layout.not_needed`` neither.",
    )


class LayoutResult(EngineModel):
    status: LayoutStatus
    requested: int = Field(ge=1, le=MAX_CANDIDATES)
    candidates: list[LayoutCandidate] = Field(default_factory=list[LayoutCandidate])
    rejected: list[SetAside] = Field(
        default_factory=list[SetAside], description="Failed the generator's quality gate."
    )
    excluded: list[SetAside] = Field(
        default_factory=list[SetAside],
        description="Good enough, but too like a better one, or more than were asked for.",
    )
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

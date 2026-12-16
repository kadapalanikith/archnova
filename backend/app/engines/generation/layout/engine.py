"""``generate_layouts``: from a brief and a plot to ranked single-floor designs."""

from __future__ import annotations

import hashlib
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass

from app.engines.generation.layout.arrangement import ArrangementError
from app.engines.generation.layout.diversity import (
    MIN_DISTANCE,
    SAME_PLAN_DISTANCE,
    Fingerprint,
    distance,
    distance_at_one_size,
    fingerprint,
)
from app.engines.generation.layout.envelope import Envelope, rectangular_envelopes
from app.engines.generation.layout.gate import check_quality
from app.engines.generation.layout.models import (
    Difference,
    LayoutCandidate,
    LayoutLimits,
    LayoutReason,
    LayoutRequest,
    LayoutResult,
    LayoutStatus,
    SetAside,
)
from app.engines.generation.layout.realise import realise
from app.engines.generation.layout.search import (
    Budget,
    CancelledError,
    Found,
    OutOfStepsError,
    Search,
)
from app.engines.generation.layout.sizing import relax, report_sizes, size_rooms
from app.engines.generation.preferences import Priority
from app.engines.generation.programme import Programme, normalize_requirements
from app.engines.generation.scoring import (
    Candidate,
    analyze_candidate,
    evaluate_candidate,
    order_scores,
)
from app.engines.geometry import Severity, SiteAnalysis, analyze_site
from app.engines.geometry.models import BuildableStatus
from app.schemas.design.models import DesignDocument, Opening, RoomType


def generate_layouts(
    request: LayoutRequest, cancelled: Callable[[], bool] | None = None
) -> LayoutResult:
    """Up to ``request.candidates`` different designs, best first.

    Equal requests give equal results. ``cancelled`` is asked now and then whether to
    stop; where a cancelled run stops is not repeatable.
    """
    if request.inputs.site is None:
        raise ValueError("the request has no site")  # LayoutRequest refuses this
    site = analyze_site(request.inputs.site, request.inputs.constraints)
    programme = normalize_requirements(request.inputs)
    envelopes = rectangular_envelopes(
        site, request.defaults.exterior_wall_thickness_mm, request.limits
    )
    refusal = _cannot_start(request, programme, site, envelopes)
    if refusal is not None:
        status, reasons = refusal
        return LayoutResult(status=status, requested=request.candidates, reasons=reasons)
    return _Run(request, programme, site, cancelled).run(envelopes)


def _reason(code: str, message: str, *room_ids: str) -> LayoutReason:
    return LayoutReason(code=f"layout.{code}", message=message, room_ids=list(room_ids))


def _cannot_start(
    request: LayoutRequest, programme: Programme, site: SiteAnalysis, envelopes: list[Envelope]
) -> tuple[LayoutStatus, list[LayoutReason]] | None:
    """Why searching would be pointless, or is not supported yet."""
    status = site.buildable.status
    errors = [i for i in site.report.issues if i.severity is Severity.ERROR]
    if errors and status is not BuildableStatus.EMPTY:
        # M2 counts every Phase 4 error against a candidate, the plot's own included.
        # Every layout would be refused, even with part of the plot buildable, so say
        # what to correct instead.
        return LayoutStatus.UNSUPPORTED, [
            _reason("site_error", f"Correct the plot first. {i.rule_id}: {i.message}")
            for i in errors
        ]
    if not programme.feasible:
        return LayoutStatus.PROVEN_INFEASIBLE, [
            LayoutReason(code=i.code, message=i.message, room_ids=i.refs, proves_infeasible=True)
            for i in programme.issues
            if i.severity is Severity.ERROR
        ]
    found: list[LayoutReason] = []
    if len(programme.floors) != 1 or programme.floors[0].level != 0:
        found.append(_reason("one_floor_only", "Only a single ground floor can be generated yet."))
    balconies = [r.id for r in programme.rooms if r.type is RoomType.BALCONY]
    if balconies:
        found.append(_reason("no_balconies", "Balconies cannot be generated yet.", *balconies))
    if not any(r.type is RoomType.LIVING for r in programme.rooms):
        found.append(_reason("no_living_room", "A house needs a living room to be generated yet."))
    # One less on the floor: the generator adds a corridor.
    most = min(request.limits.max_rooms, request.limits.max_rooms_per_floor - 1)
    if len(programme.rooms) > most:
        found.append(
            _reason("too_many_rooms", f"{len(programme.rooms)} rooms; at most {most} are tried.")
        )
    if not envelopes:
        found.append(
            _reason("not_rectangular", "No part of the buildable area is a usable rectangle.")
        )
    return (LayoutStatus.UNSUPPORTED, found) if found else None


@dataclass(frozen=True)
class _Good:
    candidate: LayoutCandidate
    look: Fingerprint


def _differences(this: _Good, others: list[_Good]) -> list[Difference]:
    return [
        Difference(
            candidate_id=o.candidate.score.candidate_id, distance=distance(this.look, o.look)
        )
        for o in others
        if o is not this
    ]


class _Run:
    def __init__(
        self,
        request: LayoutRequest,
        programme: Programme,
        site: SiteAnalysis,
        cancelled: Callable[[], bool] | None,
    ):
        self.request, self.programme = request, programme
        self.budget = Budget(request.limits.max_search_steps, cancelled)
        sizes = size_rooms(programme, request.inputs.requirements.parking)
        self.search = Search(
            request, programme, sizes, site.plot, _max_area(programme, site), self.budget
        )
        self.good: dict[str, _Good] = {}
        self.rejected: dict[str, SetAside] = {}
        self.excluded: list[SetAside] = []
        self.unbuilt: Counter[str] = Counter()
        """Why arrangements never became a design, by message."""
        self.limit: str | None = None

    def run(self, envelopes: list[Envelope]) -> LayoutResult:
        limits = self.request.limits
        cancelled = False
        try:
            # A third of the steps is kept for sizing what is found; it rarely needs more.
            self.search.run(envelopes, reserve=limits.max_search_steps // 3)
            if self.search.out_of_steps:
                self.limit = "max_search_steps"
            elif self.search.dropped:
                self.limit = "max_arrangements_per_floor"
            evaluations = 0
            for found in self.search.found:
                if evaluations == limits.max_evaluations:
                    self.limit = self.limit or "max_evaluations"
                    break
                evaluations += self._evaluate(found)
        except CancelledError:
            cancelled = True
        except OutOfStepsError:
            self.limit = "max_search_steps"
        return self._result(cancelled=cancelled)

    # --- one arrangement --------------------------------------------------------

    def _evaluate(self, found: Found) -> bool:
        """Size, build, analyse, score and judge one arrangement. False if it never
        became a design, so that it does not count as an evaluation."""
        sized = relax(found.sizes, lambda wanted: self.search.attempt(found, wanted))
        if sized is None:
            self.unbuilt["its rooms did not fit within their size limits"] += 1
            return False
        arrangement, problems = self.search.arrange(found, sized[0])
        if arrangement is None:
            self.unbuilt.update(p.message for p in problems)
            return False
        try:
            design = realise(self.request, found.envelope, arrangement)
        except ArrangementError as error:
            self.unbuilt.update(r.message for r in error.reasons)
            return False
        name = _candidate_id(design)
        if name in self.good or name in self.rejected:
            self.unbuilt["exactly the same plan as another"] += 1
            return False
        too_large = _over_size(design, self.request.limits)
        if too_large is not None:
            self.rejected[name] = SetAside(
                candidate_id=name, pattern=found.pattern, reasons=[too_large]
            )
            return False

        candidate = Candidate(id=name, design=design)
        analyzed = analyze_candidate(candidate)
        score = evaluate_candidate(self.programme, candidate, self.request.scoring, analyzed)
        sizes = report_sizes(found.sizes, analyzed.analysis)
        reasons = check_quality(design, analyzed.analysis, self.programme, score, sizes)
        if reasons:
            self.rejected[name] = SetAside(
                candidate_id=name,
                pattern=found.pattern,
                preference_score=score.preference_score,
                reasons=reasons,
            )
        else:
            self.good[name] = _Good(
                LayoutCandidate(
                    design=design,
                    pattern=found.pattern,
                    score=score,
                    relaxations=sizes.relaxations,
                    size_warnings=sizes.warnings,
                ),
                fingerprint(arrangement),
            )
        return True

    # --- choosing and explaining ------------------------------------------------

    def _choose(self) -> list[LayoutCandidate]:
        """The best layout, then each next one that differs enough from all chosen."""
        chosen: list[_Good] = []
        left_out: list[tuple[_Good, LayoutReason]] = []
        for score in order_scores([g.candidate.score for g in self.good.values()]):
            this = self.good[score.candidate_id]
            why = self._why_not(this, chosen)
            if why is None:
                chosen.append(this)
            else:
                left_out.append((this, why))
        self.excluded = [
            SetAside(
                candidate_id=g.candidate.score.candidate_id,
                pattern=g.candidate.pattern,
                preference_score=g.candidate.score.preference_score,
                differences=_differences(g, chosen),
                reasons=[why],
            )
            for g, why in left_out
        ]
        return [
            g.candidate.model_copy(
                update={
                    "score": g.candidate.score.model_copy(update={"rank": i}),
                    "differences": _differences(g, chosen),
                }
            )
            for i, g in enumerate(chosen, 1)
        ]

    def _why_not(self, this: _Good, chosen: list[_Good]) -> LayoutReason | None:
        """Why this layout is not offered beside the better ones already chosen."""
        for other in chosen:
            if distance_at_one_size(this.look, other.look) < SAME_PLAN_DISTANCE:
                return _reason(
                    "duplicate",
                    f"Almost the same plan as the better {other.candidate.score.candidate_id}, "
                    "apart from room sizes or mirroring.",
                )
        nearest = min(_differences(this, chosen), key=lambda d: d.distance, default=None)
        if nearest is not None and nearest.distance < MIN_DISTANCE:
            return _reason(
                "too_similar",
                f"Differs from the better {nearest.candidate_id} by {nearest.distance}; at least "
                f"{MIN_DISTANCE} is needed.",
            )
        if len(chosen) == self.request.candidates:
            return _reason("not_needed", f"{len(chosen)} better layouts were already chosen.")
        return None

    def _result(self, *, cancelled: bool) -> LayoutResult:
        candidates = self._choose()
        requested = self.request.candidates
        if len(candidates) == requested:
            status, limit = LayoutStatus.COMPLETED, None
        elif cancelled:
            status, limit = LayoutStatus.CANCELLED, None
        elif candidates:
            status, limit = LayoutStatus.PARTIAL, self.limit
        elif self.limit is not None:
            status, limit = LayoutStatus.BUDGET_EXHAUSTED, self.limit
        else:
            status, limit = LayoutStatus.SEARCH_SPACE_EXHAUSTED, None
        return LayoutResult(
            status=status,
            requested=requested,
            candidates=candidates,
            rejected=sorted(self.rejected.values(), key=lambda r: r.candidate_id),
            excluded=self.excluded,
            reasons=[] if status is LayoutStatus.COMPLETED else self._explain(cancelled=cancelled),
            exhausted_limit=limit,
        )

    def _explain(self, *, cancelled: bool) -> list[LayoutReason]:
        """What stood in the way, most common first within each stage of the work."""
        search, found = self.search, list[LayoutReason]()
        if cancelled:
            found.append(_reason("cancelled", "The caller stopped the search."))
        if search.too_big:
            found.append(
                _reason(
                    "does_not_fit",
                    f"{search.too_big} partial arrangements were given up because their rooms "
                    "did not fit the buildable area, even at the smallest sizes allowed.",
                )
            )
        if search.misshapen:
            found.append(
                _reason(
                    "out_of_proportion",
                    f"{search.misshapen} arrangements fitted only with a room far larger than "
                    "asked for, or very long and narrow.",
                )
            )
        if search.no_order:
            found.append(
                _reason(
                    "no_working_order",
                    f"In {search.no_order} arrangements no order of the rooms gave every "
                    "bedroom and living room an outside wall facing open ground, and every "
                    "room a way in.",
                )
            )
        if search.unjoined:
            found.append(
                _reason(
                    "not_joined",
                    f"{search.unjoined} arrangements had a room with no place for a door or "
                    "for the window it needs, or no place for the main entrance.",
                )
            )
        for message, count in sorted(self.unbuilt.items(), key=lambda m: (-m[1], m[0])):
            found.append(_reason("not_built", f"{count} arrangements: {message}"))
        rules = Counter(
            code for r in self.rejected.values() for code in {x.code for x in r.reasons}
        )
        for code, count in sorted(rules.items(), key=lambda m: (-m[1], m[0])):
            found.append(_reason("rejected", f"{count} designs failed {code}."))
        if self.excluded:
            found.append(
                _reason(
                    "too_few_different",
                    f"{len(self.excluded)} more designs were good enough but too similar to "
                    "better ones.",
                )
            )
        if self.limit is not None:
            found.append(
                _reason("stopped_at_limit", f"Not everything was tried: {self.limit} was reached.")
            )
        return found or [_reason("nothing_found", "No arrangement could be made.")]


def _max_area(programme: Programme, site: SiteAnalysis) -> float:
    """Largest outline of the house in mm². Phase 4 does not count parking as floor
    area, so it comes on top."""
    buildable = site.buildable
    area = buildable.max_footprint_mm2
    if buildable.max_total_floor_area_mm2 is not None:
        area = min(area, buildable.max_total_floor_area_mm2)
    for cap in programme.construction:
        if cap.priority is Priority.MANDATORY:
            area = min(area, cap.max_built_up_area_m2 * 1e6)
    bays = [r for r in programme.rooms if r.type is RoomType.PARKING]
    return area + sum(max(t.value for t in r.sizes if t.kind == "min_area_m2") for r in bays) * 1e6


def _candidate_id(design: DesignDocument) -> str:
    """From the geometry alone: names and ids of rooms play no part."""
    floors = design.building.floors

    def opening(o: Opening) -> tuple[object, ...]:
        main = o.door is not None and o.door.is_main_entrance
        return (o.wall_id, o.kind.value, o.offset_mm, o.width_mm, o.sill_height_mm, main)

    shape = [
        (
            f.level,
            sorted((r.type.value, [(p.x, p.y) for p in r.boundary]) for r in f.rooms),
            [(w.start.x, w.start.y, w.end.x, w.end.y, w.thickness_mm) for w in f.walls],
            [opening(o) for o in f.openings],
        )
        for f in floors
    ]
    return f"layout-{hashlib.sha256(repr(shape).encode()).hexdigest()[:12]}"


def _over_size(design: DesignDocument, limits: LayoutLimits) -> LayoutReason | None:
    floors = design.building.floors
    elements = sum(len(f.rooms) + len(f.walls) + len(f.openings) for f in floors)
    corners = sum(len(r.boundary) for f in floors for r in f.rooms)
    for value, limit, what in (
        (elements, limits.max_elements, "elements"),
        (corners, limits.max_corners, "corners"),
    ):
        if value > limit:
            return _reason("design_too_large", f"The design has {value} {what}; at most {limit}.")
    return None

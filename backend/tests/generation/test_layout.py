"""Layout generator, Stage 1: limits, request and result models, rectangular envelopes."""

from typing import Any

import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st
from pydantic import ValidationError

from app.engines.generation.layout.envelope import Envelope, rectangular_envelopes
from app.engines.generation.layout.models import (
    STATUS_MEANING,
    LayoutCandidate,
    LayoutLimits,
    LayoutPattern,
    LayoutRequest,
    LayoutResult,
    LayoutStatus,
    SizeRelaxation,
)
from app.engines.generation.scoring import evaluate_candidate
from app.engines.geometry import MAX_ELEMENTS, MAX_VERTICES, analyze_design, analyze_site
from app.engines.geometry import polygon as pg
from app.engines.geometry.issues import Severity
from app.engines.geometry.models import AnalysisOptions
from app.schemas.design.models import DesignDocument, Site
from tests.generation.candidates import BASE_BRIEF, GROUND, Raw, candidate, house, programme
from tests.geometry.builders import rect, site, wall

LIMITS = LayoutLimits()
WALL = 230.0


def envelopes(raw: Raw, thickness: float = WALL, limits: LayoutLimits = LIMITS) -> list[Envelope]:
    return rectangular_envelopes(analyze_site(Site.model_validate(raw)), thickness, limits)


def polygon_site(corners: list[tuple[float, float]], setback: float = 0, front: int = 0) -> Raw:
    return {
        "boundary": [{"x": x, "y": y} for x, y in corners],
        "roads": [{"edgeIndex": front, "widthMm": 9000}],
        "setbacks": {"defaultMm": setback},
    }


def filled(raw: Raw, envelope: Envelope, thickness: float = WALL) -> DesignDocument:
    """One walled room filling the envelope, to ask Phase 4 whether it fits."""
    w, d = envelope.width_mm, envelope.depth_mm
    corners = envelope.to_plan([(0, 0), (w, 0), (w, d), (0, d)])
    walls = [wall(f"w{i}", a, b, "exterior") for i, (a, b) in enumerate(pg.edges(corners))]
    for item in walls:
        item["thicknessMm"] = thickness
    room: Raw = {
        "id": "r",
        "name": "Room",
        "type": "living",
        "boundary": [{"x": x, "y": y} for x, y in corners],
    }
    floor = {**GROUND, "id": "f0", "rooms": [room], "walls": walls}
    return DesignDocument.model_validate(
        {
            "schemaVersion": "1.0.0",
            "metadata": {"name": "Envelope"},
            "site": raw,
            "building": {"floors": [floor]},
        }
    )


def assert_inside(raw: Raw, envelope: Envelope, thickness: float = WALL) -> None:
    """Phase 4, not this engine, decides that the walls stay in the buildable area."""
    report = analyze_design(filled(raw, envelope, thickness)).report
    errors = [i for i in report.issues if i.severity is Severity.ERROR]
    # Errors about the plot itself (say, setbacks that meet) are not the envelope's.
    assert [i.message for i in errors if i.rule_id.startswith(("room.", "wall."))] == []


# --- envelopes --------------------------------------------------------------------------------


def test_envelope_is_the_buildable_rectangle_less_half_a_wall() -> None:
    raw = site()  # 12 x 18 m, setbacks 3 m front and 1.5 m elsewhere
    [envelope] = envelopes(raw)
    assert (envelope.width_mm, envelope.depth_mm) == (9000 - 230, 13500 - 230)
    assert (envelope.origin.x, envelope.origin.y) == (1500 + 115, 3000 + 115)
    assert_inside(raw, envelope)


@pytest.mark.parametrize(
    ("front", "origin", "size"),
    [
        (0, (115, 115), (9770, 19770)),
        (1, (9885, 115), (19770, 9770)),
        (2, (9885, 19885), (9770, 19770)),
        (3, (115, 19885), (19770, 9770)),
    ],
)
def test_width_runs_along_the_front_and_depth_away_from_it(
    front: int, origin: tuple[float, float], size: tuple[int, int]
) -> None:
    raw = polygon_site([(0, 0), (10000, 0), (10000, 20000), (0, 20000)], front=front)
    [envelope] = envelopes(raw)
    assert (envelope.origin.x, envelope.origin.y) == pytest.approx(origin)
    assert (envelope.width_mm, envelope.depth_mm) == size
    assert_inside(raw, envelope)


def test_corners_on_a_straight_side_do_not_hide_a_rectangle() -> None:
    raw = polygon_site([(0, 0), (5000, 0), (10000, 0), (10000, 12000), (0, 12000)], 1000)
    [envelope] = envelopes(raw)
    assert (envelope.width_mm, envelope.depth_mm) == (8000 - 230, 10000 - 230)


@pytest.mark.parametrize(
    "corners",
    [
        [(0, 0), (12000, 0), (10000, 18000), (2000, 18000)],  # tapered
        [(0, 0), (12000, 0), (14000, 9000), (2000, 9000)],  # parallelogram
        [(0, 0), (12000, 0), (6000, 10000)],
        [(0, 0), (12000, 0), (12000, 8000), (6000, 8000), (6000, 16000), (0, 16000)],  # L
    ],
)
def test_other_shapes_have_no_envelope_yet(corners: list[tuple[float, float]]) -> None:
    assert envelopes(polygon_site(corners, 500)) == []


def test_a_hole_in_the_buildable_area_is_not_built_over() -> None:
    well: Raw = {"id": "well", "label": "Well", "boundary": rect(5000, 8000, 6000, 9000)}
    options = AnalysisOptions.model_validate({"restrictions": [well]})
    analysis = analyze_site(Site.model_validate(site()), None, options)
    assert rectangular_envelopes(analysis, WALL, LIMITS) == []


def test_no_envelope_without_room_for_walls() -> None:
    assert envelopes(site(setbacks=(9000, 1500, 9000, 1500))) == []  # nothing buildable
    sliver = {**site(), "setbacks": {"defaultMm": 5900}}  # 200 mm wide, walls are 230 mm
    assert envelopes(sliver) == []


def test_split_buildable_area_gives_envelopes_largest_first_up_to_the_limit() -> None:
    # Two plots joined by a 50 mm neck that the setbacks close. (A wide neck leaves a
    # bulge in the buildable area, which is then not a rectangle.)
    corners: list[tuple[float, float]] = [
        (0, 0), (10000, 0), (10000, 9975), (14000, 9975), (14000, 0), (30000, 0),
        (30000, 20000), (14000, 20000), (14000, 10025), (10000, 10025), (10000, 20000), (0, 20000),
    ]  # fmt: skip
    raw = polygon_site(corners, 1000)
    found = envelopes(raw)
    assert [(e.width_mm, e.depth_mm) for e in found] == [(13770, 17770), (7770, 17770)]
    for envelope in found:
        assert_inside(raw, envelope)
    assert envelopes(raw, limits=LayoutLimits(max_envelopes=1)) == found[:1]


mm = st.floats(min_value=0, max_value=4000)


@settings(max_examples=150, deadline=None)
@given(
    width=st.floats(min_value=9000, max_value=40000),
    depth=st.floats(min_value=9000, max_value=40000),
    setbacks=st.tuples(mm, mm, mm, mm),
    angle=st.floats(min_value=-180, max_value=180),
    front=st.integers(min_value=0, max_value=3),
    thickness=st.floats(min_value=75, max_value=400),
)
# A short front: its rounded corners give too rough an angle for an 18 m side.
@example(width=18011, depth=9000, setbacks=(1814, 0, 3812, 0), angle=1, front=3, thickness=75)
# Phase 4 lists one corner of this buildable area twice.
@example(width=9000, depth=9000, setbacks=(0, 1500, 0, 1500), angle=74, front=0, thickness=230)
def test_any_rotated_rectangle_fits_its_walls_inside_the_buildable_area(
    width: float,
    depth: float,
    setbacks: tuple[float, float, float, float],
    angle: float,
    front: int,
    thickness: float,
) -> None:
    raw = site(width, depth, setbacks, roads=(front,))
    turned = pg.rotate([(p["x"], p["y"]) for p in rect(0, 0, width, depth)], angle)
    raw["boundary"] = [{"x": x, "y": y} for x, y in turned]
    [envelope] = envelopes(raw, thickness)
    assert_inside(raw, envelope, thickness)
    # Nothing usable is given away: 1 mm of flooring, and 0.5 mm (Phase 4's tolerance) of rounding.
    across = width - setbacks[1] - setbacks[3] - thickness
    along = depth - setbacks[0] - setbacks[2] - thickness
    if front % 2:
        across, along = along, across
    assert -0.5 <= across - envelope.width_mm <= 1.5
    assert -0.5 <= along - envelope.depth_mm <= 1.5


# --- request and limits -----------------------------------------------------------------------


def test_limits_can_be_lowered_but_not_raised() -> None:
    assert LayoutLimits(max_search_steps=10).max_search_steps == 10
    for name, ceiling in LIMITS:
        for value in (0, ceiling + 1):
            with pytest.raises(ValidationError):
                LayoutLimits.model_validate({name: value})
    assert LIMITS.max_elements <= MAX_ELEMENTS and LIMITS.max_corners <= MAX_VERTICES


def test_a_request_needs_a_site() -> None:
    inputs: dict[str, Any] = {"requirements": BASE_BRIEF, "floors": [GROUND]}
    with pytest.raises(ValidationError, match="site is required"):
        LayoutRequest.model_validate({"inputs": inputs})
    request = LayoutRequest.model_validate({"inputs": {**inputs, "site": site()}})
    assert request.candidates == 5
    with pytest.raises(ValidationError):
        LayoutRequest.model_validate({"inputs": {**inputs, "site": site()}, "candidates": 11})


# --- results ----------------------------------------------------------------------------------

REASON: Raw = {"code": "layout.example", "message": "Why."}
PROOF: Raw = {**REASON, "provesInfeasible": True}


@pytest.fixture(scope="module")
def one() -> LayoutCandidate:
    prog = programme()
    cand = candidate(house(prog))
    score = evaluate_candidate(prog, cand)
    return LayoutCandidate(design=cand.design, pattern=LayoutPattern.LIVING_HUB, score=score)


def result(status: str, found: list[LayoutCandidate], **extra: Any) -> LayoutResult:
    return LayoutResult.model_validate(
        {"status": status, "requested": 2, "candidates": found, **extra}
    )


def test_every_status_has_a_valid_result_that_says_what_it_means(one: LayoutCandidate) -> None:
    results = [
        result("completed", [one, one]),
        result("partial", [one], reasons=[REASON]),
        result("partial", [one], reasons=[REASON], exhaustedLimit="max_evaluations"),
        result("proven_infeasible", [], reasons=[PROOF]),
        result("search_space_exhausted", [], reasons=[REASON]),
        result("budget_exhausted", [], reasons=[REASON], exhaustedLimit="max_search_steps"),
        result("unsupported", [], reasons=[REASON]),
        result("cancelled", [one], reasons=[REASON]),
    ]
    assert {r.status for r in results} == set(LayoutStatus) == set(STATUS_MEANING)
    for r in results:
        assert r.model_dump(mode="json")["meaning"] == STATUS_MEANING[r.status]
    for status in ("search_space_exhausted", "budget_exhausted", "unsupported"):
        assert "does not prove" in STATUS_MEANING[LayoutStatus(status)]


@pytest.mark.parametrize(
    ("status", "count", "extra"),
    [
        ("completed", 1, {}),
        ("partial", 0, {"reasons": [REASON]}),
        ("partial", 2, {"reasons": [REASON]}),
        ("partial", 1, {}),  # unexplained
        ("search_space_exhausted", 1, {"reasons": [REASON]}),
        ("search_space_exhausted", 0, {"reasons": [PROOF]}),  # a failed search is no proof
        ("budget_exhausted", 0, {"reasons": [PROOF], "exhaustedLimit": "max_search_steps"}),
        ("budget_exhausted", 0, {"reasons": [REASON]}),  # which limit?
        ("budget_exhausted", 0, {"reasons": [REASON], "exhaustedLimit": "patience"}),
        ("search_space_exhausted", 0, {"reasons": [REASON], "exhaustedLimit": "max_rooms"}),
        ("proven_infeasible", 0, {"reasons": [REASON]}),  # no proof given
        ("cancelled", 2, {"reasons": [REASON]}),
    ],
)
def test_dishonest_results_are_refused(
    one: LayoutCandidate, status: str, count: int, extra: Raw
) -> None:
    with pytest.raises(ValidationError):
        result(status, [one] * count, **extra)


def test_relaxations_report_how_much_and_stop_at_the_functional_minimum() -> None:
    base: Raw = {
        "roomId": "bedroom-2",
        "kind": "min_area_m2",
        "source": "archnova_default",
        "priority": "optional",
        "original": 9.5,
        "lowestAllowed": 8.0,
        "reason": "not_enough_space",
    }
    relaxed = SizeRelaxation.model_validate({**base, "final": 8.55})
    assert relaxed.reduction_percent == 10.0
    SizeRelaxation.model_validate({**base, "final": 8.0})
    for final in (7.9, 9.5, 10):
        with pytest.raises(ValidationError):
            SizeRelaxation.model_validate({**base, "final": final})
    with pytest.raises(ValidationError, match="never relaxed"):
        SizeRelaxation.model_validate({**base, "final": 9, "priority": "mandatory"})
    # A maximum gives way upwards, and only upwards.
    maximum: Raw = {**base, "kind": "max_area_m2", "source": "preference", "lowestAllowed": None}
    assert SizeRelaxation.model_validate({**maximum, "final": 11.4}).reduction_percent == -20.0
    with pytest.raises(ValidationError, match="maximum"):
        SizeRelaxation.model_validate({**maximum, "final": 9})

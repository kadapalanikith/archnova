"""Relationship rules, hard constraints, soft scores and ranking."""

import copy
import json
import random

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from pydantic import ValidationError

from app.engines.generation import scoring
from app.engines.generation.preferences import Priority
from app.engines.generation.programme import Programme, Source
from app.engines.generation.scoring import (
    DEFAULT_CRITERION_WEIGHTS,
    MAX_CANDIDATES,
    SCORING_RULES,
    CandidateScore,
    Check,
    Criterion,
    ScoringConfig,
    analyze_candidate,
    evaluate_candidate,
    order_scores,
    rank_candidates,
)
from app.engines.geometry import analyze_design
from app.engines.geometry import polygon as pg
from tests.generation.candidates import (
    BASE_CELLS,
    Raw,
    attach_bathroom,
    candidate,
    door,
    house,
    programme,
    remove,
)
from tests.geometry.builders import find, grid_house, wall


def score(prog: Programme, doc: Raw, config: Raw | None = None) -> CandidateScore:
    return evaluate_candidate(prog, candidate(doc), ScoringConfig.model_validate(config or {}))


def checks(result: CandidateScore, rule_id: str) -> list[Check]:
    return [c for c in result.checks if c.rule_id == rule_id]


def hard_rules(result: CandidateScore) -> set[str]:
    return {c.rule_id for c in result.hard_violations}


def good_house(prog: Programme) -> Raw:
    return attach_bathroom(house(prog))


# --- registry --------------------------------------------------------------------------------


def test_rule_ids_are_stable_and_own_rules_are_never_mandatory() -> None:
    assert set(SCORING_RULES) == {
        "programme.room_present",
        "geometry.error",
        "geometry.warnings",
        "size.min_width",
        "size.min_area",
        "size.max_area",
        "size.target_area",
        "placement.level",
        "relation.attached_bathroom",
        "relation.staircase_connects_floors",
        "relation.kitchen_dining",
        "relation.living_dining",
        "relation.entrance_living",
        "relation.utility_kitchen",
        "relation.parking_road_access",
        "relation.preference",
        "privacy.bedroom_entrance",
        "daylight.exterior_window",
        "daylight.cross_ventilation",
        "accessibility.bedroom_on_entrance_floor",
        "accessibility.door_width",
        "accessibility.step_free_entrance",
        "construction.max_area",
        "circulation.reachable",
        "utilisation.footprint",
    }
    for rule in SCORING_RULES.values():
        assert rule.default_priority is not Priority.MANDATORY, rule.id
        assert rule.title and rule.description


# --- hard constraints ------------------------------------------------------------------------


def test_a_matching_candidate_is_feasible_with_an_explained_score() -> None:
    prog = programme()
    result = score(prog, good_house(prog))
    assert result.feasible and result.hard_violations == [], [
        c.message for c in result.hard_violations
    ]
    assert 0 < result.preference_score <= 100
    assert {c.criterion for c in result.criteria} >= {Criterion.SIZES, Criterion.RELATIONSHIPS}
    [attached] = checks(result, "relation.attached_bathroom")
    assert (
        attached.met and attached.priority is Priority.MANDATORY and attached.source is Source.BRIEF
    )
    assert [c.key for c in checks(result, "relation.staircase_connects_floors")] == ["0-1"]
    assert all(c.message for c in result.checks)
    assert result.unmet == sorted(result.unmet, key=lambda c: c.satisfaction)


def test_attached_bathroom_without_a_door_is_a_hard_violation() -> None:
    prog = programme()
    result = score(prog, house(prog))  # shares a wall, no door
    assert hard_rules(result) == {"relation.attached_bathroom"} and not result.feasible


def test_missing_programme_room_is_a_hard_violation() -> None:
    prog = programme({"additionalRooms": [{"type": "study"}]})
    result = score(prog, good_house(prog))
    assert [(c.rule_id, c.key) for c in result.hard_violations] == [
        ("programme.room_present", "study-1")
    ]


def test_wrong_room_type_counts_as_missing() -> None:
    prog = programme()
    doc = good_house(prog)
    find(doc, "kitchen-1")["type"] = "store"
    result = score(prog, doc)
    assert ("programme.room_present", "kitchen-1") in {
        (c.rule_id, c.key) for c in result.hard_violations
    }


def test_floors_without_a_staircase_violate_continuity() -> None:
    prog = programme()
    result = score(prog, remove(good_house(prog), "L0-stair"))
    assert "relation.staircase_connects_floors" in hard_rules(result)
    single = programme(floors=1)
    assert checks(score(single, good_house(single)), "relation.staircase_connects_floors") == []


def test_geometry_errors_are_hard_violations() -> None:
    prog = programme()
    doc = good_house(prog)
    ground = doc["building"]["floors"][0]
    ground["rooms"].append(
        {
            "id": "extra",
            "name": "Overlap",
            "type": "store",
            "boundary": find(doc, "living-1")["boundary"],
        }
    )
    result = score(prog, doc)
    errors = checks(result, "geometry.error")
    assert errors and all(not c.met and c.priority is Priority.MANDATORY for c in errors)
    assert any("room.overlap" in c.message for c in errors)


def test_mandatory_preferences_are_hard_and_soft_ones_are_scored() -> None:
    wanted = {"floors": [{"roomType": "master_bedroom", "levels": [1], "priority": "mandatory"}]}
    prog = programme(preferences=wanted)
    result = score(prog, good_house(prog))  # master bedroom is on level 0
    assert hard_rules(result) == {"placement.level"}
    soft = programme(preferences={"floors": [{**wanted["floors"][0], "priority": "strong"}]})
    soft_result = score(soft, good_house(soft))
    assert soft_result.feasible
    assert any(c.rule_id == "placement.level" for c in soft_result.unmet)
    assert next(c for c in soft_result.criteria if c.criterion is Criterion.PLACEMENT).score == 0


def test_mandatory_size_and_construction_limits() -> None:
    prog = programme(
        preferences={
            "sizes": [{"roomType": "living", "minAreaM2": 40, "priority": "mandatory"}],
            "construction": {"maxBuiltUpAreaM2": 20, "priority": "mandatory"},
        }
    )
    result = score(prog, good_house(prog))
    assert hard_rules(result) == {"size.min_area", "construction.max_area"}
    living = next(c for c in result.hard_violations if c.rule_id == "size.min_area")
    assert "minimum 40.00" in living.message and 0 < living.satisfaction < 1


# --- minimum width ---------------------------------------------------------------------------


def width_check(
    outline: list[tuple[float, float]], minimum: Raw | None = None, rtype: str = "living"
) -> tuple[Check, CandidateScore]:
    """M2's width check of one room with these clear corners (100 mm walls)."""
    walled = pg.offset_edges(outline, [-50.0] * len(outline))
    assert walled is not None
    walls = [wall(f"w{i}", a, b, "exterior") for i, (a, b) in enumerate(pg.edges(walled))]
    for w in walls:
        w["thicknessMm"] = 100
    sizes = [{"roomType": rtype, **minimum}] if minimum else []
    brief = {"dining": "none", "parking": {"cars": int(rtype == "parking")}}
    prog = programme(brief, {"sizes": sizes}, floors=1)
    boundary = [{"x": x, "y": y} for x, y in walled]
    only = {"id": f"{rtype}-1", "name": "Room", "type": rtype, "boundary": boundary}
    doc = grid_house(floors=1)
    [floor] = doc["building"]["floors"]
    floor.update(rooms=[only], walls=walls, openings=[], staircases=[])
    result = score(prog, doc)
    source = "preference" if minimum else "practical" if rtype == "parking" else "archnova_default"
    [check] = [c for c in checks(result, "size.min_width") if c.source == source]
    return check, result


def oblong(a: float, b: float) -> list[tuple[float, float]]:
    return [(0, 0), (a, 0), (a, b), (0, b)]


def ell(a: float, b: float, arm_a: float, arm_b: float) -> list[tuple[float, float]]:
    return [(0, 0), (a, 0), (a, arm_b), (arm_a, arm_b), (arm_a, b), (0, b)]


@pytest.mark.parametrize("outline", [oblong(5000, 3150), oblong(3150, 5000)])
@pytest.mark.parametrize("degrees", [0, 30])
def test_either_side_of_a_room_can_meet_a_minimum_width(
    outline: list[tuple[float, float]], degrees: float
) -> None:
    turned = pg.rotate(outline, degrees)
    for minimum, met in ((5000, True), (5003, False)):
        check, result = width_check(turned, {"minWidthMm": minimum, "priority": "mandatory"})
        assert check.met is met, check.message
        # Only the priority makes it a hard constraint, as before.
        assert ("size.min_width" in hard_rules(result)) is not met


def test_a_width_assumes_no_depth_and_the_area_is_checked_separately() -> None:
    narrow = oblong(5000, 1000)
    wanted = {"minWidthMm": 5000, "minAreaM2": 15, "priority": "mandatory"}
    check, result = width_check(narrow, wanted)
    assert check.met and hard_rules(result) >= {"size.min_area"}


def test_the_width_of_an_irregular_room_is_real_floor_not_its_bounding_box() -> None:
    def met(outline: list[tuple[float, float]], minimum: int) -> bool:
        return width_check(outline, {"minWidthMm": minimum, "priority": "mandatory"})[0].met

    main_part = ell(5000, 6000, 3000, 3150)  # 5,000 x 3,150 with a wing to the rear
    assert met(main_part, 6000) and not met(main_part, 6003)
    # Two halves side by side but out of line: 6 m overall, no straight 6 m of floor.
    stepped: list[tuple[float, float]] = [
        (0, 0), (3000, 0), (3000, 2500), (6000, 2500), (6000, 5000), (2000, 5000),
        (2000, 2000), (0, 2000),
    ]  # fmt: skip
    for degrees in (0, 25):
        turned = pg.rotate(stepped, degrees)
        assert met(turned, 5000) and not met(turned, 5003)


def test_an_archnova_default_width_still_needs_the_room_types_depth() -> None:
    """Living: 3,600 wide by 3,500 deep, so a long strip does not pass for a room."""
    for outline, width in (
        (oblong(5000, 3500), 5000),
        (oblong(3500, 5000), 5000),
        (oblong(3400, 6000), 3400),
        (oblong(9000, 1000), 1000),
        (ell(5000, 5000, 1000, 1000), 1000),
    ):
        check, _ = width_check(outline)
        assert f"clear width {width} mm" in check.message
        assert check.priority is Priority.OPTIONAL and check.met is (width >= 3600)
        assert check.satisfaction == pytest.approx(min(1, width / 3600))


def test_a_car_bay_still_needs_its_width_across_the_shorter_side() -> None:
    assert width_check(oblong(5400, 2700), rtype="parking")[0].met
    check, result = width_check(oblong(7300, 2000), rtype="parking")  # enough area, too thin
    assert not check.met and "size.min_width" in hard_rules(result)


def test_a_room_whose_outline_crosses_itself_is_still_scored() -> None:
    crossed: list[tuple[float, float]] = [(0, 3000), (5000, 0), (5000, 4000), (0, 0)]
    doc = grid_house(floors=1)
    doc["building"]["floors"][0]["rooms"][0].update(
        id="living-1", type="living", boundary=[{"x": x, "y": y} for x, y in crossed]
    )
    wanted = {"roomType": "living", "minWidthMm": 3000, "priority": "mandatory"}
    result = score(programme({}, {"sizes": [wanted]}, floors=1), doc)
    assert "geometry.error" in hard_rules(result)


# --- relationship rules ----------------------------------------------------------------------


def satisfaction(result: CandidateScore, rule_id: str) -> list[float]:
    return [c.satisfaction for c in checks(result, rule_id)]


def test_kitchen_dining_living_and_entrance_relations() -> None:
    prog = programme()
    base = score(prog, good_house(prog))
    # Kitchen (r1-0) and dining (r0-1) are diagonal: not next to each other.
    assert satisfaction(base, "relation.kitchen_dining") == [0.0]
    assert satisfaction(base, "relation.living_dining") == [1.0]  # door r0-0 / r0-1
    assert satisfaction(base, "relation.entrance_living") == [1.0]  # entrance opens into living
    # Swap kitchen and living: kitchen next to dining, entrance into the kitchen.
    swapped = attach_bathroom(
        house(
            prog,
            {
                "L0-r0-0": "kitchen-1",
                "L0-r1-0": "living-1",
                "L0-r0-1": "dining-1",
                "L0-r0-2": "master_bedroom-1",
                "L0-r1-2": "bathroom-1",
            },
        )
    )
    other = score(prog, swapped)
    assert satisfaction(other, "relation.kitchen_dining") == [1.0]
    assert satisfaction(other, "relation.living_dining") == [0.0]
    assert satisfaction(other, "relation.entrance_living") == [0.5]  # kitchen opens to living


def test_combined_dining_rooms_are_scored_against_their_own_sizes() -> None:
    for dining, room_id, target in (
        ("with_living", "living-1", 24),
        ("with_kitchen", "kitchen-1", 15),
    ):
        prog = programme({"dining": dining})
        cells = {c: r for c, r in BASE_CELLS.items() if r != "dining-1"}
        result = score(prog, house(prog, cells))
        [present] = [c for c in checks(result, "programme.room_present") if c.key == room_id]
        assert present.met  # still a plain living room or kitchen in the design
        [size] = [c for c in checks(result, "size.target_area") if c.room_ids == [room_id]]
        assert f"target {target}.00" in size.message


def test_kitchen_holding_the_dining_area_is_not_checked() -> None:
    prog = programme({"dining": "with_kitchen"})
    cells = {
        "L0-r0-0": "living-1",
        "L0-r1-0": "kitchen-1",
        "L0-r0-2": "master_bedroom-1",
        "L0-r1-2": "bathroom-1",
    }
    result = score(prog, attach_bathroom(house(prog, cells)))
    assert checks(result, "relation.kitchen_dining") == []


def test_utility_next_to_kitchen_shares_a_wall_only() -> None:
    prog = programme({"additionalRooms": [{"type": "utility"}]})
    cells = {
        "L0-r0-0": "living-1",
        "L0-r1-0": "kitchen-1",
        "L0-r0-1": "dining-1",
        "L0-r0-2": "master_bedroom-1",
        "L0-r1-2": "bathroom-1",
        "L1-r1-0": "utility-1",
    }
    result = score(prog, attach_bathroom(house(prog, cells)))
    assert satisfaction(result, "relation.utility_kitchen") == [0.0]  # different floor


def test_parking_road_access() -> None:
    prog = programme({"parking": {"cars": 1}})
    front = {
        **{
            "L0-r0-0": "living-1",
            "L0-r0-1": "dining-1",
            "L0-r0-2": "master_bedroom-1",
            "L0-r1-2": "bathroom-1",
        },
        "L0-r1-0": "parking-1",
        "L1-r1-0": "kitchen-1",
    }
    result = score(prog, attach_bathroom(house(prog, front)))
    assert satisfaction(result, "relation.parking_road_access") == [1.0]
    rear = {
        "L0-r0-0": "living-1",
        "L0-r1-0": "kitchen-1",
        "L0-r0-1": "dining-1",
        "L0-r0-2": "master_bedroom-1",
        "L0-r1-2": "parking-1",
        "L1-r1-2": "bathroom-1",
    }
    result = score(prog, house(prog, rear))
    assert satisfaction(result, "relation.parking_road_access") == [0.0]
    assert "relation.attached_bathroom" in hard_rules(result)  # bathroom upstairs, no door


def test_bedroom_privacy() -> None:
    prog = programme()
    assert satisfaction(score(prog, good_house(prog)), "privacy.bedroom_entrance") == [1.0]
    exposed = {
        "L0-r0-0": "living-1",
        "L0-r1-0": "kitchen-1",
        "L0-r0-1": "master_bedroom-1",
        "L0-r0-2": "dining-1",
        "L0-r1-2": "bathroom-1",
    }
    doc = house(prog, exposed)
    door(
        doc, "L0-v1", 4000 + 3000 / 2 - 400, "L0-d-att2"
    )  # bedroom r0-1 / r1-1 (stair) — not the bathroom
    result = score(prog, doc)
    [privacy] = checks(result, "privacy.bedroom_entrance")
    assert (
        privacy.satisfaction == 0
        and privacy.priority is Priority.OPTIONAL
        and privacy.source is Source.DEFAULT
    )
    firm = programme(preferences={"privacy": "mandatory"})
    assert "privacy.bedroom_entrance" in hard_rules(score(firm, house(firm, exposed)))


def test_user_relation_preferences() -> None:
    prefs = {
        "adjacency": [
            {
                "roomType": "kitchen",
                "otherType": "dining",
                "relation": "near",
                "priority": "strong",
            },
            {
                "roomType": "master_bedroom",
                "otherType": "kitchen",
                "relation": "apart",
                "priority": "mandatory",
            },
            {
                "roomType": "living",
                "otherType": "kitchen",
                "relation": "connected",
                "priority": "optional",
            },
            {
                "roomType": "bathroom",
                "otherType": "master_bedroom",
                "relation": "adjacent",
                "priority": "optional",
            },
        ]
    }
    prog = programme(preferences=prefs)
    result = score(prog, good_house(prog))
    by_key = {c.key: c for c in checks(result, "relation.preference")}
    assert by_key["kitchen|dining|near"].met  # kitchen -> living -> dining
    assert by_key["master_bedroom|kitchen|apart"].met
    assert by_key["living|kitchen|connected"].met
    assert by_key["bathroom|master_bedroom|adjacent"].met
    assert result.feasible
    close = programme(
        preferences={
            "adjacency": [
                {
                    "roomType": "living",
                    "otherType": "kitchen",
                    "relation": "apart",
                    "priority": "mandatory",
                }
            ]
        }
    )
    assert "relation.preference" in hard_rules(score(close, good_house(close)))


def test_daylight_accessibility_and_unevaluated_checks() -> None:
    prog = programme(
        preferences={
            "daylight": [
                {
                    "roomTypes": ["master_bedroom", "kitchen"],
                    "need": "exterior_window",
                    "priority": "strong",
                }
            ],
            "accessibility": {
                "bedroomOnEntranceFloor": True,
                "minDoorWidthMm": 900,
                "stepFreeEntrance": True,
                "priority": "mandatory",
            },
        }
    )
    result = score(prog, good_house(prog))
    assert satisfaction(result, "daylight.exterior_window") == [
        0.5
    ]  # bedroom (north row) yes, kitchen no
    assert satisfaction(result, "accessibility.bedroom_on_entrance_floor") == [1.0]
    assert "accessibility.door_width" in hard_rules(result)  # 800 mm doors
    [step] = checks(result, "accessibility.step_free_entrance")
    assert not step.evaluated and step not in result.hard_violations


# --- scoring and ranking ---------------------------------------------------------------------


def test_better_relationship_scores_higher() -> None:
    prog = programme()
    worse = score(prog, good_house(prog))
    swapped = attach_bathroom(
        house(
            prog,
            {
                "L0-r0-0": "living-1",
                "L0-r0-1": "kitchen-1",
                "L0-r1-0": "dining-1",
                "L0-r0-2": "master_bedroom-1",
                "L0-r1-2": "bathroom-1",
            },
        )
    )
    better = score(prog, swapped)  # kitchen r0-1 is next to living; dining r1-0 opens to living
    assert (
        satisfaction(better, "relation.kitchen_dining")
        == [0.0]
        == satisfaction(worse, "relation.kitchen_dining")
    )
    connected = programme({"dining": "with_living"})
    joined = attach_bathroom(
        house(
            connected,
            {
                "L0-r0-0": "living-1",
                "L0-r1-0": "kitchen-1",
                "L0-r0-2": "master_bedroom-1",
                "L0-r1-2": "bathroom-1",
            },
        )
    )
    with_dining = score(connected, joined)
    assert satisfaction(with_dining, "relation.kitchen_dining") == [
        1.0
    ]  # kitchen opens to living+dining


def test_a_supplied_analysis_gives_the_same_score_without_reanalysing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    prog = programme()
    cand = candidate(good_house(prog))
    expected = evaluate_candidate(prog, cand)
    analyzed = analyze_candidate(cand)

    def refuse(_: object) -> None:
        raise AssertionError("analysed twice")

    monkeypatch.setattr(scoring, "analyze_design", refuse)
    assert evaluate_candidate(prog, cand, analyzed=analyzed) == expected
    # The same design under another id is still the same design.
    renamed = cand.model_copy(update={"id": "other"})
    assert evaluate_candidate(prog, renamed, analyzed=analyzed).checks == expected.checks


def test_an_analysis_of_another_or_changed_design_is_refused() -> None:
    prog = programme()
    cand = candidate(good_house(prog), "a")
    other = candidate(house(prog), "a")  # same id, no bathroom door
    with pytest.raises(ValueError, match="not of candidate 'a'"):
        evaluate_candidate(prog, cand, analyzed=analyze_candidate(other))
    analyzed = analyze_candidate(cand)
    cand.design.building.floors[0].rooms[0].boundary[0].x += 1
    with pytest.raises(ValueError, match="not of candidate 'a'"):
        evaluate_candidate(prog, cand, analyzed=analyzed)


def test_feasible_candidates_always_outrank_infeasible_ones() -> None:
    prog = programme()
    feasible = candidate(good_house(prog), "feasible")
    broken = candidate(house(prog), "broken")  # attached bathroom without a door
    for config in (
        {},
        {"criterionWeights": {"relationships": 0}},
        {"strongWeight": 100, "optionalWeight": 1},
    ):
        ranking = rank_candidates(prog, [broken, feasible], ScoringConfig.model_validate(config))
        assert [c.candidate_id for c in ranking.candidates] == ["feasible", "broken"]
        assert [c.rank for c in ranking.candidates] == [1, 2]


def _score(cid: str, feasible: bool, violations: int, value: float) -> CandidateScore:
    violation = Check(
        rule_id="geometry.error",
        key="x",
        criterion=Criterion.GEOMETRY,
        priority=Priority.MANDATORY,
        source=Source.PRACTICAL,
        satisfaction=0,
        message="x",
    )
    return CandidateScore(
        candidate_id=cid,
        rank=1,
        feasible=feasible,
        hard_violations=[violation] * (0 if feasible else violations),
        preference_score=value,
        criteria=[],
        unmet=[],
        checks=[],
    )


@settings(max_examples=200, deadline=None)
@given(
    st.lists(
        st.tuples(st.booleans(), st.integers(1, 5), st.floats(0, 100, allow_nan=False)),
        min_size=1,
        max_size=12,
    ),
    st.randoms(use_true_random=False),
)
def test_ranking_never_lets_a_score_compensate_for_a_violation(
    rows: list[tuple[bool, int, float]], rnd: random.Random
) -> None:
    scores = [_score(f"c{i:02d}", f, v, s) for i, (f, v, s) in enumerate(rows)]
    ranked = order_scores(scores)
    shuffled = scores[:]
    rnd.shuffle(shuffled)
    assert [s.candidate_id for s in order_scores(shuffled)] == [s.candidate_id for s in ranked]
    seen_infeasible = False
    for s in ranked:
        if not s.feasible:
            seen_infeasible = True
        assert not (seen_infeasible and s.feasible), (
            "a feasible candidate ranked below an infeasible one"
        )
    feasible = [s.preference_score for s in ranked if s.feasible]
    assert feasible == sorted(feasible, reverse=True)
    assert [s.rank for s in ranked] == list(range(1, len(ranked) + 1))


_OWN_RULES = sorted(r.id for r in SCORING_RULES.values() if r.default_priority is not None)
_PROG = programme()
_REAL = [
    candidate(good_house(_PROG), "feasible"),
    candidate(house(_PROG), "no-door"),  # attached bathroom has no door
    candidate(remove(good_house(_PROG), "L0-stair"), "no-stair"),
    candidate(  # the kitchen's cell stays a corridor
        attach_bathroom(house(_PROG, {k: v for k, v in BASE_CELLS.items() if v != "kitchen-1"})),
        "no-kitchen",
    ),
]


@settings(max_examples=25, deadline=None)
@given(
    weights=st.dictionaries(st.sampled_from(list(Criterion)), st.floats(0, 100)),
    optional=st.floats(0.01, 10),
    extra=st.floats(0, 90),
    overrides=st.lists(
        st.tuples(
            st.sampled_from(_OWN_RULES), st.booleans(), st.sampled_from(["strong", "optional"])
        ),
        max_size=5,
        unique_by=lambda o: o[0],
    ),
    rnd=st.randoms(use_true_random=False),
)
def test_no_configuration_lifts_an_infeasible_candidate(
    weights: dict[Criterion, float],
    optional: float,
    extra: float,
    overrides: list[tuple[str, bool, str]],
    rnd: random.Random,
) -> None:
    config = ScoringConfig.model_validate(
        {
            "criterionWeights": {k.value: v for k, v in weights.items()},
            "optionalWeight": optional,
            "strongWeight": optional + extra,
            "rules": [{"ruleId": r, "enabled": e, "priority": p} for r, e, p in overrides],
        }
    )
    shuffled = _REAL[:]
    rnd.shuffle(shuffled)
    ranking = rank_candidates(_PROG, shuffled, config)
    assert ranking == rank_candidates(_PROG, _REAL, config)
    assert ranking.candidates[0].candidate_id == "feasible" and ranking.candidates[0].feasible
    assert not any(c.feasible for c in ranking.candidates[1:])


def test_ranking_is_deterministic_and_order_independent() -> None:
    prog = programme()
    a = candidate(good_house(prog), "a")
    b = candidate(house(prog), "b")
    first = rank_candidates(prog, [a, b]).model_dump_json()
    assert rank_candidates(prog, [b, a]).model_dump_json() == first
    assert json.loads(first)["rules"][0]["id"] == "programme.room_present"


def test_identical_candidates_tie_break_by_id() -> None:
    prog = programme()
    doc = good_house(prog)
    ranking = rank_candidates(prog, [candidate(copy.deepcopy(doc), "z"), candidate(doc, "a")])
    assert [c.candidate_id for c in ranking.candidates] == ["a", "z"]
    assert ranking.candidates[0].preference_score == ranking.candidates[1].preference_score


def test_candidate_limits() -> None:
    prog = programme()
    doc = good_house(prog)
    with pytest.raises(ValueError, match="unique"):
        rank_candidates(prog, [candidate(doc, "a"), candidate(doc, "a")])
    with pytest.raises(ValueError, match=f"at most {MAX_CANDIDATES}"):
        rank_candidates(prog, [candidate(doc, f"c{i}") for i in range(MAX_CANDIDATES + 1)])


# --- configuration ---------------------------------------------------------------------------


def test_overrides_change_only_archnova_rules() -> None:
    prog = programme()
    doc = good_house(prog)
    off = score(prog, doc, {"rules": [{"ruleId": "relation.kitchen_dining", "enabled": False}]})
    assert checks(off, "relation.kitchen_dining") == []
    softer = score(
        prog, doc, {"rules": [{"ruleId": "relation.kitchen_dining", "priority": "optional"}]}
    )
    assert checks(softer, "relation.kitchen_dining")[0].priority is Priority.OPTIONAL
    for bad, match in (
        ({"ruleId": "relation.kitchen_dining", "priority": "mandatory"}, "not mandatory"),
        ({"ruleId": "relation.attached_bathroom", "enabled": False}, "checks the programme"),
        ({"ruleId": "no.such", "enabled": False}, "unknown rule"),
    ):
        with pytest.raises(ValidationError, match=match):
            ScoringConfig.model_validate({"rules": [bad]})
    with pytest.raises(ValidationError, match="at least optionalWeight"):
        ScoringConfig.model_validate({"strongWeight": 1, "optionalWeight": 2})


def test_criterion_weights_shift_the_score_but_not_feasibility() -> None:
    prog = programme()
    doc = good_house(prog)
    plain = score(prog, doc)
    zero = {c.value: 0 for c in Criterion}
    only_relations = score(prog, doc, {"criterionWeights": {**zero, "relationships": 1}})
    relations = next(c for c in only_relations.criteria if c.criterion is Criterion.RELATIONSHIPS)
    assert only_relations.preference_score == relations.score
    assert only_relations.feasible == plain.feasible
    # A partial dict changes only the criteria it names; the rest keep their defaults.
    weights = ScoringConfig.model_validate({"criterionWeights": {"relationships": 0}})
    assert weights.criterion_weights[Criterion.RELATIONSHIPS] == 0
    assert weights.criterion_weights[Criterion.SIZES] == DEFAULT_CRITERION_WEIGHTS[Criterion.SIZES]
    without = score(prog, doc, {"criterionWeights": {"relationships": 0}})
    assert without.preference_score != 100.0


def test_mandatory_target_area_is_met_within_tolerance() -> None:
    prog = programme()
    analysis = analyze_design(candidate(good_house(prog)).design)
    [living] = [r for f in analysis.floors for r in f.rooms if r.id == "living-1"]
    actual = living.clear.area_m2
    for offset, feasible in ((0.004, True), (-0.004, True), (0.5, False)):
        target = {"roomType": "living", "targetAreaM2": actual + offset, "priority": "mandatory"}
        firm = programme(preferences={"sizes": [target]})
        result = score(firm, good_house(firm))
        assert ("size.target_area" not in hard_rules(result)) is feasible, offset


@pytest.mark.parametrize("reverse_walls", [False, True])
@pytest.mark.parametrize(
    ("walls", "met"),
    [
        ("ns", True),  # opposite
        ("ew", True),  # opposite
        ("ne", True),
        ("sw", True),
        ("n", False),
        ("nn", False),  # two windows, one direction
        ("ee", False),
    ],
)
def test_cross_ventilation_compares_the_directions_windows_face(
    walls: str, met: bool, reverse_walls: bool
) -> None:
    prog = programme(
        {"bedrooms": 0, "bathrooms": 0, "attachedBathrooms": 0},
        {
            "daylight": [
                {"roomTypes": ["living"], "need": "cross_ventilation", "priority": "mandatory"}
            ]
        },
        floors=1,
    )
    doc = grid_house(cols=(5000,), rows=(5000,), floors=1, stair_cell=(9, 9))
    floor = doc["building"]["floors"][0]
    floor["rooms"][0].update({"id": "living-1", "type": "living"})
    floor["openings"] = [
        {
            "id": f"win-{i}",
            "wallId": f"L0-ext-{side}",
            "kind": "window",
            "offsetMm": 500 + 2000 * i,
            "widthMm": 1000,
            "heightMm": 1200,
            "sillHeightMm": 900,
        }
        for i, side in enumerate(walls)
    ]
    if reverse_walls:  # the drawing direction of one wall must not matter
        wall = find(doc, f"L0-ext-{walls[0]}")
        wall["start"], wall["end"] = wall["end"], wall["start"]
    assert satisfaction(score(prog, doc), "daylight.cross_ventilation") == [1.0 if met else 0.0]


def test_windows_facing_the_same_way_from_two_walls_do_not_cross_ventilate() -> None:
    """An L-shaped room with north windows in two parallel, stepped-back walls."""
    prog = programme(
        {"bedrooms": 0, "bathrooms": 0, "attachedBathrooms": 0},
        {
            "daylight": [
                {"roomTypes": ["living"], "need": "cross_ventilation", "priority": "strong"}
            ]
        },
        floors=1,
    )
    doc = grid_house(cols=(6000,), rows=(6000,), floors=1, stair_cell=(9, 9))
    floor = doc["building"]["floors"][0]
    corners = [(0, 0), (6000, 0), (6000, 3000), (3000, 3000), (3000, 6000), (0, 6000)]
    corners = [(x + 2000, y + 4000) for x, y in corners]
    floor["rooms"][0].update(
        {"id": "living-1", "type": "living", "boundary": [{"x": x, "y": y} for x, y in corners]}
    )
    floor["walls"] = [
        wall(f"w{i}", a, b, "exterior")
        for i, (a, b) in enumerate(zip(corners, corners[1:] + corners[:1], strict=True))
    ]
    # w2 and w4 both face north; draw one of them the other way round.
    floor["walls"][4]["start"], floor["walls"][4]["end"] = (
        floor["walls"][4]["end"],
        floor["walls"][4]["start"],
    )
    floor["openings"] = [
        {
            "id": f"win-{i}",
            "wallId": f"w{i}",
            "kind": "window",
            "offsetMm": 1000,
            "widthMm": 1000,
            "heightMm": 1200,
            "sillHeightMm": 900,
        }
        for i in (2, 4)
    ]
    assert satisfaction(score(prog, doc), "daylight.cross_ventilation") == [0.0]


def test_repeated_daylight_preferences_keep_check_ids_unique() -> None:
    need = {"roomTypes": ["kitchen", "master_bedroom"], "need": "exterior_window"}
    prog = programme(
        preferences={
            "daylight": [
                {**need, "priority": "strong"},
                {**need, "roomTypes": ["master_bedroom", "kitchen"], "priority": "mandatory"},
            ]
        }
    )
    result = score(prog, good_house(prog))
    ids = [(c.rule_id, c.key) for c in result.checks]
    assert len(ids) == len(set(ids))
    assert [c.key for c in checks(result, "daylight.exterior_window")] == [
        "0|kitchen|master_bedroom",
        "1|kitchen|master_bedroom",
    ]
    assert "daylight.exterior_window" in hard_rules(result)  # kitchen has no window

"""Requirements normalisation: brief + preferences + site → programme."""

import ast
from collections import Counter
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from pydantic import ValidationError

from app.engines.generation import (
    PLANNING_DEFAULTS,
    CombinedType,
    NormalizeRequest,
    Priority,
    Programme,
    SizeKind,
    Source,
    normalize_requirements,
)
from app.engines.geometry.building import programme_issues
from app.engines.geometry.issues import Severity
from app.schemas.design.models import DesignDocument, RoomType
from app.schemas.requirements import BuildingRequirements
from tests.geometry.builders import grid_house, rect, site

Raw = dict[str, Any]
G = {"level": 0, "name": "Ground", "heightMm": 3000}
F1 = {"level": 1, "name": "First", "heightMm": 3000}


def normalize(
    requirements: Raw | None = None,
    preferences: Raw | None = None,
    floors: list[Raw] | None = None,
    **extra: Any,
) -> Programme:
    return normalize_requirements(
        NormalizeRequest.model_validate(
            {
                "requirements": requirements or {},
                "preferences": preferences or {},
                "floors": floors or [G],
                **extra,
            }
        )
    )


def codes(programme: Programme, severity: Severity | None = None) -> set[str]:
    return {i.code for i in programme.issues if severity is None or i.severity is severity}


def room(programme: Programme, room_id: str) -> Any:
    return next(r for r in programme.rooms if r.id == room_id)


# --- rooms from the brief ------------------------------------------------------------------


def test_typical_brief_becomes_named_mandatory_rooms() -> None:
    p = normalize(
        {
            "bedrooms": 3,
            "bathrooms": 3,
            "attachedBathrooms": 2,
            "additionalRooms": [{"type": "pooja"}, {"type": "study"}],
            "customRooms": [{"name": "Gym", "approxAreaSqm": 12}],
            "balconies": 1,
        },
        floors=[G, F1],
    )
    assert [r.id for r in p.rooms] == [
        "living-1",
        "dining-1",
        "kitchen-1",
        "master_bedroom-1",
        "bedroom-2",
        "bedroom-3",
        "bathroom-1",
        "bathroom-2",
        "bathroom-3",
        "pooja-1",
        "study-1",
        "balcony-1",
        "custom-1",
        "parking-1",
    ]
    assert room(p, "bedroom-2").name == "Bedroom 2"
    assert all(r.priority is Priority.MANDATORY and r.source is Source.BRIEF for r in p.rooms)
    # Attached bathrooms go to the master bedroom first, then the next bedroom.
    assert room(p, "bathroom-1").attached_to == "master_bedroom-1"
    assert room(p, "bathroom-2").attached_to == "bedroom-2"
    assert (
        room(p, "bathroom-3").attached_to is None
        and room(p, "bathroom-3").name == "Common bathroom"
    )
    assert p.staircase.required and p.staircase.levels == [0, 1]
    assert p.feasible and p.issues == []


@pytest.mark.parametrize(
    ("dining", "dining_rooms", "living_dining", "kitchen_dining"),
    [
        ("separate", 1, False, False),
        ("with_living", 0, True, False),
        ("with_kitchen", 0, False, True),
        ("none", 0, False, False),
    ],
)
def test_dining_arrangement(
    dining: str, dining_rooms: int, living_dining: bool, kitchen_dining: bool
) -> None:
    p = normalize({"dining": dining, "kitchen": {"style": "open"}})
    assert sum(r.type is RoomType.DINING for r in p.rooms) == dining_rooms
    assert room(p, "living-1").includes_dining is living_dining
    kitchen = room(p, "kitchen-1")
    assert kitchen.includes_dining is kitchen_dining and kitchen.kitchen_style == "open"


@pytest.mark.parametrize(
    ("dining", "room_id", "combined", "sizes"),
    [
        ("with_living", "living-1", CombinedType.LIVING_WITH_DINING, (3600, 18, 24)),
        ("with_kitchen", "kitchen-1", CombinedType.KITCHEN_WITH_DINING, (2700, 12, 15)),
    ],
)
def test_a_room_with_a_dining_area_is_planned_larger(
    dining: str, room_id: str, combined: CombinedType, sizes: tuple[float, float, float]
) -> None:
    p = normalize({"dining": dining, "livingRooms": 2, "kitchen": {"count": 2}})
    r = room(p, room_id)
    assert r.planning_type is combined
    assert tuple(t.value for t in r.sizes) == sizes
    # Everything else is sized as before, and in a design it is still the plain type.
    assert r.type in (RoomType.LIVING, RoomType.KITCHEN)
    for other in p.rooms:
        if other.id != room_id and other.type in PLANNING_DEFAULTS:
            assert other.planning_type is other.type
            assert tuple(t.value for t in other.sizes) == PLANNING_DEFAULTS[other.type]


def test_a_living_size_still_applies_when_it_holds_the_dining_area() -> None:
    p = normalize(
        {"dining": "with_living"},
        {"sizes": [{"roomType": "living", "targetAreaM2": 20, "priority": "mandatory"}]},
    )
    target = next(t for t in room(p, "living-1").sizes if t.kind is SizeKind.TARGET_AREA_M2)
    assert (target.value, target.priority, target.source) == (
        20,
        Priority.MANDATORY,
        Source.PREFERENCE,
    )


def test_parking_is_sized_for_the_vehicles_and_kept_at_ground_level() -> None:
    p = normalize({"parking": {"cars": 2, "twoWheelers": 2}})
    parking = room(p, "parking-1")
    sizes = {(t.kind, t.source): t for t in parking.sizes}
    assert sizes[SizeKind.MIN_AREA_M2, Source.PRACTICAL].value == pytest.approx(2 * 14.58 + 2 * 2.4)
    assert sizes[SizeKind.MIN_WIDTH_MM, Source.PRACTICAL].value == 2700
    assert [(pl.levels, pl.priority) for pl in parking.placements] == [([0], Priority.MANDATORY)]
    assert not any(r.type is RoomType.PARKING for r in normalize({"parking": {"cars": 0}}).rooms)
    # A larger user minimum counts in the estimate, not the smaller practical one.
    bigger = normalize(
        {"parking": {"cars": 1}},
        {"sizes": [{"roomType": "parking", "minAreaM2": 30, "priority": "strong"}]},
    )
    smaller = normalize({"parking": {"cars": 1}})
    assert bigger.area.estimated_min_area_m2 - smaller.area.estimated_min_area_m2 == pytest.approx(
        30 - 14.58
    )


def _brief_strategy() -> st.SearchStrategy[BuildingRequirements]:
    @st.composite
    def build(draw: st.DrawFn) -> BuildingRequirements:
        bedrooms = draw(st.integers(0, 6))
        bathrooms = draw(st.integers(0, 6))
        attached = draw(st.integers(0, min(bedrooms, bathrooms)))
        extras = draw(
            st.lists(
                st.sampled_from(
                    [
                        "guest_bedroom",
                        "children_bedroom",
                        "pooja",
                        "study",
                        "utility",
                        "store",
                        "foyer",
                        "toilet",
                    ]
                ),
                unique=True,
                max_size=4,
            )
        )
        return BuildingRequirements.model_validate(
            {
                "bedrooms": bedrooms,
                "bathrooms": bathrooms,
                "attachedBathrooms": attached,
                "livingRooms": draw(st.integers(0, 2)),
                "kitchen": {"count": draw(st.integers(0, 2))},
                "dining": draw(
                    st.sampled_from(["separate", "with_living", "with_kitchen", "none"])
                ),
                "balconies": draw(st.integers(0, 3)),
                "parking": {
                    "cars": draw(st.integers(0, 3)),
                    "twoWheelers": draw(st.integers(0, 2)),
                },
                "additionalRooms": [{"type": t, "count": draw(st.integers(1, 2))} for t in extras],
            }
        )

    return build()


@settings(max_examples=60, deadline=None)
@given(brief=_brief_strategy())
def test_programme_satisfies_the_geometry_engines_brief_check(brief: BuildingRequirements) -> None:
    """Placing exactly the programme's rooms gives no Phase 4 `programme.room_count` issue."""
    p = normalize(brief.model_dump(mode="json", by_alias=True))
    doc = grid_house(floors=1)
    floor = doc["building"]["floors"][0]
    floor["rooms"] = [
        {
            "id": r.id,
            "name": r.name,
            "type": r.type.value,
            "boundary": rect(i * 1000, 0, i * 1000 + 900, 900),
        }
        for i, r in enumerate(p.rooms)
    ] or floor["rooms"][:0]
    floor["walls"], floor["openings"], floor["staircases"] = [], [], []
    design = DesignDocument.model_validate(doc)
    assert programme_issues(design, brief) == []
    ids = [r.id for r in p.rooms]
    assert len(ids) == len(set(ids))


# --- sizes and priorities ------------------------------------------------------------------


def test_defaults_are_optional_and_user_sizes_replace_them_per_kind() -> None:
    p = normalize(
        {"bedrooms": 2},
        {"sizes": [{"roomType": "bedroom", "minAreaM2": 11, "priority": "strong"}]},
    )
    bedroom = {(t.kind, t.source): t for t in room(p, "bedroom-2").sizes}
    assert bedroom[SizeKind.MIN_AREA_M2, Source.PREFERENCE].value == 11
    assert bedroom[SizeKind.MIN_AREA_M2, Source.PREFERENCE].priority is Priority.STRONG
    assert (SizeKind.MIN_AREA_M2, Source.DEFAULT) not in bedroom  # replaced
    width, _, target = PLANNING_DEFAULTS[RoomType.BEDROOM]
    assert bedroom[SizeKind.MIN_WIDTH_MM, Source.DEFAULT].value == width  # kept
    assert bedroom[SizeKind.TARGET_AREA_M2, Source.DEFAULT].value == target
    for r in p.rooms:
        for t in r.sizes:
            if t.source is Source.DEFAULT:
                assert t.priority is Priority.OPTIONAL
    # The master bedroom is a different room type: untouched.
    master = {t.source for t in room(p, "master_bedroom-1").sizes}
    assert master == {Source.DEFAULT}


def test_custom_room_approximate_area_is_an_optional_target() -> None:
    p = normalize({"customRooms": [{"name": "Gym", "approxAreaSqm": 12}]})
    sizes = room(p, "custom-1").sizes
    target = next(t for t in sizes if t.source is Source.BRIEF)
    assert (target.kind, target.value, target.priority) == (
        SizeKind.TARGET_AREA_M2,
        12,
        Priority.OPTIONAL,
    )


_PRIORITIES = st.sampled_from(list(Priority))
_TYPES = st.sampled_from(
    ["living", "kitchen", "master_bedroom", "bedroom", "bathroom", "study", "parking"]
)


@settings(max_examples=80, deadline=None)
@given(
    size_priorities=st.dictionaries(_TYPES, _PRIORITIES, max_size=5),
    floor_priorities=st.dictionaries(_TYPES, _PRIORITIES, max_size=5),
    adjacency=st.lists(
        st.tuples(
            _TYPES, _TYPES, st.sampled_from(["adjacent", "connected", "near", "apart"]), _PRIORITIES
        ),
        max_size=6,
        unique_by=lambda x: (frozenset((x[0], x[1])), x[2]),
    ),
)
def test_preferences_keep_their_priority_and_are_never_made_mandatory(
    size_priorities: dict[str, Priority],
    floor_priorities: dict[str, Priority],
    adjacency: list[tuple[str, str, str, Priority]],
) -> None:
    p = normalize(
        {"bedrooms": 3, "bathrooms": 2, "attachedBathrooms": 1, "parking": {"cars": 1}},
        {
            "sizes": [
                {"roomType": t, "minAreaM2": 9, "priority": pr} for t, pr in size_priorities.items()
            ],
            "floors": [
                {"roomType": t, "levels": [0, 1], "priority": pr}
                for t, pr in floor_priorities.items()
            ],
            "adjacency": [
                {"roomType": a, "otherType": b, "relation": rel, "priority": pr}
                for a, b, rel, pr in adjacency
            ],
        },
        floors=[G, F1],
    )
    for r in p.rooms:
        for t in r.sizes:
            if t.source is Source.PREFERENCE:
                assert t.priority is size_priorities[r.type.value]
        for pl in r.placements:
            if pl.source is Source.PREFERENCE:
                assert pl.priority is floor_priorities[r.type.value]
    given_rel = {(a, b, rel): pr for a, b, rel, pr in adjacency}
    for rel in p.relations:
        assert rel.source is Source.PREFERENCE
        assert (
            rel.priority is given_rel[rel.room_type.value, rel.other_type.value, rel.relation.value]
        )
    # Every mandatory item comes from the brief, a practical need, or a mandatory preference.
    mandatory_pref_types = {t for t, pr in size_priorities.items() if pr is Priority.MANDATORY}
    for r in p.rooms:
        for t in r.sizes:
            if t.priority is Priority.MANDATORY and t.source is Source.PREFERENCE:
                assert r.type.value in mandatory_pref_types


def test_one_size_or_floor_preference_per_room_type() -> None:
    for key, item in (
        ("sizes", {"roomType": "bedroom", "minAreaM2": 9, "priority": "strong"}),
        ("floors", {"roomType": "bedroom", "levels": [0], "priority": "strong"}),
    ):
        with pytest.raises(ValidationError, match="one entry per room type"):
            NormalizeRequest.model_validate(
                {"requirements": {}, "floors": [G], "preferences": {key: [item, item]}}
            )


def test_preferences_need_a_priority() -> None:
    with pytest.raises(ValidationError, match="priority"):
        NormalizeRequest.model_validate(
            {
                "requirements": {},
                "floors": [G],
                "preferences": {"sizes": [{"roomType": "living", "minAreaM2": 9}]},
            }
        )


# --- conflicts are reported, not resolved --------------------------------------------------


def test_preference_for_a_room_not_in_the_brief_adds_no_room() -> None:
    p = normalize(
        {"additionalRooms": []},
        {
            "sizes": [{"roomType": "study", "minAreaM2": 9, "priority": "mandatory"}],
            "adjacency": [
                {
                    "roomType": "study",
                    "otherType": "living",
                    "relation": "near",
                    "priority": "strong",
                }
            ],
        },
    )
    assert not any(r.type is RoomType.STUDY for r in p.rooms)
    assert p.relations == []
    assert codes(p) == {"preference.unknown_room"} and p.feasible


def test_no_staircase_with_two_floors_is_an_error() -> None:
    p = normalize({"staircase": "none"}, floors=[G, F1])
    assert "staircase.missing" in codes(p, Severity.ERROR) and not p.feasible
    assert not p.staircase.required


@pytest.mark.parametrize(
    ("priority", "severity"), [("mandatory", Severity.ERROR), ("strong", Severity.WARNING)]
)
def test_contradictory_adjacency(priority: str, severity: Severity) -> None:
    p = normalize(
        {"bedrooms": 2},
        {
            "adjacency": [
                {
                    "roomType": "kitchen",
                    "otherType": "master_bedroom",
                    "relation": "apart",
                    "priority": "mandatory",
                },
                {
                    "roomType": "master_bedroom",
                    "otherType": "kitchen",
                    "relation": "adjacent",
                    "priority": priority,
                },
            ]
        },
    )
    assert "adjacency.contradictory" in codes(p, severity)
    assert len(p.relations) == 2  # both kept: the user decides


def test_same_type_relation_needs_two_rooms() -> None:
    pref = {
        "adjacency": [
            {
                "roomType": "bedroom",
                "otherType": "bedroom",
                "relation": "apart",
                "priority": "strong",
            }
        ]
    }
    assert "preference.needs_two_rooms" in codes(normalize({"bedrooms": 2}, pref))
    assert len(normalize({"bedrooms": 3}, pref).relations) == 1


def test_inconsistent_sizes() -> None:
    p = normalize(
        {},
        {
            "sizes": [
                {"roomType": "living", "minAreaM2": 20, "maxAreaM2": 15, "priority": "mandatory"}
            ]
        },
    )
    assert "size.inconsistent" in codes(p, Severity.ERROR)
    p = normalize(
        {},
        {
            "sizes": [
                {"roomType": "living", "targetAreaM2": 25, "maxAreaM2": 20, "priority": "optional"}
            ]
        },
    )
    assert "size.inconsistent" in codes(p, Severity.WARNING) and p.feasible


def test_a_minimum_width_implies_no_area() -> None:
    """5,000 x 3,150 mm is 15.75 m²: wide enough and under the maximum."""
    size = {"roomType": "living", "minWidthMm": 5000, "maxAreaM2": 16, "priority": "mandatory"}
    p = normalize({}, {"sizes": [size]})
    assert "size.inconsistent" not in codes(p) and p.feasible
    assert p.area.mandatory_min_area_m2 == normalize().area.mandatory_min_area_m2


def test_floor_preferences() -> None:
    p = normalize(
        {"bedrooms": 2, "parking": {"cars": 1}},
        {
            "floors": [
                {"roomType": "bedroom", "levels": [1, 5], "priority": "strong"},
                {"roomType": "parking", "levels": [1], "priority": "mandatory"},
            ]
        },
        floors=[G, F1],
    )
    assert room(p, "bedroom-2").placements[0].levels == [1]  # level 5 dropped, reported
    assert "preference.unknown_level" in codes(p, Severity.WARNING)
    assert "floor.conflict" in codes(p, Severity.ERROR)  # parking must be at ground level
    assert not p.feasible
    only_unknown = normalize(
        {}, {"floors": [{"roomType": "living", "levels": [3], "priority": "mandatory"}]}
    )
    assert "preference.unknown_level" in codes(only_unknown, Severity.ERROR)


def test_accessibility_bedroom_on_entrance_floor() -> None:
    pref: Raw = {"accessibility": {"bedroomOnEntranceFloor": True, "priority": "mandatory"}}
    assert "accessibility.no_bedroom" in codes(
        normalize({"bedrooms": 0, "bathrooms": 1, "attachedBathrooms": 0}, pref)
    )
    upstairs = {
        **pref,
        "floors": [
            {"roomType": "master_bedroom", "levels": [1], "priority": "mandatory"},
            {"roomType": "bedroom", "levels": [1], "priority": "mandatory"},
        ],
    }
    p = normalize({"bedrooms": 2}, upstairs, floors=[G, F1])
    assert "accessibility.bedroom_floor" in codes(p, Severity.ERROR)


# --- site, floors, area --------------------------------------------------------------------


def test_area_capacity_from_the_buildable_area() -> None:
    p = normalize({"bedrooms": 2}, floors=[G, F1], site=site(12000, 18000))
    # 12 x 18 m plot, setbacks 3 m front and 1.5 m elsewhere: 9 x 13.5 m footprint.
    assert p.area.buildable_footprint_m2 == pytest.approx(121.5)
    assert p.area.floor_area_capacity_m2 == pytest.approx(243.0)
    assert p.area.target_area_m2 >= p.area.estimated_min_area_m2 > p.area.mandatory_min_area_m2
    assert p.feasible


def test_small_plot_is_tight_or_insufficient() -> None:
    tiny = site(6000, 8000, setbacks=(2000, 1000, 1000, 1000))  # 4 x 5 m footprint
    p = normalize({"bedrooms": 3}, site=tiny)
    assert "area.tight" in codes(p, Severity.WARNING) and p.feasible  # based on defaults only
    firm = normalize(
        {"bedrooms": 3},
        {"sizes": [{"roomType": "bedroom", "minAreaM2": 15, "priority": "mandatory"}]},
        site=tiny,
    )
    assert "area.insufficient" in codes(firm, Severity.ERROR) and not firm.feasible


def test_plot_with_no_buildable_area() -> None:
    p = normalize({}, site=site(6000, 6000, setbacks=(3000, 3000, 3000, 3000)))
    assert codes(p, Severity.ERROR) == {"site.no_buildable_area"}  # not also area.insufficient
    assert p.area.floor_area_capacity_m2 == 0


def test_floor_limits_and_construction_caps() -> None:
    p = normalize({}, floors=[G, F1], constraints={"maxFloors": 1})
    assert "floors.exceed_limit" in codes(p, Severity.ERROR)
    budget = normalize(
        {"bedrooms": 3},
        {
            "sizes": [{"roomType": "bedroom", "minAreaM2": 12, "priority": "mandatory"}],
            "construction": {
                "budgetAmount": 1_000_000,
                "costPerM2": 50_000,
                "currency": "INR",
                "priority": "mandatory",
            },
        },
    )
    [cap] = budget.construction
    assert cap.max_built_up_area_m2 == 20 and "INR" in cap.derivation
    assert "area.exceeds_construction_limit" in codes(budget, Severity.ERROR)
    with pytest.raises(ValidationError, match="together"):
        normalize({}, {"construction": {"budgetAmount": 10, "priority": "strong"}})


def test_parking_without_a_road_and_basements() -> None:
    p = normalize(
        {"parking": {"cars": 1}},
        floors=[{"level": -1, "name": "B", "heightMm": 3000}, G],
        site=site(roads=()),
    )
    assert {"parking.no_road", "floors.basement_not_counted"} <= codes(p)


def test_floors_must_form_a_stack() -> None:
    with pytest.raises(ValidationError, match="ground floor"):
        NormalizeRequest.model_validate({"requirements": {}, "floors": [F1]})


# --- Vastu, notes, determinism -------------------------------------------------------------


def test_vastu_preferences_only_when_enabled() -> None:
    placements = [{"roomType": "kitchen", "zones": ["SE", "NW"], "priority": "strong"}]
    off = normalize({}, {"vastu": {"enabled": False, "placements": placements}})
    assert "vastu.disabled" in codes(off) and off.vastu.placements == []
    on = normalize(
        {},
        {
            "vastu": {
                "enabled": True,
                "placements": [
                    *placements,
                    {"roomType": "pooja", "zones": ["NE"], "priority": "strong"},
                ],
            }
        },
        site=site(),
    )
    assert [p.room_type for p in on.vastu.placements] == [
        RoomType.KITCHEN
    ]  # no pooja room in brief
    assert {"vastu.user_preferences_only", "vastu.check_north", "preference.unknown_room"} <= codes(
        on
    )


def test_notes_are_kept_but_flagged_as_not_interpreted() -> None:
    p = normalize({"notes": "Lots of light please"})
    assert p.notes == "Lots of light please"
    assert "notes.not_interpreted" in codes(p, Severity.INFO) and p.feasible


def test_normalisation_is_deterministic_and_sorted() -> None:
    args: Raw = {
        "requirements": {"bedrooms": 3, "notes": "x", "staircase": "none"},
        "preferences": {"vastu": {"enabled": True}},
        "floors": [F1, G],
        "site": site(),
    }
    first = normalize_requirements(NormalizeRequest.model_validate(args)).model_dump_json()
    assert normalize_requirements(NormalizeRequest.model_validate(args)).model_dump_json() == first
    p = normalize_requirements(NormalizeRequest.model_validate(args))
    assert [f.level for f in p.floors] == [0, 1]
    rank = {Severity.ERROR: 0, Severity.WARNING: 1, Severity.INFO: 2}
    assert [rank[i.severity] for i in p.issues] == sorted(rank[i.severity] for i in p.issues)
    assert Counter(i.severity for i in p.issues)[Severity.ERROR] == 1


def _forbidden_imports(package: Path) -> list[str]:
    """Imports outside the allowed list in ``package`` and all its subpackages."""
    allowed = (
        "__future__",
        "collections",
        "dataclasses",
        "enum",
        "hashlib",
        "itertools",
        "math",
        "re",
        "typing",
        "pydantic",
        "shapely",  # pure geometry, used by candidate scoring
        "app.engines",
        "app.schemas",
    )
    found: list[str] = []
    for path in sorted(package.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            else:
                continue
            found += [
                f"{path.relative_to(package).as_posix()}: {name}"
                for name in names
                if not any(name == a or name.startswith(a + ".") for a in allowed)
            ]
    return found


def test_generation_engine_imports_no_llm_network_or_database_code() -> None:
    """The deterministic engine may use the geometry engine, but no I/O (ADR-027)."""
    package = Path(__file__).resolve().parents[2] / "app" / "engines" / "generation"
    assert (package / "layout" / "models.py").exists()
    assert _forbidden_imports(package) == []


def test_the_import_guard_sees_subpackages(tmp_path: Path) -> None:
    (tmp_path / "layout").mkdir()
    (tmp_path / "ok.py").write_text("import math\n", encoding="utf-8")
    (tmp_path / "layout" / "bad.py").write_text("import random, httpx\n", encoding="utf-8")
    assert _forbidden_imports(tmp_path) == ["layout/bad.py: random", "layout/bad.py: httpx"]

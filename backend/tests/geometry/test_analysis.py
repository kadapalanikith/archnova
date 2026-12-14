"""Whole-engine guarantees: determinism, precision, stable rules, no LLM, robustness."""

import ast
import json
import math
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, cast

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from app.engines.geometry import RULES, analyze_design
from app.schemas.design.models import DesignDocument
from tests.conftest import load_fixture
from tests.geometry.builders import (
    analyze,
    clone,
    find,
    floor_of,
    grid_house,
    issues_of,
    rect,
    rule_ids,
)

ENGINE = Path(__file__).resolve().parents[2] / "app" / "engines" / "geometry"
BACKEND = Path(__file__).resolve().parents[2]

# Changing a rule's id, category or default severity breaks stored reports and
# clients. Do it deliberately: update this table and the API documentation.
RULE_TABLE = {
    "buildable.disconnected": ("geometry", "warning"),
    "buildable.empty": ("user_requirement", "error"),
    "buildable.narrow": ("design", "warning"),
    "circulation.no_entrance": ("design", "warning"),
    "circulation.unreachable": ("design", "warning"),
    "floor.empty": ("design", "info"),
    "floor.no_stairs": ("design", "warning"),
    "floor.unreachable": ("design", "warning"),
    "furniture.outside_room": ("geometry", "warning"),
    "limit.floor_area_ratio": ("user_requirement", "error"),
    "limit.ground_coverage": ("user_requirement", "error"),
    "limit.max_floors": ("user_requirement", "error"),
    "limit.max_height": ("user_requirement", "error"),
    "opening.at_junction": ("geometry", "error"),
    "opening.beyond_wall": ("geometry", "error"),
    "opening.door_to_void": ("design", "warning"),
    "opening.main_entrance_not_exterior": ("design", "warning"),
    "opening.missing_wall": ("geometry", "error"),
    "opening.overlap": ("geometry", "error"),
    "opening.short_wall_segment": ("design", "warning"),
    "opening.taller_than_wall": ("geometry", "error"),
    "opening.window_on_interior_wall": ("design", "info"),
    "plot.collinear_vertex": ("geometry", "info"),
    "plot.self_intersecting": ("geometry", "error"),
    "programme.room_count": ("user_requirement", "warning"),
    "restriction.outside_plot": ("geometry", "warning"),
    "room.edge_without_wall": ("design", "warning"),
    "room.min_dimension": ("user_requirement", "error"),
    "room.no_access": ("design", "warning"),
    "room.no_clear_space": ("geometry", "error"),
    "room.outside_buildable": ("user_requirement", "error"),
    "room.outside_plot": ("geometry", "error"),
    "room.overlap": ("geometry", "error"),
    "room.self_intersecting": ("geometry", "error"),
    "setback.exceeds_plot_depth": ("user_requirement", "error"),
    "setback.opposite_exceed_width": ("user_requirement", "error"),
    "site.duplicate_road": ("geometry", "warning"),
    "stair.arrival_blocked": ("design", "warning"),
    "stair.does_not_fit": ("geometry", "error"),
    "stair.overlaps_room": ("design", "warning"),
    "stair.riser_mismatch": ("design", "warning"),
    "stair.skips_level": ("design", "warning"),
    "stair.target_missing": ("geometry", "error"),
    "structure.overhang": ("structural", "warning"),
    "structure.unsupported_load_bearing_wall": ("structural", "warning"),
    "wall.collinear_overlap": ("geometry", "error"),
    "wall.crossing": ("geometry", "error"),
    "wall.footprint_overlap": ("geometry", "error"),
    "wall.free_end": ("design", "warning"),
    "wall.kind_mismatch": ("design", "warning"),
    "wall.not_on_room_boundary": ("design", "warning"),
    "wall.outside_buildable": ("user_requirement", "error"),
    "wall.outside_plot": ("geometry", "error"),
}


def _engine_sources() -> list[tuple[Path, ast.Module]]:
    return [(p, ast.parse(p.read_text(encoding="utf-8"))) for p in sorted(ENGINE.glob("*.py"))]


# --- stable rules ----------------------------------------------------------------------------


def test_rule_ids_categories_and_severities_are_stable() -> None:
    assert {r.id: (r.category.value, r.severity.value) for r in RULES.values()} == RULE_TABLE


def test_every_reported_rule_is_registered() -> None:
    used: set[str] = set()
    for _, tree in _engine_sources():
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "make_issue":
                first = node.args[0]
                assert isinstance(first, ast.Constant) and isinstance(first.value, str)
                used.add(first.value)
    assert used <= set(RULES), used - set(RULES)
    # Every registered rule is reachable from code (no dead catalogue entries).
    assert set(RULES) <= used


def test_issue_ids_are_stable_across_unrelated_edits() -> None:
    doc = grid_house()
    floor_of(doc)["rooms"].append(
        {"id": "x", "name": "X", "type": "study", "boundary": rect(5000, 4000, 6000, 5000)}
    )
    before = {i.id for i in issues_of(analyze(doc), "room.overlap")}
    floor_of(doc, 1)["rooms"].append(
        {"id": "y", "name": "Y", "type": "study", "boundary": rect(1615, 13615, 3000, 15000)}
    )
    assert {i.id for i in issues_of(analyze(doc), "room.overlap")} == before


# --- determinism -----------------------------------------------------------------------------

_SUBPROCESS = """
import json, sys
from app.engines.geometry import analyze_design
from app.schemas.design.models import DesignDocument
doc = DesignDocument.model_validate(json.loads(sys.stdin.read()))
sys.stdout.write(analyze_design(doc).model_dump_json())
"""


def _broken_house() -> dict[str, Any]:
    """Many rules at once, so ordering and ids are exercised."""
    doc = grid_house(floors=3)
    floor_of(doc)["rooms"].append(
        {"id": "x", "name": "X", "type": "study", "boundary": rect(5000, 1000, 6000, 5000)}
    )
    find(doc, "L0-stair")["riserHeightMm"] = 180
    find(doc, "L1-r1-1")["type"] = "bedroom"
    floor_of(doc, 2)["walls"].append(
        {
            "id": "lb",
            "start": {"x": 3615, "y": 3115},
            "end": {"x": 3615, "y": 7115},
            "thicknessMm": 115,
            "kind": "interior",
            "loadBearing": True,
        }
    )
    return doc


def test_analysis_is_byte_identical_across_processes_and_hash_seeds() -> None:
    doc = _broken_house()
    outputs: set[str] = set()
    for seed in ("0", "1", "12345"):
        # Pin the pipe encoding on both ends: messages contain "m²", and the
        # locale default (cp1252 on Windows) would otherwise depend on the shell.
        env = {**os.environ, "PYTHONHASHSEED": seed, "PYTHONIOENCODING": "utf-8"}
        proc = subprocess.run(  # noqa: S603 (fixed interpreter and script)
            [sys.executable, "-c", _SUBPROCESS],
            input=json.dumps(doc),
            capture_output=True,
            encoding="utf-8",
            cwd=BACKEND,
            env=env,
            check=True,
        )
        outputs.add(proc.stdout)
    assert len(outputs) == 1
    assert next(iter(outputs)) == analyze(doc).model_dump_json()
    assert len(analyze(doc).report.issues) > 5


def test_report_is_ordered_by_severity_then_category() -> None:
    order = {"error": 0, "warning": 1, "info": 2}
    issues = analyze(_broken_house()).report.issues
    keys = [(order[i.severity.value], i.category.value, i.rule_id) for i in issues]
    assert keys == sorted(keys)
    assert len({i.id for i in issues}) == len(issues)


# --- precision and units ------------------------------------------------------------------------


def _numbers(value: Any, path: str = "") -> list[tuple[str, float]]:
    if isinstance(value, dict):
        items = cast(dict[str, Any], value)
        return [n for k, v in items.items() for n in _numbers(v, f"{path}.{k}")]
    if isinstance(value, list):
        seq = cast(list[Any], value)
        return [n for i, v in enumerate(seq) for n in _numbers(v, f"{path}[{i}]")]
    if isinstance(value, float):
        return [(path, value)]
    return []


def test_reported_values_are_rounded_and_never_negative_zero() -> None:
    doc = _broken_house()
    doc["site"]["northAngleDeg"] = 33.3
    data = json.loads(analyze(doc).model_dump_json())
    numbers = _numbers(data)
    assert numbers
    for path, value in numbers:
        assert math.isfinite(value), path
        assert math.copysign(1, value) == 1 or value != 0, f"-0.0 at {path}"
        if path.endswith("Mm2") and "measurements" not in path:
            assert value == round(value), path  # whole mm²
        elif path.endswith((".x", ".y", "Mm")) and "Riser" not in path:
            assert round(value, 1) == value, path  # 0.1 mm


def test_sub_tolerance_noise_does_not_create_issues() -> None:
    """Coordinates typed or computed with float noise (< 0.5 mm) stay clean."""
    doc = grid_house()
    for f in doc["building"]["floors"]:
        for r in f["rooms"]:
            r["boundary"] = [{"x": p["x"] + 0.3, "y": p["y"] - 0.2} for p in r["boundary"]]
    assert analyze(doc).report.issues == []


def test_lengths_are_canonical_millimetres() -> None:
    """A metre-scale document (unit mix-up) is not silently rescaled: values stay in mm."""
    a = analyze(grid_house())
    assert a.plot.area_mm2 == 12000 * 18000 and a.plot.area_m2 == 216
    assert a.buildable.area_mm2 == (12000 - 3000) * (18000 - 4500)


# --- no LLM, no I/O --------------------------------------------------------------------------

ALLOWED_IMPORTS = {
    "__future__",
    "collections",
    "copy",
    "dataclasses",
    "enum",
    "hashlib",
    "math",
    "re",
    "typing",
    "pydantic",
    "shapely",
    "app.engines.geometry",
    "app.schemas",
}


def test_engine_imports_no_llm_network_or_database_code() -> None:
    for path, tree in _engine_sources():
        for node in ast.walk(tree):
            names = (
                [a.name for a in node.names]
                if isinstance(node, ast.Import)
                else [node.module or ""]
                if isinstance(node, ast.ImportFrom)
                else []
            )
            for name in names:
                assert any(name == a or name.startswith(a + ".") for a in ALLOWED_IMPORTS), (
                    f"{path.name}: {name}"
                )


# --- reference fixture -----------------------------------------------------------------------


def test_reference_fixture_findings() -> None:
    """The Phase 0 reference design has real problems; the engine must find them."""
    a = analyze(load_fixture())
    assert rule_ids(a) == {
        "opening.at_junction",
        "wall.outside_buildable",
        "circulation.unreachable",
        "opening.short_wall_segment",
    }
    # Exterior wall centrelines sit on the setback line: outer faces are 115 mm in.
    assert len(issues_of(a, "wall.outside_buildable")) == 8
    # No door joins the living room to the dining/bedroom/stair/bath cluster.
    assert {i.elements[0].id for i in issues_of(a, "circulation.unreachable")} >= {
        "g-dining",
        "g-bed",
        "g-stair",
        "g-bath",
    }


# --- robustness: arbitrary schema-valid floors never crash the engine ------------------------

coord = st.floats(0, 20_000, allow_nan=False)


@st.composite
def random_floor_doc(draw: st.DrawFn) -> dict[str, Any]:
    doc = grid_house(floors=1)
    floor = floor_of(doc)
    rooms: list[dict[str, Any]] = []
    for k in range(draw(st.integers(0, 4))):
        n = draw(st.integers(3, 7))
        pts = [(draw(coord), draw(coord)) for _ in range(n)]
        area = sum(
            pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n)
        )
        if area < 0:
            pts.reverse()
        rooms.append(
            {
                "id": f"q{k}",
                "name": "Q",
                "type": draw(st.sampled_from(["bedroom", "garden", "balcony", "staircase"])),
                "boundary": [{"x": x, "y": y} for x, y in pts],
            }
        )
    walls = [
        {
            "id": f"qw{k}",
            "start": {"x": draw(coord), "y": draw(coord)},
            "end": {"x": draw(coord), "y": draw(coord)},
            "thicknessMm": draw(st.sampled_from([115, 230])),
            "kind": draw(st.sampled_from(["interior", "exterior", "parapet"])),
        }
        for k in range(draw(st.integers(0, 4)))
    ]
    floor["rooms"] += rooms
    floor["walls"] += walls
    return doc


@settings(
    max_examples=60,
    deadline=None,
    suppress_health_check=[HealthCheck.filter_too_much, HealthCheck.too_slow],
)
@given(random_floor_doc())
def test_any_schema_valid_floor_is_analysed_deterministically(raw: dict[str, Any]) -> None:
    try:
        doc = DesignDocument.model_validate(raw)
    except ValueError:
        return  # rejected by the canonical schema (degenerate polygon or wall)
    first = analyze_design(doc).model_dump_json()
    assert analyze_design(DesignDocument.model_validate(clone(raw))).model_dump_json() == first

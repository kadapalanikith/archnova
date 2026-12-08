"""Validation results: rule catalogue, issue identity, report assembly."""

import pytest

from app.engines.geometry import RULES, IssueCategory, Severity
from app.engines.geometry.issues import (
    DISCLAIMER,
    Basis,
    ElementKind,
    ElementRef,
    build_report,
    make_issue,
    mm,
    mm2,
    ratio,
)

ROOM_A = ElementRef(kind=ElementKind.ROOM, id="a", floor_id="f0")
ROOM_B = ElementRef(kind=ElementKind.ROOM, id="b", floor_id="f0")


def test_catalogue_ids_are_dotted_snake_case_and_unique() -> None:
    for rule_id, rule in RULES.items():
        assert rule.id == rule_id
        group, _, name = rule_id.partition(".")
        assert group and name and rule_id == rule_id.lower() and " " not in rule_id
        assert rule.title and rule.description


def test_basis_matches_category() -> None:
    """User-input rules are never presented as geometric facts, and vice versa."""
    for rule in RULES.values():
        if rule.category is IssueCategory.USER_REQUIREMENT:
            assert rule.basis is Basis.USER_INPUT, rule.id
        if rule.basis is Basis.ARCHNOVA_DEFAULT:
            assert "default" in rule.description.lower(), rule.id
        if rule.category is IssueCategory.STRUCTURAL:
            assert "structural engineer" in rule.description, rule.id
            assert rule.severity is not Severity.ERROR, rule.id  # observations, never a verdict


def test_unknown_rule_is_a_programming_error() -> None:
    with pytest.raises(KeyError):
        make_issue("no.such_rule", [ROOM_A], "x")


def test_issue_id_ignores_element_order_but_not_key_or_rule() -> None:
    one = make_issue("room.overlap", [ROOM_A, ROOM_B], "m1")
    two = make_issue("room.overlap", [ROOM_B, ROOM_A], "a different message")
    assert one.id == two.id and len(one.id) == 16
    assert [e.id for e in two.elements] == ["a", "b"]  # sorted
    assert make_issue("room.overlap", [ROOM_A, ROOM_B], "m", key="k").id != one.id
    assert (
        make_issue("room.outside_plot", [ROOM_A], "m").id
        != make_issue("room.outside_buildable", [ROOM_A], "m").id
    )


def test_rule_defaults_and_overrides() -> None:
    issue = make_issue("room.outside_buildable", [ROOM_A], "m")
    assert (issue.severity, issue.category) == (Severity.ERROR, IssueCategory.USER_REQUIREMENT)
    lowered = make_issue(
        "room.min_dimension",
        [ROOM_A],
        "m",
        severity=Severity.WARNING,
        category=IssueCategory.REGULATION,
    )
    assert (lowered.severity, lowered.category) == (Severity.WARNING, IssueCategory.REGULATION)
    assert lowered.rule_id == "room.min_dimension"  # the rule id never changes


def test_measurements_are_rounded_with_units() -> None:
    assert mm("w", 1234.5678).model_dump() == {"name": "w", "value": 1234.6, "unit": "mm"}
    assert mm2("a", 10.5).value == 10.0 and mm2("a", 11.5).value == 12.0
    assert ratio("r", 2 / 3).value == 0.666667
    assert str(mm("z", -0.01).value) == "0.0"


def test_report_counts_orders_and_flags_geometry_validity() -> None:
    issues = [
        make_issue("floor.empty", [ElementRef(kind=ElementKind.FLOOR, id="f1")], "info"),
        make_issue("room.outside_buildable", [ROOM_A], "user error"),
        make_issue("wall.free_end", [ElementRef(kind=ElementKind.WALL, id="w")], "w", key="end"),
    ]
    report = build_report(issues)
    assert [i.severity for i in report.issues] == [Severity.ERROR, Severity.WARNING, Severity.INFO]
    assert (report.summary.errors, report.summary.warnings, report.summary.infos) == (1, 1, 1)
    assert set(report.summary.by_category) == {c.value for c in IssueCategory}
    assert report.summary.by_category["user_requirement"] == 1
    # A user-requirement error is not a geometry error.
    assert report.geometry_valid
    assert (
        report.disclaimer == DISCLAIMER and "not architectural or structural approval" in DISCLAIMER
    )

    with_geometry_error = build_report([*issues, make_issue("room.overlap", [ROOM_A, ROOM_B], "x")])
    assert not with_geometry_error.geometry_valid
    assert (
        with_geometry_error.issues[0].rule_id == "room.overlap"
    )  # geometry before user_requirement


def test_duplicate_findings_keep_unique_ids() -> None:
    dup = make_issue("room.overlap", [ROOM_A, ROOM_B], "x")
    report = build_report([dup, dup, dup])
    assert [i.id for i in report.issues] == [dup.id, f"{dup.id}-2", f"{dup.id}-3"]


def test_report_is_independent_of_input_order() -> None:
    issues = [
        make_issue("room.overlap", [ROOM_A, ROOM_B], "x"),
        make_issue("room.no_access", [ROOM_A], "y"),
        make_issue("room.no_access", [ROOM_B], "z"),
        make_issue("floor.empty", [ElementRef(kind=ElementKind.FLOOR, id="f1")], "e"),
    ]
    forward = build_report(issues).model_dump_json()
    assert build_report(list(reversed(issues))).model_dump_json() == forward


def test_empty_report() -> None:
    report = build_report([])
    assert report.issues == [] and report.geometry_valid
    assert report.summary.errors == report.summary.warnings == report.summary.infos == 0

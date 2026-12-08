"""Measurement conversions to and from canonical millimetres."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.engines.geometry import units as u

# --- units ----------------------------------------------------------------------------------


def test_length_and_area_conversions_are_exact() -> None:
    assert u.to_mm(1, u.LengthUnit.FOOT) == 304.8
    assert u.convert_length(12, u.LengthUnit.INCH, u.LengthUnit.FOOT) == pytest.approx(1)
    assert u.area_to_mm2(1, u.AreaUnit.M2) == 1e6
    assert u.convert_area(1, u.AreaUnit.ACRE, u.AreaUnit.M2) == pytest.approx(4046.8564224)
    assert u.convert_area(1, u.AreaUnit.CENT, u.AreaUnit.FT2) == pytest.approx(435.6)
    assert u.convert_area(1, u.AreaUnit.HECTARE, u.AreaUnit.M2) == 10_000
    assert u.snap_mm(1234.56) == 1235.0
    assert u.snap_mm(1234.56, 5) == 1235.0
    with pytest.raises(ValueError):
        u.snap_mm(1, 0)


def test_feet_and_inches() -> None:
    assert u.format_feet_inches(3657.6) == "12'0\""
    assert u.format_feet_inches(3810) == "12'6\""
    assert u.format_feet_inches(-304.8) == "-1'0\""
    assert u.format_feet_inches(3822.7, inch_fraction=2) == "12'6 1/2\""
    assert u.parse_feet_inches("12'6\"") == pytest.approx(3810)
    assert u.parse_feet_inches("12 ft 6 in") == pytest.approx(3810)
    assert u.parse_feet_inches('6"') == pytest.approx(152.4)
    for bad in ("", "12", "abc", "12'6'"):
        with pytest.raises(ValueError):
            u.parse_feet_inches(bad)


@settings(max_examples=200, deadline=None)
@given(st.floats(0, 1e6), st.sampled_from(list(u.LengthUnit)), st.sampled_from(list(u.LengthUnit)))
def test_length_round_trip(value: float, a: u.LengthUnit, b: u.LengthUnit) -> None:
    there = u.convert_length(value, a, b)
    assert u.convert_length(there, b, a) == pytest.approx(value, rel=1e-12, abs=1e-9)


# --- units: remaining cases ----------------------------------------------------------------------


def test_every_unit_has_a_factor_and_areas_round_trip() -> None:
    assert set(u.MM_PER) == set(u.LengthUnit) and set(u.MM2_PER) == set(u.AreaUnit)
    assert u.MM2_PER[u.AreaUnit.FT2] == pytest.approx(u.MM_PER[u.LengthUnit.FOOT] ** 2)
    assert u.convert_area(1, u.AreaUnit.YD2, u.AreaUnit.FT2) == pytest.approx(9)
    assert u.from_mm(914.4, u.LengthUnit.YARD) == 1


@settings(max_examples=200, deadline=None)
@given(st.floats(0, 1e7), st.sampled_from(list(u.AreaUnit)), st.sampled_from(list(u.AreaUnit)))
def test_area_round_trip(value: float, a: u.AreaUnit, b: u.AreaUnit) -> None:
    assert u.convert_area(u.convert_area(value, a, b), b, a) == pytest.approx(
        value, rel=1e-12, abs=1e-9
    )


def test_feet_inches_edge_cases() -> None:
    assert u.format_feet_inches(3657.5) == "12'0\""  # 143.996 in rounds up to a whole foot
    assert u.format_feet_inches(12.7, inch_fraction=2) == "0'1/2\""
    assert u.parse_feet_inches("12 FEET") == pytest.approx(3657.6)
    assert u.parse_feet_inches("1 foot 1 inch") == pytest.approx(330.2)
    with pytest.raises(ValueError):
        u.format_feet_inches(100, inch_fraction=0)


@settings(max_examples=200, deadline=None)
@given(st.integers(0, 2000), st.integers(0, 11))
def test_feet_inches_round_trip(feet: int, inches: int) -> None:
    text = u.format_feet_inches(u.parse_feet_inches(f"{feet}'{inches}\""))
    assert text == f"{feet}'{inches}\""


def test_conversion_factors_are_the_exact_definitions() -> None:
    # International foot/inch/yard and acre are defined exactly; no rounding.
    assert u.MM_PER[u.LengthUnit.INCH] * 12 == pytest.approx(u.MM_PER[u.LengthUnit.FOOT], abs=1e-12)
    assert u.MM_PER[u.LengthUnit.FOOT] * 3 == pytest.approx(u.MM_PER[u.LengthUnit.YARD], abs=1e-12)
    assert u.MM2_PER[u.AreaUnit.CENT] * 100 == pytest.approx(u.MM2_PER[u.AreaUnit.ACRE], rel=1e-15)
    assert u.to_mm(0, u.LengthUnit.FOOT) == 0
    assert u.to_mm(-2, u.LengthUnit.M) == -2000  # coordinates may be negative


def test_snap_to_grid() -> None:
    assert u.snap_mm(1234.4) == 1234.0
    assert u.snap_mm(-0.4) == 0.0 and str(u.snap_mm(-0.4)) == "0.0"
    assert u.snap_mm(1237.4, 5) == 1235.0
    assert u.snap_mm(12.0, 0.5) == 12.0
    with pytest.raises(ValueError):
        u.snap_mm(1, -5)


@pytest.mark.parametrize(
    ("mm", "fraction", "text"),
    [
        (0.0, 1, "0'0\""),
        (25.4, 1, "0'1\""),
        (3949.7, 2, "12'11 1/2\""),
        (3962.0, 1, "13'0\""),  # 155.98 in rounds to 156 in = 13 ft exactly
        (3.175, 8, "0'1/8\""),
    ],
)
def test_format_feet_inches_carries_and_fractions(mm: float, fraction: int, text: str) -> None:
    assert u.format_feet_inches(mm, inch_fraction=fraction) == text


@pytest.mark.parametrize("bad", ["12 m", "ft", "'", "-3'", "12'6\" extra", "1e3'"])
def test_parse_feet_inches_rejects_other_text(bad: str) -> None:
    with pytest.raises(ValueError):
        u.parse_feet_inches(bad)

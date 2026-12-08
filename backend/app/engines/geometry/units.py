"""Measurement conversions to and from canonical millimetres.

Only exact, definitional factors are used (the international foot is
exactly 304.8 mm; the international acre is exactly 4046.8564224 m²).
Regional land units whose size varies by state (bigha, guntha in some
areas, ground, kanal…) are deliberately absent.
"""

from __future__ import annotations

import math
import re
from enum import StrEnum


class LengthUnit(StrEnum):
    MM = "mm"
    CM = "cm"
    M = "m"
    INCH = "in"
    FOOT = "ft"
    YARD = "yd"


class AreaUnit(StrEnum):
    MM2 = "mm2"
    M2 = "m2"
    FT2 = "ft2"
    YD2 = "yd2"
    ACRE = "acre"
    HECTARE = "ha"
    CENT = "cent"  # 1/100 acre, exactly 435.6 ft²


MM_PER: dict[LengthUnit, float] = {
    LengthUnit.MM: 1.0,
    LengthUnit.CM: 10.0,
    LengthUnit.M: 1000.0,
    LengthUnit.INCH: 25.4,
    LengthUnit.FOOT: 304.8,
    LengthUnit.YARD: 914.4,
}

MM2_PER: dict[AreaUnit, float] = {
    AreaUnit.MM2: 1.0,
    AreaUnit.M2: 1_000_000.0,
    AreaUnit.FT2: 304.8**2,
    AreaUnit.YD2: 914.4**2,
    AreaUnit.ACRE: 4046.8564224 * 1_000_000.0,
    AreaUnit.HECTARE: 10_000 * 1_000_000.0,
    AreaUnit.CENT: 40.468564224 * 1_000_000.0,
}


def to_mm(value: float, unit: LengthUnit) -> float:
    return value * MM_PER[unit]


def from_mm(value_mm: float, unit: LengthUnit) -> float:
    return value_mm / MM_PER[unit]


def convert_length(value: float, from_unit: LengthUnit, to_unit: LengthUnit) -> float:
    return from_mm(to_mm(value, from_unit), to_unit)


def area_to_mm2(value: float, unit: AreaUnit) -> float:
    return value * MM2_PER[unit]


def area_from_mm2(value_mm2: float, unit: AreaUnit) -> float:
    return value_mm2 / MM2_PER[unit]


def convert_area(value: float, from_unit: AreaUnit, to_unit: AreaUnit) -> float:
    return area_from_mm2(area_to_mm2(value, from_unit), to_unit)


def snap_mm(value_mm: float, step_mm: float = 1.0) -> float:
    """Snap to a grid (the schema stores floats; tools snap to whole mm)."""
    if step_mm <= 0:
        raise ValueError("step must be positive")
    return round(value_mm / step_mm) * step_mm + 0.0


def format_feet_inches(value_mm: float, *, inch_fraction: int = 1) -> str:
    """``3657.6`` → ``12'0"``. ``inch_fraction`` rounds inches to 1/n."""
    if inch_fraction < 1:
        raise ValueError("inch_fraction must be at least 1")
    sign = "-" if value_mm < 0 else ""
    total_in = round(abs(value_mm) / 25.4 * inch_fraction) / inch_fraction
    feet = int(total_in // 12)
    inches = total_in - feet * 12
    if math.isclose(inches, 12.0):
        feet, inches = feet + 1, 0.0
    text = f"{inches:g}" if inch_fraction == 1 else _fraction(inches, inch_fraction)
    return f"{sign}{feet}'{text}\""


def _fraction(inches: float, denominator: int) -> str:
    whole = int(inches)
    numerator = round((inches - whole) * denominator)
    if numerator == 0:
        return str(whole)
    g = math.gcd(numerator, denominator)
    return (
        f"{whole} {numerator // g}/{denominator // g}"
        if whole
        else f"{numerator // g}/{denominator // g}"
    )


_FT_IN = re.compile(
    r"""^\s*(?:(?P<ft>\d+(?:\.\d+)?)\s*(?:'|ft|feet|foot))?\s*
        (?:(?P<inch>\d+(?:\.\d+)?)\s*(?:"|in|inch|inches)?)?\s*$""",
    re.VERBOSE | re.IGNORECASE,
)


def parse_feet_inches(text: str) -> float:
    """``12'6"``, ``12 ft 6 in``, ``12'`` or ``6"`` → millimetres."""
    match = _FT_IN.match(text)
    has_unit = re.search(r"['\"]|ft|feet|foot|in", text, re.IGNORECASE) is not None
    if not match or not has_unit or (match.group("ft") is None and match.group("inch") is None):
        raise ValueError(f"not a feet-and-inches length: {text!r}")
    feet = float(match.group("ft") or 0)
    inches = float(match.group("inch") or 0)
    return (feet * 12 + inches) * 25.4

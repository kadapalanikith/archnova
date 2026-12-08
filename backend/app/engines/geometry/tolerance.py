"""Numeric tolerances and output rounding shared by the whole engine.

Every length is in millimetres (the canonical schema's unit). Floating-point
noise is absorbed by one tolerance, ``LENGTH_EPS_MM``, used consistently for
"same point", "on this line" and "this overlap is real". Values the engine
*reports* are rounded so that equal inputs always serialise to equal JSON.
"""

from __future__ import annotations

# Same as the schema's coincidence tolerance (models._EPSILON_MM).
LENGTH_EPS_MM = 0.5
# Two rooms are adjacent when their boundaries share at least this length.
# (Rooms touching only at a corner share ~0 mm.)
MIN_SHARED_EDGE_MM = 2.0
# Distance from a wall face at which the engine samples "what is on this side".
SIDE_PROBE_MM = 20.0


def round_length(value: float) -> float:
    """Lengths and coordinates are reported to 0.1 mm."""
    return round(value, 1) + 0.0  # + 0.0 turns -0.0 into 0.0


def round_area(value: float) -> float:
    """Areas are reported in whole mm²."""
    return round(value) + 0.0


def area_m2(value_mm2: float) -> float:
    return round(value_mm2 / 1_000_000, 4) + 0.0


def round_angle(value: float) -> float:
    return round(value, 3) % 360.0 + 0.0


def round_ratio(value: float) -> float:
    return round(value, 6) + 0.0

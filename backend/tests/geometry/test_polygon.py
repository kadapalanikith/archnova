"""Pure polygon maths, transforms, bearings and rounding (incl. property tests)."""

import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.engines.geometry import polygon as pg

SQUARE = [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0)]
L_SHAPE = [
    (0.0, 0.0),
    (6000.0, 0.0),
    (6000.0, 3000.0),
    (3000.0, 3000.0),
    (3000.0, 6000.0),
    (0.0, 6000.0),
]

# --- measures and orientation -------------------------------------------------


def test_signed_area_orientation() -> None:
    assert pg.signed_area(SQUARE) == 100
    assert pg.signed_area(list(reversed(SQUARE))) == -100
    assert pg.is_ccw(SQUARE)
    assert pg.perimeter(SQUARE) == 40


def test_interior_angles_and_convexity() -> None:
    assert pg.interior_angles(SQUARE) == pytest.approx([90, 90, 90, 90])
    angles = pg.interior_angles(L_SHAPE)
    assert angles[3] == pytest.approx(270)  # the reflex corner
    assert not pg.is_convex(L_SHAPE)
    assert pg.is_convex(SQUARE)


def test_orient_ccw_maps_edges_like_the_app() -> None:
    clockwise = [(0.0, 0.0), (0.0, 10.0), (10.0, 10.0), (10.0, 0.0)]
    ccw, source = pg.orient_ccw(clockwise)
    assert ccw == [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0)]
    # New edge k is old edge source[k], traversed backwards.
    for k, old in enumerate(source):
        new_a, new_b = ccw[k], ccw[(k + 1) % 4]
        old_a, old_b = clockwise[old], clockwise[(old + 1) % 4]
        assert (new_a, new_b) == (old_b, old_a)


def test_collinear_vertices() -> None:
    pts = [(0.0, 0.0), (5.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0)]
    assert pg.collinear_vertices(pts) == [1]


# --- self-intersection ----------------------------------------------------------


def test_bowtie_crosses() -> None:
    bowtie = [(0.0, 0.0), (10.0, 10.0), (10.0, 0.0), (0.0, 10.0)]
    found = pg.self_intersections(bowtie)
    assert [(f.edge_a, f.edge_b) for f in found] == [(0, 2)]
    assert found[0].point == pytest.approx((5.0, 5.0))


def test_vertex_touching_another_edge_is_reported() -> None:
    # Vertex 4 (5, 0) touches edge 0 — a pinched polygon.
    pinched = [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (5.0, 5.0), (5.0, 0.0), (0.0, 10.0)]
    assert pg.self_intersections(pinched)
    assert not pg.is_simple(pinched)


def test_fold_back_is_reported() -> None:
    folded = [(0.0, 0.0), (10.0, 0.0), (5.0, 0.0), (5.0, 5.0)]
    assert pg.self_intersections(folded)


def test_redundant_collinear_vertex_is_not_a_crossing() -> None:
    assert pg.self_intersections([(0.0, 0.0), (5.0, 0.0), (10.0, 0.0), (10.0, 10.0)]) == []
    assert pg.is_simple(L_SHAPE)


def test_segment_contact_kinds() -> None:
    assert pg.segment_contact((0, 0), (10, 0), (5, -5), (5, 5)).kind == "point"
    overlap = pg.segment_contact((0, 0), (10, 0), (4, 0), (20, 0))
    assert overlap.kind == "overlap" and overlap.overlap == ((4, 0), (10, 0))
    assert pg.segment_contact((0, 0), (10, 0), (0, 1), (10, 1)).kind == "none"
    # Within tolerance (0.5 mm) counts as touching.
    assert pg.segment_contact((0, 0), (10, 0), (5, 0.4), (5, 9)).kind == "point"
    assert pg.segment_contact((0, 0), (10, 0), (5, 0.6), (5, 9)).kind == "none"


# --- offsets -----------------------------------------------------------------------


def test_offset_rectangle_per_edge() -> None:
    rect = [(0.0, 0.0), (4000.0, 0.0), (4000.0, 3000.0), (0.0, 3000.0)]
    inner = pg.offset_edges(rect, [115, 57.5, 115, 57.5])
    assert inner is not None
    flat = [c for p in inner for c in p]
    assert flat == pytest.approx([57.5, 115.0, 3942.5, 115.0, 3942.5, 2885.0, 57.5, 2885.0])
    outer = pg.offset_edges(rect, [-115, -115, -115, -115])
    assert pg.signed_area(outer or []) == pytest.approx(4230 * 3230)


def test_offset_l_shape_keeps_sharp_reflex_corner() -> None:
    inner = pg.offset_edges(L_SHAPE, [100.0] * 6)
    assert inner is not None
    assert (2900.0, 2900.0) in [(round(x, 6), round(y, 6)) for x, y in inner]


def test_offset_too_large_returns_none() -> None:
    assert pg.offset_edges(SQUARE, [6.0, 6.0, 6.0, 6.0]) is None


# --- transforms and north ------------------------------------------------------------


def test_plan_to_world_follows_schema_convention() -> None:
    # northAngleDeg = 90: plan +x is true north, so plan +y points west.
    east, north = pg.plan_to_world((1.0, 0.0), 90)
    assert (east, north) == pytest.approx((0.0, 1.0))
    assert pg.plan_to_world((0.0, 1.0), 90) == pytest.approx((-1.0, 0.0))
    assert pg.bearing_of((0.0, -1.0), 0) == pytest.approx(180)  # the app's FRONT faces south
    assert pg.compass_point(pg.bearing_of((0.0, -1.0), 30)) == "SE"


# --- property-based ---------------------------------------------------------------------

coord = st.floats(min_value=-50_000, max_value=50_000, allow_nan=False, allow_infinity=False)


@st.composite
def star_polygons(draw: st.DrawFn) -> list[tuple[float, float]]:
    """Simple polygons: vertices at increasing angles around a centre."""
    n = draw(st.integers(min_value=3, max_value=12))
    cx, cy = draw(coord), draw(coord)
    radii = draw(st.lists(st.floats(1000, 20_000), min_size=n, max_size=n))
    return [
        (cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n))
        for k, r in enumerate(radii)
    ]


@settings(max_examples=150, deadline=None)
@given(star_polygons(), st.floats(0, 360), coord, coord)
def test_rigid_motions_preserve_area_and_simplicity(
    poly: list[tuple[float, float]], angle: float, dx: float, dy: float
) -> None:
    moved = pg.translate(pg.rotate(poly, angle, poly[0]), dx, dy)
    assert pg.signed_area(moved) == pytest.approx(pg.signed_area(poly), rel=1e-9)
    assert pg.is_simple(moved)
    assert pg.is_ccw(moved)


@settings(max_examples=150, deadline=None)
@given(star_polygons())
def test_orient_ccw_is_idempotent_and_preserves_area(poly: list[tuple[float, float]]) -> None:
    reversed_poly = [poly[0], *reversed(poly[1:])]
    fixed, source = pg.orient_ccw(reversed_poly)
    assert pg.is_ccw(fixed)
    assert sorted(source) == list(range(len(poly)))
    assert pg.orient_ccw(fixed)[0] == fixed
    assert abs(pg.signed_area(fixed)) == pytest.approx(abs(pg.signed_area(poly)))


@settings(max_examples=200, deadline=None)
@given(st.floats(-1e6, 1e6), st.floats(-1e6, 1e6), st.floats(0, 359.999))
def test_world_and_plan_are_inverse(x: float, y: float, angle: float) -> None:
    back = pg.world_to_plan(pg.plan_to_world((x, y), angle), angle)
    assert back == pytest.approx((x, y), abs=1e-6)


@settings(max_examples=100, deadline=None)
@given(st.floats(2000, 30_000), st.floats(2000, 30_000), st.floats(0, 900), st.floats(0, 900))
def test_rectangle_offset_area_is_exact(w: float, h: float, dx: float, dy: float) -> None:
    rect = [(0.0, 0.0), (w, 0.0), (w, h), (0.0, h)]
    inner = pg.offset_edges(rect, [dy, dx, dy, dx])
    assert inner is not None
    assert pg.signed_area(inner) == pytest.approx((w - 2 * dx) * (h - 2 * dy), rel=1e-9)


# --- sweep equals brute force ------------------------------------------------------------------


def _brute_force_intersections(pts: list[tuple[float, float]]) -> list[tuple[int, int]]:
    n = len(pts)
    segs = pg.edges(pts)
    out: list[tuple[int, int]] = []
    for i in range(n):
        for j in range(i + 1, n):
            contact = pg.segment_contact(*segs[i], *segs[j])
            adjacent = j == i + 1 or (i == 0 and j == n - 1)
            if contact.kind == "none":
                continue
            if adjacent and not (
                contact.kind == "overlap"
                and contact.overlap
                and pg.distance(*contact.overlap) > 0.5
            ):
                continue
            out.append((i, j))
    return out


small = st.integers(-20, 20).map(lambda v: v * 500.0)  # a coarse grid makes touches likely


@settings(max_examples=300, deadline=None)
@given(st.lists(st.tuples(small, small), min_size=3, max_size=12))
def test_sweep_finds_exactly_the_brute_force_intersections(pts: list[tuple[float, float]]) -> None:
    found = [(f.edge_a, f.edge_b) for f in pg.self_intersections(pts)]
    assert found == _brute_force_intersections(pts)


@settings(max_examples=300, deadline=None)
@given(
    st.tuples(small, small),
    st.tuples(small, small),
    st.tuples(small, small),
    st.tuples(small, small),
    st.floats(-2, 2),
)
def test_fast_reject_never_hides_a_contact(
    a1: tuple[float, float],
    a2: tuple[float, float],
    b1: tuple[float, float],
    b2: tuple[float, float],
    nudge: float,
) -> None:
    """Brute check: if any endpoint lies within tol of the other segment, they touch."""
    b1 = (b1[0], b1[1] + nudge)
    near = min(
        pg.point_segment_distance(b1, a1, a2),
        pg.point_segment_distance(b2, a1, a2),
        pg.point_segment_distance(a1, b1, b2),
        pg.point_segment_distance(a2, b1, b2),
    )
    if near <= 0.5 and a1 != a2 and b1 != b2:
        assert pg.segment_contact(a1, a2, b1, b2).kind != "none"


# --- rounding ----------------------------------------------------------------------------------


def test_reported_rounding() -> None:
    from app.engines.geometry import tolerance as t

    assert t.round_length(1234.5678) == 1234.6
    assert str(t.round_length(-0.04)) == "0.0"  # never "-0.0" in JSON
    assert (
        t.round_area(1234.5) == 1234 and t.round_area(1235.5) == 1236
    )  # banker's rounding, stable
    assert t.area_m2(1_234_567) == 1.2346
    assert t.round_angle(359.9999) == 0.0 and t.round_angle(-90) == 270.0
    assert t.round_ratio(1 / 3) == 0.333333

"""Performance budget and input limits.

Budgets are ~5x the medians measured on the development machine (see
docs/DEVELOPMENT_PROGRESS.md), so they catch regressions such as an
accidental quadratic loop, not machine noise. Exact numbers come from
``python -m tests.geometry.benchmark``.
"""

import time
from collections.abc import Callable

import pytest

from app.engines.geometry import (
    MAX_ELEMENTS,
    MAX_VERTICES,
    DesignTooLargeError,
    analyze_design,
    apply_operations,
)
from app.engines.geometry.operations import AddRoom, MoveRoom, OperationStatus
from app.schemas.design.models import DesignDocument, Room
from tests.geometry.benchmark import CASES, star_room_design
from tests.geometry.builders import grid_house, rect

BUDGET_MS = {
    "small: 2 floors x 6 rooms": 500,
    "medium: 3 floors x 12 rooms": 1000,
    "large: 4 floors x 36 rooms": 3000,
}


def _best_ms(fn: Callable[[], object], runs: int = 3) -> float:
    best = float("inf")
    for _ in range(runs):
        t = time.perf_counter()
        fn()
        best = min(best, (time.perf_counter() - t) * 1000)
    return best


@pytest.mark.parametrize("name", list(BUDGET_MS))
def test_representative_layouts_stay_within_budget(name: str) -> None:
    doc = DesignDocument.model_validate(CASES[name])
    assert _best_ms(lambda: analyze_design(doc)) < BUDGET_MS[name]


def test_cost_grows_roughly_linearly_with_rooms() -> None:
    """A floor 4x as large must not cost much more than 4x (no quadratic loops)."""

    def floor(n: int) -> DesignDocument:
        return DesignDocument.model_validate(
            grid_house(
                cols=(3500,) * n,
                rows=(3500,) * n,
                floors=1,
                plot=(3500 * n + 6000, 3500 * n + 8000),
            )
        )

    small, large = floor(10), floor(20)  # 100 and 400 rooms
    ratio = _best_ms(lambda: analyze_design(large)) / _best_ms(lambda: analyze_design(small))
    assert ratio < 8


def test_design_at_the_element_limit_is_analysed_quickly() -> None:
    raw = grid_house(cols=(3500,) * 25, rows=(3500,) * 26, floors=1, plot=(93500, 99000))
    doc = DesignDocument.model_validate(raw)
    assert _best_ms(lambda: analyze_design(doc), runs=1) < 5000


def test_too_many_elements_is_refused_before_any_work() -> None:
    raw = grid_house(cols=(3500,) * 26, rows=(3500,) * 26, floors=1, plot=(97000, 99000))
    doc = DesignDocument.model_validate(raw)
    with pytest.raises(DesignTooLargeError, match=f"at most {MAX_ELEMENTS}"):
        analyze_design(doc)
    with pytest.raises(DesignTooLargeError):
        apply_operations(doc, [MoveRoom(room_id="L0-r0-0", dx_mm=1, dy_mm=0)])


def test_too_many_vertices_is_refused() -> None:
    doc = DesignDocument.model_validate(star_room_design(rooms=10))  # 5,120 + site + stairs
    with pytest.raises(DesignTooLargeError, match=f"at most {MAX_VERTICES}"):
        analyze_design(doc)


def test_operation_growing_past_the_limit_is_invalid_and_keeps_the_original() -> None:
    doc = DesignDocument.model_validate(star_room_design(rooms=9))  # 4,608 vertices + 4 site
    big = star_room_design(rooms=1)["building"]["floors"][0]["rooms"][0]
    room = Room.model_validate({**big, "id": "one-more"})
    result = apply_operations(doc, [AddRoom(floor_id=doc.building.floors[0].id, room=room)])
    assert result.status is OperationStatus.INVALID
    assert result.error is not None and result.error.code == "design_too_large"
    assert result.document == doc.model_dump(mode="json", by_alias=True)


def test_operation_on_a_large_house_stays_within_budget() -> None:
    doc = DesignDocument.model_validate(CASES["large: 4 floors x 36 rooms"])
    op = AddRoom(
        floor_id=doc.building.floors[0].id,
        room=Room.model_validate(
            {"id": "x", "name": "X", "type": "store", "boundary": rect(0, 0, 1000, 1000)}
        ),
    )
    assert _best_ms(lambda: apply_operations(doc, [op]), runs=1) < 6000

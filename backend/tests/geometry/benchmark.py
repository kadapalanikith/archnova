"""Geometry engine benchmark: ``python -m tests.geometry.benchmark`` (from backend/).

Representative layouts come from ``builders.grid_house``. The last two cases
sit at the engine's input budget (``MAX_ELEMENTS``, ``MAX_VERTICES``): a
one-floor grid of ~2,000 elements and rooms with the largest polygon the
schema accepts (512 vertices). Prints the median of several runs in
milliseconds; "operation" is one ``moveRoom`` (two full analyses plus the
edit). Not collected by pytest; ``test_performance.py`` guards against
regressions.
"""

from __future__ import annotations

import math
import statistics
import time
from collections.abc import Callable

from app.engines.geometry import analyze_design, apply_operations
from app.engines.geometry.operations import MoveRoom
from app.schemas.design.models import DesignDocument
from tests.geometry.builders import Raw, floor_of, grid_house

CASES: dict[str, Raw] = {
    "small: 2 floors x 6 rooms": grid_house(),
    "medium: 3 floors x 12 rooms": grid_house(
        cols=(4000, 3500, 3500), rows=(4000, 3000, 3500, 3000), floors=3, plot=(15000, 22000)
    ),
    "large: 4 floors x 36 rooms": grid_house(
        cols=(3500,) * 6,
        rows=(3500,) * 6,
        floors=4,
        plot=(25000, 28000),
        setbacks=(3000, 1500, 1500, 1500),
    ),
}


def star_room_design(vertices: int = 512, rooms: int = 4) -> Raw:
    """Rooms with the maximum vertex count, side by side on one floor."""
    doc = grid_house(
        cols=(4000,), rows=(4000,), floors=1, plot=(60000, 30000), setbacks=(0, 0, 0, 0)
    )
    floor = floor_of(doc)
    rooms_out: list[Raw] = []
    floor["rooms"] = rooms_out
    for k in range(rooms):
        cx, cy = 7000 + k * 14000, 15000
        rooms_out.append(
            {
                "id": f"star-{k}",
                "name": f"Star {k}",
                "type": "other",
                "boundary": [
                    {
                        "x": cx + (6000 if i % 2 else 2500) * math.cos(2 * math.pi * i / vertices),
                        "y": cy + (6000 if i % 2 else 2500) * math.sin(2 * math.pi * i / vertices),
                    }
                    for i in range(vertices)
                ],
            }
        )
    return doc


def median_ms(fn: Callable[[], object], runs: int = 5) -> float:
    fn()  # warm-up
    samples: list[float] = []
    for _ in range(runs):
        t = time.perf_counter()
        fn()
        samples.append((time.perf_counter() - t) * 1000)
    return statistics.median(samples)


def main() -> None:
    print(f"{'case':38} {'rooms':>5} {'walls':>5} {'analyze ms':>11} {'operation ms':>13}")
    cases = {
        **CASES,
        "budget: 1 floor x 650 rooms": grid_house(
            cols=(3500,) * 25, rows=(3500,) * 26, floors=1, plot=(93500, 99000)
        ),
        "adversarial: 9 rooms x 512 vertices": star_room_design(rooms=9),
    }
    for name, raw in cases.items():
        doc = DesignDocument.model_validate(raw)
        rooms = sum(len(f.rooms) for f in doc.building.floors)
        walls = sum(len(f.walls) for f in doc.building.floors)
        room_id = doc.building.floors[0].rooms[-1].id
        move = [MoveRoom(room_id=room_id, dx_mm=10, dy_mm=0)]
        analyze = median_ms(lambda d=doc: analyze_design(d))
        operation = median_ms(lambda d=doc, m=move: apply_operations(d, list(m)))
        print(f"{name:38} {rooms:>5} {walls:>5} {analyze:>11.1f} {operation:>13.1f}")


if __name__ == "__main__":
    main()

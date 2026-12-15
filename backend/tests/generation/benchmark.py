"""Scoring and layout benchmarks: ``python -m tests.generation.benchmark`` (from backend/).

Candidates are ``grid_house`` layouts with the programme's rooms placed in the
cells in order (spare cells become corridors); the candidates of a set differ
by rotating that assignment, so no randomness is involved. Cases:

* small / medium / large sets: 1, 5 and ``MAX_CANDIDATES`` candidates of
  growing houses and briefs (the large brief is at the requirement limits:
  20 bedrooms, 20 attached bathrooms, 50 relationship preferences);
* many rooms: one large candidate with every preference kind switched on;
* worst case: the geometry budget (one floor, 650 rooms) with every cell a
  bedroom and no internal doors, so ``bedroom near bedroom`` fails for every
  pair and must scan all of them.

Prints the median of several runs in milliseconds: the full ``rank_candidates``
call, the Phase 4 geometry analysis of the same candidates alone, and scoring
alone (``rank_candidates`` with the analyses computed beforehand). Then the layout
generator, in seconds, against its targets. Not collected by pytest.
"""

from __future__ import annotations

import copy
import itertools
import statistics
import time
from collections.abc import Callable
from typing import Any
from unittest.mock import patch

from app.engines.generation import NormalizeRequest, Programme, normalize_requirements, scoring
from app.engines.generation.layout.engine import generate_layouts
from app.engines.generation.layout.models import LayoutRequest
from app.engines.generation.scoring import (
    MAX_CANDIDATES,
    Candidate,
    evaluate_candidate,
    rank_candidates,
)
from app.engines.geometry import analyze_design
from app.engines.geometry.models import DesignAnalysis
from app.schemas.design.models import DesignDocument
from tests.geometry.builders import grid_house, site

Raw = dict[str, Any]
RELATIONS = ("adjacent", "connected", "near")


def normalise(brief: Raw, floors: int, preferences: Raw | None = None) -> Programme:
    levels = [{"level": i, "name": f"L{i}", "heightMm": 3000} for i in range(floors)]
    return normalize_requirements(
        NormalizeRequest.model_validate(
            {"requirements": brief, "preferences": preferences or {}, "floors": levels}
        )
    )


def make_programme(brief: Raw, floors: int, rich: bool) -> Programme:
    plain = normalise(brief, floors)
    if not rich:
        return plain
    types = sorted({r.type.value for r in plain.rooms})
    counts = {t: sum(r.type.value == t for r in plain.rooms) for t in types}
    adjacency: list[Raw] = [
        {"roomType": t, "otherType": t, "relation": "apart", "priority": "optional"}
        for t in types
        if counts[t] >= 2
    ]
    for i, (a, b) in enumerate(itertools.combinations(types, 2)):
        adjacency.append(
            {
                "roomType": a,
                "otherType": b,
                "relation": RELATIONS[i % 3],
                "priority": "strong" if i % 2 else "optional",
            }
        )
    preferences: Raw = {
        "adjacency": adjacency[:50],
        "daylight": [
            {"roomTypes": types, "need": "exterior_window", "priority": "strong"},
            {"roomTypes": types, "need": "cross_ventilation", "priority": "optional"},
        ],
        "accessibility": {
            "stepFreeEntrance": True,
            "bedroomOnEntranceFloor": True,
            "minDoorWidthMm": 900,
            "priority": "strong",
        },
        "privacy": "strong",
        "construction": {"maxBuiltUpAreaM2": 5000, "priority": "strong"},
    }
    return normalise(brief, floors, preferences)


def place(prog: Programme, raw: Raw, shift: int = 0) -> Raw:
    """Programme rooms in the grid's non-stair cells, rotated by ``shift``."""
    doc = copy.deepcopy(raw)
    cells = [c for f in doc["building"]["floors"] for c in f["rooms"] if c["type"] != "staircase"]
    if len(cells) < len(prog.rooms):
        raise ValueError(f"{len(prog.rooms)} programme rooms need more than {len(cells)} cells")
    cells = cells[shift % len(cells) :] + cells[: shift % len(cells)]
    for cell in cells:
        cell.update({"type": "corridor", "name": "Corridor"})
    for cell, room in zip(cells, prog.rooms, strict=False):
        cell.update({"id": room.id, "type": room.type.value, "name": room.name})
    return doc


def candidates(prog: Programme, raw: Raw, n: int) -> list[Candidate]:
    return [
        Candidate(id=f"c{i:02d}", design=DesignDocument.model_validate(place(prog, raw, i)))
        for i in range(n)
    ]


def worst_case() -> tuple[Programme, list[Candidate]]:
    prog = normalise(
        {"bedrooms": 20, "bathrooms": 20, "attachedBathrooms": 0, "parking": {"cars": 0}},
        1,
        {
            "adjacency": [
                {
                    "roomType": "bedroom",
                    "otherType": "bedroom",
                    "relation": "near",
                    "priority": "strong",
                }
            ],
            "daylight": [
                {"roomTypes": ["bedroom"], "need": "cross_ventilation", "priority": "strong"}
            ],
            "privacy": "strong",
        },
    )
    raw = grid_house(cols=(3500,) * 25, rows=(3500,) * 26, floors=1, plot=(93500, 99000))
    floor = raw["building"]["floors"][0]
    for i, cell in enumerate(c for c in floor["rooms"] if c["type"] != "staircase"):
        cell.update({"type": "bedroom", "name": f"Bedroom {i}"})
    floor["openings"] = [
        o
        for o in floor["openings"]
        if o["kind"] != "door" or o.get("door", {}).get("isMainEntrance")
    ]
    return prog, [Candidate(id="worst", design=DesignDocument.model_validate(raw))]


def median_ms(fn: Callable[[], object], runs: int = 5) -> float:
    fn()  # warm-up
    samples: list[float] = []
    for _ in range(runs):
        t = time.perf_counter()
        fn()
        samples.append((time.perf_counter() - t) * 1000)
    return statistics.median(samples)


SMALL: Raw = {"bedrooms": 2, "bathrooms": 2, "attachedBathrooms": 1, "parking": {"cars": 0}}
MEDIUM: Raw = {"bedrooms": 4, "bathrooms": 4, "attachedBathrooms": 2, "parking": {"cars": 1}}
LARGE: Raw = {
    "bedrooms": 20,
    "bathrooms": 20,
    "attachedBathrooms": 20,
    "livingRooms": 5,
    "kitchen": {"count": 3},
    "parking": {"cars": 10},
}
LARGE_HOUSE: Raw = grid_house(
    cols=(3500,) * 6,
    rows=(3500,) * 6,
    floors=4,
    plot=(25000, 28000),
    setbacks=(3000, 1500, 1500, 1500),
)


def cases() -> dict[str, tuple[Programme, list[Candidate]]]:
    small = make_programme(SMALL, 2, rich=False)
    medium = make_programme(MEDIUM, 3, rich=True)
    large = make_programme(LARGE, 4, rich=True)
    medium_house = grid_house(
        cols=(4000, 3500, 3500), rows=(4000, 3000, 3500, 3000), floors=3, plot=(15000, 22000)
    )
    return {
        "small set: 1 x 2 floors": (small, candidates(small, grid_house(), 1)),
        "medium set: 5 x 3 floors": (medium, candidates(medium, medium_house, 5)),
        f"large set: {MAX_CANDIDATES} x 4 floors": (
            large,
            candidates(large, LARGE_HOUSE, MAX_CANDIDATES),
        ),
        "many rooms+relations: 1 x 4 floors": (large, candidates(large, LARGE_HOUSE, 1)),
        "worst case: 1 x 650 bedrooms": worst_case(),
    }


def scoring_only_ms(prog: Programme, cands: list[Candidate]) -> float:
    """rank_candidates with each candidate's geometry analysis computed beforehand."""
    analyses = {id(c.design): analyze_design(c.design) for c in cands}

    def precomputed(design: DesignDocument) -> DesignAnalysis:
        return analyses[id(design)]

    with patch.object(scoring, "analyze_design", precomputed):
        return median_ms(lambda: rank_candidates(prog, cands))


def layouts() -> None:
    """The layout generator against its targets: small under 3 s, medium under 6 s."""
    small: Raw = {**SMALL, "dining": "with_living"}
    utility: Raw = {"additionalRooms": [{"type": "utility"}, {"type": "pooja"}]}
    cases: dict[str, tuple[Raw, Raw]] = {
        "small: 2 bed, 12 x 18 m": (small, site(12000, 18000)),
        "small: 2 bed, dining, car, 12 x 18 m": (
            {**SMALL, "parking": {"cars": 1}},
            site(12000, 18000),
        ),
        "small: 2 bed, narrow, 7 x 22 m": (small, site(7000, 22000, (2000, 1000, 1500, 1000))),
        "medium: 3 bed, car, 15 x 20 m": (
            {**MEDIUM, "bedrooms": 3, "bathrooms": 3},
            site(15000, 20000),
        ),
        "medium: 4 bed, car, 16 x 24 m": ({**MEDIUM, **utility}, site(16000, 24000)),
        "beyond targets: 2 bed, 25 x 30 m": (small, site(25000, 30000)),
        "beyond targets: 8 bed, 2 cars, 24 x 30 m": (
            {"bedrooms": 8, "bathrooms": 8, "attachedBathrooms": 4, "parking": {"cars": 2}},
            site(24000, 30000),
        ),
    }
    print(f"\n{'layouts':42} {'result':>22} {'found':>5} {'best':>6}   median s")
    for name, (brief, plot) in cases.items():
        floors = [{"level": 0, "name": "Ground floor", "heightMm": 3000}]
        request = LayoutRequest.model_validate(
            {"inputs": {"requirements": brief, "floors": floors, "site": plot}}
        )
        result = generate_layouts(request)
        seconds = median_ms(lambda r=request: generate_layouts(r), runs=3) / 1000
        best = max((c.score.preference_score for c in result.candidates), default=0)
        print(
            f"{name:42} {result.status.value:>22} {len(result.candidates):>5} {best:>6.1f} "
            f"{seconds:>10.2f}"
        )


def main() -> None:
    header = f"{'case':36} {'rooms':>5} {'rels':>4} {'checks':>6} {'rank':>8} {'analyze':>8}"
    print(header + f" {'scoring':>8} {'per cand':>8}   (median ms)")
    for name, (prog, cands) in cases().items():
        rooms = sum(len(f.rooms) for f in cands[0].design.building.floors)
        checks = len(evaluate_candidate(prog, cands[0]).checks)
        rank = median_ms(lambda p=prog, cs=cands: rank_candidates(p, cs))
        analyze = median_ms(lambda cs=cands: [analyze_design(c.design) for c in cs])
        only = scoring_only_ms(prog, cands)
        print(
            f"{name:36} {rooms:>5} {len(prog.relations):>4} {checks:>6} {rank:>8.1f} "
            f"{analyze:>8.1f} {only:>8.1f} {rank / len(cands):>8.1f}"
        )
    layouts()


if __name__ == "__main__":
    main()

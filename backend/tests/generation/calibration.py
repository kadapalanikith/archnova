"""How different must offered layouts be? ``python -m tests.generation.calibration``
(from backend/) compares thresholds on the briefs below.

Give a folder as well to draw what is offered for each brief there. Each brief is
generated once. The generator's own selection then runs again on what it found, per
rule and threshold:

* ``stage 4``: the agreed distance alone;
* ``current``: the same, with one plan at two sizes counted as a duplicate;
* ``proposed``: a revised distance, the smaller of the actual one and the one at one
  size. Not in use: changing the agreed formula needs a decision (ADR-030).

``repeats`` counts offered pairs that are the same arrangement by ``arrangement_key``,
which looks only at who touches whom on which side and through a door, so it is a
check independent of both distances. Not collected by pytest.
"""

from __future__ import annotations

import statistics
import sys
import time
from collections.abc import Callable
from itertools import combinations
from pathlib import Path
from typing import Any
from unittest.mock import patch

from app.engines.generation.layout import engine
from app.engines.generation.layout.arrangement import Arrangement
from app.engines.generation.layout.diversity import (
    MIN_DISTANCE,
    Fingerprint,
    distance,
    distance_at_one_size,
)
from app.engines.generation.layout.models import LayoutResult
from app.engines.geometry import analyze_design
from app.schemas.design.models import OpeningKind
from tests.generation.draw import svg
from tests.generation.test_generate import request
from tests.geometry.builders import Raw, site

THRESHOLDS = (0.15, 0.20, 0.25, 0.30, 0.35)
_TOUCHING_MM = 800  # a shorter shared wall has no room for a door

_TWO: Raw = {
    "bedrooms": 2, "bathrooms": 2, "attachedBathrooms": 1, "dining": "with_living",
    "parking": {"cars": 0},
}  # fmt: skip
_THREE: Raw = {**_TWO, "bedrooms": 3, "bathrooms": 3, "attachedBathrooms": 2}
_FOUR: Raw = {**_TWO, "bedrooms": 4, "bathrooms": 4, "attachedBathrooms": 2}
_CAR: Raw = {"parking": {"cars": 1}}
_NARROW = (2000, 1000, 1500, 1000)


def _wish(room: str, other: str, relation: str, priority: str) -> Raw:
    pair = {"roomType": room, "otherType": other, "relation": relation, "priority": priority}
    return {"adjacency": [pair]}


# name: brief, plot, preferences
BRIEFS: dict[str, tuple[Raw, Raw, Raw]] = {
    "2 bed, 12x18": (_TWO, site(12000, 18000), {}),
    "2 bed, dining room, 12x18": ({**_TWO, "dining": "separate"}, site(12000, 18000), {}),
    "2 bed, dining in kitchen, 14x16": (
        {**_TWO, "dining": "with_kitchen"}, site(14000, 16000), {},
    ),
    "2 bed, car, 12x18": ({**_TWO, **_CAR}, site(12000, 18000), {}),
    "2 bed, large plot, 20x24": (_TWO, site(20000, 24000), {}),
    "2 bed, narrow, 7x22": (_TWO, site(7000, 22000, _NARROW), {}),
    "2 bed, narrow, 8x22": (_TWO, site(8000, 22000, _NARROW), {}),
    "2 bed, kitchen apart from bedrooms": (
        _TWO, site(12000, 18000), _wish("kitchen", "bedroom", "apart", "strong"),
    ),
    "2 bed, kitchen must join living": (
        _TWO, site(12000, 18000), _wish("kitchen", "living", "connected", "mandatory"),
    ),
    "3 bed, 14x20": (_THREE, site(14000, 20000), {}),
    "3 bed, dining room, car, 15x20": (
        {**_THREE, **_CAR, "dining": "separate"}, site(15000, 20000), {},
    ),
    "3 bed, large plot, 20x24": (_THREE, site(20000, 24000), {}),
    "3 bed, narrow, 9x26": (_THREE, site(9000, 26000, _NARROW), {}),
    "3 bed, corner plot, car, 16x20": (
        {**_THREE, **_CAR}, site(16000, 20000, roads=(0, 1)), {},
    ),
    "3 bed, master near living": (
        _THREE, site(14000, 20000), _wish("master_bedroom", "living", "near", "strong"),
    ),
    "3 bed, kitchen must be apart from bedrooms": (
        _THREE, site(15000, 20000), _wish("kitchen", "bedroom", "apart", "mandatory"),
    ),
    "4 bed, 16x24": (_FOUR, site(16000, 24000), {}),
    "4 bed, car, utility, pooja, 16x24": (
        {**_FOUR, **_CAR, "additionalRooms": [{"type": "utility"}, {"type": "pooja"}]},
        site(16000, 24000), {},
    ),
    "4 bed, large plot, 2 cars, 22x28": (
        {**_FOUR, "dining": "separate", "parking": {"cars": 2}}, site(22000, 28000), {},
    ),
    "4 bed, narrow, 10x30": (_FOUR, site(10000, 30000, _NARROW), {}),
}  # fmt: skip


def arrangement_key(plan: Arrangement) -> tuple[int, ...]:
    """Equal for plans whose rooms touch in the same way, whatever their sizes, ids or
    handedness. Rooms are told apart by type, then by what surrounds them."""

    def key(left: str, right: str) -> list[int]:
        touching: dict[str, list[tuple[str, str, bool]]] = {r.id: [] for r in plan.rooms}
        doors = {
            frozenset((o.room_id, o.to)) for o in plan.openings if o.kind is not OpeningKind.WINDOW
        }
        for a in plan.rooms:
            for b in plan.rooms:
                across = min(a.y2_mm, b.y2_mm) - max(a.y_mm, b.y_mm) >= _TOUCHING_MM
                along = min(a.x2_mm, b.x2_mm) - max(a.x_mm, b.x_mm) >= _TOUCHING_MM
                door = frozenset((a.id, b.id)) in doors
                if across and a.x2_mm == b.x_mm:
                    touching[a.id].append((right, b.id, door))
                    touching[b.id].append((left, a.id, door))
                if along and a.y2_mm == b.y_mm:
                    touching[a.id].append(("rear", b.id, door))
                    touching[b.id].append(("front", a.id, door))
        keys = {r.id: hash(r.type.value) for r in plan.rooms}
        for _ in plan.rooms:
            keys = {
                rid: hash((keys[rid], *sorted((side, keys[b], door) for side, b, door in beside)))
                for rid, beside in touching.items()
            }
        return sorted(keys.values())

    return tuple(min(key("left", "right"), key("right", "left")))


def _smaller(one: Fingerprint, two: Fingerprint) -> float:
    return min(distance(one, two), distance_at_one_size(one, two))


RULES: dict[str, dict[str, Any]] = {
    "stage 4": {"SAME_PLAN_DISTANCE": 0.0},
    "current": {},
    "proposed": {"distance": _smaller},
}


class Pool:
    """Everything the generator found for one brief, ready to choose from again."""

    def __init__(self, brief: Raw, plot: Raw, preferences: Raw):
        runs: list[Any] = []
        plans: list[Arrangement] = []

        class Run(engine._Run):  # pyright: ignore[reportPrivateUsage]
            def _result(self, *, cancelled: bool) -> LayoutResult:
                runs.append(self)
                return super()._result(cancelled=cancelled)

        def remember(plan: Arrangement) -> Fingerprint:
            plans.append(plan)
            return look(plan)

        look = engine.fingerprint
        start = time.perf_counter()
        with patch.object(engine, "_Run", Run), patch.object(engine, "fingerprint", remember):
            engine.generate_layouts(request(brief, plot, preferences))
        self.seconds = time.perf_counter() - start
        [self.run] = runs
        self.looks = {name: good.look for name, good in self.run.good.items()}
        self.keys = dict(zip(self.run.good, map(arrangement_key, plans), strict=True))
        self.errors = {
            name: analyze_design(good.candidate.design).report.summary.errors
            for name, good in self.run.good.items()
        }

    def choose(self, threshold: float, rule: str) -> LayoutResult:
        with patch.multiple(engine, MIN_DISTANCE=threshold, **RULES[rule]):
            return self.run._result(cancelled=False)


def _mean(values: list[float]) -> float:
    return statistics.fmean(values) if values else 0.0


def _row(pools: dict[str, Pool], threshold: float, rule: str) -> str:
    scores: list[float] = []
    apart: list[float] = []
    offered = full = repeats = errors = 0
    start = time.perf_counter()
    results = {name: pool.choose(threshold, rule) for name, pool in pools.items()}
    each = (time.perf_counter() - start) / len(pools) * 1000
    for name, result in results.items():
        pool, ids = pools[name], [c.score.candidate_id for c in result.candidates]
        offered, full = offered + len(ids), full + (len(ids) == result.requested)
        scores += [c.score.preference_score for c in result.candidates]
        errors += sum(pool.errors[i] for i in ids)
        for a, b in combinations(ids, 2):
            apart.append(distance(pool.looks[a], pool.looks[b]))
            repeats += pool.keys[a] == pool.keys[b]
    return (
        f"{rule:9} {threshold:>5.2f} {offered:>8} {full:>5} {repeats:>8} {_mean(apart):>8.3f} "
        f"{min(apart, default=0):>8.3f} {_mean(scores):>7.2f} {errors:>7} {each:>10.1f}"
    )


def _sheet(pools: dict[str, Pool], choose: Callable[[Pool], LayoutResult]) -> str:
    parts = ['<body style="margin:8px;font:15px sans-serif">']
    for name, pool in pools.items():
        parts.append(f'<h3>{name}</h3><div style="display:flex;gap:8px">')
        for c in choose(pool).candidates:
            drawing = svg(c.design).replace("<svg ", '<svg style="width:300px;height:400px" ', 1)
            parts.append(
                f"<div>{c.score.rank}. {c.pattern.value}, {c.score.preference_score:.1f}"
                f"<br>{drawing}</div>"
            )
        parts.append("</div>")
    return "".join(parts)


def main() -> None:
    pools = {name: Pool(*case) for name, case in BRIEFS.items()}
    print(f"{'brief':44} {'found':>5} {'stage 4':>8} {'current':>8} {'proposed':>8}  seconds")
    for name, pool in pools.items():
        counts = [len(pool.choose(MIN_DISTANCE, rule).candidates) for rule in RULES]
        print(f"{name:44} {len(pool.looks):>5}", *(f"{n:>8}" for n in counts), end="")
        print(f" {pool.seconds:>8.1f}")
    print(
        f"\n{'rule':9} {'least':>5} {'offered':>8} {'full':>5} {'repeats':>8} {'mean d':>8}", end=""
    )
    print(f" {'min d':>8} {'score':>7} {'errors':>7} {'choice ms':>10}")
    for rule in RULES:
        for threshold in THRESHOLDS:
            print(_row(pools, threshold, rule))
    pairs = [
        (pool.looks[a], pool.looks[b])
        for pool in pools.values()
        for a, b in combinations(pool.looks, 2)
        if pool.keys[a] == pool.keys[b]
    ]
    print(f"\nOf {len(pairs)} pairs with one arrangement at two sizes, held to be different at")
    print(
        f"{MIN_DISTANCE}: {sum(distance(a, b) >= MIN_DISTANCE for a, b in pairs)} by the agreed "
        f"distance, {sum(_smaller(a, b) >= MIN_DISTANCE for a, b in pairs)} by the proposed one."
    )
    if len(sys.argv) > 1:
        out = Path(sys.argv[1])
        out.mkdir(parents=True, exist_ok=True)
        for rule in RULES:
            page = _sheet(pools, lambda pool, rule=rule: pool.choose(MIN_DISTANCE, rule))
            (out / f"{rule.replace(' ', '')}.html").write_text(page, encoding="utf-8")


if __name__ == "__main__":
    main()

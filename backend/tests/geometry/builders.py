"""Deterministic test designs for the geometry engine.

``grid_house`` builds a representative residential layout — rooms on a grid
of centrelines, exterior and interior walls, doors linking every room,
windows, and a U-shaped stair on every floor but the top — that the engine
should find free of errors and warnings. Tests break it in specific ways;
benchmarks scale it up.
"""

from __future__ import annotations

import copy
from collections.abc import Sequence
from typing import Any

from app.engines.geometry import (
    AnalysisOptions,
    DesignAnalysis,
    Issue,
    SiteAnalysis,
    analyze_design,
)
from app.schemas.design.models import DesignDocument
from app.schemas.requirements import BuildingRequirements

Raw = dict[str, Any]

EXT = 230.0
INT = 115.0
ROOM_CYCLE = [
    "kitchen",
    "dining",
    "bedroom",
    "bathroom",
    "master_bedroom",
    "study",
    "utility",
    "pooja",
    "bedroom",
    "store",
]


def pt(x: float, y: float) -> Raw:
    return {"x": x, "y": y}


def rect(x0: float, y0: float, x1: float, y1: float) -> list[Raw]:
    return [pt(x0, y0), pt(x1, y0), pt(x1, y1), pt(x0, y1)]


def site(
    width: float = 12000,
    depth: float = 18000,
    setbacks: Sequence[float] = (3000, 1500, 1500, 1500),
    roads: Sequence[int] = (0,),
    north_angle: float = 0,
) -> Raw:
    return {
        "boundary": rect(0, 0, width, depth),
        "northAngleDeg": north_angle,
        "roads": [{"edgeIndex": e, "widthMm": 9000} for e in roads],
        "setbacks": {
            "defaultMm": 0,
            "perEdge": [{"edgeIndex": i, "distanceMm": d} for i, d in enumerate(setbacks) if d],
        },
    }


def wall(wid: str, a: tuple[float, float], b: tuple[float, float], kind: str, **extra: Any) -> Raw:
    return {
        "id": wid,
        "start": pt(*a),
        "end": pt(*b),
        "thicknessMm": EXT if kind == "exterior" else INT,
        "kind": kind,
        **extra,
    }


def grid_house(
    *,
    cols: Sequence[float] = (4000, 3500),
    rows: Sequence[float] = (4000, 3000, 3500),
    floors: int = 2,
    basements: int = 0,
    plot: tuple[float, float] = (12000, 18000),
    setbacks: Sequence[float] = (3000, 1500, 1500, 1500),
    floor_height: float = 3000,
    stair_cell: tuple[int, int] | None = None,
    name: str = "Grid house",
) -> Raw:
    """A clean design. ``stair_cell`` defaults to the last column, middle row."""
    nc, nr = len(cols), len(rows)
    stair = stair_cell or (nc - 1, nr // 2 if nr > 1 else 0)
    x0 = setbacks[3] + EXT / 2
    y0 = setbacks[0] + EXT / 2
    xs = [x0]
    for c in cols:
        xs.append(xs[-1] + c)
    ys = [y0]
    for r in rows:
        ys.append(ys[-1] + r)
    x1, y1 = xs[-1], ys[-1]
    levels = list(range(-basements, floors))
    floor_docs: list[Raw] = []
    for level in levels:
        tag = f"L{level}".replace("-", "m")
        rooms: list[Raw] = []
        walls: list[Raw] = [
            wall(f"{tag}-ext-s", (x0, y0), (x1, y0), "exterior", loadBearing=True),
            wall(f"{tag}-ext-e", (x1, y0), (x1, y1), "exterior", loadBearing=True),
            wall(f"{tag}-ext-n", (x1, y1), (x0, y1), "exterior", loadBearing=True),
            wall(f"{tag}-ext-w", (x0, y1), (x0, y0), "exterior", loadBearing=True),
        ]
        openings: list[Raw] = []
        k = 0
        for j in range(nr):
            for i in range(nc):
                if (i, j) == stair:
                    rtype, rname = "staircase", "Stair"
                elif (i, j) == (0, 0):
                    rtype, rname = "living", "Living"
                else:
                    rtype = ROOM_CYCLE[k % len(ROOM_CYCLE)]
                    rname = rtype.replace("_", " ").capitalize()
                    k += 1
                rooms.append(
                    {
                        "id": f"{tag}-r{i}-{j}",
                        "name": rname,
                        "type": rtype,
                        "boundary": rect(xs[i], ys[j], xs[i + 1], ys[j + 1]),
                    }
                )
        # Interior walls: full-height verticals, horizontals split between them.
        for i in range(1, nc):
            wid = f"{tag}-v{i}"
            walls.append(wall(wid, (xs[i], y0), (xs[i], y1), "interior"))
            openings.append(_door(f"{tag}-d-v{i}", wid, rows[0] / 2 - 400, 800))
        for j in range(1, nr):
            for i in range(nc):
                wid = f"{tag}-h{j}-{i}"
                walls.append(wall(wid, (xs[i], ys[j]), (xs[i + 1], ys[j]), "interior"))
                openings.append(_door(f"{tag}-d-h{j}-{i}", wid, cols[i] / 2 - 400, 800))
        if level == 0:
            openings.append(
                _door(f"{tag}-entrance", f"{tag}-ext-s", cols[0] / 2 - 500, 1000, main=True)
            )
        # A window in the north wall of each top-row room.
        for i in range(nc):
            offset = (x1 - xs[i + 1]) + cols[i] / 2 - 600
            openings.append(
                {
                    "id": f"{tag}-win-n{i}",
                    "wallId": f"{tag}-ext-n",
                    "kind": "window",
                    "offsetMm": offset,
                    "widthMm": 1200,
                    "heightMm": 1200,
                    "sillHeightMm": 900,
                }
            )
        staircases: list[Raw] = []
        if level < floors - 1:
            i, j = stair
            staircases.append(
                {
                    "id": f"{tag}-stair",
                    "type": "u_shaped",
                    "boundary": rect(xs[i], ys[j], xs[i + 1], ys[j + 1]),
                    "toLevel": level + 1,
                    "widthMm": 1000,
                    "riserHeightMm": floor_height / 17,
                    "treadDepthMm": 250,
                }
            )
        floor_docs.append(
            {
                "id": f"floor-{tag}",
                "level": level,
                "name": f"Level {level}",
                "heightMm": floor_height,
                "rooms": rooms,
                "walls": walls,
                "openings": openings,
                "staircases": staircases,
                "furniture": [],
            }
        )
    return {
        "schemaVersion": "1.0.0",
        "metadata": {"name": name, "displayUnits": "metric", "provenance": "manual"},
        "site": site(plot[0], plot[1], setbacks),
        "constraints": {"source": "user"},
        "building": {"plinthHeightMm": 450, "floors": floor_docs},
    }


def _door(oid: str, wall_id: str, offset: float, width: float, *, main: bool = False) -> Raw:
    door: Raw = {
        "id": oid,
        "wallId": wall_id,
        "kind": "door",
        "offsetMm": offset,
        "widthMm": width,
        "heightMm": 2100,
    }
    if main:
        door["door"] = {"isMainEntrance": True}
    return door


def floor_of(doc: Raw, level: int = 0) -> Raw:
    return next(f for f in doc["building"]["floors"] if f["level"] == level)


def find(doc: Raw, element_id: str) -> Raw:
    for f in doc["building"]["floors"]:
        for collection in ("rooms", "walls", "openings", "staircases", "furniture"):
            for item in f.get(collection, []):
                if item["id"] == element_id:
                    return item
    raise KeyError(element_id)


def clone(doc: Raw) -> Raw:
    return copy.deepcopy(doc)


def analyze(
    raw: Raw, options: AnalysisOptions | None = None, brief: BuildingRequirements | None = None
) -> DesignAnalysis:
    """Validate ``raw`` against the canonical schema, then analyse it."""
    return analyze_design(DesignDocument.model_validate(raw), options, brief)


def issues_of(analysis: DesignAnalysis | SiteAnalysis, rule_id: str) -> list[Issue]:
    return [i for i in analysis.report.issues if i.rule_id == rule_id]


def rule_ids(analysis: DesignAnalysis | SiteAnalysis) -> set[str]:
    return {i.rule_id for i in analysis.report.issues}

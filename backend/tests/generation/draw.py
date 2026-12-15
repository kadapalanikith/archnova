"""Draw a design document as SVG, for reviewing layouts by eye.

``python -m tests.generation.draw OUT_DIR`` (from backend/) draws the
hand-written arrangements, generated layouts and one the quality gate refused.
Reads only the document, not the geometry engine's analysis, so a drawing is a
check independent of Phase 4. Every wall is drawn translucent with its own
outline: a doubled wall shows darker, a gap shows white.
"""

from __future__ import annotations

import math
import sys
from html import escape
from pathlib import Path
from typing import Any
from unittest.mock import patch

from app.engines.generation.layout import engine
from app.engines.generation.layout.gate import check_quality
from app.engines.generation.layout.models import LayoutReason
from app.schemas.design.models import DesignDocument, OpeningKind, WallEnd, WallSide
from tests.generation import test_generate as generate
from tests.generation.arrangements import (
    build,
    house,
    house_with_parking,
    make_request,
    sized_house,
)
from tests.generation.arrangements import rotated_site as rotated
from tests.geometry.builders import site

FILLS = {
    "corridor": "#f3efe4", "living": "#fbe8d0", "kitchen": "#fdf3b8", "bathroom": "#cfe8f3",
    "bedroom": "#dcedd3", "master_bedroom": "#cbe3bd", "parking": "#e2e2e2",
}  # fmt: skip


def svg(design: DesignDocument, level: int = 0) -> str:
    floor = next(f for f in design.building.floors if f.level == level)
    plot = [(p.x, p.y) for p in design.site.boundary]
    margin = 900
    left, right = min(x for x, _ in plot) - margin, max(x for x, _ in plot) + margin
    bottom, top = min(y for _, y in plot) - margin, max(y for _, y in plot) + margin
    parts: list[str] = []

    def poly(points: list[tuple[float, float]], style: str) -> None:
        coords = " ".join(f"{x - left:.1f},{top - y:.1f}" for x, y in points)
        parts.append(f'<polygon points="{coords}" style="{style}"/>')

    def text(x: float, y: float, value: str, size: int, colour: str = "#222") -> None:
        parts.append(
            f'<text x="{x - left:.0f}" y="{top - y:.0f}" font-size="{size}" fill="{colour}" '
            f'text-anchor="middle" font-family="sans-serif">{escape(value)}</text>'
        )

    poly(plot, "fill:#fff;stroke:#999;stroke-width:30;stroke-dasharray:200 120")
    for road in design.site.roads:
        (ax, ay), (bx, by) = plot[road.edge_index], plot[(road.edge_index + 1) % len(plot)]
        length = math.hypot(bx - ax, by - ay)
        out = ((by - ay) / length * 450, (ax - bx) / length * 450)
        text((ax + bx) / 2 + out[0], (ay + by) / 2 + out[1], "ROAD", 350, "#777")
    for r in floor.rooms:
        poly([(p.x, p.y) for p in r.boundary], f"fill:{FILLS.get(r.type, '#eee')}")
    by_id = {w.id: w for w in floor.walls}
    for w in floor.walls:
        ux, uy = (w.end.x - w.start.x) / w.length_mm, (w.end.y - w.start.y) / w.length_mm
        h = w.thickness_mm / 2
        # Walls end on centrelines; drawing them half a thickness longer fills the corners.
        ax, ay, bx, by = (
            w.start.x - ux * h, w.start.y - uy * h, w.end.x + ux * h, w.end.y + uy * h,
        )  # fmt: skip
        poly(
            [(ax - uy * h, ay + ux * h), (bx - uy * h, by + ux * h),
             (bx + uy * h, by - ux * h), (ax + uy * h, ay - ux * h)],
            f"fill:{'#222' if w.kind == 'exterior' else '#a33'};fill-opacity:.6;"
            "stroke:#000;stroke-width:8",
        )  # fmt: skip
    for o in floor.openings:
        w = by_id[o.wall_id]
        ux, uy = (w.end.x - w.start.x) / w.length_mm, (w.end.y - w.start.y) / w.length_mm
        h = w.thickness_mm / 2

        def at(along: float, aside: float) -> tuple[float, float]:
            return (
                w.start.x + ux * along - uy * aside,  # noqa: B023
                w.start.y + uy * along + ux * aside,  # noqa: B023
            )

        s, e = o.offset_mm, o.offset_mm + o.width_mm
        fill = {"door": "#fff", "passage": "#fff", "window": "#8fd0ff"}[o.kind]
        poly([at(s, h), at(e, h), at(e, -h), at(s, -h)], f"fill:{fill};stroke:#06c;stroke-width:14")
        if o.kind is OpeningKind.DOOR and o.door is not None:
            hinge, free = (s, e) if o.door.hinge_end is WallEnd.START else (e, s)
            sign = 1 if o.door.swing_side is WallSide.LEFT else -1
            arc = [
                at(
                    hinge + (free - hinge) * math.cos(a * math.pi / 24),
                    sign * (h + o.width_mm * math.sin(a * math.pi / 24)),
                )
                for a in range(13)
            ]
            colour = "#d00" if o.door.is_main_entrance else "#06c"
            poly([at(hinge, sign * h), *arc], f"fill:none;stroke:{colour};stroke-width:18")
    for r in floor.rooms:
        xs, ys = [p.x for p in r.boundary], [p.y for p in r.boundary]
        x, y = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        text(x, y + 60, r.name, 190)
        text(x, y - 190, r.id, 140, "#666")
    angle = math.radians(design.site.north_angle_deg)
    nx, ny = right - 900, top - 1100
    tip = (nx + 600 * math.sin(angle), ny + 600 * math.cos(angle))
    poly([(nx, ny), tip], "stroke:#d00;stroke-width:40")
    text(tip[0], tip[1] + 60, "N", 300, "#d00")
    width, height = right - left, top - bottom
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:.0f} {height:.0f}" '
        f'width="{width / 14:.0f}" height="{height / 14:.0f}">'
        '<rect width="100%" height="100%" fill="#fff"/>' + "".join(parts) + "</svg>"
    )


def refused() -> DesignDocument:
    """A design the search really built and the gate refused: the kitchen must not
    share a wall with the living room, and here it does."""
    seen: list[DesignDocument] = []

    def remember(design: DesignDocument, *rest: Any) -> list[LayoutReason]:
        reasons = check_quality(design, *rest)
        if reasons:
            seen.append(design)
            print("refused:", *(f"{r.code}: {r.message}" for r in reasons), sep="\n  ")
        return reasons

    wish = {
        "roomType": "kitchen", "otherType": "living", "relation": "apart", "priority": "mandatory",
    }  # fmt: skip
    with patch.object(engine, "check_quality", remember):
        engine.generate_layouts(generate.request(preferences={"adjacency": [wish]}))
    return seen[0]


def main() -> None:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for name, design in {
        "m3-stage2-house": build(house()),
        "m3-stage2-parking-rotated": build(house_with_parking(), make_request(rotated(25, 40))),
        "m3-stage3-full-sizes": sized_house(make_request(site(14000, 20000)))[0],
        "m3-stage3-relaxed": sized_house(make_request(site(13500, 12800)))[0],
        **{
            f"m3-stage4-{name}-{c.score.rank}": c.design
            for name, result in (
                ("small", generate.small()),
                ("medium", generate.medium()),
                ("narrow", generate.narrow()),
            )
            for c in result.candidates[:3]
        },
        "m3-stage4-refused": refused(),
    }.items():
        (out / f"{name}.svg").write_text(svg(design), encoding="utf-8")
        print(out / f"{name}.svg")


if __name__ == "__main__":
    main()

"""Hand-written arrangements for the layout realiser (M3 Stage 2).

``house`` is a one-floor, two-bedroom home on a 12 x 18 m plot. Its rear is
stepped on purpose: rooms with sides that are partly shared and partly outside,
walls that meet in tees, and a notch between two rooms.
"""

from __future__ import annotations

import math

from app.engines.generation import normalize_requirements
from app.engines.generation.layout.arrangement import Arrangement
from app.engines.generation.layout.envelope import Envelope, rectangular_envelopes
from app.engines.generation.layout.models import LayoutRequest
from app.engines.generation.layout.realise import realise
from app.engines.generation.layout.sizing import (
    RoomDemand,
    RoomSizes,
    corridor,
    relax,
    size_rooms,
)
from app.engines.geometry import analyze_site
from app.engines.geometry import polygon as pg
from app.schemas.design.models import DesignDocument
from tests.geometry.builders import Raw, rect, site

GROUND: Raw = {"level": 0, "name": "Ground floor", "heightMm": 3000}
BRIEF: Raw = {
    "bedrooms": 2,
    "bathrooms": 2,
    "attachedBathrooms": 1,
    "dining": "with_living",
    "parking": {"cars": 0},
}


def room(rid: str, name: str, rtype: str, x: int, y: int, w: int, d: int) -> Raw:
    return {
        "id": rid, "name": name, "type": rtype, "xMm": x, "yMm": y, "widthMm": w, "depthMm": d,
    }  # fmt: skip


def door(room_id: str, to: str, width: int = 900, **extra: object) -> Raw:
    return {
        "roomId": room_id, "to": to, "kind": "door", "widthMm": width, "heightMm": 2100, **extra,
    }  # fmt: skip


def entrance(room_id: str, side: str = "front", **extra: object) -> Raw:
    return door(room_id, "outside", 1000, side=side, mainEntrance=True, **extra)


def window(room_id: str, side: str, width: int = 1500, **extra: object) -> Raw:
    return {
        "roomId": room_id, "side": side, "kind": "window", "widthMm": width, "heightMm": 1200,
        "sillMm": 900, **extra,
    }  # fmt: skip


def house() -> Raw:
    return {
        "rooms": [
            room("living-1", "Living room", "living", 0, 0, 5200, 4500),
            room("kitchen-1", "Kitchen", "kitchen", 5200, 0, 3570, 4500),
            room("gen-corridor-L0-1", "Corridor", "corridor", 0, 4500, 8770, 1200),
            room("bedroom-2", "Bedroom 2", "bedroom", 0, 5700, 3500, 3800),
            room("bathroom-2", "Common bathroom", "bathroom", 3500, 5700, 1800, 2500),
            room("master_bedroom-1", "Master bedroom", "master_bedroom", 5300, 5700, 3470, 4400),
            room("bathroom-1", "Master bedroom bathroom", "bathroom", 6770, 10100, 2000, 2300),
        ],
        "openings": [
            entrance("living-1", offsetMm=3600),
            {**door("living-1", "kitchen-1", 1500), "kind": "passage"},
            {**door("living-1", "gen-corridor-L0-1", 1200), "kind": "passage"},
            door("bedroom-2", "gen-corridor-L0-1", offsetMm=2300),
            door("bathroom-2", "gen-corridor-L0-1", 750),
            door("master_bedroom-1", "gen-corridor-L0-1", offsetMm=300),
            door("bathroom-1", "master_bedroom-1", 750),
            window("living-1", "front", 1800, offsetMm=900),
            window("living-1", "left"),
            window("kitchen-1", "front", 1200),
            window("kitchen-1", "right", 1200),
            window("gen-corridor-L0-1", "left", 600),
            window("bedroom-2", "left"),
            window("bedroom-2", "rear"),
            window("bathroom-2", "rear", 600, heightMm=600, sillMm=1500),
            window("master_bedroom-1", "right"),
            window("master_bedroom-1", "rear", 900),
            window("bathroom-1", "right", 600, heightMm=600, sillMm=1500),
        ],
    }


def house_with_parking() -> Raw:
    """``house`` with an open-sided bay (too small for a car) before a shorter kitchen."""
    doc = house()
    kitchen = next(r for r in doc["rooms"] if r["id"] == "kitchen-1")
    kitchen.update(yMm=5600 - 2900, depthMm=2900)
    for r in doc["rooms"]:
        if r["id"] not in ("living-1", "kitchen-1"):
            r["yMm"] += 1100
        elif r["id"] == "living-1":
            r["depthMm"] += 1100
    doc["rooms"].append(room("parking-1", "Parking", "parking", 5200, 0, 3570, 2700))
    doc["openings"] = [
        o for o in doc["openings"] if (o["roomId"], o.get("side")) != ("kitchen-1", "front")
    ]
    return doc


def sized_house(request: LayoutRequest) -> tuple[DesignDocument, list[RoomSizes]]:
    """``two_row_house`` at the largest sizes the plot allows."""
    envelope = envelope_of(request)
    programme = normalize_requirements(request.inputs)
    rooms = [
        *size_rooms(programme, request.inputs.requirements.parking),
        corridor("gen-corridor-L0-1"),
    ]
    found = relax(rooms, lambda demands: two_row_house(demands, envelope))
    assert found is not None
    return realise(request, envelope, found[0]), rooms


def make_request(raw_site: Raw | None = None, floors: int = 1, **extra: object) -> LayoutRequest:
    levels = [{**GROUND, "level": i} for i in range(floors)]
    inputs = {"requirements": BRIEF, "floors": levels, "site": raw_site or site()}
    return LayoutRequest.model_validate({"inputs": inputs, **extra})


def rotated_site(degrees: float, north: float) -> Raw:
    raw = site(north_angle=north)
    turned = pg.rotate([(p["x"], p["y"]) for p in rect(0, 0, 12200, 18600)], degrees)
    return {**raw, "boundary": [{"x": x, "y": y} for x, y in turned]}


def envelope_of(request: LayoutRequest) -> Envelope:
    assert request.inputs.site is not None
    [envelope] = rectangular_envelopes(
        analyze_site(request.inputs.site),
        request.defaults.exterior_wall_thickness_mm,
        request.limits,
    )
    return envelope


def build(arrangement: Raw, request: LayoutRequest | None = None) -> DesignDocument:
    request = request or make_request()
    return realise(request, envelope_of(request), Arrangement.model_validate(arrangement))


def _clear_width_at(demand: RoomDemand, depth: int) -> int | None:
    """The narrowest room of this clear depth that meets the demand."""
    assert demand.depth_mm is not None
    if depth >= demand.depth_mm:
        least = demand.min_width_mm
    elif depth >= demand.min_width_mm:
        least = demand.depth_mm
    else:
        return None
    side = 0 if depth >= demand.side_mm else demand.side_mm
    width = math.ceil(max(least, side, demand.min_area_m2 * 1e6 / depth))
    if demand.max_area_m2 is not None and width * depth / 1e6 > demand.max_area_m2 + 0.01:
        return None
    return width


def _band(wanted: list[RoomDemand], total: int) -> tuple[int, list[int]] | None:
    """The shallowest row of rooms that is ``total`` wide between wall centres."""
    for depth in range(1000, 8000, 50):
        widths = [_clear_width_at(d, depth) for d in wanted]
        fixed = [w for w in widths if w is not None]
        # Half a wall on each side: 115 mm outside, 57.5 mm between rooms.
        spare = total - sum(fixed) - 230 - 115 * (len(wanted) - 1)
        free = [i for i, d in enumerate(wanted) if d.max_area_m2 is None]
        if len(fixed) == len(wanted) and spare >= 0 and free:
            for n, i in enumerate(free):
                fixed[i] += spare // len(free) + (n < spare % len(free))
            return depth, fixed
    return None


def two_row_house(wanted: list[RoomDemand], envelope: Envelope) -> Arrangement | None:
    """The brief's rooms in two rows along a corridor, built to ``wanted``: a fixed
    plan whose sizes can be asked to give way. It is not a search."""
    by_id = {d.room_id: d for d in wanted}
    front_ids = ["living-1", "kitchen-1"]
    rear_ids = ["bedroom-2", "bathroom-2", "bathroom-1", "master_bedroom-1"]
    front = _band([by_id[i] for i in front_ids], envelope.width_mm)
    rear = _band([by_id[i] for i in rear_ids], envelope.width_mm)
    if front is None or rear is None:
        return None
    corridor = math.ceil(by_id["gen-corridor-L0-1"].min_width_mm) + 115
    rows = [(front_ids, front, 0), (rear_ids, rear, front[0] + 173 + corridor)]
    if rows[1][2] + rear[0] + 173 > envelope.depth_mm:
        return None
    rooms = [
        room("gen-corridor-L0-1", "Corridor", "corridor", 0, front[0] + 173,
             envelope.width_mm, corridor)
    ]  # fmt: skip
    for ids, (depth, widths), y in rows:
        edge = 0.0
        for i, (rid, width) in enumerate(zip(ids, widths, strict=True)):
            x = math.floor(edge)
            edge += width + (172.5 if i in (0, len(ids) - 1) else 115)
            end = envelope.width_mm if i == len(ids) - 1 else math.floor(edge)
            rooms.append(room(rid, rid, rid.rsplit("-", 1)[0], x, y, end - x, depth + 173))
    small: Raw = {"heightMm": 600, "sillMm": 1500}
    return Arrangement.model_validate(
        {
            "rooms": rooms,
            "openings": [
                entrance("living-1"),
                {**door("living-1", "kitchen-1", 1200), "kind": "passage"},
                {**door("living-1", "gen-corridor-L0-1", 1000), "kind": "passage"},
                door("bedroom-2", "gen-corridor-L0-1"),
                door("bathroom-2", "gen-corridor-L0-1", 750),
                door("master_bedroom-1", "gen-corridor-L0-1"),
                door("bathroom-1", "master_bedroom-1", 750),
                window("living-1", "left"),
                window("kitchen-1", "front", 1200),
                window("bedroom-2", "rear"),
                window("bathroom-2", "rear", 600, **small),
                window("bathroom-1", "rear", 600, **small),
                window("master_bedroom-1", "rear"),
            ],
        }
    )

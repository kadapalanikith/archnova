"""Build scoring candidates from the Phase 4 test house.

``grid_house()`` (2 columns x 3 rows per floor, stair in cell (1, 1)) has these
doors on each floor: r0-0-r1-0, and between vertically neighbouring cells in
each column; the main entrance opens into r0-0 (south). Top-row rooms (row 2)
have north windows. Programme room ids are assigned to cells by name.
"""

from typing import Any

from app.engines.generation import NormalizeRequest, Programme, normalize_requirements
from app.engines.generation.scoring import Candidate
from app.schemas.design.models import DesignDocument
from tests.geometry.builders import find, grid_house

Raw = dict[str, Any]
GROUND = {"level": 0, "name": "Ground", "heightMm": 3000}
FIRST = {"level": 1, "name": "First", "heightMm": 3000}
BASE_BRIEF: Raw = {
    "bedrooms": 1,
    "bathrooms": 1,
    "attachedBathrooms": 1,
    "parking": {"cars": 0},
}
# living / kitchen / dining / master bedroom / its bathroom on the ground floor.
BASE_CELLS = {
    "L0-r0-0": "living-1",
    "L0-r1-0": "kitchen-1",
    "L0-r0-1": "dining-1",
    "L0-r0-2": "master_bedroom-1",
    "L0-r1-2": "bathroom-1",
}


def programme(
    brief: Raw | None = None, preferences: Raw | None = None, *, floors: int = 2
) -> Programme:
    return normalize_requirements(
        NormalizeRequest.model_validate(
            {
                "requirements": {**BASE_BRIEF, **(brief or {})},
                "preferences": preferences or {},
                "floors": [GROUND, FIRST][:floors],
            }
        )
    )


def house(prog: Programme, cells: dict[str, str] | None = None, *, floors: int = 2) -> Raw:
    """grid_house with programme rooms placed in the given cells."""
    doc = grid_house(floors=floors)
    # Cells not assigned below become corridors, so only programme rooms have
    # programme room types (the stair cells stay stairs).
    for floor in doc["building"]["floors"]:
        for cell in floor["rooms"]:
            if cell["type"] != "staircase":
                cell.update({"type": "corridor", "name": "Corridor"})
    rooms = {r.id: r for r in prog.rooms}
    for cell, room_id in (BASE_CELLS if cells is None else cells).items():
        room = find(doc, cell)
        target = rooms[room_id]
        room.update({"id": room_id, "type": target.type.value, "name": target.name})
    return doc


def door(doc: Raw, wall_id: str, offset: float, opening_id: str, width: float = 800) -> Raw:
    level = wall_id.split("-")[0]
    floor = next(f for f in doc["building"]["floors"] if f["id"] == f"floor-{level}")
    floor["openings"].append(
        {
            "id": opening_id,
            "wallId": wall_id,
            "kind": "door",
            "offsetMm": offset,
            "widthMm": width,
            "heightMm": 2100,
        }
    )
    return doc


def attach_bathroom(doc: Raw) -> Raw:
    """A door in the vertical wall between row-2 cells (master bedroom and bathroom)."""
    return door(doc, "L0-v1", 4000 + 3000 + 3500 / 2 - 400, "L0-d-attached")


def remove(doc: Raw, element_id: str) -> Raw:
    for floor in doc["building"]["floors"]:
        for key in ("rooms", "walls", "openings", "staircases"):
            floor[key] = [e for e in floor[key] if e["id"] != element_id]
    return doc


def candidate(doc: Raw, cid: str = "c1") -> Candidate:
    return Candidate(id=cid, design=DesignDocument.model_validate(doc))

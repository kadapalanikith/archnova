# Shapely's type stubs (types-shapely) leave some parameters unannotated, so
# strict mode reports every buffer()/difference() call as partially unknown.
# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false
# pyright: reportUnknownArgumentType=false
"""Deterministic design operations (ADR-005).

Every edit — from the 2D editor or, later, from the AI assistant — is a typed
operation. ``apply_operations``:

1. validates each operation against the current working copy,
2. applies it to a *copy* of the document (the input is never mutated),
3. re-validates the structure (canonical schema) and recomputes all derived
   geometry (``analyze_design``),
4. returns the resulting document with its validation report, the element
   changes made, and an ``applyChanges`` operation that undoes them,
5. leaves the original document as the result whenever anything fails.

A batch is atomic: all operations apply or none do. Derived geometry is
always recomputed in full; at residential sizes this costs a few
milliseconds and avoids stale partial results.
"""

from __future__ import annotations

import copy
from enum import StrEnum
from typing import Annotated, Any, Literal

from pydantic import Field, ValidationError

from app.engines.geometry import polygon as pg
from app.engines.geometry.analysis import (
    MAX_ELEMENTS,
    DesignTooLargeError,
    analyze_design,
    check_size,
)
from app.engines.geometry.floorplan import (
    FloorContext,
    build_context,
    edge_cover,
    probe_sides,
)
from app.engines.geometry.issues import EngineModel, Severity
from app.engines.geometry.models import AnalysisOptions, DesignAnalysis
from app.engines.geometry.polygon import XY
from app.engines.geometry.tolerance import LENGTH_EPS_MM, SIDE_PROBE_MM
from app.schemas.design.models import (
    DesignDocument,
    EntityId,
    Floor,
    Opening,
    Room,
    Wall,
    WallKind,
)
from app.schemas.design.models import Polygon as SchemaPolygon
from app.schemas.requirements import BuildingRequirements

Raw = dict[str, Any]

# --------------------------------------------------------------------------
# Operation models
# --------------------------------------------------------------------------


class Anchor(StrEnum):
    """Which point of a rectangle stays put when it is resized."""

    SW = "sw"
    S = "s"
    SE = "se"
    W = "w"
    CENTER = "center"
    E = "e"
    NW = "nw"
    N = "n"
    NE = "ne"


class AddRoom(EngineModel):
    op: Literal["addRoom"] = "addRoom"
    floor_id: EntityId
    room: Room
    create_walls: bool = Field(
        default=False,
        description="Add walls along every stretch of the new room's boundary that has none.",
    )


class RemoveRoom(EngineModel):
    op: Literal["removeRoom"] = "removeRoom"
    room_id: EntityId
    remove_walls: bool = Field(
        default=False,
        description="Also remove walls (and their openings) that bound only this room.",
    )


class MoveRoom(EngineModel):
    op: Literal["moveRoom"] = "moveRoom"
    room_id: EntityId
    dx_mm: float = Field(ge=-100_000, le=100_000)
    dy_mm: float = Field(ge=-100_000, le=100_000)
    move_walls: bool = Field(
        default=False,
        description="Also move walls (with their openings) that bound only this room.",
    )


class ResizeRoom(EngineModel):
    op: Literal["resizeRoom"] = "resizeRoom"
    room_id: EntityId
    boundary: SchemaPolygon | None = Field(
        default=None, description="New boundary. Or give widthMm/depthMm for a rectangle."
    )
    width_mm: float | None = Field(default=None, gt=0, le=100_000)
    depth_mm: float | None = Field(default=None, gt=0, le=100_000)
    anchor: Anchor = Anchor.SW
    sync_walls: bool = Field(
        default=False,
        description="Rebuild walls that bound only this room on the new boundary; their "
        "openings keep their position along the wall where they still fit.",
    )


class AddWall(EngineModel):
    op: Literal["addWall"] = "addWall"
    floor_id: EntityId
    wall: Wall


class RemoveWall(EngineModel):
    op: Literal["removeWall"] = "removeWall"
    wall_id: EntityId


class AddOpening(EngineModel):
    op: Literal["addOpening"] = "addOpening"
    opening: Opening


class MoveOpening(EngineModel):
    op: Literal["moveOpening"] = "moveOpening"
    opening_id: EntityId
    offset_mm: float = Field(ge=0, le=1_000_000)
    wall_id: EntityId | None = Field(default=None, description="Move to another wall.")


class RemoveOpening(EngineModel):
    op: Literal["removeOpening"] = "removeOpening"
    opening_id: EntityId


DIMENSION_FIELDS: dict[str, frozenset[str]] = {
    "rooms": frozenset({"ceilingHeightMm"}),
    "walls": frozenset({"thicknessMm", "heightMm"}),
    "openings": frozenset({"widthMm", "heightMm", "sillHeightMm", "offsetMm"}),
    "staircases": frozenset({"widthMm", "riserHeightMm", "treadDepthMm"}),
    "furniture": frozenset({"widthMm", "depthMm", "heightMm"}),
    "floors": frozenset({"heightMm"}),
}


class ModifyDimensions(EngineModel):
    op: Literal["modifyDimensions"] = "modifyDimensions"
    element_id: EntityId
    values: dict[str, float] = Field(
        min_length=1,
        description="camelCase dimension fields, e.g. {'thicknessMm': 230}. Allowed: "
        + "; ".join(f"{k}: {', '.join(sorted(v))}" for k, v in DIMENSION_FIELDS.items()),
    )


class ChangeAction(StrEnum):
    ADD = "add"
    REMOVE = "remove"
    UPDATE = "update"


class ElementChange(EngineModel):
    action: ChangeAction
    collection: Literal["rooms", "walls", "openings", "staircases", "furniture", "floors"]
    floor_id: str | None = Field(description="Null for floors themselves.")
    id: str
    index: int = Field(ge=0, description="Position in the collection.")
    before: dict[str, Any] | None = None
    after: dict[str, Any] | None = None


class ApplyChanges(EngineModel):
    """Replays recorded element changes; used for undo and redo."""

    op: Literal["applyChanges"] = "applyChanges"
    # An undo never needs more changes than a design within the budget has elements.
    changes: list[ElementChange] = Field(max_length=MAX_ELEMENTS)


Operation = Annotated[
    AddRoom
    | RemoveRoom
    | MoveRoom
    | ResizeRoom
    | AddWall
    | RemoveWall
    | AddOpening
    | MoveOpening
    | RemoveOpening
    | ModifyDimensions
    | ApplyChanges,
    Field(discriminator="op"),
]


class OperationPolicy(StrEnum):
    ALLOW = "allow"
    """Apply even if the result has problems (the editor's default)."""
    REJECT_NEW_ERRORS = "reject_new_errors"
    """Refuse a result that introduces any error-severity issue (for AI tools)."""


class OperationStatus(StrEnum):
    APPLIED = "applied"
    REJECTED = "rejected"
    INVALID = "invalid"


class OperationError(EngineModel):
    code: str
    message: str
    operation_index: int | None
    details: list[dict[str, Any]] = Field(default_factory=list[dict[str, Any]])


class OperationResult(EngineModel):
    status: OperationStatus
    applied: bool
    document: dict[str, Any] = Field(
        description="The resulting design if applied, otherwise the original, unchanged."
    )
    changes: list[ElementChange]
    inverse: list[ApplyChanges] = Field(description="Apply to the result to undo.")
    affected_element_ids: list[str]
    notes: list[str]
    error: OperationError | None
    introduced_issue_ids: list[str]
    resolved_issue_ids: list[str]
    analysis: DesignAnalysis | None = Field(
        description="Analysis of the resulting design (of the refused result when rejected)."
    )


class OperationFailedError(Exception):
    def __init__(self, code: str, message: str, details: list[dict[str, Any]] | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or []


# --------------------------------------------------------------------------
# Working copy with change recording
# --------------------------------------------------------------------------


class Workspace:
    """A mutable raw (camelCase) copy of the document that records changes."""

    def __init__(self, raw: Raw) -> None:
        self.raw = raw
        self.changes: list[ElementChange] = []
        self.notes: list[str] = []

    # --- lookup ---------------------------------------------------------------

    def floors(self) -> list[Raw]:
        return self.raw["building"]["floors"]

    def floor(self, floor_id: str) -> Raw:
        for f in self.floors():
            if f["id"] == floor_id:
                return f
        raise OperationFailedError("not_found", f"Floor {floor_id} does not exist.")

    def find(self, collection: str, element_id: str) -> tuple[Raw, Raw]:
        """(floor, element) for an element in a floor collection."""
        for f in self.floors():
            for item in f.get(collection, []):
                if item["id"] == element_id:
                    return f, item
        label = collection.rstrip("s").replace("furniture", "furniture item")
        raise OperationFailedError("not_found", f"No {label} with id {element_id}.")

    def all_ids(self) -> set[str]:
        ids: set[str] = set()
        for f in self.floors():
            ids.add(f["id"])
            for collection in ("rooms", "walls", "openings", "staircases", "furniture"):
                ids.update(item["id"] for item in f.get(collection, []))
        return ids

    def require_new_id(self, element_id: str) -> None:
        if element_id in self.all_ids():
            raise OperationFailedError("duplicate_id", f"The id {element_id} is already used.")

    def new_id(self, base: str) -> str:
        used = self.all_ids()
        k = 1
        while True:
            candidate = f"{base}-{k}"[:64]
            if candidate not in used:
                return candidate
            k += 1

    def floor_model(self, floor_id: str) -> Floor:
        try:
            return Floor.model_validate(self.floor(floor_id))
        except ValidationError as exc:
            raise OperationFailedError(
                "invalid_result",
                f"Floor {floor_id} is not valid after the change.",
                _details(exc),
            ) from exc

    # --- primitive changes -------------------------------------------------------

    def _collection(self, collection: str, floor_id: str | None) -> list[Raw]:
        if collection == "floors":
            return self.floors()
        if floor_id is None:
            raise OperationFailedError("invalid_input", f"{collection} need a floorId.")
        return self.floor(floor_id).setdefault(collection, [])

    def add(self, collection: str, floor_id: str, element: Raw, index: int | None = None) -> None:
        items = self._collection(collection, floor_id)
        position = len(items) if index is None else index
        items.insert(position, copy.deepcopy(element))
        self._record(ChangeAction.ADD, collection, floor_id, element["id"], position, None, element)

    def remove(self, collection: str, floor_id: str, element_id: str) -> Raw:
        items = self._collection(collection, floor_id)
        for position, item in enumerate(items):
            if item["id"] == element_id:
                items.pop(position)
                self._record(
                    ChangeAction.REMOVE, collection, floor_id, element_id, position, item, None
                )
                return item
        raise OperationFailedError("not_found", f"No {collection[:-1]} with id {element_id}.")

    def update(self, collection: str, floor_id: str | None, element_id: str, new: Raw) -> None:
        items = self._collection(collection, floor_id)
        for position, item in enumerate(items):
            if item["id"] == element_id:
                items[position] = copy.deepcopy(new)
                self._record(
                    ChangeAction.UPDATE, collection, floor_id, element_id, position, item, new
                )
                return
        raise OperationFailedError("not_found", f"No {collection[:-1]} with id {element_id}.")

    def _record(
        self,
        action: ChangeAction,
        collection: str,
        floor_id: str | None,
        element_id: str,
        index: int,
        before: Raw | None,
        after: Raw | None,
    ) -> None:
        self.changes.append(
            ElementChange.model_validate(
                {
                    "action": action,
                    "collection": collection,
                    "floor_id": None if collection == "floors" else floor_id,
                    "id": element_id,
                    "index": index,
                    "before": copy.deepcopy(before),
                    "after": copy.deepcopy(after),
                }
            )
        )


def _details(exc: ValidationError) -> list[dict[str, Any]]:
    return [
        {"loc": [str(p) for p in e.get("loc", ())], "message": str(e.get("msg", ""))}
        for e in exc.errors()
    ]


def invert(changes: list[ElementChange]) -> list[ElementChange]:
    """Changes that undo ``changes`` when applied after them."""
    flipped = {
        ChangeAction.ADD: ChangeAction.REMOVE,
        ChangeAction.REMOVE: ChangeAction.ADD,
        ChangeAction.UPDATE: ChangeAction.UPDATE,
    }
    return [
        c.model_copy(update={"action": flipped[c.action], "before": c.after, "after": c.before})
        for c in reversed(changes)
    ]


# --------------------------------------------------------------------------
# Wall helpers
# --------------------------------------------------------------------------


def _exclusive_walls(ctx: FloorContext, room_id: str) -> list[str]:
    """Walls lying on the room's boundary with no other room on either side."""
    rs = ctx.room_by_id[room_id]
    ring = rs.poly.boundary.buffer(LENGTH_EPS_MM)
    out: list[str] = []
    for w in ctx.wall_candidates(ring):
        if w.line.difference(ring).length > LENGTH_EPS_MM:
            continue
        others: set[str] = set()
        for t in (0.25, 0.5, 0.75):
            left, right = probe_sides(ctx, w, w.length * t)
            others.update(left)
            others.update(right)
        if others <= {room_id}:
            out.append(w.wall.id)
    return sorted(out)


def _create_walls(ws: Workspace, floor_id: str, room_id: str) -> list[str]:
    """Add walls on the uncovered stretches of a room's boundary."""
    floor = ws.floor_model(floor_id)
    ctx = build_context(floor)
    rs = ctx.room_by_id[room_id]
    defaults = ws.raw["building"].get("defaults", {})
    exterior_t = float(defaults.get("exteriorWallThicknessMm", 230))
    interior_t = float(defaults.get("interiorWallThicknessMm", 115))
    created: list[str] = []
    for a, b in pg.edges(rs.pts):
        cover = edge_cover(ctx, a, b)
        d = pg.unit(pg.sub(b, a))
        outward = pg.right_normal(d)
        for lo, hi in cover.uncovered:
            start = pg.add(a, pg.scale(d, lo))
            end = pg.add(a, pg.scale(d, hi))
            mid = pg.add(a, pg.scale(d, (lo + hi) / 2))
            beyond = [
                r
                for r in ctx.rooms_at(pg.add(mid, pg.scale(outward, SIDE_PROBE_MM)))
                if r != room_id
            ]
            kind = WallKind.INTERIOR if beyond else WallKind.EXTERIOR
            wall_id = ws.new_id(f"{room_id}-w")
            ws.add(
                "walls",
                floor_id,
                {
                    "id": wall_id,
                    "start": {"x": start[0], "y": start[1]},
                    "end": {"x": end[0], "y": end[1]},
                    "thicknessMm": exterior_t if kind is WallKind.EXTERIOR else interior_t,
                    "kind": kind.value,
                    "heightMm": None,
                    "loadBearing": False,
                },
            )
            created.append(wall_id)
    return created


def _remove_wall_cascade(ws: Workspace, floor_id: str, wall_id: str) -> list[Raw]:
    floor = ws.floor(floor_id)
    hosted = [o["id"] for o in floor.get("openings", []) if o["wallId"] == wall_id]
    removed = [ws.remove("openings", floor_id, oid) for oid in hosted]
    ws.remove("walls", floor_id, wall_id)
    return removed


def _wall_xy(wall: Raw) -> tuple[XY, XY]:
    return (wall["start"]["x"], wall["start"]["y"]), (wall["end"]["x"], wall["end"]["y"])


# --------------------------------------------------------------------------
# Operation handlers
# --------------------------------------------------------------------------


def _add_room(ws: Workspace, op: AddRoom) -> None:
    ws.floor(op.floor_id)
    ws.require_new_id(op.room.id)
    ws.add("rooms", op.floor_id, op.room.model_dump(mode="json", by_alias=True))
    if op.create_walls:
        _create_walls(ws, op.floor_id, op.room.id)


def _remove_room(ws: Workspace, op: RemoveRoom) -> None:
    floor, _ = ws.find("rooms", op.room_id)
    floor_id = floor["id"]
    exclusive: list[str] = []
    if op.remove_walls:
        exclusive = _exclusive_walls(build_context(ws.floor_model(floor_id)), op.room_id)
    ws.remove("rooms", floor_id, op.room_id)
    for wall_id in exclusive:
        _remove_wall_cascade(ws, floor_id, wall_id)
    # Furniture placed in the room goes with it.
    for item in list(floor.get("furniture", [])):
        if item.get("roomId") == op.room_id:
            ws.remove("furniture", floor_id, item["id"])


def _move_room(ws: Workspace, op: MoveRoom) -> None:
    floor, room = ws.find("rooms", op.room_id)
    floor_id = floor["id"]
    exclusive = (
        _exclusive_walls(build_context(ws.floor_model(floor_id)), op.room_id)
        if op.move_walls
        else []
    )
    moved = copy.deepcopy(room)
    moved["boundary"] = [{"x": p["x"] + op.dx_mm, "y": p["y"] + op.dy_mm} for p in room["boundary"]]
    ws.update("rooms", floor_id, op.room_id, moved)
    for wall_id in exclusive:
        _, wall = ws.find("walls", wall_id)
        new = copy.deepcopy(wall)
        for end in ("start", "end"):
            new[end] = {"x": wall[end]["x"] + op.dx_mm, "y": wall[end]["y"] + op.dy_mm}
        ws.update("walls", floor_id, wall_id, new)
    for item in list(floor.get("furniture", [])):
        if item.get("roomId") == op.room_id:
            new_item = copy.deepcopy(item)
            new_item["center"] = {
                "x": item["center"]["x"] + op.dx_mm,
                "y": item["center"]["y"] + op.dy_mm,
            }
            ws.update("furniture", floor_id, item["id"], new_item)


def _rectangle_boundary(room: Raw, op: ResizeRoom) -> list[XY]:
    pts: list[XY] = [(p["x"], p["y"]) for p in room["boundary"]]
    xs = sorted({round(x, 6) for x, _ in pts})
    ys = sorted({round(y, 6) for _, y in pts})
    if len(pts) != 4 or len(xs) != 2 or len(ys) != 2:
        raise OperationFailedError(
            "not_rectangular",
            f"Room {room['id']} is not an axis-aligned rectangle; give a new boundary instead.",
        )
    x0, x1 = xs
    y0, y1 = ys
    w = op.width_mm if op.width_mm is not None else x1 - x0
    d = op.depth_mm if op.depth_mm is not None else y1 - y0
    a = op.anchor.value
    if a in ("sw", "w", "nw"):
        nx0 = x0
    elif a in ("se", "e", "ne"):
        nx0 = x1 - w
    else:
        nx0 = (x0 + x1) / 2 - w / 2
    if a in ("sw", "s", "se"):
        ny0 = y0
    elif a in ("nw", "n", "ne"):
        ny0 = y1 - d
    else:
        ny0 = (y0 + y1) / 2 - d / 2
    return [(nx0, ny0), (nx0 + w, ny0), (nx0 + w, ny0 + d), (nx0, ny0 + d)]


def _resize_room(ws: Workspace, op: ResizeRoom) -> None:
    if op.boundary is None and op.width_mm is None and op.depth_mm is None:
        raise OperationFailedError("invalid_input", "Give a boundary, or widthMm and/or depthMm.")
    if op.boundary is not None and (op.width_mm is not None or op.depth_mm is not None):
        raise OperationFailedError("invalid_input", "Give either a boundary or widthMm/depthMm.")
    floor, room = ws.find("rooms", op.room_id)
    floor_id = floor["id"]
    new_pts = (
        [(p.x, p.y) for p in op.boundary]
        if op.boundary is not None
        else _rectangle_boundary(room, op)
    )
    exclusive = (
        _exclusive_walls(build_context(ws.floor_model(floor_id)), op.room_id)
        if op.sync_walls
        else []
    )
    stashed: list[tuple[Raw, XY, XY]] = []  # opening, old wall direction, old start point
    for wall_id in exclusive:
        _, wall = ws.find("walls", wall_id)
        a, b = _wall_xy(wall)
        d = pg.unit(pg.sub(b, a))
        for opening in _remove_wall_cascade(ws, floor_id, wall_id):
            stashed.append((opening, d, pg.add(a, pg.scale(d, opening["offsetMm"]))))
    resized = copy.deepcopy(room)
    resized["boundary"] = [{"x": x, "y": y} for x, y in new_pts]
    ws.update("rooms", floor_id, op.room_id, resized)
    if not op.sync_walls:
        return
    created = _create_walls(ws, floor_id, op.room_id)
    for opening, direction, start in stashed:
        candidates: list[tuple[float, str, float, float]] = []
        for wall_id in created:
            _, wall = ws.find("walls", wall_id)
            a, b = _wall_xy(wall)
            wd = pg.unit(pg.sub(b, a))
            if pg.dot(wd, direction) < 1 - 1e-9:
                continue  # not parallel in the same direction
            gap = pg.point_line_distance(start, a, b)
            candidates.append((gap, wall_id, pg.project_param(start, a, b), pg.distance(a, b)))
        if not candidates:
            raise OperationFailedError(
                "opening_lost",
                f"Opening {opening['id']} has no matching wall after resizing {op.room_id}.",
            )
        _, wall_id, offset, length = min(candidates)
        width = float(opening["widthMm"])
        if width > length + LENGTH_EPS_MM:
            raise OperationFailedError(
                "opening_lost",
                f"Opening {opening['id']} ({width:g} mm) no longer fits on its wall "
                f"({length:g} mm) after resizing {op.room_id}.",
            )
        clamped = min(max(offset, 0.0), length - width)
        if abs(clamped - offset) > LENGTH_EPS_MM:
            ws.notes.append(
                f"Opening {opening['id']} moved {abs(clamped - offset):.0f} mm along its wall to "
                "stay within it."
            )
        ws.add("openings", floor_id, {**opening, "wallId": wall_id, "offsetMm": round(clamped, 1)})


def _add_wall(ws: Workspace, op: AddWall) -> None:
    ws.floor(op.floor_id)
    ws.require_new_id(op.wall.id)
    ws.add("walls", op.floor_id, op.wall.model_dump(mode="json", by_alias=True))


def _remove_wall(ws: Workspace, op: RemoveWall) -> None:
    floor, _ = ws.find("walls", op.wall_id)
    _remove_wall_cascade(ws, floor["id"], op.wall_id)


def _check_fits(wall: Raw, offset: float, width: float, opening_id: str) -> None:
    a, b = _wall_xy(wall)
    length = pg.distance(a, b)
    if offset + width > length + LENGTH_EPS_MM:
        raise OperationFailedError(
            "opening_beyond_wall",
            f"Opening {opening_id} would end {offset + width - length:.1f} mm past the end of "
            f"wall {wall['id']} ({length:g} mm long).",
            [{"wallLengthMm": round(length, 1), "maxOffsetMm": round(max(0.0, length - width), 1)}],
        )


def _add_opening(ws: Workspace, op: AddOpening) -> None:
    floor, wall = ws.find("walls", op.opening.wall_id)
    ws.require_new_id(op.opening.id)
    _check_fits(wall, op.opening.offset_mm, op.opening.width_mm, op.opening.id)
    ws.add("openings", floor["id"], op.opening.model_dump(mode="json", by_alias=True))


def _move_opening(ws: Workspace, op: MoveOpening) -> None:
    floor, opening = ws.find("openings", op.opening_id)
    wall_id = op.wall_id or opening["wallId"]
    wall = next((w for w in floor.get("walls", []) if w["id"] == wall_id), None)
    if wall is None:
        raise OperationFailedError(
            "not_found", f"Wall {wall_id} is not on the same floor as opening {op.opening_id}."
        )
    _check_fits(wall, op.offset_mm, float(opening["widthMm"]), op.opening_id)
    ws.update(
        "openings",
        floor["id"],
        op.opening_id,
        {**opening, "wallId": wall_id, "offsetMm": op.offset_mm},
    )


def _remove_opening(ws: Workspace, op: RemoveOpening) -> None:
    floor, _ = ws.find("openings", op.opening_id)
    ws.remove("openings", floor["id"], op.opening_id)


def _modify_dimensions(ws: Workspace, op: ModifyDimensions) -> None:
    for f in ws.floors():
        if f["id"] == op.element_id:
            collection, floor_id, element = "floors", None, f
            break
    else:
        for collection_name in ("rooms", "walls", "openings", "staircases", "furniture"):
            try:
                floor, element = ws.find(collection_name, op.element_id)
            except OperationFailedError:
                continue
            collection, floor_id = collection_name, floor["id"]
            break
        else:
            raise OperationFailedError("not_found", f"No element with id {op.element_id}.")
    allowed = DIMENSION_FIELDS[collection]
    unknown = sorted(set(op.values) - allowed)
    if unknown:
        raise OperationFailedError(
            "invalid_input",
            f"{', '.join(unknown)} cannot be changed on {collection}; allowed: "
            f"{', '.join(sorted(allowed))}.",
        )
    if collection == "openings":
        walls = ws.floor(floor_id or "").get("walls", [])
        wall = next((w for w in walls if w["id"] == element["wallId"]), None)
        if wall is None:
            raise OperationFailedError(
                "not_found", f"Wall {element['wallId']} of opening {op.element_id} does not exist."
            )
        offset = op.values["offsetMm"] if "offsetMm" in op.values else float(element["offsetMm"])
        width = op.values["widthMm"] if "widthMm" in op.values else float(element["widthMm"])
        _check_fits(wall, offset, width, op.element_id)
    if collection == "floors":
        new_floor = {**element, **op.values}
        ws.update("floors", None, op.element_id, new_floor)
    else:
        ws.update(collection, floor_id, op.element_id, {**element, **op.values})


def _apply_changes(ws: Workspace, op: ApplyChanges) -> None:
    for change in op.changes:
        floor_id = change.floor_id or ""
        if change.action is ChangeAction.ADD:
            if change.after is None:
                raise OperationFailedError(
                    "invalid_input", f"Change for {change.id} has no 'after'."
                )
            # Duplicate ids are refused by the final schema validation (_ids_unique),
            # which returns the original; checking here per change was O(n) each.
            ws.add(change.collection, floor_id, change.after, change.index)
        elif change.action is ChangeAction.REMOVE:
            ws.remove(change.collection, floor_id, change.id)
        else:
            if change.after is None:
                raise OperationFailedError(
                    "invalid_input", f"Change for {change.id} has no 'after'."
                )
            ws.update(change.collection, change.floor_id, change.id, change.after)


_HANDLERS: dict[str, Any] = {
    "addRoom": _add_room,
    "removeRoom": _remove_room,
    "moveRoom": _move_room,
    "resizeRoom": _resize_room,
    "addWall": _add_wall,
    "removeWall": _remove_wall,
    "addOpening": _add_opening,
    "moveOpening": _move_opening,
    "removeOpening": _remove_opening,
    "modifyDimensions": _modify_dimensions,
    "applyChanges": _apply_changes,
}


# --------------------------------------------------------------------------
# Pipeline
# --------------------------------------------------------------------------


def apply_operations(
    design: DesignDocument,
    operations: list[Operation],
    *,
    policy: OperationPolicy = OperationPolicy.ALLOW,
    options: AnalysisOptions | None = None,
    brief: BuildingRequirements | None = None,
) -> OperationResult:
    """Raises ``DesignTooLargeError`` if ``design`` exceeds the engine's input budget."""
    check_size(design)
    original = design.model_dump(mode="json", by_alias=True)
    ws = Workspace(copy.deepcopy(original))

    def fail(error: OperationError) -> OperationResult:
        return OperationResult(
            status=OperationStatus.INVALID,
            applied=False,
            document=original,
            changes=[],
            inverse=[],
            affected_element_ids=[],
            notes=[],
            error=error,
            introduced_issue_ids=[],
            resolved_issue_ids=[],
            analysis=None,
        )

    for index, op in enumerate(operations):
        try:
            _HANDLERS[op.op](ws, op)
        except OperationFailedError as exc:
            return fail(
                OperationError(
                    code=exc.code, message=exc.message, operation_index=index, details=exc.details
                )
            )
        # Malformed raw data from applyChanges surfaces here; the result is
        # re-validated against the schema anyway, so refuse instead of a 500.
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            return fail(
                OperationError(
                    code="invalid_input",
                    message=f"Operation {index} ({op.op}) could not be applied: {exc}",
                    operation_index=index,
                )
            )
    # The inverse is one applyChanges, which holds at most MAX_ELEMENTS changes.
    if len(ws.changes) > MAX_ELEMENTS:
        return fail(
            OperationError(
                code="too_many_changes",
                message=f"The operations would record {len(ws.changes)} element changes; "
                f"at most {MAX_ELEMENTS} can be applied (and undone) at once.",
                operation_index=None,
            )
        )
    try:
        result = DesignDocument.model_validate(ws.raw)
    except ValidationError as exc:
        return fail(
            OperationError(
                code="invalid_result",
                message="The result would not be a valid design document.",
                operation_index=None,
                details=_details(exc),
            )
        )
    try:
        check_size(result)
    except DesignTooLargeError as exc:
        return fail(OperationError(code="design_too_large", message=str(exc), operation_index=None))

    before = analyze_design(design, options, brief)
    after = analyze_design(result, options, brief)
    before_errors = {i.id for i in before.report.issues if i.severity is Severity.ERROR}
    before_ids = {i.id for i in before.report.issues}
    after_ids = {i.id for i in after.report.issues}
    introduced = sorted(after_ids - before_ids)
    new_errors = [
        i for i in after.report.issues if i.severity is Severity.ERROR and i.id not in before_errors
    ]
    affected = sorted({c.id for c in ws.changes})
    if policy is OperationPolicy.REJECT_NEW_ERRORS and new_errors:
        return OperationResult(
            status=OperationStatus.REJECTED,
            applied=False,
            document=original,
            changes=[],
            inverse=[],
            affected_element_ids=affected,
            notes=ws.notes,
            error=OperationError(
                code="introduces_errors",
                message=f"The change would introduce {len(new_errors)} error(s): "
                + "; ".join(i.message for i in new_errors[:5]),
                operation_index=None,
                details=[{"issueId": i.id, "ruleId": i.rule_id} for i in new_errors],
            ),
            introduced_issue_ids=introduced,
            resolved_issue_ids=sorted(before_ids - after_ids),
            analysis=after,
        )
    return OperationResult(
        status=OperationStatus.APPLIED,
        applied=True,
        document=result.model_dump(mode="json", by_alias=True),
        changes=ws.changes,
        inverse=[ApplyChanges(changes=invert(ws.changes))] if ws.changes else [],
        affected_element_ids=affected,
        notes=ws.notes,
        error=None,
        introduced_issue_ids=introduced,
        resolved_issue_ids=sorted(before_ids - after_ids),
        analysis=after,
    )

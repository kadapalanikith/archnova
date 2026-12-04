/**
 * A few geometric checks run in the browser for the website demonstrations.
 * They are deliberately simple (axis-aligned rectangles) and are NOT the
 * production geometry engine, which is planned server-side (Shapely).
 */
import type { DesignDocument, Room, Wall } from "@archnova/design-schema";
import { boundsOf, buildableRect, wallLength, type Bounds } from "./geometry";
import { floorAt, type FullFloor } from "./floors";

export type Check = { id: string; label: string; passed: boolean; detail: string };

const rectOf = (room: Room): Bounds => boundsOf(room.boundary);

function overlaps(a: Bounds, b: Bounds): boolean {
  return Math.min(a.maxX, b.maxX) > Math.max(a.minX, b.minX) && Math.min(a.maxY, b.maxY) > Math.max(a.minY, b.minY);
}

/** Walls lying along a room edge (colinear and overlapping it). */
export function wallsOnRoom(room: Room, walls: Wall[]): Wall[] {
  const r = rectOf(room);
  return walls.filter((w) => {
    if (w.start.x === w.end.x && (w.start.x === r.minX || w.start.x === r.maxX)) {
      return Math.min(w.start.y, w.end.y) < r.maxY && Math.max(w.start.y, w.end.y) > r.minY;
    }
    if (w.start.y === w.end.y && (w.start.y === r.minY || w.start.y === r.maxY)) {
      return Math.min(w.start.x, w.end.x) < r.maxX && Math.max(w.start.x, w.end.x) > r.minX;
    }
    return false;
  });
}

/** The wall along one side of a rectangular room, if any. */
export function wallOnSide(room: Room, walls: Wall[], side: "north" | "south" | "east" | "west"): Wall | undefined {
  const r = rectOf(room);
  return wallsOnRoom(room, walls).find((w) => {
    if (side === "north") return w.start.y === w.end.y && w.start.y === r.maxY;
    if (side === "south") return w.start.y === w.end.y && w.start.y === r.minY;
    if (side === "east") return w.start.x === w.end.x && w.start.x === r.maxX;
    return w.start.x === w.end.x && w.start.x === r.minX;
  });
}

/** True if an opening on one of the room's walls lies within the room's edge. */
function hasAccess(room: Room, floor: FullFloor): boolean {
  const r = rectOf(room);
  return (floor.openings ?? []).some((o) => {
    if (o.kind === "window") return false;
    const w = wallsOnRoom(room, floor.walls).find((x) => x.id === o.wallId);
    if (!w) return false;
    const len = wallLength(w);
    const t0 = o.offsetMm / len;
    const t1 = (o.offsetMm + o.widthMm) / len;
    const at = (t: number) => ({ x: w.start.x + (w.end.x - w.start.x) * t, y: w.start.y + (w.end.y - w.start.y) * t });
    const a = at(t0);
    const b = at(t1);
    const lo = w.start.x === w.end.x ? Math.min(a.y, b.y) : Math.min(a.x, b.x);
    const hi = w.start.x === w.end.x ? Math.max(a.y, b.y) : Math.max(a.x, b.x);
    const [rLo, rHi] = w.start.x === w.end.x ? [r.minY, r.maxY] : [r.minX, r.maxX];
    return Math.min(hi, rHi) - Math.max(lo, rLo) > 300;
  });
}

export function runChecks(design: DesignDocument, level = 0): Check[] {
  const floor = floorAt(design, level);
  const setbacks = design.site.setbacks ?? { defaultMm: 0, perEdge: [] };
  const buildable = buildableRect(design.site.boundary, setbacks.defaultMm ?? 0, setbacks.perEdge ?? []);
  const rooms = floor.rooms;

  const pairs = rooms.flatMap((a, i) => rooms.slice(i + 1).filter((b) => overlaps(rectOf(a), rectOf(b))).map((b) => `${a.name} / ${b.name}`));
  const outside = rooms.filter((r) => {
    const b = rectOf(r);
    return b.minX < buildable.minX || b.minY < buildable.minY || b.maxX > buildable.maxX || b.maxY > buildable.maxY;
  });
  const badOpenings = (floor.openings ?? []).filter((o) => {
    const w = floor.walls.find((x) => x.id === o.wallId);
    return !w || o.offsetMm + o.widthMm > wallLength(w);
  });
  const noAccess = rooms.filter((r) => !hasAccess(r, floor));
  const habitable = rooms.filter((r) => ["living", "dining", "master_bedroom", "bedroom", "kitchen", "study"].includes(r.type));
  const noWindow = habitable.filter(
    (r) => !(floor.openings ?? []).some((o) => o.kind === "window" && wallsOnRoom(r, floor.walls).some((w) => w.id === o.wallId && w.kind === "exterior")),
  );

  return [
    { id: "overlap", label: "Rooms do not overlap", passed: pairs.length === 0, detail: pairs.length ? pairs.join(", ") : `${rooms.length} rooms checked` },
    { id: "setback", label: "Building stays inside the setbacks", passed: outside.length === 0, detail: outside.length ? outside.map((r) => r.name).join(", ") : "Front 3.00 m, sides and rear 1.50 m" },
    { id: "openings", label: "Every door and window fits its wall", passed: badOpenings.length === 0, detail: `${(floor.openings ?? []).length} openings checked` },
    { id: "access", label: "Every room can be entered", passed: noAccess.length === 0, detail: noAccess.length ? `No door: ${noAccess.map((r) => r.name).join(", ")}` : "A door or passage reaches each room" },
    { id: "daylight", label: "Habitable rooms have an outside window", passed: noWindow.length === 0, detail: noWindow.length ? noWindow.map((r) => r.name).join(", ") : `${habitable.length} rooms checked` },
  ];
}

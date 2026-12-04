/** Pure plan geometry on the canonical design schema (millimetres, +y = plot "up"). */
import type { Floor, Opening, Point, Room, Wall } from "@archnova/design-schema";

export type Vec = { x: number; y: number };
export type Bounds = { minX: number; minY: number; maxX: number; maxY: number };

export const wallLength = (w: Wall): number => Math.hypot(w.end.x - w.start.x, w.end.y - w.start.y);

/** Unit vector along the wall (start → end). */
export function wallDirection(w: Wall): Vec {
  const len = wallLength(w);
  return { x: (w.end.x - w.start.x) / len, y: (w.end.y - w.start.y) / len };
}

/** Unit normal pointing to the wall's LEFT side (walking start → end). */
export function wallLeftNormal(w: Wall): Vec {
  const d = wallDirection(w);
  return { x: -d.y, y: d.x };
}

export function pointAlong(w: Wall, distance: number, side = 0): Vec {
  const d = wallDirection(w);
  const n = wallLeftNormal(w);
  return { x: w.start.x + d.x * distance + n.x * side, y: w.start.y + d.y * distance + n.y * side };
}

/** Rectangle covering the wall between two distances along it, extended by `extend` at both ends. */
export function wallRect(w: Wall, from: number, to: number, extendStart = 0, extendEnd = 0): Vec[] {
  const half = w.thicknessMm / 2;
  const a = from - extendStart;
  const b = to + extendEnd;
  return [pointAlong(w, a, -half), pointAlong(w, b, -half), pointAlong(w, b, half), pointAlong(w, a, half)];
}

export type Interval = { from: number; to: number };

/** The parts of a wall NOT interrupted by openings — what a plan cut shows as solid. */
export function solidIntervals(w: Wall, openings: Opening[]): Interval[] {
  const length = wallLength(w);
  const gaps = openings
    .filter((o) => o.wallId === w.id)
    .map((o) => ({ from: o.offsetMm, to: o.offsetMm + o.widthMm }))
    .sort((a, b) => a.from - b.from);
  const solid: Interval[] = [];
  let cursor = 0;
  for (const gap of gaps) {
    if (gap.from > cursor) solid.push({ from: cursor, to: gap.from });
    cursor = Math.max(cursor, gap.to);
  }
  if (cursor < length) solid.push({ from: cursor, to: length });
  return solid;
}

export type WallPiece = { from: number; to: number; z0: number; z1: number };

/**
 * Solid 3D pieces of a wall: full height between openings, plus the parts above
 * door/passage heads and below/above windows. Heights are relative to the floor.
 */
export function wallPieces(w: Wall, openings: Opening[], wallHeight: number): WallPiece[] {
  const pieces: WallPiece[] = solidIntervals(w, openings).map((i) => ({ ...i, z0: 0, z1: wallHeight }));
  for (const o of openings) {
    if (o.wallId !== w.id) continue;
    const from = o.offsetMm;
    const to = o.offsetMm + o.widthMm;
    const sill = o.sillHeightMm ?? 0;
    const head = sill + o.heightMm;
    if (sill > 0) pieces.push({ from, to, z0: 0, z1: Math.min(sill, wallHeight) });
    if (head < wallHeight) pieces.push({ from, to, z0: head, z1: wallHeight });
  }
  return pieces;
}

export function polygonArea(points: Point[]): number {
  let sum = 0;
  points.forEach((a, i) => {
    const b = points[(i + 1) % points.length]!;
    sum += a.x * b.y - b.x * a.y;
  });
  return Math.abs(sum) / 2;
}

/** Area-weighted centroid. */
export function polygonCentroid(points: Point[]): Vec {
  let cx = 0;
  let cy = 0;
  let a2 = 0;
  points.forEach((a, i) => {
    const b = points[(i + 1) % points.length]!;
    const cross = a.x * b.y - b.x * a.y;
    a2 += cross;
    cx += (a.x + b.x) * cross;
    cy += (a.y + b.y) * cross;
  });
  return { x: cx / (3 * a2), y: cy / (3 * a2) };
}

export function boundsOf(points: Iterable<Vec>): Bounds {
  const b = { minX: Infinity, minY: Infinity, maxX: -Infinity, maxY: -Infinity };
  for (const p of points) {
    b.minX = Math.min(b.minX, p.x);
    b.minY = Math.min(b.minY, p.y);
    b.maxX = Math.max(b.maxX, p.x);
    b.maxY = Math.max(b.maxY, p.y);
  }
  return b;
}

export function floorBounds(floor: Floor): Bounds {
  return boundsOf((floor.walls ?? []).flatMap((w) => [w.start, w.end]));
}

const isAxisAlignedRect = (pts: Point[]): boolean =>
  pts.length === 4 &&
  pts.every((a, i) => {
    const b = pts[(i + 1) % 4]!;
    return a.x === b.x || a.y === b.y;
  });

/**
 * Clear (finished-face) area of a rectangular room: each side moves inward by
 * half the thickness of the wall on it. Rooms are drawn on wall centrelines,
 * so centreline area would overstate usable space. Sides without a wall (open
 * plan) stay where they are. Non-rectangular rooms fall back to centreline area.
 */
export function clearArea(room: Room, walls: Wall[]): number {
  if (!isAxisAlignedRect(room.boundary)) return polygonArea(room.boundary);
  const b = boundsOf(room.boundary);
  const halfOn = (axis: "x" | "y", at: number, lo: number, hi: number): number => {
    const wall = walls.find((w) => {
      if (axis === "x") {
        return w.start.x === at && w.end.x === at && Math.min(w.start.y, w.end.y) < hi && Math.max(w.start.y, w.end.y) > lo;
      }
      return w.start.y === at && w.end.y === at && Math.min(w.start.x, w.end.x) < hi && Math.max(w.start.x, w.end.x) > lo;
    });
    return wall ? wall.thicknessMm / 2 : 0;
  };
  const width = b.maxX - b.minX - halfOn("x", b.minX, b.minY, b.maxY) - halfOn("x", b.maxX, b.minY, b.maxY);
  const depth = b.maxY - b.minY - halfOn("y", b.minY, b.minX, b.maxX) - halfOn("y", b.maxY, b.minX, b.maxX);
  return Math.max(0, width) * Math.max(0, depth);
}

/** Buildable rectangle of a rectangular plot after setbacks (edge 0 = south, then CCW). */
export function buildableRect(boundary: Point[], defaultMm: number, perEdge: { edgeIndex: number; distanceMm: number }[]): Bounds {
  const b = boundsOf(boundary);
  const s = (edge: number) => perEdge.find((e) => e.edgeIndex === edge)?.distanceMm ?? defaultMm;
  return { minX: b.minX + s(3), minY: b.minY + s(0), maxX: b.maxX - s(1), maxY: b.maxY - s(2) };
}

export const formatArea = (mm2: number): string => `${(mm2 / 1_000_000).toFixed(1)} m²`;
export const formatLength = (mm: number): string => `${(mm / 1000).toFixed(2)} m`;

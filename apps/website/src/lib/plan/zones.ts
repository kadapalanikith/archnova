/**
 * Direction zones: a 3×3 grid aligned to TRUE north over a footprint, giving
 * the eight compass directions plus the centre. This is pure geometry — which
 * room "should" be in which zone is a matter for the (sourced) Vastu rule set,
 * not this module.
 */
import type { Point } from "@archnova/design-schema";
import type { Bounds, Vec } from "./geometry";

export const ZONES = ["NW", "N", "NE", "W", "C", "E", "SW", "S", "SE"] as const;
export type Zone = (typeof ZONES)[number];

export const ZONE_NAMES: Record<Zone, string> = {
  N: "North",
  NE: "North-east",
  E: "East",
  SE: "South-east",
  S: "South",
  SW: "South-west",
  W: "West",
  NW: "North-west",
  C: "Centre",
};

/**
 * Unit vectors of true north and true east in plan coordinates.
 * `northAngleDeg` is the clockwise angle from plan +y to true north.
 */
export function compass(northAngleDeg: number): { north: Vec; east: Vec } {
  const a = (northAngleDeg * Math.PI) / 180;
  return { north: { x: Math.sin(a), y: Math.cos(a) }, east: { x: Math.cos(a), y: -Math.sin(a) } };
}

export type ZoneGrid = {
  center: Vec;
  north: Vec;
  east: Vec;
  /** Extent of the footprint along true east and true north, relative to its centre. */
  eastRange: [number, number];
  northRange: [number, number];
};

export function zoneGrid(footprint: Bounds, northAngleDeg: number): ZoneGrid {
  const { north, east } = compass(northAngleDeg);
  const center = { x: (footprint.minX + footprint.maxX) / 2, y: (footprint.minY + footprint.maxY) / 2 };
  const corners: Vec[] = [
    { x: footprint.minX, y: footprint.minY },
    { x: footprint.maxX, y: footprint.minY },
    { x: footprint.maxX, y: footprint.maxY },
    { x: footprint.minX, y: footprint.maxY },
  ];
  const e = corners.map((c) => (c.x - center.x) * east.x + (c.y - center.y) * east.y);
  const n = corners.map((c) => (c.x - center.x) * north.x + (c.y - center.y) * north.y);
  return {
    center,
    north,
    east,
    eastRange: [Math.min(...e), Math.max(...e)],
    northRange: [Math.min(...n), Math.max(...n)],
  };
}

const third = (value: number, [lo, hi]: [number, number]): 0 | 1 | 2 => {
  const t = (value - lo) / (hi - lo);
  return t < 1 / 3 ? 0 : t < 2 / 3 ? 1 : 2;
};

export function zoneOf(point: Point, grid: ZoneGrid): Zone {
  const dx = point.x - grid.center.x;
  const dy = point.y - grid.center.y;
  const col = third(dx * grid.east.x + dy * grid.east.y, grid.eastRange); // 0 = west
  const row = third(dx * grid.north.x + dy * grid.north.y, grid.northRange); // 0 = south
  return ZONES[(2 - row) * 3 + col]!;
}

/** Plan-space point at grid fractions (u along east, v along north, both 0..1). */
export function gridPoint(grid: ZoneGrid, u: number, v: number): Vec {
  const e = grid.eastRange[0] + u * (grid.eastRange[1] - grid.eastRange[0]);
  const n = grid.northRange[0] + v * (grid.northRange[1] - grid.northRange[0]);
  return {
    x: grid.center.x + grid.east.x * e + grid.north.x * n,
    y: grid.center.y + grid.east.y * e + grid.north.y * n,
  };
}

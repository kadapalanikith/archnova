/**
 * Orientation, following the design schema's convention: `northAngleDeg` is
 * the clockwise angle from the plan's +y axis to true north (0: +y is north;
 * 90: +x is north). Bearings are clockwise from true north.
 */
import type { Point } from "@archnova/shared-types";

export const DIRECTIONS = [
  { bearing: 0, name: "North", short: "N" },
  { bearing: 45, name: "North-east", short: "NE" },
  { bearing: 90, name: "East", short: "E" },
  { bearing: 135, name: "South-east", short: "SE" },
  { bearing: 180, name: "South", short: "S" },
  { bearing: 225, name: "South-west", short: "SW" },
  { bearing: 270, name: "West", short: "W" },
  { bearing: 315, name: "North-west", short: "NW" },
] as const;

const norm = (deg: number) => ((deg % 360) + 360) % 360;
const round = (deg: number) => Math.round(norm(deg) * 1000) / 1000 % 360;

/** Clockwise angle of a plan vector from +y, in degrees. */
function planAngle(v: Point): number {
  return (Math.atan2(v.x, v.y) * 180) / Math.PI;
}

/** True-north bearing of a plan direction, for a given north angle. */
export function bearingOf(v: Point, northAngleDeg: number): number {
  return round(planAngle(v) - northAngleDeg);
}

/** The north angle that makes plan direction `v` point at `bearing`. */
export function northAngleFor(v: Point, bearing: number): number {
  return round(planAngle(v) - bearing);
}

/** The plot's front (edge 0 of rectangles and trapezoids) faces plan −y. */
export const FRONT: Point = { x: 0, y: -1 };

export function directionName(bearing: number): string {
  const index = Math.round(norm(bearing) / 45) % 8;
  const exact = Math.abs(norm(bearing) - index * 45) < 0.5 || Math.abs(norm(bearing) - 360) < 0.5;
  const name = DIRECTIONS[index]!.name;
  return exact ? name : `${name} (${Math.round(norm(bearing))}°)`;
}

/** Unit vectors for true north and east in plan coordinates. */
export function compass(northAngleDeg: number): { north: Point; east: Point } {
  const a = (northAngleDeg * Math.PI) / 180;
  return { north: { x: Math.sin(a), y: Math.cos(a) }, east: { x: Math.cos(a), y: -Math.sin(a) } };
}

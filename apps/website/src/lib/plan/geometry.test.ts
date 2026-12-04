import { describe, expect, it } from "vitest";
import type { Opening, Wall } from "@archnova/design-schema";
import {
  buildableRect,
  clearArea,
  polygonArea,
  polygonCentroid,
  solidIntervals,
  wallLength,
  wallPieces,
  wallRect,
} from "./geometry";

const wall: Wall = { id: "w", start: { x: 0, y: 0 }, end: { x: 4000, y: 0 }, thicknessMm: 200, kind: "exterior" };
const door: Opening = { id: "d", wallId: "w", kind: "door", offsetMm: 500, widthMm: 1000, heightMm: 2100, sillHeightMm: 0 };
const win: Opening = { id: "n", wallId: "w", kind: "window", offsetMm: 2500, widthMm: 1000, heightMm: 1200, sillHeightMm: 900 };

describe("walls", () => {
  it("measures length", () => expect(wallLength(wall)).toBe(4000));

  it("splits solid parts around openings", () => {
    expect(solidIntervals(wall, [win, door])).toEqual([
      { from: 0, to: 500 },
      { from: 1500, to: 2500 },
      { from: 3500, to: 4000 },
    ]);
  });

  it("keeps the wall above doors and around windows in 3D", () => {
    const pieces = wallPieces(wall, [door, win], 3000);
    expect(pieces).toContainEqual({ from: 500, to: 1500, z0: 2100, z1: 3000 }); // over the door
    expect(pieces).toContainEqual({ from: 2500, to: 3500, z0: 0, z1: 900 }); // below the sill
    expect(pieces).toContainEqual({ from: 2500, to: 3500, z0: 2100, z1: 3000 }); // above the head
    expect(pieces.filter((p) => p.z0 === 0 && p.z1 === 3000)).toHaveLength(3);
  });

  it("ignores openings on other walls", () => {
    expect(solidIntervals(wall, [{ ...door, wallId: "other" }])).toEqual([{ from: 0, to: 4000 }]);
  });

  it("builds a thickness rectangle on both sides of the centreline", () => {
    expect(wallRect(wall, 0, 4000)).toEqual([
      { x: 0, y: -100 },
      { x: 4000, y: -100 },
      { x: 4000, y: 100 },
      { x: 0, y: 100 },
    ]);
  });
});

describe("polygons", () => {
  const square = [
    { x: 0, y: 0 },
    { x: 2000, y: 0 },
    { x: 2000, y: 2000 },
    { x: 0, y: 2000 },
  ];
  it("computes area and centroid", () => {
    expect(polygonArea(square)).toBe(4_000_000);
    expect(polygonCentroid(square)).toEqual({ x: 1000, y: 1000 });
  });

  it("subtracts half the bounding walls for clear area", () => {
    const walls: Wall[] = [
      { id: "s", start: { x: 0, y: 0 }, end: { x: 2000, y: 0 }, thicknessMm: 200, kind: "exterior" },
      { id: "n", start: { x: 0, y: 2000 }, end: { x: 2000, y: 2000 }, thicknessMm: 100, kind: "interior" },
    ];
    // Width unchanged (no side walls); depth loses 100 + 50.
    expect(clearArea({ id: "r", name: "R", type: "other", boundary: square }, walls)).toBe(2000 * 1850);
  });
});

describe("site", () => {
  it("applies setbacks per edge", () => {
    const plot = [
      { x: 0, y: 0 },
      { x: 12000, y: 0 },
      { x: 12000, y: 18000 },
      { x: 0, y: 18000 },
    ];
    expect(buildableRect(plot, 1500, [{ edgeIndex: 0, distanceMm: 3000 }])).toEqual({
      minX: 1500,
      minY: 3000,
      maxX: 10500,
      maxY: 16500,
    });
  });
});

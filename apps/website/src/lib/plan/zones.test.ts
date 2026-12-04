import { describe, expect, it } from "vitest";
import { compass, zoneGrid, zoneOf } from "./zones";

const footprint = { minX: 0, minY: 0, maxX: 9000, maxY: 9000 };

describe("direction zones", () => {
  it("maps the nine cells when plan up is true north", () => {
    const grid = zoneGrid(footprint, 0);
    expect(zoneOf({ x: 8000, y: 8000 }, grid)).toBe("NE");
    expect(zoneOf({ x: 1000, y: 1000 }, grid)).toBe("SW");
    expect(zoneOf({ x: 8000, y: 1000 }, grid)).toBe("SE");
    expect(zoneOf({ x: 4500, y: 4500 }, grid)).toBe("C");
    expect(zoneOf({ x: 4500, y: 8000 }, grid)).toBe("N");
  });

  it("rotates with the north angle (90° = plan right is north)", () => {
    expect(compass(90).north.x).toBeCloseTo(1);
    const grid = zoneGrid(footprint, 90);
    expect(zoneOf({ x: 8000, y: 4500 }, grid)).toBe("N");
    expect(zoneOf({ x: 4500, y: 8000 }, grid)).toBe("W");
    expect(zoneOf({ x: 8000, y: 8000 }, grid)).toBe("NW");
  });

  it("handles diagonal orientations", () => {
    const grid = zoneGrid(footprint, 45);
    expect(zoneOf({ x: 9000, y: 9000 }, grid)).toBe("N");
    expect(zoneOf({ x: 0, y: 0 }, grid)).toBe("S");
  });
});

import { bearingOf, compass, directionName, FRONT, northAngleFor } from "./orientation";

describe("orientation (schema convention: northAngleDeg is clockwise from +y to north)", () => {
  it("matches the schema's definition", () => {
    expect(compass(0).north.y).toBeCloseTo(1);
    expect(compass(90).north.x).toBeCloseTo(1); // 90 means +x is north
  });

  it("works out which way the front (plan −y) faces", () => {
    expect(bearingOf(FRONT, 0)).toBe(180); // +y north → front faces south
    expect(bearingOf(FRONT, 90)).toBe(90); // +x north → −y is east
    expect(bearingOf(FRONT, 180)).toBe(0);
    expect(bearingOf(FRONT, 270)).toBe(270);
  });

  it("inverts: the angle that makes the front face a bearing", () => {
    for (const bearing of [0, 45, 90, 135, 180, 225, 270, 315]) {
      expect(bearingOf(FRONT, northAngleFor(FRONT, bearing))).toBe(bearing);
    }
  });

  it("names directions, with degrees when between the eight points", () => {
    expect(directionName(90)).toBe("East");
    expect(directionName(100)).toBe("East (100°)");
    expect(directionName(359.9)).toBe("North");
  });
});

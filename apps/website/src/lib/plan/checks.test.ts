import { describe, expect, it } from "vitest";
import { sampleDesign } from "@/content/sample-design";
import { runChecks, wallOnSide } from "./checks";
import { floorAt } from "./floors";

describe("demo checks on the sample", () => {
  it("passes every check on both floors", () => {
    for (const level of [0, 1]) {
      const failed = runChecks(sampleDesign, level).filter((c) => !c.passed);
      expect(failed, JSON.stringify(failed)).toEqual([]);
    }
  });

  it("detects an overlap and a setback violation", () => {
    const broken = structuredClone(sampleDesign);
    const living = broken.building.floors[0]!.rooms![0]!;
    living.boundary = living.boundary.map((p) => ({ x: p.x, y: p.y === 3000 ? 2000 : p.y === 7500 ? 8000 : p.y }));
    const checks = Object.fromEntries(runChecks(broken, 0).map((c) => [c.id, c.passed]));
    expect(checks.overlap).toBe(false);
    expect(checks.setback).toBe(false);
  });

  it("finds the wall on a given side of a room", () => {
    const floor = floorAt(sampleDesign, 0);
    const kitchen = floor.rooms.find((r) => r.id === "gf-kitchen")!;
    expect(wallOnSide(kitchen, floor.walls, "east")?.kind).toBe("exterior");
    expect(wallOnSide(kitchen, floor.walls, "north")?.kind).toBe("interior");
  });
});

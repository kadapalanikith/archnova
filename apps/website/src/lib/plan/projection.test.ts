import { describe, expect, it } from "vitest";
import { sampleDesign } from "@/content/sample-design";
import { buildScene, projector } from "./projection";

describe("projection", () => {
  it("is a plan when looking straight down", () => {
    const p = projector({ yaw: 0, pitch: 0 });
    expect(p.project({ x: 1000, y: 2000, z: 3000 })).toEqual({ x: 1000, y: -2000 });
  });

  it("puts higher points higher on screen when tilted", () => {
    const p = projector({ yaw: -45, pitch: 55 });
    expect(p.project({ x: 0, y: 0, z: 3000 }).y).toBeLessThan(p.project({ x: 0, y: 0, z: 0 }).y);
  });

  it("culls faces turned away and orders layers far to near", () => {
    const layers = buildScene(sampleDesign, { yaw: -40, pitch: 55 }, { levels: [0], extrusion: 1, explode: 0 });
    expect(layers).toHaveLength(3); // slab, room floors, walls
    const walls = layers[2]!;
    expect(walls.length).toBeGreaterThan(50);
    for (let i = 1; i < walls.length; i++) expect(walls[i]!.depth).toBeGreaterThanOrEqual(walls[i - 1]!.depth);
  });

  it("shows only top faces from directly above", () => {
    const layers = buildScene(sampleDesign, { yaw: 0, pitch: 0 }, { levels: [0], extrusion: 1, explode: 0 });
    expect(layers[2]!.every((f) => f.shade === "top")).toBe(true);
  });
});

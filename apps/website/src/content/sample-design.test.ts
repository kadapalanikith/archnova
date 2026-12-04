import { describe, expect, it } from "vitest";
import Ajv2020 from "ajv/dist/2020.js";
import schema from "@archnova/design-schema/schema.json";
import { fullFloor } from "@/lib/plan/floors";
import { sampleDesign } from "./sample-design";

describe("sample design", () => {
  it("is a valid canonical design document (shape)", () => {
    const validate = new Ajv2020({ allErrors: true, strict: false }).compile(schema);
    expect(validate(sampleDesign), JSON.stringify(validate.errors, null, 2)).toBe(true);
  });

  it("uses unique ids and openings that fit their walls", () => {
    const ids = new Set<string>();
    for (const floor of sampleDesign.building.floors.map(fullFloor)) {
      for (const item of [floor, ...floor.rooms, ...floor.walls, ...(floor.openings ?? [])]) {
        expect(ids.has(item.id), item.id).toBe(false);
        ids.add(item.id);
      }
      for (const o of floor.openings ?? []) {
        const w = floor.walls.find((wall) => wall.id === o.wallId);
        expect(w, o.id).toBeDefined();
        const len = Math.hypot(w!.end.x - w!.start.x, w!.end.y - w!.start.y);
        expect(o.offsetMm + o.widthMm, o.id).toBeLessThanOrEqual(len);
      }
    }
  });

  it("tiles each floor's rooms without overlap", () => {
    for (const floor of sampleDesign.building.floors.map(fullFloor)) {
      const rects = floor.rooms.map((r) => ({
        id: r.id,
        x0: Math.min(...r.boundary.map((p) => p.x)),
        x1: Math.max(...r.boundary.map((p) => p.x)),
        y0: Math.min(...r.boundary.map((p) => p.y)),
        y1: Math.max(...r.boundary.map((p) => p.y)),
      }));
      for (const a of rects)
        for (const b of rects) {
          if (a.id >= b.id) continue;
          const overlap = Math.min(a.x1, b.x1) > Math.max(a.x0, b.x0) && Math.min(a.y1, b.y1) > Math.max(a.y0, b.y0);
          expect(overlap, `${a.id} overlaps ${b.id}`).toBe(false);
        }
    }
  });
});

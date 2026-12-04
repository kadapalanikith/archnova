import type { DesignDocument } from "@archnova/design-schema";
import type { FloorOut, SiteOut } from "@archnova/shared-types";

import fixture from "../../../../../packages/design-schema/fixtures/two-storey-rectangular.v1.json";
import { buildSnapshot, describeDocument } from "./snapshot";

const reference = fixture as unknown as DesignDocument;
const site: SiteOut = {
  site: { boundary: [{ x: 0, y: 0 }, { x: 12000, y: 0 }, { x: 12000, y: 20000 }, { x: 0, y: 20000 }], northAngleDeg: 90, roads: [], setbacks: { defaultMm: 0, perEdge: [] } },
  constraints: { source: "user", maxFloors: 3 },
  updatedAt: "2026-12-05T00:00:00Z",
};
const floor = (level: number, name = `L${level}`): FloorOut => ({ id: `f${level}`, level, name, heightMm: 3000 });

describe("buildSnapshot", () => {
  it("needs a plot and floors", () => {
    expect(buildSnapshot({ projectName: "P", units: "metric", site: null, floors: [floor(0)], current: null })).toEqual({ ok: false, reason: "no_site" });
    expect(buildSnapshot({ projectName: "P", units: "metric", site, floors: [], current: null })).toEqual({ ok: false, reason: "no_floors" });
  });

  it("creates an empty design from the plot and programme, inventing no geometry", () => {
    const result = buildSnapshot({ projectName: "Lake house", units: "imperial", site, floors: [floor(1, "First"), floor(0, "Ground")], current: null });
    expect(result.ok).toBe(true);
    if (!result.ok) return;
    const doc = result.document;
    expect(doc.schemaVersion).toBe("1.0.0");
    expect(doc.metadata).toEqual({ name: "Lake house", displayUnits: "imperial", provenance: "manual" });
    expect(doc.site).toEqual(site.site);
    expect(doc.constraints).toEqual(site.constraints);
    expect(doc.building.floors.map((f) => [f.level, f.name, f.id])).toEqual([
      [0, "Ground", "floor-0"],
      [1, "First", "floor-1"],
    ]);
    expect(describeDocument(doc)).toEqual({ floors: 2, rooms: 0, walls: 0 });
  });

  it("keeps everything in the current design and replaces only the site", () => {
    const before = describeDocument(reference);
    const levels = reference.building.floors.map((f) => floor(f.level, `Renamed ${f.level}`));
    const result = buildSnapshot({ projectName: "Ref", units: "metric", site, floors: levels, current: reference });
    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(describeDocument(result.document)).toEqual(before);
    expect(result.document.site).toEqual(site.site);
    expect(result.document.building.floors[0]!.rooms).toEqual(reference.building.floors[0]!.rooms);
    expect(result.document.building.floors[0]!.name).toBe(`Renamed ${reference.building.floors[0]!.level}`);
    expect(result.document.building.roof).toEqual(reference.building.roof);
  });

  it("adds new levels with ids that do not clash", () => {
    const current: DesignDocument = { ...reference, building: { ...reference.building, floors: [{ ...reference.building.floors[0]!, id: "floor-1" }] } };
    const result = buildSnapshot({ projectName: "Ref", units: "metric", site, floors: [floor(0), floor(1)], current });
    expect(result.ok && result.document.building.floors.map((f) => f.id)).toEqual(["floor-1", "floor-1-2"]);
  });

  it("refuses to drop a level that has content", () => {
    const result = buildSnapshot({ projectName: "Ref", units: "metric", site, floors: [floor(0)], current: reference });
    const upper = reference.building.floors.filter((f) => f.level !== 0).map((f) => f.level);
    expect(result).toEqual({ ok: false, reason: "would_remove_content", levels: upper });
  });
});

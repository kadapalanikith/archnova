import type { SiteOut } from "@archnova/shared-types";

import { convertPlotForm, edgeLabels, emptyPlotForm, fromSiteOut, polygonOf, toSiteIn, withEdgeCount, type PlotForm } from "./plot";

const rect = (patch: Partial<PlotForm> = {}): PlotForm => withEdgeCount({ ...emptyPlotForm(), width: "9", depth: "15", roadWidth: "9", setbacks: ["3", "1", "1.5", "1"], ...patch });

const out = (siteIn: ReturnType<typeof toSiteIn>): SiteOut => {
  if (!siteIn.ok) throw new Error(JSON.stringify(siteIn.errors));
  return { ...siteIn.value, constraints: siteIn.value.constraints ?? { source: "user" }, updatedAt: "2026-12-05T00:00:00Z" };
};

describe("plot form → SiteIn", () => {
  it("builds a counter-clockwise rectangle with the front as edge 0", () => {
    const result = toSiteIn(rect(), "metric");
    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.value.site.boundary).toEqual([
      { x: 0, y: 0 },
      { x: 9000, y: 0 },
      { x: 9000, y: 15000 },
      { x: 0, y: 15000 },
    ]);
    expect(result.value.site.roads).toEqual([{ edgeIndex: 0, widthMm: 9000 }]);
    expect(result.value.site.setbacks).toEqual({
      defaultMm: 0,
      perEdge: [
        { edgeIndex: 0, distanceMm: 3000 },
        { edgeIndex: 1, distanceMm: 1000 },
        { edgeIndex: 2, distanceMm: 1500 },
        { edgeIndex: 3, distanceMm: 1000 },
      ],
    });
    expect(result.value.constraints).toEqual({ source: "user" });
  });

  it("reports missing and invalid fields by key", () => {
    const result = toSiteIn(rect({ width: "", depth: "abc", roadWidth: "", northAngle: "400" }), "metric");
    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.errors).toMatchObject({ width: "Required.", depth: expect.any(String), roadWidth: "Required.", northAngle: expect.any(String) });
  });

  it("needs a road width only when a side is a road", () => {
    expect(toSiteIn(rect({ roads: [false, false, false, false], roadWidth: "" }), "metric").ok).toBe(true);
  });

  it("rejects setbacks that use the whole plot", () => {
    const result = toSiteIn(rect({ setbacks: ["8", "5", "8", "5"] }), "metric");
    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.errors["setbacks.2"]).toMatch(/depth/);
    expect(result.errors["setbacks.3"]).toMatch(/width/);
  });

  it("reads optional local limits", () => {
    const result = toSiteIn(rect({ limits: { maxFloors: "3", maxHeight: "12", coveragePercent: "60", floorAreaRatio: "1.75" } }), "metric");
    expect(result.ok && result.value.constraints).toEqual({ source: "user", maxFloors: 3, maxHeightMm: 12000, maxGroundCoverageRatio: 0.6, maxFloorAreaRatio: 1.75 });
    const bad = toSiteIn(rect({ limits: { maxFloors: "11", maxHeight: "", coveragePercent: "120", floorAreaRatio: "0" } }), "metric");
    expect(bad.ok).toBe(false);
    if (bad.ok) return;
    expect(Object.keys(bad.errors).sort()).toEqual(["limits.coveragePercent", "limits.floorAreaRatio", "limits.maxFloors"]);
  });

  it("builds a tapered plot", () => {
    const form = withEdgeCount({ ...rect(), shape: "trapezoid", rearWidth: "7", rearOffset: "1" });
    const result = toSiteIn(form, "metric");
    expect(result.ok && result.value.site.boundary).toEqual([
      { x: 0, y: 0 },
      { x: 9000, y: 0 },
      { x: 8000, y: 15000 },
      { x: 1000, y: 15000 },
    ]);
  });

  it("orients clockwise custom corners and keeps each side's road and setback", () => {
    // Clockwise: A(0,0) → B(0,10) → C(8,10) → D(8,0). Side A–B (edge 0) is the road.
    const form = withEdgeCount({
      ...emptyPlotForm(),
      shape: "custom",
      corners: [
        { x: "0", y: "0" },
        { x: "0", y: "10" },
        { x: "8", y: "10" },
        { x: "8", y: "0" },
      ],
      roads: [true, false, false, false],
      roadWidth: "6",
      setbacks: ["2", "", "", ""],
    });
    const result = toSiteIn(form, "metric");
    expect(result.ok).toBe(true);
    if (!result.ok) return;
    const b = result.value.site.boundary;
    expect(b).toEqual([
      { x: 0, y: 0 },
      { x: 8000, y: 0 },
      { x: 8000, y: 10000 },
      { x: 0, y: 10000 },
    ]);
    // The road is still the side between (0,0) and (0,10000): edge 3 now.
    const edge = result.value.site.roads![0]!.edgeIndex;
    expect([b[edge], b[(edge + 1) % 4]]).toEqual(expect.arrayContaining([{ x: 0, y: 0 }, { x: 0, y: 10000 }]));
    expect(result.value.site.setbacks!.perEdge).toEqual([{ edgeIndex: edge, distanceMm: 2000 }]);
  });

  it("rejects self-intersecting and degenerate custom plots", () => {
    const bow = withEdgeCount({ ...emptyPlotForm(), shape: "custom", corners: [{ x: "0", y: "0" }, { x: "10", y: "10" }, { x: "10", y: "0" }, { x: "0", y: "10" }] });
    expect(polygonOf(bow, "metric")).toEqual({ ok: false, errors: { shape: expect.stringMatching(/cross/) } });
    const line = withEdgeCount({ ...emptyPlotForm(), shape: "custom", corners: [{ x: "0", y: "0" }, { x: "5", y: "0" }, { x: "10", y: "0" }] });
    expect(polygonOf(line, "metric").ok).toBe(false);
  });

  it("labels sides", () => {
    expect(edgeLabels(rect())).toEqual(["Front", "Right side", "Rear", "Left side"]);
    expect(edgeLabels({ shape: "custom", corners: [{ x: "", y: "" }, { x: "", y: "" }, { x: "", y: "" }] })).toEqual(["Side A–B", "Side B–C", "Side C–A"]);
  });
});

describe("SiteOut → plot form", () => {
  it("round-trips a rectangle", () => {
    const form = rect({ northAngle: "90", limits: { maxFloors: "2", maxHeight: "", coveragePercent: "55.5", floorAreaRatio: "" } });
    const back = fromSiteOut(out(toSiteIn(form, "metric")), "metric");
    expect(back).toMatchObject({ shape: "rectangle", width: "9", depth: "15", northAngle: "90", roads: [true, false, false, false], roadWidth: "9", setbacks: ["3", "1", "1.5", "1"] });
    expect(back.limits).toEqual({ maxFloors: "2", maxHeight: "", coveragePercent: "55.5", floorAreaRatio: "" });
  });

  it("recognises tapered and custom shapes", () => {
    const tapered = fromSiteOut(out(toSiteIn(withEdgeCount({ ...rect(), shape: "trapezoid", rearWidth: "7", rearOffset: "-1" }), "metric")), "metric");
    expect(tapered).toMatchObject({ shape: "trapezoid", rearWidth: "7", rearOffset: "-1" });
    const l = fromSiteOut(
      { site: { boundary: [{ x: 0, y: 0 }, { x: 10000, y: 0 }, { x: 10000, y: 5000 }, { x: 5000, y: 5000 }, { x: 5000, y: 10000 }, { x: 0, y: 10000 }], northAngleDeg: 0 }, constraints: { source: "user" }, updatedAt: "" },
      "metric",
    );
    expect(l.shape).toBe("custom");
    expect(l.corners).toHaveLength(6);
    expect(l.roads).toHaveLength(6);
  });

  it("applies the default setback to every side", () => {
    const form = fromSiteOut({ site: { boundary: [{ x: 0, y: 0 }, { x: 5000, y: 0 }, { x: 0, y: 5000 }], northAngleDeg: 0, setbacks: { defaultMm: 1000, perEdge: [{ edgeIndex: 1, distanceMm: 2000 }] } }, constraints: { source: "user" }, updatedAt: "" }, "metric");
    expect(form.setbacks).toEqual(["1", "2", "1"]);
  });

  it("converts the form between units", () => {
    const feet = convertPlotForm(rect(), "metric", "imperial");
    expect(feet.width).toBe("29.53");
    expect(convertPlotForm(feet, "imperial", "metric").width).toBe("9.001");
  });
});

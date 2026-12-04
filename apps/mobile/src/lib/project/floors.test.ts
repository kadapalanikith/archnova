import { floorName, fromFloorsOut, levelsOf, toFloorsIn } from "./floors";

describe("floor programme", () => {
  it("lists levels from the lowest basement up", () => {
    expect(levelsOf({ above: 3, basements: 1 })).toEqual([-1, 0, 1, 2]);
  });

  it("names floors", () => {
    expect([floorName(-2), floorName(-1), floorName(0), floorName(2)]).toEqual(["Basement 2", "Basement", "Ground floor", "Second floor"]);
  });

  it("builds FloorsIn, keeping names of existing floors and defaulting heights", () => {
    const result = toFloorsIn({ above: 2, basements: 0, heights: { 0: "3.2" } }, "metric", [{ id: "x", level: 0, name: "Stilt", heightMm: 3200 }]);
    expect(result).toEqual({
      ok: true,
      value: {
        floors: [
          { level: 0, name: "Stilt", heightMm: 3200 },
          { level: 1, name: "First floor", heightMm: 3000 },
        ],
      },
    });
  });

  it("rejects bad heights and counts", () => {
    const result = toFloorsIn({ above: 0, basements: 4, heights: { 0: "11" } }, "metric");
    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(Object.keys(result.errors).sort()).toEqual(["above", "basements"].sort());
    const tall = toFloorsIn({ above: 1, basements: 0, heights: { 0: "11" } }, "metric");
    expect(!tall.ok && tall.errors["heights.0"]).toBeTruthy();
  });

  it("reads a stored programme", () => {
    expect(fromFloorsOut([{ id: "a", level: -1, name: "B", heightMm: 2700 }, { id: "b", level: 0, name: "G", heightMm: 3000 }, { id: "c", level: 1, name: "F", heightMm: 3000 }], "metric")).toEqual({
      above: 2,
      basements: 1,
      heights: { "-1": "2.7", 0: "3", 1: "3" },
    });
  });
});

import { DEFAULT_REQUIREMENTS, summarise, validateRequirements } from "./requirements";

describe("requirements", () => {
  it("accepts the defaults", () => {
    expect(validateRequirements(DEFAULT_REQUIREMENTS)).toEqual({});
  });

  it("mirrors the API's consistency rules", () => {
    expect(validateRequirements({ ...DEFAULT_REQUIREMENTS, bathrooms: 1, attachedBathrooms: 2 }).attachedBathrooms).toMatch(/bathrooms/);
    expect(validateRequirements({ ...DEFAULT_REQUIREMENTS, bedrooms: 0, bathrooms: 2, attachedBathrooms: 1 }).attachedBathrooms).toMatch(/bedrooms/);
    const errors = validateRequirements({ ...DEFAULT_REQUIREMENTS, customRooms: [{ name: "  ", count: 1 }, { name: "Gym", count: 1, approxAreaSqm: 600 }], notes: "x".repeat(4001) });
    expect(Object.keys(errors).sort()).toEqual(["customRooms.0.name", "customRooms.1.approxAreaSqm", "notes"]);
  });

  it("summarises the brief", () => {
    expect(summarise({ ...DEFAULT_REQUIREMENTS, bedrooms: 3, additionalRooms: [{ type: "pooja", count: 1 }], customRooms: [{ name: "Gym", count: 2 }] })).toBe("3 bed · 2 bath · 1 car · 3 other rooms");
  });
});

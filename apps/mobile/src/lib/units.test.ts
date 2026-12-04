import { formatArea, formatLength, parseLength, toDisplay } from "./units";

describe("units", () => {
  it("parses metres and feet to millimetres", () => {
    expect(parseLength("9.5", "metric")).toBe(9500);
    expect(parseLength("30", "imperial")).toBe(9144);
    expect(parseLength(" 12,25 ", "metric")).toBe(12250);
    expect(parseLength(".5", "metric")).toBe(500);
  });

  it("rejects text that is not a non-negative number", () => {
    for (const bad of ["", "abc", "-1", "1e3", "1.2.3", "5m"]) expect(parseLength(bad, "metric")).toBeNull();
  });

  it("round-trips display values", () => {
    expect(toDisplay(9144, "imperial")).toBe("30");
    expect(toDisplay(12345.6, "metric")).toBe("12.346");
    expect(formatLength(3000, "metric")).toBe("3 m");
  });

  it("formats areas", () => {
    expect(formatArea(9000 * 15000, "metric")).toBe("135 m²");
    expect(formatArea(9144 * 12192, "imperial")).toBe("1,200 sq ft");
  });
});

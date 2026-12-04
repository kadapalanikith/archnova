/**
 * Lengths are millimetres everywhere in the API and design schema. The UI
 * shows metres or feet; these helpers convert at the edge.
 */
export type Units = "metric" | "imperial";

const MM_PER_FOOT = 304.8;

export const unitLabel = (units: Units) => (units === "metric" ? "m" : "ft");
export const areaLabel = (units: Units) => (units === "metric" ? "m²" : "sq ft");

/** Display value for a length in mm (no unit), trimmed of trailing zeros. */
export function toDisplay(mm: number, units: Units): string {
  const value = units === "metric" ? mm / 1000 : mm / MM_PER_FOOT;
  return String(Number(value.toFixed(units === "metric" ? 3 : 2)));
}

/**
 * Parses a user-typed length in display units to mm, or null if it is not a
 * finite non-negative number. Commas are accepted as decimal separators.
 */
export function parseLength(text: string, units: Units): number | null {
  const normalised = text.trim().replace(",", ".");
  if (!/^\d+(\.\d+)?$|^\.\d+$/.test(normalised)) return null;
  const value = Number(normalised);
  if (!Number.isFinite(value)) return null;
  const mm = units === "metric" ? value * 1000 : value * MM_PER_FOOT;
  return Math.round(mm * 10) / 10;
}

export function formatLength(mm: number, units: Units): string {
  return `${toDisplay(mm, units)} ${unitLabel(units)}`;
}

export function formatArea(mm2: number, units: Units): string {
  const value = units === "metric" ? mm2 / 1e6 : mm2 / (MM_PER_FOOT * MM_PER_FOOT);
  return `${value.toLocaleString("en", { maximumFractionDigits: units === "metric" ? 1 : 0 })} ${areaLabel(units)}`;
}

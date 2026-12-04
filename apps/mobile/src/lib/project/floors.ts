/**
 * The floor programme form: how many floors above ground and below, and the
 * height of each. Converts to the API's `FloorsIn` (levels −3..10, consecutive,
 * including the ground floor 0).
 */
import type { FloorIn, FloorOut } from "@archnova/shared-types";

import { parseLength, toDisplay, type Units } from "../units";

export const MAX_ABOVE = 11; // ground + 10 upper floors (levels 0..10)
export const MAX_BASEMENTS = 3; // levels −1..−3
export const DEFAULT_HEIGHT_MM = 3000;

export type FloorsForm = {
  above: number;
  basements: number;
  /** Height text by level, in display units. */
  heights: Record<number, string>;
};

const ORDINALS = ["Ground", "First", "Second", "Third", "Fourth", "Fifth", "Sixth", "Seventh", "Eighth", "Ninth", "Tenth"];

export function floorName(level: number): string {
  if (level < 0) return level === -1 ? "Basement" : `Basement ${-level}`;
  return `${ORDINALS[level] ?? `Level ${level}`} floor`;
}

export function levelsOf(form: Pick<FloorsForm, "above" | "basements">): number[] {
  const levels: number[] = [];
  for (let l = 0 - form.basements; l < form.above; l++) levels.push(l);
  return levels;
}

export function defaultFloorsForm(units: Units): FloorsForm {
  return { above: 1, basements: 0, heights: { 0: toDisplay(DEFAULT_HEIGHT_MM, units) } };
}

export function fromFloorsOut(floors: FloorOut[], units: Units): FloorsForm {
  if (floors.length === 0) return defaultFloorsForm(units);
  const levels = floors.map((f) => f.level);
  const heights: Record<number, string> = {};
  for (const f of floors) heights[f.level] = toDisplay(f.heightMm, units);
  return { above: Math.max(...levels) + 1, basements: 0 - Math.min(0, ...levels), heights };
}

export function toFloorsIn(
  form: FloorsForm,
  units: Units,
  existing: FloorOut[] = [],
): { ok: true; value: { floors: FloorIn[] } } | { ok: false; errors: Record<string, string> } {
  const errors: Record<string, string> = {};
  if (form.above < 1 || form.above > MAX_ABOVE) errors.above = `Between 1 and ${MAX_ABOVE}.`;
  if (form.basements < 0 || form.basements > MAX_BASEMENTS) errors.basements = `Between 0 and ${MAX_BASEMENTS}.`;
  const names = new Map(existing.map((f) => [f.level, f.name]));
  const floors: FloorIn[] = [];
  for (const level of levelsOf(form)) {
    const text = form.heights[level] ?? toDisplay(DEFAULT_HEIGHT_MM, units);
    const mm = parseLength(text, units);
    if (mm === null || mm <= 0 || mm > 10_000) {
      errors[`heights.${level}`] = "Floor height must be above 0 and at most 10 m (32.8 ft).";
      continue;
    }
    floors.push({ level, name: names.get(level) ?? floorName(level), heightMm: mm });
  }
  if (Object.keys(errors).length > 0) return { ok: false, errors };
  return { ok: true, value: { floors } };
}

export function convertFloorsForm(form: FloorsForm, from: Units, to: Units): FloorsForm {
  if (from === to) return form;
  const heights: Record<number, string> = {};
  for (const [level, text] of Object.entries(form.heights)) {
    const mm = parseLength(text, from);
    heights[Number(level)] = mm === null ? text : toDisplay(mm, to);
  }
  return { ...form, heights };
}

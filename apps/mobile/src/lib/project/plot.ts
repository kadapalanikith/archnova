/**
 * The plot form: what the user types (strings, in display units) and its
 * conversion to and from the API's `SiteIn` (canonical design-schema `Site`
 * and `DesignConstraints`, in millimetres).
 *
 * Rectangles and trapezoids are drawn front-first, so edge 0 is the front
 * (facing plan −y), then right, rear and left. Custom plots are corner lists.
 */
import type { DesignConstraints, Point, SiteIn, SiteOut } from "@archnova/shared-types";

import { isSimplePolygon, signedArea } from "./geometry";
import { parseLength, toDisplay, type Units } from "../units";

export type PlotShape = "rectangle" | "trapezoid" | "custom";

export type Corner = { x: string; y: string };

export type PlotForm = {
  shape: PlotShape;
  width: string;
  depth: string;
  rearWidth: string;
  rearOffset: string;
  corners: Corner[];
  /** Clockwise degrees from the top of the drawing to true north. */
  northAngle: string;
  /** Per edge, in the order shown to the user. */
  roads: boolean[];
  roadWidth: string;
  setbacks: string[];
  limits: { maxFloors: string; maxHeight: string; coveragePercent: string; floorAreaRatio: string };
};

export type FieldErrors = Record<string, string>;
export type Result<T> = { ok: true; value: T } | { ok: false; errors: FieldErrors };

/** Longest length the schema accepts (1 km). */
const MAX_MM = 1_000_000;

export const SHAPES: { value: PlotShape; label: string; hint: string }[] = [
  { value: "rectangle", label: "Rectangle", hint: "Width and depth" },
  { value: "trapezoid", label: "Tapered", hint: "Front and rear widths differ" },
  { value: "custom", label: "Custom", hint: "Corner by corner" },
];

export function edgeCount(form: Pick<PlotForm, "shape" | "corners">): number {
  return form.shape === "custom" ? form.corners.length : 4;
}

const letter = (i: number) => String.fromCharCode(65 + (i % 26)) + (i >= 26 ? String(Math.floor(i / 26)) : "");

export function edgeLabels(form: Pick<PlotForm, "shape" | "corners">): string[] {
  if (form.shape !== "custom") return ["Front", "Right side", "Rear", "Left side"];
  const n = form.corners.length;
  return Array.from({ length: n }, (_, i) => `Side ${letter(i)}–${letter((i + 1) % n)}`);
}

export const cornerLabel = letter;

/** Resizes the per-edge arrays when the number of edges changes. */
export function withEdgeCount(form: PlotForm): PlotForm {
  const n = edgeCount(form);
  const fit = <T,>(list: T[], fill: T) => (list.length === n ? list : Array.from({ length: n }, (_, i) => list[i] ?? fill));
  return { ...form, roads: fit(form.roads, false), setbacks: fit(form.setbacks, "") };
}

export function emptyPlotForm(): PlotForm {
  return {
    shape: "rectangle",
    width: "",
    depth: "",
    rearWidth: "",
    rearOffset: "0",
    corners: [
      { x: "0", y: "0" },
      { x: "", y: "0" },
      { x: "", y: "" },
      { x: "0", y: "" },
    ],
    northAngle: "0",
    roads: [true, false, false, false],
    roadWidth: "",
    setbacks: ["", "", "", ""],
    limits: { maxFloors: "", maxHeight: "", coveragePercent: "", floorAreaRatio: "" },
  };
}

// --- polygon --------------------------------------------------------------------

type Lengths = { errors: FieldErrors; read: (key: string, text: string, opts?: { allowZero?: boolean }) => number | null };

function lengthReader(units: Units): Lengths {
  const errors: FieldErrors = {};
  const read = (key: string, text: string, opts: { allowZero?: boolean } = {}) => {
    if (text.trim() === "") {
      errors[key] = "Required.";
      return null;
    }
    const mm = parseLength(text, units);
    if (mm === null) {
      errors[key] = "Enter a number, for example 9.5.";
      return null;
    }
    if (mm === 0 && !opts.allowZero) {
      errors[key] = "Must be more than zero.";
      return null;
    }
    if (mm > MAX_MM) {
      errors[key] = "Must be at most 1 km.";
      return null;
    }
    return mm;
  };
  return { errors, read };
}

/**
 * The boundary as entered (user's corner order), in mm, or errors. Custom
 * corners may be in either winding; `toSiteIn` orients them.
 */
export function polygonOf(form: PlotForm, units: Units): Result<Point[]> {
  const { errors, read } = lengthReader(units);
  let points: Point[] = [];
  if (form.shape === "rectangle") {
    const w = read("width", form.width);
    const d = read("depth", form.depth);
    if (w !== null && d !== null) points = [{ x: 0, y: 0 }, { x: w, y: 0 }, { x: w, y: d }, { x: 0, y: d }];
  } else if (form.shape === "trapezoid") {
    const w = read("width", form.width);
    const d = read("depth", form.depth);
    const r = read("rearWidth", form.rearWidth);
    const o = signedLength(form.rearOffset, units);
    if (o === null) errors.rearOffset = "Enter a number (negative shifts the rear left).";
    if (w !== null && d !== null && r !== null && o !== null) {
      points = [{ x: 0, y: 0 }, { x: w, y: 0 }, { x: o + r, y: d }, { x: o, y: d }];
    }
  } else {
    if (form.corners.length < 3) errors.corners = "A plot needs at least three corners.";
    form.corners.forEach((c, i) => {
      const x = signedLength(c.x, units);
      const y = signedLength(c.y, units);
      if (x === null) errors[`corners.${i}.x`] = "Enter a number.";
      if (y === null) errors[`corners.${i}.y`] = "Enter a number.";
      if (x !== null && y !== null) points.push({ x, y });
    });
  }
  if (Object.keys(errors).length > 0) return { ok: false, errors };
  if (!isSimplePolygon(points)) {
    return { ok: false, errors: { shape: "The sides cross each other or two corners coincide. Check the corner order." } };
  }
  if (Math.abs(signedArea(points)) < 1) return { ok: false, errors: { shape: "The plot has no area." } };
  return { ok: true, value: points };
}

function signedLength(text: string, units: Units): number | null {
  const t = text.trim();
  if (t === "") return null;
  const negative = t.startsWith("-");
  const mm = parseLength(negative ? t.slice(1) : t, units);
  if (mm === null || mm > MAX_MM) return null;
  return negative ? -mm : mm;
}

// --- form → API ------------------------------------------------------------------

export function toSiteIn(form: PlotForm, units: Units): Result<SiteIn> {
  const polygon = polygonOf(form, units);
  const { errors, read } = lengthReader(units);
  if (!polygon.ok) Object.assign(errors, polygon.errors);

  const n = edgeCount(form);
  const setbacks = form.setbacks.slice(0, n).map((text, i) => (text.trim() === "" ? 0 : read(`setbacks.${i}`, text, { allowZero: true })));
  const anyRoad = form.roads.slice(0, n).some(Boolean);
  const roadWidth = anyRoad ? read("roadWidth", form.roadWidth) : null;

  const angle = Number(form.northAngle.trim().replace(",", "."));
  if (form.northAngle.trim() === "" || !Number.isFinite(angle) || angle < 0 || angle >= 360) {
    errors.northAngle = "Enter an angle from 0 up to (not including) 360.";
  }

  const constraints = readLimits(form.limits, units, errors);

  if (form.shape === "rectangle" && polygon.ok) {
    const [front, right, rear, left] = setbacks;
    const w = polygon.value[1]!.x;
    const d = polygon.value[2]!.y;
    if (front != null && rear != null && front + rear >= d) errors["setbacks.2"] = "Front and rear setbacks use the whole depth.";
    if (left != null && right != null && left + right >= w) errors["setbacks.3"] = "Side setbacks use the whole width.";
  }

  if (Object.keys(errors).length > 0 || !polygon.ok) return { ok: false, errors };

  // The schema wants counter-clockwise corners. If the user listed them
  // clockwise, reverse the list and map their edge numbers onto the new order.
  let boundary = polygon.value;
  let toServerEdge = (userEdge: number) => userEdge;
  if (signedArea(boundary) < 0) {
    boundary = [boundary[0]!, ...boundary.slice(1).reverse()];
    toServerEdge = (userEdge) => (n - 1 - userEdge + n) % n;
  }

  const roads = form.roads
    .slice(0, n)
    .map((isRoad, i) => (isRoad ? { edgeIndex: toServerEdge(i), widthMm: roadWidth! } : null))
    .filter((r): r is { edgeIndex: number; widthMm: number } => r !== null)
    .sort((a, b) => a.edgeIndex - b.edgeIndex);
  const perEdge = setbacks
    .map((mm, i) => ({ edgeIndex: toServerEdge(i), distanceMm: mm ?? 0 }))
    .filter((s) => s.distanceMm > 0)
    .sort((a, b) => a.edgeIndex - b.edgeIndex);

  return {
    ok: true,
    value: {
      site: { boundary, northAngleDeg: angle, roads, setbacks: { defaultMm: 0, perEdge } },
      constraints,
    },
  };
}

function readLimits(limits: PlotForm["limits"], units: Units, errors: FieldErrors): DesignConstraints {
  const out: DesignConstraints = { source: "user" };
  const text = (s: string) => s.trim().replace(",", ".");
  if (text(limits.maxFloors)) {
    const v = Number(text(limits.maxFloors));
    if (!Number.isInteger(v) || v < 1 || v > 10) errors["limits.maxFloors"] = "A whole number from 1 to 10.";
    else out.maxFloors = v;
  }
  if (text(limits.maxHeight)) {
    const mm = parseLength(limits.maxHeight, units);
    if (mm === null || mm <= 0 || mm > MAX_MM) errors["limits.maxHeight"] = "Enter a height greater than zero.";
    else out.maxHeightMm = mm;
  }
  if (text(limits.coveragePercent)) {
    const v = Number(text(limits.coveragePercent));
    if (!Number.isFinite(v) || v <= 0 || v > 100) errors["limits.coveragePercent"] = "A percentage above 0 and at most 100.";
    else out.maxGroundCoverageRatio = Math.round(v * 100) / 10000;
  }
  if (text(limits.floorAreaRatio)) {
    const v = Number(text(limits.floorAreaRatio));
    if (!Number.isFinite(v) || v <= 0 || v > 20) errors["limits.floorAreaRatio"] = "A number above 0 and at most 20.";
    else out.maxFloorAreaRatio = v;
  }
  return out;
}

// --- API → form ------------------------------------------------------------------

const near = (a: number, b: number) => Math.abs(a - b) < 0.5;

export function fromSiteOut(stored: SiteOut, units: Units): PlotForm {
  const { site, constraints } = stored;
  const b = site.boundary;
  const show = (mm: number) => toDisplay(mm, units);
  const showSigned = (mm: number) => (mm < 0 ? `-${toDisplay(-mm, units)}` : toDisplay(mm, units));

  let shape: PlotShape = "custom";
  const form = emptyPlotForm();
  const [p0, p1, p2, p3] = b;
  if (b.length === 4 && p0 && p1 && p2 && p3 && near(p0.x, 0) && near(p0.y, 0) && near(p1.y, 0) && near(p2.y, p3.y)) {
    const rectangle = near(p2.x, p1.x) && near(p3.x, 0);
    shape = rectangle ? "rectangle" : "trapezoid";
    form.width = show(p1.x);
    form.depth = show(p2.y);
    form.rearWidth = show(p2.x - p3.x);
    form.rearOffset = showSigned(p3.x);
  }
  form.shape = shape;
  form.corners = b.map((p) => ({ x: showSigned(p.x), y: showSigned(p.y) }));

  const n = b.length;
  const defaultMm = site.setbacks?.defaultMm ?? 0;
  const per = new Map((site.setbacks?.perEdge ?? []).map((s) => [s.edgeIndex, s.distanceMm]));
  form.setbacks = Array.from({ length: n }, (_, i) => {
    const mm = per.get(i) ?? defaultMm;
    return mm > 0 ? show(mm) : "";
  });
  const roads = site.roads ?? [];
  form.roads = Array.from({ length: n }, (_, i) => roads.some((r) => r.edgeIndex === i));
  form.roadWidth = roads[0] ? show(roads[0].widthMm) : "";
  form.northAngle = String(site.northAngleDeg ?? 0);
  form.limits = {
    maxFloors: constraints?.maxFloors != null ? String(constraints.maxFloors) : "",
    maxHeight: constraints?.maxHeightMm != null ? show(constraints.maxHeightMm) : "",
    coveragePercent: constraints?.maxGroundCoverageRatio != null ? String(Math.round(constraints.maxGroundCoverageRatio * 10000) / 100) : "",
    floorAreaRatio: constraints?.maxFloorAreaRatio != null ? String(constraints.maxFloorAreaRatio) : "",
  };
  return form;
}

/** Re-expresses every length in the form in other units (angles untouched). */
export function convertPlotForm(form: PlotForm, from: Units, to: Units): PlotForm {
  if (from === to) return form;
  const c = (text: string) => {
    const t = text.trim();
    if (t === "") return text;
    const negative = t.startsWith("-");
    const mm = parseLength(negative ? t.slice(1) : t, from);
    if (mm === null) return text;
    return (negative ? "-" : "") + toDisplay(mm, to);
  };
  return {
    ...form,
    width: c(form.width),
    depth: c(form.depth),
    rearWidth: c(form.rearWidth),
    rearOffset: c(form.rearOffset),
    corners: form.corners.map((p) => ({ x: c(p.x), y: c(p.y) })),
    roadWidth: c(form.roadWidth),
    setbacks: form.setbacks.map(c),
    limits: { ...form.limits, maxHeight: c(form.limits.maxHeight) },
  };
}

/**
 * Builds a design document from the project's plot and floor programme, so it
 * can be saved as a version before any layout exists. It contains no rooms,
 * walls or openings: those come from the generator (Phase 5) and the 2D editor
 * (Phase 6). Nothing here invents geometry.
 *
 * When a design already exists, its content is kept: the site and constraints
 * are replaced, floors are matched by level, new levels are added empty, and a
 * level that has content is never dropped (the caller is told instead).
 */
import type { DesignDocument } from "@archnova/design-schema";
import type { FloorOut, SiteOut } from "@archnova/shared-types";

type DocFloor = DesignDocument["building"]["floors"][number];

export type SnapshotResult =
  | { ok: true; document: DesignDocument }
  | { ok: false; reason: "no_site" | "no_floors" }
  | { ok: false; reason: "would_remove_content"; levels: number[] };

function hasContent(floor: DocFloor): boolean {
  return [floor.rooms, floor.walls, floor.openings, floor.staircases, floor.furniture].some((list) => (list?.length ?? 0) > 0);
}

function collectIds(doc: DesignDocument | null): Set<string> {
  const ids = new Set<string>();
  for (const floor of doc?.building.floors ?? []) {
    ids.add(floor.id);
    for (const list of [floor.rooms, floor.walls, floor.openings, floor.staircases, floor.furniture]) {
      for (const item of list ?? []) ids.add(item.id);
    }
  }
  return ids;
}

function uniqueId(base: string, taken: Set<string>): string {
  let id = base;
  for (let i = 2; taken.has(id); i++) id = `${base}-${i}`;
  taken.add(id);
  return id;
}

export function buildSnapshot(input: {
  projectName: string;
  units: "metric" | "imperial";
  site: SiteOut | null;
  floors: FloorOut[];
  current: DesignDocument | null;
}): SnapshotResult {
  const { site, floors, current } = input;
  if (!site) return { ok: false, reason: "no_site" };
  if (floors.length === 0) return { ok: false, reason: "no_floors" };

  const programme = new Map(floors.map((f) => [f.level, f]));
  const kept = current?.building.floors ?? [];
  const blocked = kept.filter((f) => !programme.has(f.level) && hasContent(f)).map((f) => f.level);
  if (blocked.length > 0) return { ok: false, reason: "would_remove_content", levels: blocked.sort((a, b) => a - b) };

  const taken = collectIds(current);
  const existing = new Map(kept.map((f) => [f.level, f]));
  const nextFloors: DocFloor[] = [...programme.values()]
    .sort((a, b) => a.level - b.level)
    .map((f) => {
      const old = existing.get(f.level);
      if (old) return { ...old, name: f.name, heightMm: f.heightMm };
      return { id: uniqueId(`floor-${f.level < 0 ? `b${-f.level}` : f.level}`, taken), level: f.level, name: f.name, heightMm: f.heightMm };
    });

  const document: DesignDocument = {
    ...(current ?? {}),
    schemaVersion: "1.0.0",
    metadata: {
      ...(current?.metadata ?? {}),
      name: input.projectName,
      displayUnits: input.units,
      provenance: current?.metadata.provenance ?? "manual",
    },
    site: site.site as DesignDocument["site"],
    constraints: site.constraints as DesignDocument["constraints"],
    building: { ...(current?.building ?? {}), floors: nextFloors },
  };
  return { ok: true, document };
}

/** Counts for showing what a saved version contains. */
export function describeDocument(doc: DesignDocument): { floors: number; rooms: number; walls: number } {
  const floors = doc.building.floors;
  return {
    floors: floors.length,
    rooms: floors.reduce((n, f) => n + (f.rooms?.length ?? 0), 0),
    walls: floors.reduce((n, f) => n + (f.walls?.length ?? 0), 0),
  };
}

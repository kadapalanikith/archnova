import type { DesignDocument, Floor } from "@archnova/design-schema";

/** A floor with every collection present (the schema lets them default to empty). */
export type FullFloor = Floor & Required<Pick<Floor, "rooms" | "walls" | "openings" | "staircases" | "furniture">>;

export function fullFloor(floor: Floor): FullFloor {
  return {
    ...floor,
    rooms: floor.rooms ?? [],
    walls: floor.walls ?? [],
    openings: floor.openings ?? [],
    staircases: floor.staircases ?? [],
    furniture: floor.furniture ?? [],
  };
}

/** The floor at `level`, or the lowest floor if there is none at that level. */
export function floorAt(design: DesignDocument, level = 0): FullFloor {
  const floors = design.building.floors;
  const floor = floors.find((f) => f.level === level) ?? floors[0];
  if (!floor) throw new Error("Design has no floors");
  return fullFloor(floor);
}

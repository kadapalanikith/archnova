/**
 * Illustrative sample design shown on the marketing website.
 *
 * Drawn by hand for demonstration. It was NOT produced by ArchNova's generator
 * (which is in development) and has NOT been reviewed by an architect. Every
 * place that displays it says so. It is a valid canonical design document
 * (schema 1.0.0); `sample-design.test.ts` checks it against the JSON Schema.
 *
 * Plot: 12 m × 18 m, road on the south edge, 3 m front setback and 1.5 m
 * elsewhere. Footprint 9 m × 12 m. Ground floor: living, foyer, prayer room,
 * stair, dining, kitchen, two bedrooms, bathroom. First floor: lounge, study,
 * bedroom, bathroom, utility and a rear terrace.
 */
import type {
  DesignDocument,
  Floor,
  Opening,
  Point,
  Room,
  RoomType,
  Wall,
} from "@archnova/design-schema";

const EXT = 230;
const INT = 115;

const p = (x: number, y: number): Point => ({ x, y });

function rect(x0: number, y0: number, x1: number, y1: number): Point[] {
  return [p(x0, y0), p(x1, y0), p(x1, y1), p(x0, y1)];
}

function room(id: string, name: string, type: RoomType, box: [number, number, number, number]): Room {
  return { id, name, type, boundary: rect(...box) };
}

function wall(
  id: string,
  start: [number, number],
  end: [number, number],
  kind: Wall["kind"] = "interior",
  extra: Partial<Wall> = {},
): Wall {
  return {
    id,
    start: p(...start),
    end: p(...end),
    thicknessMm: kind === "interior" ? INT : EXT,
    kind,
    loadBearing: kind === "exterior",
    ...extra,
  };
}

const door = (
  id: string,
  wallId: string,
  offsetMm: number,
  widthMm: number,
  spec: Opening["door"] = {},
): Opening => ({ id, wallId, kind: "door", offsetMm, widthMm, heightMm: 2100, sillHeightMm: 0, door: spec });

const passage = (id: string, wallId: string, offsetMm: number, widthMm: number): Opening => ({
  id,
  wallId,
  kind: "passage",
  offsetMm,
  widthMm,
  heightMm: 2100,
  sillHeightMm: 0,
});

const window_ = (
  id: string,
  wallId: string,
  offsetMm: number,
  widthMm: number,
  sillHeightMm = 900,
  heightMm = 1200,
): Opening => ({ id, wallId, kind: "window", offsetMm, widthMm, heightMm, sillHeightMm });

// Footprint corners (wall centrelines).
const W = 1500;
const E = 10500;
const S = 3000;

const ground: Floor = {
  id: "gf",
  level: 0,
  name: "Ground floor",
  heightMm: 3000,
  rooms: [
    room("gf-living", "Living", "living", [W, S, 5500, 7500]),
    room("gf-foyer", "Foyer", "foyer", [5500, S, 8000, 5000]),
    room("gf-prayer", "Prayer room", "pooja", [8000, S, E, 5000]),
    room("gf-hall", "Hall", "corridor", [5500, 5000, 6700, 11000]),
    room("gf-stair", "Stair", "staircase", [6700, 5000, E, 7500]),
    room("gf-dining", "Dining", "dining", [W, 7500, 5500, 11000]),
    room("gf-kitchen", "Kitchen", "kitchen", [6700, 7500, E, 11000]),
    room("gf-master", "Main bedroom", "master_bedroom", [W, 11000, 5500, 15000]),
    room("gf-lobby", "Lobby", "corridor", [5500, 11000, 7300, 13000]),
    room("gf-bath", "Bathroom", "bathroom", [5500, 13000, 7300, 15000]),
    room("gf-bed2", "Bedroom", "bedroom", [7300, 11000, E, 15000]),
  ],
  walls: [
    wall("gf-ws", [W, S], [E, S], "exterior"),
    wall("gf-we", [E, S], [E, 15000], "exterior"),
    wall("gf-wn", [E, 15000], [W, 15000], "exterior"),
    wall("gf-ww", [W, 15000], [W, S], "exterior"),
    wall("gf-i-x55", [5500, S], [5500, 15000]),
    wall("gf-i-y50", [5500, 5000], [E, 5000]),
    wall("gf-i-x80", [8000, S], [8000, 5000]),
    wall("gf-i-x67", [6700, 5000], [6700, 11000]),
    wall("gf-i-y75w", [W, 7500], [5500, 7500]),
    wall("gf-i-y75e", [6700, 7500], [E, 7500]),
    wall("gf-i-y110w", [W, 11000], [5500, 11000]),
    wall("gf-i-y110e", [6700, 11000], [E, 11000]),
    wall("gf-i-x73", [7300, 11000], [7300, 15000]),
    wall("gf-i-y130", [5500, 13000], [7300, 13000]),
  ],
  openings: [
    door("gf-o-main", "gf-ws", 4700, 1100, { isMainEntrance: true, hingeEnd: "start", swingSide: "left" }),
    window_("gf-o-liv-s", "gf-ws", 1000, 2400, 750, 1500),
    window_("gf-o-prayer-s", "gf-ws", 7300, 900),
    window_("gf-o-liv-w", "gf-ww", 9000, 1500, 750, 1500),
    passage("gf-o-foyer-liv", "gf-i-x55", 600, 1200),
    passage("gf-o-foyer-hall", "gf-i-y50", 100, 1000),
    door("gf-o-prayer-door", "gf-i-x80", 600, 800, { hingeEnd: "start", swingSide: "left" }),
    passage("gf-o-liv-din", "gf-i-y75w", 1000, 2000),
    passage("gf-o-stair", "gf-i-x67", 300, 1000),
    door("gf-o-kitchen", "gf-i-x67", 3000, 900, { hingeEnd: "end", swingSide: "left" }),
    passage("gf-o-din-hall", "gf-i-x55", 5000, 1200),
    window_("gf-o-kit-e", "gf-we", 5500, 1200, 1050, 1050),
    window_("gf-o-stair-e", "gf-we", 2800, 1000, 1200, 900),
    window_("gf-o-din-w", "gf-ww", 5000, 1500, 750, 1500),
    door("gf-o-master", "gf-i-x55", 8300, 900, { hingeEnd: "end", swingSide: "right" }),
    window_("gf-o-master-n", "gf-wn", 6200, 1500),
    window_("gf-o-master-w", "gf-ww", 1200, 1500),
    door("gf-o-bath", "gf-i-y130", 500, 750, { hingeEnd: "start", swingSide: "left" }),
    window_("gf-o-bath-n", "gf-wn", 4000, 600, 1500, 600),
    door("gf-o-bed2", "gf-i-x73", 400, 900, { hingeEnd: "start", swingSide: "left" }),
    window_("gf-o-bed2-n", "gf-wn", 800, 1500),
    window_("gf-o-bed2-e", "gf-we", 9500, 1500),
  ],
  staircases: [
    {
      id: "gf-stair-1",
      type: "u_shaped",
      boundary: rect(6700, 5000, E, 7500),
      toLevel: 1,
      widthMm: 1100,
      riserHeightMm: 166.7,
      treadDepthMm: 250,
    },
  ],
  furniture: [],
};

const first: Floor = {
  id: "ff",
  level: 1,
  name: "First floor",
  heightMm: 3000,
  rooms: [
    room("ff-lounge", "Family lounge", "living", [W, S, 5500, 7500]),
    room("ff-study", "Study", "study", [5500, S, E, 5000]),
    room("ff-hall", "Hall", "corridor", [5500, 5000, 6700, 11000]),
    room("ff-landing", "Stair landing", "staircase", [6700, 5000, E, 7500]),
    room("ff-bed3", "Bedroom", "bedroom", [W, 7500, 5500, 11000]),
    room("ff-bath", "Bathroom", "bathroom", [6700, 7500, E, 9200]),
    room("ff-utility", "Utility", "utility", [6700, 9200, E, 11000]),
    room("ff-terrace", "Terrace", "terrace", [W, 11000, E, 15000]),
  ],
  walls: [
    wall("ff-ws", [W, S], [E, S], "exterior"),
    wall("ff-we", [E, S], [E, 11000], "exterior"),
    wall("ff-wn", [E, 11000], [W, 11000], "exterior"),
    wall("ff-ww", [W, 11000], [W, S], "exterior"),
    wall("ff-pe", [E, 11000], [E, 15000], "parapet", { heightMm: 1000 }),
    wall("ff-pn", [E, 15000], [W, 15000], "parapet", { heightMm: 1000 }),
    wall("ff-pw", [W, 15000], [W, 11000], "parapet", { heightMm: 1000 }),
    wall("ff-i-x55", [5500, S], [5500, 11000]),
    wall("ff-i-y50", [5500, 5000], [E, 5000]),
    wall("ff-i-x67", [6700, 5000], [6700, 11000]),
    wall("ff-i-y75w", [W, 7500], [5500, 7500]),
    wall("ff-i-y75e", [6700, 7500], [E, 7500]),
    wall("ff-i-y92", [6700, 9200], [E, 9200]),
  ],
  openings: [
    window_("ff-o-lounge-s", "ff-ws", 1000, 2400, 750, 1500),
    window_("ff-o-study-s", "ff-ws", 5500, 2000),
    passage("ff-o-lounge-hall", "ff-i-x55", 2600, 1200),
    door("ff-o-study", "ff-i-y50", 100, 900, { hingeEnd: "start", swingSide: "right" }),
    passage("ff-o-landing", "ff-i-x67", 300, 1000),
    door("ff-o-bed3", "ff-i-x55", 5200, 900, { hingeEnd: "start", swingSide: "right" }),
    window_("ff-o-bed3-w", "ff-ww", 1000, 1500),
    door("ff-o-bath", "ff-i-x67", 3000, 800, { hingeEnd: "start", swingSide: "left" }),
    window_("ff-o-bath-e", "ff-we", 4900, 800, 1500, 600),
    door("ff-o-utility", "ff-i-x67", 4400, 900, { hingeEnd: "start", swingSide: "left" }),
    door("ff-o-terrace", "ff-wn", 4100, 1000, { operation: "sliding" }),
    window_("ff-o-bed3-n", "ff-wn", 6200, 1500),
  ],
  staircases: [],
  furniture: [],
};

export const sampleDesign: DesignDocument = {
  schemaVersion: "1.0.0",
  metadata: {
    name: "Illustrative sample — 12 m × 18 m plot",
    displayUnits: "metric",
    provenance: "manual",
  },
  site: {
    boundary: rect(0, 0, 12000, 18000),
    northAngleDeg: 0,
    roads: [{ edgeIndex: 0, widthMm: 9000, name: "Road" }],
    setbacks: { defaultMm: 1500, perEdge: [{ edgeIndex: 0, distanceMm: 3000 }] },
  },
  constraints: { source: "user", maxFloors: 2 },
  building: {
    plinthHeightMm: 450,
    defaults: { exteriorWallThicknessMm: EXT, interiorWallThicknessMm: INT, floorHeightMm: 3000 },
    roof: { type: "flat", parapetHeightMm: 1000 },
    floors: [ground, first],
  },
};

/** Shown wherever the sample appears. */
export const SAMPLE_NOTICE =
  "Illustrative sample drawn for this website — not generated by ArchNova and not reviewed by an architect.";

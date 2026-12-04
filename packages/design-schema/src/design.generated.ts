/* Generated from schema/design.schema.json by scripts/generate-types.mjs. Do not edit. */

export type DisplayUnits = "metric" | "imperial";
export type Provenance = "manual" | "generator" | "assistant" | "import";
export type ConstraintSource = "user" | "regulation";
export type RoofType = "flat" | "shed" | "gable" | "hip";
export type RoomType =
  | "living"
  | "dining"
  | "kitchen"
  | "master_bedroom"
  | "bedroom"
  | "guest_bedroom"
  | "children_bedroom"
  | "bathroom"
  | "toilet"
  | "pooja"
  | "study"
  | "utility"
  | "store"
  | "foyer"
  | "corridor"
  | "staircase"
  | "balcony"
  | "terrace"
  | "parking"
  | "garden"
  | "other";
export type WallKind = "exterior" | "interior" | "parapet";
export type OpeningKind = "door" | "window" | "passage";
export type DoorOperation = "hinged_single" | "hinged_double" | "sliding" | "folding";
export type WallEnd = "start" | "end";
/**
 * Side of a wall when walking from its start to its end.
 */
export type WallSide = "left" | "right";
export type WindowOperation = "casement" | "sliding" | "fixed" | "louvered";
export type StairType = "straight" | "l_shaped" | "u_shaped" | "spiral";

/**
 * Root of a design. Drives 2D, 3D, Vastu analysis, AI edits and export.
 */
export interface DesignDocument {
  schemaVersion: "1.0.0";
  metadata: DesignMetadata;
  site: Site;
  constraints?: DesignConstraints;
  building: Building;
}
export interface DesignMetadata {
  name: string;
  displayUnits?: DisplayUnits;
  provenance?: Provenance;
  generatorVersion?: string | null;
}
export interface Site {
  /**
   * @minItems 3
   * @maxItems 512
   */
  boundary: Point[];
  northAngleDeg?: number;
  roads?: RoadFrontage[];
  setbacks?: Setbacks;
}
export interface Point {
  x: number;
  y: number;
}
/**
 * A road running along one edge of the site boundary.
 */
export interface RoadFrontage {
  edgeIndex: number;
  widthMm: number;
  name?: string | null;
}
/**
 * Required open distance from each boundary edge.
 *
 * ``perEdge`` overrides ``defaultMm`` for the listed edges.
 */
export interface Setbacks {
  defaultMm?: number;
  perEdge?: EdgeSetback[];
}
export interface EdgeSetback {
  edgeIndex: number;
  distanceMm: number;
}
/**
 * Limits the design must respect. All optional; unset means unconstrained.
 *
 * ``source`` records whether the values came from the user or from a
 * (user-confirmed) local regulation, so the UI can explain them.
 */
export interface DesignConstraints {
  source?: ConstraintSource;
  maxFloors?: number | null;
  maxHeightMm?: number | null;
  maxGroundCoverageRatio?: number | null;
  maxFloorAreaRatio?: number | null;
}
export interface Building {
  plinthHeightMm?: number;
  defaults?: BuildingDefaults;
  roof?: Roof;
  /**
   * @minItems 1
   * @maxItems 14
   */
  floors: Floor[];
}
/**
 * Defaults applied when generating or adding new elements.
 */
export interface BuildingDefaults {
  exteriorWallThicknessMm?: number;
  interiorWallThicknessMm?: number;
  floorHeightMm?: number;
}
export interface Roof {
  type?: RoofType;
  parapetHeightMm?: number;
  pitchDeg?: number | null;
}
export interface Floor {
  id: string;
  /**
   * 0 is the ground floor; negative is basement.
   */
  level: number;
  name: string;
  /**
   * Floor-to-floor height.
   */
  heightMm: number;
  rooms?: Room[];
  walls?: Wall[];
  openings?: Opening[];
  staircases?: Staircase[];
  furniture?: FurnitureItem[];
}
export interface Room {
  id: string;
  name: string;
  type: RoomType;
  /**
   * @minItems 3
   * @maxItems 512
   */
  boundary: Point[];
  ceilingHeightMm?: number | null;
}
/**
 * A straight wall segment along its centreline.
 */
export interface Wall {
  id: string;
  start: Point;
  end: Point;
  thicknessMm: number;
  kind: WallKind;
  /**
   * Overrides the floor height when set.
   */
  heightMm?: number | null;
  loadBearing?: boolean;
}
/**
 * A door, window or passage hosted by a wall.
 *
 * ``offsetMm`` is measured along the wall from its start point to the
 * opening's near edge.
 */
export interface Opening {
  id: string;
  wallId: string;
  kind: OpeningKind;
  offsetMm: number;
  widthMm: number;
  heightMm: number;
  sillHeightMm?: number;
  door?: DoorSpec | null;
  window?: WindowSpec | null;
}
export interface DoorSpec {
  operation?: DoorOperation;
  hingeEnd?: WallEnd;
  swingSide?: WallSide;
  isMainEntrance?: boolean;
}
export interface WindowSpec {
  operation?: WindowOperation;
}
/**
 * A stair whose footprint lies on this floor and rises to ``toLevel``.
 */
export interface Staircase {
  id: string;
  type: StairType;
  /**
   * @minItems 3
   * @maxItems 512
   */
  boundary: Point[];
  toLevel: number;
  widthMm: number;
  riserHeightMm: number;
  treadDepthMm: number;
}
export interface FurnitureItem {
  id: string;
  catalogId: string;
  label?: string | null;
  center: Point;
  rotationDeg?: number;
  widthMm: number;
  depthMm: number;
  heightMm?: number | null;
  roomId?: string | null;
}

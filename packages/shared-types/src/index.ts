/**
 * Readable aliases over the generated OpenAPI types. Generated types live in
 * ./api.generated.ts; never edit that file by hand (`pnpm api:generate`).
 */
import type { DesignDocument } from "@archnova/design-schema";
import type { components, paths } from "./api.generated.ts";

export type { components, paths };

type Schemas = components["schemas"];

/** Every field present: what the API returns after filling in defaults. */
type Filled<T> = { [K in keyof T]-?: Exclude<T[K], undefined> };

// --- errors -------------------------------------------------------------------

/** The body of every error response: `{ error: ApiError }`. */
export type ApiError = {
  code: string;
  message: string;
  details?: { loc: (string | number)[]; message: string; type: string }[];
};

// --- auth ---------------------------------------------------------------------

export type User = Schemas["UserOut"];
export type TokenPair = Schemas["TokenPair"];
export type AuthResponse = Schemas["AuthResponse"];
export type RegisterRequest = Schemas["RegisterRequest"];
export type LoginRequest = Schemas["LoginRequest"];
export type PreferredUnits = Schemas["PreferredUnits"];

// --- projects -------------------------------------------------------------------

export type Project = Schemas["ProjectOut"];
export type ProjectStatus = Schemas["ProjectStatus"];
export type ProjectSort = Schemas["ProjectSort"];
export type ProjectCreate = Schemas["ProjectCreate"];
export type ProjectUpdate = Schemas["ProjectUpdate"];
export type ProjectDuplicate = Schemas["ProjectDuplicate"];
export type Page<T> = { items: T[]; total: number; limit: number; offset: number };

// --- site and floors --------------------------------------------------------------

export type Point = Schemas["Point"];
export type Site = Schemas["Site"];
export type RoadFrontage = Schemas["RoadFrontage"];
export type Setbacks = Schemas["Setbacks"];
export type EdgeSetback = Schemas["EdgeSetback"];
export type DesignConstraints = Schemas["DesignConstraints"];
export type SiteIn = Schemas["SiteIn"];
export type SiteOut = Schemas["SiteOut"];
export type FloorIn = Schemas["FloorIn"];
export type FloorOut = Schemas["FloorOut"];
export type FloorsIn = Schemas["FloorsIn"];
export type FloorsOut = Schemas["FloorsOut"];

// --- requirements -----------------------------------------------------------------

export type KitchenStyle = Schemas["KitchenStyle"];
export type DiningArrangement = Schemas["DiningArrangement"];
export type StaircaseKind = Schemas["StaircaseKind"];
export type RoomType = Schemas["RoomType"];
export type AdditionalRoom = Filled<Schemas["AdditionalRoom"]>;
export type CustomRoom = Schemas["CustomRoom"];
/** The brief as stored and returned by the API (defaults filled in). */
export type BuildingRequirements = Omit<
  Filled<Schemas["BuildingRequirements"]>,
  "kitchen" | "parking" | "additionalRooms"
> & {
  kitchen: Filled<Schemas["KitchenRequirement"]>;
  parking: Filled<Schemas["ParkingRequirement"]>;
  additionalRooms: AdditionalRoom[];
};
export type RequirementsOut = { requirements: BuildingRequirements; updatedAt: string };

// --- design versions -------------------------------------------------------------

export type VersionSource = Schemas["VersionSource"];
export type VersionSummary = Schemas["VersionSummary"];
/** A version with its document, typed by the canonical design schema. */
export type Version = Omit<Schemas["VersionOut"], "document"> & { document: DesignDocument };
export type VersionCreate = Omit<Schemas["VersionCreate"], "document"> & { document: DesignDocument };
export type VersionRestore = Schemas["VersionRestore"];

/**
 * The building brief. Mirrors the backend's `BuildingRequirements` rules so
 * mistakes are caught before saving; the API remains the authority.
 */
import type { BuildingRequirements, DiningArrangement, KitchenStyle, RoomType, StaircaseKind } from "@archnova/shared-types";

export const DEFAULT_REQUIREMENTS: BuildingRequirements = {
  bedrooms: 2,
  bathrooms: 2,
  attachedBathrooms: 1,
  kitchen: { count: 1, style: "closed" },
  livingRooms: 1,
  dining: "separate",
  parking: { cars: 1, twoWheelers: 0, covered: true },
  balconies: 0,
  staircase: "internal",
  additionalRooms: [],
  customRooms: [],
  notes: "",
};

export const LIMITS = {
  bedrooms: [0, 20],
  bathrooms: [0, 20],
  attachedBathrooms: [0, 20],
  kitchens: [0, 3],
  livingRooms: [0, 5],
  cars: [0, 10],
  twoWheelers: [0, 20],
  balconies: [0, 20],
  roomCount: [1, 10],
  customRooms: 20,
  notes: 4000,
  customName: 80,
} as const;

export const KITCHEN_STYLES: { value: KitchenStyle; label: string }[] = [
  { value: "closed", label: "Closed" },
  { value: "semi_open", label: "Semi-open" },
  { value: "open", label: "Open" },
];

export const DINING: { value: DiningArrangement; label: string }[] = [
  { value: "separate", label: "Separate room" },
  { value: "with_living", label: "With living" },
  { value: "with_kitchen", label: "With kitchen" },
  { value: "none", label: "No dining" },
];

export const STAIRCASES: { value: StaircaseKind; label: string }[] = [
  { value: "internal", label: "Inside" },
  { value: "external", label: "Outside" },
  { value: "none", label: "None" },
];

/** Rooms the API accepts as additional rooms (backend ADDITIONAL_ROOM_TYPES). */
export const ADDITIONAL_ROOMS: { type: RoomType; label: string }[] = [
  { type: "pooja", label: "Pooja room" },
  { type: "study", label: "Study" },
  { type: "guest_bedroom", label: "Guest bedroom" },
  { type: "children_bedroom", label: "Children's bedroom" },
  { type: "utility", label: "Utility" },
  { type: "store", label: "Store room" },
  { type: "foyer", label: "Foyer" },
  { type: "toilet", label: "Extra toilet" },
];

export function validateRequirements(r: BuildingRequirements): Record<string, string> {
  const errors: Record<string, string> = {};
  if (r.attachedBathrooms > r.bathrooms) errors.attachedBathrooms = "Cannot be more than the number of bathrooms.";
  else if (r.attachedBathrooms > r.bedrooms) errors.attachedBathrooms = "Cannot be more than the number of bedrooms.";
  r.customRooms.forEach((room, i) => {
    const name = room.name.trim();
    if (!name) errors[`customRooms.${i}.name`] = "Give the room a name.";
    else if (name.length > LIMITS.customName) errors[`customRooms.${i}.name`] = `At most ${LIMITS.customName} characters.`;
    if (room.approxAreaSqm != null && (!(room.approxAreaSqm > 0) || room.approxAreaSqm > 500)) {
      errors[`customRooms.${i}.approxAreaSqm`] = "Above 0 and at most 500 m².";
    }
  });
  if (r.notes.length > LIMITS.notes) errors.notes = `At most ${LIMITS.notes} characters.`;
  return errors;
}

/** One line for cards and summaries, e.g. "3 bed · 2 bath · 1 car". */
export function summarise(r: BuildingRequirements): string {
  const parts = [`${r.bedrooms} bed`, `${r.bathrooms} bath`];
  if (r.parking.cars > 0) parts.push(`${r.parking.cars} car`);
  const extras = r.additionalRooms.reduce((n, a) => n + a.count, 0) + r.customRooms.reduce((n, c) => n + (c.count ?? 1), 0);
  if (extras > 0) parts.push(`${extras} other room${extras === 1 ? "" : "s"}`);
  return parts.join(" · ");
}

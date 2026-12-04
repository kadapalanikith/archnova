import type { Status } from "./capabilities";

export type Step = { title: string; text: string; status: Status };

/** The intended end-to-end workflow. Status per step mirrors capabilities.ts. */
export const steps: Step[] = [
  {
    title: "Describe the plot",
    text: "Enter its dimensions or corner points, which side faces the road, the orientation and the setbacks your authority requires. ArchNova checks the shape is valid and works out the buildable area.",
    status: "in-development",
  },
  {
    title: "List what you need",
    text: "Bedrooms, bathrooms, kitchen, prayer room, parking, number of floors, budget range — in a form, or in your own words. Anything ambiguous is asked back, not guessed.",
    status: "planned",
  },
  {
    title: "Compare generated layouts",
    text: "Several alternatives are computed inside the buildable area. Each one is checked for overlaps, access, daylight and setbacks before you see it.",
    status: "planned",
  },
  {
    title: "Refine in 2D, review in 3D",
    text: "Edit rooms, walls, doors and windows directly, or ask the assistant for a change. The 3D model updates from the same data.",
    status: "planned",
  },
  {
    title: "Check, save and share",
    text: "Optional Vastu guidance, a version for every change, and exports to take to your architect or engineer for review.",
    status: "planned",
  },
];

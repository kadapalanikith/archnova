/**
 * What ArchNova can and cannot do today. Every status shown on the website
 * comes from this list; keep it in step with docs/DEVELOPMENT_PROGRESS.md.
 *
 * available       — a user can use it now
 * in-development  — partly built (e.g. the backend exists, the interface does not)
 * planned         — designed, not built
 */
import type { Route } from "next";

export type Status = "available" | "in-development" | "planned";

export type Capability = {
  id: string;
  name: string;
  status: Status;
  summary: string;
  detail: string;
  href?: Route;
};

export const capabilities: Capability[] = [
  {
    id: "accounts",
    name: "Accounts and secure sign-in",
    status: "available",
    summary: "Create an account and sign in.",
    detail:
      "Passwords are hashed with Argon2id, sessions can be ended from every device, and sign-in tokens are kept in secure, HTTP-only cookies.",
    href: "/signup",
  },
  {
    id: "projects",
    name: "Projects, plots and floors",
    status: "in-development",
    summary: "One workspace per house: plot, setbacks, floors and requirements.",
    detail:
      "The service that stores projects, validates plot boundaries and setbacks, and records the floors you plan is built and tested. The app screens that use it come next.",
    href: "/how-it-works",
  },
  {
    id: "versions",
    name: "Version history",
    status: "in-development",
    summary: "Every saved design is kept; restoring an old one never overwrites anything.",
    detail:
      "Saved designs are immutable and validated against the design schema. Two people saving at once cannot overwrite each other. Built in the service; the interface comes with the app.",
    href: "/features",
  },
  {
    id: "generation",
    name: "AI floor-plan generation",
    status: "planned",
    summary: "Alternative layouts computed from your plot and requirements.",
    detail:
      "A constraint solver places rooms inside the buildable area; AI interprets your requirements but never invents dimensions. Every result is validated before you see it.",
    href: "/ai-floor-plan-generation",
  },
  {
    id: "editor",
    name: "2D plan editor",
    status: "planned",
    summary: "Move, resize and relabel rooms, walls, doors and windows.",
    detail: "Snapping, live dimensions, undo and redo, on phone, tablet and desktop.",
    href: "/2d-3d-design",
  },
  {
    id: "3d",
    name: "3D building view",
    status: "planned",
    summary: "Walk around and through the building, floor by floor.",
    detail: "Generated from the same data as the plan, so 2D and 3D never disagree.",
    href: "/2d-3d-design",
  },
  {
    id: "vastu",
    name: "Vastu guidance",
    status: "planned",
    summary: "Optional, direction-aware guidance with sources you can check.",
    detail:
      "Advisory only. It never overrides structural safety, building regulations, ventilation or accessibility.",
    href: "/vastu",
  },
  {
    id: "assistant",
    name: "Design assistant",
    status: "planned",
    summary: "Change your design by describing what you want.",
    detail: "Requests become specific, validated changes you preview, then accept or reject. Every change can be undone.",
    href: "/features",
  },
  {
    id: "export",
    name: "Export and sharing",
    status: "planned",
    summary: "PDF and image exports, shareable read-only links.",
    detail: "CAD-compatible export (DXF) is being evaluated for a later release.",
    href: "/features",
  },
];

export const capability = (id: string): Capability => {
  const found = capabilities.find((c) => c.id === id);
  if (!found) throw new Error(`Unknown capability ${id}`);
  return found;
};

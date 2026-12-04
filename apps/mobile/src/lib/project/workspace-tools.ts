/**
 * The design workspace's tools. Each will plug into the workspace as it is
 * built; until then the workspace says plainly that it is not available.
 * Phases follow docs/DEVELOPMENT_PROGRESS.md.
 */
export type WorkspaceTool = {
  id: "generate" | "editor2d" | "viewer3d" | "vastu" | "assistant";
  name: string;
  purpose: string;
  phase: number;
  available: boolean;
};

export const WORKSPACE_TOOLS: readonly WorkspaceTool[] = [
  { id: "generate", name: "Floor-plan generation", purpose: "Lay out rooms that meet your requirements on this plot, with ranked alternatives.", phase: 5, available: false },
  { id: "editor2d", name: "2D floor-plan editor", purpose: "Move walls, doors and windows; measure; undo and redo; every edit validated.", phase: 6, available: false },
  { id: "vastu", name: "Vastu analysis", purpose: "Direction zones and advice from a sourced, reviewed rule set. Optional.", phase: 7, available: false },
  { id: "assistant", name: "AI design assistant", purpose: "Describe a change in words; review it as a validated edit before applying.", phase: 8, available: false },
  { id: "viewer3d", name: "3D building viewer", purpose: "Every floor in 3D, built from the same design document.", phase: 9, available: false },
];

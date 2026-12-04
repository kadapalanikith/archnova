import type { Project } from "@archnova/shared-types";

/** What the user should do next on a project, in setup order. */
export function nextStep(project: Pick<Project, "hasSite" | "floorCount" | "hasRequirements" | "currentVersionId">): {
  label: string;
  section: "plot" | "requirements" | "workspace";
} {
  if (!project.hasSite || project.floorCount === 0) return { label: "set up the plot and floors", section: "plot" };
  if (!project.hasRequirements) return { label: "add your requirements", section: "requirements" };
  if (!project.currentVersionId) return { label: "save a first version", section: "workspace" };
  return { label: "open the workspace", section: "workspace" };
}

import type { Project } from "@archnova/shared-types";
import { createContext, useContext } from "react";

export type ProjectContextValue = {
  project: Project;
  /** Replace the project after a change (e.g. rename), without refetching. */
  setProject: (project: Project) => void;
  /** Refetch the project (e.g. after saving the plot, which changes flags). */
  reload: () => void;
};

export const ProjectContext = createContext<ProjectContextValue | null>(null);

export function useProject(): ProjectContextValue {
  const value = useContext(ProjectContext);
  if (!value) throw new Error("useProject must be used inside a project screen");
  return value;
}

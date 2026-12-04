import type { FloorOut, RequirementsOut, SiteOut } from "@archnova/shared-types";

import { useApi } from "../auth/session";
import { useResource } from "../use-resource";

export type ProjectSetup = { site: SiteOut | null; floors: FloorOut[]; requirements: RequirementsOut | null };

/** The project's inputs: plot, floor programme and brief (any may be unset). */
export function useProjectSetup(projectId: string, key = "") {
  const api = useApi();
  return useResource<ProjectSetup>(`setup:${projectId}:${key}`, async () => {
    const [site, floors, requirements] = await Promise.all([
      api.getSite(projectId),
      api.getFloors(projectId),
      api.getRequirements(projectId),
    ]);
    return { site, floors: floors.floors, requirements };
  });
}

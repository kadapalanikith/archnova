/** Typed calls to the ArchNova API, one per endpoint the app uses. */
import type {
  AuthResponse,
  BuildingRequirements,
  FloorsIn,
  FloorsOut,
  Page,
  PreferredUnits,
  Project,
  ProjectSort,
  ProjectStatus,
  RequirementsOut,
  SiteIn,
  SiteOut,
  User,
  Version,
  VersionCreate,
  VersionSummary,
} from "@archnova/shared-types";

import type { ApiClient } from "./client";

export type ProjectQuery = { q?: string; status?: ProjectStatus; sort?: ProjectSort; limit?: number; offset?: number };

export function createApi(c: ApiClient) {
  const p = (id: string) => `/projects/${encodeURIComponent(id)}`;
  return {
    // auth (no access token)
    register: (body: { email: string; password: string; displayName: string }) =>
      c.post<AuthResponse>("/auth/register", body, { auth: false }),
    login: (body: { email: string; password: string }) => c.post<AuthResponse>("/auth/login", body, { auth: false }),
    requestPasswordReset: (email: string) => c.post<void>("/auth/password-reset/request", { email }, { auth: false }),

    // account
    me: () => c.get<User>("/me"),
    updateMe: (body: { displayName?: string; preferredUnits?: PreferredUnits }) => c.patch<User>("/me", body),
    changePassword: (body: { currentPassword: string; newPassword: string }) => c.post<void>("/me/password", body),
    logoutAll: () => c.post<void>("/auth/logout-all"),

    // projects
    listProjects: (query: ProjectQuery = {}, signal?: AbortSignal) =>
      c.get<Page<Project>>("/projects", { query, signal }),
    createProject: (body: { name: string; description?: string | null }) => c.post<Project>("/projects", body),
    getProject: (id: string) => c.get<Project>(p(id)),
    updateProject: (id: string, body: { name?: string; description?: string | null; status?: ProjectStatus }) =>
      c.patch<Project>(p(id), body),
    deleteProject: (id: string) => c.delete(p(id)),
    duplicateProject: (id: string, name?: string) => c.post<Project>(`${p(id)}/duplicate`, name ? { name } : {}),

    // plot, floors, requirements (a 404 with a *_not_set code means "not yet")
    getSite: (id: string) => orNull(c.get<SiteOut>(`${p(id)}/site`), "site_not_set"),
    putSite: (id: string, body: SiteIn) => c.put<SiteOut>(`${p(id)}/site`, body),
    getFloors: (id: string) => c.get<FloorsOut>(`${p(id)}/floors`),
    putFloors: (id: string, body: FloorsIn) => c.put<FloorsOut>(`${p(id)}/floors`, body),
    getRequirements: (id: string) => orNull(c.get<RequirementsOut>(`${p(id)}/requirements`), "requirements_not_set"),
    putRequirements: (id: string, requirements: BuildingRequirements) =>
      c.put<RequirementsOut>(`${p(id)}/requirements`, { requirements }),

    // design versions
    listVersions: (id: string, query: { limit?: number; offset?: number } = {}) =>
      c.get<Page<VersionSummary>>(`${p(id)}/versions`, { query }),
    getVersion: (id: string, versionId: string) => c.get<Version>(`${p(id)}/versions/${encodeURIComponent(versionId)}`),
    saveVersion: (id: string, body: VersionCreate) => c.post<VersionSummary>(`${p(id)}/versions`, body),
    restoreVersion: (id: string, versionId: string, body: { baseVersionId: string | null; message?: string }) =>
      c.post<VersionSummary>(`${p(id)}/versions/${encodeURIComponent(versionId)}/restore`, body),
  };
}

export type Api = ReturnType<typeof createApi>;

async function orNull<T>(promise: Promise<T>, notSetCode: string): Promise<T | null> {
  try {
    return await promise;
  } catch (error) {
    if ((error as { code?: string }).code === notSetCode) return null;
    throw error;
  }
}

/**
 * Server-side client for the ArchNova API. Used only by route handlers
 * (the browser never talks to the API directly and never sees tokens).
 * Contract: docs/API.md — camelCase JSON, errors as {error:{code,message,details}}.
 */

export const API_URL = (process.env.ARCHNOVA_API_URL ?? "http://127.0.0.1:8000/api/v1").replace(/\/$/, "");

export type ApiError = { code: string; message: string; details?: unknown };

export type ApiResult<T> = { ok: true; status: number; data: T } | { ok: false; status: number; error: ApiError };

export type User = {
  id: string;
  email: string;
  displayName: string;
  preferredUnits: "metric" | "imperial";
  emailVerified: boolean;
  createdAt: string;
};

export type TokenPair = {
  tokenType: "bearer";
  accessToken: string;
  accessTokenExpiresAt: string;
  refreshToken: string;
  refreshTokenExpiresAt: string;
};

export type AuthResponse = { user: User; tokens: TokenPair };

export async function callApi<T>(
  path: string,
  { method = "GET", body, token, userAgent }: { method?: string; body?: unknown; token?: string; userAgent?: string | null } = {},
): Promise<ApiResult<T>> {
  const headers: Record<string, string> = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (token) headers.Authorization = `Bearer ${token}`;
  if (userAgent) headers["User-Agent"] = userAgent.slice(0, 255);

  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      cache: "no-store",
      signal: AbortSignal.timeout(10_000),
    });
  } catch {
    return { ok: false, status: 503, error: { code: "service_unavailable", message: "The ArchNova service is not reachable. Please try again shortly." } };
  }

  if (response.status === 204) return { ok: true, status: 204, data: undefined as T };
  const payload: unknown = await response.json().catch(() => null);
  if (response.ok) return { ok: true, status: response.status, data: payload as T };

  const error = (payload as { error?: ApiError } | null)?.error;
  return {
    ok: false,
    status: response.status,
    error: error ?? { code: "unexpected_response", message: "Something went wrong. Please try again." },
  };
}

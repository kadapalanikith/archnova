/**
 * HTTP client for the ArchNova API (bearer tokens; see ADR-017).
 *
 * - The access token lives in memory only. The refresh token is persisted by
 *   a `TokenStore` (secure device storage on iOS/Android, tab-scoped
 *   sessionStorage on the web).
 * - Refreshes are single-flight: the API treats two refreshes with the same
 *   token as replay and ends the session, so concurrent callers share one.
 * - On a 401, the client refreshes once and retries. If the session cannot be
 *   renewed, the `onSessionEnded` handler runs and the request fails with
 *   `session_expired`.
 */
import type { ApiError, TokenPair } from "@archnova/shared-types";

export interface TokenStore {
  load(): Promise<string | null>;
  save(refreshToken: string): Promise<void>;
  clear(): Promise<void>;
}

export class ApiRequestError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: NonNullable<ApiError["details"]>;

  constructor(status: number, body: ApiError) {
    super(body.message);
    this.name = "ApiRequestError";
    this.status = status;
    this.code = body.code;
    this.details = body.details ?? [];
  }
}

export type RequestOptions = {
  body?: unknown;
  query?: Record<string, string | number | undefined | null>;
  /** Send the access token (default true). */
  auth?: boolean;
  signal?: AbortSignal;
};

type Options = {
  baseUrl: string;
  store: TokenStore;
  fetch?: typeof fetch;
  now?: () => number;
};

/** Refresh this long before the access token's stated expiry. */
const EXPIRY_SKEW_MS = 30_000;
const RENEWABLE = new Set(["unauthorized", "invalid_token", "session_ended"]);

export class ApiClient {
  private access: { token: string; expiresAt: number } | null = null;
  private refreshing: Promise<boolean> | null = null;
  private readonly fetchImpl: typeof fetch;
  private readonly now: () => number;
  private sessionEnded: (() => void) | null = null;

  constructor(private readonly options: Options) {
    this.fetchImpl = options.fetch ?? ((...args) => fetch(...args));
    this.now = options.now ?? Date.now;
  }

  /** Called when the session can no longer be renewed. Returns an unsubscribe. */
  onSessionEnded(handler: () => void): () => void {
    this.sessionEnded = handler;
    return () => {
      if (this.sessionEnded === handler) this.sessionEnded = null;
    };
  }

  /** Stores a new token pair (after sign-in, sign-up or refresh). */
  async setTokens(tokens: TokenPair): Promise<void> {
    this.access = { token: tokens.accessToken, expiresAt: Date.parse(tokens.accessTokenExpiresAt) };
    await this.options.store.save(tokens.refreshToken);
  }

  /** Forgets the session locally (no network). */
  async clearTokens(): Promise<void> {
    this.access = null;
    await this.options.store.clear();
  }

  /** True if a stored refresh token could be exchanged for a session. */
  async restore(): Promise<boolean> {
    return this.refresh();
  }

  /**
   * Exchanges the stored refresh token for a new pair. Resolves false when
   * there is no usable session (the stored token is cleared). Network failures
   * reject, and leave the stored token alone so a later retry can succeed.
   */
  refresh(): Promise<boolean> {
    this.refreshing ??= this.doRefresh().finally(() => {
      this.refreshing = null;
    });
    return this.refreshing;
  }

  private async doRefresh(): Promise<boolean> {
    const refreshToken = await this.options.store.load();
    if (!refreshToken) {
      this.access = null;
      return false;
    }
    const response = await this.send("POST", "/auth/refresh", { body: { refreshToken }, auth: false });
    if (response.ok) {
      await this.setTokens((await response.json()) as TokenPair);
      return true;
    }
    if (response.status === 401 || response.status === 422) {
      await this.clearTokens();
      return false;
    }
    throw await this.toError(response);
  }

  /** Ends the session on the server (best effort) and locally. */
  async logout(): Promise<void> {
    const refreshToken = await this.options.store.load();
    await this.clearTokens();
    if (refreshToken) {
      await this.send("POST", "/auth/logout", { body: { refreshToken }, auth: false }).catch(() => undefined);
    }
  }

  get<T>(path: string, options: RequestOptions = {}) {
    return this.request<T>("GET", path, options);
  }
  post<T>(path: string, body?: unknown, options: RequestOptions = {}) {
    return this.request<T>("POST", path, { ...options, body });
  }
  put<T>(path: string, body: unknown, options: RequestOptions = {}) {
    return this.request<T>("PUT", path, { ...options, body });
  }
  patch<T>(path: string, body: unknown, options: RequestOptions = {}) {
    return this.request<T>("PATCH", path, { ...options, body });
  }
  delete<T = void>(path: string, options: RequestOptions = {}) {
    return this.request<T>("DELETE", path, options);
  }

  async request<T>(method: string, path: string, options: RequestOptions = {}): Promise<T> {
    const auth = options.auth ?? true;
    if (auth && (!this.access || this.access.expiresAt - EXPIRY_SKEW_MS <= this.now())) {
      await this.renewOrEnd();
    }
    let response = await this.send(method, path, options);
    if (auth && response.status === 401) {
      const code = await peekCode(response);
      if (code && RENEWABLE.has(code)) {
        this.access = null;
        await this.renewOrEnd();
        response = await this.send(method, path, options);
      }
    }
    if (!response.ok) {
      const error = await this.toError(response);
      if (auth && error.status === 401) this.endSession();
      throw error;
    }
    if (response.status === 204 || response.status === 202) return undefined as T;
    return (await response.json()) as T;
  }

  private async renewOrEnd(): Promise<void> {
    const renewed = await this.refresh();
    if (!renewed) {
      this.endSession();
      throw new ApiRequestError(401, { code: "session_expired", message: "Your session has ended. Please sign in again." });
    }
  }

  private endSession(): void {
    this.access = null;
    this.sessionEnded?.();
  }

  private async send(method: string, path: string, options: RequestOptions): Promise<Response> {
    const url = new URL(this.options.baseUrl + path);
    for (const [key, value] of Object.entries(options.query ?? {})) {
      if (value !== undefined && value !== null && value !== "") url.searchParams.set(key, String(value));
    }
    const headers: Record<string, string> = { Accept: "application/json" };
    if (options.body !== undefined) headers["Content-Type"] = "application/json";
    if ((options.auth ?? true) && this.access) headers.Authorization = `Bearer ${this.access.token}`;
    try {
      return await this.fetchImpl(url.toString(), {
        method,
        headers,
        body: options.body === undefined ? undefined : JSON.stringify(options.body),
        signal: options.signal,
      });
    } catch (cause) {
      if ((cause as { name?: string })?.name === "AbortError") throw cause;
      throw new ApiRequestError(0, { code: "network_error", message: "Could not reach ArchNova. Check your connection and try again." });
    }
  }

  private async toError(response: Response): Promise<ApiRequestError> {
    const payload = (await response.json().catch(() => null)) as { error?: ApiError } | null;
    return new ApiRequestError(
      response.status,
      payload?.error ?? { code: "unexpected_response", message: `Unexpected response (${response.status}). Please try again.` },
    );
  }
}

async function peekCode(response: Response): Promise<string | null> {
  try {
    const payload = (await response.clone().json()) as { error?: ApiError };
    return payload.error?.code ?? null;
  } catch {
    return null;
  }
}

import type { TokenPair } from "@archnova/shared-types";

import { ApiClient, ApiRequestError, type TokenStore } from "./client";

const BASE = "http://api.test/api/v1";
const NOW = Date.parse("2026-12-05T12:00:00Z");

function pair(n: number, minutes = 15): TokenPair {
  return {
    tokenType: "bearer",
    accessToken: `access-${n}`,
    accessTokenExpiresAt: new Date(NOW + minutes * 60_000).toISOString(),
    refreshToken: `refresh-${n}`,
    refreshTokenExpiresAt: new Date(NOW + 30 * 86_400_000).toISOString(),
  };
}

function memoryStore(initial: string | null = null): TokenStore & { value: string | null } {
  return {
    value: initial,
    async load() {
      return this.value;
    },
    async save(token) {
      this.value = token;
    },
    async clear() {
      this.value = null;
    },
  };
}

type Call = { url: string; method: string; auth: string | undefined; body: unknown };

function json(status: number, body?: unknown): Response {
  return new Response(body === undefined ? null : JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}
const err = (status: number, code: string) => json(status, { error: { code, message: code } });

function setup(handler: (call: Call, calls: Call[]) => Response | Promise<Response>, store = memoryStore("refresh-0")) {
  const calls: Call[] = [];
  const fetchImpl = (async (input: string, init: RequestInit) => {
    const call: Call = {
      url: input,
      method: init.method ?? "GET",
      auth: (init.headers as Record<string, string>).Authorization,
      body: init.body ? JSON.parse(String(init.body)) : undefined,
    };
    calls.push(call);
    return handler(call, calls);
  }) as unknown as typeof fetch;
  const client = new ApiClient({ baseUrl: BASE, store, fetch: fetchImpl, now: () => NOW });
  const ended = jest.fn();
  client.onSessionEnded(ended);
  return { client, calls, store, ended };
}

describe("ApiClient", () => {
  it("restores a session from the stored refresh token and rotates it", async () => {
    const { client, calls, store } = setup(() => json(200, pair(1)));
    await expect(client.restore()).resolves.toBe(true);
    expect(calls[0]).toMatchObject({ url: `${BASE}/auth/refresh`, method: "POST", body: { refreshToken: "refresh-0" }, auth: undefined });
    expect(store.value).toBe("refresh-1");
  });

  it("reports no session, and clears the store, when the refresh token is refused", async () => {
    const { client, store } = setup(() => err(401, "invalid_refresh_token"));
    await expect(client.restore()).resolves.toBe(false);
    expect(store.value).toBeNull();
  });

  it("keeps the stored token when the API cannot be reached", async () => {
    const { client, store } = setup(() => {
      throw new TypeError("Failed to fetch");
    });
    await expect(client.restore()).rejects.toMatchObject({ code: "network_error", status: 0 });
    expect(store.value).toBe("refresh-0");
  });

  it("sends the access token, query parameters and JSON bodies", async () => {
    const { client, calls } = setup((call) => (call.url.includes("/auth/refresh") ? json(200, pair(1)) : json(200, { ok: true })));
    await client.restore();
    await client.get("/projects", { query: { q: "lake house", status: undefined, limit: 12 } });
    await client.post("/projects", { name: "A" });
    expect(calls[1]).toMatchObject({ url: `${BASE}/projects?q=lake+house&limit=12`, auth: "Bearer access-1" });
    expect(calls[2]).toMatchObject({ method: "POST", body: { name: "A" }, auth: "Bearer access-1" });
  });

  it("refreshes once for concurrent requests (refresh tokens are single-use)", async () => {
    let refreshes = 0;
    const { client, calls } = setup((call) => {
      if (call.url.endsWith("/auth/refresh")) return json(200, pair(++refreshes));
      return json(200, {});
    });
    await Promise.all([client.get("/me"), client.get("/projects"), client.get("/projects/x")]);
    expect(refreshes).toBe(1);
    expect(calls.filter((c) => !c.url.endsWith("/auth/refresh")).every((c) => c.auth === "Bearer access-1")).toBe(true);
  });

  it("refreshes ahead of expiry", async () => {
    let n = 0;
    const { client, calls } = setup((call) => (call.url.endsWith("/auth/refresh") ? json(200, pair(++n, n === 1 ? 0.25 : 15)) : json(200, {})));
    await client.restore(); // token 1 expires in 15 s: inside the 30 s margin
    await client.get("/me");
    expect(calls.map((c) => c.url.replace(BASE, ""))).toEqual(["/auth/refresh", "/auth/refresh", "/me"]);
  });

  it("renews and retries once after a 401 from an ended access token", async () => {
    let n = 0;
    const { client, calls } = setup((call) => {
      if (call.url.endsWith("/auth/refresh")) return json(200, pair(++n));
      return call.auth === "Bearer access-1" ? err(401, "invalid_token") : json(200, { id: "me" });
    });
    await client.restore();
    await expect(client.get("/me")).resolves.toEqual({ id: "me" });
    expect(calls.map((c) => c.url.replace(BASE, ""))).toEqual(["/auth/refresh", "/me", "/auth/refresh", "/me"]);
  });

  it("ends the session when it cannot be renewed", async () => {
    const { client, ended, store } = setup((call) => {
      if (call.url.endsWith("/auth/refresh")) return call.body && (call.body as { refreshToken: string }).refreshToken === "refresh-0" ? json(200, pair(1)) : err(401, "invalid_refresh_token");
      return err(401, "session_ended");
    });
    await client.restore();
    await expect(client.get("/projects")).rejects.toMatchObject({ code: "session_expired", status: 401 });
    expect(ended).toHaveBeenCalledTimes(1);
    expect(store.value).toBeNull();
  });

  it("does not try to renew for other errors", async () => {
    const { client, calls } = setup((call) => (call.url.endsWith("/auth/refresh") ? json(200, pair(1)) : err(404, "not_found")));
    await client.restore();
    const error = await client.get("/projects/x").catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiRequestError);
    expect(error).toMatchObject({ status: 404, code: "not_found" });
    expect(calls).toHaveLength(2);
  });

  it("returns undefined for 204 and logs out on the server and locally", async () => {
    const { client, calls, store } = setup((call) => (call.url.endsWith("/auth/refresh") ? json(200, pair(1)) : json(204)));
    await client.restore();
    await expect(client.delete("/projects/x")).resolves.toBeUndefined();
    await client.logout();
    expect(calls.at(-1)).toMatchObject({ url: `${BASE}/auth/logout`, body: { refreshToken: "refresh-1" } });
    expect(store.value).toBeNull();
  });
});

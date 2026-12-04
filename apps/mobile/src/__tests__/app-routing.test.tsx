/**
 * Integration: the real routes (src/app) with the real session logic, the
 * network replaced by an in-memory fake of the API.
 */
import { fireEvent, renderRouter, screen, waitFor } from "expo-router/testing-library";

import type { TokenStore } from "@/lib/api/client";

const store: { value: string | null } = { value: null };
jest.mock("@/lib/auth/token-store", () => ({
  tokenStore: {
    load: async () => store.value,
    save: async (t: string) => {
      store.value = t;
    },
    clear: async () => {
      store.value = null;
    },
  } satisfies TokenStore,
}));

const user = { id: "u1", email: "asha@example.com", displayName: "Asha Rao", preferredUnits: "metric", emailVerified: false, createdAt: "2026-12-01T00:00:00Z" };
const tokens = (n: number) => ({
  tokenType: "bearer",
  accessToken: `a${n}`,
  accessTokenExpiresAt: new Date(Date.now() + 900_000).toISOString(),
  refreshToken: `r${n}`,
  refreshTokenExpiresAt: new Date(Date.now() + 86_400_000).toISOString(),
});

let refreshAllowed = true;
let projects: unknown[] = [];
const json = (status: number, body?: unknown) => Promise.resolve(new Response(body === undefined ? null : JSON.stringify(body), { status }));

beforeEach(() => {
  store.value = null;
  refreshAllowed = true;
  projects = [];
  globalThis.fetch = jest.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(String(input));
    const path = url.pathname.replace("/api/v1", "");
    const method = init?.method ?? "GET";
    if (path === "/auth/refresh") return refreshAllowed ? json(200, tokens(2)) : json(401, { error: { code: "invalid_refresh_token", message: "x" } });
    if (path === "/auth/login") {
      const body = JSON.parse(String(init?.body));
      return body.password === "correct horse battery"
        ? json(200, { user, tokens: tokens(1) })
        : json(401, { error: { code: "invalid_credentials", message: "x" } });
    }
    if (path === "/me") return json(200, user);
    if (path === "/projects" && method === "GET") return json(200, { items: projects, total: projects.length, limit: 12, offset: 0 });
    return json(404, { error: { code: "not_found", message: "Not found" } });
  }) as jest.Mock;
});

const routes = "./src/app";

describe("protected routing", () => {
  it("sends signed-out visitors to sign in", async () => {
    await renderRouter(routes, { initialUrl: "/" });
    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeTruthy();
  });

  it("signs in and shows the empty dashboard for a new user", async () => {
    await renderRouter(routes, { initialUrl: "/" });
    await fireEvent.changeText(await screen.findByLabelText("Email"), "asha@example.com");
    await fireEvent.changeText(screen.getByLabelText("Password"), "wrong password!");
    await fireEvent.press(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByText("That email and password do not match an account.")).toBeTruthy();

    await fireEvent.changeText(screen.getByLabelText("Password"), "correct horse battery");
    await fireEvent.press(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("heading", { name: "Welcome, Asha" })).toBeTruthy();
    expect(await screen.findByRole("heading", { name: "Start your first project" })).toBeTruthy();
    expect(store.value).toBe("r1");
  });

  it("restores a stored session at start-up", async () => {
    store.value = "r1";
    await renderRouter(routes, { initialUrl: "/" });
    expect(await screen.findByRole("heading", { name: "Welcome, Asha" })).toBeTruthy();
    expect(store.value).toBe("r2");
  });

  it("returns to sign in with an explanation when the session cannot be renewed", async () => {
    store.value = "r1";
    refreshAllowed = false;
    await renderRouter(routes, { initialUrl: "/account" });
    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeTruthy();
    await waitFor(() => expect(store.value).toBeNull());
  });
});

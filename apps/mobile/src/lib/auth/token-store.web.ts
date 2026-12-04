/**
 * Web: browsers have no secure token storage reachable from an app served as
 * static files. The refresh token is kept in sessionStorage: scoped to one
 * tab, gone when the tab closes, single-use (rotated on every refresh, with
 * replay detection on the server). Script injection could still read it; see
 * ADR-017 and KNOWN_LIMITATIONS for the plan to move the web app to
 * HTTP-only cookies.
 */
import type { TokenStore } from "../api/client";

const KEY = "archnova.refreshToken";

function storage(): Storage | null {
  try {
    return typeof window === "undefined" ? null : window.sessionStorage;
  } catch {
    return null;
  }
}

export const tokenStore: TokenStore = {
  load: async () => storage()?.getItem(KEY) ?? null,
  save: async (token) => storage()?.setItem(KEY, token),
  clear: async () => storage()?.removeItem(KEY),
};

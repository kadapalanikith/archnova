import type { NextResponse } from "next/server";
import type { TokenPair } from "./backend";

/**
 * Tokens live only in HTTP-only cookies. The refresh cookie is scoped to the
 * auth routes so it is not sent with every request.
 */
export const ACCESS_COOKIE = "archnova_access";
export const REFRESH_COOKIE = "archnova_refresh";
const REFRESH_PATH = "/api/auth";

const secure = process.env.NODE_ENV === "production";

function maxAge(expiresAt: string): number {
  return Math.max(0, Math.floor((Date.parse(expiresAt) - Date.now()) / 1000));
}

export function setSessionCookies(response: NextResponse, tokens: TokenPair): void {
  response.cookies.set(ACCESS_COOKIE, tokens.accessToken, {
    httpOnly: true,
    secure,
    sameSite: "lax",
    path: "/",
    maxAge: maxAge(tokens.accessTokenExpiresAt),
  });
  response.cookies.set(REFRESH_COOKIE, tokens.refreshToken, {
    httpOnly: true,
    secure,
    sameSite: "strict",
    path: REFRESH_PATH,
    maxAge: maxAge(tokens.refreshTokenExpiresAt),
  });
}

export function clearSessionCookies(response: NextResponse): void {
  response.cookies.set(ACCESS_COOKIE, "", { httpOnly: true, secure, sameSite: "lax", path: "/", maxAge: 0 });
  response.cookies.set(REFRESH_COOKIE, "", { httpOnly: true, secure, sameSite: "strict", path: REFRESH_PATH, maxAge: 0 });
}

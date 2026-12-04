import { NextResponse, type NextRequest } from "next/server";
import { callApi, type TokenPair, type User } from "@/lib/server/backend";
import { errorResponse } from "@/lib/server/route-helpers";
import { ACCESS_COOKIE, clearSessionCookies, REFRESH_COOKIE, setSessionCookies } from "@/lib/server/session-cookies";

const noStore = { "Cache-Control": "no-store" };

/**
 * The signed-in user, or {user: null} when signed out (200 either way:
 * being signed out is a normal state, not an error). Renews an expired access token with the
 * refresh token (rotating it) when needed.
 */
export async function GET(request: NextRequest) {
  const access = request.cookies.get(ACCESS_COOKIE)?.value;
  if (access) {
    const me = await callApi<User>("/me", { token: access });
    if (me.ok) return NextResponse.json({ user: me.data }, { headers: noStore });
    if (me.status !== 401) return errorResponse(me.status, me.error);
  }

  const refreshToken = request.cookies.get(REFRESH_COOKIE)?.value;
  if (!refreshToken) return NextResponse.json({ user: null }, { headers: noStore });

  const refreshed = await callApi<TokenPair>("/auth/refresh", { method: "POST", body: { refreshToken } });
  if (!refreshed.ok) {
    if (refreshed.status >= 500) return errorResponse(refreshed.status, refreshed.error);
    const response = NextResponse.json({ user: null }, { headers: noStore });
    clearSessionCookies(response);
    return response;
  }
  const me = await callApi<User>("/me", { token: refreshed.data.accessToken });
  if (!me.ok) return errorResponse(me.status, me.error);
  const response = NextResponse.json({ user: me.data }, { headers: noStore });
  setSessionCookies(response, refreshed.data);
  return response;
}

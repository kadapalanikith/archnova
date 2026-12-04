import { NextResponse, type NextRequest } from "next/server";
import { callApi } from "@/lib/server/backend";
import { checkOrigin } from "@/lib/server/route-helpers";
import { clearSessionCookies, REFRESH_COOKIE } from "@/lib/server/session-cookies";

export async function POST(request: NextRequest) {
  const blocked = checkOrigin(request);
  if (blocked) return blocked;
  const refreshToken = request.cookies.get(REFRESH_COOKIE)?.value;
  // Ending the server-side session is best effort: the cookies are cleared regardless.
  if (refreshToken) await callApi("/auth/logout", { method: "POST", body: { refreshToken } });
  const response = new NextResponse(null, { status: 204 });
  clearSessionCookies(response);
  return response;
}

import { NextResponse, type NextRequest } from "next/server";
import { callApi } from "@/lib/server/backend";
import { checkOrigin, errorResponse, pick, readJson } from "@/lib/server/route-helpers";
import { clearSessionCookies } from "@/lib/server/session-cookies";

/** Resetting a password ends every session, so this browser is signed out too. */
export async function POST(request: NextRequest) {
  const blocked = checkOrigin(request);
  if (blocked) return blocked;
  const body = await readJson(request);
  if (body instanceof NextResponse) return body;
  const result = await callApi("/auth/password-reset/confirm", { method: "POST", body: pick(body, ["token", "newPassword"]) });
  if (!result.ok) return errorResponse(result.status, result.error);
  const response = new NextResponse(null, { status: 204 });
  clearSessionCookies(response);
  return response;
}

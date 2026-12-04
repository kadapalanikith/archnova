import { NextResponse, type NextRequest } from "next/server";
import { callApi, type AuthResponse } from "@/lib/server/backend";
import { checkOrigin, errorResponse, pick, readJson } from "@/lib/server/route-helpers";
import { setSessionCookies } from "@/lib/server/session-cookies";

export async function POST(request: NextRequest) {
  const blocked = checkOrigin(request);
  if (blocked) return blocked;
  const body = await readJson(request);
  if (body instanceof NextResponse) return body;

  const result = await callApi<AuthResponse>("/auth/login", {
    method: "POST",
    body: pick(body, ["email", "password"]),
    userAgent: request.headers.get("user-agent"),
  });
  if (!result.ok) return errorResponse(result.status, result.error);

  const response = NextResponse.json({ user: result.data.user }, { headers: { "Cache-Control": "no-store" } });
  setSessionCookies(response, result.data.tokens);
  return response;
}

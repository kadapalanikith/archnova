import { NextResponse, type NextRequest } from "next/server";
import { callApi } from "@/lib/server/backend";
import { checkOrigin, errorResponse, pick, readJson } from "@/lib/server/route-helpers";

/** Always 202 for a well-formed request, whether or not the email has an account. */
export async function POST(request: NextRequest) {
  const blocked = checkOrigin(request);
  if (blocked) return blocked;
  const body = await readJson(request);
  if (body instanceof NextResponse) return body;
  const result = await callApi("/auth/password-reset/request", { method: "POST", body: pick(body, ["email"]) });
  if (!result.ok) return errorResponse(result.status, result.error);
  return new NextResponse(null, { status: 202 });
}

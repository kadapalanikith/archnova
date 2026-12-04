import { NextResponse, type NextRequest } from "next/server";
import { callApi } from "@/lib/server/backend";
import { checkOrigin, errorResponse, pick, readJson } from "@/lib/server/route-helpers";

export async function POST(request: NextRequest) {
  const blocked = checkOrigin(request);
  if (blocked) return blocked;
  const body = await readJson(request);
  if (body instanceof NextResponse) return body;
  const result = await callApi<{ received: boolean }>("/contact", {
    method: "POST",
    body: pick(body, ["name", "email", "topic", "message", "website"]),
    userAgent: request.headers.get("user-agent"),
  });
  if (!result.ok) return errorResponse(result.status, result.error);
  return NextResponse.json(result.data, { status: 202 });
}

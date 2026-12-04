import { NextResponse, type NextRequest } from "next/server";
import type { ApiError } from "./backend";

/**
 * Cross-site request protection for state-changing routes: the browser's
 * Origin header must match this site. (Cookies are SameSite as well.)
 */
export function checkOrigin(request: NextRequest): NextResponse | null {
  const origin = request.headers.get("origin");
  const host = request.headers.get("x-forwarded-host") ?? request.headers.get("host");
  if (!origin || !host) return errorResponse(403, { code: "forbidden_origin", message: "Request origin not allowed." });
  try {
    if (new URL(origin).host === host) return null;
  } catch {
    // fall through
  }
  return errorResponse(403, { code: "forbidden_origin", message: "Request origin not allowed." });
}

export function errorResponse(status: number, error: ApiError): NextResponse {
  return NextResponse.json({ error }, { status, headers: { "Cache-Control": "no-store" } });
}

/** Reads a JSON object body, limited to 16 KiB. */
export async function readJson(request: NextRequest): Promise<Record<string, unknown> | NextResponse> {
  const text = await request.text();
  if (text.length > 16_384) return errorResponse(413, { code: "payload_too_large", message: "Request is too large." });
  try {
    const value: unknown = JSON.parse(text);
    if (value && typeof value === "object" && !Array.isArray(value)) return value as Record<string, unknown>;
  } catch {
    // fall through
  }
  return errorResponse(400, { code: "invalid_json", message: "Request body must be a JSON object." });
}

/** Copies only the listed string fields, so callers cannot smuggle extra keys to the API. */
export function pick(body: Record<string, unknown>, keys: string[]): Record<string, string> {
  const out: Record<string, string> = {};
  for (const key of keys) {
    const value = body[key];
    if (typeof value === "string") out[key] = value;
  }
  return out;
}

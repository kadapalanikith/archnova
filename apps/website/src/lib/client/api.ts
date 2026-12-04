/** Browser-side calls to this site's own /api routes (never to the API directly). */

export type ApiErrorBody = { code: string; message: string; details?: { loc: string[]; message: string; type: string }[] };

export type Result<T> = { ok: true; status: number; data: T } | { ok: false; status: number; error: ApiErrorBody };

export async function request<T>(url: string, init: { method?: string; body?: unknown } = {}): Promise<Result<T>> {
  try {
    const response = await fetch(url, {
      method: init.method ?? (init.body === undefined ? "GET" : "POST"),
      headers: init.body === undefined ? undefined : { "Content-Type": "application/json" },
      body: init.body === undefined ? undefined : JSON.stringify(init.body),
      credentials: "same-origin",
      cache: "no-store",
    });
    const payload: unknown = response.status === 204 || response.status === 202 ? null : await response.json().catch(() => null);
    if (response.ok) return { ok: true, status: response.status, data: payload as T };
    const error = (payload as { error?: ApiErrorBody } | null)?.error;
    return { ok: false, status: response.status, error: error ?? { code: "unexpected_response", message: "Something went wrong. Please try again." } };
  } catch {
    return { ok: false, status: 0, error: { code: "network_error", message: "Could not connect. Check your connection and try again." } };
  }
}

const FIELD_MESSAGES: Record<string, Partial<Record<string, string>>> = {
  email: { _: "Enter a valid email address." },
  password: { missing: "Enter your password.", string_too_short: "Use at least 10 characters.", string_too_long: "Use at most 128 characters." },
  newPassword: { missing: "Enter a new password.", string_too_short: "Use at least 10 characters.", string_too_long: "Use at most 128 characters." },
  displayName: { missing: "Enter your name.", string_too_short: "Enter your name.", string_too_long: "Use at most 80 characters." },
  name: { _: "Enter your name (up to 80 characters)." },
  message: { string_too_short: "Write at least 10 characters.", string_too_long: "Keep it under 5,000 characters." },
  topic: { _: "Choose a topic." },
};

/** Maps a 422 response from the API to per-field messages. */
export function fieldErrors(error: ApiErrorBody): Record<string, string> {
  const out: Record<string, string> = {};
  for (const d of error.details ?? []) {
    const field = d.loc[d.loc.length - 1];
    if (!field || out[field]) continue;
    const map = FIELD_MESSAGES[field];
    out[field] = map?.[d.type] ?? map?._ ?? d.message.replace(/^Value error, /, "");
  }
  return out;
}

/** A sentence for errors that are not tied to one field. */
export function formMessage(error: ApiErrorBody): string {
  switch (error.code) {
    case "validation_error":
      return "Please correct the highlighted fields.";
    case "invalid_credentials":
      return "That email and password do not match an account.";
    case "email_taken":
      return "An account already uses this email address.";
    case "invalid_reset_token":
      return "This reset link is invalid or has expired. Request a new one.";
    case "forbidden_origin":
      return "This request was blocked. Reload the page and try again.";
    default:
      return error.message;
  }
}

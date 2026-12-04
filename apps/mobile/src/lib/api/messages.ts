/** Turns API errors into sentences and per-field messages for forms. */
import { ApiRequestError } from "./client";

export function errorMessage(error: unknown): string {
  if (!(error instanceof ApiRequestError)) return "Something went wrong. Please try again.";
  switch (error.code) {
    case "validation_error":
      return "Please correct the highlighted fields.";
    case "invalid_credentials":
      return "That email and password do not match an account.";
    case "email_taken":
      return "An account already uses this email address.";
    case "version_conflict":
      return "This project was changed elsewhere (another tab or device). Reload to see the latest version, then try again.";
    case "invalid_design":
      return `The design was rejected: ${error.details[0]?.message ?? error.message}`;
    case "not_found":
      return "This project no longer exists, or you do not have access to it.";
    case "session_expired":
    case "session_ended":
      return "Your session has ended. Please sign in again.";
    default:
      return error.message || "Something went wrong. Please try again.";
  }
}

/** Maps a 422 response's details to the last path segment of each field. */
export function fieldErrors(error: unknown): Record<string, string> {
  const out: Record<string, string> = {};
  if (!(error instanceof ApiRequestError) || error.code !== "validation_error") return out;
  for (const detail of error.details) {
    const loc = detail.loc.filter((part) => part !== "body").map(String);
    const key = loc.join(".");
    if (key && !out[key]) out[key] = detail.message.replace(/^Value error, /, "");
  }
  return out;
}

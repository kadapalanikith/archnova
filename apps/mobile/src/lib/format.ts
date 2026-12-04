/** Dates and labels shown in the app. */
import type { ProjectStatus, VersionSource } from "@archnova/shared-types";

const dateTime = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
const dateOnly = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric" });

export const formatDateTime = (iso: string) => dateTime.format(new Date(iso));
export const formatDate = (iso: string) => dateOnly.format(new Date(iso));

/** "just now", "5 minutes ago", "3 days ago", then the date. */
export function relativeTime(iso: string, now: number = Date.now()): string {
  const seconds = Math.round((now - Date.parse(iso)) / 1000);
  if (seconds < 45) return "just now";
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes} minute${minutes === 1 ? "" : "s"} ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours} hour${hours === 1 ? "" : "s"} ago`;
  const days = Math.round(hours / 24);
  if (days < 14) return `${days} day${days === 1 ? "" : "s"} ago`;
  return formatDate(iso);
}

export const STATUS_LABEL: Record<ProjectStatus, string> = { draft: "Draft", active: "Active", archived: "Archived" };

export const SOURCE_LABEL: Record<VersionSource, string> = {
  manual: "Saved manually",
  generator: "Generated",
  assistant: "Assistant edit",
  import: "Imported",
  restore: "Restored",
  duplicate: "Duplicated",
};

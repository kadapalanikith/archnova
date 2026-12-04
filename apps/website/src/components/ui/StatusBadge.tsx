import { cn } from "@/lib/cn";
import type { Status } from "@/content/capabilities";

const styles: Record<Status, { label: string; dot: string; text: string }> = {
  available: { label: "Available", dot: "bg-sage", text: "text-sage" },
  "in-development": { label: "In development", dot: "bg-accent", text: "text-accent-deep" },
  planned: { label: "Planned", dot: "border border-graphite bg-transparent", text: "text-graphite" },
};

/** Honest availability label. Every capability on the site carries one. */
export function StatusBadge({ status, className, tone = "paper" }: { status: Status; className?: string; tone?: "paper" | "night" }) {
  const s = styles[status];
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 font-mono text-[11px] font-medium uppercase tracking-[0.12em]",
        tone === "night" ? "text-night-muted" : s.text,
        className,
      )}
    >
      <span aria-hidden className={cn("size-1.5 rounded-full", s.dot)} />
      {s.label}
    </span>
  );
}

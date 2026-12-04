import { cn } from "@/lib/cn";

/**
 * Frames a drawing like an architectural sheet: hairline border, corner
 * registration ticks and a title block. Purely presentational.
 */
export function SheetFrame({
  children,
  title,
  sheet,
  scale,
  note,
  tone = "paper",
  className,
}: {
  children: React.ReactNode;
  title: string;
  sheet: string;
  scale?: string;
  note?: string;
  tone?: "paper" | "night";
  className?: string;
}) {
  const line = tone === "night" ? "border-night-line" : "border-rule-strong";
  const muted = tone === "night" ? "text-night-muted" : "text-graphite";
  const strong = tone === "night" ? "text-night-text" : "text-ink";
  return (
    <figure className={cn("relative border", line, tone === "night" ? "bg-night-soft/40" : "bg-paper-raised", className)}>
      {["-left-px -top-px border-l-2 border-t-2", "-right-px -top-px border-r-2 border-t-2", "-left-px -bottom-px border-l-2 border-b-2", "-right-px -bottom-px border-r-2 border-b-2"].map((pos) => (
        <span key={pos} aria-hidden className={cn("pointer-events-none absolute size-3", pos, tone === "night" ? "border-night-text" : "border-ink")} />
      ))}
      <div className="p-4 sm:p-6">{children}</div>
      <figcaption className={cn("grid grid-cols-[1fr_auto] border-t font-mono text-[10.5px] uppercase tracking-[0.12em] sm:grid-cols-[1fr_auto_auto]", line)}>
        <span className={cn("px-4 py-2.5", strong)}>{title}</span>
        {scale ? <span className={cn("hidden border-l px-4 py-2.5 sm:block", line, muted)}>{scale}</span> : null}
        <span className={cn("border-l px-4 py-2.5", line, strong)}>{sheet}</span>
        {note ? <span className={cn("col-span-full border-t px-4 py-2.5 normal-case tracking-normal", line, muted)}>{note}</span> : null}
      </figcaption>
    </figure>
  );
}

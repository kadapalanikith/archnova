import { cn } from "@/lib/cn";

/** Small mono label, as on a drawing's title block. Optional sheet-style index. */
export function Eyebrow({
  index,
  children,
  tone = "default",
  className,
}: {
  index?: string;
  children: React.ReactNode;
  tone?: "default" | "night" | "accent";
  className?: string;
}) {
  return (
    <p
      className={cn(
        "flex items-center gap-3 font-mono text-[11px] font-medium uppercase tracking-[0.16em]",
        tone === "night" ? "text-night-muted" : tone === "accent" ? "text-accent-deep" : "text-graphite",
        className,
      )}
    >
      {index ? (
        <>
          <span className={tone === "night" ? "text-night-text" : "text-ink"}>{index}</span>
          <span aria-hidden className={cn("h-px w-8", tone === "night" ? "bg-night-line" : "bg-rule-strong")} />
        </>
      ) : null}
      <span>{children}</span>
    </p>
  );
}

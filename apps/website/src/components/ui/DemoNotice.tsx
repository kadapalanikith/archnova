import { cn } from "@/lib/cn";

/** Marks demonstration content. Used wherever data is illustrative rather than live. */
export function DemoNotice({ children, className, tone = "paper" }: { children: React.ReactNode; className?: string; tone?: "paper" | "night" }) {
  return (
    <p
      className={cn(
        "flex items-start gap-2 font-mono text-[11px] leading-relaxed tracking-wide",
        tone === "night" ? "text-night-muted" : "text-graphite",
        className,
      )}
    >
      <span
        aria-hidden
        className={cn(
          "mt-px shrink-0 border px-1 text-[10px] font-medium uppercase tracking-[0.14em]",
          tone === "night" ? "border-night-line text-night-text" : "border-rule-strong text-ink",
        )}
      >
        Demo
      </span>
      <span>{children}</span>
    </p>
  );
}

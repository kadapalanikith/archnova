import Link from "next/link";
import { cn } from "@/lib/cn";

/** Mark: a plan square with a north tick — the two things every design starts from. */
export function LogoMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 28 28" aria-hidden className={cn("size-7", className)}>
      <rect x="3.5" y="6.5" width="21" height="18" fill="none" stroke="currentColor" strokeWidth="1.6" />
      <path d="M3.5 15.5h9v9" fill="none" stroke="currentColor" strokeWidth="1.6" />
      <path d="M19 1.5v8" stroke="var(--color-accent)" strokeWidth="1.6" />
      <path d="M16.6 4.2 19 1.5l2.4 2.7" fill="none" stroke="var(--color-accent)" strokeWidth="1.6" />
    </svg>
  );
}

export function Logo({ className, tone = "paper" }: { className?: string; tone?: "paper" | "night" }) {
  return (
    <Link
      href="/"
      className={cn("inline-flex items-center gap-2.5", tone === "night" ? "text-night-text" : "text-ink", className)}
      aria-label="ArchNova home"
    >
      <LogoMark />
      <span className="font-display text-[1.6rem] leading-none tracking-[-0.01em]">ArchNova</span>
    </Link>
  );
}

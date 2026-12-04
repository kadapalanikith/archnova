import Link from "next/link";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { capabilities, type Capability } from "@/content/capabilities";
import { cn } from "@/lib/cn";

/** Ruled list of capabilities with their honest status — a schedule, not a card grid. */
export function CapabilityList({ items = capabilities, detailed = false, className }: { items?: Capability[]; detailed?: boolean; className?: string }) {
  return (
    <ul className={cn("border-t border-ink", className)}>
      {items.map((c, i) => (
        <li key={c.id} className="grid gap-x-8 gap-y-2 border-b border-rule py-6 md:grid-cols-12 md:items-baseline">
          <span className="font-mono text-[12px] text-graphite md:col-span-1">{String(i + 1).padStart(2, "0")}</span>
          <h3 className="font-display text-[1.65rem] leading-tight text-ink md:col-span-4">
            {c.href ? (
              <Link href={c.href} className="hover:underline hover:decoration-accent hover:underline-offset-4">
                {c.name}
              </Link>
            ) : (
              c.name
            )}
          </h3>
          <p className="text-[15px] leading-relaxed text-ink-soft md:col-span-5">
            {c.summary}
            {detailed ? <span className="mt-1.5 block text-graphite">{c.detail}</span> : null}
          </p>
          <span className="md:col-span-2 md:text-right">
            <StatusBadge status={c.status} />
          </span>
        </li>
      ))}
    </ul>
  );
}

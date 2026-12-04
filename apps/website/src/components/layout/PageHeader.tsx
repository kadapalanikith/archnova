import { Container } from "@/components/ui/Container";
import { Eyebrow } from "@/components/ui/Eyebrow";
import { cn } from "@/lib/cn";

/** Opening band for inner pages. */
export function PageHeader({ eyebrow, title, lead, children, className }: { eyebrow: string; title: React.ReactNode; lead?: React.ReactNode; children?: React.ReactNode; className?: string }) {
  return (
    <header className={cn("border-b border-rule bg-drafting", className)}>
      <Container className="py-16 sm:py-20 lg:py-24">
        <Eyebrow>{eyebrow}</Eyebrow>
        <h1 className="mt-6 max-w-4xl font-display text-[2.9rem] leading-[1] tracking-[-0.015em] text-ink sm:text-6xl lg:text-[5rem]">{title}</h1>
        {lead ? <p className="mt-7 max-w-2xl text-lg leading-relaxed text-ink-soft">{lead}</p> : null}
        {children}
      </Container>
    </header>
  );
}

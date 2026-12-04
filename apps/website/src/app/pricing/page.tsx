import type { Metadata } from "next";
import { PageHeader } from "@/components/layout/PageHeader";
import { CtaBand } from "@/components/sections/CtaBand";
import { ButtonLink } from "@/components/ui/Button";
import { Container } from "@/components/ui/Container";
import { plans } from "@/content/pricing";

export const metadata: Metadata = {
  title: "Pricing",
  description: "ArchNova is free during early access. Paid plans have not been decided and will be announced before anything is charged.",
  alternates: { canonical: "/pricing" },
};

export default function PricingPage() {
  return (
    <>
      <PageHeader
        eyebrow="Pricing"
        title="Free while we build it."
        lead="Early access costs nothing and needs no card. Paid plans have not been decided; we will announce them, with notice, before anything is charged."
      />
      <Container className="py-16 lg:py-24">
        <div className="grid gap-px border border-rule bg-rule lg:grid-cols-2">
          {plans.map((p) => (
            <section key={p.name} aria-labelledby={`plan-${p.name}`} className="flex flex-col bg-paper p-8 sm:p-10">
              <div className="flex items-baseline justify-between gap-4">
                <h2 id={`plan-${p.name}`} className="font-mono text-[12px] uppercase tracking-[0.14em] text-ink">
                  {p.name}
                </h2>
                {p.current ? <span className="bg-ink px-2 py-0.5 font-mono text-[11px] uppercase tracking-[0.12em] text-paper">Open now</span> : null}
              </div>
              <p className="mt-6 font-display text-6xl leading-none text-ink">{p.price}</p>
              <p className="mt-2 font-mono text-[12px] text-graphite">{p.priceNote}</p>
              <p className="mt-6 text-[16px] leading-relaxed text-ink-soft">{p.description}</p>
              <ul className="mt-6 flex-1 space-y-3 border-t border-rule pt-6">
                {p.includes.map((item) => (
                  <li key={item} className="grid grid-cols-[1.5rem_1fr] text-[15px] text-ink-soft">
                    <span aria-hidden className="text-sage">
                      ✓
                    </span>
                    {item}
                  </li>
                ))}
              </ul>
              <ButtonLink href={p.cta.href} variant={p.current ? "primary" : "secondary"} size="lg" className="mt-10 self-start" arrow={p.current}>
                {p.cta.label}
              </ButtonLink>
            </section>
          ))}
        </div>
        <div className="mt-16 grid gap-10 md:grid-cols-3">
          {[
            ["What happens when paid plans arrive?", "You will be told by email before any change. Nothing you made in early access will be deleted or locked without notice."],
            ["Do I need a card?", "No. Early access asks only for your name, email address and a password."],
            ["Is there a team or business plan?", "Not yet. If you prepare plans for clients, tell us what you would need through the contact page."],
          ].map(([q, a]) => (
            <div key={q} className="border-t border-ink pt-4">
              <h3 className="font-display text-[1.5rem] leading-tight text-ink">{q}</h3>
              <p className="mt-3 text-[15px] leading-relaxed text-ink-soft">{a}</p>
            </div>
          ))}
        </div>
      </Container>
      <CtaBand />
    </>
  );
}

import type { Metadata } from "next";
import { PageHeader } from "@/components/layout/PageHeader";
import { CtaBand } from "@/components/sections/CtaBand";
import { Container } from "@/components/ui/Container";
import { faqGroups } from "@/content/faq";

export const metadata: Metadata = {
  title: "FAQ",
  description: "Answers about ArchNova: what it can do today, how AI is used, Vastu guidance, safety, approvals, pricing and your data.",
  alternates: { canonical: "/faq" },
};

const jsonLd = {
  "@context": "https://schema.org",
  "@type": "FAQPage",
  mainEntity: faqGroups.flatMap((g) => g.items).map((f) => ({ "@type": "Question", name: f.q, acceptedAnswer: { "@type": "Answer", text: f.a } })),
};

export default function FaqPage() {
  return (
    <>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }} />
      <PageHeader eyebrow="FAQ" title="Questions, answered plainly." lead="If yours is not here, ask us through the contact page." />
      <Container className="py-16 lg:py-24">
        <div className="grid gap-16">
          {faqGroups.map((g, gi) => (
            <section key={g.title} aria-labelledby={`faq-${gi}`} className="grid gap-6 lg:grid-cols-12 lg:gap-12">
              <h2 id={`faq-${gi}`} className="font-display text-[2rem] leading-tight text-ink lg:col-span-4">
                {g.title}
              </h2>
              <div className="border-t border-ink lg:col-span-8">
                {g.items.map((f) => (
                  <details key={f.q} className="group border-b border-rule">
                    <summary className="flex cursor-pointer list-none items-start justify-between gap-6 py-5 text-[17px] font-medium text-ink [&::-webkit-details-marker]:hidden">
                      {f.q}
                      <span aria-hidden className="mt-1 font-mono text-graphite transition-transform group-open:rotate-45">
                        +
                      </span>
                    </summary>
                    <p className="max-w-[62ch] pb-6 text-[15px] leading-relaxed text-ink-soft">{f.a}</p>
                  </details>
                ))}
              </div>
            </section>
          ))}
        </div>
      </Container>
      <CtaBand />
    </>
  );
}

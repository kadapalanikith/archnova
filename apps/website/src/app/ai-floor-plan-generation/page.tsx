import type { Metadata } from "next";
import { GenerationSequence } from "@/components/demos/GenerationSequence";
import { PageHeader } from "@/components/layout/PageHeader";
import { CtaBand } from "@/components/sections/CtaBand";
import { FactList } from "@/components/sections/FactList";
import { Container } from "@/components/ui/Container";
import { SectionHeading } from "@/components/ui/SectionHeading";
import { StatusBadge } from "@/components/ui/StatusBadge";

export const metadata: Metadata = {
  title: "AI floor-plan generation",
  description: "How ArchNova will generate floor plans: a constraint solver works inside your plot and setbacks, AI interprets your brief, and every layout is validated.",
  alternates: { canonical: "/ai-floor-plan-generation" },
};

export default function GenerationPage() {
  return (
    <>
      <PageHeader
        eyebrow="AI floor-plan generation"
        title="Layouts computed from your plot, not imagined."
        lead="ArchNova’s generator is planned. This page explains how it is designed to work, and replays its steps on a sample so you can see what each one does."
      >
        <StatusBadge status="planned" className="mt-8" />
      </PageHeader>

      <section className="py-16 lg:py-24">
        <Container>
          <SectionHeading index="01" eyebrow="The sequence" title="Five steps, each one checked." align="stack" />
          <div className="mt-12">
            <GenerationSequence />
          </div>
        </Container>
      </section>

      <section className="border-t border-rule bg-paper-raised py-16 lg:py-24">
        <Container>
          <SectionHeading
            index="02"
            eyebrow="Division of labour"
            title="What the AI does — and what it is never allowed to do."
            lead="Language models are good at understanding what you mean and bad at arithmetic. So they interpret; geometry decides."
          />
          <div className="mt-12 grid gap-px bg-rule md:grid-cols-2">
            <div className="bg-paper-raised p-8">
              <h3 className="font-mono text-[12px] uppercase tracking-[0.14em] text-sage">AI does</h3>
              <ul className="mt-5 space-y-3 text-[15px] text-ink-soft">
                <li>Turns “3BHK with a pooja room and parking” into a structured brief</li>
                <li>Asks you when something is ambiguous or conflicting</li>
                <li>Suggests which alternatives fit your stated priorities</li>
                <li>Explains why a layout or a change was rejected</li>
              </ul>
            </div>
            <div className="bg-paper-raised p-8">
              <h3 className="font-mono text-[12px] uppercase tracking-[0.14em] text-accent-deep">AI never</h3>
              <ul className="mt-5 space-y-3 text-[15px] text-ink-soft">
                <li>Supplies a dimension or coordinate on its own</li>
                <li>Saves a design that has not passed validation</li>
                <li>Overrides a setback, structural or regulatory constraint</li>
                <li>Changes your design without your approval</li>
              </ul>
            </div>
          </div>
        </Container>
      </section>

      <section className="py-16 lg:py-24">
        <Container>
          <SectionHeading index="03" eyebrow="Validation" title="What every generated layout must pass." align="stack" />
          <div className="mt-12">
            <FactList
              columns={3}
              items={[
                { term: "Inside the buildable area", text: "No part of the building enters a setback." },
                { term: "No overlaps", text: "Rooms do not overlap, and walls meet cleanly." },
                { term: "Everything reachable", text: "Every room can be reached from the entrance through doors or passages." },
                { term: "Openings fit", text: "Every door and window fits within its wall and does not clash with another." },
                { term: "Light and air", text: "Habitable rooms have an outside window; wet areas can be ventilated." },
                { term: "Stairs connect", text: "Stairs on one floor land in a matching space on the next." },
              ]}
            />
          </div>
          <p className="mt-10 max-w-2xl text-[15px] leading-relaxed text-graphite">
            Validation checks the design against the rules ArchNova knows. It is not a structural analysis and not a regulatory approval.
          </p>
        </Container>
      </section>
      <CtaBand title="Be first to try the generator." />
    </>
  );
}

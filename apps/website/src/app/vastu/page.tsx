import type { Metadata } from "next";
import { VastuDemo } from "@/components/demos/VastuDemo";
import { PageHeader } from "@/components/layout/PageHeader";
import { CtaBand } from "@/components/sections/CtaBand";
import { FactList } from "@/components/sections/FactList";
import { Container } from "@/components/ui/Container";
import { SectionHeading } from "@/components/ui/SectionHeading";
import { StatusBadge } from "@/components/ui/StatusBadge";

export const metadata: Metadata = {
  title: "Vastu intelligence",
  description: "Optional, advisory Vastu guidance in ArchNova: direction-aware, with a cited source for every rule, and never at the expense of safety or regulations.",
  alternates: { canonical: "/vastu" },
};

export default function VastuPage() {
  return (
    <>
      <PageHeader
        eyebrow="Vastu intelligence"
        title="Respect for tradition. Honesty about sources."
        lead="Vastu Shastra is a traditional system of design principles, and practitioners interpret it differently. ArchNova treats it as optional guidance you can switch on — never as a requirement, and never above safety."
      >
        <StatusBadge status="planned" className="mt-8" />
      </PageHeader>

      <section className="bg-sage-wash/50 py-16 lg:py-24">
        <Container>
          <SectionHeading index="01" eyebrow="The foundation" title="Every room, in its true direction." lead="Guidance starts with geometry: the plot’s true orientation divides the plan into nine zones. Try changing the orientation." />
          <div className="mt-12">
            <VastuDemo />
          </div>
        </Container>
      </section>

      <section className="py-16 lg:py-24">
        <Container>
          <SectionHeading index="02" eyebrow="Our commitments" title="How guidance will work." align="stack" />
          <div className="mt-12">
            <FactList
              columns={3}
              items={[
                { term: "Optional", text: "Off unless you turn it on. Your design is complete without it." },
                { term: "Sourced", text: "Every rule will cite the text or practitioner guidance it comes from, so you can judge it yourself." },
                { term: "Reviewed", text: "The rule set is being compiled and will be reviewed before it is released. No rules are shown until then." },
                { term: "Advisory", text: "Guidance is shown as suggestions with reasons, never as a pass or fail of your home." },
                { term: "Safety first", text: "Never overrides structural safety, building regulations, ventilation, daylight or accessibility." },
                { term: "Your choice", text: "Different traditions disagree. Where they do, ArchNova will say so rather than pick one silently." },
              ]}
            />
          </div>
        </Container>
      </section>
      <CtaBand title="Plan with tradition, build with care." />
    </>
  );
}

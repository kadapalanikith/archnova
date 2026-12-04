import type { Metadata } from "next";
import { PageHeader } from "@/components/layout/PageHeader";
import { CapabilityList } from "@/components/sections/CapabilityList";
import { CtaBand } from "@/components/sections/CtaBand";
import { FactList } from "@/components/sections/FactList";
import { Container } from "@/components/ui/Container";
import { SectionHeading } from "@/components/ui/SectionHeading";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { capabilities } from "@/content/capabilities";

export const metadata: Metadata = {
  title: "Features",
  description: "Every ArchNova capability with its current status: what you can use today, what is in development and what is planned.",
  alternates: { canonical: "/features" },
};

const groups = [
  { status: "available" as const, title: "Available now" },
  { status: "in-development" as const, title: "In development" },
  { status: "planned" as const, title: "Planned" },
];

export default function FeaturesPage() {
  return (
    <>
      <PageHeader
        eyebrow="Features"
        title="Everything ArchNova does — and its status."
        lead="ArchNova is in early access. Each capability below is labelled: available means you can use it today, in development means part of it is built and tested, planned means it is designed but not built."
      >
        <div className="mt-10 flex flex-wrap gap-x-8 gap-y-3">
          {groups.map((g) => (
            <StatusBadge key={g.status} status={g.status} />
          ))}
        </div>
      </PageHeader>

      {groups.map((g, i) => {
        const items = capabilities.filter((c) => c.status === g.status);
        return (
          <section key={g.status} className={i % 2 ? "bg-paper-raised py-16 lg:py-20" : "py-16 lg:py-20"}>
            <Container>
              <SectionHeading index={`0${i + 1}`} eyebrow="Status" title={g.title} align="stack" />
              <CapabilityList items={items} detailed className="mt-10" />
            </Container>
          </section>
        );
      })}

      <section className="border-t border-rule py-16 lg:py-24">
        <Container>
          <SectionHeading index="04" eyebrow="Principles" title="How every feature is built." align="stack" />
          <div className="mt-12">
            <FactList
              columns={3}
              items={[
                { term: "One source of truth", text: "Designs are stored in one versioned, validated format. Plans, 3D views and exports are all generated from it." },
                { term: "Computed, not guessed", text: "Dimensions come from geometry and constraints. AI never supplies a measurement on its own." },
                { term: "Refuse rather than break", text: "A change that would create overlapping rooms, a blocked door or a setback breach is refused with the reason." },
                { term: "Nothing is overwritten", text: "Saved versions are immutable. Restoring an old one creates a new version." },
                { term: "Private by default", text: "Projects are visible only to their owner. Requests for someone else’s project return “not found”." },
                { term: "Advice, not approval", text: "ArchNova does not replace an architect, an engineer or your building authority’s approval." },
              ]}
            />
          </div>
        </Container>
      </section>
      <CtaBand />
    </>
  );
}

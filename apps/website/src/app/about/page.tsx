import type { Metadata } from "next";
import Link from "next/link";
import { PageHeader } from "@/components/layout/PageHeader";
import { CtaBand } from "@/components/sections/CtaBand";
import { FactList } from "@/components/sections/FactList";
import { Prose } from "@/components/sections/Prose";
import { Container } from "@/components/ui/Container";
import { SectionHeading } from "@/components/ui/SectionHeading";

export const metadata: Metadata = {
  title: "About",
  description: "Why ArchNova exists, what it believes about AI in architecture, and where it is today.",
  alternates: { canonical: "/about" },
};

export default function AboutPage() {
  return (
    <>
      <PageHeader eyebrow="About" title="Good homes start with a good plan. Most people never get to explore one." />
      <Container className="grid gap-12 py-16 lg:grid-cols-12 lg:py-24">
        <div className="lg:col-span-4">
          <p className="font-mono text-[12px] uppercase tracking-[0.14em] text-graphite">Why ArchNova</p>
        </div>
        <Prose className="lg:col-span-8">
          <p>
            Building a home is one of the largest decisions a family makes, and the plan is where most of it is decided: where light falls, how rooms connect, what the plot allows. Yet the people who will live in a house often see only one or two layouts before construction begins.
          </p>
          <p>
            ArchNova is being built so that anyone can explore many well-formed options for their own plot — dimensioned, checked, viewable in 3D — and arrive at an architect’s or engineer’s table with a clear idea of what they want.
          </p>
          <p>
            We use AI where it helps: understanding a brief written in everyday language, and explaining trade-offs. We do not let it guess geometry. Plans are computed, validated and stored as structured data, so they can be measured, edited and trusted.
          </p>
        </Prose>
      </Container>

      <section className="border-t border-rule bg-paper-raised py-16 lg:py-24">
        <Container>
          <SectionHeading index="01" eyebrow="What we believe" title="Principles we will not trade away." align="stack" />
          <div className="mt-12">
            <FactList
              columns={3}
              items={[
                { term: "Safety over convenience", text: "No feature, AI or Vastu guidance included, may compromise structural safety or regulations." },
                { term: "Honesty about status", text: "We label what is built and what is not. We do not publish invented testimonials or numbers." },
                { term: "Respect for tradition", text: "Vastu is offered as optional guidance with traceable sources, not as fact or obligation." },
                { term: "Professionals stay central", text: "ArchNova prepares you for a conversation with an architect and an engineer; it does not replace them." },
                { term: "Your design is yours", text: "Private by default, never overwritten, and exportable." },
                { term: "Built in the open", text: "Progress is reported as it happens, including what is not working yet." },
              ]}
            />
          </div>
        </Container>
      </section>

      <section className="py-16 lg:py-24">
        <Container className="grid gap-12 lg:grid-cols-12">
          <div className="lg:col-span-4">
            <p className="font-mono text-[12px] uppercase tracking-[0.14em] text-graphite">Where we are</p>
          </div>
          <Prose className="lg:col-span-8">
            <p>
              ArchNova is in <strong>early access</strong>. Accounts and sign-in are available now. The service that stores projects, validates plots and keeps an immutable version history is built and tested. The plan generator, 2D editor, 3D view, Vastu guidance and the design assistant are next. The <Link href="/features">features page</Link> shows the current status of each.
            </p>
            <p>
              If you are planning a home, or you design homes for others, we would like to hear what would help. <Link href="/contact">Get in touch</Link>.
            </p>
          </Prose>
        </Container>
      </section>
      <CtaBand />
    </>
  );
}

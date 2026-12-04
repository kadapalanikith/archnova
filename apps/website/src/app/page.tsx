import type { Metadata } from "next";
import Link from "next/link";
import { AssistantDemo } from "@/components/demos/AssistantDemo";
import { GenerationSequence } from "@/components/demos/GenerationSequence";
import { ModelShowcase } from "@/components/demos/ModelShowcase";
import { VastuDemo } from "@/components/demos/VastuDemo";
import { PlanDrawing } from "@/components/plan/PlanDrawing";
import { CapabilityList } from "@/components/sections/CapabilityList";
import { CtaBand } from "@/components/sections/CtaBand";
import { HeroVisual } from "@/components/sections/HeroVisual";
import { ButtonLink } from "@/components/ui/Button";
import { Container } from "@/components/ui/Container";
import { DemoNotice } from "@/components/ui/DemoNotice";
import { Eyebrow } from "@/components/ui/Eyebrow";
import { SectionHeading } from "@/components/ui/SectionHeading";
import { SheetFrame } from "@/components/ui/SheetFrame";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { capabilities } from "@/content/capabilities";
import { plans } from "@/content/pricing";
import { sampleDesign, SAMPLE_NOTICE } from "@/content/sample-design";
import { site } from "@/content/site";
import { steps } from "@/content/steps";

export const metadata: Metadata = {
  title: { absolute: `${site.name} — ${site.tagline}` },
  alternates: { canonical: "/" },
};

const principles = [
  { term: "Geometry first", text: "Plans are stored as structured data — walls, rooms, openings in millimetres — not pictures. Every drawing and model comes from the same source." },
  { term: "AI that asks", text: "AI interprets your brief and your requests. It never invents a dimension, and anything ambiguous comes back to you as a question." },
  { term: "Validated, always", text: "Overlaps, access, setbacks and openings are checked before a plan reaches you. Invalid changes are refused with a reason." },
  { term: "You stay in control", text: "Every change is a preview you accept or reject. Every saved version is kept, and restoring one never overwrites another." },
];

export default function HomePage() {
  return (
    <>
      {/* Hero */}
      <section className="relative overflow-hidden bg-night text-night-text">
        <div aria-hidden className="absolute inset-0 bg-drafting-night opacity-70" />
        <Container className="relative grid gap-12 pb-16 pt-16 sm:pt-20 lg:grid-cols-12 lg:gap-8 lg:pb-24 lg:pt-24">
          <div className="lg:col-span-6 lg:pt-6">
            <Eyebrow tone="night">Early access · Residential design</Eyebrow>
            <h1 className="mt-7 font-display text-[3.2rem] leading-[0.95] tracking-[-0.02em] sm:text-7xl lg:text-[5.6rem]">
              Design the house <em className="text-[#e07a5f]">your plot</em> can hold.
            </h1>
            <p className="mt-8 max-w-xl text-lg leading-relaxed text-night-muted">
              Start from your plot’s dimensions, setbacks and orientation. ArchNova is being built to turn them into floor plans you can edit in 2D, see in 3D and check against optional Vastu guidance — with every dimension computed, never guessed.
            </p>
            <div className="mt-10 flex flex-wrap gap-3">
              <ButtonLink href="/signup" variant="night" size="lg" arrow>
                Join early access
              </ButtonLink>
              <ButtonLink href="/how-it-works" variant="night-outline" size="lg">
                How it works
              </ButtonLink>
            </div>
            <dl className="mt-14 grid max-w-xl grid-cols-3 border-t border-night-line pt-5 font-mono text-[12px]">
              {[
                ["Plot", "12.00 × 18.00 m"],
                ["Footprint", "9.00 × 12.00 m"],
                ["Floors", "G + 1"],
              ].map(([k, v]) => (
                <div key={k}>
                  <dt className="uppercase tracking-[0.14em] text-night-muted">{k}</dt>
                  <dd className="mt-1.5 text-night-text">{v}</dd>
                </div>
              ))}
            </dl>
          </div>
          <div className="lg:col-span-6">
            <HeroVisual />
            <DemoNotice tone="night" className="mt-5">
              {SAMPLE_NOTICE} Drawn live from structured design data.
            </DemoNotice>
          </div>
        </Container>
      </section>

      {/* Positioning */}
      <section className="border-b border-rule">
        <Container className="grid gap-12 py-20 lg:grid-cols-12 lg:py-28">
          <div className="lg:col-span-5">
            <Eyebrow index="01">What ArchNova is</Eyebrow>
            <p className="mt-6 font-display text-[2.1rem] leading-[1.1] text-ink sm:text-[2.6rem]">
              Not an image generator. A design tool that understands walls, rooms, doors and the plot they sit on.
            </p>
          </div>
          <dl className="grid gap-x-10 gap-y-10 sm:grid-cols-2 lg:col-span-7 lg:pt-14">
            {principles.map((p) => (
              <div key={p.term} className="border-t border-ink pt-4">
                <dt className="font-mono text-[12px] uppercase tracking-[0.14em] text-ink">{p.term}</dt>
                <dd className="mt-3 text-[15px] leading-relaxed text-ink-soft">{p.text}</dd>
              </div>
            ))}
          </dl>
        </Container>
      </section>

      {/* Generation */}
      <section className="py-20 lg:py-28">
        <Container>
          <SectionHeading
            index="02"
            eyebrow="AI floor-plan generation"
            title={<>From a plot to a plan, one checked step at a time.</>}
            lead={
              <>
                Generation works inside the limits of your site, then proves the result. <StatusBadge status="planned" className="ml-1 align-middle" />
              </>
            }
          />
          <div className="mt-14">
            <GenerationSequence />
          </div>
          <Link href="/ai-floor-plan-generation" className="mt-10 inline-block text-[15px] text-ink underline decoration-rule-strong underline-offset-[6px] hover:decoration-ink">
            How generation will work →
          </Link>
        </Container>
      </section>

      {/* 2D → 3D */}
      <section className="bg-night py-20 text-night-text lg:py-28">
        <Container>
          <SectionHeading
            index="03"
            tone="night"
            eyebrow="2D and 3D"
            title="One design. Drawn as a plan, built as a model."
            lead="The plan and the model are two views of the same data, so they can never disagree. Switch views, separate the floors, turn the building."
          />
          <div className="mt-14">
            <ModelShowcase />
          </div>
        </Container>
      </section>

      {/* Assistant */}
      <section className="border-b border-rule py-20 lg:py-28">
        <Container>
          <SectionHeading
            index="04"
            eyebrow="Change it in your own words"
            title="Ask for a change. See it checked before it happens."
            lead={
              <>
                Requests become specific operations on the design. Each is validated and previewed; impossible ones are refused with the reason. <StatusBadge status="planned" className="ml-1 align-middle" />
              </>
            }
          />
          <div className="mt-14">
            <AssistantDemo />
          </div>
        </Container>
      </section>

      {/* Vastu */}
      <section className="bg-sage-wash/50 py-20 lg:py-28">
        <Container>
          <SectionHeading
            index="05"
            eyebrow="Vastu intelligence"
            title="Optional guidance, grounded in direction — and in sources."
            lead={
              <>
                Vastu is advisory and off by default. It starts from geometry: which zone each room falls in for your plot’s true orientation. <StatusBadge status="planned" className="ml-1 align-middle" />
              </>
            }
          />
          <div className="mt-14">
            <VastuDemo />
          </div>
          <Link href="/vastu" className="mt-10 inline-block text-[15px] text-ink underline decoration-rule-strong underline-offset-[6px] hover:decoration-ink">
            Our approach to Vastu →
          </Link>
        </Container>
      </section>

      {/* How it works */}
      <section className="border-t border-rule py-20 lg:py-28">
        <Container className="grid gap-14 lg:grid-cols-12">
          <div className="lg:col-span-5">
            <SectionHeading index="06" eyebrow="How it works" align="stack" title="Five steps, from boundary to drawings." />
            <div className="mt-10 hidden lg:block">
              <SheetFrame title="Sample residence — first floor" sheet="A-102" scale="1:200">
                <PlanDrawing design={sampleDesign} level={1} title="First-floor plan of the sample residence" showDimensions={false} showAreas={false} className="w-full" />
              </SheetFrame>
            </div>
          </div>
          <ol className="lg:col-span-7">
            {steps.map((s, i) => (
              <li key={s.title} className="grid grid-cols-[3.5rem_1fr] gap-4 border-t border-rule py-7 first:border-ink">
                <span className="font-display text-4xl leading-none text-accent">{i + 1}</span>
                <div>
                  <div className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
                    <h3 className="font-display text-[1.75rem] leading-tight text-ink">{s.title}</h3>
                    <StatusBadge status={s.status} />
                  </div>
                  <p className="mt-2 max-w-xl text-[15px] leading-relaxed text-ink-soft">{s.text}</p>
                </div>
              </li>
            ))}
          </ol>
        </Container>
      </section>

      {/* Capabilities */}
      <section className="border-t border-rule bg-paper-raised py-20 lg:py-28">
        <Container>
          <SectionHeading
            index="07"
            eyebrow="Features and status"
            title="What is built, and what is next."
            lead="We label everything. If it says available, you can use it today."
          />
          <CapabilityList items={capabilities} className="mt-14" />
          <Link href="/features" className="mt-10 inline-block text-[15px] text-ink underline decoration-rule-strong underline-offset-[6px] hover:decoration-ink">
            All features in detail →
          </Link>
        </Container>
      </section>

      {/* Pricing preview */}
      <section className="border-t border-rule py-20 lg:py-28">
        <Container className="grid gap-12 lg:grid-cols-12">
          <div className="lg:col-span-5">
            <SectionHeading index="08" eyebrow="Pricing" align="stack" title="Free while we build it." lead="Paid plans have not been decided. They will be announced before anything is charged." />
            <ButtonLink href="/pricing" variant="ghost" className="mt-8">
              Pricing details
            </ButtonLink>
          </div>
          <div className="grid gap-px bg-rule sm:grid-cols-2 lg:col-span-7">
            {plans.map((p) => (
              <div key={p.name} className="flex flex-col bg-paper p-7">
                <p className="font-mono text-[12px] uppercase tracking-[0.14em] text-graphite">{p.name}</p>
                <p className="mt-4 font-display text-5xl text-ink">{p.price}</p>
                <p className="mt-1 font-mono text-[12px] text-graphite">{p.priceNote}</p>
                <p className="mt-5 flex-1 text-[15px] leading-relaxed text-ink-soft">{p.description}</p>
                <ButtonLink href={p.cta.href} variant={p.current ? "primary" : "secondary"} className="mt-7 self-start">
                  {p.cta.label}
                </ButtonLink>
              </div>
            ))}
          </div>
        </Container>
      </section>

      <CtaBand />
    </>
  );
}

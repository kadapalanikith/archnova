import type { Metadata } from "next";
import { PageHeader } from "@/components/layout/PageHeader";
import { PlanDrawing } from "@/components/plan/PlanDrawing";
import { CtaBand } from "@/components/sections/CtaBand";
import { Container } from "@/components/ui/Container";
import { DemoNotice } from "@/components/ui/DemoNotice";
import { SheetFrame } from "@/components/ui/SheetFrame";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { sampleDesign, SAMPLE_NOTICE } from "@/content/sample-design";
import { steps } from "@/content/steps";

export const metadata: Metadata = {
  title: "How it works",
  description: "From plot boundary to floor plans: the five steps of designing a home with ArchNova, and what each step checks.",
  alternates: { canonical: "/how-it-works" },
};

const details: string[][] = [
  ["Rectangular plots by width and depth, or any simple polygon by its corners", "Road edges, true-north orientation and per-edge setbacks", "Invalid shapes (self-crossing, too small) are rejected with a reason"],
  ["Room counts and sizes, floors, parking, budget range", "Optional preferences such as Vastu or an open kitchen", "Conflicting or impossible requirements are flagged before generation"],
  ["Rooms are placed by a solver, not drawn by a language model", "Walls, doors, windows and stairs are added and checked", "Alternatives are compared on area, circulation and daylight"],
  ["Edit rooms and openings directly with snapping and live dimensions", "Describe a change and preview it before accepting", "Undo, redo and a full version history"],
  ["Optional Vastu analysis with cited sources", "Export drawings for review", "Share a read-only link"],
];

export default function HowItWorksPage() {
  return (
    <>
      <PageHeader
        eyebrow="How it works"
        title="From the boundary of your plot to drawings you can discuss."
        lead="Five steps. Each one checks its result before the next begins. Statuses show what exists today."
      />
      <Container className="py-16 lg:py-24">
        <ol className="grid gap-0">
          {steps.map((s, i) => (
            <li key={s.title} className="grid gap-6 border-t border-ink py-10 lg:grid-cols-12 lg:gap-12">
              <div className="lg:col-span-1">
                <span className="font-display text-6xl leading-none text-accent">{i + 1}</span>
              </div>
              <div className="lg:col-span-5">
                <h2 className="font-display text-[2.2rem] leading-tight text-ink">{s.title}</h2>
                <StatusBadge status={s.status} className="mt-3" />
                <p className="mt-5 text-[16px] leading-relaxed text-ink-soft">{s.text}</p>
              </div>
              <ul className="space-y-3 lg:col-span-6 lg:pt-3">
                {details[i]!.map((d) => (
                  <li key={d} className="grid grid-cols-[1.5rem_1fr] border-b border-rule pb-3 text-[15px] text-ink-soft">
                    <span aria-hidden className="font-mono text-graphite">—</span>
                    {d}
                  </li>
                ))}
              </ul>
            </li>
          ))}
        </ol>
      </Container>

      <section className="border-t border-rule bg-paper-raised py-16 lg:py-24">
        <Container className="grid gap-12 lg:grid-cols-12">
          <div className="lg:col-span-5">
            <h2 className="font-display text-[2.6rem] leading-[1.05] text-ink">What you take away.</h2>
            <p className="mt-5 text-[16px] leading-relaxed text-ink-soft">
              Dimensioned plans for each floor and a 3D model, all from one design. Take them to a licensed architect and a structural engineer; they remain responsible for the design you build.
            </p>
          </div>
          <div className="lg:col-span-7">
            <SheetFrame title="Sample residence — ground floor" sheet="A-101" scale="1:100">
              <PlanDrawing design={sampleDesign} level={0} title="Dimensioned ground-floor plan of the sample residence" className="w-full" />
            </SheetFrame>
            <DemoNotice className="mt-4">{SAMPLE_NOTICE}</DemoNotice>
          </div>
        </Container>
      </section>
      <CtaBand />
    </>
  );
}

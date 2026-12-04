import type { Metadata } from "next";
import { ModelShowcase } from "@/components/demos/ModelShowcase";
import { PageHeader } from "@/components/layout/PageHeader";
import { PlanDrawing } from "@/components/plan/PlanDrawing";
import { CtaBand } from "@/components/sections/CtaBand";
import { FactList } from "@/components/sections/FactList";
import { Container } from "@/components/ui/Container";
import { DemoNotice } from "@/components/ui/DemoNotice";
import { SectionHeading } from "@/components/ui/SectionHeading";
import { SheetFrame } from "@/components/ui/SheetFrame";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { sampleDesign, SAMPLE_NOTICE } from "@/content/sample-design";

export const metadata: Metadata = {
  title: "2D and 3D design",
  description: "Edit your home as a dimensioned floor plan and review it as a 3D building — two views of one design, so they never disagree.",
  alternates: { canonical: "/2d-3d-design" },
};

export default function TwoDThreeDPage() {
  return (
    <>
      <PageHeader
        eyebrow="2D and 3D design"
        title="Draw it as a plan. Walk around it as a building."
        lead="The 2D editor and the 3D view are planned. Both read the same design data, so a wall moved in the plan moves in the model."
      >
        <div className="mt-8 flex gap-6">
          <StatusBadge status="planned" />
        </div>
      </PageHeader>

      <section className="bg-night py-16 text-night-text lg:py-24">
        <Container>
          <SectionHeading index="01" tone="night" eyebrow="Try it on a sample" title="Plan and model, from one source." lead="Switch between views, choose floors, separate them, and turn the building." />
          <div className="mt-12">
            <ModelShowcase />
          </div>
        </Container>
      </section>

      <section className="py-16 lg:py-24">
        <Container>
          <SectionHeading index="02" eyebrow="The plan" title="Drawn the way architects draw." lead="Wall thicknesses, door swings, windows, stairs, room areas and running dimensions — generated from the data, at any scale." />
          <div className="mt-12 grid gap-8 lg:grid-cols-2">
            {[0, 1].map((level) => (
              <SheetFrame key={level} title={`Sample residence — ${level === 0 ? "ground" : "first"} floor`} sheet={`A-10${level + 1}`} scale="1:100">
                <PlanDrawing design={sampleDesign} level={level} title={`${level === 0 ? "Ground" : "First"}-floor plan of the sample residence`} className="w-full" />
              </SheetFrame>
            ))}
          </div>
          <DemoNotice className="mt-4">{SAMPLE_NOTICE}</DemoNotice>
        </Container>
      </section>

      <section className="border-t border-rule bg-paper-raised py-16 lg:py-24">
        <Container>
          <SectionHeading index="03" eyebrow="The editor" title="Planned editing tools." align="stack" />
          <div className="mt-12">
            <FactList
              columns={3}
              items={[
                { term: "Direct manipulation", text: "Drag walls and room edges; adjoining rooms follow." },
                { term: "Snapping and dimensions", text: "Snap to walls and a grid; edit any dimension by typing it." },
                { term: "Doors and windows", text: "Place, resize and flip openings; collisions are prevented." },
                { term: "Undo and versions", text: "Unlimited undo while editing, and a saved version whenever you choose." },
                { term: "Any screen", text: "Designed for desktop, tablet and phone, with touch gestures." },
                { term: "Floor by floor", text: "Stairs and walls stay aligned between floors." },
              ]}
            />
          </div>
        </Container>
      </section>
      <CtaBand />
    </>
  );
}

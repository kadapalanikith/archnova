import { PlanDrawing } from "@/components/plan/PlanDrawing";
import { Container } from "@/components/ui/Container";
import { Eyebrow } from "@/components/ui/Eyebrow";
import { sampleDesign } from "@/content/sample-design";

/** Two-column frame for account pages: the form, and a quiet drawing. */
export function AuthShell({ eyebrow, title, lead, children }: { eyebrow: string; title: string; lead?: React.ReactNode; children: React.ReactNode }) {
  return (
    <div className="border-b border-rule">
      <Container className="grid gap-12 py-14 sm:py-20 lg:grid-cols-12 lg:gap-16">
        <div className="lg:col-span-6 xl:col-span-5">
          <Eyebrow>{eyebrow}</Eyebrow>
          <h1 className="mt-5 font-display text-[2.8rem] leading-[1.02] text-ink sm:text-[3.4rem]">{title}</h1>
          {lead ? <p className="mt-4 text-[16px] leading-relaxed text-ink-soft">{lead}</p> : null}
          <div className="mt-10">{children}</div>
        </div>
        <div aria-hidden className="hidden lg:col-span-6 lg:col-start-7 lg:block xl:col-span-6 xl:col-start-7">
          <div className="sticky top-28 border border-rule bg-drafting p-8 opacity-90">
            <PlanDrawing design={sampleDesign} level={1} title="" showAreas={false} className="w-full" />
          </div>
        </div>
      </Container>
    </div>
  );
}

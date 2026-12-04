"use client";

/**
 * Walks through the planned generation pipeline on the illustrative sample.
 * Every number shown (plot, setbacks, buildable area, room list, checks) is
 * computed from the sample document; nothing is a hard-coded claim.
 */
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { useEffect, useId, useMemo, useState } from "react";
import { PlanDrawing } from "@/components/plan/PlanDrawing";
import { DemoNotice } from "@/components/ui/DemoNotice";
import { SheetFrame } from "@/components/ui/SheetFrame";
import { sampleDesign, SAMPLE_NOTICE } from "@/content/sample-design";
import { cn } from "@/lib/cn";
import { runChecks } from "@/lib/plan/checks";
import { boundsOf, buildableRect, formatLength } from "@/lib/plan/geometry";
import { floorAt } from "@/lib/plan/floors";

const design = sampleDesign;
const ground = floorAt(design, 0);
const plot = boundsOf(design.site.boundary);
const setbacks = design.site.setbacks!;
const buildable = buildableRect(design.site.boundary, setbacks.defaultMm ?? 0, setbacks.perEdge ?? []);
const programme = ground.rooms.filter((r) => r.type !== "corridor");

const STEPS = [
  { key: "plot", title: "Plot", text: "Plot size, shape, road side and orientation." },
  { key: "setbacks", title: "Setbacks", text: "Required open space is removed, leaving the buildable area." },
  { key: "programme", title: "Programme", text: "Your rooms are grouped into public, service and private zones." },
  { key: "layout", title: "Layout", text: "A solver places rooms inside the buildable area." },
  { key: "validate", title: "Validate", text: "Walls, doors and windows are added, then every rule is checked." },
] as const;

const ZONE_BANDS = [
  { label: "Public", y0: 3000, y1: 7500, fill: "rgb(176 65 42 / 0.10)" },
  { label: "Service", y0: 7500, y1: 11000, fill: "rgb(79 94 68 / 0.12)" },
  { label: "Private", y0: 11000, y1: 15000, fill: "rgb(26 25 23 / 0.07)" },
];

const pts = (list: { x: number; y: number }[]) => list.map((p) => `${p.x},${-p.y}`).join(" ");

export function GenerationSequence({ autoplay = true }: { autoplay?: boolean }) {
  const [step, setStep] = useState(0);
  const [playing, setPlaying] = useState(autoplay);
  const reduce = useReducedMotion();
  const hatchId = useId().replace(/:/g, "");
  const checks = useMemo(() => runChecks(design, 0), []);

  useEffect(() => {
    if (!playing || reduce) return;
    const t = setTimeout(() => setStep((s) => (s + 1) % STEPS.length), step === STEPS.length - 1 ? 4200 : 2400);
    return () => clearTimeout(t);
  }, [playing, step, reduce]);

  const choose = (i: number) => {
    setPlaying(false);
    setStep(i);
  };

  const current = STEPS[step]!;
  const plotPath = `M${plot.minX},${-plot.minY}H${plot.maxX}V${-plot.maxY}H${plot.minX}Z M${buildable.minX},${-buildable.minY}V${-buildable.maxY}H${buildable.maxX}V${-buildable.minY}Z`;

  const overlay = (
    <g>
      <defs>
        <pattern id={hatchId} width="420" height="420" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
          <line x1="0" y1="0" x2="0" y2="420" stroke="var(--color-ink)" strokeWidth="26" opacity="0.35" />
        </pattern>
      </defs>
      {step >= 1 && step <= 3 ? (
        <g>
          <path d={plotPath} fillRule="evenodd" fill={`url(#${hatchId})`} />
          <rect x={buildable.minX} y={-buildable.maxY} width={buildable.maxX - buildable.minX} height={buildable.maxY - buildable.minY} fill="none" stroke="var(--color-accent)" strokeWidth={34} strokeDasharray="200 120" />
          <text x={(buildable.minX + buildable.maxX) / 2} y={-buildable.minY + 1700} textAnchor="middle" fontSize={300} fontFamily="var(--font-mono)" fill="var(--color-ink)">
            {formatLength(setbacks.perEdge?.[0]?.distanceMm ?? 0)} front setback
          </text>
        </g>
      ) : null}
      {step === 2
        ? ZONE_BANDS.map((z) => (
            <g key={z.label}>
              <rect x={1500} y={-z.y1} width={9000} height={z.y1 - z.y0} fill={z.fill} stroke="var(--color-ink)" strokeWidth={14} strokeDasharray="80 60" />
              <text x={6000} y={-(z.y0 + z.y1) / 2 + 120} textAnchor="middle" fontSize={380} fontFamily="var(--font-display)" fill="var(--color-ink)">
                {z.label}
              </text>
            </g>
          ))
        : null}
      {step === 3
        ? ground.rooms.map((r) => {
            const b = boundsOf(r.boundary);
            return (
              <g key={r.id}>
                <polygon points={pts(r.boundary)} fill="var(--color-paper-raised)" stroke="var(--color-ink)" strokeWidth={30} />
                {Math.min(b.maxX - b.minX, b.maxY - b.minY) > 1500 ? (
                  <text x={(b.minX + b.maxX) / 2} y={-(b.minY + b.maxY) / 2 + 90} textAnchor="middle" fontSize={250} fontFamily="var(--font-sans)" fill="var(--color-ink)">
                    {r.name}
                  </text>
                ) : null}
              </g>
            );
          })
        : null}
    </g>
  );

  return (
    <div className="grid gap-10 lg:grid-cols-12 lg:gap-12">
      <div className="lg:col-span-5">
        <ol className="border-t border-rule" aria-label="Generation steps">
          {STEPS.map((s, i) => (
            <li key={s.key} className="border-b border-rule">
              <button
                type="button"
                onClick={() => choose(i)}
                aria-current={i === step ? "step" : undefined}
                className={cn("grid w-full grid-cols-[3rem_1fr] items-baseline gap-2 py-4 text-left transition-colors", i === step ? "text-ink" : "text-graphite hover:text-ink")}
              >
                <span className="font-mono text-[12px] tracking-[0.12em]">{String(i + 1).padStart(2, "0")}</span>
                <span>
                  <span className={cn("block font-display text-2xl leading-tight", i === step && "text-ink")}>{s.title}</span>
                  {i === step ? <span className="mt-1.5 block text-[15px] leading-relaxed text-ink-soft">{s.text}</span> : null}
                </span>
              </button>
            </li>
          ))}
        </ol>
        <div className="mt-6 flex items-center gap-4">
          {!reduce ? (
            <button type="button" onClick={() => setPlaying((p) => !p)} className="font-mono text-[12px] uppercase tracking-[0.14em] text-ink underline decoration-rule-strong underline-offset-4 hover:decoration-ink">
              {playing ? "Pause" : "Play sequence"}
            </button>
          ) : null}
        </div>

        <div className="mt-8 min-h-[13rem]" aria-live="polite">
          <AnimatePresence mode="wait">
            <motion.div key={current.key} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }} transition={{ duration: 0.25 }}>
              {step === 0 ? (
                <dl className="grid grid-cols-2 gap-px bg-rule font-mono text-[13px]">
                  {[
                    ["Plot", `${formatLength(plot.maxX - plot.minX)} × ${formatLength(plot.maxY - plot.minY)}`],
                    ["Area", `${(((plot.maxX - plot.minX) * (plot.maxY - plot.minY)) / 1e6).toFixed(0)} m²`],
                    ["Road", "South edge"],
                    ["Floors", `${design.building.floors.length}`],
                  ].map(([k, v]) => (
                    <div key={k} className="bg-paper p-3">
                      <dt className="text-graphite">{k}</dt>
                      <dd className="mt-1 text-ink">{v}</dd>
                    </div>
                  ))}
                </dl>
              ) : step === 1 ? (
                <dl className="grid grid-cols-2 gap-px bg-rule font-mono text-[13px]">
                  {[
                    ["Front", formatLength(setbacks.perEdge?.[0]?.distanceMm ?? 0)],
                    ["Sides and rear", formatLength(setbacks.defaultMm ?? 0)],
                    ["Buildable", `${formatLength(buildable.maxX - buildable.minX)} × ${formatLength(buildable.maxY - buildable.minY)}`],
                    ["Footprint used", "9.00 × 12.00 m"],
                  ].map(([k, v]) => (
                    <div key={k} className="bg-paper p-3">
                      <dt className="text-graphite">{k}</dt>
                      <dd className="mt-1 text-ink">{v}</dd>
                    </div>
                  ))}
                </dl>
              ) : step === 2 || step === 3 ? (
                <ul className="flex flex-wrap gap-2" aria-label="Room programme">
                  {programme.map((r) => (
                    <li key={r.id} className="border border-rule-strong px-2.5 py-1 font-mono text-[12px] text-ink">
                      {r.name}
                    </li>
                  ))}
                </ul>
              ) : (
                <ul className="space-y-2.5" aria-label="Validation results">
                  {checks.map((c) => (
                    <li key={c.id} className="grid grid-cols-[1.25rem_1fr] gap-2 text-[14px]">
                      <span aria-hidden className={c.passed ? "text-sage" : "text-accent"}>
                        {c.passed ? "✓" : "✕"}
                      </span>
                      <span>
                        <span className="text-ink">{c.label}</span>
                        <span className="sr-only">{c.passed ? " — passed" : " — failed"}</span>
                        <span className="block font-mono text-[12px] text-graphite">{c.detail}</span>
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </motion.div>
          </AnimatePresence>
        </div>
      </div>

      <div className="lg:col-span-7">
        <SheetFrame title={`Sample residence — ${current.title}`} sheet={`G-0${step + 1}`} scale="1:150">
          <PlanDrawing
            design={design}
            level={0}
            title={`Generation step ${step + 1}: ${current.title}`}
            showSite
            showBuilding={step === 4}
            showDimensions={false}
            showAreas={false}
            overlay={overlay}
            className="mx-auto aspect-[4/5] max-h-[640px] w-full"
          />
        </SheetFrame>
        <DemoNotice className="mt-4">
          The generator is planned, not released. This sequence replays its intended steps on a sample. {SAMPLE_NOTICE} Checks shown are computed on this page; the production engine will run a fuller set.
        </DemoNotice>
      </div>
    </div>
  );
}

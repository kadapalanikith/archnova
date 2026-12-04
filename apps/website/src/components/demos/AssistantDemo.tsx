"use client";

/**
 * Demonstrates the planned design assistant: a request becomes a structured,
 * validated change that the user previews, accepts or rejects, and can undo.
 * The responses are scripted for four example requests, but every validation
 * result is computed from the sample's geometry on this page.
 */
import { AnimatePresence, motion } from "motion/react";
import { useMemo, useState } from "react";
import { PlanDrawing } from "@/components/plan/PlanDrawing";
import { Button } from "@/components/ui/Button";
import { DemoNotice } from "@/components/ui/DemoNotice";
import { SheetFrame } from "@/components/ui/SheetFrame";
import { sampleDesign, SAMPLE_NOTICE } from "@/content/sample-design";
import { cn } from "@/lib/cn";
import { wallOnSide } from "@/lib/plan/checks";
import { boundsOf, buildableRect, clearArea, formatArea, formatLength } from "@/lib/plan/geometry";
import { floorAt } from "@/lib/plan/floors";

const floor = floorAt(sampleDesign, 0);
const roomById = (id: string) => floor.rooms.find((r) => r.id === id)!;

type Result = {
  operation: Record<string, unknown>;
  checks: { label: string; passed: boolean }[];
  names: Record<string, string>;
  highlight: string[];
  summary: string;
};

type Example = { id: string; prompt: string; evaluate: () => Result };

const kitchen = roomById("gf-kitchen");
const dining = roomById("gf-dining");
const living = roomById("gf-living");
const prayer = roomById("gf-prayer");

const examples: Example[] = [
  {
    id: "swap",
    prompt: "Swap the kitchen and the dining room.",
    evaluate: () => {
      const diningWindow = (floor.openings ?? []).some((o) => o.kind === "window" && o.wallId === wallOnSide(dining, floor.walls, "west")?.id);
      const ka = clearArea(kitchen, floor.walls);
      const da = clearArea(dining, floor.walls);
      return {
        operation: { op: "swap_room_uses", rooms: [kitchen.id, dining.id] },
        checks: [
          { label: "Both rooms exist on the ground floor", passed: true },
          { label: "The kitchen keeps an outside window for ventilation", passed: diningWindow },
          { label: `Sizes are comparable (${formatArea(ka)} and ${formatArea(da)})`, passed: Math.abs(ka - da) / Math.max(ka, da) < 0.25 },
          { label: "No walls move, so no structural change", passed: true },
        ],
        names: { [kitchen.id]: "Dining", [dining.id]: "Kitchen" },
        highlight: [kitchen.id, dining.id],
        summary: "The kitchen moves to the west side; dining takes the east room next to the hall.",
      };
    },
  },
  {
    id: "rename",
    prompt: "Call the prayer room a pooja room.",
    evaluate: () => ({
      operation: { op: "rename_room", room: prayer.id, name: "Pooja room" },
      checks: [
        { label: "Room found", passed: true },
        { label: "Name is 1–80 characters", passed: true },
      ],
      names: { [prayer.id]: "Pooja room" },
      highlight: [prayer.id],
      summary: "Only the label changes.",
    }),
  },
  {
    id: "window",
    prompt: "Add a window on the kitchen's north wall.",
    evaluate: () => {
      const north = wallOnSide(kitchen, floor.walls, "north");
      const kb = boundsOf(kitchen.boundary);
      const neighbours = floor.rooms
        .filter((r) => {
          const b = boundsOf(r.boundary);
          return b.minY === kb.maxY && Math.min(b.maxX, kb.maxX) > Math.max(b.minX, kb.minX);
        })
        .map((r) => r.name.toLowerCase());
      return {
        operation: { op: "add_opening", wall: north?.id, kind: "window", widthMm: 1200, sillHeightMm: 1050 },
        checks: [
          { label: "The kitchen has a north wall", passed: north !== undefined },
          {
            label: `That wall is an outside wall (it is ${north?.kind ?? "missing"}, shared with the ${neighbours.join(" and ")})`,
            passed: north?.kind === "exterior",
          },
        ],
        names: {},
        highlight: [kitchen.id],
        summary: "Not applied: a window there would open into another room. The kitchen's east wall is an outside wall and already has a 1.20 m window.",
      };
    },
  },
  {
    id: "extend",
    prompt: "Extend the living room 1 m towards the road.",
    evaluate: () => {
      const sb = sampleDesign.site.setbacks!;
      const buildable = buildableRect(sampleDesign.site.boundary, sb.defaultMm ?? 0, sb.perEdge ?? []);
      const newEdge = boundsOf(living.boundary).minY - 1000;
      return {
        operation: { op: "move_room_edge", room: living.id, edge: "south", byMm: -1000 },
        checks: [
          { label: "Room found", passed: true },
          {
            label: `Stays behind the ${formatLength(sb.perEdge?.[0]?.distanceMm ?? 0)} front setback (new edge ${formatLength(newEdge)} from the boundary)`,
            passed: newEdge >= buildable.minY,
          },
        ],
        names: {},
        highlight: [living.id],
        summary: "Not applied: the change would build inside the front setback. The living room could grow north into the dining room instead.",
      };
    },
  },
];

export function AssistantDemo() {
  const [selected, setSelected] = useState<string | null>(null);
  const [applied, setApplied] = useState<Example[]>([]);
  const [decision, setDecision] = useState<"pending" | "accepted" | "rejected">("pending");

  const example = examples.find((e) => e.id === selected) ?? null;
  const result = useMemo(() => example?.evaluate() ?? null, [example]);
  const ok = result?.checks.every((c) => c.passed) ?? false;

  const appliedNames = Object.assign({}, ...applied.map((e) => e.evaluate().names)) as Record<string, string>;
  const previewing = result !== null && decision === "pending";
  const names = previewing && ok ? { ...appliedNames, ...result.names } : appliedNames;
  const version = applied.length + 1;

  const choose = (id: string) => {
    setSelected(id);
    setDecision("pending");
  };

  return (
    <div className="grid gap-10 lg:grid-cols-12 lg:gap-12">
      <div className="lg:col-span-5">
        <p id="assistant-examples" className="font-mono text-[11px] uppercase tracking-[0.14em] text-graphite">
          Try a request
        </p>
        <ul aria-labelledby="assistant-examples" className="mt-3 border-t border-rule">
          {examples.map((e) => (
            <li key={e.id} className="border-b border-rule">
              <button
                type="button"
                onClick={() => choose(e.id)}
                aria-pressed={selected === e.id}
                className={cn("flex w-full items-baseline gap-3 py-3.5 text-left text-[16px] transition-colors", selected === e.id ? "text-ink" : "text-ink-soft hover:text-ink")}
              >
                <span aria-hidden className={cn("font-mono text-[12px]", selected === e.id ? "text-accent" : "text-graphite")}>
                  &gt;
                </span>
                <span>“{e.prompt}”</span>
              </button>
            </li>
          ))}
        </ul>

        <div className="mt-6 min-h-[18rem]" aria-live="polite">
          <AnimatePresence mode="wait">
            {result && example ? (
              <motion.div key={example.id + decision} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.22 }}>
                <p className="font-mono text-[11px] uppercase tracking-[0.14em] text-graphite">Interpreted as</p>
                <pre className="mt-2 overflow-x-auto border border-rule-strong bg-paper-raised p-3 font-mono text-[12px] leading-relaxed text-ink">
                  {JSON.stringify(result.operation, null, 2)}
                </pre>
                <ul className="mt-4 space-y-2" aria-label="Validation">
                  {result.checks.map((c) => (
                    <li key={c.label} className="grid grid-cols-[1.25rem_1fr] gap-2 text-[14px]">
                      <span aria-hidden className={c.passed ? "text-sage" : "text-accent"}>
                        {c.passed ? "✓" : "✕"}
                      </span>
                      <span className="text-ink">
                        {c.label}
                        <span className="sr-only">{c.passed ? " — passed" : " — failed"}</span>
                      </span>
                    </li>
                  ))}
                </ul>
                <p className={cn("mt-4 text-[15px] leading-relaxed", ok ? "text-ink-soft" : "text-accent-deep")}>{result.summary}</p>
                {ok && decision === "pending" ? (
                  <div className="mt-5 flex gap-3">
                    <Button
                      onClick={() => {
                        if (!applied.includes(example)) setApplied([...applied, example]);
                        setDecision("accepted");
                      }}
                    >
                      Accept change
                    </Button>
                    <Button variant="secondary" onClick={() => setDecision("rejected")}>
                      Reject
                    </Button>
                  </div>
                ) : null}
                {decision === "accepted" ? <p className="mt-5 text-[15px] text-sage">Applied as version {version}. Earlier versions are kept.</p> : null}
                {decision === "rejected" ? <p className="mt-5 text-[15px] text-ink-soft">Rejected. Nothing changed.</p> : null}
              </motion.div>
            ) : (
              <p className="text-[15px] leading-relaxed text-ink-soft">Choose a request to see how it is turned into a specific change, checked, and shown as a preview before anything is saved.</p>
            )}
          </AnimatePresence>
        </div>
      </div>

      <div className="lg:col-span-7">
        <SheetFrame
          title={previewing && ok ? "Preview — not yet applied" : `Sample residence — version ${version}`}
          sheet="A-101"
          scale="1:100"
        >
          <PlanDrawing
            design={sampleDesign}
            level={0}
            title="Ground floor plan of the sample residence"
            highlight={previewing ? result.highlight : []}
            roomNames={names}
            showDimensions={false}
            className="mx-auto aspect-[4/5] max-h-[600px] w-full"
          />
        </SheetFrame>
        <div className="mt-4 flex flex-wrap items-start justify-between gap-4">
          <DemoNotice className="max-w-xl">
            The assistant is planned, not released. These four requests are scripted; the checks are computed from the drawing. {SAMPLE_NOTICE}
          </DemoNotice>
          {applied.length > 0 ? (
            <button
              type="button"
              onClick={() => {
                setApplied(applied.slice(0, -1));
                setDecision("pending");
                setSelected(null);
              }}
              className="font-mono text-[12px] uppercase tracking-[0.14em] text-ink underline decoration-rule-strong underline-offset-4 hover:decoration-ink"
            >
              Undo last change
            </button>
          ) : null}
        </div>
      </div>
    </div>
  );
}

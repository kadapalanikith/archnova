"use client";

import { useState } from "react";
import { BuildingView, type BuildingViewMode } from "@/components/plan/BuildingView";
import { DemoNotice } from "@/components/ui/DemoNotice";
import { Segmented } from "@/components/ui/Segmented";
import { sampleDesign, SAMPLE_NOTICE } from "@/content/sample-design";

type FloorChoice = "ground" | "first" | "both" | "exploded";

const FLOORS: Record<FloorChoice, { levels: number[]; explode: number; label: string }> = {
  ground: { levels: [0], explode: 0, label: "Ground" },
  first: { levels: [1], explode: 0, label: "First" },
  both: { levels: [0, 1], explode: 0, label: "Both" },
  exploded: { levels: [0, 1], explode: 2600, label: "Exploded" },
};

/** The plan becomes the building: one design document, drawn two ways. */
export function ModelShowcase({ tone = "night" }: { tone?: "paper" | "night" }) {
  const [mode, setMode] = useState<BuildingViewMode>("3d");
  const [floors, setFloors] = useState<FloorChoice>("ground");
  const [yaw, setYaw] = useState(-38);
  const f = FLOORS[floors];

  return (
    <div>
      <div className="flex flex-wrap items-end gap-x-8 gap-y-5">
        <Segmented
          label="View"
          tone={tone}
          value={mode}
          onChange={setMode}
          options={[
            { value: "plan", label: "2D plan" },
            { value: "3d", label: "3D model" },
          ]}
        />
        <Segmented
          label="Floors"
          tone={tone}
          value={floors}
          onChange={setFloors}
          options={(Object.keys(FLOORS) as FloorChoice[]).map((k) => ({ value: k, label: FLOORS[k].label }))}
        />
        <label className={tone === "night" ? "text-night-muted" : "text-graphite"}>
          <span className="mb-2 block font-mono text-[11px] uppercase tracking-[0.14em]">Rotate</span>
          <input
            type="range"
            min={-80}
            max={-8}
            step={1}
            value={yaw}
            disabled={mode === "plan"}
            onChange={(e) => setYaw(Number(e.target.value))}
            aria-valuetext={`${Math.abs(yaw)} degrees`}
            className="h-9 w-48 accent-accent disabled:opacity-40"
          />
        </label>
      </div>
      <div className={tone === "night" ? "mt-8 border border-night-line bg-drafting-night" : "mt-8 border border-rule-strong bg-paper-raised"}>
        <BuildingView
          design={sampleDesign}
          mode={mode}
          levels={f.levels}
          explode={f.explode}
          yaw={yaw}
          tone={tone}
          title={`${mode === "plan" ? "Plan" : "Three-dimensional"} view of the sample residence, ${f.label.toLowerCase()} floor${f.levels.length > 1 ? "s" : ""}`}
          className="mx-auto max-h-[620px]"
        />
      </div>
      <DemoNotice tone={tone} className="mt-4">
        Rendered live in your browser from the same design data as the floor plans on this site. {SAMPLE_NOTICE}
      </DemoNotice>
    </div>
  );
}

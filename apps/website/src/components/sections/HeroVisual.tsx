"use client";

import { useState } from "react";
import { BuildingView } from "@/components/plan/BuildingView";
import { sampleDesign } from "@/content/sample-design";

/** The plan's walls rise into the building. Reduced motion shows the finished model. */
export function HeroVisual() {
  const [exploded, setExploded] = useState(true);
  return (
    <div className="relative">
      <BuildingView
        design={sampleDesign}
        mode="3d"
        intro
        levels={[0, 1]}
        explode={exploded ? 2200 : 0}
        tone="night"
        title="Three-dimensional view of the sample residence, ground and first floors"
        className="max-h-[600px]"
      />
      <button
        type="button"
        aria-pressed={!exploded}
        onClick={() => setExploded((e) => !e)}
        className="absolute bottom-0 right-0 border border-night-line px-3 py-1.5 font-mono text-[11px] uppercase tracking-[0.14em] text-night-text hover:border-night-text"
      >
        {exploded ? "Stack floors" : "Separate floors"}
      </button>
    </div>
  );
}

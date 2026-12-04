"use client";

/**
 * Direction-zone mapping on the sample plan. Change the plot's orientation and
 * every room's zone is recomputed. This is the geometric foundation of Vastu
 * analysis; it deliberately makes no recommendation, because ArchNova's rule
 * set must be compiled from cited sources and reviewed first.
 */
import { useId, useMemo, useState } from "react";
import type { DesignDocument } from "@archnova/design-schema";
import { PlanDrawing, toSvg } from "@/components/plan/PlanDrawing";
import { DemoNotice } from "@/components/ui/DemoNotice";
import { SheetFrame } from "@/components/ui/SheetFrame";
import { sampleDesign, SAMPLE_NOTICE } from "@/content/sample-design";
import { floorBounds, polygonCentroid } from "@/lib/plan/geometry";
import { compass, gridPoint, zoneGrid, zoneOf, ZONE_NAMES, ZONES, type Zone } from "@/lib/plan/zones";
import { floorAt } from "@/lib/plan/floors";

const floor = floorAt(sampleDesign, 0);
const footprint = floorBounds(floor);
const SKIP = new Set(["corridor"]);

const DIRECTIONS = ["North", "North-east", "East", "South-east", "South", "South-west", "West", "North-west"];

function facing(northAngleDeg: number): string {
  // The main entrance sits in the south wall of the plan; it faces plan −y.
  const { north, east } = compass(northAngleDeg);
  const out = { x: 0, y: -1 };
  const bearing = (Math.atan2(out.x * east.x + out.y * east.y, out.x * north.x + out.y * north.y) * 180) / Math.PI;
  return DIRECTIONS[Math.round(((bearing + 360) % 360) / 45) % 8]!;
}

const PRESETS = [
  { label: "Road faces south", angle: 0 },
  { label: "Road faces east", angle: 270 },
  { label: "Road faces north", angle: 180 },
  { label: "Road faces west", angle: 90 },
];

export function VastuDemo() {
  const [angle, setAngle] = useState(0);
  const clipId = useId().replace(/:/g, "");
  const design: DesignDocument = useMemo(() => ({ ...sampleDesign, site: { ...sampleDesign.site, northAngleDeg: angle } }), [angle]);
  const grid = useMemo(() => zoneGrid(footprint, angle), [angle]);
  const rows = floor.rooms.filter((r) => !SKIP.has(r.type)).map((r) => ({ room: r, zone: zoneOf(polygonCentroid(r.boundary), grid) }));

  const line = (a: { x: number; y: number }, b: { x: number; y: number }, key: string) => {
    const A = toSvg(a);
    const B = toSvg(b);
    return <line key={key} x1={A.x} y1={A.y} x2={B.x} y2={B.y} stroke="var(--color-sage)" strokeWidth={30} strokeDasharray="180 110" />;
  };

  const overlay = (
    <g>
      <defs>
        <clipPath id={clipId}>
          <rect x={footprint.minX} y={-footprint.maxY} width={footprint.maxX - footprint.minX} height={footprint.maxY - footprint.minY} />
        </clipPath>
      </defs>
      <g clipPath={`url(#${clipId})`}>
        {[1 / 3, 2 / 3].map((t) => line(gridPoint(grid, t, -0.2), gridPoint(grid, t, 1.2), `u${t}`))}
        {[1 / 3, 2 / 3].map((t) => line(gridPoint(grid, -0.2, t), gridPoint(grid, 1.2, t), `v${t}`))}
        {ZONES.map((z, i) => {
          const col = i % 3;
          const row = 2 - Math.floor(i / 3);
          const p = toSvg(gridPoint(grid, (col + 0.5) / 3, (row + 0.5) / 3));
          return (
            <g key={z}>
              <circle cx={p.x} cy={p.y - 620} r={260} fill="var(--color-sage)" />
              <text x={p.x} y={p.y - 620 + 85} textAnchor="middle" fontSize={230} fontFamily="var(--font-mono)" fill="var(--color-paper)" fontWeight={500}>
                {z}
              </text>
            </g>
          );
        })}
      </g>
    </g>
  );

  const byZone = new Map<Zone, string[]>();
  rows.forEach(({ room, zone }) => byZone.set(zone, [...(byZone.get(zone) ?? []), room.name]));

  return (
    <div className="grid gap-10 lg:grid-cols-12 lg:gap-12">
      <div className="lg:col-span-7 lg:order-2">
        <SheetFrame title="Sample residence — direction zones" sheet="V-101" scale="1:100">
          <PlanDrawing
            design={design}
            level={0}
            title={`Ground floor with direction zones; true north is ${angle} degrees clockwise from the top of the plan`}
            showDimensions={false}
            showAreas={false}
            overlay={overlay}
            className="mx-auto aspect-[4/5] max-h-[600px] w-full"
          />
        </SheetFrame>
        <DemoNotice className="mt-4">
          Zone mapping only — computed live from the plan and the orientation you choose. {SAMPLE_NOTICE}
        </DemoNotice>
      </div>

      <div className="lg:col-span-5 lg:order-1">
        <fieldset>
          <legend className="font-mono text-[11px] uppercase tracking-[0.14em] text-graphite">Plot orientation</legend>
          <div className="mt-3 flex flex-wrap gap-2">
            {PRESETS.map((p) => (
              <button
                key={p.angle}
                type="button"
                aria-pressed={angle === p.angle}
                onClick={() => setAngle(p.angle)}
                className={angle === p.angle ? "border border-sage bg-sage px-3 py-1.5 text-[14px] text-paper" : "border border-rule-strong px-3 py-1.5 text-[14px] text-ink hover:border-sage"}
              >
                {p.label}
              </button>
            ))}
          </div>
          <label className="mt-5 block">
            <span className="font-mono text-[12px] text-graphite">North angle: {angle}°</span>
            <input
              type="range"
              min={0}
              max={345}
              step={15}
              value={angle}
              onChange={(e) => setAngle(Number(e.target.value))}
              aria-valuetext={`${angle} degrees`}
              className="mt-2 block h-9 w-full accent-sage"
            />
          </label>
        </fieldset>

        <p className="mt-6 text-[15px] text-ink-soft">
          Main entrance faces <strong className="font-medium text-ink">{facing(angle)}</strong>.
        </p>

        <table className="mt-5 w-full border-t border-rule text-left text-[14px]">
          <caption className="sr-only">Zone of each ground-floor room</caption>
          <thead>
            <tr className="border-b border-rule font-mono text-[11px] uppercase tracking-[0.14em] text-graphite">
              <th scope="col" className="py-2 font-medium">Room</th>
              <th scope="col" className="py-2 font-medium">Zone</th>
            </tr>
          </thead>
          <tbody>
            {rows.map(({ room, zone }) => (
              <tr key={room.id} className="border-b border-rule">
                <td className="py-2 text-ink">{room.name}</td>
                <td className="py-2 font-mono text-[13px] text-sage">{ZONE_NAMES[zone]}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="mt-5 text-[13px] leading-relaxed text-graphite">
          Recommendations about which rooms belong in which zone will come from a reviewed rule set, each rule citing its source. That rule set is being compiled; until it is reviewed, ArchNova shows no Vastu recommendations.
        </p>
      </div>
    </div>
  );
}

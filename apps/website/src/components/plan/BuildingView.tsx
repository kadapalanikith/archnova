"use client";

/**
 * Interactive building view: the same design document as the plan, extruded
 * into 3D. The camera can glide from a top-down plan to an axonometric view,
 * so the visitor sees the plan *become* the building.
 */
import type { DesignDocument } from "@archnova/design-schema";
import { animate, useReducedMotion } from "motion/react";
import { useEffect, useId, useMemo, useRef, useState } from "react";
import { cn } from "@/lib/cn";
import { boundsOf, floorBounds } from "@/lib/plan/geometry";
import { buildScene, projector, type Camera, type Face, type Shade } from "@/lib/plan/projection";

export type BuildingViewMode = "plan" | "3d";

const PLAN_CAM: Camera = { yaw: 0, pitch: 0 };
const AXO_CAM: Camera = { yaw: -38, pitch: 58 };

type Tone = "paper" | "night";

const SHADES: Record<Tone, Record<Shade, string>> = {
  paper: {
    top: "#1a1917",
    "side-light": "#e7e1d3",
    "side-dark": "#cbc3b1",
    floor: "#faf8f3",
    slab: "#ddd6c6",
  },
  night: {
    top: "#f4f1ea",
    "side-light": "#77776c",
    "side-dark": "#55554d",
    floor: "#2c2d27",
    slab: "#3a3b34",
  },
};

const ROOM_TINT: Record<Tone, Partial<Record<string, string>>> = {
  paper: { kitchen: "#e9ece2", bathroom: "#e9ece2", utility: "#e9ece2", terrace: "#eef0e6", staircase: "#efe9dc" },
  night: { kitchen: "#333a2e", bathroom: "#333a2e", utility: "#333a2e", terrace: "#30352b", staircase: "#36332c" },
};

function facePath(f: Face): string {
  return `M${f.points.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join("L")}Z`;
}

export function BuildingView({
  design,
  mode = "3d",
  levels,
  yaw,
  explode = 0,
  tone = "paper",
  highlight = [],
  title,
  className,
  intro = false,
}: {
  design: DesignDocument;
  mode?: BuildingViewMode;
  levels: number[];
  yaw?: number;
  explode?: number;
  tone?: Tone;
  highlight?: string[];
  title: string;
  className?: string;
  /** Raise the walls from the floor plan when first shown. */
  intro?: boolean;
}) {
  const reduce = useReducedMotion();
  const target = mode === "plan" ? PLAN_CAM : { ...AXO_CAM, yaw: yaw ?? AXO_CAM.yaw };
  const targetCam = { ...target, extrusion: mode === "plan" ? 0 : 1 };
  const [animated, setAnimated] = useState<Camera & { extrusion: number }>({ ...target, extrusion: mode === "plan" || intro ? 0 : 1 });
  // With reduced motion the view jumps straight to its target.
  const cam = reduce ? targetCam : animated;
  const camRef = useRef(animated);
  const titleId = useId();

  useEffect(() => {
    if (reduce) return;
    const from = camRef.current;
    const to = targetCam;
    const controls = animate(0, 1, {
      duration: Math.abs(from.pitch - to.pitch) > 5 || Math.abs(from.extrusion - to.extrusion) > 0.5 ? 1.6 : 0.35,
      delay: intro && from.extrusion === 0 && to.extrusion === 1 ? 0.3 : 0,
      ease: [0.2, 0.7, 0.1, 1],
      onUpdate: (t) => {
        const next = {
          yaw: from.yaw + (to.yaw - from.yaw) * t,
          pitch: from.pitch + (to.pitch - from.pitch) * t,
          extrusion: from.extrusion + (to.extrusion - from.extrusion) * t,
        };
        camRef.current = next;
        setAnimated(next);
      },
    });
    return () => controls.stop();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- animate when the target changes
  }, [mode, yaw, reduce]);

  const layers = useMemo(
    () => buildScene(design, cam, { levels, extrusion: cam.extrusion, explode }),
    [design, cam, levels, explode],
  );

  // Stable framing: a sphere around the building, so the drawing never jumps.
  const frame = useMemo(() => {
    const visible = design.building.floors.filter((f) => levels.includes(f.level));
    const b = boundsOf(visible.flatMap((f) => {
      const fb = floorBounds(f);
      return [{ x: fb.minX, y: fb.minY }, { x: fb.maxX, y: fb.maxY }];
    }));
    const height = visible.reduce((h, f) => h + f.heightMm + explode, 0);
    const center = { x: (b.minX + b.maxX) / 2, y: (b.minY + b.maxY) / 2, z: height / 2 };
    const radius = Math.hypot(b.maxX - b.minX, b.maxY - b.minY, height) / 2 + 700;
    return { center, radius };
  }, [design, levels, explode]);

  const c = projector(cam).project(frame.center);
  const r = frame.radius;
  const shades = SHADES[tone];
  const tints = ROOM_TINT[tone];
  const stroke = tone === "night" ? "rgb(233 229 218 / 0.35)" : "rgb(26 25 23 / 0.55)";

  return (
    <svg
      viewBox={[c.x - r, c.y - r * 0.92, r * 2, r * 1.84].map((n) => n.toFixed(1)).join(" ")}
      role="img"
      aria-labelledby={titleId}
      className={cn("h-auto w-full", className)}
    >
      <title id={titleId}>{title}</title>
      {layers.map((layer, i) => (
        <g key={i} strokeLinejoin="round">
          {layer.map((f) => {
            const isHighlight = f.roomId !== undefined && highlight.includes(f.roomId);
            const fill = isHighlight
              ? tone === "night" ? "#6b3326" : "#f1ddd3"
              : f.shade === "floor"
                ? (tints[f.roomType ?? ""] ?? shades.floor)
                : shades[f.shade];
            return (
              <path
                key={f.key}
                d={facePath(f)}
                fill={fill}
                stroke={f.shade === "top" ? "none" : stroke}
                strokeWidth={f.shade === "floor" ? 10 : 14}
              />
            );
          })}
        </g>
      ))}
    </svg>
  );
}

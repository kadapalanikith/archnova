/**
 * Renders one floor of a canonical design document as an architectural plan
 * (SVG). Pure and deterministic: everything is computed from the document.
 * Coordinates are millimetres; plan +y is drawn upwards.
 */
import type { DesignDocument, Opening, Room, Staircase, Wall } from "@archnova/design-schema";
import {
  boundsOf,
  buildableRect,
  clearArea,
  floorBounds,
  formatArea,
  polygonCentroid,
  pointAlong,
  solidIntervals,
  wallLength,
  wallRect,
  type Bounds,
  type Vec,
} from "@/lib/plan/geometry";
import { compass } from "@/lib/plan/zones";
import { floorAt, type FullFloor } from "@/lib/plan/floors";

export type PlanTone = "paper" | "night";

export type PlanDrawingProps = {
  design: DesignDocument;
  level?: number;
  title: string;
  showLabels?: boolean;
  showAreas?: boolean;
  showDimensions?: boolean;
  showNorth?: boolean;
  showSite?: boolean;
  /** Draw rooms, walls and openings (off to show only the site). */
  showBuilding?: boolean;
  /** Room ids to emphasise. */
  highlight?: string[];
  /** Replace displayed room names (e.g. in a preview). */
  roomNames?: Record<string, string>;
  /** Extra SVG drawn in plan space, after rooms and before walls. Use `toSvg` for points. */
  underlay?: React.ReactNode;
  overlay?: React.ReactNode;
  tone?: PlanTone;
  className?: string;
  /** Fade the drawing in, wall by wall (CSS; disabled for reduced motion). */
  animate?: boolean;
};

/** Plan point → SVG point (flip y). */
export const toSvg = (p: Vec): Vec => ({ x: p.x, y: -p.y });
const pts = (list: Vec[]) => list.map((p) => `${p.x},${-p.y}`).join(" ");

const palette = {
  paper: {
    wall: "var(--color-ink)",
    parapet: "var(--color-graphite)",
    line: "var(--color-ink)",
    thin: "var(--color-ink-soft)",
    faint: "var(--color-rule-strong)",
    text: "var(--color-ink)",
    muted: "var(--color-graphite)",
    room: "var(--color-paper-raised)",
    wet: "#e9ece2",
    outdoor: "#eef0e6",
    highlight: "var(--color-accent-wash)",
    accent: "var(--color-accent)",
  },
  night: {
    wall: "var(--color-night-text)",
    parapet: "var(--color-night-muted)",
    line: "var(--color-night-text)",
    thin: "var(--color-night-muted)",
    faint: "var(--color-night-line)",
    text: "var(--color-night-text)",
    muted: "var(--color-night-muted)",
    room: "transparent",
    wet: "rgb(233 229 218 / 0.05)",
    outdoor: "rgb(233 229 218 / 0.04)",
    highlight: "rgb(176 65 42 / 0.35)",
    accent: "#e07a5f",
  },
} as const;

type Colors = (typeof palette)[PlanTone];

const WET = new Set(["kitchen", "bathroom", "toilet", "utility"]);
const OUTDOOR = new Set(["terrace", "balcony", "garden", "parking"]);

function roomFill(room: Room, c: Colors, highlighted: boolean): string {
  if (highlighted) return c.highlight;
  if (WET.has(room.type)) return c.wet;
  if (OUTDOOR.has(room.type)) return c.outdoor;
  return c.room;
}

function RoomLabel({ room, floor, c, name, showArea }: { room: Room; floor: FullFloor; c: Colors; name: string; showArea: boolean }) {
  const b = boundsOf(room.boundary);
  const w = b.maxX - b.minX;
  const h = b.maxY - b.minY;
  const center = toSvg(polygonCentroid(room.boundary));
  const vertical = w < 1700 && h > w;
  if (Math.min(w, h) < 900) return null;
  const size = Math.min(250, Math.max(170, Math.min(w, h) / 8));
  return (
    <g transform={`translate(${center.x} ${center.y})${vertical ? " rotate(-90)" : ""}`} fill={c.text} textAnchor="middle">
      <text y={showArea ? -size * 0.25 : size * 0.35} fontSize={size} fontFamily="var(--font-sans)" fontWeight={500} letterSpacing={size * 0.02}>
        {name}
      </text>
      {showArea && !vertical ? (
        <text y={size * 1.05} fontSize={size * 0.78} fontFamily="var(--font-mono)" fill={c.muted}>
          {formatArea(clearArea(room, floor.walls))}
        </text>
      ) : null}
    </g>
  );
}

function DoorSymbol({ wall, opening, c }: { wall: Wall; opening: Opening; c: Colors }) {
  const spec = opening.door ?? {};
  const half = wall.thicknessMm / 2;
  const a = opening.offsetMm;
  const b = opening.offsetMm + opening.widthMm;
  if (spec.operation === "sliding" || spec.operation === "folding") {
    const l1 = [pointAlong(wall, a, -half * 0.2), pointAlong(wall, a + opening.widthMm * 0.6, -half * 0.2)];
    const l2 = [pointAlong(wall, b - opening.widthMm * 0.6, half * 0.2), pointAlong(wall, b, half * 0.2)];
    return (
      <g stroke={c.line} strokeWidth={30}>
        <polyline points={pts(l1)} />
        <polyline points={pts(l2)} />
      </g>
    );
  }
  const hingeAt = spec.hingeEnd === "end" ? b : a;
  const freeAt = spec.hingeEnd === "end" ? a : b;
  const side = spec.swingSide === "right" ? -1 : 1;
  const face = side * half;
  const hinge = pointAlong(wall, hingeAt, face);
  const closed = pointAlong(wall, freeAt, face);
  const n = { x: closed.x - hinge.x, y: closed.y - hinge.y };
  const len = Math.hypot(n.x, n.y);
  // Leaf drawn open at 90°, perpendicular to the wall, on the swing side.
  const dir = { x: (-n.y / len) * side, y: (n.x / len) * side };
  // Choose the perpendicular that points away from the wall on the swing side.
  const probe = pointAlong(wall, hingeAt, face + side * 10);
  const outward = { x: probe.x - hinge.x, y: probe.y - hinge.y };
  const sign = dir.x * outward.x + dir.y * outward.y >= 0 ? 1 : -1;
  const tip = { x: hinge.x + dir.x * sign * len, y: hinge.y + dir.y * sign * len };
  const H = toSvg(hinge);
  const T = toSvg(tip);
  const C = toSvg(closed);
  const cross = (T.x - H.x) * (C.y - H.y) - (T.y - H.y) * (C.x - H.x);
  return (
    <g fill="none" stroke={c.line}>
      <line x1={H.x} y1={H.y} x2={T.x} y2={T.y} strokeWidth={35} />
      <path d={`M ${T.x} ${T.y} A ${len} ${len} 0 0 ${cross > 0 ? 1 : 0} ${C.x} ${C.y}`} strokeWidth={14} strokeDasharray="60 40" stroke={c.thin} />
      {spec.isMainEntrance ? <circle cx={(H.x + C.x) / 2} cy={(H.y + C.y) / 2} r={70} fill={c.accent} stroke="none" /> : null}
    </g>
  );
}

function WindowSymbol({ wall, opening, c }: { wall: Wall; opening: Opening; c: Colors }) {
  const half = wall.thicknessMm / 2;
  const a = opening.offsetMm;
  const b = a + opening.widthMm;
  return (
    <g stroke={c.line} fill="none">
      <polygon points={pts(wallRect(wall, a, b))} strokeWidth={14} />
      <polyline points={pts([pointAlong(wall, a, 0), pointAlong(wall, b, 0)])} strokeWidth={22} />
      <polyline points={pts([pointAlong(wall, a, half * 0.45), pointAlong(wall, b, half * 0.45)])} strokeWidth={10} stroke={c.thin} />
    </g>
  );
}

function PassageSymbol({ wall, opening, c }: { wall: Wall; opening: Opening; c: Colors }) {
  const half = wall.thicknessMm / 2;
  const a = opening.offsetMm;
  const b = a + opening.widthMm;
  return (
    <g stroke={c.thin} strokeWidth={12} strokeDasharray="70 50" fill="none">
      <polyline points={pts([pointAlong(wall, a, -half), pointAlong(wall, b, -half)])} />
      <polyline points={pts([pointAlong(wall, a, half), pointAlong(wall, b, half)])} />
    </g>
  );
}

function StairSymbol({ stair, c }: { stair: Staircase; c: Colors }) {
  const b = boundsOf(stair.boundary);
  const w = b.maxX - b.minX;
  const h = b.maxY - b.minY;
  const alongX = w >= h;
  const length = alongX ? w : h;
  const breadth = alongX ? h : w;
  const landing = Math.min(stair.widthMm, length / 3);
  const lines: [Vec, Vec][] = [];
  const at = (u: number, v: number): Vec => (alongX ? { x: b.minX + u, y: b.minY + v } : { x: b.minX + v, y: b.minY + u });
  const runs = stair.type === "u_shaped" ? 2 : 1;
  const flightBreadth = breadth / runs;
  for (let r = 0; r < runs; r++) {
    for (let u = stair.treadDepthMm; u < length - landing; u += stair.treadDepthMm) {
      lines.push([at(u, r * flightBreadth), at(u, (r + 1) * flightBreadth)]);
    }
  }
  if (runs === 2) lines.push([at(0, breadth / 2), at(length - landing, breadth / 2)]);
  lines.push([at(length - landing, 0), at(length - landing, breadth)]);
  const arrow = [at(stair.treadDepthMm * 0.5, flightBreadth / 2), at(length - landing * 0.5, flightBreadth / 2), ...(runs === 2 ? [at(length - landing * 0.5, flightBreadth * 1.5), at(stair.treadDepthMm * 2, flightBreadth * 1.5)] : [])];
  const end = toSvg(arrow[arrow.length - 1]!);
  const prev = toSvg(arrow[arrow.length - 2]!);
  const ang = Math.atan2(end.y - prev.y, end.x - prev.x);
  const head = (d: number) => `${end.x - 220 * Math.cos(ang + d)},${end.y - 220 * Math.sin(ang + d)}`;
  return (
    <g stroke={c.thin} fill="none">
      {lines.map(([p, q], i) => (
        <polyline key={i} points={pts([p, q])} strokeWidth={12} />
      ))}
      <polyline points={pts(arrow)} strokeWidth={16} stroke={c.line} />
      <polyline points={`${head(0.45)} ${end.x},${end.y} ${head(-0.45)}`} strokeWidth={16} stroke={c.line} />
      <text {...toSvg(arrow[0]!)} dx={120} dy={-120} fontSize={170} fontFamily="var(--font-mono)" fill={c.muted} stroke="none">
        UP
      </text>
    </g>
  );
}

function Tick({ at, c }: { at: Vec; c: Colors }) {
  return <line x1={at.x - 90} y1={at.y + 90} x2={at.x + 90} y2={at.y - 90} stroke={c.line} strokeWidth={18} />;
}

/** A dimension chain along a horizontal or vertical line in SVG space. */
function DimensionChain({ stops, offset, horizontal, c, base }: { stops: number[]; offset: number; horizontal: boolean; c: Colors; base: number }) {
  const P = (s: number): Vec => (horizontal ? { x: s, y: base + offset } : { x: base - offset, y: s });
  return (
    <g>
      <polyline points={`${P(stops[0]!).x},${P(stops[0]!).y} ${P(stops[stops.length - 1]!).x},${P(stops[stops.length - 1]!).y}`} stroke={c.line} strokeWidth={10} />
      {stops.map((s) => (
        <Tick key={s} at={P(s)} c={c} />
      ))}
      {stops.slice(1).map((s, i) => {
        const a = stops[i]!;
        const mid = P((a + s) / 2);
        const label = `${(Math.abs(s - a) / 1000).toFixed(2)}`;
        return horizontal ? (
          <text key={s} x={mid.x} y={mid.y - 110} fontSize={190} textAnchor="middle" fontFamily="var(--font-mono)" fill={c.text}>
            {label}
          </text>
        ) : (
          <text key={s} x={mid.x - 110} y={mid.y} fontSize={190} textAnchor="middle" fontFamily="var(--font-mono)" fill={c.text} transform={`rotate(-90 ${mid.x - 110} ${mid.y})`}>
            {label}
          </text>
        );
      })}
    </g>
  );
}

function NorthArrow({ at, angleDeg, c }: { at: Vec; angleDeg: number; c: Colors }) {
  const { north } = compass(angleDeg);
  const rot = (Math.atan2(north.x, north.y) * 180) / Math.PI; // clockwise from up
  return (
    <g transform={`translate(${at.x} ${at.y})`} aria-hidden>
      <circle r={520} fill="none" stroke={c.line} strokeWidth={14} />
      <g transform={`rotate(${rot})`}>
        <path d="M0 -440 L170 260 L0 150 L-170 260 Z" fill={c.line} />
        <text y={-560} fontSize={220} textAnchor="middle" fontFamily="var(--font-mono)" fill={c.text} transform={`rotate(${-rot} 0 -650)`}>
          N
        </text>
      </g>
    </g>
  );
}

export function PlanDrawing({
  design,
  level = 0,
  title,
  showLabels = true,
  showAreas = true,
  showDimensions = true,
  showNorth = true,
  showSite = false,
  showBuilding = true,
  highlight = [],
  roomNames = {},
  underlay,
  overlay,
  tone = "paper",
  className,
  animate = false,
}: PlanDrawingProps) {
  const floor = floorAt(design, level);
  const c = palette[tone];
  const fb = floorBounds(floor);
  const site = design.site;
  const plot = boundsOf(site.boundary);
  const content: Bounds = showSite ? { ...plot, minY: plot.minY - 2400 } : fb;
  const margin = { left: showDimensions ? 2300 : 900, right: showNorth ? 1700 : 900, top: showNorth ? 1800 : 900, bottom: showDimensions ? 2300 : 900 };
  const viewBox = [content.minX - margin.left, -content.maxY - margin.top, content.maxX - content.minX + margin.left + margin.right, content.maxY - content.minY + margin.top + margin.bottom].join(" ");

  // Dimension stops from interior walls meeting the south and west exterior walls.
  const xStops = [...new Set(floor.walls.filter((w) => w.start.x === w.end.x && Math.min(w.start.y, w.end.y) === fb.minY).map((w) => w.start.x).concat([fb.minX, fb.maxX]))].sort((a, b) => a - b);
  const yStops = [...new Set(floor.walls.filter((w) => w.start.y === w.end.y && Math.min(w.start.x, w.end.x) === fb.minX).map((w) => w.start.y).concat([fb.minY, fb.maxY]))].sort((a, b) => a - b);
  const buildable = buildableRect(site.boundary, site.setbacks?.defaultMm ?? 0, site.setbacks?.perEdge ?? []);

  let order = 0;
  const stagger = () => (animate ? { style: { animationDelay: `${(order++) * 28}ms` }, className: "plan-in" } : {});

  return (
    <svg viewBox={viewBox} role="img" aria-label={title} className={className} preserveAspectRatio="xMidYMid meet">
      <title>{title}</title>
      {showSite ? (
        <g>
          <rect x={plot.minX - 1200} y={-plot.minY} width={plot.maxX - plot.minX + 2400} height={2200} fill={tone === "night" ? "rgb(233 229 218 / 0.06)" : "var(--color-paper-deep)"} />
          <text x={(plot.minX + plot.maxX) / 2} y={-plot.minY + 1350} fontSize={260} textAnchor="middle" fontFamily="var(--font-mono)" letterSpacing={60} fill={c.muted}>
            ROAD
          </text>
          <polygon points={pts(site.boundary)} fill="none" stroke={c.line} strokeWidth={30} strokeDasharray="300 120 40 120" />
          <rect x={buildable.minX} y={-buildable.maxY} width={buildable.maxX - buildable.minX} height={buildable.maxY - buildable.minY} fill="none" stroke={c.faint} strokeWidth={20} strokeDasharray="120 90" />
        </g>
      ) : null}

      {showBuilding ? (
      <>
      <g>
        {floor.rooms.map((room) => (
          <polygon key={room.id} points={pts(room.boundary)} fill={roomFill(room, c, highlight.includes(room.id))} {...stagger()} />
        ))}
      </g>
      {underlay}
      {floor.staircases?.map((s) => <StairSymbol key={s.id} stair={s} c={c} />)}

      <g>
        {floor.walls.map((wall) => {
          const len = wallLength(wall);
          const half = wall.thicknessMm / 2;
          return solidIntervals(wall, floor.openings ?? []).map((seg) => (
            <polygon
              key={`${wall.id}-${seg.from}`}
              points={pts(wallRect(wall, seg.from, seg.to, seg.from === 0 ? half : 0, Math.abs(seg.to - len) < 0.5 ? half : 0))}
              fill={wall.kind === "parapet" ? c.parapet : c.wall}
              {...stagger()}
            />
          ));
        })}
      </g>

      <g>
        {(floor.openings ?? []).map((o) => {
          const wall = floor.walls.find((w) => w.id === o.wallId);
          if (!wall) return null;
          if (o.kind === "door") return <DoorSymbol key={o.id} wall={wall} opening={o} c={c} />;
          if (o.kind === "window") return <WindowSymbol key={o.id} wall={wall} opening={o} c={c} />;
          return <PassageSymbol key={o.id} wall={wall} opening={o} c={c} />;
        })}
      </g>

      {showLabels ? (
        <g>
          {floor.rooms.map((room) => (
            <RoomLabel key={room.id} room={room} floor={floor} c={c} name={roomNames[room.id] ?? room.name} showArea={showAreas} />
          ))}
        </g>
      ) : null}

      </>
      ) : null}

      {showDimensions && showBuilding ? (
        <g>
          <DimensionChain stops={xStops} offset={900} horizontal c={c} base={-fb.minY} />
          <DimensionChain stops={[fb.minX, fb.maxX]} offset={1650} horizontal c={c} base={-fb.minY} />
          <DimensionChain stops={yStops.map((y) => -y).sort((a, b) => a - b)} offset={900} horizontal={false} c={c} base={fb.minX} />
          <DimensionChain stops={[-fb.maxY, -fb.minY]} offset={1650} horizontal={false} c={c} base={fb.minX} />
        </g>
      ) : null}

      {showNorth ? <NorthArrow at={{ x: content.maxX + margin.right / 2 - 200, y: -content.maxY - margin.top / 2 + 200 }} angleDeg={site.northAngleDeg ?? 0} c={c} /> : null}
      {overlay}
    </svg>
  );
}

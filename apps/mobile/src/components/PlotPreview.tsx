/**
 * A to-scale drawing of the plot boundary as entered: corners, side lengths,
 * road sides and a north arrow. It draws only what the user typed; setbacks
 * are listed, not drawn, because the buildable area is the geometry engine's
 * job (Phase 4).
 */
import type { Point } from "@archnova/shared-types";
import { View } from "react-native";
import Svg, { G, Line, Polygon, Text as SvgText } from "react-native-svg";

import { compass } from "@/lib/project/orientation";
import { formatLength, type Units } from "@/lib/units";
import { colors } from "@/theme";

type Props = {
  points: Point[];
  roads: boolean[];
  edgeLabels: string[];
  northAngleDeg: number;
  units: Units;
  title: string;
  height?: number;
};

const VIEW = 1000;
const PAD = 200;

export function PlotPreview({ points, roads, edgeLabels, northAngleDeg, units, title, height = 300 }: Props) {
  if (points.length < 3) return null;
  const xs = points.map((p) => p.x);
  const ys = points.map((p) => p.y);
  const minX = Math.min(...xs);
  const maxX = Math.max(...xs);
  const minY = Math.min(...ys);
  const maxY = Math.max(...ys);
  const scale = (VIEW - 2 * PAD) / Math.max(maxX - minX, maxY - minY, 1);
  const offX = (VIEW - (maxX - minX) * scale) / 2;
  const offY = (VIEW - (maxY - minY) * scale) / 2;
  // SVG y grows downwards; plan +y is up.
  const toSvg = (p: Point) => ({ x: offX + (p.x - minX) * scale, y: VIEW - (offY + (p.y - minY) * scale) });
  const svgPoints = points.map(toSvg);
  const centre = svgPoints.reduce((a, p) => ({ x: a.x + p.x / svgPoints.length, y: a.y + p.y / svgPoints.length }), { x: 0, y: 0 });

  const { north } = compass(northAngleDeg);
  const arrow = { x: VIEW - 80, y: 90 };
  const tip = { x: arrow.x + north.x * 55, y: arrow.y - north.y * 55 };
  const tail = { x: arrow.x - north.x * 40, y: arrow.y + north.y * 40 };

  return (
    <View role="img" aria-label={title} style={{ width: "100%", height, backgroundColor: colors.paperRaised, borderWidth: 1, borderColor: colors.rule }}>
      <Svg width="100%" height="100%" viewBox={`0 0 ${VIEW} ${VIEW}`} preserveAspectRatio="xMidYMid meet">
        <Polygon points={svgPoints.map((p) => `${p.x},${p.y}`).join(" ")} fill={colors.sageWash} stroke={colors.ink} strokeWidth={4} />
        {svgPoints.map((a, i) => {
          const b = svgPoints[(i + 1) % svgPoints.length]!;
          const mid = { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 };
          // Push the label outwards, away from the centre.
          const dx = mid.x - centre.x;
          const dy = mid.y - centre.y;
          const len = Math.hypot(dx, dy) || 1;
          const ux = dx / len;
          const uy = dy / len;
          const label = { x: mid.x + ux * 26, y: mid.y + uy * 40 };
          // Side labels sit beside the edge, top and bottom labels centred on it.
          const anchor = ux > 0.6 ? "start" : ux < -0.6 ? "end" : "middle";
          const real = Math.hypot(points[(i + 1) % points.length]!.x - points[i]!.x, points[(i + 1) % points.length]!.y - points[i]!.y);
          return (
            <G key={i}>
              {roads[i] ? <Line x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke={colors.accent} strokeWidth={14} strokeLinecap="round" /> : null}
              <SvgText x={label.x} y={label.y - 6} fontSize={32} textAnchor={anchor} fill={roads[i] ? colors.accentDeep : colors.inkSoft}>
                {roads[i] ? `${edgeLabels[i] ?? ""} · road` : (edgeLabels[i] ?? "")}
              </SvgText>
              <SvgText x={label.x} y={label.y + 28} fontSize={28} textAnchor={anchor} fill={colors.graphite}>
                {formatLength(real, units)}
              </SvgText>
            </G>
          );
        })}
        <G>
          <Line x1={tail.x} y1={tail.y} x2={tip.x} y2={tip.y} stroke={colors.ink} strokeWidth={5} />
          <Polygon
            points={`${tip.x},${tip.y} ${tip.x - north.x * 18 + north.y * 12},${tip.y + north.y * 18 + north.x * 12} ${tip.x - north.x * 18 - north.y * 12},${tip.y + north.y * 18 - north.x * 12}`}
            fill={colors.ink}
          />
          <SvgText x={tip.x + north.x * 26} y={tip.y - north.y * 26 + 10} fontSize={30} fontWeight="bold" textAnchor="middle" fill={colors.ink}>
            N
          </SvgText>
        </G>
      </Svg>
    </View>
  );
}

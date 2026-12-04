import { ImageResponse } from "next/og";
import { sampleDesign } from "@/content/sample-design";
import { floorAt } from "@/lib/plan/floors";

export const alt = "ArchNova — architectural design from the plot up";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

/** Social card: the brand line and the sample's ground-floor walls, drawn from the design data. */
export default function OpengraphImage() {
  const floor = floorAt(sampleDesign, 0);
  const s = 0.034;
  const ox = 700;
  const oy = 585;
  return new ImageResponse(
    (
      <div style={{ width: "100%", height: "100%", display: "flex", background: "#151613", color: "#e9e5da", padding: 72, position: "relative" }}>
        <div style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", width: 600 }}>
          <div style={{ fontSize: 26, letterSpacing: 6, color: "#a9a496" }}>ARCHNOVA</div>
          <div style={{ display: "flex", flexDirection: "column" }}>
            <div style={{ fontSize: 76, lineHeight: 1.02, fontFamily: "serif" }}>Design the house your plot can hold.</div>
            <div style={{ fontSize: 26, marginTop: 28, color: "#a9a496" }}>Floor plans in 2D and 3D, with optional Vastu guidance. Early access.</div>
          </div>
        </div>
        <svg width={1200} height={630} style={{ position: "absolute", left: 0, top: 0 }}>
          {floor.walls.map((w) => (
            <line
              key={w.id}
              x1={ox + w.start.x * s}
              y1={oy - w.start.y * s}
              x2={ox + w.end.x * s}
              y2={oy - w.end.y * s}
              stroke={w.kind === "exterior" ? "#e9e5da" : "#a9a496"}
              strokeWidth={w.kind === "exterior" ? 7 : 3}
            />
          ))}
          <circle cx={ox + 5250 * s} cy={oy - 3000 * s} r={7} fill="#e07a5f" />
        </svg>
      </div>
    ),
    size,
  );
}

/**
 * A tiny 3D renderer for SVG: turns the design into shaded polygons seen from
 * an orbit camera. Walls are extruded from the plan with real openings (door
 * heads, window sills) cut out; floors become slabs. Faces are back-face culled
 * and painted far-to-near within each layer (slab → room floors → walls).
 */
import { fullFloor } from "./floors";
import type { DesignDocument, Floor } from "@archnova/design-schema";
import { floorBounds, pointAlong, wallPieces, type Vec } from "./geometry";

export type Camera = {
  /** Rotation about the vertical axis, degrees. −45 views from the south-east. */
  yaw: number;
  /** 0 looks straight down (a plan); larger values tilt towards the horizon. */
  pitch: number;
};

export type Vec3 = { x: number; y: number; z: number };
export type Shade = "top" | "side-light" | "side-dark" | "floor" | "slab";

export type Face = {
  key: string;
  points: Vec[]; // screen space
  depth: number; // larger = nearer the viewer
  shade: Shade;
  roomType?: string;
  roomId?: string;
};

const rad = (deg: number) => (deg * Math.PI) / 180;

export function projector(camera: Camera) {
  const t = rad(camera.yaw);
  const p = rad(camera.pitch);
  const [ct, st, cp, sp] = [Math.cos(t), Math.sin(t), Math.cos(p), Math.sin(p)];
  // Direction from the scene towards the viewer (for culling and depth).
  const toViewer: Vec3 = { x: -st * sp, y: -ct * sp, z: cp };
  return {
    toViewer,
    project(v: Vec3): Vec {
      const xr = v.x * ct - v.y * st;
      const yr = v.x * st + v.y * ct;
      return { x: xr, y: -(yr * cp) - v.z * sp };
    },
    depth(v: Vec3): number {
      return v.x * toViewer.x + v.y * toViewer.y + v.z * toViewer.z;
    },
  };
}

type Quad = { corners: Vec3[]; normal: Vec3; shade: Shade };

/** The six faces of an oriented box: base rectangle (4 points, CCW) extruded z0..z1. */
function boxFaces(base: Vec[], z0: number, z1: number): Quad[] {
  const lo = base.map((b) => ({ x: b.x, y: b.y, z: z0 }));
  const hi = base.map((b) => ({ x: b.x, y: b.y, z: z1 }));
  const faces: Quad[] = [
    { corners: hi, normal: { x: 0, y: 0, z: 1 }, shade: "top" },
    { corners: [...lo].reverse(), normal: { x: 0, y: 0, z: -1 }, shade: "side-dark" },
  ];
  for (let i = 0; i < base.length; i++) {
    const a = base[i]!;
    const b = base[(i + 1) % base.length]!;
    const len = Math.hypot(b.x - a.x, b.y - a.y) || 1;
    // Outward normal of a CCW polygon edge.
    const normal = { x: (b.y - a.y) / len, y: -(b.x - a.x) / len, z: 0 };
    faces.push({
      corners: [lo[i]!, lo[(i + 1) % base.length]!, hi[(i + 1) % base.length]!, hi[i]!],
      normal,
      shade: "side-light",
    });
  }
  return faces;
}

const ccw = (pts: Vec[]): Vec[] => {
  let s = 0;
  pts.forEach((a, i) => {
    const b = pts[(i + 1) % pts.length]!;
    s += a.x * b.y - b.x * a.y;
  });
  return s >= 0 ? pts : [...pts].reverse();
};

export type SceneOptions = {
  levels: number[];
  /** 0..1 — scales wall heights, for the "extrude from plan" animation. */
  extrusion: number;
  /** Vertical gap added between floors, mm ("exploded" view). */
  explode: number;
};

function floorElevation(design: DesignDocument, floor: Floor, explode: number): number {
  let z = 0;
  for (const f of design.building.floors) {
    if (f.level === floor.level) break;
    if (f.level >= 0) z += f.heightMm + explode;
  }
  return z;
}

export function buildScene(design: DesignDocument, camera: Camera, options: SceneOptions): Face[][] {
  const proj = projector(camera);
  const layers: Face[][] = [];
  const toFace = (q: Quad, key: string, extra: Partial<Face> = {}): Face | null => {
    const facing = q.normal.x * proj.toViewer.x + q.normal.y * proj.toViewer.y + q.normal.z * proj.toViewer.z;
    if (facing <= 1e-6) return null;
    const c = q.corners.reduce((acc, v) => ({ x: acc.x + v.x / 4, y: acc.y + v.y / 4, z: acc.z + v.z / 4 }), { x: 0, y: 0, z: 0 });
    let shade = q.shade;
    if (shade === "side-light") {
      // Light from the south-east: faces turned towards +x / −y are lighter.
      shade = q.normal.x - q.normal.y > 0.2 ? "side-light" : "side-dark";
    }
    return { key, points: q.corners.map((v) => proj.project(v)), depth: proj.depth(c), shade, ...extra };
  };
  const sortFar = (faces: (Face | null)[]): Face[] =>
    faces.filter((f): f is Face => f !== null).sort((a, b) => a.depth - b.depth);

  for (const floor of design.building.floors.map(fullFloor)) {
    if (!options.levels.includes(floor.level)) continue;
    const z = floorElevation(design, floor, options.explode);
    const fb = floorBounds(floor);
    const slabBase = ccw([
      { x: fb.minX - 300, y: fb.minY - 300 },
      { x: fb.maxX + 300, y: fb.minY - 300 },
      { x: fb.maxX + 300, y: fb.maxY + 300 },
      { x: fb.minX - 300, y: fb.maxY + 300 },
    ]);
    layers.push(
      sortFar(
        boxFaces(slabBase, z - 150, z).map((q, i) =>
          toFace({ ...q, shade: q.shade === "top" ? "slab" : q.shade }, `${floor.id}-slab-${i}`),
        ),
      ),
    );
    layers.push(
      sortFar(
        floor.rooms.map((room) =>
          toFace(
            { corners: room.boundary.map((pt) => ({ x: pt.x, y: pt.y, z: z + 1 })), normal: { x: 0, y: 0, z: 1 }, shade: "floor" },
            `${floor.id}-${room.id}`,
            { roomType: room.type, roomId: room.id },
          ),
        ),
      ),
    );
    const wallFaces: (Face | null)[] = [];
    for (const wall of floor.walls) {
      const height = (wall.heightMm ?? floor.heightMm) * options.extrusion;
      if (height <= 1) continue;
      const half = wall.thicknessMm / 2;
      // Extend pieces that touch a wall end so corners close.
      for (const [i, piece] of wallPieces(wall, floor.openings, wall.heightMm ?? floor.heightMm).entries()) {
        const z0 = piece.z0 * options.extrusion;
        const z1 = piece.z1 * options.extrusion;
        if (z1 - z0 < 1) continue;
        const from = piece.from === 0 ? -half : piece.from;
        const to = Math.abs(piece.to - Math.hypot(wall.end.x - wall.start.x, wall.end.y - wall.start.y)) < 0.5 ? piece.to + half : piece.to;
        const base = ccw([pointAlong(wall, from, -half), pointAlong(wall, to, -half), pointAlong(wall, to, half), pointAlong(wall, from, half)]);
        boxFaces(base, z + z0, z + z1).forEach((q, j) => wallFaces.push(toFace(q, `${wall.id}-${i}-${j}`)));
      }
    }
    layers.push(sortFar(wallFaces));
  }
  return layers;
}

export function sceneBounds(layers: Face[][]) {
  let minX = Infinity;
  let minY = Infinity;
  let maxX = -Infinity;
  let maxY = -Infinity;
  for (const layer of layers)
    for (const f of layer)
      for (const p of f.points) {
        minX = Math.min(minX, p.x);
        minY = Math.min(minY, p.y);
        maxX = Math.max(maxX, p.x);
        maxY = Math.max(maxY, p.y);
      }
  return { minX, minY, maxX, maxY };
}

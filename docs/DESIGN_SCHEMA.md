# Design Schema (v1.0.0)

Status: **Implemented and tested** (structure and validation). Used by the
versions API (Phase 2), the app (Phase 3) and the geometry engine (Phase 4).
**Unchanged at 1.0.0 by Phases 4 and 5 (so far)**: the engines read documents
and compute everything else. The Phase 5 programme (normalised requirements,
`POST /generation/normalize`) is generator input: it is not part of the design
document and is not stored.

| Artefact | Path | Edited by |
|---|---|---|
| Source of truth (Pydantic) | `backend/app/schemas/design/models.py` | hand |
| Version upgrades | `backend/app/schemas/design/migrations.py` | hand |
| JSON Schema | `packages/design-schema/schema/design.schema.json` | generated |
| TypeScript types | `packages/design-schema/src/design.generated.ts` | generated |
| Fixtures | `packages/design-schema/fixtures/*.json` | hand |

Regenerate after changing the models: `pnpm schema:generate` (backend venv
active). `pnpm schema:check` fails when generated files are stale.

## Conventions

- **Units:** millimetres everywhere. `metadata.displayUnits` only affects
  display.
- **JSON keys:** camelCase (`wallId`, `heightMm`). Python uses snake_case
  internally via aliases.
- **Coordinates:** plot-local plane. +x is the plot's right, +y the plot's up.
  `site.northAngleDeg` is the clockwise angle from +y to true north (0 means
  +y is north; 90 means +x is north).
- **Polygons:** counter-clockwise vertex lists, at least 3 vertices, first
  vertex not repeated at the end, non-zero area. Edge `i` runs from vertex `i`
  to vertex `(i+1) % n`; roads and setbacks refer to edges by this index.
- **Room boundaries follow wall centrelines.** Clear (carpet) dimensions are
  derived by subtracting half of each bounding wall's thickness.
- **Openings** are hosted by a wall: `offsetMm` is the distance along the wall
  from its `start` to the opening's near edge. Door swing is described relative
  to the wall's direction (`hingeEnd`, `swingSide`).
- **Floors** are ordered by `level`, consecutive, and include level 0 (ground).
  Negative levels are basements. Elevations are derived:
  `ground = plinthHeightMm`; each floor above adds the height of the one below.
- **IDs** match `^[A-Za-z0-9_-]{1,64}$` and are unique across the whole
  document, so an operation can name any element unambiguously.

## Structure

```text
DesignDocument
├─ schemaVersion: "1.0.0"
├─ metadata: name, displayUnits, provenance (manual|generator|assistant|import), generatorVersion
├─ site
│  ├─ boundary: Polygon
│  ├─ northAngleDeg
│  ├─ roads[]: edgeIndex, widthMm, name
│  └─ setbacks: defaultMm, perEdge[]: edgeIndex, distanceMm
├─ constraints: source (user|regulation), maxFloors, maxHeightMm,
│               maxGroundCoverageRatio, maxFloorAreaRatio
└─ building
   ├─ plinthHeightMm, defaults (wall thicknesses, floor height), roof (type, parapet, pitch)
   └─ floors[]: id, level, name, heightMm
      ├─ rooms[]: id, name, type, boundary, ceilingHeightMm?
      ├─ walls[]: id, start, end, thicknessMm, kind, heightMm?, loadBearing
      ├─ openings[]: id, wallId, kind (door|window|passage), offsetMm, widthMm,
      │              heightMm, sillHeightMm, door{…} | window{…}
      ├─ staircases[]: id, type, boundary, toLevel, widthMm, riserHeightMm, treadDepthMm
      └─ furniture[]: id, catalogId, label, center, rotationDeg, widthMm, depthMm, heightMm?, roomId?
```

## What the schema validates (and what it does not)

Rejected at parse time:

- wrong types, out-of-range values (lengths ≤ 0 or > 1 km), NaN/Infinity,
  unknown keys
- clockwise, degenerate or self-closing-duplicate polygons
- road/setback edge indices outside the boundary
- openings on a wall from another floor, past the end of their wall, or taller
  than the wall; `door`/`window` specs on the wrong opening kind
- furniture referencing a room on another floor; zero-length walls
- duplicate IDs anywhere; unordered, gapped or ground-less floor stacks;
  stairs leading to a non-existent level; sloped roofs without pitch

Deliberately **not** rejected here; the geometry engine reports them as
issues (rule id in brackets; full catalogue at `GET /api/v1/geometry/rules`)
so users can open and repair the design:

- self-intersecting plot or room boundaries (`plot.self_intersecting`,
  `room.self_intersecting`)
- setbacks deeper than the plot, empty, split or narrow buildable areas
  (`setback.*`, `buildable.*`)
- rooms overlapping, outside the plot or in a setback (`room.overlap`,
  `room.outside_plot`, `room.outside_buildable`), and rooms below user-given
  minimum sizes (`room.min_dimension`)
- walls crossing without a junction, duplicated or colliding, in a setback or
  off every room boundary (`wall.*`)
- openings past their wall or taller than it — also rejected by the schema;
  the engine checks again for documents built without it — overlapping each
  other, cutting into a joining wall or leaving very short piers
  (`opening.*`)
- stairs that skip a level, do not fit their footprint or rise into a room,
  floors no stair reaches, overhangs and unsupported load-bearing walls
  (`stair.*`, `floor.*`, `structure.*`)
- exceeding `constraints` (`limit.*`) and the project's brief
  (`programme.room_count`)

## Derived geometry (not stored)

The engine (`backend/app/engines/geometry`, ARCHITECTURE.md ADR-021…025)
computes, and never writes back:

- **Plot:** area, perimeter, bounds, convexity, interior angles, per-edge
  length, outward true-north bearing and compass point, side relative to the
  front (the widest road's edge, else edge 0), depth from each edge, and the
  boundary in (east, north) coordinates using `northAngleDeg`.
- **Buildable area:** every point at least each edge's setback from that edge
  (distance to the edge segment), minus restriction zones supplied with the
  request. Right-angled and acute corners stay sharp; reflex corners and
  obtuse corners with unequal setbacks give arcs (64 segments per quarter
  circle). Possibly several regions.
- **Rooms:** three outlines and their dimensions — *centreline* (the stored
  boundary), *clear* (moved inward by half the thickness of the wall on each
  edge; carpet area) and *external* (moved outward by the same). Width is the
  shorter side of the bounding rectangle on the axis of the room's longest
  edge. Adjacency is the length of shared boundary and how it is crossed
  (door, passage, open, wall).
- **Walls:** footprint rectangle (flat ends at the centreline end points),
  rooms on the left and right (probed 20 mm beyond each face), whether it
  faces the outside, and junctions (corner, tee, continuation).
- **Openings:** start/end offsets and points, head height, and the rooms on
  each side (or `outside`).
- **Floors and building:** elevations (plinth, then cumulative heights),
  gross area (rooms' external outlines plus wall bodies), enclosed area
  (excluding balconies, terraces, gardens, parking), ground coverage,
  floor-area ratio and height (plinth + floors at or above ground + flat-roof
  parapet; sloped-roof ridges are not modelled).

Tolerance: points within 0.5 mm are the same point (the schema's own
tolerance); reported lengths are rounded to 0.1 mm and areas to 1 mm².

The JSON Schema checks shape only. Reference and orientation rules exist only
in the backend, which is the authority.

## Versioning and compatibility

- Every document carries `schemaVersion`. Stored versions are never rewritten.
- On read, `load_document()` upgrades old documents step by step through
  registered upgraders, then validates.
- Additive optional fields → minor version. Renames, removals, or meaning
  changes → major version with an upgrader and an old-version fixture test.
- Unknown or missing versions are rejected with `UnsupportedSchemaVersionError`.

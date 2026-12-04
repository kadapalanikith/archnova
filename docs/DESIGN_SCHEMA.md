# Design Schema (v1.0.0)

Status: **Implemented and tested** (structure and validation). Not yet used by
any API or UI.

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

Deliberately **not** rejected here; the geometry engine (Phase 4) will report
these as issues so users can repair them:

- room overlaps, rooms outside the buildable area, walls not matching rooms,
  self-intersecting polygons, exceeding `constraints` (e.g. too many floors),
  stairs not aligned between floors.

The JSON Schema checks shape only. Reference and orientation rules exist only
in the backend, which is the authority.

## Versioning and compatibility

- Every document carries `schemaVersion`. Stored versions are never rewritten.
- On read, `load_document()` upgrades old documents step by step through
  registered upgraders, then validates.
- Additive optional fields → minor version. Renames, removals, or meaning
  changes → major version with an upgrader and an old-version fixture test.
- Unknown or missing versions are rejected with `UnsupportedSchemaVersionError`.

# API Documentation

Base path: `/api/v1`. The machine-readable contract is the OpenAPI schema at
`/openapi.json`, browsable at `/docs`; both are disabled in production.

## Conventions

- **JSON keys are camelCase** in requests and responses (matching the design
  schema). Unknown request fields are rejected (422).
- **IDs** are UUIDs. A malformed ID in a path gives 422.
- **Authentication:** `Authorization: Bearer <accessToken>` on every endpoint
  except `/health*` and `/auth/*` (other than `/auth/logout-all`).
- **Ownership:** anything under `/projects/{projectId}` belongs to the caller.
  Another user's project, a deleted project and a non-existent project all give
  the same **404**; the API never reveals that someone else's project exists.
- **Pagination:** `?limit=1..100` (default 20) and `?offset=0..100000`. The
  response is `{ items, total, limit, offset }`.
- **Body size:** requests above `ARCHNOVA_MAX_REQUEST_BYTES` (default 5 MiB)
  get **413**.
- **Timestamps** are ISO 8601 in UTC.

### Errors

Every error, including 404, 405, 413, 422 and 500, has this shape:

```json
{ "error": { "code": "version_conflict", "message": "Human-readable text.", "details": [] } }
```

For validation errors, `details` holds `{ "loc": [...], "message": "...", "type": "..." }`.
Submitted values are never echoed back.

| Status | `code` values |
|---|---|
| 400 | `invalid_current_password`, `invalid_reset_token`, `bad_request` |
| 401 | `unauthorized` (no token), `invalid_token`, `session_ended`, `invalid_credentials`, `invalid_refresh_token` |
| 404 | `not_found`, `site_not_set`, `requirements_not_set` |
| 405 | `method_not_allowed` |
| 409 | `email_taken`, `version_conflict` |
| 413 | `payload_too_large` |
| 422 | `validation_error`, `invalid_design`, `invalid_plot`, `design_too_large` |
| 500 | `internal_error` (details are logged, never returned) |
| 503 | `database_not_configured`, `database_unavailable` |

## System

| Method | Path | Response |
|---|---|---|
| GET | `/health` | 200 `{ status: "ok", designSchemaVersion: "1.0.0" }`. Liveness; no DB access. |
| GET | `/health/ready` | 200 `{ status: "ok", database: "ok" }` or 503. Readiness. |

`/health` changed from `design_schema_version` to `designSchemaVersion` in
Phase 2, to match the camelCase convention. It had no consumers.

## Authentication — `/auth`

Tokens: the **access token** is a JWT valid for 15 minutes
(`ARCHNOVA_ACCESS_TOKEN_TTL_SECONDS`). It is bound to a server-side session,
which is checked on every request. The **refresh token** is opaque, valid for
30 days from sign-in (`ARCHNOVA_REFRESH_TOKEN_TTL_DAYS`), and **single-use**:
each refresh returns a new pair. Presenting an already-used refresh token
revokes the whole session (theft detection).

`TokenPair` = `{ tokenType: "bearer", accessToken, accessTokenExpiresAt, refreshToken, refreshTokenExpiresAt }`
`User` = `{ id, email, displayName, preferredUnits: "metric"|"imperial", emailVerified, createdAt }`

| Method | Path | Body | Success | Errors |
|---|---|---|---|---|
| POST | `/auth/register` | `{ email, password, displayName }` | 201 `{ user, tokens }` | 409 `email_taken`, 422 |
| POST | `/auth/login` | `{ email, password }` | 200 `{ user, tokens }` | 401 `invalid_credentials` |
| POST | `/auth/refresh` | `{ refreshToken }` | 200 `TokenPair` | 401 `invalid_refresh_token` |
| POST | `/auth/logout` | `{ refreshToken }` | 204 (idempotent) | — |
| POST | `/auth/logout-all` | — (authenticated) | 204, ends every session | 401 |
| POST | `/auth/password-reset/request` | `{ email }` | 202 always | 422 |
| POST | `/auth/password-reset/confirm` | `{ token, newPassword }` | 204, ends every session | 400 `invalid_reset_token` |

Rules:
- Emails are trimmed and lower-cased; uniqueness ignores case.
- Passwords are 10–128 characters, not only whitespace, and contain at least 4
  distinct characters. They are stored as Argon2id hashes.
- Login answers the same way for an unknown email and a wrong password.
- A reset link is single-use, expires after 30 minutes
  (`ARCHNOVA_PASSWORD_RESET_TTL_MINUTES`), and requesting a new one invalidates
  older ones. The request endpoint never reveals whether an account exists.

## Account — `/me`

| Method | Path | Body | Success |
|---|---|---|---|
| GET | `/me` | — | 200 `User` |
| PATCH | `/me` | `{ displayName?, preferredUnits? }` | 200 `User` |
| POST | `/me/password` | `{ currentPassword, newPassword }` | 204; other sessions are signed out, this one stays |

## Projects — `/projects`

`Project` = `{ id, name, description, status: "draft"|"active"|"archived", currentVersionId, hasSite, hasRequirements, floorCount, createdAt, updatedAt }`

| Method | Path | Body | Success |
|---|---|---|---|
| GET | `/projects?limit&offset&status&q&sort` | — | 200 `Page<Project>`. `q` (≤120 chars) matches name or description, case-insensitively, wildcards literal. `sort`: `updated` (default, most recent first), `created` (newest first), `name` (A–Z, case-insensitive) |
| POST | `/projects` | `{ name (1–120), description? (≤2000) }` | 201 `Project` |
| GET | `/projects/{id}` | — | 200 `Project` |
| PATCH | `/projects/{id}` | `{ name?, description?, status? }` | 200 `Project` |
| DELETE | `/projects/{id}` | — | 204. Soft delete: hidden from the API, data kept |
| POST | `/projects/{id}/duplicate` | `{ name? }` | 201 `Project`: copies the site, floors, requirements and current design (as version 1, `source: "duplicate"`); default name "<name> (copy)" |

### Site

| Method | Path | Body | Success |
|---|---|---|---|
| GET | `/projects/{id}/site` | — | 200 `{ site, constraints, updatedAt }`; 404 `site_not_set` |
| PUT | `/projects/{id}/site` | `{ site, constraints? }` | 200, same shape |

`site` and `constraints` are the canonical design-schema objects (`Site`,
`DesignConstraints`; see DESIGN_SCHEMA.md) and get the same validation. For
example, a clockwise boundary is rejected with 422.

### Requirements (the brief)

Added in Phase 3 (ADR-018). Project input, not part of the design document.

| Method | Path | Body | Success |
|---|---|---|---|
| GET | `/projects/{id}/requirements` | — | 200 `{ requirements, updatedAt }`; 404 `requirements_not_set` |
| PUT | `/projects/{id}/requirements` | `{ requirements }` | 200, same shape. Replaces the brief; omitted fields take their defaults |

`BuildingRequirements` (counts are for the whole building):

| Field | Type | Default | Rule |
|---|---|---|---|
| `bedrooms`, `bathrooms` | int | 2, 2 | 0–20 |
| `attachedBathrooms` | int | 1 | ≤ bathrooms and ≤ bedrooms |
| `kitchen` | `{ count 0–3, style: closed\|semi_open\|open }` | 1, closed | |
| `livingRooms` | int | 1 | 0–5 |
| `dining` | `separate\|with_living\|with_kitchen\|none` | separate | |
| `parking` | `{ cars 0–10, twoWheelers 0–20, covered }` | 1, 0, true | |
| `balconies` | int | 0 | 0–20 |
| `staircase` | `internal\|external\|none` | internal | |
| `additionalRooms` | `[{ type, count 1–10 }]`, ≤ 8 | [] | `type` ∈ guest_bedroom, children_bedroom, pooja, study, utility, store, foyer, toilet; each once |
| `customRooms` | `[{ name 1–80, count 1–10, approxAreaSqm? (0, 500] }]`, ≤ 20 | [] | name not blank |
| `notes` | string | "" | ≤ 4000 chars |

Stored and returned in canonical form (every field present). Saving touches
the project's `updatedAt`.

### Floors

The floor programme: the floors the user intends to build. Saved designs carry
their own floors and are not forced to match this list (see KNOWN_LIMITATIONS).

| Method | Path | Body | Success |
|---|---|---|---|
| GET | `/projects/{id}/floors` | — | 200 `{ floors: [{ id, level, name, heightMm }] }` sorted by level |
| PUT | `/projects/{id}/floors` | `{ floors: [{ level, name, heightMm }] }` | 200. Replaces the whole list atomically |

Floors must include level 0, have unique and consecutive levels from −3 to 10,
and heights between 0 (exclusive) and 10 000 mm.

### Design versions

Versions are **immutable**. A save always creates a new version, and nothing
updates or deletes one: the API has no such endpoint (405) and a database
trigger rejects UPDATEs.

`VersionSummary` = `{ id, versionNumber, parentVersionId, restoredFromVersionId, schemaVersion, source, message, createdBy, createdAt, isCurrent }`
`source` is one of `manual | generator | assistant | import` (client-settable)
or `restore | duplicate` (server-only).

| Method | Path | Body | Success | Errors |
|---|---|---|---|---|
| GET | `/projects/{id}/versions?limit&offset` | — | 200 `Page<VersionSummary>`, newest first | |
| POST | `/projects/{id}/versions` | `{ baseVersionId, document, message?, source? }` | 201 `VersionSummary`; becomes current | 409 `version_conflict`, 422 `invalid_design` |
| GET | `/projects/{id}/versions/{versionId}` | — | 200 `VersionSummary` + `document` | 404 |
| POST | `/projects/{id}/versions/{versionId}/restore` | `{ baseVersionId, message? }` | 201: a **new** version whose document is a copy of `versionId` | 409, 404 |

**Optimistic concurrency.** `baseVersionId` must equal the project's current
version, or `null` for the first save. Otherwise the server answers **409**
`version_conflict` with `details: [{ currentVersionId }]` and saves nothing, so
two editors can never silently overwrite each other.

**Validation.** Every saved document goes through the canonical schema
(`load_document`: upgrade to the current schema version, then full validation).
The stored form is the canonical serialisation, with defaults filled in. Reads
return the document upgraded to the current schema version; `schemaVersion` in
the summary records the version it was saved with.

## Geometry engine — `/geometry` (Phase 4)

Deterministic geometry and validation over the canonical design document
(engine `1.0.0`, ADR-021…024). All endpoints need authentication. They are
pure computations: **nothing is saved**, and no endpoint here can change a
stored version. Equal requests give byte-identical responses.

| Method | Path | Body | Success | Errors |
|---|---|---|---|---|
| GET | `/geometry/rules` | — | 200 `{ engineVersion, disclaimer, rules: Rule[] }` sorted by id | |
| POST | `/geometry/plot-shape` | `PlotShapeIn` | 200 `{ boundary, sourceEdges, edgeLabels, reoriented }` | 422 `invalid_plot`, `validation_error` |
| POST | `/geometry/site` | `{ site, constraints?, options? }` | 200 `SiteAnalysis` | 422 `validation_error` |
| POST | `/geometry/analyze` | `{ document, options? }` | 200 `DesignAnalysis` | 422 `invalid_design`, `design_too_large` |
| POST | `/geometry/operations` | `{ document, operations[1..20], policy?, options? }` | 200 `OperationResult` (see below) | 422 `invalid_design`, `design_too_large`, `validation_error` |
| GET | `/projects/{id}/site/analysis` | — | 200 `SiteAnalysis` of the saved site | 404 `site_not_set` |
| GET | `/projects/{id}/versions/{versionId}/analysis` | — | 200 `DesignAnalysis` of a saved version | 404, 422 `design_too_large` |
| POST | `/projects/{id}/versions/{versionId}/analysis` | `{ options }` | as the GET, with options | 404, 422 |

The project-scoped analyses follow the ownership rules (404 for anyone
else's project) and, when the project has requirements, compare room counts
with the brief (`programme.room_count`).

**`PlotShapeIn`** builds a canonical (counter-clockwise) plot boundary:
`{ shape: "rectangle", widthMm, depthMm }`,
`{ shape: "tapered", widthMm, rearWidthMm, depthMm, rearOffsetMm? }` or
`{ shape: "polygon", corners: [{x, y}] }` (3–512 corners, either winding;
`reoriented` says whether they were reversed and `sourceEdges[k]` gives the
caller's edge number for boundary edge `k`). Crossing or coincident corners
give 422 `invalid_plot`.

**`options`** (`AnalysisOptions`, all optional):
`minWallSegmentMm` (default 100, ArchNova default for the shortest wall pier
beside an opening), `minUsableWidthMm` (default 1000, narrow-region warning),
`roomRules` (≤ 50 × `{ roomTypes[], minClearWidthMm?, minClearLengthMm?,
minClearAreaM2?, source: "user" | "regulation", reference? }`; ArchNova ships
no minimum sizes of its own) and `restrictions` (≤ 50 × `{ id, label, boundary }`
areas excluded from building).

### Results

All lengths are millimetres, areas mm² (with an `…M2` convenience value),
angles degrees. Reported values are rounded (lengths 0.1 mm, areas 1 mm²,
ratios 1e-6) and never `-0.0`.

- **`SiteAnalysis`** = `{ plot, buildable, report }`. `plot`: boundary, area,
  perimeter, bounds, convexity, per-vertex interior angles, per-edge length,
  outward true-north bearing and compass point, side (front/rear/left/right
  relative to the widest road), road and setback, depth from that edge, and the
  boundary in (east, north) coordinates. `buildable`: `status`
  (`ok | empty | invalid_plot`), regions (largest first, each with holes,
  area and width), total area, plot ratio, restricted area, and the coverage
  and floor-area caps derived from `constraints`.
- **`DesignAnalysis`** = `{ schemaVersion, plot, buildable, floors[], metrics,
  circulation, report }`. Per floor: elevation, height, gross and enclosed
  area, footprint regions, and per element — rooms (centreline, clear and
  external dimensions, clear outline, wall coverage, containment, adjacency
  with door/passage/open/wall connections), walls (length, footprint, rooms on
  each side, exterior-facing, shared, junctions, openings), openings (offsets,
  points, head height, rooms connected or `outside`) and stairs (rise, risers,
  treads, going, fit, arrival rooms). `metrics`: floors, height, ground
  coverage, total floor area, floor-area ratio, with their definitions.
- **`ValidationReport`** = `{ engineVersion, geometryValid, summary: { errors,
  warnings, infos, byCategory }, issues[], disclaimer }`. `geometryValid` means
  "no geometry errors" and nothing more.
- **`Issue`** = `{ id, ruleId, severity, category, elements: [{ kind, id,
  floorId }], message, measurements: [{ name, value, unit }], suggestion,
  location }`. `ruleId` and `id` are stable: the same rule on the same elements
  always gives the same `id`, so clients can diff reports between edits.
  `severity` is `error | warning | info`; `category` is `geometry`,
  `user_requirement`, `design`, `regulation` (a limit the user marked as coming
  from a regulation — only the entered value is checked) or `structural`
  (continuity observations for an engineer, never errors). The full catalogue
  is `GET /geometry/rules`.

### Operations

`operations` is a list of `{ op, ... }`; the batch is **atomic**.

| `op` | Fields |
|---|---|
| `addRoom` | `floorId, room, createWalls?` |
| `removeRoom` | `roomId, removeWalls?` (also its furniture) |
| `moveRoom` | `roomId, dxMm, dyMm, moveWalls?` (also its furniture) |
| `resizeRoom` | `roomId`, and `boundary` **or** `widthMm`/`depthMm` + `anchor` (`sw…ne`, `center`; axis-aligned rectangles only), `syncWalls?` |
| `addWall` / `removeWall` | `floorId, wall` / `wallId` (removes its openings) |
| `addOpening` / `moveOpening` / `removeOpening` | `opening` / `openingId, offsetMm, wallId?` / `openingId` |
| `modifyDimensions` | `elementId, values` — allowed fields per collection: rooms `ceilingHeightMm`; walls `thicknessMm, heightMm`; openings `widthMm, heightMm, sillHeightMm, offsetMm`; staircases `widthMm, riserHeightMm, treadDepthMm`; furniture `widthMm, depthMm, heightMm`; floors `heightMm` |
| `applyChanges` | `changes: ElementChange[]` (at most 2,000) — replays recorded changes (undo/redo). Duplicate ids are refused by the final schema validation (`invalid_result`) |

`policy`: `allow` (default; apply even if the result has issues, as an editor
must) or `reject_new_errors` (refuse a result with any error the input did not
have; intended for AI tools).

`OperationResult` = `{ status, applied, document, changes, inverse,
affectedElementIds, notes, error, introducedIssueIds, resolvedIssueIds,
analysis }`:

- `applied` — `document` is the new canonical document and `analysis` its
  analysis; `inverse` is a one-element list of `applyChanges` that, applied to
  `document`, restores the input exactly.
- `invalid` — an operation could not be applied (`error.code`: `not_found`,
  `duplicate_id`, `invalid_input`, `not_rectangular`, `opening_beyond_wall`,
  `opening_lost`, `invalid_result`, `design_too_large`, `too_many_changes`; `error.operationIndex`
  names the operation, or `null` when the combined result failed schema
  validation). `document` is the **input, unchanged**; `analysis` is null.
- `rejected` — refused by `reject_new_errors` (`error.code`
  `introduces_errors`, `details` lists the new issue and rule ids).
  `document` is the input; `analysis` describes the refused result.

A failed or rejected operation is still HTTP 200: the request was valid.

### Limits

The engine refuses designs with more than **2,000 elements** (rooms, walls,
openings, stairs and furniture, all floors) or **5,000 polygon corners**
(site, rooms and stairs) with 422 `design_too_large`, and an operations
request may carry at most **20 operations** (more gives 422
`validation_error`, `loc: ["body", "operations"]`, type `too_long`), and one
`applyChanges` may carry at most **2,000 changes** (the same number as the
element budget; more gives 422 `validation_error`, type `too_long`). A whole
batch may record at most 2,000 element changes, so that its inverse is always
one valid `applyChanges`; beyond that the result is `invalid` with
`too_many_changes` and the original document (HTTP 200). The
largest representative house in the benchmark has about 600 elements and 700
corners. Saving a version is not limited by this.

These limits reduce the worst-case work per request; they are **not** an
execution-time limit or a defence against many concurrent requests. Measured
on the development machine: an analysis at the element budget takes ~0.7–1.6 s,
one at the corner budget ~1.2–2.4 s, and 20 wall-syncing operations on a design
at the element budget 3.5–7 s (0.55 s on the large benchmark house); a site
analysis at the schema's limits (512-corner plot, 50 restriction zones of 512
corners) ~2 s. There is no rate limiting or deployment-level CPU control yet.

## Generation — `/generation` (Phase 5, in progress)

Authenticated, stateless; nothing is saved.

Candidate scoring and ranking (M2, ADR-029) is engine-only for now:
`rank_candidates` in `app/engines/generation/scoring.py` has **no HTTP
endpoint**, so OpenAPI and the shared types are unchanged. It is expected to
be reached through generation runs (M5).

| Method | Path | Body | Response |
|---|---|---|---|
| POST | `/generation/normalize` | `{requirements, preferences?, floors, site?, constraints?}` | 200 `Programme` |

- `requirements`: the brief (`BuildingRequirements`, as in
  `PUT /projects/{id}/requirements`).
- `floors`: `[{level, name, heightMm}]`, with the same rules as the project
  floors (a ground floor, consecutive levels).
- `site` and `constraints` are optional. With them, the floor-area capacity
  comes from the geometry engine's buildable area.
- `preferences`: each item needs a `priority`: `mandatory`, `strong` or
  `optional` (there is no default):
  - `sizes[]`: `{roomType, minWidthMm?, minAreaM2?, targetAreaM2?, maxAreaM2?}`
  - `adjacency[]`: `{roomType, otherType, relation: adjacent|connected|near|apart}`
  - `floors[]`: `{roomType, levels[]}`
  - `daylight[]`: `{roomTypes[], need: exterior_window|cross_ventilation}`
  - `accessibility`: `{stepFreeEntrance, bedroomOnEntranceFloor, minDoorWidthMm?}`
  - `privacy` (a priority)
  - `vastu`: `{enabled, placements[]: {roomType, zones[]}, entrance?: {zones[]}}`;
    zones are `N, NE, E, SE, S, SW, W, NW, C`
  - `construction`: `{maxBuiltUpAreaM2?}` or `{budgetAmount, costPerM2, currency?}`

  At most 50 items per list. Only one size entry and one floor entry per room
  type, and one adjacency entry per pair and relation; duplicates give 422.

The `Programme` response contains:
- `rooms[]`, each with:
  - a stable `id` (e.g. `bedroom-2`)
  - `type`, `name`, `priority` and `source`
  - `attachedTo` (for an attached bathroom)
  - `planningType`: `type`, or `living_with_dining` / `kitchen_with_dining`, which have
    larger default sizes. Size preferences still name `living` and `kitchen`
  - `kitchenStyle` and `includesDining`
  - `sizes[]` (`{kind, value, priority, source}`)
  - `placements[]` (`{levels, priority, source}`)
- `staircase`, `relations[]`, `daylight[]`, `accessibility`, `privacy`, `vastu`
  and `construction[]`.
- `area`: mandatory minimum, estimated minimum, target, footprint and capacity
  in m², all net of walls and circulation.
- `notes`, `issues[]` (`{code, severity, message, refs}`) and `feasible`.

`source` is one of `brief`, `preference`, `practical` or `archnova_default`.
ArchNova planning defaults are always `optional`.

Conflicts between mandatory items are `error` issues and make `feasible`
false. They are still a 200 response: the server reports conflicts and never
resolves them. Issue codes:
- `staircase.missing`, `floor.conflict`, `preference.unknown_level`,
  `preference.unknown_room`, `preference.needs_two_rooms`
- `adjacency.contradictory`, `size.inconsistent`, `size.below_practical`
- `accessibility.no_bedroom`, `accessibility.bedroom_floor`
- `area.insufficient`, `area.tight`, `area.exceeds_construction_limit`
- `site.no_buildable_area`, `floors.exceed_limit`,
  `floors.basement_not_counted`, `parking.no_road`
- `vastu.disabled`, `vastu.user_preferences_only`, `vastu.check_north`
- `notes.not_interpreted`

## Contact — `/contact`

| Method | Path | Body | Response |
|---|---|---|---|
| POST | `/contact` | `{name, email, topic?, message, website?}` | 202 `{received: true}` |

`name` 1–80 characters (not blank), `email` valid, `topic` one of `general`
(default), `early_access`, `professional`, `privacy`, `support`, `message`
10–5000 characters. `website` is a honeypot: when it is non-empty the response
is the same 202 but nothing is stored. No authentication; no rate limiting yet.

## Planned

| Phase | Endpoints |
|---|---|
| 3 | `PUT /projects/{id}/requirements` |
| 5 | `POST /projects/{id}/generations` (async job), `GET /generations/{jobId}` |
| 6 | `POST /projects/{id}/operations` (preview / apply against the stored current version; the stateless `/geometry/operations` exists since Phase 4) |
| 7 | `POST /projects/{id}/versions/{versionId}/vastu-analysis` |
| 8 | `POST /projects/{id}/assistant/messages` |
| 11 | exports, shares, `GET /shared/{token}` |

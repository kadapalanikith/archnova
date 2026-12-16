# ArchNova — Architecture

Status: **Phases 0–4 built** (foundation, website, backend, app, geometry
engine); **Phase 5 in progress** (M1, M2 and M3 Stages 1-3 built; nothing generates layouts yet). Sections marked *planned* describe intended design that has not been
built yet. See `DEVELOPMENT_PROGRESS.md` for status.

## 1. System overview

```text
                ┌────────────────────────┐        ┌───────────────────────────┐
  visitors ───► │ apps/website (Next.js) │        │ apps/mobile (Expo: iOS,   │ ◄── users
                │ marketing, waitlist     │        │ Android, web)             │
                └───────────┬────────────┘        │ dashboard · 2D editor ·    │
                            │ links / waitlist API │ 3D viewer · assistant chat │
                            ▼                      └─────────────┬─────────────┘
                ┌──────────────────────────────────────────────────▼─────────────┐
                │ backend (FastAPI)                                               │
                │  api/        HTTP routes, auth, validation, rate limits         │
                │  services/   use-cases: projects, designs, generation, chat     │
                │  engines/    deterministic: geometry, layout generator, Vastu   │
                │  integrations/ LLM providers, object storage, email             │
                │  repositories/ + models/  SQLAlchemy persistence                │
                └───────┬──────────────────────┬─────────────────────┬────────────┘
                        ▼                      ▼                     ▼
                   PostgreSQL            Redis (jobs, rate      Object storage
                   (source of truth)     limits, cache)         (exports, renders)
```

`packages/design-schema` holds the canonical design document shared by every
component (see `DESIGN_SCHEMA.md`).

## 2. Core principle: one document, many views, one way to change it

1. **One canonical document.** A design is a `DesignDocument` (schema v1.0.0).
   2D rendering, 3D generation, Vastu analysis, validation and export all read
   this document. No component keeps its own copy of the geometry.
2. **Derived data is computed, never stored**: clear room dimensions, areas,
   floor elevations, buildable area, 3D meshes, Vastu zones.
3. **Every change is an operation** *(engine built in Phase 4; editor and
   assistant use it from Phases 6/8)*. Editor gestures and AI requests both
   produce typed operations (`moveRoom`, `resizeRoom`, `addOpening`, …). The
   geometry engine applies a batch to a copy of the document, re-validates and
   re-analyses the result, and returns it with an exact inverse, or returns the
   original untouched with the reason (ADR-024). Undo/redo and version history
   are built on these results.
4. **The LLM never writes geometry directly.** It may only call the same
   operation tools a user's editor calls; dimensions come from the user, the
   deterministic engines or validated tool arguments (see `AI_ENGINE.md`).

## 3. Layered validation

| Layer | Where | Behaviour on failure |
|---|---|---|
| Shape (types, ranges, unknown keys) | JSON Schema (frontend), Pydantic (backend) | reject |
| Structural integrity (references, polygon orientation, floor stack) | Pydantic model validators | reject |
| Geometric validity (overlaps, rooms within setbacks, walls vs rooms, openings, stairs, floor stack) | `engines/geometry` (ADR-021…023) | report issues with stable rule ids; the document stays editable |
| User limits and minimums (setbacks, coverage, FAR, height, floors, room sizes the user enters or cites) | `engines/geometry` | report as `user_requirement` or `regulation`; only the entered value is checked |
| Sourced architectural rules (min room sizes, stair dimensions, ventilation) *(not started)* | `packages/architectural-rules` + engine | report with severity and cited source |
| Vastu guidance *(Phase 7)* | `engines/vastu` | advisory only; never blocks |

Rejecting only the first two layers lets a user open and repair an imperfect
design instead of losing it.

### Geometry engine (Phase 4)

```text
DesignDocument (validated) ─► analyze_design ─► DesignAnalysis
                                 │  site.py      plot edges, bearings, sides, buildable regions
                                 │  floorplan.py walls (junctions, sides), openings, rooms
                                 │  building.py  stairs, floor stack, circulation, limits, brief
                                 └► issues.py    one Issue shape, RULES catalogue, sorted report
apply_operations(document, ops) ─► working copy ─► schema re-validation ─► analyze_design
                                 └► OperationResult (document, changes, inverse, analysis)
```

`app/engines/geometry` is pure: no I/O, database, clock, randomness, network or
LLM (a test enforces the import list). `app/services/geometry.py` loads stored
inputs for project-scoped endpoints; `app/api/routes/geometry.py` exposes it
(API_DOCUMENTATION.md). The 2D editor, 3D renderer, generator and AI tools are
meant to call the same functions or endpoints.

## 4. Floor-plan generation pipeline *(Phase 5, in progress)*

```text
requirements (form + optional free text)
  └─► LLM: free text → structured requirement fields (user confirms)
        └─► constraints: buildable polygon = plot − setbacks; room programme
              └─► layout search (deterministic slicing search, ADR-030)
                    └─► wall + opening synthesis
                          └─► validation (geometry + rules) → ranking
                                └─► N alternative DesignDocuments
```

The LLM's role is interpretation and explanation, never placement.

Built so far (M1, M2): `app/engines/generation` turns the brief
(`BuildingRequirements`), structured `DesignPreferences`, the floors and the
optional site into a `Programme` (`POST /generation/normalize`, ADR-027).
M2 (`scoring.py`, ADR-029) evaluates and ranks candidate designs against that
programme; it has no endpoint and generates nothing. M3 Stages 1 to 3
(`generation/layout`, ADR-030) have the generator's request, result and limit
models, the working envelope of rectangular buildable areas,
room sizing, and `realise`, which turns an arrangement someone else decided into
a design document. The remaining
milestones are listed in `DEVELOPMENT_PROGRESS.md`: the rest of the
generator, generation jobs and candidate acceptance, the Vastu layer, the LLM
interface and the app flow.

## 5. Repository layout

```text
apps/website            Next.js marketing site (Phase 1)
apps/mobile             Expo app: iOS, Android, web (Phase 3)
backend/app/api         FastAPI routers
backend/app/core        settings, logging, security
backend/app/schemas     Pydantic schemas, incl. the canonical design schema
backend/app/engines     deterministic engines: geometry, generator, Vastu
backend/app/services    use-cases orchestrating engines + repositories
backend/app/models      SQLAlchemy models (Phase 2)
backend/app/repositories data access (Phase 2)
backend/app/integrations LLM providers, storage, email
packages/design-schema  generated JSON Schema + TS types + fixtures
packages/shared-types   API request/response types (Phase 2/3)
packages/architectural-rules  sourced rule data (not started: no rule is shipped
                        without a cited source; ADR-023)
infrastructure          docker-compose for local services
scripts                 code generation and tooling
docs                    this documentation
```

## 6. Decision log

Each decision records context and consequences. *Provisional* decisions must be
confirmed by the named spike before work depends on them.

### ADR-001 Monorepo: pnpm workspaces for JS, standalone Python backend
JS packages share code via pnpm workspaces. The Python backend lives in
`backend/` with its own virtualenv; it is not a pnpm package. Cross-language
sharing happens only through generated artefacts (the design JSON Schema).

### ADR-002 Pydantic is the source of truth for the design schema
`backend/app/schemas/design/models.py` defines the schema. JSON Schema and
TypeScript types are generated (`pnpm schema:generate`), and `pnpm schema:check`
fails when generated files are stale. Rationale: the backend is the validation
authority, Pydantic validators express rules JSON Schema cannot, and
generation removes hand-maintained drift. Cost: TypeScript code cannot add
schema fields on its own.

### ADR-003 Millimetres and a plot-local coordinate system
All lengths are millimetres. +x is the plot's right, +y the plot's "up";
`site.northAngleDeg` rotates to true north. Integer-friendly units avoid
floating-point surprises in snapping and display, and a plot-local frame keeps
geometry simple while Vastu and solar logic use the north angle.

### ADR-004 Design versions stored as validated, immutable documents
Each saved version stores the full `DesignDocument` as validated JSONB with its
`schema_version`. Users, projects, sites, floors metadata, operations,
conversations, analysis results and assets are normalised relational tables.

The brief asks to avoid putting application state into an *unstructured*
field. The document is not unstructured: it is validated against a versioned
schema on every write, and it is the unit the editor, undo log and exports
work with. Splitting every wall into its own row would turn each edit into a
multi-table diff with no query that needs it today. If a feature needs to query
across designs (for example "all kitchens in the north-east"), we add read-only
projection tables populated from the document, never a second source of truth.
See `DATABASE_SCHEMA.md`.

### ADR-005 All edits are validated operations (editor and AI alike)
See §2. One code path for manual and AI edits makes AI changes reviewable,
previewable and undoable by construction.

### ADR-006 (provisional) 2D editor on React Native Skia
Candidates: React Native SVG, React Native Skia, Konva (web only).
Konva is excluded because the editor must run on iOS and Android. SVG is
simplest but re-renders the whole tree on each gesture frame; Skia draws on a
GPU canvas, pairs with Reanimated gestures, and runs on web via CanvasKit
(about 3 MB of WebAssembly, loaded once).
**Spike (Phase 3):** pan/zoom/drag on a 40-room plan at 60 fps on a mid-range
Android phone and on Chrome. If Skia on web is unacceptable, fall back to SVG
for web only, keeping the same scene model.

### ADR-007 (provisional) 3D with React Three Fiber
`@react-three/fiber` on web and `@react-three/fiber/native` with `expo-gl` on
devices, with meshes built from the design document by a pure function shared
by both. **Spike (Phase 9):** a 2-storey model with openings at ≥30 fps on a
mid-range Android phone.

### ADR-008 Pyright for backend type checking
mypy's compiled runtime (`librt`) is blocked by Windows Application Control on
the development machine. Pyright (strict mode) runs on Node and needs no native
extensions. Run with `pnpm backend:typecheck`.

### ADR-009 Local services on non-default ports
Postgres listens on 5433 and Redis on 6380 so ArchNova can run alongside other
local projects; the marketing site will use port 3100.

### ADR-010 Own authentication: session-bound JWT access + rotating refresh tokens
Access tokens are short-lived (15 min) HS256 JWTs that carry the session id.
Every request also loads the session, so logout, logout-all, password change
and account disabling take effect immediately (one indexed lookup per request).
Refresh tokens are opaque, stored as SHA-256 hashes, and rotated on every use;
replaying a rotated-out token revokes the session. Passwords use Argon2id.
Chosen over a managed identity provider to avoid lock-in at this stage;
revisit when social login or MFA is needed.

### ADR-011 Ownership failures are 404, not 403
Project lookups are always scoped to the owner in one repository function
(`app/repositories/projects.py`). Missing, deleted and foreign projects are
indistinguishable, so IDs cannot be probed for existence.

### ADR-012 Optimistic concurrency on design versions
Saving a version must name the version it was based on (`baseVersionId`). The
project row is locked (`SELECT … FOR UPDATE`) while the version number is
assigned. A stale base gives 409 instead of a silent overwrite, and restore
works the same way (it creates a new version).

### ADR-013 Synchronous SQLAlchemy
Endpoints are synchronous and run in FastAPI's thread pool. The workload is
CPU-bound validation and geometry rather than many concurrent slow I/O calls;
sync code is simpler to test and works with the geometry libraries. Long jobs
(generation) will go to a worker queue (Phase 5), not async handlers.

### ADR-014 Website auth through a backend-for-frontend with HTTP-only cookies
The marketing website never gives tokens to browser JavaScript. Next.js route
handlers (`apps/website/src/app/api/*`) call the API server-side and store the
access token (path `/`, SameSite lax) and refresh token (path `/api/auth`,
SameSite strict) in HTTP-only cookies. State-changing routes reject requests
whose `Origin` is not the site itself. The API contract is unchanged: the
same endpoints serve the future app, which will hold tokens in secure device
storage instead. Trade-off: the API sees the website server's IP, not the
visitor's (no `X-Forwarded-For` is trusted yet).

### ADR-015 Website drawings rendered from the canonical design document
Plans, 3D views and Vastu zone diagrams on the website are SVG drawn in the
browser from one design document (schema 1.0.0) instead of images or a WebGL
library. They stay consistent with each other, are accessible (titled SVG),
cost no image weight, and exercise the schema early. The 3D renderer is a
small projector with back-face culling and painter's sorting, adequate for
axis-aligned walls; it is not the Phase 9 viewer (ADR-007).

### ADR-016 Contact messages stored by the API
`POST /api/v1/contact` stores website messages in `contact_messages`
(migration 0002) and silently drops submissions with a filled honeypot field.
No email is sent and there is no admin view yet; messages are read in the
database until those exist.

### ADR-017 The app holds bearer tokens itself (no backend-for-frontend)
The Expo app (`apps/mobile`, iOS, Android and web) calls the API directly with
the same auth endpoints as the website's BFF; no auth logic is duplicated in
the backend. The access token is kept in memory only. The refresh token is
stored by a platform `TokenStore`: the Keychain/Keystore (`expo-secure-store`)
on iOS and Android, and `sessionStorage` on the web (one tab, cleared when the
tab closes). Refreshes are single-flight because the API treats a reused
refresh token as theft and ends the session. When a session cannot be renewed
the app returns to sign-in and says so.
Trade-off on the web: script injection could read `sessionStorage`. Mitigated
by a strict Content-Security-Policy (`script-src 'self'`, `connect-src` the API
only; see `apps/mobile/scripts/serve-web.mjs`, which a production host must
replicate), single-use refresh tokens and replay detection. Before a public web
launch, the web build should move to HTTP-only cookies behind a BFF like the
website's (KNOWN_LIMITATIONS).

### ADR-018 Building requirements are project input, not part of the design document
The brief (bedrooms, bathrooms, kitchen, parking, extra and custom rooms,
notes) is stored per project in `project_requirements` (migration 0003) as a
validated `BuildingRequirements` JSON document, served by
`GET/PUT /projects/{id}/requirements`. It describes what the user wants, not
geometry, so it is not in the canonical design document and the design schema
stays at 1.0.0. Room vocabulary reuses the schema's `RoomType`. Duplicating a
project copies it.

### ADR-019 Versions before layouts: the plot-and-floors snapshot
Until generation and the editor exist, the workspace can save a version built
from the project's site and floor programme: a valid design document with
floors but no rooms, walls or openings. Nothing is invented. When a design
already exists, its content is kept: the site is replaced, floors are matched
by level, new levels are added empty, and a level with content is never
dropped (the save is refused instead). Versions stay immutable (ADR-004).

### ADR-020 API types generated from OpenAPI
`packages/shared-types` holds the API's OpenAPI document
(`scripts/generate_openapi.py`) and TypeScript types generated from it
(openapi-typescript), with readable aliases in `src/index.ts`. `pnpm api:check`
fails when either is stale, so the app and the API cannot drift silently.

### ADR-021 Geometry: Shapely for regions, exact pure-Python maths for diagnostics
Evaluated: Shapely 2 (GEOS), pyclipper (Clipper), scikit-geometry/CGAL,
sympy.geometry and hand-written code. Shapely is the de-facto standard, its wheels
load under the development machine's Application Control (verified),
and does robust boolean operations, buffers and spatial indexes (STRtree);
CGAL bindings are heavy and poorly packaged on Windows, Clipper is integer-only
and sympy is far too slow. So **Shapely does regions** (buildable area as
plot − per-edge setback strips − restrictions, overlaps, unions, containment),
while **segment and polygon diagnostics are pure Python** (`polygon.py`):
which edges cross and where, collinear overlaps, exact per-edge offsets with
sharp corners, bearings. Those give precise messages and are what the
property tests exercise. Shapely is pinned to a minor version (2.2.x) because
GEOS results can differ between releases. NumPy arrives only as Shapely's
dependency.

### ADR-022 The engine is a deterministic, pure function of the document
`analyze_design(document, options, brief)` has no hidden inputs. Every
collection is processed in id order, reported coordinates and measures are
rounded (0.1 mm, 1 mm², 1e-6) with `-0.0` normalised, regions are ordered by
size then position and rings start at a canonical vertex. One tolerance
(0.5 mm, the schema's) means "same point"; areal results thinner than twice
that are treated as floating-point slivers. Equal inputs give byte-identical
JSON across processes and hash seeds (tested). Derived geometry is never
stored in the document (§2.2), and the canonical schema remains the only
input format: the engine reads `DesignDocument` and adds no fields to it.

### ADR-023 One validation shape; categories keep facts apart from requirements
Every finding is an `Issue` of a registered rule (`RULES`, 53 rules) with a
stable dotted id, a default severity, a **category** — `geometry` (a fact),
`user_requirement` (breaks what the user entered), `design` (an architectural
concern), `regulation` (a limit the user marked as regulatory; only the
entered value is compared) or `structural` (continuity observations, never
errors) — and a **basis**: geometric fact, user input or an adjustable
ArchNova default. Issue ids are hashes of rule, elements and a disambiguating
key, so they survive unrelated edits and clients can diff reports.
`geometryValid` means only "no geometry errors". Every report carries a
disclaimer that the results are not regulatory, architectural or structural
approval. ArchNova ships **no** jurisdiction rules or minimum room sizes: room
minimums arrive as request options with their source, and the
`architectural-rules` package stays empty until rules can be cited.

### ADR-024 Operations apply atomically to a working copy and return their inverse
`apply_operations` dumps the input to a raw copy, applies each typed operation
(recording element-level `add`/`remove`/`update` changes with positions),
re-validates the whole result against the canonical schema, then analyses
input and result to list introduced and resolved issues. Any failure — a
missing element, a duplicate id, an opening past its wall, a schema-invalid
result, malformed replay data — returns status `invalid` with the **original
document** and no changes. Success returns the canonical result and a single
`applyChanges` operation that restores the input exactly (tested by property:
random batches either apply and undo exactly, or change nothing). Policy
`allow` suits an editor; `reject_new_errors` refuses results with new errors,
for AI tools. Derived geometry is recomputed in full each time (milliseconds
at house sizes) rather than patched. The endpoints are stateless: saving
remains the versions API's job, so an operation can never alter a stored
version.

### ADR-025 An input budget bounds the engine's cost per request
The schema caps a polygon at 512 corners but not how many elements a floor
holds, and a 5 MiB body fits about 10,000 rooms. The engine refuses designs
over 2,000 elements or 5,000 polygon corners (`DesignTooLargeError`, HTTP 422
`design_too_large`), several times the largest representative house, and the
API accepts at most 20 operations per batch (each operation may rebuild a
floor's geometry) and at most 2,000 changes (`MAX_ELEMENTS`) in one
`applyChanges` replay, which no longer rescans every id per change (the final
schema validation rejects duplicates). A batch recording more than 2,000
changes in total is refused (`too_many_changes`) before its inverse is built,
so the inverse is always one valid `applyChanges`. The check lives in the engine so the generator and AI
tools inherit it; saving versions is not limited by it. These caps reduce
worst-case work but are not a time limit: measured on the development machine
(noisy, ±2×), an analysis at the element budget takes ~0.7–1.6 s, at the corner
budget ~1.2–2.4 s (an operation analyses twice), and 20 wall-syncing
operations on a design at the element budget 3.5–7 s. Concurrent requests are
not yet protected by rate limiting or deployment-level resource controls.

### ADR-026 Property-based tests with Hypothesis, pinned below its compiled release
Hypothesis drives the polygon, setback, robustness and operation-batch
property tests. From 6.156.1 it ships a compiled extension that Windows
Application Control blocks on the development machine, so
`requirements-dev.txt` pins `hypothesis>=6.120,<6.156` (6.155.7, a pure-Python
wheel). Rewriting the properties as fixed parametrised cases would lose the search
over generated inputs (random plots, floors and operation batches) and its
shrinking to minimal failing examples; no maintained pure-Python alternative
offers the same.
Revisit when the policy allows the extension or the pin becomes too old for
the Python version in use.

### ADR-027 Requirements are normalised into a programme with explicit priorities
Generation starts from a `Programme` (`engines/generation/programme.py`), not
from the brief directly. Every room, size, level placement and relationship
in it carries a **priority** (`mandatory`, `strong`, `optional`) and a
**source** (`brief`, `preference`, `practical`, `archnova_default`).
- Brief room counts are mandatory. A preference keeps the priority the user
  gave; preferences have no default priority, and the normaliser never raises
  one (a property test checks this).
- `practical` items follow from use: parking sized per vehicle bay and kept at
  ground level.
- ArchNova planning defaults (`PLANNING_DEFAULTS`) are starting sizes for the
  generator, always `optional` and replaced by any size the user states. They
  are not regulations and are never checked as validation rules (ADR-023).
- Conflicts are reported as programme issues: `error` when every side is
  mandatory (then `feasible` is false and generation must not start),
  otherwise `warning`. The normaliser never picks a winner. Duplicate
  preferences for the same room type (or the same pair and relation) are
  refused at validation, so there is nothing to choose between.
- Preferences address room types, not individual rooms.
- A living room or kitchen that holds the dining area has its own larger default
  sizes (`planningType`: `living_with_dining`, `kitchen_with_dining`). These types
  exist only in the programme. In a design, in Phase 4's room counts and in
  preferences the room is still `living` or `kitchen`, so saved designs and
  existing preferences keep working and the design schema stays at 1.0.0.
- The engine is pure like the geometry engine and reuses it for the buildable
  area; a test restricts its imports.

### ADR-028 Phase 5 AI and Vastu scope (decided 2026-12-09)
- **LLM:** a provider-independent interface and a scripted fake provider
  only. No real provider adapter or SDK dependency until a provider is chosen
  through the evaluation in `AI_ENGINE.md`. Until then free-text notes are kept
  but reported as not interpreted.
- **Vastu:** direction zones computed from true north and the real geometry,
  plus a rule-pack registry that accepts only sourced, reviewed rules
  (`VASTU_ENGINE.md`). Only direction preferences the user states are scored;
  no traditional rules ship until a sourced, reviewed pack exists.

### ADR-029 Candidates are ranked by feasibility first, then by a weighted score
M2 (`engines/generation/scoring.py`) evaluates *candidates*: design documents
whose rooms use the programme's room ids. It does not generate layouts (M3).
Each candidate is analysed by the Phase 4 geometry engine, then every
programme item and rule becomes a **check** with a stable `(ruleId, key)`.
- **Hard versus soft.** A check whose priority is `mandatory` is a hard
  constraint, met or not. `strong` and `optional` checks have a satisfaction
  in [0, 1] and only feed the score. Phase 4 geometry errors, missing brief
  rooms, attached bathrooms, staircase continuity and anything the user marked
  mandatory are hard.
- **Priorities are never changed by scoring.** Programme items keep the
  priority from the programme (ADR-027). ArchNova's own rules (those with a
  `defaultPriority`) can be disabled or set to `strong`/`optional` through
  `ScoringConfig.rules`, but never to `mandatory`. Rules checking the brief
  or the user's preferences, and the hard-coded mandatory rules, cannot be
  overridden or disabled: the config refuses them.
- **Mandatory feasibility dominance.** `feasible` means no hard violation.
  Ranking is lexicographic: feasible first, then fewer hard violations, then
  the higher preference score, then the candidate id. Because feasibility
  comes first in the sort key, no weight or score can lift a candidate with
  a hard violation above one without it (property-tested with random
  weights, overrides and input order).
- **Priority weighting and normalisation.** A criterion's score is the mean
  of its soft checks' satisfaction, weighted `strongWeight` (default 3) and
  `optionalWeight` (default 1); `strongWeight >= optionalWeight` is enforced.
  The preference score (0-100) is the criterion-weighted mean of the criteria
  that have at least one soft check. A partial `criterionWeights` changes only
  the criteria it names. With no soft checks or all weights zero the score is
  100. Satisfactions are rounded to 6 decimals, scores to 2.
- **Deterministic tie-breaking.** Checks are sorted by `(ruleId, key)`;
  candidates with equal feasibility, violations and score are ordered by id.
  Ids must be unique, at most 10 candidates per call. Output is identical for
  any input order and hash seed.
- **Explainability.** Every check carries its rule id, key, criterion,
  priority, source, satisfaction, a plain-language message and the room ids
  involved. A result lists hard violations, unmet soft checks (worst first),
  per-criterion scores, all checks, and the rule catalogue with titles and
  descriptions. A check that cannot be evaluated yet (step-free entrance) is
  shown with `evaluated: false` and counts neither for nor against.
- **One analysis per candidate.** `analyze_candidate` returns the Phase 4
  analysis tied to a digest of the design; `evaluate_candidate` accepts it and
  refuses it if it came from another design or the design changed since.
- Rule ids are stable (pinned by a test); renaming one is a breaking change.

Revisit when M3 shows the order or weights produce poor choices in practice,
or when Vastu scoring joins in M6.

### ADR-030 Layouts come from a circulation-first slicing search (decided 2026-12-15)
**Context.** Generation must be deterministic, explainable and valid by
construction. OR-Tools (CP-SAT) installs on the development machine, but Windows
Application Control blocks its library. Annealing and genetic search depend on
a seed and cannot say why they failed.

**Decision.** `engines/generation/layout` searches slicing arrangements:
choose a circulation pattern, fix the stair and entrance, then place rooms in
bands along the circulation. Each placement propagates the bands' smallest
sizes and abandons branches that cannot fit; backtracking is bounded and in a
fixed order. Local optimisation then moves shared walls within the slack, never
past a mandatory size. No random placement, and no LLM.

- **Three separate judges.** Phase 4 is the only authority on geometry. M2 checks
  the user's mandatory items and ranks. A **generator quality gate** then refuses
  layouts those two accept but ArchNova should not offer (M2 scores unreachable
  rooms rather than refusing them). Its rules have their own stable ids and
  explanations and are never reported as geometry errors, user requirements or
  building-code checks.
- **Natural light** (gate): every bedroom and living room needs a window to the
  open air. An open-to-sky courtyard counts if it is open on every floor above.
  A room without one fails the gate with its rule id; the window is never just
  left out.
- **True widths** (corrected 2026-12-15). M2 and the generator measure widths with the
  same code, on the room's real shape and never on its bounding box:
  - A minimum width **from the user** is met by either side of the room: 5,000 x 3,150
    mm meets 5,000. No depth is assumed, in M1 either, where a width no longer
    counts as a minimum area. Areas are checked separately.
  - **ArchNova's default** widths go with the functional depth of the room type, in
    either orientation, so a long strip still scores low.
  - A **vehicle bay** needs its width across the shorter side, as before.
- **Sizes.** Sizes the user states as mandatory are never reduced. ArchNova's
  defaults are optional starting sizes: they are relaxed step by step only when
  full sizes fail, never below a documented functional minimum, and every
  relaxation is listed with its amount. M2's existing optional size checks
  already lower the score of a relaxed room. Functional minimums are ArchNova
  planning values, not building-code requirements; the table comes with sizing
  (Stage 3).
- **Sizing** (Stage 3). The functional minimums live in one place,
  `layout/minimums.py`, with the assumption behind each and a flag on the least
  certain (kitchen, pooja, custom rooms). `relax` asks a search for a layout at
  full sizes, then in fixed steps: default targets fall to the default minimums,
  those shrink in four equal steps to the functional minimums, then the user's
  optional sizes do the same, then their strong ones. Once something fits, each
  size is put back as far as it will go. Mandatory sizes never change.
  - A size the user states below a functional minimum is kept and reported as a
    warning, separately from sizes ArchNova relaxed.
  - `report_sizes` compares the request with what Phase 4 measured, so it gives
    final dimensions as built, with source, priority, reason and reduction.
  - The rectangle that must fit is ArchNova's width by the functional depth. A width
    from the user is asked for on one side, separately. A minimum width never
    implies a depth of its own. Where no depth is known (corridors), the narrowest
    part of the way through counts, but not a niche of up to 150 mm at an end.
- **Failure is not proof.** `proven_infeasible` needs a reason that rules out
  every layout. An exhausted search or budget says in the result that it
  proves nothing; the result model refuses any other combination.
- **Search** (Stage 4). Six patterns: a corridor across the house, from front to
  rear, behind a front hall, or along one side; and a living room that rooms open
  from, in front or through the middle. Each is tried at up to four house widths.
  Rooms go into bands, largest first; a branch ends when its rooms cannot fit at
  their smallest sizes. The arrangements kept vary in pattern, then go through
  sizing, realisation, Phase 4, M2 and the gate. Bands may end early, which steps
  the outer wall.
- **Gate rules** (Stage 4) are listed in `layout/gate.py` (`GATE_RULES`, 16 stable
  ids). Values ArchNova chose, none from a building code: bedrooms and living
  rooms need 0.8 m² of window facing 600 mm of open ground on the plot, a road, or
  a courtyard (a garden inside the house). A neighbour's land does not count, nor
  does another wing closer than that. Doors and passages are at least 700 mm wide.
  A room may be at most twice the largest area asked for and 2.5 times as long as
  wide (4.5 under 6 m²), unless the user stated its width.
- **Errors of the plot itself** stop generation as `unsupported`
  (`layout.site_error`), naming the Phase 4 rule to correct. M2 counts them
  against every design, even where part of the plot is buildable, and neither
  Phase 4 nor M2 is weakened for that.
- **Work, not time.** `LayoutLimits` bounds sizes and steps. Its defaults are
  ceilings a request can only lower. A caller may cancel, and such a result is
  marked as not repeatable.
- **Diversity.** Layouts that differ only in ids, or by mirroring, are one
  layout. Fewer are returned rather than near-copies. The distance is half the
  share of floor area used for another room type and half the difference in which
  types are joined; offered layouts are at least 0.25 apart. Candidate ids are
  hashes of the geometry.
- **Diversity, calibrated** (Stage 5, 20 briefs, `tests/generation/calibration.py`).
  The formula and 0.25 are unchanged.
  - *Problem found:* the distance compares positions in millimetres, so one plan built
    wider and shallower counts as different. Of 63 such pairs, 38 passed 0.25.
  - *Rule added:* one plan at two sizes is one layout. Two layouts are duplicates when
    the same formula gives less than 0.12 after both outlines are stretched to one
    size. Walls moved by up to 50 mm stay below that
    (property test, rooms of 2.5 m and more).
  - *Why 0.25:* up to there nearly every brief still gets five layouts (97 of 100
    asked for, against 92 at 0.30 and 88 at 0.35), and none repeats an arrangement.
  - *Proposed, not adopted:* use the smaller of the actual distance and the one at one
    size as the distance. It also drops plans where little more than a bathroom moved,
    and offers 95 layouts. It changes the agreed formula, so it needs a decision.
  - Distances are rounded to three decimals before comparing; exactly 0.25 is enough.
- **Parking** stays inside the buildable area. Using setbacks needs a sourced,
  jurisdiction-specific rule pack.
- **External stairs** are a stair room on the outer boundary with its own outside
  door, inside the buildable area and joined to every floor it serves. One is
  used only when the brief asks for it or as an openly labelled alternative.
- **Realisation** (Stage 2) is separate from search. An `Arrangement` states every
  room rectangle and opening in whole millimetres in the envelope's axes; `realise`
  derives one wall per stretch between rooms or to the outside, hosts the
  openings and builds the document. It changes and drops nothing: what cannot
  be built raises `ArrangementError` with all reasons (`arrangement.*` ids).
- The generator takes M1's inputs, not its programme, which omits the site and
  whether parking is covered. Walls are never marked load-bearing.

**Consequences.** **Non-slicing plans are not supported**: arrangements that
cannot be made by repeatedly cutting a rectangle in two, such as a pinwheel
of rooms around a small hall, are never found. Sloping plot boundaries are fitted
after the search.

Revisit if the success matrix (Stage 8) is poor, or if CP-SAT becomes loadable.

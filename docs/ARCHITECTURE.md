# ArchNova — Architecture

Status: **Phase 0 (foundation)**. Sections marked *planned* describe intended
design that has not been built yet. See `DEVELOPMENT_PROGRESS.md` for status.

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
3. **Every change is an operation** *(planned, Phase 6/8)*. Editor gestures and
   AI requests both produce typed operations (`moveRoom`, `resizeRoom`,
   `addOpening`, …). The backend applies an operation to a copy of the document,
   validates the result and either returns a preview or rejects it with
   reasons. Undo/redo and version history are built on the operation log.
4. **The LLM never writes geometry directly.** It may only call the same
   operation tools a user's editor calls; dimensions come from the user, the
   deterministic engines or validated tool arguments (see `AI_ENGINE.md`).

## 3. Layered validation

| Layer | Where | Behaviour on failure |
|---|---|---|
| Shape (types, ranges, unknown keys) | JSON Schema (frontend), Pydantic (backend) | reject |
| Structural integrity (references, polygon orientation, floor stack) | Pydantic model validators | reject |
| Geometric validity (overlaps, rooms within setbacks, walls vs rooms) *(Phase 4)* | `engines/geometry` (Shapely) | report issues; the document stays editable |
| Architectural rules (min room sizes, stair dimensions, ventilation) *(Phase 4–5)* | `packages/architectural-rules` + engine | report with severity and source |
| Vastu guidance *(Phase 7)* | `engines/vastu` | advisory only; never blocks |

Rejecting only the first two layers lets a user open and repair an imperfect
design instead of losing it.

## 4. Floor-plan generation pipeline *(planned, Phase 5)*

```text
requirements (form + optional free text)
  └─► LLM: free text → structured requirement fields (user confirms)
        └─► constraints: buildable polygon = plot − setbacks; room programme
              └─► layout search (deterministic; CP-SAT / heuristic packing)
                    └─► wall + opening synthesis
                          └─► validation (geometry + rules) → ranking
                                └─► N alternative DesignDocuments
```

The LLM's role is interpretation and explanation, never placement.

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
packages/architectural-rules  sourced rule data (Phase 4)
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

# Testing

## Running tests

```bash
# Draw the hand-written layouts for review by eye (from backend/)
python -m tests.generation.draw OUT_DIR

# Backend (from backend/, venv active). Needs Postgres: `pnpm infra:up`.
python -m pytest            # unit, API, database, migration and geometry tests
python -m pytest tests/geometry   # geometry engine only (no database needed)
python -m tests.geometry.benchmark  # geometry timings (median ms); not part of pytest
python -m tests.generation.benchmark  # candidate scoring timings (median ms); not part of pytest
python -m ruff check . && python -m ruff format --check .

# From the repo root
pnpm backend:typecheck      # Pyright strict on backend/app and backend/tests
pnpm schema:check           # generated schema/types are current, TS compiles, fixtures match
pnpm website:check          # website: ESLint, tsc, Vitest
pnpm website:build && pnpm website:e2e   # website end-to-end (see below)
pnpm api:check              # OpenAPI document and generated API types are current
pnpm app:check              # app: ESLint, tsc (app + e2e), Jest
pnpm app:e2e                # app end-to-end: exports the web build itself (see below)
```

## App tests (`apps/mobile`)

**Jest** (`jest-expo`, React Native Testing Library), 50 tests:

| Suite | Covers |
|---|---|
| `lib/api/client.test.ts` | session restore and rotation, refused vs unreachable refresh, query/body/headers, single-flight refresh for concurrent requests, refresh ahead of expiry, renew-and-retry on 401, session end when renewal fails, no renewal on other errors, 204 and logout |
| `lib/project/plot.test.ts` | rectangle/tapered/custom plots to the canonical `Site`, clockwise corners reoriented with roads and setbacks following their side, self-intersection and zero area rejected, setbacks that use the whole plot, local limits, round trip from the API, unit conversion |
| `lib/project/orientation.test.ts` | the schema's north-angle convention, which way the front faces, inversion for all eight directions |
| `lib/project/snapshot.test.ts` | versions from plot and floors invent no geometry; existing design content kept (reference fixture); clash-free ids; refusing to drop a level with content |
| `lib/project/floors.test.ts`, `requirements.test.ts`, `lib/units.test.ts` | floor programme, brief validation mirroring the API, metres/feet parsing and formatting |
| `components/components.test.tsx` | stepper bounds, radio choices |
| `__tests__/app-routing.test.tsx` | the real routes: signed-out redirect to sign in, sign-in error and success, empty dashboard, session restored at start-up, expired session back to sign in (network faked) |

**End-to-end** (Playwright, `apps/mobile/playwright.config.ts`): starts the API
on port 8102 against a recreated database `archnova_e2e_app` (CORS allowing
only the test origin), exports the web build pointed at it, and serves it on
port 8202 with the production security headers (`scripts/serve-web.mjs`).
Override the database with `ARCHNOVA_E2E_APP_DATABASE_URL`. 14 tests:

| Spec | Covers |
|---|---|
| `journey.spec.ts` | **the Phase 3 completion criteria**: register → empty dashboard → create project → plot (with validation, orientation, roads, setbacks, two floors) → requirements → save version 1 → change floors → version 2 → full reload (session kept) → reopen and check saved values → details and restore version 1 (as version 3) → rename and set status → duplicate → delete → sign out; fails on any console error or unexpected failed response |
| `session.spec.ts` | protected routes when signed out; wrong password; refresh token in `sessionStorage` only (no cookie, no localStorage) and rotated on reload; a session ended elsewhere returns to sign in with an explanation; another user's project is "not found" |
| `dashboard.spec.ts` | search (name and description, case-insensitive), status filter, no-match state and reset, sort by name; plot and requirements validation messages; custom-shape plot drawn, saved and reloaded |
| `quality.spec.ts` | axe WCAG 2.1 A/AA on every screen (signed out and in); no horizontal overflow at 375, 768 and 1280 px |

`e2e/screenshots.spec.ts` is skipped unless `SCREENSHOTS=1`; it captures
`docs/screenshots/app-*.jpg`.

## Website end-to-end tests

`apps/website/playwright.config.ts` starts two servers itself: the backend on
port 8100 against a freshly recreated and migrated database `archnova_e2e`
(`e2e/prepare_backend.py`, using the backend's own test helpers), and the
website's production build on port 3200 pointed at it. Development data is
never touched. Requirements: Postgres running (`pnpm infra:up`), the backend
venv installed, a prior `pnpm website:build`, and Google Chrome installed
(tests use `channel: "chrome"`, not a downloaded browser). Override the
database with `ARCHNOVA_E2E_DATABASE_URL`.

| Spec | Covers |
|---|---|
| `pages.spec.ts` | every page: 200, exactly one h1 with the expected text, title, meta description, no console errors; 404 page; sitemap, robots, icon, OG image; security headers |
| `links.spec.ts` | every internal link and CTA on every page resolves (< 400); no stray external links |
| `a11y.spec.ts` | axe (WCAG 2.1 A/AA) on every page and on the open mobile menu; skip link |
| `responsive.spec.ts` | no horizontal overflow on any page at 375, 768, 1280, 1920 px; desktop vs mobile navigation |
| `interactions.spec.ts` | product menu, mobile menu (focus trap, Escape, navigation), current-page marking, generation sequence, 2D/3D showcase, assistant accept/undo/refusal, Vastu zone recomputation, FAQ, reduced motion |
| `auth.spec.ts` | sign-up → account → sign-out → wrong password → sign-in; HTTP-only cookies, refresh-cookie scope, access-token renewal with refresh rotation; validation and duplicate-email messages; reset request and invalid reset link; cross-origin POSTs rejected; contact form validation and delivery |

Website unit tests (Vitest, `src/**/*.test.ts`): 21 tests for wall/opening
geometry, areas, setbacks, the 3D projector (culling, extrusion, layering),
direction zones, the demo checks, and the sample design (validated against the
JSON Schema with Ajv, unique ids, openings within walls, no overlapping rooms).

## How the database tests work

`tests/conftest.py` creates a throwaway database `archnova_test` on the
docker-compose Postgres, migrates it with Alembic (so every run also tests the
migrations), and wraps each test in a transaction that is rolled back.
Application commits become savepoint releases inside that transaction. Point
the tests at another server with `ARCHNOVA_TEST_DATABASE_URL`. If Postgres is
unreachable, the run stops with a message instead of failing test by test.

## Backend and schema suites: 559 backend tests + 5 Node tests

| Suite | Tests | Covers |
|---|---|---|
| `test_design_schema.py` | 28 | schema validity, round-trip, every structural rejection rule, derived elevations, upgrade path |
| `test_security.py` | 14 | Argon2id hashing, opaque tokens, JWT round-trip, expiry, tampering, wrong type/issuer/audience, `alg=none` |
| `test_auth_api.py` | 27 | registration, case-insensitive emails, password rules, login, enumeration-safe errors, disabled users, refresh rotation, replay detection, expiry, logout, logout-all, password change, the full reset flow |
| `test_requirements_api.py` | 12 | brief round trip, defaults filled in, replace, validation (counts, attached ≤ bathrooms/bedrooms, extra-room types, blank names, unknown fields), touches the project, copied on duplicate; search (name/description, case, literal `%` and `_`, with status, per user) and the three sort orders |
| `test_projects_api.py` | 14 | CRUD, validation, pagination, status filter, soft delete, site via the design schema, floor-stack rules, duplication |
| `test_versions_api.py` | 10 | save, canonical storage, validation on every save, 409 on a stale base, history, restore as a new version, cross-project ids, server-only sources, no edit/delete endpoints |
| `test_authorization.py` | 4 | every project endpoint (now including requirements and the geometry analyses) as another user gives 404 and changes nothing; 401 when unauthenticated; listings are isolated |
| `test_geometry_api.py` | 37 | every `/geometry/*` and project analysis endpoint: response shapes, error codes (`invalid_plot`, `invalid_design`, `design_too_large`, `site_not_set`), byte-identical repeats, options, brief comparison, operations applied/undone/invalid/rejected over HTTP, batch limits (1 and 20 operations accepted, 21 refused; 2,000 `applyChanges` changes accepted, 2,001 refused; a batch recording 2,001 changes is 200 `invalid`/`too_many_changes`, not 500), stored versions untouched, 401 without a token |
| `geometry/test_polygon.py` | 20 | areas, orientation, angles, segment contacts, self-intersections (sweep = brute force, property), per-edge offsets, rigid motions, true-north transforms and their inverse |
| `geometry/test_units.py` | 20 | exact unit factors, length/area round trips (property), snapping, feet-and-inches formatting and parsing |
| `geometry/test_site.py` | 23 | plot builders, edges/sides/bearings, corner plots, self-intersecting plots, exact setback areas, narrow/deep setbacks, disconnected regions (dumbbell, restriction), reflex corners, rotated and concave plots, restrictions, caps, large plots; properties: every setback respected, area monotonic, invariant under rigid motion |
| `geometry/test_floorplan.py` | 26 | clear/centreline/external dimensions, adjacency, overlaps, rooms outside plot/buildable, self-intersecting rooms, minimum sizes, unwalled sides, access, junctions, crossing/duplicated/colliding walls, walls in setbacks, openings past/taller than walls, overlapping openings, junction cuts, short piers (once per pier) |
| `geometry/test_building.py` | 18 | stairs (risers, fit, skipped levels, missing target refused by schema, arrival), floors without stairs, empty floors, elevations and basements, overhangs, unsupported load-bearing walls, coverage/FAR/height/floor limits (user vs regulation), circulation, the brief, furniture |
| `geometry/test_operations.py` | 26 | input never mutated, exact undo, mixed replay with undo and redo, `applyChanges` limit and duplicate ids refused by the schema with rollback, 2,000 recorded changes applied and undone / 2,001 refused as `too_many_changes`, every failure returns the original, policy, determinism, each operation kind; property: random batches either apply and undo exactly or change nothing |
| `geometry/test_analysis.py` | 11 | rule ids/categories/severities pinned, every reported rule registered, ids stable across unrelated edits, byte-identical across processes and hash seeds, ordering, rounding (no `-0.0`), millimetres, no LLM/network/DB imports, reference fixture; property: any schema-valid floor analysed without error |
| `geometry/test_issues.py` | 10 | rule catalogue shape and basis/category consistency, issue id stability, severity overrides, measurement rounding, report counts, `geometryValid`, duplicate ids, order independence |
| `geometry/test_performance.py` | 9 | time budgets for representative layouts (~5× measured), near-linear growth with room count, input budget refusals (elements, corners, an operation growing past it) |
| `test_errors.py` | 6 | one error shape for 404/405/422/413, including chunked uploads |
| `test_db_constraints.py` | 12 | trigger blocks each content-column UPDATE, user deletion still cascades, unique version numbers, lower-case emails, enum CHECKs, unique floor levels |
| `test_migrations.py` | 1 | upgrade → downgrade → upgrade on an empty database; models and migration have no drift |
| `test_health.py`, `test_config.py` | 5 + 7 | liveness/readiness, docs off in production, CORS, secret and URL requirements |
| `test_contact_api.py` | 4 | message stored with normalised email and user agent, default topic, honeypot accepted but not stored, validation |
| `generation/test_programme.py` | 35 | brief → rooms (ids, names, attached bathrooms, dining arrangements, parking); programme satisfies the geometry engine's brief check (property); defaults optional and replaced per kind; preferences never made mandatory (property); duplicates refused; every conflict code; buildable capacity from Phase 4; Vastu only when enabled; determinism; no I/O imports in the package or its subpackages (Shapely allowed; network, database and LLM blocked) |
| `generation/test_scoring.py` | 54 | rule ids pinned and own rules never mandatory; each hard constraint (missing or wrong-type room, attached bathroom, staircase, geometry errors, mandatory sizes, placements, construction, relations, privacy, accessibility); every relationship rule incl. cross-floor; mandatory target tolerance; unique check ids for repeated daylight preferences; unevaluated checks; overrides limited to ArchNova rules; partial criterion weights merged; ranking deterministic, order-independent and tie-broken by id; properties: no score lifts an infeasible candidate (random scores; real candidates with random weights, overrides and order); a supplied analysis gives the same score without a second one, and another or changed design's is refused; cross ventilation by the direction windows face, whichever way walls are drawn |
| `generation/test_layout.py` | 30 | M3 Stage 1: limits lowered but never raised; a request needs a site; every result status, and combinations that would mislead refused; relaxations stop at the functional minimum; envelopes for each front, split areas, holes and unsupported shapes; property: on any rotated rectangle, Phase 4 finds the envelope's walls inside the buildable area |
| `generation/test_sizing.py` | 50 | M3 Stage 3: the approved minimums pinned; corridors with a step, a pinch or too little width; usable space of L-shaped, sloping and necked rooms, against an exact formula; order and steps of relaxation; mandatory sizes never touched, for any preferences; sizes below the minimum kept and warned about; exact minimum passes, 3 mm less fails; built houses on roomy and tight plots with M2 marking down the same sizes the report lists |
| `generation/test_realise.py` | 53 | M3 Stage 2: whole houses with nothing for Phase 4 to report, on straight and rotated plots; exact wall lists (shared once, run through, split at crossings and where they turn outside); exact clear areas; opening position, hinge and swing; every refusal and its id; identical output for any input order, process and hash seed; property: random staggered layouts have no errors, gaps or stray walls, and each refusal is a collision Phase 4 confirms |
| `generation/test_gate.py` | 25 | M3 Stage 4: gate rule ids pinned, and a good house broken one way per rule; what counts as daylight (plot line, road, courtyard, another wing); slicing sizes, maximum areas, parking direction, stepped bands; property: rooms fill the plan, meet their demands and nothing shallower works |
| `generation/test_diversity.py` | 19 | M3 Stage 5: renamed, swapped, mirrored and resized plans are one plan, and walls moved by up to 50 mm too (properties); other positions, connections or floors are not; distance symmetric and within 0 to 1; exactly 0.25 is enough; nothing is left out except for a better layout; ties settled by id; fewer offered when fewer differ; distances reported |
| `generation/test_generate.py` | 36 | M3 Stage 4: small, medium, narrow, rotated and corner plots, each design checked again from scratch; mandatory relations and sizes hold; every failure status and unsupported brief; limits and cancelling; offered layouts differ and others say why not; identical in three processes with different hash seeds; input untouched |
| `test_generation_api.py` | 4 | `POST /generation/normalize`: programme shape, determinism, conflicts as 200 with `feasible: false`, 422 for invalid input, 401 |
| `packages/design-schema/test/schema.test.mjs` | 5 | JSON Schema accepts fixtures and rejects malformed documents |

## Strategy by phase

- **Geometry engine:** property-based tests (Hypothesis, pinned below 6.156,
  ADR-026) on polygons, setbacks, arbitrary floors and operation batches, plus
  hand-built layouts (`tests/geometry/builders.py`) broken in specific ways.
- **Generator:** every generated design must pass validation, and the tests
  record how often generation finds a feasible layout across a matrix of plot
  sizes and room programmes.
- **API:** tests against a real Postgres (the docker-compose service), each test
  in a rolled-back transaction.
- **AI:** fake-provider unit tests; opt-in live evaluation set.
- **Frontend:** Vitest for pure logic; Playwright + axe for the website (above)
  and later the Expo web build; React Native Testing Library for app
  components.

A feature counts as tested only when tests exercise its behaviour. Compiling
is not enough.

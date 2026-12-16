# Development Progress

Last updated: 2026-12-16 (Phase 5, M3 Stage 5)

Statuses: **Not started** · **In progress** · **Implemented** (code exists,
not fully tested) · **Tested** (behaviour covered by passing tests) ·
**Blocked**. "Production validated" is tracked separately and is not claimed for
anything yet.

## Phases

| Phase | Deliverable | Status |
|---|---|---|
| 0 Repository & architecture | Working development foundation | **Tested** |
| 1 Branding & marketing website | Deployable marketing site | **Tested** (not deployed) |
| 2 Backend foundation | DB, auth, users, projects API | **Tested** |
| 3 Main application | Navigation, dashboard, project/plot/requirements flows | **Tested** (web; iOS/Android not run) |
| 4 Geometry engine | Plot/room/wall geometry, setbacks, collisions, validation | **Tested** (API only; no UI yet) |
| 5 AI floor-plan generation | Constraint extraction, layout search, ranked alternatives | **In progress** (M1, M2 tested; M3 Stage 5 of 8) |
| 6 2D editor | Render, edit, snap, measure, undo/redo, save, export | Not started |
| 7 Vastu intelligence | Sourced rules, direction mapping, analysis | Not started |
| 8 AI design assistant | Chat → validated operations → preview → apply/undo | Not started |
| 9 Multi-floor & 3D | Building geometry, 3D viewer, floor switching, sync | Not started |
| 10 Production readiness | Security audit, monitoring, deployment, backups | Not started |

## Feature matrix

| Feature | UI | Backend | Integration | Tested |
|---|---|---|---|---|
| Canonical design schema v1 (Python + JSON Schema + TS) | — | Implemented | Generated TS types; used by the versions API | **Yes** |
| Schema version upgrade framework | — | Implemented | Used on every read and save | **Yes** |
| Health / readiness, settings, CORS, body-size limit | — | Implemented | — | **Yes** |
| PostgreSQL + Alembic migrations | — | Implemented (migrations 0001–0003) | Dev DB migrated | **Yes** (upgrade/downgrade/drift test) |
| Registration, login, logout, logout-all | Website and app: sign-up, sign-in, sign-out; app: sign out everywhere | Implemented | Website BFF (HTTP-only cookies); app bearer tokens (ADR-017) | **Yes** (API + e2e) |
| Sessions: access JWT + rotating refresh, replay detection | App: restore at start-up, single-flight refresh, expiry handling | Implemented | App `ApiClient` | **Yes** (API, Jest, e2e) |
| Password change and reset | Website reset request + reset page; app: reset request, password change | Implemented (reset email only logged in dev) | No email provider | **Yes** |
| Profile (`/me`) | Website account page (read-only); app account page (name, default units) | Implemented | App | **Yes** |
| Project CRUD, soft delete, duplicate, pagination, search, sort | App dashboard, cards, settings | Implemented | App | **Yes** (API + e2e) |
| Ownership isolation (404 for others' projects) | — | Implemented | — | **Yes** (every endpoint) |
| Site configuration (canonical `Site` validation) | App plot form: shape, units, orientation, roads, setbacks, limits, preview | Implemented | App | **Yes** (Jest + e2e) |
| Floor programme | App: floors above ground, basements, heights | Implemented | App | **Yes** |
| Immutable design versions, optimistic concurrency, restore | App workspace (save plot-and-floors versions) and history (details, restore) | Implemented (+ DB trigger) | App | **Yes** (API, Jest, e2e) |
| Consistent error format | — | Implemented | — | **Yes** |
| Rate limiting | — | Not started | — | — |
| Contact messages (`POST /contact`, honeypot) | Website form | Implemented (migration 0002) | Website `/api/contact` | **Yes** (backend + e2e) |
| Email verification | Not started | Not started | — | — |
| Marketing website (17 pages, SEO files, 404) | Implemented | — | — | **Yes** (unit + 60 e2e, axe, 4 widths) |
| Design workspace foundation | App: plot view, floor switcher, save version, tool panels marked "not built" | — | — | **Yes** (e2e) |
| Requirements collection (the brief) | App requirements form | Implemented (migration 0003) | App | **Yes** (API + e2e) |
| Generated API types (`@archnova/shared-types`) | — | OpenAPI export | Used by the app | **Yes** (`api:check`) |
| Geometry engine: plot, buildable area, rooms, walls, openings, stairs, floors, validation report (53 rules) | Not yet (Phase 6) | Implemented | `/geometry/*`, project site/version analysis | **Yes** (unit, property, API) |
| Geometry operations (atomic, undoable, policy) | Not yet (Phase 6/8) | Implemented | `POST /geometry/operations` (stateless) | **Yes** (unit, property, API) |
| Requirements normalisation (programme, priorities, conflicts) | Not yet (M8) | Implemented | `POST /generation/normalize` (stateless) | **Yes** (unit, property, API) |
| Floor-plan generation (layouts) | Not started | Not started | — | — |
| 2D editor | Not started | Not started | — | — |
| Vastu analysis | Not started | Not started | — | — |
| AI assistant | Not started | Not started | — | — |
| 3D visualisation | Not started | — | — | — |
| Export / share | Not started | Not started | — | — |

## Phase 5 plan and progress

Decisions (2026-12-09, ADR-028): the LLM layer gets an interface and a scripted
fake only, with no real provider yet. Vastu gets a direction engine and the
user's own preferences, with no traditional rules shipped.

| # | Milestone | Status |
|---|---|---|
| M1 | Requirements normaliser: programme with priorities and sources, conflicts reported (ADR-027) | **Tested** |
| M2 | Relationship and scoring rules registry; hard constraints before soft scores (ADR-029) | **Tested** |
| M3 | Deterministic layout generator for one or more floors, with stairs (ADR-030), in the 8 stages below | **In progress** (Stage 5) |
| M4 | Merged into M3 (Stage 6) on 2026-12-15; the number is not reused | — |
| M5 | Generation runs (stored input, version, seed), job status, candidate acceptance into a version | Not started |
| M6 | Vastu direction zones, rule-pack registry, scoring of the user's direction preferences | Not started |
| M7 | LLM interface and fake provider: interpret notes, explain plans, propose operations | Not started |
| M8 | App flow: requirements review, generation progress, candidates, findings, accept | Not started |

### M3 stages

| Stage | Scope | Status |
|---|---|---|
| 1 | ADR-030, request/result/limit models, envelopes for rectangular buildable areas, recursive import guard | **Tested** |
| 2 | Rooms, walls, openings and document from a given arrangement | **Tested** |
| 3 | Sizing, functional minimums, relaxation of defaults | **Tested** |
| 4 | Single-floor search, quality gate, failure statuses, duplicates and diversity | **Tested** |
| 5 | Diversity calibrated on many briefs | **Tested** |
| 6 | Multiple floors, internal and external stairs | Not started |
| 7 | Tapered and irregular plots | Not started |
| 8 | Success matrix, benchmarks, tuned limits | Not started |

Layouts are also reviewed by eye, not only by tests, from Stage 2 on.

### M3 Stage 5 report (2026-12-16)
- One plan at two house widths no longer counts as two layouts. The agreed distance
  and its 0.25 limit are unchanged; a revised distance is proposed in ADR-030.
- Corrected: for houses of different widths, the mirror comparison depended on which
  layout came first. A property test found it.
- Every offered or left-out layout now carries its score and its distance to the
  offered ones; the reason code says whether the diversity limit, a duplicate or
  the number asked for left it out. Generator version 0.4.0.
- `python -m tests.generation.calibration [OUT_DIR]`: 20 briefs, five layouts asked
  for each. "Repeats" are offered pairs with one arrangement, by a check that uses
  neither distance. "Before" has the mirror correction but not the new rule.

  | Least distance | Offered, before / now | Briefs with 5 | Repeats, before / now | Mean distance | Mean score |
  |---|---|---|---|---|---|
  | 0.15 | 98 / 98 | 19 / 19 | 5 / 0 | 0.345 | 93.25 |
  | 0.20 | 98 / 98 | 19 / 19 | 8 / 1 | 0.368 | 92.77 |
  | **0.25** | 98 / 97 | 19 / 18 | 6 / 0 | 0.385 | 92.80 |
  | 0.30 | 92 / 92 | 16 / 16 | 1 / 0 | 0.409 | 92.91 |
  | 0.35 | 88 / 88 | 14 / 14 | 0 / 0 | 0.469 | 92.61 |

  Means are for the current rule. No offered design had a Phase 4 error. Choosing
  takes about 15 ms; generating takes 0.5 to 4.6 s, as before.
- Reviewed by eye: all 20 sets, and `docs/screenshots/m3-stage5-before-after.png`.
- Verified: 650 backend tests and 50 app tests pass; all static checks are clean.

### Corridor-width correction (2026-12-15)
- A step of a few centimetres in a corridor's end wall, where a thicker wall starts,
  made the corridor count as too narrow. The width is now the widest anyone can be
  and still walk to every part, ignoring end niches up to 150 mm deep. Stage 3's
  report, the gate and M2 share the function (`layout/measure.py`). The 900 mm
  minimum is unchanged. Generator version 0.3.1.
- The old measure also overlooked some very short pinches. These now count.
- Compared with an independent grid walker on 1,500 random corridors (not in the
  suite): no differences.
- Verified: 633 backend tests and 50 app tests pass; all static checks are clean.

### M3 Stage 4 report (2026-12-15)
- `generate_layouts` (`layout/engine.py`) goes from a brief and a plot to ranked
  designs, with `search.py`, `slicing.py`, `fittings.py`, `gate.py` and `diversity.py`.
  No endpoint. Phase 4, M2's rules and the design schema are unchanged. Generator
  version 0.3.0.
- Median time on the idle development machine (`python -m tests.generation.benchmark`):

  | Brief and plot | Result | Time |
  |---|---|---|
  | 2 bedrooms, 12 x 18 m | 5 of 5 | 1.3 s |
  | 2 bedrooms, dining room, car, 12 x 18 m | 5 of 5 | 1.8 s |
  | 2 bedrooms, 7 x 22 m | 3 of 5 | 0.3 s |
  | 3 bedrooms, car, 15 x 20 m | 5 of 5 | 2.7 s |
  | 4 bedrooms, car, 16 x 24 m | 4 of 5 | 1.9 s |

  The targets are 3 s (small) and 6 s (medium). With other programs keeping the
  processor busy, the second case took 3.4 s and the fourth 4.5 s. Working out
  sizes takes most of the time.
- Several hundred random briefs and plots (not in the suite) gave no crash, and each
  offered design passed Phase 4, M2 and the gate when checked again. A few of those
  small briefs took 3 to 4.7 s and a few five-bedroom ones just over 6 s.
- Found in review: a window right in front of another wing of the house counted as
  daylight. Fixed in the gate.
- Reviewed by eye: `docs/screenshots/m3-stage4-*.png`, with one refused plan.
- Verified: 619 backend tests and 50 app tests pass; Ruff, Pyright strict,
  `api:check`, `schema:check` and the app's lint and types are clean.

### Minimum-width correction (2026-12-15)
- M2 took the shorter side of the bounding box as a room's width, so 5,000 x 3,150 mm
  failed a 5,000 mm minimum. M1 made the same assumption and refused such a
  brief as contradictory. Both corrected, with the sizing that shares the rule
  (ADR-030, "True widths"). Weights and other rules are unchanged. Generator
  version 0.2.1.
- M2's own work on a 7-room house takes about 1 ms.
- Verified: 559 backend tests and 50 app tests pass; all static checks are clean.

### M3 Stage 3 report (2026-12-15)
- M1 first (own commit): a living room or kitchen holding the dining area has its
  own larger defaults (`planningType`). Generator version 0.2.0.
- `layout/minimums.py` (the approved table), `layout/measure.py` (usable space of any
  shape), `layout/sizing.py` (what to ask for, relaxation, report). No search or
  endpoint; the caller supplies the function that tries to lay rooms out. Phase 4
  and M2's rules are unchanged.
- The Stage 1 relaxation model now also covers the user's own optional and strong
  sizes, with source, priority and reason. It refuses a mandatory one.
- Found by property tests: Shapely's overlay can give a wrong answer when edges
  nearly coincide, so every place found for a rectangle is checked directly.
  40,000 random L-shapes (not in the suite) then all matched the exact formula.
- Reviewed by eye: `docs/screenshots/m3-stage3-*.png`, a fixed test plan at full
  sizes and on a plot too shallow for them. No gaps, overlaps or lost rooms.
- Verified: 548 backend tests and 50 app tests pass; Ruff, Pyright strict,
  `api:check`, `schema:check` and the app's lint and types are clean.

### M3 Stage 2 report (2026-12-15)
- `layout/arrangement.py` (input model and room checks), `walls.py`,
  `openings.py`, `realise.py`. One floor, rectangular envelopes. No search, sizing
  or quality gate, and no endpoint; the design schema, OpenAPI, Phase 4 and M2 are
  unchanged.
- Rooms and walls take coordinates from one table, so shared corners are
  identical numbers. Where a wall's thickness changes along a room's side the
  room gets an extra corner, which keeps Phase 4's clear area exact.
- Found by property and fuzz tests: rooms out of line by less than the walls'
  thickness make unjoined wall bodies collide. These are refused
  (`arrangement.walls_collide`); a property test confirms each refusal against
  Phase 4. 12,000 further random arrangements with notches, courtyards and
  parking (not in the suite) gave 10,270 designs with no Phase 4 errors; the
  others were refused or had no possible entrance.
- Reviewed by eye: `docs/screenshots/m3-stage2-*.png`. No gaps, overlaps, doubled
  walls, misplaced openings or cut-off rooms.
- Time: 1.4 ms for a 7-room house and 3.8 ms for 24 rooms (Phase 4 takes about
  22 ms for the house).
- Verified: 506 backend tests and 50 app tests pass; Ruff, Pyright strict,
  `api:check`, `schema:check` and the app's lint and types are clean.

### M3 Stage 1 report (2026-12-15)
- `app/engines/generation/layout`: `models.py` and `envelope.py`. No layouts are
  generated, and there is no endpoint; OpenAPI, shared types and the design
  schema are unchanged.
- The result model refuses dishonest results: a failed search cannot claim a
  proof, a stopped search must name its limit, and anything but success needs
  a reason.
- Envelopes work at any rotation and run along the plot's front. A property test
  asks Phase 4 whether walls on the envelope stay in the buildable area.
- The import guard scanned only the top folder; it now covers subpackages, with a
  test that a forbidden import in one is found.
- Found while testing, all fixed in `envelope.py`: rotation noise cost 1 mm of
  envelope; an angle taken from a short, rounded front edge made long plots look
  skewed; and Phase 4 can list one corner of a rotated buildable area twice,
  which hid the rectangle (36 of 3,000 realistic rotated plots; now 0). Phase 4
  itself is unchanged.

- Verified: 453 backend tests pass (405 before the M2 follow-up); Ruff, Pyright
  strict, `api:check` and `schema:check` are clean. 12,000 further random rotated
  plots (not in the suite) each gave an envelope.

### M2 follow-up (2026-12-15)
- `evaluate_candidate` accepts an analysis from `analyze_candidate`, so the
  generator analyses each design once. An analysis of another design, or of one
  changed since, is refused.
- Opposite windows (north and south, east and west) now count as cross
  ventilation. The check compared wall angles, not the directions windows face.

### M2 report (2026-12-15)
- `app/engines/generation/scoring.py`: 25 rules with stable ids, checks with
  priority and source, hard violations separated from soft scores, criterion
  and priority weighting, ranking by feasibility first (ADR-029). It scores
  candidates someone else supplies; it does not generate floor plans. No API
  endpoint by design; OpenAPI, shared types and the design schema are
  unchanged.
- Tests: 27 scoring tests (2 property tests: ranking order on random scores,
  and no configuration lifting an infeasible real candidate, with random
  weights, overrides and input order). The import guard now also allows
  Shapely (pure geometry); network, database and LLM imports stay blocked.
  Full backend suite: 405 passed, 0 failed (1 known NumPy warning). Ruff,
  Pyright strict, `api:check`, `schema:check`, `app:check` (50 Jest tests) and
  the migration test pass. Ranking output was byte-identical under three hash
  seeds.
- Review fixes: a partial `criterionWeights` used to set every unnamed
  criterion to 0 (all scores became 100); a mandatory target area needed an
  exact float match (now ±0.01 m², like the other area rules); repeated
  daylight preferences produced duplicate check ids (the key now starts with
  the preference index); daylight window lookup moved out of the per-room loop.
- Benchmark (`python -m tests.generation.benchmark`, median of 5, this
  machine with other projects' containers running; whole-call times varied up
  to ~1.5× between runs):

  | Case | Rooms | Checks | `rank_candidates` | Scoring only |
  |---|---|---|---|---|
  | small: 1 candidate, 2 floors | 12 | 38 | 45–50 ms | 0.5 ms |
  | medium: 5 candidates, 3 floors | 36 | 92 | 0.51–0.53 s | 11 ms |
  | large: 10 candidates, 4 floors | 144 | 283 | 3.3–3.7 s | 60–80 ms |
  | many rooms + 25 relations: 1 candidate | 144 | 283 | 0.33–0.41 s | 5–8 ms |
  | worst case: 650 bedrooms, no doors | 650 | 697 | 1.5–1.9 s | 16–18 ms |

  Scoring itself is 1–3% of the time; the Phase 4 geometry analysis of each
  candidate is the rest, and grows linearly with candidates. No target is set.

### M1 report (2026-12-09)
- `app/engines/generation` (`preferences.py`, `programme.py`) and
  `POST /generation/normalize`. OpenAPI and shared types regenerated. Design
  schema unchanged.
- Tests: 30 engine tests (including 2 property tests and an import guard) and
  4 API tests. The full backend suite gives 378 passed, 0 failed (1 known
  NumPy warning, see KNOWN_LIMITATIONS). Ruff and Pyright strict are clean;
  `api:check`, `schema:check` and the app `tsc` pass.
- A property test found that the same adjacency could be given twice with
  different priorities. Such duplicates are now refused at validation.

## Phase 4 report (2026-12-08)

### Built
- **Engine** `backend/app/engines/geometry` (ADR-021…026): deterministic,
  pure, no LLM, schema 1.0.0 unchanged.
  - Plot: rectangle, tapered and polygon builders (either winding,
    reoriented with edge mapping), boundary checks, self-intersections,
    collinear corners, angles, convexity, true-north bearings and compass
    sides, (east, north) coordinates, unit conversions (exact factors).
  - Buildable area: per-edge setbacks (multiple roads), restriction zones,
    setbacks deeper than the plot or meeting across it, empty, disconnected
    and narrow regions, coverage and floor-area caps.
  - Rooms: centreline, clear and external outlines and dimensions, area,
    containment (plot, buildable), overlaps, adjacency and connections,
    user/regulation minimum sizes, unwalled sides, rooms without access.
  - Walls: footprints, sides, exterior/shared, junctions (corner, tee,
    continuation), crossings, duplicates, body collisions, free ends, kind
    mismatches, walls off room boundaries or in setbacks.
  - Openings: positions, what they connect, beyond/taller than the wall,
    overlaps, cuts into joining walls, short piers, doors to nowhere, main
    entrance.
  - Floors: elevations, gross/enclosed area, stairs (risers, fit, skipped or
    missing levels, arrival), reachability by stairs, overhangs and
    unsupported load-bearing walls (observations only), circulation from the
    entrance, height/floors/coverage/FAR limits, brief room counts.
  - Validation: one `Issue` shape with stable rule and issue ids, severity,
    category (geometry, user requirement, design, regulation, structural),
    elements, measurements, suggestion, location; a disclaimer on every
    report.
  - Operations: add/remove/move/resize room, add/remove wall, add/move/remove
    opening, modify dimensions, replay changes; atomic, validated, exact
    inverse, original returned on any failure, `reject_new_errors` policy.
  - Input budget: 2,000 elements / 5,000 corners per design; 20 operations
    per request; 2,000 changes per `applyChanges` and per batch (ADR-025).
- **API**: `GET /geometry/rules`, `POST /geometry/plot-shape`, `/site`,
  `/analyze`, `/operations`; `GET /projects/{id}/site/analysis`;
  `GET|POST /projects/{id}/versions/{versionId}/analysis` (with the brief).
  OpenAPI and `@archnova/shared-types` regenerated.
- **Tests**: 161 geometry + 36 API tests; authorization matrix extended.

### Fixed during completion
- Hypothesis ≥ 6.156 failed to import (Application Control blocks its compiled
  module); pinned below 6.156 (pure Python) instead of dropping property tests.
- Three rooms × openings/links scans made linear (measured before: 1,600 rooms
  ~3 s with these loops prominent in the profile; after: growth from 100 to
  400 rooms stays near-linear, enforced by `test_performance.py`).
- No bound on design size: added the input budget and the 20-operation cap.
- `applyChanges` accepted 10,000 changes and rescanned every id per added
  element: 8.0 s of CPU for one 2.4 MB request at the budget. Now capped at
  2,000 changes, with duplicates left to the final schema validation: the same
  attack at 2,000 changes takes 0.06 s.
- That cap then made any successful batch recording more than 2,000 changes
  fail with HTTP 500 while building its inverse (found by review). Batches
  are now refused with `too_many_changes` (status `invalid`, original
  returned, HTTP 200) before the inverse is built.
- A short pier between two openings was reported twice.
- Earlier in the phase: self-intersection sweep, wall-collision query padding,
  missing-wall crash in `modifyDimensions`, malformed replay data giving 500.

### Verified (2026-12-08)
| Check | Result |
|---|---|
| Backend pytest (Postgres up) | **341 passed**, 0 failed, 54.9 s (1 NumPy warning from a sub-micrometre Hypothesis input, see KNOWN_LIMITATIONS) |
| Geometry suite | 161 passed (18–32 s; the random operation-batch property test varies) |
| Ruff check + format | clean (86 files) |
| Pyright strict | 0 errors |
| `schema:check` | up to date; 5/5 Node schema tests |
| `api:check` | up to date; app `tsc` clean against the new types |
| Extra fuzzing (not in the suite) | 3,000 random operation batches and 2,000 random floors: no crash, every failure returned the original, every success undid exactly |

### Benchmark (`python -m tests.geometry.benchmark`, median of 5, development machine)
| Case | Rooms | Walls | Analyse | One operation |
|---|---|---|---|---|
| small: 2 floors × 6 rooms | 12 | 18 | 23 ms | 49 ms |
| medium: 3 floors × 12 rooms | 36 | 45 | 52 ms | 109 ms |
| large: 4 floors × 36 rooms | 144 | 156 | 177 ms | 638 ms |
| budget: 1 floor × 650 rooms (~1,980 elements) | 650 | 653 | 1,372 ms | 2,875 ms |
| adversarial: 9 rooms × 512 corners | 9 | 4 | 2,253 ms | 4,462 ms |

Timings vary up to ~2× between runs on this machine (other projects' Docker
containers were running); an earlier run measured the small case at 57 ms and
the budget case at 0.7 s. Worst 20-operation batch (wall-syncing resizes): 3.5–7 s
on a design at the element budget, 0.55 s on the large house.

## Phase 3 report (2026-12-05)

### Built
- **App** (`apps/mobile`): Expo SDK 58, React Native 0.88, React Native Web,
  Expo Router, TypeScript strict. Screens: sign in, sign up, forgot password,
  dashboard, new project, project overview, plot and floors, requirements,
  workspace, version history, project settings, account, 404.
- **Authentication** against the existing API (no new auth logic, ADR-017):
  protected routes (`Stack.Protected`), session restored at start-up,
  single-flight refresh with rotation, refresh ahead of expiry, renew-and-retry
  on 401, and a clear "session ended" return to sign-in. Refresh token in the
  Keychain/Keystore on native and `sessionStorage` on the web; access token in
  memory only. Sign out, sign out everywhere, password change.
- **Dashboard**: welcome, new project, recent projects (shown when there are
  more than three), project cards with status, set-up progress, next step and
  last-modified time, debounced search, status filter, sort, "show more"
  pagination, empty states for new users and for no matches, and loading and
  error states with retry.
- **Projects**: create, view, rename, describe, set status, duplicate (now
  including requirements), delete with confirmation; another user's project
  shows "not found".
- **Plot and floors**: rectangle, tapered and custom (corner list) shapes;
  metres or feet; orientation as "front faces" or exact north angle (schema
  convention); road sides and width; per-side setbacks; floors above ground,
  basements and per-floor heights; optional local limits; a to-scale preview
  with north arrow; validation before saving (clockwise corners are
  reoriented, self-intersections refused).
- **Requirements**: bedrooms, bathrooms (attached), kitchens and style,
  living rooms, dining, parking (cars, two-wheelers, covered), balconies,
  staircase, eight additional room types, custom rooms with optional area,
  notes. Backed by a new API resource (below).
- **Workspace foundation**: current version, floor switcher, plot view, "save
  a version" from the plot and floors (ADR-019, no invented geometry), and
  panels for generation, 2D editor, Vastu, assistant and 3D, each marked
  "Phase N · not built".
- **History**: every version with source, message and time; details (floors,
  rooms, walls, parent, restored-from); restore as a new version with
  conflict handling.
- **Backend** (additive): `GET/PUT /projects/{id}/requirements` with migration
  0003 (`project_requirements`); `q` and `sort` on `GET /projects`;
  `hasRequirements` on `Project`; duplicate copies requirements; the default
  CORS origin for the app's dev server moved from 8081 to 8181. The design
  schema is unchanged (1.0.0).
- **Shared contract**: `packages/shared-types`, generated from OpenAPI
  (ADR-020), with `pnpm api:generate` / `pnpm api:check`.
- **Website fix**: the Vastu demo's "Road faces east" and "Road faces west"
  presets had their angles swapped (the "main entrance faces" readout
  contradicted the button). Fixed and covered by the website e2e test.

### Verified
| Check | Result |
|---|---|
| Backend pytest | 144 passed (12 new: requirements, search, sort; authorization matrix extended) |
| Ruff, Pyright strict | clean |
| `api:check`, `schema:check` | up to date |
| App ESLint, tsc (app + e2e) | clean |
| App Jest | 50 passed (9 suites, incl. routing integration on the real routes) |
| App e2e (Playwright, exported web build, real API) | 14 passed: the full completion journey, sessions and expiry, isolation, dashboard, validation, custom plots, axe on every screen, no overflow at 375/768/1280 px |
| Website check, build, e2e | 21 unit, build OK, 60/60 e2e |
| Dev workflow | `pnpm app:web` serves and builds the dev bundle; sign-in renders in Chrome with no console errors; dev API answers CORS for the app's origin |

Screenshots: `docs/screenshots/app-*.jpg` (index in `docs/screenshots/README.md`).

### Not done / known gaps
See KNOWN_LIMITATIONS (App section): web token storage trade-off, iOS and
Android not run, plot checks are input checks only, no unsaved-changes
warning, separate website and app sessions, no native builds.

## Phase 1 report (2026-12-05)

### Built
- **Website** (`apps/website`): Next.js 16, React 19, TypeScript strict,
  Tailwind 4, Motion. Pages: home, features, how it works, AI floor-plan
  generation, 2D and 3D design, Vastu intelligence, pricing, about, contact,
  FAQ, privacy, terms, sign-up, sign-in, forgot/reset password, account,
  404; `sitemap.xml`, `robots.txt`, icon, Open Graph image, JSON-LD
  (Organization, WebSite, FAQPage), per-page titles, descriptions and
  canonicals; security headers.
- **Design system**: drafting-paper palette, Instrument Serif / IBM Plex,
  shared UI components (buttons, section headings, sheet frames, status
  badges, demo notices, segmented control, form fields).
- **Drawings from data**: a hand-drawn sample design (schema 1.0.0, validated
  in tests) rendered as dimensioned plans, an interactive 3D view (plan ↔
  model, floors, exploded, rotate), a step-by-step generation walkthrough, a
  scripted assistant with live checks (accept, reject, undo, refusals), and a
  Vastu direction-zone demo that recomputes with orientation. All demos are
  labelled; no Vastu recommendations are shown.
- **Honest content**: every capability carries an available / in development /
  planned status from one source; no testimonials, customer numbers or prices;
  early access is free and paid plans are "to be announced"; legal pages are
  marked as drafts pending legal review.
- **Auth connected** after checking the API contract: BFF route handlers keep
  tokens in HTTP-only cookies, check `Origin` on POSTs, renew expired access
  tokens with refresh rotation (ADR-014).
- **Backend**: `POST /api/v1/contact` with `contact_messages` (migration
  0002), 4 tests; `.env.example` now points reset links at the website.

### Verified
- Backend: 132 tests pass (128 + 4 contact); Ruff and Pyright clean; migration
  0002 applied to the dev database and covered by the drift test.
- Website: ESLint clean, `tsc` clean, 21 Vitest tests pass.
- Manually against the running API: register (201, cookies set), session
  (200), wrong password (401 message), cross-origin POST (403), logout (204,
  then signed out), contact (202).
- Every page loaded in Chrome without console errors (a hydration mismatch in
  the 3D view's `viewBox` was found and fixed by rounding).
- Production build passes (30 routes; 23 static, auth/account dynamic).
- Playwright, production build against a real backend and a fresh
  `archnova_e2e` database: **60/60 pass** — every page (status, one h1, title,
  description, no console errors), every internal link and CTA, axe WCAG 2.1
  A/AA on every page and the mobile menu (0 violations), no horizontal
  overflow at 375/768/1280/1920 px, menus and focus handling, every demo, the
  full auth journey including refresh-token renewal and cookie flags,
  cross-origin rejection, and the contact form.
- Screenshots reviewed by eye and saved in `docs/screenshots/` (desktop 1440
  px for every public page, mobile 390 px for four pages).

### Notes
- The planned `POST /waitlist` was not built: early access *is* an account,
  so a separate waiting list would duplicate sign-up.
- Not deployed; no hosting chosen yet (Phase 10).

## Phase 2 report (2026-12-04)

**Completed**
- PostgreSQL via synchronous SQLAlchemy 2 + psycopg 3; Alembic migration
  `0001_initial_schema` (7 tables, constraints, immutability trigger).
- Authentication: Argon2id passwords; 15-minute access JWTs bound to
  server-side sessions; rotating single-use refresh tokens with replay
  detection; logout, logout-all, password change, password reset.
- Projects: create, list (paged, status filter), get, update, soft delete,
  duplicate; site configuration validated with the canonical `Site` model;
  floor programme.
- Design versions: every save validated with `load_document`; immutable rows
  (API offers no edit/delete, DB trigger rejects UPDATE); optimistic
  concurrency with `baseVersionId` (409 on conflict); restore creates a new
  version.
- Ownership scoping in one repository; foreign projects give 404.
- One error format; request body limit (413), including chunked uploads.
- 19 endpoints, documented in API_DOCUMENTATION.md.

**Tests run:** 128 backend tests passed (unit, API, real-Postgres database,
migration up/down/drift); Ruff and Pyright strict clean; schema check passed
(5 Node tests). Manual end-to-end run against the dev database over HTTP:
register → project → site → save → stale save (409) → restore → history →
direct SQL UPDATE refused by the trigger → logout ends access immediately.

**Fixed during the phase**
- Database connections stalled 8 s each because `localhost` tried IPv6 first;
  URLs now use `127.0.0.1`, plus a 10 s connect timeout.
- Rows written in one transaction shared a timestamp (`now()` is the
  transaction start), which made ordering random; timestamps now come from the
  application clock.
- Oversized chunked uploads returned 400 instead of 413; the body limit now
  reads the body itself, before the app runs.
- A blanket UPDATE ban on versions would have made users undeletable
  (`ON DELETE SET NULL` is an UPDATE); the trigger allows only reference
  columns changing to NULL.

**Next**
1. Phase 1 (marketing website) and Phase 3 (Expo app: auth screens,
   dashboard, project/site/floor/requirements flows) can now proceed.
2. Before launch: email provider, email verification, rate limiting (Phase 10).

## Phase 0 report

**Completed**
- Git repository initialised on `main` with remote `origin` →
  github.com/kadapalanikith/archnova (remote was empty; nothing pushed).
- Monorepo: pnpm workspaces (`apps/*`, `packages/*`) and a Python backend.
- FastAPI app factory, environment settings, CORS restriction, health route.
- Canonical design schema v1.0.0 with structural validation, version upgrade
  framework, generated JSON Schema and TypeScript types, staleness checks.
- Reference fixture (two-storey, 9 m × 15 m plot).
- Docker Compose for Postgres 17 and Redis 7, on ports 5433/6380.
- Documentation set in `docs/`, CI workflow in `.github/workflows/ci.yml`.

**Tests run:** 34 pytest tests passed; 5 Node tests passed; Ruff lint and
format clean; Pyright strict 0 errors; schema staleness check passed; API
smoke-tested with Uvicorn; Postgres and Redis health-checked.

**Next (Phase 1 and 2 can run in parallel)**
1. Phase 1: brand identity and the Next.js marketing site.
2. Phase 2: SQLAlchemy and Alembic, users and authentication, projects API.
3. Spikes for ADR-006 (2D on Skia) and ADR-007 (3D on R3F) before Phase 6/9 work.
4. Before Phase 5: LLM provider evaluation (AI_ENGINE.md).
5. Before Phase 7: sourced Vastu rule set and a reviewer.

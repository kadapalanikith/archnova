# Testing

## Running tests

```bash
# Backend (from backend/, venv active). Needs Postgres: `pnpm infra:up`.
python -m pytest            # unit, API, database and migration tests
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

## Backend and schema suites: 144 backend tests + 5 Node tests

| Suite | Tests | Covers |
|---|---|---|
| `test_design_schema.py` | 28 | schema validity, round-trip, every structural rejection rule, derived elevations, upgrade path |
| `test_security.py` | 14 | Argon2id hashing, opaque tokens, JWT round-trip, expiry, tampering, wrong type/issuer/audience, `alg=none` |
| `test_auth_api.py` | 27 | registration, case-insensitive emails, password rules, login, enumeration-safe errors, disabled users, refresh rotation, replay detection, expiry, logout, logout-all, password change, the full reset flow |
| `test_requirements_api.py` | 12 | brief round trip, defaults filled in, replace, validation (counts, attached ≤ bathrooms/bedrooms, extra-room types, blank names, unknown fields), touches the project, copied on duplicate; search (name/description, case, literal `%` and `_`, with status, per user) and the three sort orders |
| `test_projects_api.py` | 14 | CRUD, validation, pagination, status filter, soft delete, site via the design schema, floor-stack rules, duplication |
| `test_versions_api.py` | 10 | save, canonical storage, validation on every save, 409 on a stale base, history, restore as a new version, cross-project ids, server-only sources, no edit/delete endpoints |
| `test_authorization.py` | 4 | every project endpoint (now including requirements) as another user gives 404 and changes nothing; 401 when unauthenticated; listings are isolated |
| `test_errors.py` | 6 | one error shape for 404/405/422/413, including chunked uploads |
| `test_db_constraints.py` | 12 | trigger blocks each content-column UPDATE, user deletion still cascades, unique version numbers, lower-case emails, enum CHECKs, unique floor levels |
| `test_migrations.py` | 1 | upgrade → downgrade → upgrade on an empty database; models and migration have no drift |
| `test_health.py`, `test_config.py` | 5 + 7 | liveness/readiness, docs off in production, CORS, secret and URL requirements |
| `test_contact_api.py` | 4 | message stored with normalised email and user agent, default topic, honeypot accepted but not stored, validation |
| `packages/design-schema/test/schema.test.mjs` | 5 | JSON Schema accepts fixtures and rejects malformed documents |

## Strategy by phase

- **Geometry engine:** property-based tests (Hypothesis) on polygon operations,
  plus golden fixtures for known layouts.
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

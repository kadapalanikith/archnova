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
```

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

## Backend and schema suites: 132 backend tests + 5 Node tests

| Suite | Tests | Covers |
|---|---|---|
| `test_design_schema.py` | 28 | schema validity, round-trip, every structural rejection rule, derived elevations, upgrade path |
| `test_security.py` | 14 | Argon2id hashing, opaque tokens, JWT round-trip, expiry, tampering, wrong type/issuer/audience, `alg=none` |
| `test_auth_api.py` | 27 | registration, case-insensitive emails, password rules, login, enumeration-safe errors, disabled users, refresh rotation, replay detection, expiry, logout, logout-all, password change, the full reset flow |
| `test_projects_api.py` | 14 | CRUD, validation, pagination, status filter, soft delete, site via the design schema, floor-stack rules, duplication |
| `test_versions_api.py` | 10 | save, canonical storage, validation on every save, 409 on a stale base, history, restore as a new version, cross-project ids, server-only sources, no edit/delete endpoints |
| `test_authorization.py` | 4 | every project endpoint as another user gives 404 and changes nothing; 401 when unauthenticated; listings are isolated |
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

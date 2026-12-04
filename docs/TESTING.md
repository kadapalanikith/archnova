# Testing

## Running tests

```bash
# Backend (from backend/, venv active)
python -m pytest            # unit + API tests
python -m ruff check . && python -m ruff format --check .

# From the repo root
pnpm backend:typecheck      # Pyright strict on backend/app and backend/tests
pnpm schema:check           # generated schema/types are current, TS compiles, fixtures match
```

## Current suite (Phase 0)

| Suite | Tests | Covers |
|---|---|---|
| `backend/tests/test_design_schema.py` | 28 | fixture validity, round-trip, every structural rejection rule, derived elevations (incl. basements), version upgrade path |
| `backend/tests/test_health.py` | 3 | health endpoint, `/docs` disabled in production, CORS allow/deny |
| `backend/tests/test_config.py` | 3 | env parsing, wildcard CORS rejected, invalid environment rejected |
| `packages/design-schema/test/schema.test.mjs` | 5 | JSON Schema accepts fixtures, rejects unknown keys, wrong version, short polygons |

## Strategy by phase

- **Geometry engine:** property-based tests (Hypothesis) on polygon operations,
  plus golden fixtures for known layouts.
- **Generator:** every generated design must pass validation, and the tests
  record how often generation finds a feasible layout across a matrix of plot
  sizes and room programmes.
- **API:** tests against a real Postgres (the docker-compose service), each test
  in a rolled-back transaction.
- **AI:** fake-provider unit tests; opt-in live evaluation set.
- **Frontend:** component tests (Jest / React Native Testing Library), and
  Playwright for the website and the Expo web build, covering the end-to-end
  journey in the brief.

A feature counts as tested only when tests exercise its behaviour. Compiling
is not enough.

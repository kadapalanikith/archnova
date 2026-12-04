# ArchNova

ArchNova is an AI-assisted architectural design platform. It lets people
without drafting skills design a home: enter a plot and requirements, get
structured floor plans, edit them in 2D, view them in 3D, get optional Vastu
guidance, and change designs by describing what they want.

> **Status: Phases 0, 1 and 2 complete.** The marketing website
> (apps/website) is built and tested, with sign-up, sign-in and contact
> connected to the API. Accounts, sessions,
> projects, sites, floors and immutable design versions work through the API.
> There is no design app yet; see
> [docs/DEVELOPMENT_PROGRESS.md](docs/DEVELOPMENT_PROGRESS.md).

ArchNova output is not a substitute for a licensed architect or structural
engineer, or for approval under local building regulations.

## Repository

```text
apps/website                 Next.js marketing site            (Phase 1)
apps/mobile                  Expo app: iOS, Android, web       (Phase 3)
backend/                     FastAPI API and deterministic engines
packages/design-schema       canonical design document (JSON Schema + TS, generated)
packages/shared-types        API types                          (Phase 2)
packages/architectural-rules sourced building rules             (Phase 4)
infrastructure/              docker-compose for local Postgres and Redis
scripts/                     code generation
docs/                        architecture, schema, progress, limitations
```

## Quick start

Requires Node ≥ 22, pnpm 11, Python ≥ 3.12 and Docker.

```bash
pnpm install
pnpm infra:up                         # Postgres on :5433, Redis on :6380

cd backend
python -m venv .venv
source .venv/Scripts/activate         # macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements-dev.txt
cp .env.example .env                  # then set ARCHNOVA_JWT_SECRET (command in the file)
python -m alembic upgrade head        # create the tables
python -m pytest                      # run the backend tests (needs Postgres running)
python -m uvicorn app.main:app --reload  # http://localhost:8000/api/v1/health
```

From the repo root (backend venv active): `pnpm backend:typecheck`,
`pnpm schema:generate`, `pnpm schema:check`.

Website (with the API running on :8000): `pnpm website:dev` →
http://localhost:3100. Checks: `pnpm website:check`; end-to-end:
`pnpm website:build && pnpm website:e2e` (see docs/TESTING.md).

## Documentation

| Doc | Contents |
|---|---|
| [ARCHITECTURE](docs/ARCHITECTURE.md) | system design and decision log (ADRs) |
| [TECH_STACK](docs/TECH_STACK.md) | technologies, versions, status |
| [DESIGN_SCHEMA](docs/DESIGN_SCHEMA.md) | the canonical design document |
| [DATABASE_SCHEMA](docs/DATABASE_SCHEMA.md) | tables, implemented and planned |
| [API_DOCUMENTATION](docs/API_DOCUMENTATION.md) | endpoints |
| [AI_ENGINE](docs/AI_ENGINE.md) | how the LLM is constrained |
| [VASTU_ENGINE](docs/VASTU_ENGINE.md) | sourced, advisory Vastu rules |
| [TESTING](docs/TESTING.md) · [DEPLOYMENT](docs/DEPLOYMENT.md) | how to test and run |
| [DEVELOPMENT_PROGRESS](docs/DEVELOPMENT_PROGRESS.md) · [KNOWN_LIMITATIONS](docs/KNOWN_LIMITATIONS.md) | status and honest gaps |

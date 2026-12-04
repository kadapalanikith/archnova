# Development Progress

Last updated: 2026-12-04

Statuses: **Not started** · **In progress** · **Implemented** (code exists,
not fully tested) · **Tested** (behaviour covered by passing tests) ·
**Blocked**. "Production validated" is tracked separately and is not claimed for
anything yet.

## Phases

| Phase | Deliverable | Status |
|---|---|---|
| 0 Repository & architecture | Working development foundation | **Tested** |
| 1 Branding & marketing website | Deployable marketing site | Not started |
| 2 Backend foundation | DB, auth, users, projects API | Not started |
| 3 Main application | Navigation, dashboard, project/plot/requirements flows | Not started |
| 4 Geometry engine | Plot/room/wall geometry, setbacks, collisions, validation | Not started |
| 5 AI floor-plan generation | Constraint extraction, layout search, ranked alternatives | Not started |
| 6 2D editor | Render, edit, snap, measure, undo/redo, save, export | Not started |
| 7 Vastu intelligence | Sourced rules, direction mapping, analysis | Not started |
| 8 AI design assistant | Chat → validated operations → preview → apply/undo | Not started |
| 9 Multi-floor & 3D | Building geometry, 3D viewer, floor switching, sync | Not started |
| 10 Production readiness | Security audit, monitoring, deployment, backups | Not started |

## Feature matrix

| Feature | UI | Backend | Integration | Tested |
|---|---|---|---|---|
| Canonical design schema v1 (Python + JSON Schema + TS) | — | Implemented | Generated TS types | **Yes** (33 tests) |
| Schema version upgrade framework | — | Implemented | — | **Yes** |
| Health endpoint, settings, CORS | — | Implemented | — | **Yes** |
| Local Postgres + Redis | — | Running in Docker | Not yet used by code | Manually verified |
| Marketing website | Not started | — | — | — |
| Authentication | Not started | Not started | — | — |
| Projects dashboard | Not started | Not started | — | — |
| Plot configuration | Not started | Not started | — | — |
| Requirements collection | Not started | Not started | — | — |
| Geometry validation | — | Not started | — | — |
| Floor-plan generation | Not started | Not started | — | — |
| 2D editor | Not started | Not started | — | — |
| Vastu analysis | Not started | Not started | — | — |
| AI assistant | Not started | Not started | — | — |
| 3D visualisation | Not started | — | — | — |
| Save / versions / export / share | Not started | Not started | — | — |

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

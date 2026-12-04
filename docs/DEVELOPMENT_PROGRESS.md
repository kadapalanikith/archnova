# Development Progress

Last updated: 2026-12-04 (Phase 2)

Statuses: **Not started** · **In progress** · **Implemented** (code exists,
not fully tested) · **Tested** (behaviour covered by passing tests) ·
**Blocked**. "Production validated" is tracked separately and is not claimed for
anything yet.

## Phases

| Phase | Deliverable | Status |
|---|---|---|
| 0 Repository & architecture | Working development foundation | **Tested** |
| 1 Branding & marketing website | Deployable marketing site | Not started |
| 2 Backend foundation | DB, auth, users, projects API | **Tested** |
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
| Canonical design schema v1 (Python + JSON Schema + TS) | — | Implemented | Generated TS types; used by the versions API | **Yes** |
| Schema version upgrade framework | — | Implemented | Used on every read and save | **Yes** |
| Health / readiness, settings, CORS, body-size limit | — | Implemented | — | **Yes** |
| PostgreSQL + Alembic migrations | — | Implemented (migration 0001) | Dev DB migrated | **Yes** (upgrade/downgrade/drift test) |
| Registration, login, logout, logout-all | Not started | Implemented | — | **Yes** |
| Sessions: access JWT + rotating refresh, replay detection | Not started | Implemented | — | **Yes** |
| Password change and reset | Not started | Implemented (reset email only logged in dev) | No email provider | **Yes** |
| Profile (`/me`) | Not started | Implemented | — | **Yes** |
| Project CRUD, soft delete, duplicate, pagination | Not started | Implemented | — | **Yes** |
| Ownership isolation (404 for others' projects) | — | Implemented | — | **Yes** (every endpoint) |
| Site configuration (canonical `Site` validation) | Not started | Implemented | — | **Yes** |
| Floor programme | Not started | Implemented | — | **Yes** |
| Immutable design versions, optimistic concurrency, restore | Not started | Implemented (+ DB trigger) | — | **Yes** |
| Consistent error format | — | Implemented | — | **Yes** |
| Rate limiting | — | Not started | — | — |
| Email verification | Not started | Not started | — | — |
| Marketing website | Not started | — | — | — |
| Requirements collection | Not started | Not started | — | — |
| Geometry validation | — | Not started | — | — |
| Floor-plan generation | Not started | Not started | — | — |
| 2D editor | Not started | Not started | — | — |
| Vastu analysis | Not started | Not started | — | — |
| AI assistant | Not started | Not started | — | — |
| 3D visualisation | Not started | — | — | — |
| Export / share | Not started | Not started | — | — |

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

# Development Progress

Last updated: 2026-12-05 (Phase 1)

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
| Registration, login, logout, logout-all | Website sign-up, sign-in, sign-out (logout-all: API only) | Implemented | Website BFF, HTTP-only cookies | **Yes** (API + e2e) |
| Sessions: access JWT + rotating refresh, replay detection | Not started | Implemented | — | **Yes** |
| Password change and reset | Website reset request + reset page (change: API only) | Implemented (reset email only logged in dev) | No email provider | **Yes** |
| Profile (`/me`) | Website account page (read-only) | Implemented | — | **Yes** |
| Project CRUD, soft delete, duplicate, pagination | Not started | Implemented | — | **Yes** |
| Ownership isolation (404 for others' projects) | — | Implemented | — | **Yes** (every endpoint) |
| Site configuration (canonical `Site` validation) | Not started | Implemented | — | **Yes** |
| Floor programme | Not started | Implemented | — | **Yes** |
| Immutable design versions, optimistic concurrency, restore | Not started | Implemented (+ DB trigger) | — | **Yes** |
| Consistent error format | — | Implemented | — | **Yes** |
| Rate limiting | — | Not started | — | — |
| Contact messages (`POST /contact`, honeypot) | Website form | Implemented (migration 0002) | Website `/api/contact` | **Yes** (backend + e2e) |
| Email verification | Not started | Not started | — | — |
| Marketing website (17 pages, SEO files, 404) | Implemented | — | — | **Yes** (unit + 60 e2e, axe, 4 widths) |
| Requirements collection | Not started | Not started | — | — |
| Geometry validation | — | Not started | — | — |
| Floor-plan generation | Not started | Not started | — | — |
| 2D editor | Not started | Not started | — | — |
| Vastu analysis | Not started | Not started | — | — |
| AI assistant | Not started | Not started | — | — |
| 3D visualisation | Not started | — | — | — |
| Export / share | Not started | Not started | — | — |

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

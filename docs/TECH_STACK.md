# Tech Stack

Status legend: **Adopted** (in use), **Planned** (chosen, not yet installed),
**Provisional** (chosen pending a spike; see ARCHITECTURE.md ADRs).

## Installed today (Phase 0)

| Area | Choice | Version | Status |
|---|---|---|---|
| JS runtime / package manager | Node.js, pnpm workspaces | 24.18 / 11.22 | Adopted |
| Backend language | Python | 3.14 (code targets ≥ 3.12) | Adopted |
| API framework | FastAPI + Uvicorn | 0.165 / 0.55 | Adopted |
| Validation / settings | Pydantic v2, pydantic-settings | 2.14 / 2.16 | Adopted |
| Backend tests | pytest, httpx2 (Starlette test client) | 9.2 / 2.18 | Adopted |
| Lint / format | Ruff | 0.17 | Adopted |
| Type checking (Python) | Pyright strict (ADR-008) | 1.1.414 | Adopted |
| Schema → TS | json-schema-to-typescript, Ajv (tests) | 15 / 8 | Adopted |
| Local services | Docker Compose: PostgreSQL 17, Redis 7 | — | Adopted |

## Chosen for later phases

| Area | Choice | Status | Why / alternatives considered |
|---|---|---|---|
| Marketing site | Next.js (App Router), TypeScript, Tailwind CSS, Framer Motion | Planned (Phase 1) | SEO and static generation; brief's recommendation. |
| App | Expo + React Native, Expo Router, TanStack Query, Zustand | Planned (Phase 3) | One codebase for iOS, Android and web. |
| 2D editor | React Native Skia + Gesture Handler + Reanimated | Provisional (ADR-006) | SVG simpler but slower under gestures; Konva is web-only. |
| 3D | three.js via React Three Fiber (+ expo-gl on native) | Provisional (ADR-007) | Most mature JS 3D stack with RN support. |
| ORM / migrations | SQLAlchemy 2 + Alembic, psycopg 3 | Planned (Phase 2) | Brief's recommendation; mature. |
| Auth | Own implementation: Argon2id password hashes, short-lived JWT access + rotating refresh tokens | Planned (Phase 2) | Avoids vendor lock-in; revisit managed auth if social login/MFA are needed. |
| Geometry | Shapely 2 (GEOS), NumPy | Planned (Phase 4) | Robust polygon ops, offsets (setbacks), intersections. |
| Layout optimisation | Google OR-Tools CP-SAT | Planned (Phase 5) | Exact constraint solving for room packing; SciPy kept for continuous tweaks only if needed. |
| LLM | Provider-agnostic interface; provider chosen by evaluation | Planned (Phase 5/8) | See AI_ENGINE.md. |
| Background jobs | Redis-backed queue (arq or RQ) | Planned (Phase 5) | Generation can exceed a request timeout. |
| Object storage | S3-compatible API (MinIO locally) | Planned (Phase 11 exports) | Portable across providers. |
| PDF export | Server-side rendering from the design document | Planned | Library choice deferred to the export phase. |

## Cost notes

Everything installed today is open source and free. Paid services enter only
with an evaluation (need, free alternatives, estimated cost, lock-in) recorded
here first. Expected first paid items: LLM API usage, hosting, object storage,
transactional email.

## Environment notes

- The development machine's Windows Application Control blocks some unsigned
  native Python extensions (it blocked mypy's runtime). If a new native
  dependency fails with "An Application Control policy has blocked this file",
  prefer a pure-Python or Node alternative, or ask the machine owner to allow
  it; do not disable the policy from code.
- Starlette ≥ 1.10 expects `httpx2` for its test client; `httpx` still works
  but emits a deprecation warning.
- The same policy blocks the `.exe` launchers that pip creates in
  `.venv/Scripts` (`pip.exe`, `uvicorn.exe`, …). Always use the module form:
  `python -m pip`, `python -m uvicorn`, `python -m pytest`, `python -m ruff`.

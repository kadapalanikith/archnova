# Tech Stack

Status legend: **Adopted** (in use), **Planned** (chosen, not yet installed),
**Provisional** (chosen pending a spike; see ARCHITECTURE.md ADRs).

## Installed today (Phases 0–4)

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
| ORM / migrations | SQLAlchemy 2 (sync), Alembic | 2.0.58 / 1.20 | Adopted (Phase 2) |
| Postgres driver | psycopg 3 (binary build) | 3.x | Adopted (Phase 2) |
| Password hashing | argon2-cffi (Argon2id) | 25.1 | Adopted (Phase 2) |
| Access tokens | PyJWT (HS256) | 2.15 | Adopted (Phase 2) |
| Email validation | email-validator (via Pydantic `EmailStr`) | 2.4 | Adopted (Phase 2) |
| Computational geometry | Shapely 2 (GEOS 3.14), pinned to 2.2.x; NumPy only as its dependency (ADR-021) | 2.2.0 | Adopted (Phase 4) |
| Shapely types | types-shapely (dev) | 2.2 | Adopted (Phase 4) |
| Property-based tests | Hypothesis (dev), pinned < 6.156 (ADR-026) | 6.155.7 | Adopted (Phase 4) |
| Website framework | Next.js (App Router, Turbopack), React | 16.5 / 19.3 | Adopted (Phase 1) |
| Website language | TypeScript (strict, `noUncheckedIndexedAccess`) | 5.9 | Adopted (Phase 1) |
| Styling | Tailwind CSS (`@theme` tokens, PostCSS plugin) | 4.3 | Adopted (Phase 1) |
| Animation | Motion (`motion/react`, formerly Framer Motion) | 14.14 | Adopted (Phase 1) |
| Fonts | Instrument Serif, IBM Plex Sans, IBM Plex Mono via `next/font` (self-hosted at build) | — | Adopted (Phase 1) |
| Website lint | ESLint 9 + eslint-config-next (core-web-vitals, typescript) | 9 / 16.5 | Adopted (Phase 1) |
| Website tests | Vitest; Playwright with installed Chrome; axe-core | 5 / 1.65 / 4.14 | Adopted (Phase 1) |
| App | Expo SDK 58, React Native, React Native Web, Expo Router | 58.1 / 0.88 / 0.21 / 58.0 | Adopted (Phase 3) |
| App language | TypeScript (strict, `noUncheckedIndexedAccess`) | 6.0 (Expo SDK 58's version) | Adopted (Phase 3) |
| App drawing | react-native-svg (plot preview) | 15.16 | Adopted (Phase 3) |
| App token storage | expo-secure-store (iOS/Android); `sessionStorage` on the web (ADR-017) | 58.0 | Adopted (Phase 3) |
| App tests | Jest + jest-expo, React Native Testing Library, expo-router testing library; Playwright + axe on the web export | 30 / 58 / 14 / 1.65 | Adopted (Phase 3) |
| API types | openapi-typescript from the API's OpenAPI document (ADR-020) | 7.13 | Adopted (Phase 3) |

## Chosen for later phases

| Area | Choice | Status | Why / alternatives considered |
|---|---|---|---|
| App state | TanStack Query, Zustand | Not adopted in Phase 3 | The app's data needs were met by a small `useResource` hook and React context; revisit when the editor needs shared client state. |
| 2D editor | React Native Skia + Gesture Handler + Reanimated | Provisional (ADR-006) | SVG simpler but slower under gestures; Konva is web-only. |
| 3D | three.js via React Three Fiber (+ expo-gl on native) | Provisional (ADR-007) | Most mature JS 3D stack with RN support. |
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
- On first load, Application Control briefly blocked psycopg's compiled
  driver; later fresh processes loaded it fine. If `import psycopg` fails with
  "no pq wrapper available", re-run once. If it keeps failing, the fallback is
  the pure-Python `pg8000` driver (URL scheme `postgresql+pg8000://`).
- Use `127.0.0.1`, not `localhost`, in database URLs on Windows: `localhost`
  tries IPv6 `::1` first, which Docker does not serve, and every connection
  stalls until the connect timeout (measured: 8 s vs 0.02 s).
- Starlette ≥ 1.10 expects `httpx2` for its test client; `httpx` still works
  but emits a deprecation warning.
- From 6.156.1 Hypothesis ships a compiled extension (`hypothesis._native`)
  that the policy blocks ("DLL load failed … Application Control policy");
  `requirements-dev.txt` caps it below 6.156, the last pure-Python release
  (ADR-026). Shapely's compiled GEOS extension loads fine.
- The same policy blocks the `.exe` launchers that pip creates in
  `.venv/Scripts` (`pip.exe`, `uvicorn.exe`, …). Always use the module form:
  `python -m pip`, `python -m uvicorn`, `python -m pytest`, `python -m ruff`.

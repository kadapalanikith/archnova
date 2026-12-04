# Deployment

Status: **Local development only.** No staging or production environment exists.

## Local development

Prerequisites: Node ≥ 22, pnpm 11, Python ≥ 3.12, Docker.

```bash
pnpm install                      # JS tooling and packages
pnpm infra:up                     # Postgres :5433, Redis :6380 (Docker)

cd backend
python -m venv .venv
.venv/Scripts/activate            # Windows (Git Bash); macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements-dev.txt
cp .env.example .env              # then set ARCHNOVA_JWT_SECRET (command in the file)
python -m alembic upgrade head    # create/upgrade tables
python -m uvicorn app.main:app --reload --port 8000
# → http://localhost:8000/api/v1/health, docs at http://localhost:8000/docs
```

Stop services with `pnpm infra:down` (data persists in Docker volumes).

Website (separate terminal, from the repo root):

```bash
pnpm website:dev                  # http://localhost:3100 (calls the API at 127.0.0.1:8000)
pnpm website:build && pnpm --filter @archnova/website start   # production build on :3100
```

Website configuration (`apps/website/.env.example`): `ARCHNOVA_API_URL`
(server-only, default `http://127.0.0.1:8000/api/v1`) and
`NEXT_PUBLIC_SITE_URL` (canonical/Open Graph origin, read at build time).
Behind HTTPS, the auth cookies are marked `Secure` automatically in
production builds.

## Required configuration

| Variable | Required | Notes |
|---|---|---|
| `ARCHNOVA_ENV` | yes | `development`, `test`, `staging`, `production` |
| `ARCHNOVA_DATABASE_URL` | staging/production | `postgresql+psycopg://user:pass@host:port/db` |
| `ARCHNOVA_JWT_SECRET` | staging/production (≥ 32 chars) | in development an ephemeral key is generated, so tokens die on restart |
| `ARCHNOVA_CORS_ORIGINS` | yes | comma-separated, no wildcard |
| `ARCHNOVA_APP_BASE_URL` | yes | origin of the web front end; reset emails link to `<origin>/reset-password` (the website serves it; `http://localhost:3100` locally) |
| `ARCHNOVA_ACCESS_TOKEN_TTL_SECONDS`, `ARCHNOVA_REFRESH_TOKEN_TTL_DAYS`, `ARCHNOVA_PASSWORD_RESET_TTL_MINUTES`, `ARCHNOVA_MAX_REQUEST_BYTES` | no | defaults 900 / 30 / 30 / 5 MiB |

The app refuses to start in staging or production without a strong JWT secret
and a database URL. Run `python -m alembic upgrade head` before starting a new
release.

## Environments (planned)

| Env | Purpose | Config |
|---|---|---|
| development | local machines | `backend/.env`, docker-compose |
| staging | pre-release testing with production-like settings | platform secrets |
| production | users | platform secrets, `ARCHNOVA_ENV=production` (disables `/docs`) |

Hosting choices will be evaluated in Phase 10 (container platform for the API,
managed Postgres with point-in-time recovery, managed Redis, S3-compatible
storage, static/edge hosting for the website), with cost estimates recorded here.

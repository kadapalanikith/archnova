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
cp .env.example .env              # then edit values if needed
python -m uvicorn app.main:app --reload --port 8000
# → http://localhost:8000/api/v1/health, docs at http://localhost:8000/docs
```

Stop services with `pnpm infra:down` (data persists in Docker volumes).

## Environments (planned)

| Env | Purpose | Config |
|---|---|---|
| development | local machines | `backend/.env`, docker-compose |
| staging | pre-release testing with production-like settings | platform secrets |
| production | users | platform secrets, `ARCHNOVA_ENV=production` (disables `/docs`) |

Hosting choices will be evaluated in Phase 10 (container platform for the API,
managed Postgres with point-in-time recovery, managed Redis, S3-compatible
storage, static/edge hosting for the website), with cost estimates recorded here.

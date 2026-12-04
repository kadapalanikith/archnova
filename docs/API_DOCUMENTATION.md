# API Documentation

Base path: `/api/v1`. Interactive OpenAPI docs at `/docs` outside production.

## Implemented

### `GET /api/v1/health`
Liveness probe.
```json
{ "status": "ok", "design_schema_version": "1.0.0" }
```

## Planned (subject to change while being built)

| Phase | Endpoints |
|---|---|
| 1 | `POST /waitlist` |
| 2 | `POST /auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout`, `/auth/password-reset/request`, `/auth/password-reset/confirm`; `GET/PATCH /me` |
| 2–3 | `GET/POST /projects`, `GET/PATCH/DELETE /projects/{id}`, `POST /projects/{id}/duplicate`, `PUT /projects/{id}/site`, `PUT /projects/{id}/requirements` |
| 5 | `POST /projects/{id}/generations` (async job), `GET /generations/{job_id}` |
| 6 | `GET /projects/{id}/versions`, `GET /versions/{id}`, `POST /projects/{id}/operations` (preview / apply) |
| 7 | `POST /versions/{id}/vastu-analysis` |
| 8 | `POST /projects/{id}/assistant/messages` |
| 11 | `POST /versions/{id}/exports`, `POST /projects/{id}/shares`, `GET /shared/{token}` |

Error format (all endpoints, from Phase 2):
```json
{ "error": { "code": "validation_error", "message": "…", "details": [] } }
```

# API Documentation

Base path: `/api/v1`. The machine-readable contract is the OpenAPI schema at
`/openapi.json`, browsable at `/docs`; both are disabled in production.

## Conventions

- **JSON keys are camelCase** in requests and responses (matching the design
  schema). Unknown request fields are rejected (422).
- **IDs** are UUIDs. A malformed ID in a path gives 422.
- **Authentication:** `Authorization: Bearer <accessToken>` on every endpoint
  except `/health*` and `/auth/*` (other than `/auth/logout-all`).
- **Ownership:** anything under `/projects/{projectId}` belongs to the caller.
  Another user's project, a deleted project and a non-existent project all give
  the same **404**; the API never reveals that someone else's project exists.
- **Pagination:** `?limit=1..100` (default 20) and `?offset=0..100000`. The
  response is `{ items, total, limit, offset }`.
- **Body size:** requests above `ARCHNOVA_MAX_REQUEST_BYTES` (default 5 MiB)
  get **413**.
- **Timestamps** are ISO 8601 in UTC.

### Errors

Every error, including 404, 405, 413, 422 and 500, has this shape:

```json
{ "error": { "code": "version_conflict", "message": "Human-readable text.", "details": [] } }
```

For validation errors, `details` holds `{ "loc": [...], "message": "...", "type": "..." }`.
Submitted values are never echoed back.

| Status | `code` values |
|---|---|
| 400 | `invalid_current_password`, `invalid_reset_token`, `bad_request` |
| 401 | `unauthorized` (no token), `invalid_token`, `session_ended`, `invalid_credentials`, `invalid_refresh_token` |
| 404 | `not_found`, `site_not_set`, `requirements_not_set` |
| 405 | `method_not_allowed` |
| 409 | `email_taken`, `version_conflict` |
| 413 | `payload_too_large` |
| 422 | `validation_error`, `invalid_design` |
| 500 | `internal_error` (details are logged, never returned) |
| 503 | `database_not_configured`, `database_unavailable` |

## System

| Method | Path | Response |
|---|---|---|
| GET | `/health` | 200 `{ status: "ok", designSchemaVersion: "1.0.0" }`. Liveness; no DB access. |
| GET | `/health/ready` | 200 `{ status: "ok", database: "ok" }` or 503. Readiness. |

`/health` changed from `design_schema_version` to `designSchemaVersion` in
Phase 2, to match the camelCase convention. It had no consumers.

## Authentication — `/auth`

Tokens: the **access token** is a JWT valid for 15 minutes
(`ARCHNOVA_ACCESS_TOKEN_TTL_SECONDS`). It is bound to a server-side session,
which is checked on every request. The **refresh token** is opaque, valid for
30 days from sign-in (`ARCHNOVA_REFRESH_TOKEN_TTL_DAYS`), and **single-use**:
each refresh returns a new pair. Presenting an already-used refresh token
revokes the whole session (theft detection).

`TokenPair` = `{ tokenType: "bearer", accessToken, accessTokenExpiresAt, refreshToken, refreshTokenExpiresAt }`
`User` = `{ id, email, displayName, preferredUnits: "metric"|"imperial", emailVerified, createdAt }`

| Method | Path | Body | Success | Errors |
|---|---|---|---|---|
| POST | `/auth/register` | `{ email, password, displayName }` | 201 `{ user, tokens }` | 409 `email_taken`, 422 |
| POST | `/auth/login` | `{ email, password }` | 200 `{ user, tokens }` | 401 `invalid_credentials` |
| POST | `/auth/refresh` | `{ refreshToken }` | 200 `TokenPair` | 401 `invalid_refresh_token` |
| POST | `/auth/logout` | `{ refreshToken }` | 204 (idempotent) | — |
| POST | `/auth/logout-all` | — (authenticated) | 204, ends every session | 401 |
| POST | `/auth/password-reset/request` | `{ email }` | 202 always | 422 |
| POST | `/auth/password-reset/confirm` | `{ token, newPassword }` | 204, ends every session | 400 `invalid_reset_token` |

Rules:
- Emails are trimmed and lower-cased; uniqueness ignores case.
- Passwords are 10–128 characters, not only whitespace, and contain at least 4
  distinct characters. They are stored as Argon2id hashes.
- Login answers the same way for an unknown email and a wrong password.
- A reset link is single-use, expires after 30 minutes
  (`ARCHNOVA_PASSWORD_RESET_TTL_MINUTES`), and requesting a new one invalidates
  older ones. The request endpoint never reveals whether an account exists.

## Account — `/me`

| Method | Path | Body | Success |
|---|---|---|---|
| GET | `/me` | — | 200 `User` |
| PATCH | `/me` | `{ displayName?, preferredUnits? }` | 200 `User` |
| POST | `/me/password` | `{ currentPassword, newPassword }` | 204; other sessions are signed out, this one stays |

## Projects — `/projects`

`Project` = `{ id, name, description, status: "draft"|"active"|"archived", currentVersionId, hasSite, hasRequirements, floorCount, createdAt, updatedAt }`

| Method | Path | Body | Success |
|---|---|---|---|
| GET | `/projects?limit&offset&status&q&sort` | — | 200 `Page<Project>`. `q` (≤120 chars) matches name or description, case-insensitively, wildcards literal. `sort`: `updated` (default, most recent first), `created` (newest first), `name` (A–Z, case-insensitive) |
| POST | `/projects` | `{ name (1–120), description? (≤2000) }` | 201 `Project` |
| GET | `/projects/{id}` | — | 200 `Project` |
| PATCH | `/projects/{id}` | `{ name?, description?, status? }` | 200 `Project` |
| DELETE | `/projects/{id}` | — | 204. Soft delete: hidden from the API, data kept |
| POST | `/projects/{id}/duplicate` | `{ name? }` | 201 `Project`: copies the site, floors, requirements and current design (as version 1, `source: "duplicate"`); default name "<name> (copy)" |

### Site

| Method | Path | Body | Success |
|---|---|---|---|
| GET | `/projects/{id}/site` | — | 200 `{ site, constraints, updatedAt }`; 404 `site_not_set` |
| PUT | `/projects/{id}/site` | `{ site, constraints? }` | 200, same shape |

`site` and `constraints` are the canonical design-schema objects (`Site`,
`DesignConstraints`; see DESIGN_SCHEMA.md) and get the same validation. For
example, a clockwise boundary is rejected with 422.

### Requirements (the brief)

Added in Phase 3 (ADR-018). Project input, not part of the design document.

| Method | Path | Body | Success |
|---|---|---|---|
| GET | `/projects/{id}/requirements` | — | 200 `{ requirements, updatedAt }`; 404 `requirements_not_set` |
| PUT | `/projects/{id}/requirements` | `{ requirements }` | 200, same shape. Replaces the brief; omitted fields take their defaults |

`BuildingRequirements` (counts are for the whole building):

| Field | Type | Default | Rule |
|---|---|---|---|
| `bedrooms`, `bathrooms` | int | 2, 2 | 0–20 |
| `attachedBathrooms` | int | 1 | ≤ bathrooms and ≤ bedrooms |
| `kitchen` | `{ count 0–3, style: closed\|semi_open\|open }` | 1, closed | |
| `livingRooms` | int | 1 | 0–5 |
| `dining` | `separate\|with_living\|with_kitchen\|none` | separate | |
| `parking` | `{ cars 0–10, twoWheelers 0–20, covered }` | 1, 0, true | |
| `balconies` | int | 0 | 0–20 |
| `staircase` | `internal\|external\|none` | internal | |
| `additionalRooms` | `[{ type, count 1–10 }]`, ≤ 8 | [] | `type` ∈ guest_bedroom, children_bedroom, pooja, study, utility, store, foyer, toilet; each once |
| `customRooms` | `[{ name 1–80, count 1–10, approxAreaSqm? (0, 500] }]`, ≤ 20 | [] | name not blank |
| `notes` | string | "" | ≤ 4000 chars |

Stored and returned in canonical form (every field present). Saving touches
the project's `updatedAt`.

### Floors

The floor programme: the floors the user intends to build. Saved designs carry
their own floors and are not forced to match this list (see KNOWN_LIMITATIONS).

| Method | Path | Body | Success |
|---|---|---|---|
| GET | `/projects/{id}/floors` | — | 200 `{ floors: [{ id, level, name, heightMm }] }` sorted by level |
| PUT | `/projects/{id}/floors` | `{ floors: [{ level, name, heightMm }] }` | 200. Replaces the whole list atomically |

Floors must include level 0, have unique and consecutive levels from −3 to 10,
and heights between 0 (exclusive) and 10 000 mm.

### Design versions

Versions are **immutable**. A save always creates a new version, and nothing
updates or deletes one: the API has no such endpoint (405) and a database
trigger rejects UPDATEs.

`VersionSummary` = `{ id, versionNumber, parentVersionId, restoredFromVersionId, schemaVersion, source, message, createdBy, createdAt, isCurrent }`
`source` is one of `manual | generator | assistant | import` (client-settable)
or `restore | duplicate` (server-only).

| Method | Path | Body | Success | Errors |
|---|---|---|---|---|
| GET | `/projects/{id}/versions?limit&offset` | — | 200 `Page<VersionSummary>`, newest first | |
| POST | `/projects/{id}/versions` | `{ baseVersionId, document, message?, source? }` | 201 `VersionSummary`; becomes current | 409 `version_conflict`, 422 `invalid_design` |
| GET | `/projects/{id}/versions/{versionId}` | — | 200 `VersionSummary` + `document` | 404 |
| POST | `/projects/{id}/versions/{versionId}/restore` | `{ baseVersionId, message? }` | 201: a **new** version whose document is a copy of `versionId` | 409, 404 |

**Optimistic concurrency.** `baseVersionId` must equal the project's current
version, or `null` for the first save. Otherwise the server answers **409**
`version_conflict` with `details: [{ currentVersionId }]` and saves nothing, so
two editors can never silently overwrite each other.

**Validation.** Every saved document goes through the canonical schema
(`load_document`: upgrade to the current schema version, then full validation).
The stored form is the canonical serialisation, with defaults filled in. Reads
return the document upgraded to the current schema version; `schemaVersion` in
the summary records the version it was saved with.

## Contact — `/contact`

| Method | Path | Body | Response |
|---|---|---|---|
| POST | `/contact` | `{name, email, topic?, message, website?}` | 202 `{received: true}` |

`name` 1–80 characters (not blank), `email` valid, `topic` one of `general`
(default), `early_access`, `professional`, `privacy`, `support`, `message`
10–5000 characters. `website` is a honeypot: when it is non-empty the response
is the same 202 but nothing is stored. No authentication; no rate limiting yet.

## Planned

| Phase | Endpoints |
|---|---|
| 3 | `PUT /projects/{id}/requirements` |
| 5 | `POST /projects/{id}/generations` (async job), `GET /generations/{jobId}` |
| 6 | `POST /projects/{id}/operations` (preview / apply) |
| 7 | `POST /projects/{id}/versions/{versionId}/vastu-analysis` |
| 8 | `POST /projects/{id}/assistant/messages` |
| 11 | exports, shares, `GET /shared/{token}` |

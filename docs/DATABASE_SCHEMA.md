# Database Schema

Status: **Not started (design draft).** Tables are created in Phase 2 with
Alembic migrations. This draft will be revised as each table is built.

Conventions: UUID primary keys (`uuid` generated in app), `created_at` /
`updated_at` `timestamptz`, soft delete via `deleted_at` where users can
restore, snake_case names, every foreign key indexed.

## Entities

| Table | Key columns | Notes |
|---|---|---|
| `users` | id, email (unique, citext), password_hash, email_verified_at, status | Argon2id hashes only. |
| `user_profiles` | user_id (PK/FK), display_name, locale, preferred_units | 1:1 with users. |
| `auth_sessions` | id, user_id, refresh_token_hash, expires_at, revoked_at, user_agent, ip | Rotating refresh tokens; reuse detection. |
| `password_reset_tokens` | id, user_id, token_hash, expires_at, used_at | Single use, short expiry. |
| `projects` | id, owner_id, name, status (draft/active/archived), current_version_id | Index (owner_id, updated_at). |
| `project_shares` | id, project_id, token_hash, permission (view), expires_at, revoked_at | Shareable links. |
| `sites` | project_id (1:1), boundary (jsonb polygon), north_angle_deg, road/setback data, units | Inputs before a design exists. |
| `requirements` | project_id (1:1), structured requirement fields (jsonb, schema-validated), budget_range, style | Programme for generation. |
| `design_versions` | id, project_id, parent_version_id, schema_version, document (jsonb), source (manual/generator/assistant), created_by | Immutable. See ADR-004. |
| `design_operations` | id, project_id, base_version_id, result_version_id, op_type, payload (jsonb), origin (editor/assistant), status (previewed/applied/rejected) | Undo/redo and audit. |
| `generation_jobs` | id, project_id, status, params (jsonb), error, started_at, finished_at | Async generation. |
| `vastu_rule_sets` / `vastu_rules` | id, version, rule key, category, condition, recommendation, source_ref | Configurable, versioned, sourced (VASTU_ENGINE.md). |
| `vastu_analyses` | id, design_version_id, rule_set_version, results (jsonb), score_summary | Recomputable from version + rule set. |
| `ai_conversations` / `ai_messages` | id, project_id, role, content, tool_calls (jsonb), operation_id | Links chat turns to operations. |
| `generated_assets` | id, project_id, design_version_id, kind (pdf/png/screenshot), storage_key, size | Files in object storage. |
| `subscriptions` | id, user_id, plan, status, period_end, provider_ref | Phase 10+. |
| `usage_records` | id, user_id, kind (generation/llm_tokens/export), quantity, occurred_at | Quotas and billing. |
| `waitlist_entries` | id, email, source, created_at | Marketing site (Phase 1). |

## Why floors/rooms/walls are not separate tables

They live inside `design_versions.document`, which is validated against the
versioned design schema on every write. See ARCHITECTURE.md ADR-004 for the
reasoning and for when read-only projection tables would be added.

## Backups

Production: managed Postgres point-in-time recovery plus daily logical dumps
kept off-site; restore tested before launch (Phase 10). Nothing is set up yet.

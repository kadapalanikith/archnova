# packages/shared-types

API request/response types shared by the app (and available to the website),
**generated** from the backend's OpenAPI document. Do not edit the generated
files.

| File | Made by |
|---|---|
| `openapi/openapi.json` | `python scripts/generate_openapi.py` (repo root, backend venv) |
| `src/api.generated.ts` | `scripts/generate-types.mjs` (openapi-typescript) |
| `src/index.ts` | hand-written, readable aliases (`Project`, `SiteIn`, …) |

Regenerate after changing an API schema: `pnpm api:generate`.
`pnpm api:check` fails when either generated file is stale.

The design document itself is typed by `@archnova/design-schema`; the API
`document` fields are re-typed to that package's `DesignDocument` here.

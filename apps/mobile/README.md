# apps/mobile — the ArchNova app

Expo (SDK 58, React Native 0.88, Expo Router) for iOS, Android and the web.
Built in Phase 3: authentication, dashboard, projects, plot and floors,
requirements, the design workspace foundation and version history.
Tested on the web (Chrome); not yet run on iOS or Android devices.

```bash
pnpm app:web          # from the repo root: dev server on http://localhost:8181 (API on :8000)
pnpm app:start        # dev server + QR code for Expo Go on a phone
pnpm app:check        # ESLint, tsc (app + e2e), Jest
pnpm app:e2e          # Playwright against the exported web build and a throwaway API
```

Configuration: copy `.env.example` to `.env.local`. Only `EXPO_PUBLIC_*`
values, which are public, are read.

## Structure

| Path | Contents |
|---|---|
| `src/app` | routes (Expo Router). `(app)/` is the signed-in area, guarded in `_layout.tsx` with `Stack.Protected`; `sign-in`, `sign-up`, `forgot-password` are for signed-out users |
| `src/app/(app)/projects/[id]` | a project: overview, plot, requirements, workspace, history, settings (loaded once in `_layout.tsx`) |
| `src/lib/api` | `ApiClient` (tokens, single-flight refresh, session end), typed endpoints, error messages |
| `src/lib/auth` | session provider, platform token stores (`token-store.ts` native, `.web.ts` web), input checks |
| `src/lib/project` | plot form ↔ canonical `Site`, orientation, floors, requirements, version snapshots, workspace tools |
| `src/components` | UI kit (fields, choices, steppers, dialogs, states) and the plot preview |
| `e2e` | Playwright specs; `scripts/serve-web.mjs` serves the export with production headers |

Types come from `@archnova/shared-types` (generated from the API's OpenAPI)
and `@archnova/design-schema`. Decisions: ADR-017 to ADR-020 in
`docs/ARCHITECTURE.md`.

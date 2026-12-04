# apps/website — ArchNova marketing website

Next.js 16 (App Router, Turbopack), React 19, TypeScript (strict), Tailwind CSS 4
and Motion. Runs on port 3100.

```bash
pnpm install                                   # from the repo root
pnpm --filter @archnova/website dev            # http://localhost:3100
pnpm --filter @archnova/website lint           # ESLint (next/core-web-vitals + typescript)
pnpm --filter @archnova/website typecheck      # tsc --noEmit
pnpm --filter @archnova/website test           # Vitest: geometry, projection, zones, sample, checks
pnpm --filter @archnova/website build          # production build
pnpm --filter @archnova/website e2e            # Playwright (needs the build, Postgres and the backend venv)
```

Sign-up, sign-in and the contact form need the API: start it as described in
the root README (port 8000). Configuration: see `.env.example`.

## Pages

`/` · `/features` · `/how-it-works` · `/ai-floor-plan-generation` ·
`/2d-3d-design` · `/vastu` · `/pricing` · `/about` · `/contact` · `/faq` ·
`/privacy` · `/terms` · `/signup` · `/login` · `/forgot-password` ·
`/reset-password` · `/account`, plus `sitemap.xml`, `robots.txt`, `icon.svg`,
an Open Graph image and a 404 page.

## How it is built

- **Drawings are data, not pictures.** Every plan, 3D view and zone diagram is
  rendered in the browser from one canonical design document
  (`src/content/sample-design.ts`, schema 1.0.0, validated in tests against
  `@archnova/design-schema`):
  - `src/lib/plan/geometry.ts` — wall pieces, openings, areas, setbacks
  - `src/lib/plan/projection.ts` — a small SVG 3D renderer (extrusion,
    openings, back-face culling, painter's sort)
  - `src/lib/plan/zones.ts` — true-north 3×3 direction grid (geometry only)
  - `src/lib/plan/checks.ts` — demonstration checks (overlap, setbacks,
    openings, access, daylight). Not the production geometry engine.
- **Honest content.** `src/content/capabilities.ts` is the single source of
  each feature's status (available / in development / planned). Demonstrations
  carry a "Demo" notice, and the sample is labelled as hand-drawn and
  unreviewed. There are no testimonials, customer numbers or invented prices.
- **Auth through a backend-for-frontend.** Route handlers in `src/app/api/`
  call the API server-side (`src/lib/server/backend.ts`) and keep tokens in
  HTTP-only cookies: `archnova_access` (path `/`) and `archnova_refresh`
  (path `/api/auth`, SameSite strict). State-changing routes require a
  same-origin `Origin` header. `/api/auth/session` renews an expired access
  token with the rotating refresh token.
- **Design system.** Tokens in `src/app/globals.css` (`@theme`), shared
  components in `src/components/ui`, sections in `src/components/sections`.
  Motion respects `prefers-reduced-motion`.

`scripts/shoot-all.mjs` takes full-page screenshots with the installed Chrome.

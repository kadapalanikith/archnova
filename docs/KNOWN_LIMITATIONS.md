# Known Limitations

Current as of Phase 3 (2026-12-05).

## Product

- The app (Phase 3) manages projects, plots, floors, requirements and design
  versions, but there is **no floor-plan generation, geometry validation, 2D
  editor, Vastu analysis, AI assistant or 3D yet**. The workspace says so for
  each tool. Saved versions contain the plot and floors only (ADR-019).
- The website and the app keep separate sessions (different origins and token
  handling, ADR-014/017): signing in on one does not sign you in on the other,
  and the website has no link into the app yet.
- ArchNova designs are not a substitute for a licensed architect or structural
  engineer, and they are not checked against any specific jurisdiction's
  building code. This will stay true until rules are sourced per jurisdiction
  and validated by professionals.

## Accounts and security (Phase 2)

- **No email delivery.** Password-reset emails are written to the log in
  development and dropped, with a warning, in staging and production. Password
  reset therefore does not work outside development until a provider is added.
- **No email verification.** `emailVerified` is always `false`; nothing
  depends on it yet.
- **No rate limiting.** Login, registration and password-reset requests are
  not throttled, so brute force is limited only by Argon2 cost. Planned with
  Redis before any public deployment (Phase 10).
- **Registration reveals whether an email is taken** (409 `email_taken`).
  Login and password reset do not.
- Concurrent refreshes with the same refresh token (for example two browser
  tabs) are treated as replay and end the session; clients must serialise
  refreshes.
- Refresh tokens expire 30 days after sign-in, however active the session is.
- No account deletion endpoint, no admin role, no audit log.
- If `ARCHNOVA_JWT_SECRET` is unset in development, an ephemeral key is
  generated and every token stops working when the server restarts.

## App (Phase 3)

- **Web token storage:** on the web the refresh token is in `sessionStorage`
  (ADR-017), readable by any script that runs on the page. A strict CSP is the
  mitigation and must be sent by whatever hosts the web build; the plan is to
  move the web build behind an HTTP-only-cookie BFF before a public launch.
  Closing the tab signs you out on the web.
- **Two tabs:** each web tab has its own session (sessionStorage). A tab
  *duplicated* by the browser copies the refresh token; the first tab to
  refresh wins and the API ends the session for both as a suspected replay.
- **Tested on the web only.** iOS and Android use the same code and
  `expo-secure-store`, but have not been run on a device or simulator, and no
  native builds (EAS) or store configuration exist.
- **Plot checks are input checks**, not geometry: shapes must be simple
  polygons with area, and rectangle setbacks must leave room. The buildable
  area, setbacks on other shapes, coverage and floor-area limits are recorded
  but not checked (Phase 4). Setbacks are never drawn.
- **Local limits are whatever the user types.** ArchNova does not know any
  authority's rules.
- **Custom plots are entered as coordinates**; there is no drawing tool or
  import from a survey file.
- **Units:** metres or decimal feet; no feet-and-inches entry. Custom room
  areas are in m² only.
- **Floor names** are generated ("First floor"); they cannot be renamed in
  the app (the API allows it).
- **Unsaved changes** on the plot and requirements forms are lost without a
  warning when you leave the page.
- **No offline support**, no push notifications, no in-app password reset
  confirmation (the emailed link opens the website's reset page).
- **Soft-deleted projects** cannot be restored in the app (as in the API).
- Project search is a substring match without an index (fine per user, not
  at large scale).
- The project-card accessible name is its whole text, which is verbose for
  screen readers.

## Marketing website (Phase 1)

- **Demonstrations are scripted or computed on a hand-drawn sample**, not
  produced by ArchNova's generator (which does not exist yet). The assistant
  demo has four fixed requests; its checks, the generation-step checks and the
  Vastu zone mapping are computed in the browser by simple code for
  axis-aligned rectangles (`src/lib/plan/checks.ts`), not the Phase 4 engine.
- **Legal pages are drafts** pending legal review; the operating entity is not
  named. Both pages say so.
- **No analytics, no error monitoring** on the website.
- **No rate limiting** on the website's auth and contact routes (as for the
  API). The contact form relies on a honeypot only; no CAPTCHA.
- **Contact messages are only stored**: no notification email and no admin
  view. They must be read in the database.
- **The API sees the website server's IP**, not the visitor's, for sessions
  created through the website (ADR-014).
- **Self-service account deletion, profile editing and password change** are
  not in the website yet (the API supports profile and password changes).
- **Password reset needs an email provider** outside development (see below);
  locally the reset link is written to the API log.
- `NEXT_PUBLIC_SITE_URL` is read at build time; a build made for one origin
  produces canonical URLs for that origin.
- The header does not reflect sign-in state (it always offers "Sign in" and
  "Create account"); `/account` does.
- Browser support is checked in Chrome only (Playwright uses the installed
  Chrome). Safari and Firefox have not been tested.

## Projects and designs

- **Soft-deleted projects cannot be restored through the API** and are never
  purged. A retention policy is needed.
- **Floor programme and saved designs are independent.** The `floors` list is
  the user's intent; a saved design may have different floors, and nothing
  reconciles them yet (generation in Phase 5 will read the programme).
- **The project site and the design's site are independent.** Saving a design
  does not check that its `site` matches the project's site.
- Version history has no size cap and no pruning. Each version stores a
  complete document (no diffs).
- Design validation is structural only. Overlaps, setbacks and other geometry
  checks arrive with the geometry engine (Phase 4).
- The request body limit (5 MiB by default) applies to every endpoint, and the
  middleware buffers bodies up to that size. Large file uploads will need their
  own route.

## Design schema

- Walls are straight segments; curved walls are not represented.
- Floors are flat with a single height; split levels and mezzanines are not
  represented.
- Roofs are described by type and pitch only; there is no explicit roof geometry.
- The JSON Schema validates shape only. Full validation needs the backend.

## Engineering

- Backend type checking uses Pyright instead of mypy (ADR-008).
- CI has never run: the repository has not been pushed. The workflow includes
  a Postgres service but is untested, and does not yet run the website or app
  checks.
- Logging is plain text; no structured logs, request IDs or monitoring.
- This machine's Windows Application Control may block native Python modules;
  see TECH_STACK.md.
- The website still uses its own hand-written API types; only the app uses
  the generated `@archnova/shared-types`.
- Expo SDK 58 ships TypeScript 6 for the app while the rest of the repo uses
  5.9.
- On this machine, Expo's default port 8081 is used by another project, so the
  app's dev server runs on 8181.

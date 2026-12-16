# Known Limitations

Current as of Phase 4 (2026-12-08).

## Product

- The app (Phase 3) manages projects, plots, floors, requirements and design
  versions, but there is **no floor-plan generation, 2D editor, Vastu
  analysis, AI assistant or 3D yet**. The workspace says so for each tool.
  Saved versions contain the plot and floors only (ADR-019).
- The geometry engine (Phase 4) is available through the API only; **the app
  does not show its results yet** (Phase 6 editor).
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
  but not checked in the app; the API computes them
  (`GET /projects/{id}/site/analysis`) but the app does not call it yet.
  Setbacks are never drawn.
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
- Saving a version validates structure only, by design: geometry problems are
  reported by the analysis endpoints, not refused, so imperfect designs can be
  saved and repaired.
- The request body limit (5 MiB by default) applies to every endpoint, and the
  middleware buffers bodies up to that size. Large file uploads will need their
  own route.

## Geometry engine (Phase 4)

- **Not regulatory, architectural or structural approval.** ArchNova knows no
  jurisdiction's rules and ships no minimum room sizes; it compares only the
  setbacks, limits and minimums the user enters (category `regulation` when the
  user says a value comes from a regulation, but the value is not verified).
  `packages/architectural-rules` is empty.
- **Structural checks are continuity observations only**: floor area with no
  floor beneath (overhangs) and load-bearing walls with no wall beneath. No
  loads, spans, beams, columns or foundations.
- **Setback semantics are ArchNova's**: every buildable point is at least each
  edge's setback from that edge *segment*, so reflex corners and obtuse corners
  with unequal setbacks give rounded corners. Some authorities measure
  differently (e.g. from a road line, or with projections allowed).
  Balconies, gardens and parking in setbacks are flagged as warning/info, not
  checked against local projection rules.
- **Stair fit is exact only for straight stairs**; L-shaped, U-shaped and
  spiral fits are approximations reported as warnings. Headroom, landings and
  handrails are not checked.
- **What a wall separates is sampled** at 25 %, 50 % and 75 % of its length,
  20 mm beyond each face; a room touching only a short stretch between those
  points is not seen as being on that side. An opening connects the rooms at
  its midpoint.
- **Junctions need ends within 0.5 mm**; a wall stopping 1 mm short of another
  is a free end. Walls are straight; rooms cannot have holes (courtyards must
  be drawn as separate rooms).
- **Not checked**: door swing clearance, corridor widths, furniture clearances,
  ventilation and daylight ratios, plumbing stacks aligned between floors,
  roof geometry (sloped-roof ridges are not in the height).
- **The brief comparison counts rooms only** (bedrooms, bathrooms, kitchens,
  …), not custom rooms or requested areas.
- **Options are per request.** Restriction zones and room minimums are not
  stored with the project or design; `GET /projects/{id}/site/analysis`
  takes no options.
- **Input budget, not a time limit**: designs over 2,000 elements or 5,000
  polygon corners are refused (`design_too_large`), an operations request
  carries at most 20 operations, and one `applyChanges` at most 2,000 changes
  (ADR-025). Work still runs in the request
  thread: ~30–200 ms to analyse representative houses, but up to ~7 s for 20
  wall-syncing operations on a design at the element budget (each operation
  rebuilds the floor's geometry context; not optimised), and ~2 s for a site
  analysis at the schema's limits (512-corner plot, 50 × 512-corner
  restriction zones), which the design budget does not cover. **Concurrent
  CPU-heavy requests are not protected** by rate limiting or deployment-level
  resource controls, so one account can still load the server.
- **Operations are stateless**: `/geometry/operations` returns the result and
  its inverse; saving it is a separate versions call. There is no
  server-side operation log yet (Phase 6).
- Arbitrary sub-micrometre coordinates (e.g. 1e-247 mm) can make Shapely's
  inscribed-circle routine emit NumPy overflow warnings; results stay finite
  and are below the reported precision. Inputs are not snapped to a grid.
- **Hypothesis is pinned below 6.156** because later releases ship a compiled
  extension that this machine's Application Control blocks (ADR-026).

## Floor-plan generation (Phase 5, in progress)

- **Layouts are generated for one ground floor only (M3 Stage 4), and only from
  Python.** There is no API endpoint or screen for the generator or the scoring.
- **Refused as `unsupported`**: more than one floor, balconies, a brief without a
  living room, more than 23 rooms, and plots with no rectangular buildable part.
- **Rooms are rectangles** in bands. Interlocking plans, L-shaped rooms and houses
  around a courtyard are never tried. The gate accepts a courtyard, but the search
  never makes one.
- **The gate's values are ArchNova heuristics**, not building-code rules, and no
  architect has confirmed them (window area, open ground, room proportions).
- **Large briefs can stop at a work limit** (`max_search_steps`) with fewer layouts
  than asked for. With four or more bedrooms this is common. The result says so.
- **Plans can have weak points the score only marks down or does not see**: a common
  bathroom behind another may have no window, some bedrooms are long and narrow
  (up to 2.5 to 1), and doors may swing into each other. The main entrance is on the
  front, left or right, never the rear.
- **Corridor width** ignores end niches up to 150 mm deep, such as the step where a
  wall gets thicker. A pinch on the way counts however short it is, and so does a
  deeper narrow end.
- **Area limits** use the outline of the house, including steps in it, so a limit
  can leave a little area unused.
- **Sizing may miss a layout** whose workable depth lies in a range narrower than an
  eighth of it. It never accepts one that does not fit.
- **Some offered layouts still look related.** Two plans can share their front and
  circulation and differ in where a bathroom or bedroom lies, if the house also has
  another width. The proposed distance in ADR-030 would leave most of these out.
- **Houses on narrow plots differ only in the order of rooms** along one side corridor:
  the search has no other pattern that fits.
- **The distance knows room types, not which bedroom owns which bathroom.** Plans that
  differ only in that count as the same.
- The 0.25 and 0.12 limits were calibrated on 20 briefs and judged by eye by the
  developer, not by architects or users.
- **Areas and lengths are compared with a tolerance** of 1 mm and 0.01 m².
- **Scoring needs programme room ids.** A candidate's rooms must use the
  programme's ids (`bedroom-2`, …); a room with another id counts as missing.
  The M3 generator uses them.
- **Working envelopes exist only for rectangular buildable areas**, at any
  rotation. Tapered, L-shaped and other areas, and areas with a hole, have none
  until M3 Stage 7.
- **Realising an arrangement** (M3 Stage 2) covers one floor of rectangular rooms.
  Balconies and terraces are refused until parapets exist (Stage 6). Parking and
  gardens are open towards the outside, with no columns or roof edge. Door swings
  are not checked against each other or against furniture.
  `maxRoomCorners` is not enforced yet.
- **Functional minimum sizes are ArchNova heuristics**, not building-code
  requirements, and no architect has confirmed them. Kitchen, pooja and custom
  room are the least certain. Meeting them is not compliance with anything.
- **Combined rooms have no size preference of their own.** A size for `living` or
  `kitchen` also applies to the room that holds the dining area. With two living
  rooms, the one with dining and the one without cannot be given different sizes.
- **A minimum width from the user says nothing about depth.** A 5,000 x 1,000 mm
  strip meets a 5,000 mm minimum in M2. Give a minimum area as well to rule that
  out. The generator's own size check also needs the functional rectangle to fit.
- **Irregular rooms** are measured along the directions of their own sides only, so
  a rectangle that fits at another angle is missed. Widths of rooms with sloping
  sides or more than 16 corners are found by a search, to 1 mm; with hundreds of
  corners that takes over a second per room.
- A vehicle bay's width is still the shorter side of the parking room's bounding
  box in M2. The generator's check looks for real bays.
- A courtyard or light shaft is simply a space with no room in it; nothing yet
  checks that it is large enough or drained.
- **Non-slicing layouts will not be supported** (ADR-030), so a failed search is
  never proof that no layout exists.
- **A Phase 4 error about the site itself** (for example, setbacks that meet across
  part of the plot) is a hard violation in M2 for every candidate, even when
  another part is buildable. The generator therefore refuses such a plot
  (`layout.site_error`) and names what to correct.
- **"Near" means at most one room between**, walking through doors, passages
  or open sides, on the same floor. Rooms on different floors are never
  adjacent, connected or near. A room that shares only a wall (no opening)
  is adjacent, but near only if a walking route through at most one room
  joins them.
- **Parking road access is a distance approximation:** the parking room must
  lie within the road setback plus 1 m of a road-facing plot edge. Driveways,
  gates and turning space are not modelled.
- **Vastu scoring is deferred to M6.** Vastu preferences are normalised (M1)
  but not scored.
- **Step-free entrance is not evaluated** (ramps and thresholds are not
  modelled); it is shown as `evaluated: false` and never affects ranking.
- A **mandatory target area** is met only within ±0.01 m² of the target.
  This is strict on purpose, since the user chose it; a minimum or maximum is
  usually what is meant.
- Infeasible candidates are ordered by their number of hard violations, and
  one design fault can raise several Phase 4 errors.
- Ranking 10 large candidates takes seconds, almost all of it in the Phase 4
  geometry analysis (see the M2 benchmark in `DEVELOPMENT_PROGRESS.md`).
- **No AI provider.** By decision (ADR-028) there is only a provider
  interface (still to come) and a scripted fake. The brief's free-text notes
  are kept but not interpreted (`notes.not_interpreted`).
- Preferences address room *types*, not individual rooms ("bedrooms ≥ 11 m²",
  not "bedroom 2 ≥ 11 m²").
- Area capacity is a net estimate: footprint × floors at or above ground. It
  includes no walls or circulation, and basements are not counted.
  `area.tight` uses ArchNova planning defaults, so it is only a warning.
- ArchNova planning sizes and the parking bay (2.7 × 5.4 m) are starting
  values, not regulations.
- **Vastu**: only the user's own direction preferences; no traditional rules
  ship (ADR-028). This is not a safety or regulatory standard.
- The normalised programme and preferences are not stored yet (planned with
  generation jobs, M5).

## Design schema

- Walls are straight segments; curved walls are not represented.
- Floors are flat with a single height; split levels and mezzanines are not
  represented.
- Roofs are described by type and pitch only; there is no explicit roof geometry.
- The JSON Schema validates shape only. Full validation needs the backend.

## Engineering

- Backend type checking uses Pyright instead of mypy (ADR-008).
- CI runs on every push to `main`. Its first run (2026-12-15) passed both jobs:
  `backend` (Ruff and all tests, with Postgres) and `schema-and-types` (Pyright
  and the design schema). It does not run the website or app checks, or
  `api:check`; those are run by hand.
- Logging is plain text; no structured logs, request IDs or monitoring.
- This machine's Windows Application Control may block native Python modules;
  see TECH_STACK.md.
- The website still uses its own hand-written API types; only the app uses
  the generated `@archnova/shared-types`.
- Expo SDK 58 ships TypeScript 6 for the app while the rest of the repo uses
  5.9.
- On this machine, Expo's default port 8081 is used by another project, so the
  app's dev server runs on 8181.

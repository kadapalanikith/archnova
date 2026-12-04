# Known Limitations

Current as of Phase 0 (2026-12-04).

## Product

- No user-facing features yet: no website, app, authentication, generation,
  editor, Vastu, assistant or 3D. Only the design schema and a health endpoint exist.
- ArchNova designs are not a substitute for a licensed architect or structural
  engineer, and they are not checked against any specific jurisdiction's
  building code. This will stay true until rules are sourced per jurisdiction
  and validated by professionals.

## Design schema

- Walls are straight segments; curved walls are not represented.
- Floors are flat with a single height; split levels and mezzanines are not
  represented.
- Roofs are described by type and pitch only; there is no explicit roof geometry.
- Overlaps, containment and other geometric checks are not implemented yet
  (Phase 4). The schema accepts geometrically inconsistent designs by design.
- The JSON Schema validates shape only. Full validation needs the backend.

## Engineering

- Backend type checking uses Pyright instead of mypy (ADR-008).
- No CI runs remotely yet. The workflow file exists but the repository has not
  been pushed.
- Logging is plain text; structured logs, monitoring and rate limiting are not
  implemented.

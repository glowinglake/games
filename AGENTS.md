## Active Development Target
- All new feature work belongs in `web/` (TypeScript + React + Canvas 2D).
- `python/` is kept as a legacy archive; avoid modifying it unless explicitly requested.

## Verification
Before committing changes to `web/`:
- Run `pnpm typecheck` inside `web/`.
- Run `pnpm test` inside `web/`.
- Run `pnpm build` inside `web/` when changing UI, assets, or bundling config.
- Run focused tests after each major implementation step.
- Do not commit with failing tests unless the user explicitly approves and the failure is documented.

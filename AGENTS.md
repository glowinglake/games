# Agent Guidelines

This repository is a multi-game development workspace. Each game lives in its own top-level subfolder with independent tooling, tests, and conventions.

## Projects

### `ccz/` — Legend of Cao Cao (SRPG)
- All new feature work belongs in `ccz/web/` (TypeScript + React + Canvas 2D).
- `ccz/python/` is kept as a legacy archive; avoid modifying it unless explicitly requested.
- Verification before committing changes to `ccz/web/`:
  - Run `pnpm typecheck` inside `ccz/web/`.
  - Run `pnpm test` inside `ccz/web/`.
  - Run `pnpm build` inside `ccz/web/` when changing UI, assets, or bundling config.
  - Run focused tests after each major implementation step.

### `changban-musou/` — Banners of Han (Godot 4.8 3D Musou)
- Main Godot 4.8 project lives in `changban-musou/game/`, with checkers and UI tests in `changban-musou/tools/`.
- Do not commit generated Godot import caches (`changban-musou/game/.godot/`) or downloaded binaries (`changban-musou/player/`).
- Verification before committing changes to `changban-musou/`:
  - Run `python3 tools/check/gdcheck.py game` inside `changban-musou/`.
  - Run `python3 tools/check/shadercheck.py game` inside `changban-musou/`.
  - Run `python3 tools/ui/run_tests.py` inside `changban-musou/`.
  - When Godot 4.8 is available, run headless tests (`--headless --path game --script res://tests/load_all.gd`).

### `mir2-web/` — Legend of Mir 2 v1.76 (Browser MMORPG)
- TypeScript workspace under `mir2-web/packages/` (`client`, `server`, `shared`, `assets`) with bundled assets and `data/mir2.sqlite`.
- Read `mir2-web/docs/HANDOVER.md` before major feature work.
- Verification before committing changes to `mir2-web/`:
  - Run `npm run typecheck`, `npm test`, `npm run build`, `npm run data:check`, and `npm run scripts:check` inside `mir2-web/`.
  - Run `npm run assets:check` and `npm run assets:scan-map` when touching assets or maps.
  - Run `npm run e2e` for end-to-end Playwright verification when changing gameplay or UI flows.

### `war3/` — Emberfall (烬落)
- Self-contained TypeScript, Three.js and Vite browser RTS. Keep deterministic simulation and navigation separate from browser rendering, audio and input.
- Run `npm run typecheck`, `npm test`, and `npm run build` inside `war3/`.
- For gameplay and UI changes, run `npm run e2e` with Chrome installed and the Vite server running on port 5173.

## General Rules
- Do not commit with failing tests unless the user explicitly approves and the failure is documented.
- Keep new games self-contained in their own top-level folder and register them in the root `README.md` and `AGENTS.md`.

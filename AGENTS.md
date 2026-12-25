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

## General Rules
- Do not commit with failing tests unless the user explicitly approves and the failure is documented.
- Keep new games self-contained in their own top-level folder and register them in the root `README.md` and `AGENTS.md`.

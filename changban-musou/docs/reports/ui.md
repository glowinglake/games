# ui report (2026-12-23)

## What exists
| Area | Files | Notes |
|---|---|---|
| Kit | `scripts/ui/ui_{style,screen,item,nav,text,sound,backdrop,portrait}.gd` | 1920x1080 stage, centered; all text through `UiStyle.text/para` (shrink, then "…", never overflow); focus, mouse, pad, modal dialogs in `UiScreen` |
| Screens (12) | `scripts/ui/screens/*_screen.gd` | title, menu, map (campaign and free), hero (select and gallery, picture or 3D view), weapon (select and armory), briefing, loading, results, settings (5 tabs, key rebinding), pause, credits, error. Protocol table: `docs/UI_KIT.md` |
| Map art | `scripts/ui/china_map.gd` | drawn in code: coast, rivers, mountains, wall, provinces, compass |
| HUD | `scripts/ui/hud.gd` + `hud_*.gd` | old HUD look kept; minimap, objectives, officer and boss bars, lock-on, dialogue, banners, toasts, capture bar, morale, threat arrows, damage arcs, status icons, tutorial, controls panel. Contract: `docs/UI_CONTRACT.md` section 4 |
| App | `scripts/app/app.gd`, `flow.gd`, `profile.gd`, `app_log.gd`, `main.tscn` | fades, staged loading (uses `Battle.prepare_step`), watchdog and ErrorScreen, pause overlay, results, leak check after each battle |
| Tools | `tools/ui/` (gdlite translator, PNG renderer, fixtures, tests), `tools/ui/gdsim/ui_smoke.gd` | `README.md` there |

## Verified (by tool)
- gdcheck: 0 errors, 0 warnings in `scripts/ui` and `scripts/app` (whole project: 0 errors).
- `python3 tools/ui/run_tests.py`: 317 checks green (Profile save, recovery, unlock rules, XP; Flow; App with stub screens and stub Battle; every screen: reachability by arrows, activation targets, locked items, modals; HUD queues, minimap math, tutorial).
- `python3 tools/check/gdsim.py tools/ui/gdsim/ui_smoke.gd --project next/game`: 75 checks green. It runs the REAL scripts: Profile round trip and corrupted file, Flow, all 12 screens (open, build, draw through `NOTIFICATION_DRAW`, focus walk at 3 window shapes, every item activated), App through title -> menu -> map -> hero -> weapon -> briefing.
- `gdsim --typecheck-all` and `--load-all`: all scripts pass.
- Previews LOOKED AT: 131 screen images and 14 HUD images (`tools/ui/scenarios/*.json`, run with `tools/ui/preview.py` and `tools/ui/hud_preview.py`) at 1920x1080, 2580x1080, 1920x1440, 1280x720. No item leaves the stage, no text leaves the window. Text that is shrunk or cut appears only for deliberate worst-case data.

## Not verified (needs the real engine)
- Nothing was started in Godot (instruction of the lead). Run `tools/godot.sh next/game --headless --import`, then `--script res://tests/load_all.gd`, then `tests/tour.gd` WITHOUT `--skip-ui`.
- Real rendering of fonts (system fonts: Baskerville, Optima, Songti/Kaiti), `SystemFont` metrics against the preview (PIL), the `fx_hurt` shader, `SubViewport` 3D hero view (`HeroView3D`, off by default, toggle R), `Image.load_from_file` portrait path when no `.import` exists, window mode changes, `Engine.max_fps`, `AudioBus.apply_settings`, mouse capture on pause/resume, Logger capture of errors while loading.

## Decisions applied
- Starters `zhao_yun zhang_fei cao_cao zhang_liao sun_ce sun_shangxiang`; campaign rewards unlock the named heroes; a hero that is already open pays 400 gold instead; a cleared campaign without a hero list opens 3 more (safety net). `default_heroes` always selectable in their campaign. Setting "Unlock all heroes and campaigns" (off).
- `user://profile_test.json` when `CHANGBAN_TEST=1`.
- Difficulty ids `easy normal hard nightmare`. `UiStyle.wrap` was renamed `wrap_text` (global function name clash).

## Known weak points
- Portraits: 18 hero images exist; others show the drawn placeholder (seal, silhouette, kingdom color). Small cards use the 512 px portrait; the 256 px `_icon` files are not used yet.
- The map screen's geography is stylized (hand-written polylines), not survey data.
- Preview fonts come from Pillow, so pixel widths in Godot differ by a few percent; boxes have slack for that.
- `Hud` per-frame cost was not measured in the engine (minimap redraws every frame; soldiers drawn only when `CrowdSim.positions` exists).

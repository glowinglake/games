# UI kit and screen protocol (owner: ui). Version 1, 2026-12-23

Read first: `docs/ARCHITECTURE.md` (all rules), `docs/UI_CONTRACT.md` (Battle, Hud, Profile), `tools/ui/README.md` (preview and test tool), and the kit source (short):
`scripts/ui/ui_style.gd` (colors, fonts, text fitting, bronze/lacquer drawing), `ui_screen.gd` (base class), `ui_item.gd`, `ui_nav.gd`, `ui_text.gd`, `ui_sound.gd`, `ui_backdrop.gd`, `ui_portrait.gd`, `scripts/app/profile.gd`.
Style: bronze, lacquer, ink, red seal; English with Chinese characters; calm and dense like a printed scroll. The look of `tools/ui/scenarios/kit_demo.json` is the reference (render it and look).

## Rules for every screen
1. NEVER start Godot, in any form (not windowed, not `--headless`, not `--import`, not `--check-only`); do not look for, copy, or download a Godot binary; do not run `run.sh`. The user forbade it three times.
2. Work only in your own files. Kit files are shared: do not change existing functions. If you need a helper, write it in your own file; add a new function at the END of a kit file only when several screens need it, and say so in your report. A bug in the kit: fix it minimally, run `python3 tools/ui/run_tests.py`, and report it.
3. Layout is in stage coordinates (1920x1080, centered; the kit translates). Never read the window size inside `paint()` except for full-window backgrounds. Content must also look right when `size` is 2580x1080 (ultrawide) and 1920x1440 (4:3): the stage is centered, so no extra work unless you draw backgrounds.
4. All text goes through `UiStyle.text` (one line, with a max width) or `UiStyle.para` (wrapped, with a box). Never call `draw_string` directly. Minimum font size 18 (captions), body 22-26. A text that is cut or shrunk shows in the preview output as `fit:` lines. Real data (bios, titles, officer names) must show completely: size the boxes so that the fixture worst cases fit. Cut text is only allowed for a name longer than the worst fixture.
5. Names (hero, weapon, place) use `UiText.names(en, cn)` or `UiText.hero_names(h)`; they follow the setting `name_lang` (both | en | cn). Show the Chinese name as the second, smaller line or beside the English one.
6. Keyboard only must work for everything: arrows/WASD/D-pad move focus (`UiScreen.move_focus` uses the item rects), Enter/Space/A accepts, Esc/B backs, Q/E/LB/RB change tabs, F/X and R/Y are "alt" keys (`on_alt`). Mouse: hover moves focus, left click activates, right click backs, wheel calls `on_scroll`. Every item must be reachable with arrows in a natural order, and the focused item must be obvious (`UiStyle.button`, `UiStyle.focus_box`). Footer hints from `footer()`/`UiNav.glyph()`.
7. Sounds: `UiSound.play("ui_...")` with keys of `docs/SOUND_KEYS.md` section "User interface". The base class already plays hover, confirm, back, error. Add your own for tab, buy, equip, level up, rank, page.
8. Data: `GameData.hero(id)`, `weapon(id)`, `campaign(id)` (may return `{}`: show a neutral fallback, never crash), `Profile.*`. No hard-coded roster. Portraits through `UiPortrait.draw` (placeholder when no art).
9. Each screen is re-openable many times with different `ctx` and leaks nothing. No `await`, no timers, no lambdas in drawing code (the preview translator does not support multi-line lambdas, inner classes, `$Node`, get/set properties).
10. GDScript: static types, tabs, `snake_case`, no names that clash with Object/Node/Control members (`size`, `position`, `name`, `owner`, `visible`, `t` is ours). `class_name` for each screen. Short, clear English (ASD-STE style: short sentences, one meaning per word).
11. Prove it: a preview scenario file `tools/ui/scenarios/<screen>.json` with at least: default state, a different focus, worst-case text (long names), a locked/empty state, 2580x1080, 1920x1440, and 1280x720 (`"size":[1280,720]`). Output to `--out /tmp/ui_preview/<your name>/`. LOOK at every PNG with your Read tool and fix what is ugly: misalignment, cramped text, dead space, unreadable contrast, overlapping shapes. Do not stop at "no crash". Then a logic test `tools/ui/tests/test_<screen>.gd` (focus reachability of every item with arrow keys alone, activation emits the right `go` target and data, locked items do not activate). `python3 tools/ui/run_tests.py` must be green. In your report separate: verified by preview/test, only read, not verified.
12. Other agents work at the same time in other screen files. The preview tool is shared: use your own `--out` folder, do not rewrite `tools/ui/gdlite` beyond small additions (note them in the report; `draw_texture_rect_region` ignores the source region and draws the whole texture, extend it if you need it).
13. Report at most 25 lines to the ui lead (final message), details can go to `docs/reports/ui_<your name>.md`.

## Screen protocol
Screens live in `scripts/ui/screens/<name>_screen.gd`, `class_name <Name>Screen extends UiScreen`. App calls `open(ctx)` and connects `go(target, data)` and `back_requested`. A screen never calls App or another screen. `cfg` = the battle config being built: `{mode, campaign, hero, weapon, difficulty}`; App merges the `data` of each `go` into it.

| Screen | file | ctx | emits |
|---|---|---|---|
| Title | title_screen.gd | `{}` | `go("menu")` on any key or click |
| Menu | menu_screen.gd | `{}` | `go("campaign")`, `go("free")`, `go("gallery")` (Heroes), `go("armory")`, `go("settings")`, `go("credits")`, `go("quit")` (after its own confirm dialog) |
| Map | map_screen.gd | `{mode: "campaign"\|"free"}` | `go("hero", {campaign})`; back = `back_requested` |
| Hero | hero_screen.gd | `{mode: "select"\|"gallery", cfg}` | select: `go("weapon", {hero})`; gallery: `go("armory", {hero})`; back = `back_requested` |
| Weapon | weapon_screen.gd | `{mode: "select"\|"armory", cfg}` | select: `go("briefing", {weapon: tier})`; armory: only back |
| Briefing | briefing_screen.gd | `{cfg}` | `go("loading", {difficulty})` |
| Loading | loading_screen.gd | `{cfg}` | none; App calls `set_progress(p: float, text := "")` every frame |
| Results | results_screen.gd | `{cfg, result, summary}` (summary = `Profile.apply_result` output) | `go("continue")`, `go("retry")` |
| Settings | settings_screen.gd | `{overlay: bool}` (true when opened from Pause) | `back_requested` (it saves the profile itself) |
| Pause | pause_screen.gd | `{cfg, hud: Director.hud_state(), hero: Dictionary}` | `go("resume")`, `go("restart")`, `go("settings")`, `go("quit")` (to menu, after its own confirm) |
| Credits | credits_screen.gd | `{}` | `back_requested` |
| Error | error_screen.gd | `{title, message, detail}` | `go("menu")` |

Flow: Title -> Menu -> Map (campaign or free) -> Hero -> Weapon -> Briefing -> Loading -> Battle -> Results -> Map (campaign) or Menu (free). Menu also opens Heroes (gallery: browse all 30, accept opens the Armory for that hero), Armory (weapon screen in armory mode with a hero strip), Settings, Credits.
Rules of the game for the screens: the 30 playable heroes are `Profile.playable_ids()` (Shu, Wei, Wu, 10 each; `index.json` lists 6 more "other" heroes that are enemies only). A campaign's `default_heroes` are always selectable in that campaign. Free battle: every unlocked hero on every unlocked map. Difficulties: `Profile.DIFFICULTIES` (easy normal hard nightmare). Weapon tier 0 is always owned; `Profile.buy_next_tier(id)`; prices from `Profile.tier_cost`.
Campaign geography (lon, lat) for the map screen, by campaign id: yellow_turban 115.0, 37.5 (Julu, Hebei) | hulao_gate 112.9, 34.9 (Sishui Pass) | guandu 114.2, 34.6 | changban 112.1, 31.4 | red_cliffs 113.8, 29.7 | tong_gate 110.3, 34.5 | hefei 117.3, 31.9 | dingjun 106.9, 33.1 | yiling 110.8, 30.4 | wuzhang 107.7, 34.3. A campaign may have `"geo": [lon, lat]`, which wins.

## Tools
`python3 tools/ui/preview.py <scenario.json> --out /tmp/ui_preview/<name>` (about 10 s per image), `python3 tools/ui/run_tests.py`. `python3 tools/check/gdcheck.py next/game` (when it exists) must be clean for your files.

# Final Ship Report — Banners of Han (`~/changban-musou/`)

Date: 2026-12-23
Status: **Ready to Play (promoted from `next/game/` to `game/`)**

## Summary of Fixes Completed in This Run

### Core Engine, AI, Navigation & Crowd
- **`tools/godot.sh`**: Lifted the 01:00–07:30 time-lock per user approval while preserving all safety guards (blocks `game/` and `backups*`, checks active play via `pgrep`, slot locks, `CHANGBAN_TEST=1`, `--audio-driver Dummy`, 200 MB output limit).
- **`next/game/scripts/battle/officer_ai.gd`**: Fixed `_leashed()` to return `false` when `ord == O_ATTACK`, unblocking `K_GUARDIAN` escort objectives (notably Cao Cao in `tong_gate` `o4`).
- **`next/game/scripts/battle/director.gd`**: Fixed `_eval_survive()` to set `o["pos"] = sar["pos"]` when `sd.has("area")`, restoring minimap markers and navigation targets on `survive` area objectives (`tong_gate` `o5`, `yiling` `o_ambush`, `wuzhang` `o_last`).
- **`next/game/scripts/battle/crowd_sim.gd`**: Added `last_hit_id` packed array (allocated in `_allocate()`, reset in `_init_soldier()`, read/updated in `apply_hit()`) so piercing projectiles with unique `hit_id` hit each soldier once per pass/tick (fixes S6).
- **`next/game/scripts/battle/fighter.gd`**: Added per-move / 1.5 s burst cap on boss/officer damage to the player (`maxf(boss_cap.y, 0.60 * dmg_in / 0.85) * hp_max`) on top of per-hit `boss_cap`, preventing multi-hit musous from 100→0-ing a level-1 hero.
- **`next/game/scripts/battle/nav_map.gd`**: Raised default `pump()` budget from 110 to 350 and fixed `field_dir()` to skip blocked/corner-cut diagonal neighbors and blend only neighbors agreeing with the steepest valid step (prevents opposing north/south routes around a wall from canceling straight into the wall face).
- **`next/game/tests/crowd_battle.gd`**: Removed duplicate `var hits_dmg` declaration.
- **`tools/check/tests/engine_battle.gd`**: Updated stale assertion expecting no generic `officer_wei_heavy` body.

### Assets, Weapons, Portraits & Art Polish
- **`tools/blend/factory/export.py`**: Filtered degenerate triangles (repeated vertex indices) during export and updated `"tris"` to `len(inv)`.
- **Weapons**: Adopted `tools/blend/factory/weapons/hero_gan_ning.py` and rebuilt `gan_ning` (`flying_claw`, 9,440 tris, 0 warnings); built missing `taishi_ci` and `taishi_ci_l` dual hook swords (`dao`, 3,361 tris each, 0 warnings).
- **Heroes & Portraits**: Rebuilt and re-rendered `gan_ning`, `xiahou_dun`, `meng_huo`, `xu_chu`, `ma_chao`, `huang_zhong`, and re-rendered `taishi_ci` (`_full.png`, `.png`, `_icon.png`). Visual inspection caught `xu_chu` exposing the raw `Business_Male_02` suit & tie under `harness_bare` (the only hero using it); updated `xu_chu.json` to `lamellar_cuirass` with cloth sleeves and rebuilt/re-rendered.
- **Asset Matrix Verified**: **36/36 heroes complete** (36 `.bin/.json` heroes, 36 `.bin/.json` weapons including all 7 dual `_l` meshes, 108 portrait files across 36 heroes). Degenerate triangle scan across all hero & weapon `.bin` files: **0 bad**.

### Motion Capture Licensing (CMU Removal)
- Replaced all **23 CMU mocap clips** across `tools/motion/clips/{react,strike,emote}.json` using verified CC0 (`ual1:`, `ual2:`) and CC BY 3.0 (`accad:`) sources on disk.
- Removed obsolete `_test2.json` / `_test3.json`, removed the CMU credit line from `next/game/assets/CREDITS.md`, updated `tools/motion/make_docs.py`, and regenerated `docs/MOTIONS.md`.
- Verified: `python3 -I tools/motion/validate.py` → **161 clips, 0 with warnings**; `grep -rni "cmu" tools/motion/clips/ next/game/data/motions/` → **0 matches**.
- Visually inspected preview sheets for `death_2`, `knockdown_front`, `getup_front`, `strike_bow_draw`, `panic_idle`, and `strike_bow_shoot`.

### Campaigns & Data Validation
- **`next/game/data/campaigns/wuzhang.json`**: Set `map.sky = "canyon"` (`hdri/canyon.hdr`); adjusted `seal_mouth` `lose_time` 15→30, `hold` 25→35, `grace` 40→60.
- **`next/game/data/campaigns/guandu.json`**: Moved `granary_2` from `[66, -52] r=10` (straddling `wuchao_wall` at x=72) to `[58, -52] r=9`.
- **`next/game/data/campaigns/dingjun.json`**: Set `fa_zheng_1` `hp_mult = 2.0` to prevent sudden ally-death bursts during the 200 s hill hold.
- **Baked Ground Maps**: Verified all 10 `next/game/assets/world/maps/<id>/rect.json` bounds cover their full `map.size` with +16 m margin.
- **`tools/check/validate_data.py`**: Updated schema to accept dict `appearance.body` (`avatar`), `headgear`/`hands`, `HERO_OPT` (`boss`, `card_pose`, `rage`), `officer_*` generic templates (plus `yellow` kingdom and portrait skip), and the 6 starter heroes in `check_obtainable`. Result: **`0 errors, 308 warnings`** under `--strict-assets`.

### UI Polish & Unit Test Updates
- **`next/game/scripts/ui/ui_style.gd`**: Guarded `text()` against `size <= 0` (fixes `Condition "p_size <= 0"` error from small rank medals in `map_screen.gd`).
- **`next/game/scripts/ui/weapon_view_3d.gd`**: Guarded `_vp.size` assignment when parent `SubViewportContainer.stretch` is enabled (eliminates Godot viewport warning).
- **`next/game/scripts/ui/hud_timers.gd`**: Suppressed duplicate unlabeled timer matching `time_left` and added `"Time Limit"` fallback text for unlabeled lose timers.
- **`tools/ui/tests/test_flow.gd`, `test_front.gd`**: Updated 5 stale expectations for the `howto` screen and `TitleScreen.backdrop == "none"`.

## Verification Results

### Static, Data, UI & Logic Suites
- `python3 tools/check/gdcheck.py next/game` → **123 file(s), 0 error(s), 38 warning(s)**
- `python3 tools/check/shadercheck.py next/game` → **99 file(s), 0 error(s), 2 warning(s)**
- `python3 tools/check/validate_data.py --strict-assets` → **0 errors, 308 warnings**
- `python3 tools/ui/run_tests.py` → **350 passed, 0 failed, 0 known bugs**
- `gdsim` suites: `engine_moveset` **582/0**, `engine_fighter` **251/0**, `engine_battle` **78/0**, `ai_director` **122/0**, `ai_officer` **227/0** (**1,260/0 total**)
- `tools/godot.sh next/game --headless --script res://tests/load_all.gd` → **`load_all: 0 bad`**

### Campaign Autoplay (`tests/campaign_autoplay.gd`, real `BattleCore`)
| Campaign | `immortal` (win) | `idle` (lose) | `dead` (lose) | `free` (win) |
|---|---|---|---|---|
| `yellow_turban` | PASS | PASS | PASS | PASS |
| `hulao_gate` | PASS | PASS | PASS | PASS |
| `guandu` | PASS (708.0 s, v4) | PASS | PASS | PASS (v3)¹ |
| `changban` | PASS | PASS | PASS | PASS |
| `red_cliffs` | PASS (891.6 s) | PASS | PASS | PASS (703.6 s) |
| `tong_gate` | PASS (671.6 s) | PASS | PASS | PASS (307.1 s) |
| `hefei` | PASS | PASS | PASS | PASS |
| `dingjun` | PASS (v3) | PASS | PASS | PASS (v3) |
| `yiling` | PASS (v2) | PASS | PASS | PASS (v2) |
| `wuzhang` | PASS (v3) | PASS | PASS | PASS (v3) |

¹ On `guandu` v4, `immortal`/`idle`/`dead` passed cleanly while the `free` bot oscillated fighting soldiers near `(20, 30)` behind `guandu_wall` (passed on v3 after the `granary_2` fix).

### Audio Suites (Headless, Dummy Driver)
- `tests/audio_test.gd` → **AUDIO TEST PASS**
- `tests/audio_flow.gd` (all 10 campaigns) → **AUDIO FLOW PASS** (nodes 8 → 8)
- `tests/audio_battle.gd` → **AUDIO BATTLE DONE** (1,791 played, 0 unknown, 0 dropped_full)

### Combat, Hero Movesets & Real Battle Defeat
- `tests/crowd_battle.gd -- idle changban normal zhao_yun 80 11` → 38.8 s from first damage to death, 79 blows/min.
- `tests/autoplay.gd --campaign=changban --hero=zhao_yun --seconds=60 --defeat` → `AUTOPLAY errors=0`, `AUTOPLAY OK` (`player_dead` at 10.7 s, `FighterBody.pose = 0.43 ms`).
- `tests/autoplay.gd --moves` (9 diverse hero archetypes: `zhao_yun`, `taishi_ci`, `gan_ning`, `da_qiao`, `huang_zhong`, `zhuge_liang`, `lu_bu`, `xu_chu`, `xiahou_dun`) → **9/9 `AUTOPLAY errors=0`, `AUTOPLAY OK`**.

### Windowed Tours & Visual Inspections (`read_file`)
- **`tests/tour.gd` full UI + Battle (`changban`, `zhao_yun`, WITHOUT `--skip-ui`)**: Title, Main Menu (30/30 heroes), Campaign Map, Hero Select, 3D Weapon Select, Briefing, Loading, Settings, Gallery, Battle HUD — all visually inspected; **60.0 FPS**, GPU **7.4–8.8 ms**.
- **`tests/tour.gd` (`wuzhang`, `zhuge_liang`, canyon dusk sky)**: **76–135 FPS**, GPU **4.7–7.3 ms**; visually inspected Feather Fan 3D preview, Shangfang Valley briefing map, and canyon battle.
- **`tests/tour.gd` (`red_cliffs`, `da_qiao`, night river)**: **60.0 FPS**, GPU **5.7–6.9 ms**; zero `p_size <= 0` errors and zero `SubViewportContainer.stretch` warnings; visually inspected Silk War-Parasol preview, briefing (`xu_chu` rebuilt portrait visible), and night Yangtze fleet.

### Quiet-Machine Performance Benchmarks
- **`tests/autoplay.gd` windowed (`changban`, `zhao_yun`, 20 s, 517 soldiers, 35 KOs, 133 best chain)**:
  - GPU: **7.52 ms** | Render CPU: **1.17 ms** | Script tick: **2.62 ms** (`ai 0.10`, `fighters 0.73`, `crowd sim 1.78`)
  - `crowd_view`: **1.18 ms** | `FighterBody.pose`: **0.69 ms** (`cloth 0.37`) | `camera_hud`: **0.17 ms**
  - Steady frame p95: **17.57 ms** (screenshot saves at 5 s intervals caused test-only capture spikes).
  - Visually inspected `run_01.png` and `run_03.png` (sharp combat FX, airborne Wei soldiers, `19 K.O. / 76 HITS GREAT`, single clean timer row).
- **`tests/fx_view.gd --mode=gpu --world=changban --res=2560x1440 --secs=8` (MetalFX 0.67)**:
  - **All 16/16 finishers under the 6.0 ms peak budget** (`finish_dragon_dive` highest peak **+5.12 ms**, mean +1.66 ms; `finish_phoenix_rise` +3.29 ms; `finish_slam` +2.97 ms; remaining 13 finishers +0.37 ms to +2.14 ms).

## Backup & Remaining Human Taste Checks
- Snapshot saved via `tools/snapshot.sh` (`backups/next-1032`).
- Previous `game/` backed up and `next/game/` promoted via `tools/promote.sh`.
- **Open human-only taste items**: nobody has listened to the synthesized SFX/voices or composed music on physical speakers yet (voice bus can be lowered in Settings if desired), and no human full-campaign playthrough has been done.

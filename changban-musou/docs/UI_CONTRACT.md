# UI contract (owner: ui). Version 1, 2026-12-22

Who reads this: `engine` (Battle, Fighter), `ai` (Director, CrowdSim, NavMap), `audio` (Sfx, Music), `world`, `checker`.
Tell `ui` by SendMessage if one line is a problem. Anything marked OPTIONAL is looked up with `has_method` / `"x" in obj`, so it may be missing.

## 1. App <-> Battle
```gdscript
var b := Battle.new(); b.setup(cfg); b.finished.connect(...); b.pause_requested.connect(...); add_child(b)
```
- `cfg` = architecture keys (`campaign hero weapon difficulty mode`) plus `level: int` (1-30, hero level) and `seed: int`.
  - `weapon` is the tier index 0-3 of that hero's own weapon.
  - `difficulty` is one of `easy | normal | hard | nightmare`.
  - For the player use `Fighter.setup(hero, tier, 0, Profile.level_scale(cfg.level))`. `Profile.level_scale(1) = 1.0`, `(30) = 1.58`.
- Battle signals: `finished(result: Dictionary)` (architecture shape; extra keys are fine) and `pause_requested()` (Esc / Start). Battle does NOT pause itself.
- App pauses with `get_tree().paused = true`. Every Battle node (Fx, Sfx loops, camera) must therefore use the default process mode. Pause menu and App run with `PROCESS_MODE_ALWAYS`.
- App sets `Input.mouse_mode` to VISIBLE on pause and back to CAPTURED on resume. Battle sets CAPTURED in its own `_ready` and VISIBLE before it emits `finished`.
- OPTIONAL `func on_pause(p: bool) -> void` on Battle (App calls it for audio ducking).
- OPTIONAL `func prepare_step() -> float` on Battle, called every frame while the loading screen is up, BEFORE `add_child`. It does about 10 ms of work and returns progress 0..1; at 1.0 App calls `add_child`. Without it App shows a staged bar and builds everything at once.
- Cleanup: App calls `battle.queue_free()`, waits 2 frames, drops `Music`. Battle must free everything it made in `_exit_tree` (no leaked timers, no growing static caches).
- Retreat from the pause menu: App frees the Battle and shows Results as defeat without rewards. Battle does not need to know.

## 2. Profile (static class, `scripts/app/profile.gd`) used by engine, audio, world
```gdscript
Profile.setting(key: String) -> Variant        # always returns a value (default if unset)
Profile.level_scale(level: int) -> float       # 1.0 .. 1.58
Profile.colorblind() -> bool                   # true: team colors blue (ally) / orange (enemy) and shape markers
Profile.team_color(team: int) -> Color         # 0 ally, 1 enemy, colorblind aware: use for banners, rings, markers
Profile.volume(kind: String) -> float          # kind master|music|sfx|voice|ambience, linear 0..1 (audio uses AudioBus.apply_settings instead)
```
Setting keys: `cam_sens_x cam_sens_y` (0.3..2.0, 1.0 = the present 0.0032 rad/px), `invert_y invert_x` (bool), `shake` (0..1), `hitstop` (0..1), `difficulty` (default for new battles), `res_scale` (0.5..1.0, 3D scale), `window_mode` (`windowed|borderless|fullscreen`), `fps_cap` (0 = off), `vsync`, `name_lang` (`both|en|cn`), `colorblind`, `show_fps`, `damage_numbers`, `tutorial_hints`, `master_volume music_volume sfx_volume voice_volume ambience_volume` (audio's names), `bindings` (Dictionary from `Controls.bindings()`).
App applies window mode, fps cap, vsync and 3D scale itself, then calls `AudioBus.apply_settings(Profile.data()["settings"])`. App calls `Controls.setup()` and `Controls.load_bindings(Profile.setting("bindings"))` at start.

## 3. UI sound and music (audio's final names, docs/SOUND_KEYS.md)
App owns one `Sfx` instance and uses `Music.shared(get_tree())`. UI calls `sfx.play(key, db, vary)` with `ui_*` keys of SOUND_KEYS. Menu tracks: `title`, `menu` (menu, campaign map, settings), `hero_select` (hero and weapon select), `briefing` (briefing and loading), `victory`, `results`, `defeat`; battle track = campaign `map.music`.

## 4. Hud (scripts/ui/hud.gd, class Hud extends Control)
Battle creates `hud = Hud.new()`, adds it to a CanvasLayer, calls `hud.setup(self)` once in `_ready`, then `hud.feed(self, dt)` every frame, and calls these when things happen:
```gdscript
signal milestone(count: int)
func setup(battle: Battle) -> void
func feed(battle: Battle, dt: float) -> void
func message(text: String, kind := "info") -> void          # small toast, kind: info good warn bad loot
func banner(title: String, sub := "", kind := "info") -> void   # big centered banner, kind: info good warn bad
func say(speaker: Dictionary, text: String, time: float) -> void   # speaker {"name","name_cn","hero": id or "","team": 0|1}
func hurt_from(world_pos: Vector3) -> void                  # player was hit: flash + arc toward the source
func hint(id: String) -> void                               # OPTIONAL force one tutorial hint
func warn_at(world_pos: Vector3) -> void                    # OPTIONAL threat arrow toward a world position (base attacked, archers)
func show_controls(seconds: float) -> void                  # OPTIONAL show the controls panel again
```
Hud reads these (names must exist, types as shown):

| Object | Members |
|---|---|
| `Battle` | `player: Fighter`, `fighters: Array[Fighter]`, `kos: int`, `chain: int`, `chain_t: float` (seconds left, window 2.2), `elapsed: float`, `lock_target: Fighter` (null if none), `director: Director`, `campaign: Dictionary` (the campaign JSON), `cfg: Dictionary`, `nav: NavMap`, `sim: CrowdSim` |
| `Fighter` | `data: Dictionary` (name, name_cn, kingdom, stats), `hp`, `hp_max`, `gauge` (0..100, musou needs 100), `team` (0 ally, 1 enemy), `officer_id: String` ("" for the player), `boss: bool`, `player: bool`, `statuses: Dictionary` (id -> seconds left, 0 = until removed), `yaw: float`, `alive()`, `global_position` |
| `Director` | `hud_state() -> Dictionary` with keys below |
| `NavMap` | `bounds: Rect2` (world x,z) |
| `CrowdSim` | OPTIONAL `positions(team: int) -> PackedVector2Array` (alive soldiers; minimap dots) |

`Director.hud_state()` returns (all keys always present):
```
{ "objectives": [{"id","text","main": bool,"done": bool,"failed": bool,"progress": 0..1,"label": "12/40" or "", "pos": Vector2 or null}],
  "bases":      [{"id","name","pos": Vector2,"radius","owner": "ally|enemy|neutral","capture": 0..1 (player capture progress),"contested": bool}],
  "morale_ally": 0..1, "morale_enemy": 0..1, "time_left": seconds or -1.0, "chase": null or {"text","dist": float} }
```
Only objectives that are active belong in the list; done ones stay for 3 s with `done: true`, then drop.
Status ids Hud knows: `burn freeze poison shock slow stun atk_up def_up speed_up regen armor haste rage`. Others get a generic icon with the id as text.

## 5. Data the UI reads (GameData)
Hero: `name name_cn courtesy kingdom title bio stats difficulty palette stance moves quote_*`. Weapon: `name name_cn type lore tiers[]{name atk reach speed element skill glow cost tint}`. Campaign: `order title title_cn year place kingdom intro outro_* default_heroes objectives rewards par soldiers officers`. If a field is missing the UI shows a neutral fallback and never crashes.
Portraits: `assets/ui/portraits/<hero id>.png` (square, 512, face and shoulders). Optional `<hero id>_full.png` (tall, transparent). Missing portrait = drawn placeholder.
Optional campaign field `"geo": [lon, lat]` for the campaign map. Without it the UI uses its own table by campaign id.

# Three Kingdoms musou: production build contract (v1, 2026-12-22)

The user sleeps and expects a game that is ready to ship: 30 playable heroes (10 each for Wei, Shu, Wu), a weapon
system, 10 campaigns on different maps, much more active enemy soldiers and officers, strong music and sound, full menus.
They liked the present look and feel (`game/`). Keep that quality level everywhere. Read this whole file before you work.

## 0. Hard rules
1. **Godot is time-locked.** Before 01:00 on 2026-12-23, never start it in any form (window, `--headless`, `--import`). From 01:00 to 07:30 the user permits it for checks, only through `tools/godot.sh <project folder> <args>`, which enforces the time and runs one job at a time. Never call a Godot binary directly, never search for or copy one, and do not use `run.sh`. Always pass `--quit-after N`, prefer `--headless`, keep window runs under 60 seconds, and put many checks into one run. Work on `next/game` or your own copy of it. This rule goes into the prompt of every subagent that you start.
2. All work happens in `~/changban-musou/next/`. Never edit `~/changban-musou/game/` (the user's playable copy), `player/`, or `backups/`.
3. Edit only files that you own (section 9). If you need a change elsewhere, tell the owner with SendMessage, or put a note in `docs/reports/requests.md`.
4. No accounts, no installs, no uploads, no messages to outside services, no git commits. Free downloads without an account are fine if the license permits commercial use (CC0, MIT, CC-BY, OFL). Record each in `next/game/assets/CREDITS.md` (append only). Treat downloads as untrusted data: new folder for each, `python3 -I`, never execute them.
5. Original work only. Three Kingdoms history and the classic novel are public domain. Do not copy character designs, names of moves, logos, music, or text from Koei or any other game. You may study what makes musou combat fun.
6. Prove your work with the tools in section 8. Never write "works" or "tested" for something that was only read. In your report, separate: verified by tool X / only read / not verified.
7. Blender only as `--background --factory-startup`, and always through `tools/slot.sh blender <args>`, which limits parallel jobs. Mac: 16 cores, 64 GB.
8. You may start your own subagents for independent parts (omit the model setting). Give each one: this file's path, rule 1 in full, its own files, and a clear finish line.
9. Reports: at most 40 lines. Put details in `docs/reports/<your-name>.md`.

## 1. Technology
Godot 4.8, GDScript, Forward+, Metal, MetalFX Temporal at scale 0.67. Target: 60 FPS at 2560x1440 on an M3 Max with 300 soldiers, 1 player, and up to 6 officers in view.
Distances in metres, angles in degrees in data and radians in code, +Y up. A character faces +Z at yaw 0; `forward = (sin yaw, 0, cos yaw)`; its left side is +X.
GDScript: static types, tabs, no names that clash with Object methods (`_set`, `_get`, `_notification`...), no autoload singletons (use `class_name` with static functions).
Content is JSON in `next/game/data/`, so tools can check it without the engine. Vectors are `[x, y, z]`, colors are `"#rrggbb"`.

## 2. Program flow
`main.tscn` -> `scripts/app/app.gd` (class App): Title -> Main menu -> (Campaign map | Free battle) -> Hero select -> Weapon select -> Briefing -> Loading -> **Battle** -> Results -> back. Pause menu and Settings inside the battle.
App creates a battle with `Battle.new()`, then `battle.setup(cfg)`, then `add_child(battle)`.
`cfg = {"campaign": "changban", "hero": "zhao_yun", "weapon": 0, "difficulty": "normal", "mode": "campaign"|"free"}`.
Battle emits `finished(result: Dictionary)`: `{"victory": bool, "kos": int, "time": float, "damage_taken": float, "best_chain": int, "officers": int, "objectives": {id: bool}, "rank": "S|A|B|C", "xp": int, "gold": int, "drops": Array}`.
Profile (class Profile, static): save file `user://profile.json`; settings; unlocked heroes and campaigns; hero levels; owned weapon tiers; gold.

## 3. Input (scripts/app/controls.gd, class Controls, static)
Move WASD / left stick. Camera mouse, arrows / right stick. Light J, LMB / X. Heavy K, RMB / Y. **Musou hold L** / B. Jump Space / A. Guard hold ' / LB. Dodge Shift / RB. Face forward P / R3. Lock on Tab / L3. Pause Esc / Start. Trackpad and keyboard only play must work completely.
Musou rule from the user: only when the bar is FULL; hold to continue; drains 20 per second; 1.0 s minimum; EVERY cast ends with the hero's own finisher (Zhao Yun: ground slam); unused energy stays.

## 4. Hero data: `data/heroes/<id>.json`
```json
{ "id": "zhao_yun", "name": "Zhao Yun", "name_cn": "趙雲", "courtesy": "Zilong", "kingdom": "shu", "gender": "m",
  "title": "The Dragon of Changshan", "bio": "3-4 sentences", "quote_start": "...", "quote_win": "...", "quote_defeat": "...",
  "stats": {"hp": 100, "atk": 1.0, "def": 1.0, "speed": 6.6, "musou": 1.0}, "difficulty": 1,
  "height": 1.0, "appearance": { see 4.2 }, "weapon": "zhao_yun", "palette": {"main": "#e8e8e4", "accent": "#1c3f7a", "metal": "#c9d2de", "trim": "#c8923a", "fx": "#9fc4ff", "fx2": "#ffffff"},
  "stance": "one|two|dual|bow|fist|fan|caster", "guard_pose": {joints}, "run_pose": {joints, optional}, "idle_pose": {joints, optional},
  "moves": {"L1": {move}, "...": {}}, "element": "none|fire|ice|lightning|wind|water|poison|light|dark" }
```
### 4.1 Moves
Required ids: `L1`-`L5` (light chain; up to `L6`), `H1`-`H5` (`H1` neutral; `Hn` after n-1 lights), `JL`, `JH` (air), `DA` (attack from a dodge or run), `MU` (musou loop), `MF` (musou finisher).
```json
"L1": {"name": "short name", "dur": 0.46, "cancel": 0.27, "light": "L2", "heavy": "H2", "lunge": 3.0, "armor": false, "turn": false,
  "hits": [{"t": 0.16, "shape": "arc", "range": 2.7, "arc": 80, "dmg": 12, "knock": 3.0, "launch": 0, "stun": 0.45, "stop": 0.035, "ground": false, "break": 0}],
  "keys": [{"t": 0.0, "spin": 0, "lift": 0.0, "pose": {"spine": [5,-65,0], "ua_r": [-80,-45,0]}}],
  "fx": [{"t": 0.12, "type": "trail", "style": "blade", "color": "fx"}], "sfx": [{"t": 0.08, "key": "swing_light"}] }
```
- Hit shapes: `arc` (range, arc = half angle), `circle` (range, offset forward), `line` (range, width), `ring` (range, inner), `cone_far` (from, range, arc). `proj` hits come from `projectiles`: `[{"t":0.2,"kind":"arrow|wave|fireball|tornado|bolt|orb|talisman|blade|ice|water|petals","speed":24,"life":0.8,"radius":0.6,"count":1,"spread":0,"pierce":true,"dmg":14,"knock":4,"launch":0,"homing":0,"color":"fx"}]`.
- `MU` loops between `loop: [t0, t1]`, and spin at t0 and t1 must be equal modulo 360. `MF` is a separate move and must feel like that hero's biggest moment. Damage at base: light 10-16, heavy 18-45, MU 14-20 each hit, MF 60-90. A soldier has 40 HP. Time from L1 press to its first hit: 0.10-0.24 s.
- Keys: joints from the present `hero.gd` POSES: `spine head ua_r la_r sword ua_l la_l ul_r ll_r ul_l ll_l`, plus `hand_r hand_l sword_l pelvis_rot` (degrees) and optional IK for two-handed weapons: `grip_r` (palm position, metres, root space), `aim` (shaft direction), `reach` (left hand distance along the shaft), or `grip_l`, `foot_l`, `foot_r`. Joints that are left out use `guard_pose`. The interpolation is smoothstep, but `spin` is linear. Read `rig.gd` and `hero.gd` for the exact math. Arm X negative = arm forward and up. Knee X positive = bend.
- Every hero must differ in FORM (poses, weapon path, footwork), TIME (rhythm, number of hits, durations), and EFFECT (fx types, colors, element, projectiles). No two heroes may share a move's keys. No copy and recolor.
### 4.2 Appearance (built by tools/blend/hero_factory.py into assets/heroes/)
`{"body": "<rocketbox avatar>", "face": {...}, "hair": {...}, "beard": {...}, "helmet": {...}, "torso": {...}, "shoulders": {...}, "arms": {...}, "skirt": {...}, "legs": {...}, "cloak": {...}, "extras": [...], "materials": {part: {"tex": "...", "tint": "#..", "metal": 1, "rough": 1}}}`. The factory owner documents all options in `docs/HERO_FACTORY.md`. Distinct silhouette first, then color, then detail.

## 5. Weapon data: `data/weapons/<hero id>.json`
`{"id","hero","name","name_cn","type","grip":"one|two|dual|bow|fist|fan|staff","lore","length":1.2,"dual":false,"model":{factory options},"tiers":[{"name","atk":1.0,"reach":1.0,"speed":1.0,"element":"none","skill":"...","glow":0.0,"cost":0,"tint":"#..."} x4]}`.
Four tiers for each hero; tiers change stats, ornament, tint, and glow. Mesh files: `assets/weapons/<hero id>.bin/.json`, origin at the grip of the right hand, blade or shaft along Godot +Z. Optional second mesh `<hero id>_l`.
Skills (closed list, implemented by the engine): `none fire ice lightning wind poison lifesteal musou_gain attack_speed range guard_break armor critical_ko wave_on_h4 heal_on_ko`.

## 6. Campaign data: `data/campaigns/<id>.json`
```json
{ "id","order":1,"title","title_cn","year":208,"place","kingdom":"shu","default_heroes":["zhao_yun"],"intro":["3-5 short paragraphs"],"outro_win":[],"outro_lose":[],
  "map": {"theme":"plains|fortress|river_night|forest_fire|mountain|snow|castle_town|marsh|canyon|autumn_plateau","size":[200,160],"seed":7,"time":"dusk","sky":"<hdri>","sun":{"elev":13,"azim":-35,"color":"#ffc794","energy":2.7},
    "fog":{"density":0.001,"color":"#5c6b94"},"weather":"clear|rain|snow|ash|leaves|embers|fog","ground":{layer options},"terrain":[features],"walls":[polylines],"water":[...],"props":[...],"landmarks":[...],"music":"<track id>","ambience":"<id>"},
  "start": {"pos":[0,60],"yaw":180}, "soldiers": {"enemy":220,"ally":60,"mix":{"spear":0.6,"sword":0.25,"archer":0.1,"captain":0.05}},
  "bases": [{"id":"gate_w","name":"West Gate","pos":[x,z],"radius":9,"owner":"enemy","captain":true}],
  "officers": [{"id":"xiahou_en_1","hero":"<hero id>"|null,"generic":{"name","look","weapon"},"team":"enemy","pos":[x,z],"level":1.0,"ai":"duelist|charger|guardian|ranger|tactician|coward","boss":false,"arrive":"start|event","lines":{"taunt","low","defeat"}}],
  "objectives": [{"id":"o1","text":"...","type":"defeat|capture|reach|survive|protect|kos|escort|defend_base","target":"...","count":0,"time":0,"main":true,"after":[]}],
  "lose": [{"type":"player_dead"},{"type":"timer","time":900},{"type":"ally_dead","target":"liu_bei_1"},{"type":"base_lost","target":"main_camp"}],
  "events": [{"id","when":{"type":"start|time|objective|officer_dead|base_captured|enter|kos|hp_below","...":0},"once":true,"do":[{"type":"say|spawn_officer|spawn_wave|open_gate|weather|music|objective_add|fire_attack|morale|camera|retreat|timer","...":0}]}],
  "rewards": {"gold":500,"xp":300,"unlock_heroes":[],"unlock_campaigns":[]}, "par": {"time":480,"kos":400} }
```
Positions are `[x, z]`. The walkable area is flat (y = 0) with obstacles as circles and wall segments; hills and mountains lie outside it.

## 7. Code modules and interfaces (GDScript). Keep these signatures exact.
```gdscript
class_name GameData  # scripts/core/game_data.gd, static, cached JSON
static func hero(id: String) -> Dictionary
static func weapon(id: String) -> Dictionary
static func campaign(id: String) -> Dictionary
static func hero_ids(kingdom := "") -> Array[String]     # ordered by data/index.json
static func campaign_ids() -> Array[String]
static func v3(a: Array) -> Vector3
static func color(s: String, palette := {}) -> Color     # "#rrggbb" or a palette key

class_name MeshBin  # scripts/core/mesh_bin.gd: loads assets/**.bin directly (no import), returns ArrayMesh; disk format owned by the factory lead
static func load_mesh(path_no_ext: String, crowd := false) -> ArrayMesh

class_name Fighter extends Node3D  # scripts/battle/fighter.gd: one hero or officer, player or AI
signal defeated(f: Fighter); signal strike_started(f: Fighter, move_id: String); signal took_hit(f: Fighter, amount: float, result: String)
var data: Dictionary; var weapon: Dictionary; var tier: int; var team: int  # 0 player side, 1 enemy
var hp: float; var hp_max: float; var gauge: float; var yaw: float; var player := false; var officer_id := ""
func setup(hero_id: String, weapon_tier: int, team_: int, level := 1.0) -> void
func command(move: Vector3, guard: bool, musou_held: bool) -> void       # every frame, move in world space, length <= 1
func press(kind: String) -> void                                          # "light", "heavy", "jump", "dodge", "musou"
func tick(dt: float) -> void
func pos2() -> Vector2; func forward2() -> Vector2; func alive() -> bool; func can_act() -> bool; func invulnerable() -> bool
func take_hit(h: Dictionary, from: Vector2, src: Node) -> String          # "", "block", "armor", "hit", "launch", "break"
class_name FighterBody extends Node3D  # scripts/battle/fighter_body.gd: mesh, rig, weapon, cloth, trail, poses (view only)
class_name MoveSet extends RefCounted  # scripts/battle/move_set.gd: combo state machine from JSON (replaces combo.gd)

class_name CrowdSim extends RefCounted  # soldiers of both teams in flat arrays; no scene access
func setup(cfg: Dictionary, nav: NavMap, seed_value: int) -> void
func step(dt: float, fighters: Array) -> Array            # events: {"type":"strike|shot|death|...","pos","dir","dmg","target","i"}
func apply_hit(team: int, origin: Vector2, forward: Vector2, h: Dictionary) -> PackedVector3Array
func write_transform(i: int, b: PackedFloat32Array, o: int) -> void
class_name CrowdView extends Node3D: func setup(sim), func sync(sim, focus: Vector3, dt: float)
class_name OfficerAI extends RefCounted: func setup(f: Fighter, kind: String, battle), func think(dt: float) -> void   # calls f.command() and f.press()
class_name NavMap extends RefCounted  # scripts/battle/nav_map.gd: bounds, obstacles, flow fields
func build(map: Dictionary) -> void; func clamp_pos(p: Vector2, radius: float) -> Vector2; func dir_to(from: Vector2, goal: Vector2) -> Vector2; func is_free(p: Vector2, radius: float) -> bool; func line_clear(a: Vector2, b: Vector2) -> bool

class_name Battle extends Node3D  # scripts/battle/battle.gd: rules, camera, hit-stop, objectives, HUD feed
signal finished(result: Dictionary)
var fighters: Array[Fighter]; var player: Fighter; var sim: CrowdSim; var nav: NavMap; var director: Director; var fx: Fx; var sfx: Sfx; var hud: Hud
func setup(cfg: Dictionary) -> void
class_name Director extends RefCounted  # scripts/battle/director.gd: objectives, events, bases, morale, waves (logic only, testable)
func setup(campaign: Dictionary, battle) -> void; func tick(dt: float) -> void; func notify(event: String, info: Dictionary) -> void
class_name World extends Node3D  # scripts/world/world.gd: builds a map from campaign.map
func setup(map: Dictionary) -> void; static func wind() -> Vector3; static func update_wind(dt: float) -> void; static func soft_dot() -> Texture2D

class_name Fx extends Node3D  # scripts/fx/fx.gd: the present functions stay (hit, block, slam, launch, sweep, land, dodge_dust, step, musou_*), plus
func play(e: Dictionary, f: Fighter) -> void               # one entry of a move's "fx" list; the catalog is docs/FX_CATALOG.md
func projectile(p: Dictionary, f: Fighter) -> int          # view of a projectile; the engine moves it: fx.projectile_move(id, pos, dir), fx.projectile_end(id, hit)
class_name SwordTrail: push(base, tip, dt, active, style) stays, plus set_colors(core: Color, mid: Color, tail: Color)
class_name Sfx extends Node  # scripts/audio/sfx.gd: play(key, db, vary), play_at(key, pos, db), musou_loop_start/stop
class_name Music extends Node  # scripts/audio/music.gd: play_track(id), stop(fade), set_intensity(0..1)
class_name Hud extends Control  # scripts/ui/hud.gd: player bars, KO, chain, minimap, objectives, officer bars, messages, dialogue
func feed(battle: Battle, dt: float) -> void; func message(text: String, kind := "info"); func say(speaker: Dictionary, text: String, time: float)
```

## 8. Proof
Use the engine-free tools at any time. After 01:00, confirm in the real engine through `tools/godot.sh` (rule 1). It sets the environment variable `CHANGBAN_TEST=1`; Profile must then use `user://profile_test.json`, so that tests never touch the user's save.
- `python3 tools/check/gdcheck.py next/game` : parses every script, checks syntax, types, names, argument counts, and engine API calls against the official 4.8 class reference; checks `res://` paths and shaders. Must be clean.
- `python3 tools/check/gdsim.py <test>` : runs pure logic scripts (MoveSet, CrowdSim, NavMap, Director, Fighter logic, OfficerAI) outside the engine. Tests live in `tools/check/tests/`.
- `python3 tools/check/validate_data.py` : schemas and cross references of all JSON.
- `tools/slot.sh blender ... tools/preview/pose_sheet.py -- <hero id> [moves]` : renders contact sheets of the real skinned hero with the weapon, with the same pose math as `rig.gd`. LOOK at the images and improve them.

## 9. Owners
| Name | Owns |
|---|---|
| lead (main session) | ARCHITECTURE.md, project.godot, integration, promotion to `game/` |
| checker | tools/check/** |
| researcher | docs/HEROES.md, docs/CAMPAIGNS.md, data/index.json |
| factory | tools/blend/**, tools/preview/**, scripts/core/mesh_bin.gd, scripts/char_kit.gd, scripts/rig.gd, scripts/cloth_sim.gd, scripts/battle/fighter_body.gd, shaders/char* hair* cape*, assets/heroes, assets/weapons, docs/HERO_FACTORY.md |
| engine | scripts/core/game_data.gd, scripts/battle/{battle,fighter,move_set,projectiles,camera_rig}.gd, scripts/app/controls.gd |
| ai | scripts/battle/{crowd_sim,officer_ai,nav_map,director}.gd, scripts/battle/crowd_*.gd (crowd_anim, crowd_view), shaders/crowd* |
| world | scripts/world/**, shaders/ground* world_*, assets/world |
| fx | scripts/fx/**, shaders/fx_* ring*, docs/FX_CATALOG.md |
| audio | scripts/audio/**, assets/audio, tools/audio |
| ui | scripts/app/** (not controls.gd), scripts/ui/**, assets/ui, main.tscn |
| hero authors | data/heroes/<id>.json, data/weapons/<id>.json of their heroes |
| campaign authors | data/campaigns/<id>.json |

## 10. Decisions of the lead (binding)
- **`lunge` is always metres per second** while the move is before its last hit (as in the present combo.gd). HEROES.md gives metres for most heroes: convert with `lunge = metres / time of the last hit`.
- **Unlocks:** start with `zhao_yun zhang_fei cao_cao zhang_liao sun_ce sun_shangxiang`. Each campaign unlocks the 3 heroes named in CAMPAIGNS.md (already unlocked ones give gold instead). A campaign's `default_heroes` can always be selected in that campaign, even if locked elsewhere. Settings has a switch "Unlock all heroes and campaigns", off by default.
- **Campaign mechanics:** the special mechanics in CAMPAIGNS.md, section "Engine requests", are wanted. `ai` (Director) decides the JSON form for each, documents it in docs/DIRECTOR.md, and implements it with `engine` and `world`. Campaign authors write the special mechanic in that form and always keep the campaign winnable if a special mechanic fails.
- **Read only what you need:** HEROES.md and CAMPAIGNS.md are very large. Read the table and section 4, then only your own block (search for `HERO id=<id>` or the campaign id).
- **NavMap:** the function is `is_free(p, r)`, never `free`, because `Object.free` exists.

## 11. Real engine checks (from 01:30)
- `tools/godot.sh next/game --headless --script res://tests/load_all.gd` compiles every script with the real parser: run it after every change of a .gd file. `BAD` lines name the broken files. Run `tools/godot.sh next/game --headless --import` first after you add a new `class_name` file.
- `tools/godot.sh next/game --script res://tests/tour.gd -- --campaign=<id> --hero=<id> --battle=<seconds> --shots=<folder> [--skip-ui]` walks through the real game with pictures (add `--headless` before `--script` for logic only).
- Frequent errors that gdcheck does not find yet: `var x := <untyped value>` is an ERROR (write the type), a static func that has the name of a global function (`wrap`), `const X := PackedStringArray([...])`.
- If Claude's permission check denies a command, do not try another way: continue with other work and tell `main`.
- Never wait for a subagent in the foreground: start subagents with `run_in_background`, and continue.
- Real battle with a bot (owner engine): `tools/godot.sh next/game --headless --quit-after 60000 --script res://tests/autoplay.gd -- --campaign=<id> --hero=<id> --seconds=700 --speed=8 [--immortal|--defeat|--moves|--shots=<folder>|--difficulty=<d>]`. It prints errors, frame times, objectives and the result; exit 1 on errors. `--moves` plays every move of the hero on a crowd. Leave out `--headless` for pictures and GPU numbers.

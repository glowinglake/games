# INTERFACES (owner: engine). Version 1, 2026-12-22

Extends ARCHITECTURE.md section 7. Never broken, only extended. Ask engine by SendMessage if a line is a problem.
Other contracts: `UI_CONTRACT.md` (ui), `reports/ai.md` (ai), `MAP_KIT.md` (world), `SOUND_KEYS.md` (audio). Engine accepts all requests in them. Where a line here is more exact, this file wins for Fighter, Battle, MoveSet, Projectiles, CameraRig, Controls, GameData.

## 0. Layers (so that gdsim can run a full battle without a scene)
| Class | File | Kind | Job |
|---|---|---|---|
| `BattleCore` | `scripts/battle/battle_core.gd` | RefCounted, pure | all rules: fighters, damage flow, KO count, officers, hazards, results. gdsim runs this. |
| `Battle` | `scripts/battle/battle.gd` | Node3D | views only: World, CrowdView, Fx, Sfx, Music, Hud, CameraRig, FighterBody, input. Wraps one `BattleCore`. |
| `Fighter` | `scripts/battle/fighter.gd` | Node3D | one hero or officer. Runs with `body == null` in gdsim. Never touches Fx, Sfx, Hud. |
| `MoveSet` | `scripts/battle/move_set.gd` | RefCounted, pure | combo state machine, pose sampling |
| `HitShape` | `scripts/battle/hit_shape.gd` | static | `HitShape.hits(h, origin, forward, p, r) -> bool`, same shapes as ARCHITECTURE 4.1 |
| `Projectiles` | `scripts/battle/projectiles.gd` | RefCounted, pure | engine-side movement and hits of projectiles |
| `CameraRig` | `scripts/battle/camera_rig.gd` | Node3D | camera |
| `Controls` | `scripts/app/controls.gd` | static | InputMap actions, prompts, rebinding |
| `GameData` | `scripts/core/game_data.gd` | static | cached JSON |

`OfficerAI` and `Director` get the `BattleCore` as their `battle` argument. It has: `player, fighters, sim, nav, director, difficulty, time, cfg, campaign, rng`. `Battle` has the same names (UI_CONTRACT) as proxies.
Presentation (Fx, Sfx, Hud, Music, World) is driven by `core.take_events()` (section 8), never called by the core.

## 1. Conventions
- 2D = `Vector2(x, z)`. `yaw` radians, `forward = (sin yaw, cos yaw)`. Teams 0 (player side) and 1 (enemy). Difficulty: `easy normal hard nightmare`.
- Runtime hit dictionaries use the key `"break"` (float) as in the data. In GDScript write `h["break"]`, never `h.break` (`break` is a keyword). Engine also writes `"gbreak"` (same value) and `"guard_break"` (bool, true when break >= 100) for convenience; readers may use any of them. A source that only sets `guard_break: true` (the crowd) counts as break 100.
- `Fighter.take_hit` and `CrowdSim.apply_hit` ignore unknown keys.

## 2. The hit dictionary `h`
Built by `Fighter` from a move hit (data scaled by attack stat, tier, level), consumed by `CrowdSim.apply_hit`, `Fighter.take_hit`, `Projectiles`.
```
shape "arc|circle|line|ring|cone_far", range, arc (half angle, deg), offset, width, inner, from      # geometry, see HitShape
dmg (final, already scaled), knock, launch, stun, stop, ground (bool)
break (float, guard damage in points: a blocked hit takes this much extra from the target's guard bar (100 = full bar); >= 100 breaks the guard at once;
       >= 20 also breaks light armor (armor level 1) of the target when it is not blocked; the crowd breaks shields with any value > 0)
heavy (bool: dmg >= 30 or move id starts with "H"), musou (bool: MU or MF), unblockable (bool)
element "none|fire|ice|lightning|wind|water|poison|light|dark", status "" | "burn|freeze|shock|poison|slow" (a proc, rolled by the engine), crit (bool)
team (attacker team), move (id), src (Fighter or null)
```
Extra optional hit fields in hero data (all optional): `"shake": 0.9` (camera shake at the strike even when nothing is hit), `"punch": 5.0` (FOV kick), `"vfx"` unused, `"sfx": "key"` (impact sound of this hit instead of the default one, played when it connects).
**Planted (delayed) hits** (BattleCore, built 2026-12-23): `"delay": s` (> 0) plants the hit at the instant `t` of the move and resolves it `delay` s later, also after the move has ended or the caster has moved or died; the place and facing are those of the strike. `"at": [x, z]` moves the place (x left, z forward, metres, in the frame of the caster at `t`; default [0, 0]). `"anchor": "world"` is accepted and implied. `"burst_fx"`: one Fx entry or a list, played at the burst. `"burst_sfx"`: {"key","db"?,"pitch"?} played at the burst place. An entry without `at`, `offset` and `pos` plays on the planted place; with `at` / `offset` it is relative to the feet of the caster at `t` (frame x left, y up, z forward), so it stays where it was planted. `"mark": true` draws a `circle_seal` on the place until the burst. `"trigger_marks": R` on any hit: at that instant every own pending mark within R m of the caster bursts at once, nearest first, 0.1 s apart (each pays its own damage once). An officer's planted hit shows a ground warning circle (event `volley` phase `warn`) for the delay. At most 96 planted hits are alive; the oldest is dropped. Soldier and fighter hit shapes are the normal ones (circle with `range`, ring with `inner`, ...) around the planted place.
Negative `knock` pulls the target toward the hit origin (fighters; the crowd depends on `CrowdSim.apply_hit`). On a Fighter a hit with `pull` > 0 ignores its negative `knock` (no double pull).
**Grab and throw** (built 2026-12-23, Xu Chu): `"grab": true` on a hit that lands (result "hit", not armor or block) holds a FIGHTER: it is stunned and stands 1.2 m in front of the holder, facing it, until the `throw` hit of the same move, else until the last hit (`h.hold` is computed by the engine, at least 0.3 s). The hold also ends when the holder leaves its move or dies, or when the victim leaves the stun (the player may dodge out after the stun cancel time, so he is never locked). `"throw": true` on a hit of the holder frees the victim and the hit pushes it with its own `knock` (use a `line` hit in front). Soldiers are only stunned by the grab hit and hit by the throw line. Fields: `Fighter.held_by`, `Fighter.hold(by, secs)`, `Fighter.release_hold()`.

## 3. Hero data extensions (all optional; Zhao Yun's file uses them)
Move fields beyond ARCHITECTURE 4.1: `steer` (bool, movement follows the stick during the move, used by MU), `loop: [t0, t1]` (MU only), `hang` (s, hover at the start of an air move) and `dive` (m/s, fall speed after the hang), `end_on_land` (bool, default true for JL), `tele` (extra wind-up seconds for AI use, default from move weight), `ik` inside a key: `grip_r grip_l aim reach foot_l foot_r pole_l pole_r`.
Move `charge` (hold the heavy key; the player only, an AI officer never holds): `{"t": 0.24, "stages": [0.5, 1.1, 1.8], "moves": ["H1_1", "H1_2", "H1_3"], "walk": 2.0, "armor_stage": 2, "fx": [{"stage": 1, "t": 0, ...fx entry, "sfx"?: {"key","db"}}]}`. When move time reaches `t` and the key is still down, move time stops there (the pose holds) and the fighter walks at `walk` m/s with the stick. Stage n = number of `stages` entries <= seconds held; entering a stage plays the fx entries with `"stage": n` once (an `sfx` object inside an entry is played too). From `armor_stage` the fighter has super armor. On release: stage 0 goes on with the move from `t`; stage n >= 1 starts `moves[n-1]` at t = 0 (chain event). Guard cancels a charge. `Fighter.heavy_held` is set by Battle each frame.
Move `armor`: `false`, `true` (= 1: not interrupted by hits with launch < 8 and stun < 1.0) or `2` (super armor: nothing interrupts, only damage).
Hero `step_shake` (0..1): the camera shakes at each footstep of this fighter within 14 m (0.15 x value, falling with distance).
Hero `boss` block (enemy-only officers; `Fighter.start_boss()` is called by `BattleCore.spawn_officer`): `{"phases": [{"hp": 1.0|0.7|0.35, "moves": [ids], "speed": 1.0, "mu_loops": n, "double": {"H4": {"count": 2, "gap": 0.5}}}], "unblockable": [ids], "openings": [{"move","from","to","armor": false,"dmg_taken": 1.5}], "summon": {"H4": {"t": 0.7, "count": 4, "max_alive": 8, "cooldown": 12.0, "unit": "xiliang_guard"}}}`. Engine rules: the phase follows `hp / hp_max` (phase i is on while hp <= phases[i].hp; events `boss_phase`). `moves` = the ids that presses and combo chains can reach (`MoveSet.allowed`; a move outside the list is never started by the combo graph, `DA`/`MU` also need to be in it; `play_move` ignores the list). `speed` multiplies move time and walk speed. `mu_loops` n > 0: the musou cast ends with `MF` after n loop passes (`MoveSet.mu_loop_cap`). `double`: the strike events (hit or projectile) of that move repeat `count - 1` times, `gap` s apart (the move must still run). `unblockable`: hits of these moves ignore the guard (telegraph kind `unblockable`). `openings`: while the running move time is inside [from, to] the boss has NO armor (also in musou, `armor: false`) and takes `dmg_taken` x damage. `summon`: when the move time passes `t` the engine spawns `count` soldiers of `unit` at 7 m from the boss (mix table `BattleCore.SUMMON_MIX`), at most `max_alive` of its own alive, `cooldown` s between calls (event `summon`, internal). The AI reads `Fighter.boss_info()` (the phase dictionary, `{}` without a boss block) to choose moves. `Fighter.HERO_HP_MAX` 180: `stats.hp` above it is cut (three hero files had 450..600).
Hero fields: `da_run` (bool: heavy while sprinting starts `DA`; default false), `stats.speed` (run speed in m/s, default 6.6), `radius` (body radius, default 0.45 * height).
Move `fx` entries: `{"t","type",...}`. Types that engine handles itself (not passed to `Fx.play`): `trail` (`{"t","dur","style","color"?}`: weapon trail is on from `t` for `dur` seconds, styles `blade heavy musou`, color omitted = style default), `sweep` (`range`), `slam` (`range`), `musou_burst`. Every other type goes to `Fx.play(e, f)`.
Move `sfx` entries: `{"t","key","db"?,"pitch"?}` play at `t` seconds of move time (at the speed of the move). Looped moves repeat them each pass.
Move `projectiles` entries: ARCHITECTURE 4.1 plus `"offset": [x,y,z]` (local to the fighter, default `[0,1.2,0.9]`), `"yaw": deg` (turn from facing), `"interval": s` (slow projectiles repeat the hit, default 0.25), `"status"`, `"element"`.
Weapon tiers: `atk` multiplies dmg, `reach` multiplies shape range/from/offset, `speed` multiplies move speed (time scale and lunge), `element` replaces the hero element when not `none`, `skill` (closed list of ARCHITECTURE 5): `fire ice lightning wind poison` = status proc chance (light 0.2, heavy 0.45, MU/MF 0.8), `lifesteal` 4% of dealt dmg, `musou_gain` x1.5 gauge, `attack_speed` +12% speed, `range` +15% reach, `guard_break` hits get break +1 on heavy, `armor` -15% damage taken and light hits do not interrupt, `critical_ko` 12% crit x1.8, `wave_on_h4` H4 also fires a wave (dmg x0.6), `heal_on_ko` +1.5 hp per soldier KO, +6 per officer KO.

## 4. MoveSet (pure)
```gdscript
class_name MoveSet extends RefCounted
const MU_MIN := 1.0
var cur := ""; var t := 0.0; var queued := ""; var time_scale := 1.0; var mu_hold := false; var finishing := false
func setup(hero: Dictionary) -> void                 # normalizes hero.moves, guard_pose
func has(id: String) -> bool
func busy() -> bool
func press(kind: String) -> void                      # "light"|"heavy" on the ground: start L1/H1 or queue
func press_air(kind: String) -> void                  # JL / JH
func start(id: String) -> Array                       # returns events at t = 0
func musou_begin() -> Array; func musou_release(); func stop()
func advance(dt: float) -> Array                      # events, see below. Handles queue, cancel window, loop, MF chain, end
func info(id: String) -> Dictionary                   # {"dur","cancel","first_hit","last_hit","reach","dmg","hits","heavy","armor","lunge","gbreak","launch","proj","dist"}
func last_hit_t() -> float; func in_recovery() -> bool    # t >= last hit
```
Charge: `heavy_held`, `charging`, `charge_h`, `charge_stage` members. Not built (no data uses them): projectile `fuse`, hit `grab`/`throw`, projectile `return_after`.
More move fields (2026-12-23): `lunge_t: [t0, t1]` or a list of windows `[[t0, t1], [t2, t3]]` (lunge m/s only inside the windows instead of 0..last hit), `lunge_yaw` (deg, positive = toward the left: the lunge direction is the facing turned by it), `lunge_path: [[t0, t1, speed_mps], ...]` (signed segments along the facing, negative = backward; replaces `lunge` and `lunge_t` when present), `invuln: [t0, t1]` (invulnerable in this move time window), `armor_win: [t0, t1]` (with `armor` the armor holds only inside the window), `freeze: [{"t","dur","fx":[...]}]` (at move time t the world, caster included, runs at 2 percent speed for `dur` real seconds; the entry's fx play at once; the camera is not slowed). Hit fields: `yaw` (deg, positive = toward the left: turns the hit direction around the attacker), `pull` (metres: fighters are moved toward the attacker over about 0.25 s and stop 1 m in front of the origin; also passed to `CrowdSim.apply_hit` in `h`), `knock` 0 pushes nothing. Hero fields: `guard_counter` {"move":"H1","from":0.14,"dmg":0.8,"cooldown":1.5} (a blocked, non-breaking blow starts that move at move time `from`), `rage` {"steps":[[0.6,1.2],[0.3,1.4]],"glow":"#ff4a3a"} (outgoing damage multiplier by hp fraction, the last step that applies wins; `Fighter.rage_level` 0..2 goes to the body).
`advance` events: `{"type":"hit","h":Dictionary(raw normalized hit),"index":int,"last":bool,"move":id}`, `{"type":"fx","e":Dictionary}`, `{"type":"sfx","e":Dictionary}`, `{"type":"proj","p":Dictionary}`, `{"type":"trail","on":bool,"style":String,"color":String}`, `{"type":"end","move":id}`, `{"type":"chain","from":id,"move":id}` (a new move started from the queue or MU -> MF).
Pose sampling is NOT in MoveSet: `FighterBody` calls `PoseMath.joints(hero.moves[move_id].keys, move_t, guard_pose)` (factory, docs/factory/POSE.md). MU runs `t` back from `loop[1]` to `loop[0]` while held. Loop window is `(loop[0], loop[1]]`: an fx, sfx, hit or projectile exactly at `loop[0]` fires once, and repeats only if the data also puts it at `loop[1]` (put repeating events at `loop[1]` or inside the window). A move without `hits` but with `projectiles` counts the projectile `t` in `first_hit` and `last_hit`. Musou rules (ARCHITECTURE 3) are in `MoveSet`/`Fighter`: `MU_MIN` 1.0 s, release or empty bar starts `MF`.

## 5. Fighter
```gdscript
class_name Fighter extends Node3D
signal defeated(f: Fighter); signal strike_started(f: Fighter, move_id: String); signal took_hit(f: Fighter, amount: float, result: String)
# contract fields (ARCHITECTURE): data weapon tier team hp hp_max gauge yaw player officer_id
# more fields (read-only for others unless marked W):
var level := 1.0; var moves: MoveSet; var body: FighterBody (null in gdsim); var nav: NavMap (W, Battle sets)
var boss := false (W); var kind := "" (AI kind, W); var display_name := ""
var phase := "idle"          # idle run attack guard dodge hit down getup air musou dead
var move_id := ""; var move_t := 0.0; var move_dur := 0.0
var guarding := false; var face_dir := Vector2.ZERO (W by AI); var lock_target: Fighter = null (W by Battle, player aim assist)
var statuses := {}           # id -> seconds left (0 = until removed): burn freeze shock poison slow stun atk_up ... armor
var guard_hp := 100.0; var radius := 0.45; var vy := 0.0; var speed := 0.0   # horizontal speed, smoothed
var dmg_in := 1.0 (W)        # damage taken multiplier (difficulty: easy 0.6, normal 0.85, hard 1.0, nightmare 1.35, table `DIFF` in battle_core.gd; the only knob of soldier damage); officers get scale_hp(m); `boss_cap` (Vector2, fractions of hp_max, set by BattleCore on the player = `BOSS_CAP` (0.25, 0.45) x dmg_in / 0.85): one hit of a boss takes at most 25 % (a musou hit 45 %) of the player's max hp on normal
var tele_scale := 1.0 (W)    # AI wind-up multiplier (difficulty); tele_left = seconds of wind-up hold left (0 when none)
var uid := 0 (W: core)       # unique number; var hero_id, display_name, element, skill, level, state (Fighter.St), scripted ("" | "win" | "intro")
func setup(hero_id: String, weapon_tier: int, team_: int, level := 1.0) -> void
func command(move: Vector3, guard: bool, musou_held: bool) -> void    # every frame
func press(kind: String) -> void      # "light" "heavy" "jump" "dodge" "musou"; stored in an input buffer (0.3 s), used in tick
func tick(dt: float) -> void          # all logic; fills events
func take_events() -> Array           # returns and clears the outbox (section 5.1)
func take_hit(h: Dictionary, from: Vector2, src: Node) -> String   # "", "block", "armor", "hit", "launch", "break"
func pos2() -> Vector2; func forward2() -> Vector2; func vel2() -> Vector2
func alive() -> bool; func can_act() -> bool; func invulnerable() -> bool; func airborne() -> bool
func recover_left() -> float          # seconds until FREE (not in a move, reaction, knockdown); 0 if free
func strike_window() -> Vector2       # (first hit t, last hit t) of the running move, else (-1,-1)
func next_hit_in() -> float           # seconds until the next hit of the running move, INF if none
func move_info(id: String) -> Dictionary    # = moves.info(id) with the weapon scale applied
func face_toward(p: Vector2) -> void  # instant turn (only when can_act and not in a move)
func scale_hp(m: float) -> void; func heal(x: float) -> void; func add_gauge(x: float) -> void
func on_dealt(h: Dictionary, soldiers: int, fighters: int, kos: int, officer_kos: int) -> void   # core calls it after a hit: gauge, lifesteal, heal_on_ko
func build_body() -> void; func set_tier(i: int) -> void; func removable() -> bool; func grant_invulnerable(secs: float) -> void; func in_musou() -> bool
func fx_anchor(name: String) -> Vector3; func fx_trails() -> Array; func fx_ghost_mesh() -> Mesh   # docs/FX_CATALOG.md section 3 (body is asked first)
func apply_status(id: String, secs: float, power := 1.0) -> bool
func push(d: Vector2) -> void         # moves the fighter by d metres now (soft collision, from BattleCore; clamped by the nav map)
func play_move(id: String) -> bool    # starts a move at once from any state (tools, tests, harness); air moves start 2.2 m up
# Director / Battle writable fields: hp_floor (fraction of hp_max), shield (bool: no damage, a spark), protect (bool: cannot be hit or targeted),
# dmg_out, speed_mult, reach_mult (buff multipliers, default 1), heavy_held (bool, the player's heavy key), lod_level (Battle sets it)
```
Rules in short (all numbers live in `fighter.gd` constants, tuned from the present `hero.gd`):
- States: FREE, MOVE, DODGE (0.42 s, invulnerable the first 0.34 s player, 0.26 s officers), REACT (flinch), STUN (guard break, freeze, shock), LAUNCH (airborne after a launch), DOWN, GETUP (0.5 s invulnerable), DEAD.
- Never locked: reaction 0.2..0.7 s; after a player reaction 0.45 s of grace; dodge (and musou if full) cancels REACT after 0.22 s and GETUP at once; guard cancels REACT after 0.3 s; launched player can air-recover with dodge after 0.3 s; at most 3 reactions in 2.5 s, then 1.2 s of armor; freeze max 0.7 s on the player, status immunity 3 s after; juggle limit 5 launches.
- Officer fairness: a non-player fighter holds the first pose of a combo start for a telegraph time (light 0.30 s, heavy 0.45 s, MU/MF 0.6 s, scaled by `tele_scale`; continuing a combo 0.10 s), emits a `telegraph` event, and may turn slowly while holding. Player moves have no hold.
- Guard: blocks the front (dot > -0.1), strafes at 1.9 m/s, `guard_hp` 100 drains with blocked damage, regenerates after 1 s, break at 0 or when `h.break > 0` (STUN 0.9 s). First 0.15 s of guarding = perfect guard (no cost, +gauge, event `perfect`).
- Musou: needs `gauge >= 100`, `press("musou")`, hold `musou_held` to continue, drain 20 per second, 1.0 s minimum, ends with `MF`, leftover stays. Invulnerable for the player, super armor for officers.

### 5.1 Fighter events (outbox, drained by BattleCore)
`{"type":"hit","h","origin":Vector2,"forward":Vector2,"move","index","last"}` strike to resolve. `{"type":"proj","p","origin":Vector3,"dir":Vector2}`. `{"type":"fx","e"}`, `{"type":"sfx","e"}` (from the move). `{"type":"move_start","move"}`, `{"type":"move_end","move"}`. `{"type":"telegraph","move","time","kind":"light|heavy|unblockable|musou"}`. `{"type":"jump"}`, `{"type":"land","power"}`, `{"type":"dodge","dir":Vector3}`, `{"type":"step","speed"}`, `{"type":"guard_break"}`, `{"type":"perfect"}`, `{"type":"launched"}`, `{"type":"knockdown"}`, `{"type":"getup"}`, `{"type":"recover"}` (air recovery), `{"type":"status","id","on":bool}`, `{"type":"musou_start"}`, `{"type":"musou_finisher"}` (MF began), `{"type":"musou_end"}`, `{"type":"dot","id","amount"}`, `{"type":"heal","amount"}`, `{"type":"defeat"}`, `{"type":"chain_shock","pos":Vector2,"dmg"}`.

## 6. FighterBody (owner: factory; view only)
```gdscript
class_name FighterBody extends Node3D
func setup(hero: Dictionary, weapon: Dictionary, tier: int) -> void   # builds mesh, rig, weapon, cloth
func pose(v: Dictionary, dt: float) -> void       # Fighter calls this every frame with ONE persistent state dictionary (see below); the old tick(dt, s) stays inside the body
func tip() -> Vector3; func base() -> Vector3; func hand() -> Vector3; func chest() -> Vector3    # world positions (weapon tip/base for trail, effects, projectile origin)
func set_tier(tier: int) -> void
```
State dictionary `v` of `pose(v, dt)` (since 2026-12-23, agreed with factory; Fighter writes it, `rotation.y = yaw` and `position` are set by Fighter on itself, the body is a child at the origin). Keys: `mode` (free move guard react dodge air launch down getup stun dead win intro), `move` (id, "" when none; during an AI wind-up hold `t` is 0), `t` (seconds inside the move), `move_dur`, `speed`, `run_speed`, `vel` (Vector3), `airborne`, `grounded`, `vy`, `phase` (gait), `guard`, `block` (1 at a block, decays in 0.22 s), `dodge` (s into the dodge, -1), `dodge_dur`, `dodge_dir`, `react` (s since a reaction began, -1), `react_kind` (hit launch break stun), `react_dir` (Vector2: x = attacker on the physical right (-X at yaw 0), y = in front), `react_side`, `down`, `getup` (s, -1 when none), `dead`, `dead_t`, `hurt` (0..1), `flash`, `trail` (String style or ""), `trail_info` (Dictionary entry, color), `musou` (bool), `rage` (0..2), `face` ("" rage pain), `statuses`, `armor_glow`, `tele`, `fade`, `win`, `scripted`. Optional body calls Fighter makes (guarded): `set_lod(0..2)`, `bone_pos("chest"|"head")`, `weapon_tip(i)`, `weapon_base(i)`, `hand_pos("r"|"l")`, `fx_trails()`, `fx_ghost_mesh()`, `set_tier(i)`. The table below is the older `tick` dictionary, kept for reference (the body translates `v` into it):
| key | type | meaning |
|---|---|---|
| `mode` | String | `free move guard react dodge air launch down getup stun dead win intro` |
| `t`, `dur` | float | time in the mode, planned length (0 = open) |
| `speed`, `run_speed` | float | horizontal speed now, hero top speed (gait scale, as `speed / RUN`) |
| `phase` | float | gait phase radians, advanced by Fighter exactly as `hero.gd` `_phase` (guard strafe uses `speed * 3.0`) so legs and footsteps agree |
| `vy`, `grounded` | float, bool | vertical speed; feet on the ground |
| `move_id`, `move_t` | String, float | in mode `move`: the body samples `PoseMath.joints(hero.moves[move_id].keys, move_t, guard_pose)`. While an AI fighter holds a telegraph, `move_t` stays at 0. Smoothing rate 45 (as `hero.gd`). |
| `react`, `react_side` | Vector2, float | hit direction in hero space (x right, y front) and alternating side, as `hero.gd` |
| `block_t` | float | 0..1, 1 at the instant of a block, decays in 0.22 s |
| `dodge_dir` | Vector3 | dodge direction |
| `trail` | Dictionary | `{"on": bool, "style": "blade|heavy|musou|...", "color": "", "entry": the whole `trail` fx entry}` (give `entry` to `SwordTrail.apply_entry`); light glow at the tip as `hero.gd` `_update_trail`. The dictionary is reused, do not keep it |
| `flash` | float | hurt flash 0..1 (= `hurt_t * 0.9`) |
| `statuses` | Dictionary | same as `Fighter.statuses` (tint, ice shell) |
| `armor_glow` | float | 0..1 pulse while super armor holds a hit |
| `tele` | float | 0..1 telegraph glow of the weapon while winding up |
| `fade` | float | 1 -> 0 after defeat (dissolve); Battle frees the Fighter at 0 |
| `win` | bool | victory pose |
Default trail colors per style must equal the present `hero.gd` values (blade (0.55,0.75,1.0), heavy (1.0,0.68,0.32), musou (1.0,0.5,0.16), energies 2.2 / 4.5 / 6.0).

## 7. CrowdSim and Director use (engine side)
- `Battle` calls every frame: `sim.set_view(cam_pos2, cam_forward2)`, `sim.step(dt, fighters)`; per event see `reports/ai.md` 3.1.
- `strike` -> `target.take_hit(h, pos, null)` with `h` from the event (`break` from `guard_break`). KO count = `sim.kos` delta around `apply_hit` (player kills; fire hazard kills count for the side only). The damage the player takes (`damage_taken`, Director `player_hit`) comes from the `took_hit` signal of the player Fighter, so officers, projectiles, soldiers and fire all count once. `shot`/`volley` -> presentation event, damage arrives as `strike`.
- Engine calls `sim.notify("musou", {team,pos,radius})` at each musou start, `sim.notify("officer_defeated", {team,pos,id})`, `director.notify(...)` with the names in `reports/ai.md` 6.
- `director.drain()` commands are executed by `BattleCore`: spawn_officer (extra def keys: hp_mult, hp_floor|min_hp_pct, shield, protect, skip_if_player), retreat (protect, heal_to), ally_order (OfficerAI.order: hold goto follow), fire_attack (dps, id, credit "player" counts KOs for the player), fire_stop, buff (dmg speed reach on the team or `who`; the crowd gets `sim.notify("buff")`), grant (hp, gauge as fractions), officer_set (hp_floor shield protect goal), return; or turned into presentation events: say, message, weather (only the given keys), music, camera (pos or focus), open_gate (open, style), fire_node, raise_wall, stealth, duel (Hud.on_command if it exists). `duel {a,b,center,radius,bare,on}`: both fighters are put in a ring (radius 14 by default) and face each other, other officers wait, crowd strikes on the duelists do nothing, `bare` gives x1.25 damage dealt and x1.2 taken (`duel_out`/`duel_in`), `on:false` or the death of one duelist ends it (`sim.notify("duel", {on,center,radius})`, banner event). `stealth` is forwarded to `sim.notify("stealth", cmd)` and to the Hud as an event. `carry` is Director-only. Notify to the Director: kill, ko_count, officer_dead, fighter_dead, player_dead, player_hit, enter, musou. `spawn_officer` command: `{"type":"spawn_officer","id","hero","generic":{},"team","pos":Vector2,"level","ai","boss","lines":{}}`.
- Engine requests from ai (small): none beyond `reports/ai.md`. Projectiles use `apply_hit` with shape `line` (fast) or `circle` (slow, interval).

## 8. BattleCore and Battle
```gdscript
class_name BattleCore extends RefCounted
var cfg: Dictionary; var campaign: Dictionary; var difficulty := "normal"; var time := 0.0
var fighters: Array[Fighter]; var player: Fighter; var sim: CrowdSim; var nav: NavMap; var director: Director; var projectiles: Projectiles
var kos := 0; var chain := 0; var chain_t := 0.0; var best_chain := 0; var damage_taken := 0.0; var officer_kos := 0
var rng := RandomNumberGenerator.new(); var result := {}; var done := false
func setup(cfg: Dictionary, campaign_override := {}) -> void       # builds nav, sim, fighters (no scene), director, all at once (gdsim)
func begin(cfg: Dictionary, campaign_override := {}) -> void       # the same in small steps: begin() once ...
func build_step() -> bool                                          # ... then one call per frame (nav, player, crowd, director, one officer each); true = complete
func player_input(move: Vector3, guard: bool, musou_held: bool) -> void
func tick(dt: float) -> void                                       # one frame, section 8.2
func take_events() -> Array                                        # presentation outbox
func spawn_officer(def: Dictionary) -> Fighter
func finish(victory: bool) -> void                                 # builds result, sets done
```
`Battle` (UI_CONTRACT section 1): `setup(cfg)`, `prepare_step() -> float` (9 steps, about 10 ms each: begin, core build, World create, World build slices, crowd view, fx+sfx, fighters, bodies of officers that arrive by event (`core.event_bodies()`, `Fighter.prebuild_body`), rig+hud; `_ready` finishes the rest if App did not call it). After the last step Battle runs a warm-up of 10 frames (view, fx and camera drawn, core NOT ticked, HUD layer hidden, music and start sound held back) and then emits `warmed`; `battle.warm_done` is true afterwards. App must keep the loading cover until `warm_done` and only then fade in. `phase_us` and `core.perf` hold per-phase times, `finished(result)`, `pause_requested()`, `on_pause(p)`; members `player fighters kos chain chain_t elapsed lock_target director campaign cfg nav sim fx sfx hud music world rig core`.
`cfg` extras for tools: `bot` (true: `BattleBot` plays the player), `immortal` (the bot never falls under 40 % hp), `no_intro`. `Battle.hands_off` (true: Battle gives no input at all, the harness calls `core.player_input` itself). Harness: `next/game/tests/autoplay.gd` (see the header of the file); `tools/godot.sh next/game --headless --quit-after N --script res://tests/autoplay.gd -- --campaign=<id> --hero=<id> --seconds=N [--speed=8] [--immortal|--defeat|--moves] [--shots=<dir>]`.
`cfg` extras (all optional): `level` (int 1-30; Battle calls `Fighter.setup(hero, tier, 0, Profile.level_scale(level))`), `seed`, `settings` (dict, tests only; Battle normally reads `Profile.setting`), `no_intro` (bool).
### 8.1 Presentation events (`core.take_events()`), all dictionaries with `type`
`fighter_added {f}` (Battle builds the body and adds the node when it has no parent), `fighter_removed {f}` (queue_free), `hit_fx {pos,dir,heavy,element,launch}` -> `Fx.hit_fx` (+ `Fx.launch` when launch >= 5), `block {pos,dir}`, `hurt {pos,dir,amount}`, `armor {pos}`, `sweep {pos,dir,range}`, `slam {pos,range}`, `burst {pos}`, `launch {pos}`, `land {pos,power}`, `dodge {pos,dir}`, `step {pos,speed}`, `shake {amount}`, `punch {deg}`, `sfx {key,db,pitch,pos?}` (`pos` present = `Sfx.play_at`, else `Sfx.play`), `fx {e,f}` (-> `Fx.play`; `f` may be null), `projectile {op:"spawn|end",item,hit}` (see section 9), `musou_start {f}`, `musou_stop {f}`, `finisher {f}`, `telegraph {f,kind,time}` (-> `Fx.warn`), `status {f,id,on}` (-> `Fx.status(f,id,0)` / `status_off`), `defeat {f}`, `ko {n,pos}` (kills of the player only; `director.notify("kill")` counts all), `officer_down {f}`, `boss_phase {f,index}` (a boss entered the next phase: the core also sends a `fx` ring, `shake` and the `officer_roar` sound; the Hud may show a banner), `message {text,kind}`, `banner {title,sub,kind}`, `say {speaker,text,time}`, `hurt_from {pos}`, `weather {kind}`, `music {track}`, `open_gate {id}`, `fire {pos,radius,on}`, `intro {f,secs}` (officer introduction), `camera {mode:"cut",time,pos?|focus?}`, `volley {phase:"warn|land",pos,radius,delay,count,dmg}`, `warn {pos}`, `ending {victory,reason}`, `finished {result}`. Hit-stop and slow motion are applied inside the core: `core.g` is the game time step of the last tick (pass it to `Fx.tick`, `CrowdView.sync`); `core.stopped()` is true during hit-stop.
### 8.2 Frame order (`BattleCore.tick(dt)`)
1. clamp dt, hit-stop scale `g`, time. 2. `director.tick`, drain commands. 3. AI: `OfficerAI.think` for each AI fighter. 4. `Fighter.tick(g)` for all, drain events, resolve strikes (soldiers `apply_hit`, fighters `take_hit`), spawn projectiles. 5. Soft collisions of fighters with each other and `nav.clamp_pos`. 6. `Projectiles.step`. 7. `sim.step(g, fighters)`, resolve events. 8. Hazards (fire zones), statuses spread. 9. KO chain, gauge, morale notifications. 10. Win/lose check (`director.state`, player dead, timer). Heavy work only when needed (no per-frame allocation in loops over soldiers; fighters <= 8).
Battle (view) per frame: input -> `core.player_input`, `core.tick`, events -> Fx/Sfx/Hud/CameraRig, `view.sync`, `rig.update`, `hud.feed`, `music.set_intensity`.

## 9. Projectiles
```gdscript
class_name Projectiles extends RefCounted
var items: Array[Dictionary]     # live ones: id, vid (view id, -1 before spawn), kind, team, src, pos: Vector3, dir3: Vector3, radius, color, element, ...
func spawn(p: Dictionary, team: int, src: Fighter, origin: Vector3, dir: Vector2, h: Dictionary) -> int   # p = move projectile entry, h = finished hit dict
func visual(kind: String, from: Vector3, to: Vector3, flight: float, color := "") -> int                 # damage-free arrow for sim `shot` events
func step(dt: float, core) -> Array      # core = BattleCore; calls core.resolve_strike(h, origin, fwd, src, team, skip) -> int; returns events {"type":"projectile","op":"spawn|end","item","hit"}
func clear() -> Array
```
View side (Battle -> Fx): on `spawn` call `Fx.projectile(p, f) -> int` and store it in `item["vid"]`; every frame `Fx.projectile_move(vid, item.pos, item.dir3)`; on `end` call `Fx.projectile_end(vid, hit)`. `f` may be null (soldier arrows). Fast projectiles (>= 12 m/s) hit along the whole path of each frame (shape `line`), slow ones hit with a `circle`, piercing slow ones repeat each `interval` seconds. Kinds and defaults: `Projectiles.KINDS`.

## 10. CameraRig
```gdscript
class_name CameraRig extends Node3D           # child Camera3D "cam"
var yaw: float; var pitch: float; var cam: Camera3D
func setup(core_nav) -> void
func look(dx: float, dy: float) -> void      # pixel-like mouse delta (Profile cam_sens applied inside)
func stick(v: Vector2, dt: float) -> void    # right stick or arrow keys
func recenter(yaw_target: float) -> void
func update(dt: float, focus: Vector3, state: Dictionary) -> void   # state: musou bool, lock Fighter, intro Fighter, finisher bool, hit-stop bool
func shake(a: float); func punch(deg: float); func intro(f: Fighter, secs: float); func finisher(f: Fighter, secs: float)
func cut(pos: Vector3, secs: float)          # shot of a ground point (Director "camera" with pos): 16 m away on the hero side, 6 m up, pulled in by walls
# numbers: DIST_NORMAL 4.4 m, CAM_UP 0.12 m, fov 62, pitch -0.40 (lock -0.34): the hero's chest stands at about 58 % of the picture height; a camera spot must be free of nav blockers within CAM_MARGIN 1.1 m (`_spot_ok`: line_clear + nav.is_free)
func apply_settings(s: Dictionary) -> void   # cam_sens_x cam_sens_y invert_x invert_y shake
```
## 11. Controls (static, `scripts/app/controls.gd`)
Actions registered in `InputMap` by `Controls.setup()` (idempotent): `move_left move_right move_forward move_back cam_left cam_right cam_up cam_down light heavy musou jump guard dodge face lock pause`. Defaults ARCHITECTURE 3 (musou L / B). Functions: `setup()`, `move_vector() -> Vector2`, `look_vector() -> Vector2`, `device() -> String` (`kbm|xbox|ps|switch`), `note_event(e: InputEvent)`, `prompt(action: String) -> String` (text for the active device), `bindings() -> Dictionary` (saveable), `load_bindings(d)`, `rebind(action, event, slot := 0)`, `reset(action := "")`, `actions() -> Array[String]`, `conflicts(event) -> String`.

## 12. GameData
`hero(id) weapon(id) campaign(id) hero_ids(kingdom := "") campaign_ids() v3(a) color(s, palette := {})` as ARCHITECTURE 7. Extra: `GameData.index() -> Dictionary` (the parsed `data/index.json`), `GameData.kingdom_of(id) -> String`, `GameData.reload()`, `static var root := "res://"` (gdsim may point it elsewhere). Missing files return `{}` and print one warning; never crash.

# ai lead: interfaces and notes (owner: ai). Read this before you call CrowdSim, NavMap, OfficerAI or Director.

Files: `scripts/battle/{crowd_sim,nav_map,officer_ai,director,crowd_anim,crowd_view}.gd`, `shaders/crowd*`.
Old `scripts/crowd_*.gd` move into `scripts/battle/` (same class names, new API). The old sim is kept only as
`tools/check/tests/old_crowd_sim.gd` (class OldCrowdSim) for the before/after comparison.

## 1. Coordinates and conventions
- Map is centred on the origin: x in [-size.x/2, size.x/2], z in [-size.y/2, size.y/2]. 2D = Vector2(x, z). yaw: forward = (sin yaw, cos yaw).
- Teams: 0 = player side, 1 = enemy. Kinds: `CrowdSim.K.SPEAR=0, SWORD=1 (sword and shield), ARCHER=2, CAPTAIN=3`.
- Difficulty strings: easy, normal, hard, nightmare.

## 2. What the sim needs from a Fighter (duck typed, mocks allowed in gdsim)
Present in the contract: `team, player, hp, hp_max, gauge, yaw, officer_id, data`, `pos2()`, `forward2()`, `alive()`, `can_act()`, `invulnerable()`.
**Requested additions for `engine` (all read-only for the AI):**
- `var phase: String` : one of `idle run attack guard dodge hit down getup air musou dead`.
- `var move_id: String`, `var move_t: float`, `var move_dur: float` (0 when no move), `func recover_left() -> float` (seconds until it can act again; 0 if it can act).
- `func vel2() -> Vector2`, `var guarding: bool`, `var face_dir: Vector2` (AI writes it: non-zero = turn toward this, zero = face the movement).
- `func strike_window() -> Vector2` : (t of first hit, t of last hit) of the move that is running, else (-1, -1).
- `moves` are read from `f.data.moves[id]` (JSON of ARCHITECTURE 4.1). OfficerAI reads `hits[].range/arc/shape/dmg`, `dur`, `cancel`, `light`, `heavy`, `lunge`.
- Musou state for the sim: `f.phase == "musou"` (the sim panics nearby enemies by itself, and also gets `sim.notify("musou", ...)`).

## 3. CrowdSim public API
```gdscript
func setup(cfg: Dictionary, nav: NavMap, seed_value: int) -> void
# cfg: {"campaign": <campaign dict: soldiers, bases, start, map>, "difficulty": "normal", "reserve": 60 (extra slots for reinforcements),
#       "looks": {"0": 0, "1": 1} (army look index per team, factory defines the list)}
func step(dt: float, fighters: Array) -> Array          # fighters: every Fighter of both teams, including the player. Returns events (below)
func apply_hit(team: int, origin: Vector2, forward: Vector2, h: Dictionary) -> PackedVector3Array  # team = team of the ATTACKER; returns hit points (x, y+1.1, z)
func write_transform(i: int, b: PackedFloat32Array, o: int) -> void
func set_view(pos: Vector2, forward: Vector2, half_fov_deg := 42.0) -> void   # camera, every frame; used for off-screen warnings
func set_pressure(p: float) -> void            # Director: 0 rest .. 1 peak; scales attack rate (never the 0.45 s windup floor)
func set_bases(bases: Array) -> void           # [{id, pos: Vector2, radius, owner: -1|0|1}] Director updates it when the owner changes
func order_team(team: int, order: String, params := {}) -> void
func notify(event: String, info: Dictionary) -> void  # "musou" {team,pos,radius}, "officer_defeated" {team,pos,id}, "base_captured" {id,team}, "morale" {team,delta}, "call" {team,pos,count,target}
func spawn_wave(team: int, pos: Vector2, count: int, opts := {}) -> int   # opts: mix {spear,sword,archer,captain}, order, base, spread, look. Returns count spawned
func count(team: int, kind := -1) -> int ; func count_in_circle(team: int, c: Vector2, r: float, kind := -1) -> int
func nearest_soldier(team: int, p: Vector2, r: float) -> int ; func stats() -> Dictionary   # telemetry for gdsim
var n: int (slots), kos: int, morale: PackedFloat32Array (index = team, 0..1), pressure: float
```
Flat arrays for the view (read only): `active, team, kind, look, state, act, timer, dur, pos, vel, y, vy, yaw, pitch, hp, phase, flash, seed_v, shield, held (weapon raised)`.

### 3.1 Events returned by step() (Array of Dictionary, all have "type", "pos": Vector2, "dir": Vector2, "i": soldier index)
| type | extra keys | meaning / engine action |
|---|---|---|
| `windup` | kind, dur, target | a soldier starts a readable attack; sfx cue (war cry), optional marker |
| `warn` | kind | an attacker outside the camera view starts its wind-up: play a directional warning sound and show a HUD arrow |
| `strike` | target (Fighter), dmg, knock, launch, stun, kind, reach, arc, guard_break (bool), unblockable | the melee blow lands at this instant if geometry is right; engine calls `target.take_hit(h, from, null)` (guard and dodge are checked by Fighter) |
| `shot` | target, dmg, to: Vector2, flight: float, speed | an arrow flies from pos to `to`; Fx draws it. The sim sends a `strike` of kind `arrow` at `flight` seconds later if the target did not leave the spot |
| `volley` | pos (centre), radius, delay, count, phase: `"warn"`/`"land"`, dmg | ground warning circle for `delay` seconds, then `"land"` where arrows hit. Damage comes as `strike` events of kind `volley` |
| `block` | kind | a shield soldier blocked a hit: spark sfx |
| `shield_break` | | a heavy hit broke a shield |
| `death` | team, kind, by_player: bool, launch | a soldier died. Engine counts KO via `sim.kos` |
| `panic` | team, count | a group routs: shout sfx |
| `cheer` | team | group cheer after a win |
| `call` | team | an officer or captain called troops |
| `order` | team, order | a squad changed its order (debug, HUD) |

`h` (hit dictionary for strike/apply_hit): the move-hit keys of ARCHITECTURE 4.1 (`dmg, knock, launch, stun, stop, ground, break, shape, range, arc, width, inner, offset, from`) plus optional `heavy: bool`, `musou: bool`.
Shield rule: a front hit is blocked if `break == 0 and not musou and launch == 0 and dmg < 17`. A hit that is not blockable breaks the shield (stagger 1.1 s).
Shapes supported by `apply_hit`: arc, circle, line, ring, cone_far (same meaning as the move data).

## 4. NavMap
`build(map)`: reads `map.size` ([x, z], centred), `map.nav` = `{"circles": [[x, z, r], ...], "segments": [[x0, z0, x1, z1, thickness], ...], "rects": [[cx, cz, hx, hz, yaw_deg]]}`; if `nav` is missing it derives obstacles from `map.walls` (polylines of [x, z], optional id and `gate`) and from `map.props`/`landmarks` entries that have `"solid": true` and `"r"` (radius).
`clamp_pos(p, r)`, `free(p, r)`, `line_clear(a, b)`, `dir_to(from, goal)` (flow field when the straight line is blocked, else a straight direction), plus `set_gate(id, open)` and `register_goal(id, pos)` (long-lived fields for bases and rally points, built in small slices per frame).

## 5. OfficerAI
`setup(f: Fighter, kind: String, battle)`, `think(dt)`. Uses `battle.player`, `battle.fighters`, `battle.sim`, `battle.nav`, `battle.director`, `battle.difficulty`.
kinds: duelist, charger, guardian, ranger, tactician, coward. It only calls `f.command()` and `f.press()` and writes `f.face_dir`.

## 6. Director
Logic only: it never touches nodes. It reads `battle.player`, `battle.fighters`, `battle.sim`, `battle.time`, `battle.difficulty`, and emits **commands**:
`director.drain() -> Array` of `{"type": "say|message|spawn_officer|open_gate|weather|music|camera|fire_attack|retreat|intensity|ally_order", ...}`. Battle executes them (HUD, Fx, World, Music).
State for the HUD: `objectives` (Array of `{id, text, done, main, progress, count, active}`), `bases` (Array of `{id, name, pos, radius, owner, progress, captain_alive}`), `morale: [m0, m1]`, `time_left` (-1 if no timer), `state` (`playing|victory|defeat`), `reason`.
`result(stats) -> Dictionary` returns `{victory, rank, xp, gold, objectives}` merged by Battle with kos/time/damage.
Battle calls `director.notify(event, info)` with: `kill` {kind}, `officer_dead` {id,team}, `fighter_dead` {f}, `player_hit` {amount}, `base_entered`, `enter` {area}, `ko_count` {n}.

## 7. Sim to view contract (CrowdAnim / CrowdView read these flat arrays; they never write them)
`enum S {OFF, IDLE, MOVE, ENGAGE, WINDUP, STRIKE, RECOVER, BLOCK, DRAW, SHOOT, HIT, STAGGER, AIR, DOWN, GETUP, DEAD, PANIC, CHEER}`; `enum K {SPEAR, SWORD, ARCHER, CAPTAIN}`.
- A slot has a FIXED team, kind, look for its whole life (reinforcements reuse free slots of the same group). `sim.groups: Array[Dictionary]` = `{team, look, kind, slots: PackedInt32Array}`; the view makes one set of MultiMeshes (3 LODs + shadow sets) for each group, capacity = slots.size(). `sim.active[i]` (PackedByteArray) is 0 for OFF slots (not drawn).
- Per slot: `state, act, timer, dur, pos (Vector2), vel (Vector2), y, vy, yaw, pitch, phase (gait 0..TAU), flash (0..1 hit flash), seed_v (0..1), hp, shield (0..1 shield raised)`.
- `timer` = seconds in the current state; `dur` = planned length of the state in seconds (0 if open ended). Clips for WINDUP, STRIKE, RECOVER, DRAW, SHOOT, HIT, STAGGER, GETUP are played as `timer / dur` of the clip, so the clip length scales to the real duration.
- `act` variants:
  - WINDUP/STRIKE/RECOVER: SPEAR 0 thrust, 1 low sweep. SWORD 0 cut right, 1 cut left, 2 overhead, 3 shield bash. CAPTAIN 0 cut right, 1 overhead, 2 lunge slash, 3 spin sweep, 4 command (raises the blade, calls troops, no damage). ARCHER: DRAW/SHOOT 0 direct shot, 1 volley (aims up 50 degrees).
  - HIT: 0 from front, 1 from back, 2 from left, 3 from right (relative to yaw), 4 heavy stagger. DEAD/AIR/DOWN: 0 fall back, 1 face down, 2 knees then side, 3 spin and fall. CHEER: 0 weapon up, 1 shout. MOVE: 0 normal, 1 shield wall advance (shield up, small steps), 2 crouch (archer retreat), 3 charge (captain, blade back).
- State to clip family: IDLE alert stance with weight shift (not a statue); MOVE walk/run/strafe chosen by `vel` length and the angle between `vel` and facing (strafe when it is sideways); ENGAGE = small combat steps/strafe/feint (same locomotion clips with the combat stance); BLOCK shield up (raise, hold, impact), STAGGER (shield broken or heavy hit, long), PANIC (run with arms up, no weapon aim), CHEER.
- Look indices come from the army list of `factory`. Both teams must read at a glance from 40 m: look colours plus a per-group team accent (rim colour uniform).

## 8. Changes after the first build (2026-12-23, truth over the sections above)
- NavMap has `is_free(p, r)`, not `free` (Object.free clash). Also `set_break(id)`, `disable_segments(idx)`, `nearest_free(p, r)`, `random_free(rng, c, r_min, r_max, r)`, `edge_dist(p)`, `speed_at(p)` (shallow water 0.6), `register_goal(id, pos) -> int`, `field_for(goal) -> int`, `field_dir(k, p)`, `field_ready(k)`, `pump(cells)` (the sim calls it each step). `build(map, obstacles := {})` calls `WorldObstacles.compute(map)` when `obstacles` is empty.
- CrowdSim keeps scalar arrays `px pz vx vz` (no Vector2 `pos`/`vel` arrays). Use `pos_of(i)`, `vel_of(i)`, `speed_of(i)`, `alive_slot(i)`, `tag_of(i)`. `last_spawn` lists the slots of the last `spawn_wave`.
- Events raised by `apply_hit` (death, block, shield_break) wait in the sim and come out with the next `step()` result. `step()` never loses them.
- API added: `order_squad(name, order, params)` (orders: hold patrol advance hunt base follow retreat abandon regroup cheer; `morale` with `delta`), `set_bases`, `notify("fire"|"stealth"|"call"|"base_captured"|"morale"|"officer_defeated"|"musou")`, `stats()`, `stats_reset()`, `heat` (fight noise that pulls in holding squads), `morale` (PackedFloat32Array of 2).
- `spawn_wave` opts: mix, kind (spear sword archer captain rider), order, base, follow, pos (advance goal), goal (position or base id), spread, squad, formation line|blob, speed, tag, delay, avoid_fire.
- Damage numbers: the sim does NOT scale by difficulty (Fighter.dmg_in does). Base blow: spear 3.2, sword 2.8, arrow 2.6, volley 4.0, captain 6.0 (x1.3 overhead, guard break).
- Difficulty in the sim: attack slots 3/6/9/12 (cap on soldiers that wind up or run in against one fighter), eight sectors of 45 degrees (a sector may hold ceil(cap/3) attackers), minimum gap between two attack starts on one fighter 2.4/1.3/0.9/0.65 s (divided by 0.55 + 0.9 x pressure), wind-up x1.25/1.0/0.9/0.82 (never below 0.45 s; 0.7 s and a `warn` event when the soldier is outside the camera view), archers drawing at one fighter 1/2/3/4.

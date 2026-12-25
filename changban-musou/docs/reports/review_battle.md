# Review: battle_core.gd, projectiles.gd, battle.gd, game_data.gd

Read-only review. No file edited, Godot not started. Fx, CameraRig, Controls, Profile, Director, OfficerAI, Fighter, HitShape and MoveSet were checked against their real code. Format: `file:line  SEVERITY  what is wrong  ->  exact fix`.

## LOAD
- battle_core.gd:654  LOAD  `var cam := c.duplicate()`: `c` is a Variant from the untyped `cmds` array, type cannot be inferred (only such `:=` in the 4 files)  ->  `var cam: Dictionary = c.duplicate()`
- battle.gd:18,328 / battle_core.gd:28-29,76  LOAD (dependencies, not bugs in these files)  `Music`, `NavMap`, `FighterBody` are not classes in the repo; `CrowdSim.new()` fails against old scripts/crowd_sim.gd (`_init(count, seed)` needs args); `sfx.musou_loop_start(_flavor)` fails against old scripts/sfx.gd (0 args)  ->  new audio, crowd, nav, body, Hud and World files must land; remove old scripts/{sfx,hud,crowd_sim}.gd (duplicate class_name)
- All 4 files  LOAD  no other finding: syntax, tabs/CRLF, match, keywords (`h["break"]` correct), getters, arg counts into real code, typed arrays, name clashes with Node/Object members

## RUNTIME
- battle_core.gd:304,309,322,325,337,508  RUNTIME  `fx` events use types Fx does not have (`guard_break`, `perfect`, `knockdown`, `getup`, `recover`, `heal`, `shock_chain`); each logs "Fx.play: unknown type", shows nothing  ->  guard_break -> {"type":"status","kind":"guard_break","time":0.9}; heal -> {"type":"status","kind":"regen","time":0.8}; perfect -> {"type":"ring","radius":2.0}; knockdown/getup -> {"type":"dust","kind":"burst"}; shock_chain -> {"type":"hit_lightning","pos":to}; drop `recover`
- projectiles.gd:143, battle.gd:399, battle_core.gd:579  RUNTIME  `var src: Fighter = it["src"]` raises "assign invalid previously freed instance" if the source Fighter was freed while its projectile lives; `tgt.alive()` in `strike` same risk  ->  `var src: Fighter = it["src"] if is_instance_valid(it["src"]) else null`; `is_instance_valid(tgt)` first at :579

## LOGIC
- battle_core.gd:531  LOGIC  gold drop key `amount`, but Profile.apply_result (profile.gd:481) reads `n`: officer gold lost  ->  `{"type":"gold","n":...}`
- battle_core.gd:398,590,716  LOGIC  `damage_taken` and `player_hit` only run for crowd strikes and fire; officer and projectile hits via `resolve_strike` are never counted, so result and rank are wrong  ->  in `_make_player`: `player.took_hit.connect(_on_player_hit)`; handler adds `amount > 0` to `damage_taken` and calls `director.notify("player_hit", {"amount": amount})`; remove the two manual `damage_taken +=` lines
- battle.gd:324-332  LOGIC  `fx.musou_start/musou_stop` run for every fighter; Fx has ONE global slot with a full-screen effect (fx.gd:661-692), so an enemy officer's musou triggers the player's effect and its end kills it  ->  call both only when `e["f"] == core.player`
- battle_core.gd:410  LOGIC  `ko` event (plays `ko_tick`) is also emitted for ally KOs anywhere on the map  ->  move `_ev({"type":"ko"...})` inside `if by_player:`
- battle_core.gd:606 + battle.gd `_present`  LOGIC  `warn` event never handled: no off-screen HUD arrow (ai.md 3.1); UI_CONTRACT has no API  ->  add arm `"warn": if hud.has_method("warn_from"): hud.call("warn_from", Vector3(e["pos"].x, 1.0, e["pos"].y))`; ask ui for `Hud.warn_from(pos)`
- battle.gd:416-421 + battle_core.gd:653-658  LOGIC  Director `camera` with `pos` (or focus that is not an officer id) shows nothing, yet the core slows time to 0.3 and makes the player invulnerable for `time` s  ->  add CameraRig `cut(pos: Vector3, secs)`, or slow only when `fighter_by_id(focus)` is not null
- battle_core.gd:659-677  LOGIC  Director `retreat` does nothing: OfficerAI has no `order()`, `_order_ai` has no "retreat" branch  ->  ask ai for `OfficerAI.order(order, pos)`; interim: `if order == "retreat": ai.call("hold_position", f.pos2() + (f.pos2() - player.pos2()).normalized() * 60.0, 3.0)`
- battle_core.gd:797-813  LOGIC  officer introduction never sets `f.scripted = "intro"` (INTERFACES 5/6); officer keeps acting during the shot  ->  set at trigger, reset to "" when `_intro_t` reaches 0
- battle.gd (no code)  LOGIC  never called: `world.set_base_owner`, `fx.base_mark/base_clear`, `fx.weather`, Fx patch for fire zones; base flags never change colour (MAP_KIT 7, requests.md)  ->  every 0.25 s diff `director.bases[].owner` and call them; in `fire` arm also `fx.play({"type":"patch_fire","pos":Vector3(p.x,0,p.y),"radius":r,"time":10})`
- battle.gd:159  LOGIC  `hud.milestone` not connected: no `ko_milestone*`/`combo_milestone` sounds  ->  after `hud.setup(self)`: `hud.milestone.connect(func(n: int) -> void: sfx.play("ko_milestone_huge" if n >= 500 else ("ko_milestone_big" if n >= 100 else "ko_milestone"), 0.0, 0.0))`
- battle_core.gd:318-320,479-486 + battle.gd:292  LOGIC  one officer launch calls `fx.launch` up to 3 times (hit_fx launch>=5, `launch` event, `launched` event) and plays `launch` sfx twice  ->  at :480 set `"launch": 0.0` for fighters
- projectiles.gd:87-93  LOGIC  at 64 items the oldest is evicted; soldier arrows (`visual()`) push out the player's real projectiles mid-flight  ->  evict first item with `visual == true`, else `items[0]`; `visual()` returns -1 when 40+ visuals alive
- projectiles.gd:176-181,205-214  LOGIC  fireball/orb/ice/meteor that expires in the air explodes but `hit_any` stays false: `projectile_end(vid, false)` shows no impact  ->  in `_explode` after `if r <= 0.0: return` add `it["hit_any"] = true`
- battle_core.gd:355-360  LOGIC  slam radius read from `reach`/`range`; FX_CATALOG uses `radius` (`reach` = forward offset); zhao_yun sets both equal, no bug yet  ->  `float(e.get("radius", e.get("range", e.get("reach", 3.0))))`
- battle_core.gd:387-390  LOGIC (unverified, crowd_sim.gd missing)  KOs counted only as `sim.kos` delta around `apply_hit`; INTERFACES 7 says count `death` with `by_player`; deaths in `sim.step` and `_burn_zone` are missed if the sim raises `kos` at death time  ->  check new CrowdSim; if needed count `death`+`by_player` in `_sim_events`
- battle_core.gd:246 (8.2 step 5)  LOGIC  `_soft_collisions` pushes without `nav.clamp_pos`: fighter can sit in a wall for one frame  ->  after each push: `var q := nav.clamp_pos(a.pos2(), a.radius); a.position.x = q.x; a.position.z = q.y` (same for b)
- battle.gd:387-394  LOGIC  `pitch` of sfx events dropped (`Sfx.play` has no pitch arg in SOUND_KEYS)  ->  ask audio for `play(key, db, vary, pitch)` and `play_at(..., pitch)`
- battle_core.gd:233  LOGIC (minor)  `chain_t` goes negative; Hud reads it as seconds left  ->  `chain_t = maxf(chain_t - dt, 0.0)`
- battle_core.gd:829  LOGIC (minor)  `cleanup()` never frees Fighter nodes; gdsim leaks them  ->  `for f in fighters: if f.get_parent() == null: f.free()`

## PERF
- projectiles.gd:152,209  PERF  25-key hit dictionary `.duplicate()`d per projectile per frame  ->  build the line/circle copy once at spawn (`it["hl"]`), set only shape/range/width per frame
- battle.gd:97 + 139-143  PERF  step 0 (`core.setup`: nav, crowd, director, all OfficerAI tables) is far over 10 ms; a Director-spawned officer's `build_body()` runs inside `_present` (one-frame hitch)  ->  split step 0 (nav+player, sim, director+officers); pre-build hidden bodies for `arrive:"event"` officers during loading
- battle_core.gd:804  PERF (low)  `nav.line_clear` every frame per un-introduced officer within 24 m  ->  run `_check_intro` every 0.25 s

## Confirmed OK
Frame order of `BattleCore.tick` matches INTERFACES 8.2 and director.md (except the step 5 clamp). Core and battle.gd event keys match both ways (only `warn` unhandled; `finished` deliberately ignored). `finish()` runs once and `finished` is emitted once. The result dictionary has all ARCHITECTURE section 2 keys. The Director is created before the officers. Director `spawn_officer` command keys match what `spawn_officer` reads. All 27 Fx calls in battle.gd exist with matching name and arity.

## Not checked against code
Module missing or old; I used ai.md, MAP_KIT, UI_CONTRACT and SOUND_KEYS instead: CrowdSim new API; NavMap; World (scripts/world/world.gd is still the old file, so `world.setup()` at battle.gd:102 raises "Invalid call"); Hud; Sfx (play_at, ambience, duck_music, musou_loop_start(flavor)); Music; FighterBody.

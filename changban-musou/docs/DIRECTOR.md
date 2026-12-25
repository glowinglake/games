# DIRECTOR: every JSON form the Director understands (owner: ai / Director, 2026-12-23)

Code: `next/game/scripts/battle/director.gd`. Notes on numbers: `docs/reports/director.md`. Test: `tools/check/tests/ai_director.gd`.
`[now]` = worked before 2026-12-23. `[new]` = added on 2026-12-23: the JSON form is FINAL and the Director side is implemented and tested (`ai_director.gd`, 115 checks; the engine, CrowdSim and world parts that some forms need are listed in section 6). Each `[new]` form has a **fallback**: if a part is missing in the engine, the campaign must still be winnable. Unknown keys are ignored; unknown types give a warning in `director.warnings`.
Conventions: positions `[x, z]`; a circle/area `[x, z, r]`; `time`/`delay`/`every` in seconds; fractions 0..1; team 0 = player side ("ally"/"player"), 1 = enemy; ids are strings. Every number may be written as an integer or a float.

## 1. Campaign keys the Director reads
| key | form | default |
|---|---|---|
| `soldiers.enemy`, `soldiers.mix` | counts and mix `{spear, sword, archer, captain}` | 0, spear .6 sword .25 archer .1 captain .05 |
| `soldiers.reserve` | CrowdSim free slots for waves (engine reads it) | 60 |
| `soldiers.ally_reserve` [new] | Hefei counter, see 5.9 | absent |
| `soldiers.garrisons` [new] | initial squads, see 5.10 | absent |
| `bases[]` | `{id, name, pos, radius (9), owner "enemy"/"player"/"ally"/"neutral" (enemy), captain (false), build {...} [new], lose_time (6) [new]}` | `lose_time`: seconds that enemy soldiers must outnumber the player side in a player owned base before it turns enemy (a `base_lost` lose condition fires then). More time = a forgiving gate. |
| `officers[]` | `{id, hero, generic, team "enemy"/"player"/"ally", pos, level, ai, boss, arrive "start"/"event", lines {taunt, low, defeat}, captain_of (base id), hp_floor [new], shield [new], goal [new], defeat_style [new]}` | |
| `objectives[]`, `events[]`, `lose[]` | sections 2, 3, 4 | |
| `map.areas[]` | `{id, pos, radius}` named circles for `reach`, `enter`, `escort`, spawn `pos` | |
| `map.zones[]` [new] | `{id, poly [[x,z]..] or circle [x,z,r], downhill [dx,dz], team, mods {...}}` areas with polygons, see 5.8 | |
| `fire` [new] | fire network and fields, see 5.3 | absent |
| `stealth` [new] | see 5.4 | absent |
| `ally_rule` [new] | `{retreat_at 0.25, return_after 20, heal_to 0.7}`: an allied officer under `retreat_at` hp retreats (protected) and returns | absent (off) |
| `enemy_kingdom` | `wei/shu/wu/other`: army look of team 1. Read by `BattleCore._looks()`, not by the Director | foe of the hero's kingdom |
| `par {time, kos}`, `rewards {gold, xp}` | rank and reward in `result()` | par 600 s, 0.8 x enemy soldiers |
Area ids that every form accepts: base ids, `map.areas` ids, `map.zones` ids, `map.landmarks` ids. An unknown area id gives a warning; `notify("enter", {area})` still works.

## 2. Objectives [now]
Common keys: `id`, `text`, `type`, `main` (true), `after` ([]; the objective becomes active when all are done; the base it targets is inactive/hidden until then [new]). `protect` ignores `after` for activation (see below).
`fallback_after` [new] (s since the objective became active, any type): when the time is over the objective completes by itself (listed in `director.fallbacks_used`). Use it where a mechanic can fail: an officer that does not walk, a stuck escort. A `reach` with `who` has a default of 180 s.
| type | keys (default) | done when |
|---|---|---|
| `defeat` | `target` officer id, list, or `"all_officers"`; `count` (all of the list) | that many of the targets are dead or retreated with `counts_as_defeated` |
| `capture` | `target` base id or list; `count` (all) | the bases are player owned (a burned base counts, see 5.3). Capture rule [new]: the player or a live allied officer must stand inside the base (allied soldiers alone never capture), and at least 3 allied soldiers or at most 2 enemies must be inside; a base with `"capture_needs":"soldiers"` keeps the old rule (3 soldiers are enough) |
| `reach` | `target` `[x,z,r]` or area id; `who` [new] officer id (default the player); `hint_radius`, `reveal` [new] (m): HUD marker is a circle of `hint_radius` around a point jittered by 12 m until the player is within `reveal`, then the true marker | `who` is inside |
| `survive` | `time`; `area` [new] area id: the timer runs only while the player is inside | timer ran out |
| `protect` | `target` ally id; `time` or `after` (done by time, or when all `after` are done; neither = a constraint that counts as done at victory) | ally dead = defeat |
| `kos` | `count`; `since: "active"` (default: total KOs) | KOs reached |
| `escort` | ally: `ally` (or `target` = ally id); destination `target`/`to`/`dest`/`pos`/`area`: `[x,z,r]` or area/base id; `radius`; `mode "follow"` (or `"lead"`); `route`, `retry`, `plant`, `wait_player` [new, 5.7] | ally within `radius` (6) of the destination |
| `defend_base` | `target` base id; `time` | the base stayed player owned `time` s (the timer resets if it is lost) |
| `burn` [new] | `target` node group (`"decks"`), node id or list; `count` (all) | that many fire nodes are burning or burnt |
Result keys: `progress` 0..1, `label` ("3/5" or "1:20"), `pos`, `have`. `hud_state()` lists only active objectives; a done one stays 3 s.
Victory = all `main` objectives done (and the pending delayed actions of the last events finished, max 40 s [new]). `objective_add` adds objectives at run time.

## 3. Events [now unless marked]
`{"id": "e1", "when": {...}, "once": true, "do": [ actions ]}`. `once` defaults to true. `when.cond` [new] works on every type: a string or list (all must hold): `"o1.done"`, `"o1.active"`, `"o2.failed"`, `"!o3.done"`.
| `when.type` | keys |
|---|---|
| `start` | (first tick) |
| `time` | `t`; with `once:false` it repeats every `every` (default `t`) |
| `objective` | `id` string/list/`"*"`; `progress` [new]: fires when the objective's `have` reaches that number (for `capture`, `burn`, `kos`) |
| `officer_dead` | `id` string/list/`"*"`, `id_prefix` [new], `team` |
| `base_captured` | `id`, `id_prefix` [new], `team` (0 = the player took it, 1 = the enemy took a player base) |
| `enter` | `pos`+`radius`, or `area` (a base, area or zone id), `who` [new] officer id (default the player) |
| `kos` | `count` (with `once:false` every `count` KOs) |
| `hp_below` | `target` (`"player"` or officer id), `ratio` |
| `fire` [new] | `id` fire node/field id or `*`, `state` `burning` (default) / `burnt` / `sunk` / `cut` |
| `alert_above` [new] | `value` (stealth meter) |
| `duel_end` [new] | `result` `win`/`draw`/`*` |
| `buff_end` [new] | `name` |

## 4. Actions (`do`) and lose conditions
Every action may carry `delay` [new] (seconds after the event fired; the event stays fired; delayed actions run in order of time; checked each frame).
| `type` | keys (default) | Director output |
|---|---|---|
| `say` | `speaker` (officer id, `"player"` [new] = the chosen hero, `"hud"` [new] = HUD toast, or `{name,name_cn,hero,team}`), `text`, `time` (4) | `say` command |
| `message` | `text`, `kind info/good/warn/bad` | `message` |
| `spawn_officer` | `officer` id of `officers[]` or an inline def; `pos`; `skip_if_player` [new]: skip when the player plays that hero (its speaker lines then belong to the player) | `spawn_officer` |
| `spawn_wave` | `team` (1), `pos` or `at` (an id works), `count` (10), `mix`, `order hunt/advance/base/hold/follow` (hunt), `to`, `base`, `spread`, `look`; new: `kind` spear/sword/archer/captain/rider, `squad`, `formation line/blob`, `goal`, `speed`, `avoid_fire`, `tag`, `follow` officer id, `torch`, `reserve` n, `repeat {every, times}`, `delay` | `sim.spawn_wave(team, pos, count, opts)`; no `pos` = an off-camera point near the player |
| `open_gate` | `id`; `open` true (false closes) or `state`; `style door/ram/ladder`, `time` | `open_gate` |
| `weather` | see 5.1 (also `light` alias) | `weather` |
| `music` | `track`, `intensity`, `fade` | `music` |
| `objective_add` | `objective` (dict or list) | |
| `fire_attack` | see 5.3 | `fire_attack` |
| `morale` | `team` (1), `delta`; new: `squad`, `group`, `target` officer id + `waver` s | `sim.notify("morale")` |
| `camera` | `pos` or `focus` id (`target` alias); new: `mode cut/pan/peek/cinematic/fade`, `lock_input`, `time` (3) | `camera` |
| `retreat` | `team` (1) or `ids`/`id`/`squad`; `to`; new: `speed`, `leave`, `counts_as_defeated`, `leap`, `protect`, `return_after`, `heal_to` | `retreat` + `sim.order_team/order_squad` |
| `timer` | `time`; new: `id`, `text`, `show` (true), `then "lose"` (default) or an event id; `replace`, `cancel` | HUD via `hud_state().timers` |
| `order` | `team` (1), `order`, `pos`, `base`; new: `squad` | `sim.order_team` / `order_squad` |
| `ally_order` | `id`, `order follow/goto/hold`, `pos` | `ally_order` |
| `grant` [new] | `hp` fraction of max, `gauge` fraction of full (player) | `grant` |
| `officer` [new] | `id`, `set {hp_floor, shield, goal, speed, ai, waver, protect, defeat_style, elevation}` | `officer_set` |
| `buff` [new] | 5.8 | `buff` |
| `carry` [new] | 5.5 | HUD |
| `duel` [new] | 5.7 | `duel` |
| `raise_wall` [new] | `id` wall id, `time` (2.5) | `raise_wall` |
| `stealth`, `alert` [new] | 5.4 | |
| `reserve` [new] | `add` n | HUD |
Lose conditions (`lose[]`, `player_dead` is always on): `timer {time}` (since battle start); `ally_dead {target}` (id or list); `base_lost {target}` (a base that was player owned turned enemy; no target = any); `reserve_empty` [new]; `objective_failed` [new, `target` objective id]. Every entry may carry `from` and `until` [new] (objective ids): active once `from` is done and until `until` is done.
`base_lost` [new keys] is a fair rule for gates and camps: `{"type":"base_lost","target":"east_gate","warn":true,"hold":20,"grace":45}`. `warn` (true): a message "<base> is under attack!" (kind warn, at most every 25 s) and `hud_state().bases[i].attacked = true` (the minimap blinks) while enemy soldiers outnumber the player side inside a player owned base. `hold` (0): seconds that the base must stay in enemy hands before the defeat (the player can retake it meanwhile). `grace` (0): minimum seconds between the first warning of this attack and the defeat (a new first warning starts after 30 s without an attack). Defeat = hold over AND grace over. `hud_state().bases[i].lost_left` is the time to the defeat (-1 = no countdown). Base key `lose_time` (6) sets how long enemy soldiers must outnumber the player side before the base turns enemy. Without `hold` and `grace` the base_lost rule is immediate, as before.

## 5. Special mechanics: the final forms
### 5.1 Weather, wind, light [new, `delay` too]
`{"type":"weather","weather":"rain|snow|fog|embers|ash|leaves|clear","intensity":0.6,"wind":{"dir":[0.5,0.6],"speed":0.8},"ramp":8,"time":"noon|dusk|night|dawn","sun":{"elev":-6,"azim":85,"color":"#6f86c4","energy":0.18},"fog":{"density":0.0065,"color":"#4d5a82"},"slick":0.3}` — every key optional; changes blend over `ramp` seconds. `light` is the same action (used for sun/fog only).
Director: keeps the wind (`dir` normalised, `speed` 0..1.5; default calm 0) for fire spread; `slick` 0..1 = movement penalty on wet ground; wind and slick go to the engine in the command. Command: `{type:"weather", [weather], [intensity], [wind: Vector2 (dir x speed)], [ramp], [time], [sun], [fog], [slick]}`: only the given keys are present (the engine must not reset a missing key). Fallback: look stays, only the fire model uses the wind.

### 5.2 Delay [new]
Any action: `"delay": 12`. The result screen waits for pending delayed actions (max 40 s) so that epilogues play before the victory. Defeat is immediate.

### 5.3 Fire: fields, wind spread, linked decks and camps [new]
One model, three uses. Campaign block `fire` (all optional):
```json
"fire": {"cell": 10, "burn": 35, "dps": 8, "speed": {"down": 2.4, "side": 0.8, "up": 0.25},
  "fields": [{"id": "reed_w", "poly": [[-80,-20],[60,-20],[60,30],[-80,30]]}],
  "nodes":  [{"id": "C1", "group": "decks", "pos": [66,22], "radius": 14, "burn": 60, "sink": 90, "base": "camp_east", "burn_capture": true}],
  "links":  [{"a": "C1", "b": "B1", "down": 50, "side": 75, "up": 110, "calm": 110, "guard": "w_e", "cut_after": 35}]}
```
- Action: `{"type":"fire_attack","at":[x,z] | "base":id | "node":id | "field":id, "radius":6, "time":30, "dps":8, "spread":true, "credit":"player"|"none", "stop":true|"<id>", "network":false, "deck":"C1"}` (`deck` = `node`, `network` accepted and ignored, `pos` = `at`).
  - Plain (`at`, no `field`/`node`, no `spread`): one burning circle, as today.
  - `field`: fire starts at `at` inside the field and spreads over lattice cells of `fire.cell` m. A cell inside the polygon ignites after `distance / (speed(angle) x wind speed)` seconds, `speed` = `down` (within 45 degrees of the wind direction), `side`, `up`, linear in between; burns `burn` s, then ash. Wind is read at ignition. No wind = `side` speed. Fire never crosses a gap between fields. Each ignited cell is one `fire_attack` command (`radius` = 0.75 x cell, `kind:"field"`, `id`, `ash:true` at the end).
  - `node`/`base`: node ignites (a `base` id without a node makes an implicit node: radius + 2, `burn` 70, `burn_capture`); state `burning` for `burn` s, then `burnt`; `sink` s after ignition the node sinks (`fire_node` state `sunk`). Each link `a-b` starts when `a` burns: delay = `down`/`side`/`up` by the angle of the wind to the link direction (>= 0.5 down, <= -0.5 up, else side; no wind = `calm`, default the largest); `null` = firebreak. The delay is fixed when the source ignites. A link with `guard` (a base id) and `cut_after`: the countdown starts when either end ignites; if the guard base is not player owned at zero the link is cut (fire cannot cross; `fire_node` state `cut`); a player owned guard base locks it open.
  - `burn_capture` on a node with `base`: when it burns, the base becomes player owned, `base_captured` fires (cause `burned`).
  - `stop`: puts out all fires (rain) or the named one.
- Events `when {type:"fire", id, state}`; objective `burn`; node `morale` and other effects are normal events on `when fire`.
- Commands: `fire_attack {pos, radius, time, dps, kind, id, credit}` (circle hazard; extra keys are new), `fire_node {id, state burning/burnt/sunk/cut, pos, radius, group}`, `fire_stop {id}`. CrowdSim: `sim.notify("fire", {pos, radius, time})` (soldiers within 10 m panic; ai).
- Fallback: the fire is only circles (`fire_attack` today); `burn`/`fire` events still fire from the Director's own graph, so objectives work without any engine part.

### 5.4 Stealth and alert [new]
```json
"stealth": {"start": false, "stages": [30,60,100], "decay": 3, "decay_delay": 4, "floor_per_burn": 8,
  "kill": 1, "kill_seen": 4, "officer": 6, "officer_seen": 18, "musou": 30, "seen_radius": 14,
  "checkpoints": [{"id": "picket_1", "pos": [40,42], "radius": 9, "time": 2.5, "enter_line": {"speaker":"x","text":".."}, "pass_line": {...}}]}
```
Actions `{"type":"stealth","on":true,"disguised":true}`, `{"type":"alert","add":10}` or `{"set":40}`. Event `alert_above {value}`. State: `alert` 0..100, `stage` 0..3 (Quiet, Suspicious, Alarm, Exposed). Sources: KO of a soldier `kill` (`kill_seen` when another live enemy soldier is within `seen_radius`), officer KO, musou start (Battle calls `director.notify("musou", {})`), failing a checkpoint +35. Decay `decay`/s after `decay_delay` s without an alert source; floor = `floor_per_burn` x burnt fire nodes. Checkpoint (disguised, alert < 60): the player inside the radius must hold guard (`player.guarding`), speed <= 3.5, no attack for `time` s (x1.5 at stage 1); success = cleared, `pass_line` said; failure = alert +35. Commands: `stealth {on, disguised, alert, stage}` (HUD bar and the `unaware` flag of soldiers: ai/engine). Fallback (no meter): events on `enter` of checkpoint areas and `order_team 1 hold` / `hunt` on the first base capture.

### 5.5 Carry (A-Dou) [new]
`{"type":"carry","id":"a_dou","name":"A-Dou","hp":60,"share":0.25,"regen":1,"regen_delay":6,"drop":false}`. A pseudo ally (not a fighter): every `player_hit {amount}` notify deals `amount x share` to it; no damage while `player.phase` is `musou`; regenerates `regen`/s after `regen_delay` s. At 0 hp it counts as a dead officer: `officer_dead {id}` fires and `ally_dead {target:id}` loses. `{"type":"carry","id":"a_dou","drop":true}` ends it. HUD: `hud_state().carry = {id, name, hp, hp_max}`. Fallback: dialogue only.

### 5.6 Build site (Tong Gate) [new]
A neutral base with `build`: `{"id":"ws_w","owner":"neutral","pos":[..],"radius":10,"build":{"wall":"wall_w","time":30,"workers":6,"min_workers":3,"player_bonus":0.5}}`. Progress rate = `min(1, workers_inside / workers)` (workers = player side soldiers within the radius; fewer than `min_workers` = 0), x (1 + `player_bonus`) if the player is inside; with fewer than `min_workers` the player alone builds at `solo` (0.3) so that a missing engineer unit never blocks the campaign; paused while enemy soldiers in the radius outnumber allies. Full at `time` s: the base becomes player owned (`base_captured` fires), command `raise_wall {id: wall, time: 2.5}` (engine/world: wall `start:"down"` rises, nav solid). `hud_state().bases[i].build = 0..1`. Action `raise_wall {id}` does the same for scripts. Fallback: the site is captured by the normal capture rules (3 soldiers inside) and the wall stays as drawn.

### 5.7 Riders, duel, escort routes
- Riders: `spawn_wave {kind:"rider", formation:"line", count, pos, order:"base", base}` goes to `sim.spawn_wave` `opts.kind/formation` (ai builds the crowd rider; the charge telegraph is the sim's). Fallback: the sim spawns sword soldiers.
- Duel: `{"type":"duel","a":"player","b":"ma_chao_1","center":[0,6],"radius":14,"end_hp":0.4,"draw_hp":0.25,"time":90,"bare":true,"draw_counts":true}`. Command `duel {on:true, a, b, center, radius, bare, time}` (engine: moves both to the ring, pushes soldiers out and stops them, HUD title, bare stats). The Director ends it: `b` at or below `end_hp` of max = win (b retreats, counts as defeated); `time` over or the player below `draw_hp` = draw (b withdraws, counts as defeated only when `draw_counts`); command `duel {on:false, result}` and event `duel_end`. Fallback: no duel command = an open fight; `hp_below` events still work.
- Escort route: `{"type":"escort","ally":"torch_1","route":[[96,-14],[88,10],[60,38]],"dest":"camp_east","speed":4.5,"wait_player":35,"stop_enemy":7,"plant":3,"retry":{"officer":"torch_2","after":20,"times":2}}`. The Director sends `ally_order goto` to the next waypoint, `hold` while the player is farther than `wait_player` m or an enemy soldier is within `stop_enemy` m; at `dest` it waits `plant` s (reset by damage), then the objective is done. If the ally dies, `retry.officer` is spawned after `after` s (max `times`); `retry.morale` (default -0.05, 0 = none) is a change of the morale of the player side at the death. Fallback: plain escort to the destination.

### 5.8 Zones and buffs [new]
`map.zones`: `{"id":"slope","poly":[[-86,-34],[86,-34],[86,10],[-86,10]],"downhill":[0,1],"team":0,"mods":{"def":0.85,"uphill_speed":0.8,"range_arrow":1.25}}` (poly or `"circle":[x,z,r]`). Zone ids work in `enter` events and `reach`. The mods are data for engine and sim (the Director only publishes `zone_at(pos)`).
`{"type":"buff","name":"signal","team":0,"dur":60,"zone":"slope","speed":1.35,"dmg":1.4,"knock":1.25,"flat_speed":1.15,"flat_dmg":1.25,"bow_draw":0.65,"reach":1.1,"who":"player","fx":"qinggang_awaken","flag":true,"extend":10,"max":80,"stop":false}` Director: timer, `extend` adds time up to `max`, `stop` ends it, event `buff_end`. Command `buff {name, on, team, time, zone, speed, dmg, knock, flat_speed, flat_dmg, bow_draw, reach, who, fx}` (`who` = officer id or "player": the buff applies to that fighter only, default all of `team`; `fx` = fx preset name played on start) (engine applies to fighters and soldiers: units in `zone` moving along `downhill` at half speed get the full mods, others the `flat_*`). `hud_state().buffs = [{name, left, flag}]`. Fallback: no engine support = no bonus (authors should keep the fight winnable without it).

### 5.9 Ally reserve (Hefei) [new]
`"soldiers": {"ally": 80, "ally_reserve": 800, "reserve_field": 80, "reserve_batch": 8, "reserve_every": 3, "reserve_at": ["east_gate","palisade","mound"]}`. Each player side soldier death lowers the reserve by 1; while field soldiers < `reserve_field` and reserve > field, `reserve_batch` new soldiers spawn every `reserve_every` s at the last base of `reserve_at` that is player owned (first one if none). `spawn_wave {reserve: n}` or action `reserve {add: 400}` adds. Lose `{"type":"reserve_empty"}`. `result()` has `reserve_left`; `hud_state().reserve = {n, max}`. Fallback: only the starting soldiers fight.

### 5.10 Squads and garrisons [new]
`spawn_wave.squad` / `soldiers.garrisons: [{"squad":"gate_garrison","team":0,"pos":[x,z] | "base":"east_gate","count":20,"mix":{...},"order":"hold","spread":6}]` (garrisons are part of `soldiers.enemy/ally` totals; CrowdSim places them at setup, ai). Actions `order`, `retreat` and `morale` accept `squad` (`sim.order_squad(squad, order, params)`). `morale` with `squad` (or `group`): `delta` in 0..1 units (-0.05 small hit); a delta of -0.5 or less sends order `abandon` (the squad leaves its post); the old percent form -100 is turned into -1.0. `spawn_wave.goal` given as a base, area or officer id is resolved to a point (`opts.goal` Vector2, `opts.goal_id` the id); "player" stays a word. Fallback: `spawn_wave` of new soldiers.

### 5.11 Minimum health, shield, goal, speaker "player"
- Officer def or `officer` action: `hp_floor` 0..1 (hp cannot fall below it until it is lowered or removed; HUD chain icon), `shield: {"until":"o1"}` (no damage until that objective is done; the Director sends `officer_set shield false`), `goal` base id, area id, officer id or `[x,z]` (the Director sends `ally_order goto` with `time 0` at spawn, on the first tick for officers that start on the map, and for every `officer` action with `goal`; the officer walks there and fights what is near), `speed` (walk speed factor, `officer_set` only, engine), `defeat_style: "withdraw"`, `elevation`. Engine applies `officer_set`; `min_hp_pct` = `hp_floor`.
- `speaker: "player"`: the line is spoken by the hero the player chose (name from the Fighter, `hero` id, team 0). `skip_if_player` on `spawn_officer` makes the NPC of that hero not appear.
- `enemy_kingdom`: see section 1.

### 5.12 Free Battle and text tokens [new]
- **Free Battle**: `cfg.mode == "free"` (BattleCore.cfg). The Director builds its own campaign from the chosen one (`free_mode` is true): same map, bases, soldiers, garrisons and officers. All enemy officers stand on the map from the start at their `pos`, without `shield`, `hp_floor`, `protect` or `goal`; allied officers appear only if they start on the map and are not the hero of the player. Objectives: `free_officers` (defeat every enemy officer that is not a boss), then `free_commander` (defeat the boss officers); with no officers at all `free_kos` (defeat as many soldiers as `soldiers.enemy`, at least 40). No story events, endless reinforcement waves (no budget), lose rules only `player_dead` and a 1200 s timer. Any hero fits because nothing refers to the hero.
- **Tokens**: `{player}` (name of the chosen hero) and `{courtesy}` (his courtesy name from hero data, e.g. Zilong; the name if there is none) work in: `say` text, `message` text, objective text, timer text, officer `lines` (spawn command and defeat line). For texts that ui shows (intro, outro_win, outro_lose, briefing) call the static `Director.fill_text(text, hero_data)`: the Director does not leave a token in any command.

## 6. Commands (`drain()`) and notify calls
Commands: `say, message, spawn_officer, open_gate, weather, music, camera, fire_attack, retreat, intensity, ally_order` [now] + [new] `fire_node, fire_stop, link, buff, duel, grant, officer_set, raise_wall, stealth, return`. Every command is a Dictionary with `type`; keys as in the tables above (positions are `Vector2`). Unknown commands must be ignored by Battle.
Notify (Battle -> Director): `kill {n, team}`, `ko_count {n}`, `officer_dead {id, team, boss}`, `fighter_dead {f}`, `player_dead`, `player_hit {amount}`, `enter {area}`, [new] `musou {}`.
`hud_state()` keys [now] `objectives, bases, morale_ally, morale_enemy, time_left, chase`; [new] `timers` [{id, text, left}], `carry` {id, name, hp, hp_max} or null, `reserve` {n, max} or null, `buffs` [{name, left, flag}], `alert` {on, disguised, value, stage} or null, `wind` Vector2 (dir x speed), `fire_nodes` [{id, group, state, pos, radius}], `duel` {a, b, left} or null. Objective entries also have `hint_radius` (0 = none); base entries have `build` 0..1, `attacked` (bool: enemy soldiers outnumber the player side in a player owned base), `lost_left` (s to the defeat of a `base_lost` rule, -1 = none); inactive bases (target of a closed objective) are left out. `director.reserve_left` is in `result()`. `director.zone_at(pos)` and `director.wind_vec()` are plain getters.

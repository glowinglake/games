# Director: design notes (owner: ai). File: `scripts/battle/director.gd`, test: `tools/check/tests/ai_director.gd`

Logic only (RefCounted, no nodes, no autoload). `battle` is duck typed. Required members: `player`, `fighters`, `sim`, `difficulty`, `time`. Optional: `nav` (spawn points are checked with `nav.is_free(p, r)`), `kos`.
Engine must call `director.tick(dt)` once per frame (after it updated `battle.time`, before `sim.step`) and `drain()` right after.

## Timers (tick never blocks)
| job | period | what |
|---|---|---|
| objectives, events, officer scan, lose checks, HUD copy | 0.25 s | `_tick_objectives` |
| bases | 0.25 s (offset 0.125) | capture and base-lost rules, `set_bases` on change |
| pacing | every frame | phase, smooth pressure, `sim.set_pressure`, intensity |
| reinforcements | 1 s (offset 0.5) | wave when too few enemies near the player |
| stats | 1 s (offset 0.75) | rolling KO rate, KO controller, morale |

## Rules in numbers
- capture: base owner -> player when the captain is dead (`captain:true`) and (>= 3 player soldiers inside radius, or player inside with <= 2 enemy soldiers). Fills in 4 s, drains at the same speed. Captain = CAPTAIN soldiers (kind 3) of the owner within 1.6 x radius; seen once then gone for 3 scans = dead; never seen after 5 s = dead. An officer with `"captain_of": "<base id>"` is the captain instead.
- base lost: owner player and enemy soldiers > player soldiers (+3 for the player inside) for 6 s -> owner enemy. Lose type `base_lost` when a base that was player owned turns enemy (`target` missing = any base).
- morale (always through `sim.notify("morale", {team, delta})`): officer down -0.08 (boss -0.30) for its team, +30% of that for the other team; base captured: loser -0.12, winner +0.05; deaths in 10 s above 20: -0.0015 x excess per second (per team, counted from `sim.count` differences, so allies and all killers count). Recovery +0.006/s when morale in [0.3, 1) and no loss for 15 s. Below 0.25 for 18 s: rally +0.35. Messages at 0.25 (rout), 0.8 (bold, hysteresis 0.35 / 0.7).
- reinforcements (every 1 s, not before 6 s, not in REST, not when enemy morale < 0.25): if enemy soldiers within 40 m of the player < X (RAMP 12, PEAK 22, x difficulty x adj 0.7..2.4) -> wave of 7 (RAMP) or 12 (PEAK) x difficulty x adj, 4..36 (adj 0.6..2.4), cooldown 8 s / 4.5 s divided by difficulty x adj. Budget: total enemy = 2.5 x `soldiers.enemy` x difficulty mult (unlimited while a `survive` objective is active). Alive cap 340 (both teams). Spawn point: >= 45 m (47..62) from the player, inside the map (4 m margin), outside the camera cone (+-57 deg) when closer than 70 m, `nav.is_free`, 70% biased toward an enemy-owned base. 25% of waves go `advance` to the first active objective position, else `hunt`.
- pacing: RAMP 20-30 s (pressure 0.5 -> 0.9), PEAK 20-30 s (1.0), REST 6-12 s x scale (0.25). Pressure is low-pass filtered (tau 1.2 s). KO target 90/min: `adj` (0.55..2.4, starts 1.3) moves +-0.02/s by the error of the rolling 60 s rate; scales wave size, near threshold and cooldown. REST scale = rate/90 clamped 0.6..1.8. Rate > 120 starts a REST at once (min gap 15 s after the last REST). Player hp < 40% (until 55%): REST x max(scale,1) x 1.6, peaks 0.8, ramp top 0.77, adj capped at 0.9, waves x0.65, near threshold x0.8.
- rewards (`result`): score = 0.45 min(1.3, kos/par.kos) + 0.35 min(1.3, par.time/time) + 0.2 (1 - min(1, damage/(5 hp_max))); S >= 1.05, A >= 0.85, B >= 0.65 else C (defeat always C). xp/gold = reward x rank mult (S 1.5, A 1.25, B 1.0, C 0.8; defeat 0.25) x difficulty (0.8, 1.0, 1.2, 1.5) + 10 xp per officer + 0.5 gold per KO (victory only).

## Campaign keys the Director reads (beyond ARCHITECTURE 6)
- Area ids (for `reach`, `enter`, `escort`, `spawn_wave.pos`): base ids, `map.areas` (`[{id, pos, radius}]` or `{id: {pos, radius}}`), `map.landmarks` with an `id` (`pos`, `radius`|`r`, default 6). Unknown ids: warning in `director.warnings`; `notify("enter", {area})` still completes a `reach`.
- `reach.target`: `[x, z, r]` (r default 6) or area id. `escort`: `ally` (officer id) + `target` (`[x,z,r]` or area id), or `target` = ally id + `to`/`pos`/`area`; `radius` (arrival), `mode` `follow` (default) or `lead` (ally_order `goto`). `kos`: `since: "active"` counts from activation (default: total KOs). `protect`: always active from the start (ignores `after` for activation); done by `time`, or when all `after` are done, or (neither given) it is only a constraint and the objective counts as done at victory. `defeat` `all_officers` = every officer with `team` enemy in `officers` (also those with `arrive: "event"`) plus officers added by events.
- `main` defaults to true. `base_captured` event: `team` 0 (default) = player captured, `team` 1 = enemy captured a player base. `officer_dead` event: `id` string, list or `*`; optional `team`. `time` event with `once:false` repeats every `every` (default `t`) seconds. `kos` event with `once:false` fires every `count` KOs. `hp_below.target` = `player` (default) or officer id. `enter` event: `pos`+`radius` or `area`.
- `officers[].lines`: `taunt` (once, player within 22 m), `low` (hp < 30%), `defeat` (death) become `say` commands (max one auto line per 4 s, defeat always). `officers[].captain_of` = base id makes that officer the captain of the base. `spawn_officer.officer` = id of an entry in `officers` or an inline definition (the key may also be `def`, or the action itself carries `hero`/`generic`); `pos` overrides.
- `timer` do-action: adds a lose countdown of `time` seconds from now (`replace: true` clears the others, `cancel: true` clears all). Lose `timer.time` counts from battle start. `player_dead` is always a lose condition.
- Extra do types: `message {text, kind}`, `order {team, order, pos?, base?}` (sim.order_team), `ally_order {id, order, pos?}`.

## Calls Battle must make
`notify`: `kill {n=1, team=1}` (one per soldier KO by the player side; `team=0` is ignored), `ko_count {n}` (absolute, optional, `battle.kos` is also read each second), `officer_dead {id, team, boss?}` or `fighter_dead {f}`, `player_dead {}`, `player_hit {amount}`, `enter {area}` (optional, Director also polls positions).
Read: `state` (`playing|victory|defeat`), `reason`, `hud_state()` (UI_CONTRACT 4), `objectives`, `bases`, `morale`, `time_left`, `time_kind`, `pace_phase`, `pressure`, `intensity`, `ko_rate`, `kos`, `warnings`, `result(stats)`.
Orders sent to the sim (names must exist in CrowdSim): `spawn_wave(team, pos, count, {mix, order, base?, spread?, look?, pos?})` with `order` in `hunt` (go for the player; team 0: nearest enemy), `advance` (to `opts.pos`), `base` (to `opts.base`), `hold`; `order_team(team, "retreat"|"advance"|"hold"|"hunt", params)`; `notify("morale"|"base_captured")`; `set_bases`; `set_pressure`; `count`; `count_in_circle`.

## Commands (`drain()`), exact keys
| type | keys | Battle action |
|---|---|---|
| `say` | `speaker` {id, name, name_cn, hero, team}, `text`, `time` | `Hud.say(speaker, text, time)` |
| `message` | `text`, `kind` info/good/warn/bad | `Hud.message(text, kind)` |
| `spawn_officer` | `id`, `hero` ("" for generic), `generic` {}, `team` int, `pos` Vector2, `level`, `ai`, `boss`, `lines` {} | `core.spawn_officer(def)` |
| `open_gate` | `id` | `nav.set_gate(id, true)` + `World.open_gate(id)` |
| `weather` | `weather` | `World` weather |
| `music` | `track` (also `victory`/`defeat` at the end) | `Music.play_track` |
| `camera` | `time`, and `pos` Vector2 or `focus` id (only one is present) | `CameraRig` cut-scene |
| `fire_attack` | `pos` Vector2, `radius`, `time` | fire hazard + `Fx` |
| `retreat` | `team`, `ids` (empty = all officers of the team; soldiers were already ordered through the sim) | officers leave |
| `intensity` | `value` 0..1 | `Music.set_intensity` |
| `ally_order` | `id`, `order` follow/goto/hold, `pos` Vector2 (optional) | OfficerAI of that ally |

## Step 2 (2026-12-23): campaign mechanics
All forms, keys and defaults are in `docs/DIRECTOR.md` (the contract for the campaign authors). That file is the truth; this report does not repeat it.
- New commands from `drain()`: `fire_node`, `fire_stop`, `link`, `buff` (with `who`, `fx`, `reach`), `duel`, `grant`, `officer_set`, `raise_wall`, `stealth`, `return`. `weather`, `open_gate`, `camera`, `retreat`, `music`, `fire_attack` have more keys. Battle and Fighter must handle them (engine). `spawn_wave` options and `sim.order_squad` are for CrowdSim (crowd).
- New notify calls from Battle: `musou` (player starts or ends a musou). The Director sends `fire` and `stealth` to the sim.
- Every mechanic fails soft: a missing command costs the bonus, never the win. Build site `solo` 0.3, reserve and buffs do nothing, escort keeps going.
- Tests: `tools/check/tests/ai_director.gd`, 115 checks. Run with gdcheck (0 diagnostics) and with my own translator (115 pass, 51 of 51 mutants killed). Run in real Godot with `tools/godot.sh next/game --headless --script res://tests/director_checks.gd`.

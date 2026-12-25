# camp-1: campaigns 1 (yellow_turban) and 2 (hulao_gate)

Author: camp-1. Files: `next/game/data/campaigns/yellow_turban.json`, `hulao_gate.json` (forms of docs/DIRECTOR.md, names of MAP_KIT.md). Builders (not shipped): `/tmp/camps/yt.py`, `hg.py`; the JSON is the only artefact.
Tools I added in `tools/check/tests/`: `camp_preview.py` (top-down PNG + walking times), `camp_flowsim.py` (Python model of the Director rules, 16 seeded runs), `camp_run_all.gd` (real `director.gd` with mock soldiers, 9 runs per campaign), `camp1_nav_test.gd` (real NavMap walk test), `camp1_autoplay_seeds.gd` (copy of `campaign_autoplay.gd` with `seeds=N seed0=S`).

## 1. yellow_turban (Fire at Changshe, 184, difficulty 1, default hero cao_cao)
Map: marsh, night, 240 x 160. Town wall with an open gate (west), three dry-reed fields cut by two creeks with three 8 m causeways each, three camps in the reeds, east stockade, altar yard in the north-east.
Flow: torch cache 27 m from the start, scouts at 14 s, three torches (one per field), spreading fire panics the camps, allies take the central camp, Bo Cai holds the east stockade, then the storm: Zhang Jiao is shielded until three altars are captured; Liu Bei, Guan Yu, Zhang Fei arrive; last fight.
Special: `fire` block + `fire_attack`, `weather.wind` (fades at 540 s), `shield {until: o4}`, `ally_rule`, `soldiers.garrisons` (enemy 122, ally 40), `when.cond` hints, `objective progress` (altars, rain 0.9 > 0.6 > 0.3), `skip_if_player` brothers.
Deviations: Bo Cai stands in the east stockade from the start (no safe relocate action; a removing `retreat` would soft-lock o3). o2 is two objectives (o2a, o2b). Lose: `player_dead` and `timer` 900 only; `base_lost changshe_gate` removed (bots lost the gate in 4 of 6 runs).

## 2. hulao_gate (Hulao Gate, 190, difficulty 2, default hero guan_yu)
Map: fortress, dawn, fog, 240 x 200. Outer wall z = 10 (great gate + three ladder doors), Si River with ford and two 8 m bridges, abatis, camp, inner wall z = -70 with closed gate, stockade, duel ground.
Flow: duel with Hua Xiong; two of three ladder bases; hold `gate_ram` 45 s; gate breaks, Dong Zhuo cameo; Gongsun Zan, then Lu Bu with Zhang Fei, Liu Bei, Guan Yu tag-out and oath boons; Lu Bu withdraws; chase to inner gate.
Special: wall `garrisons` + `morale {squad}`, `open_gate {ladder|ram}`, `retreat {protect, return_after, heal_to}`, `grant`, `morale {target, waver}`, `defeat_style: withdraw`, `elevation`, `shield`, `speaker: player`.
Deviations: wine bonus is a `timer {id: wine, then: e_wine_cold}` (adds marker objective `w_cold`), not an objective; Lu Bu withdraws at 0 HP (`defeat_style`), not at 15 % by `retreat`; ram crew 16, sallies 8 + 8 (12/10 lost the base); lose is `player_dead` + `timer` 1080 only (`base_lost gate_ram` and `ally_dead` removed after bot defeats); ram prop moved to [0,66].

## 3. Checks (final data, 2026-12-23 02:4x)
Verified by tool:
- `validate_data.py --campaign yellow_turban hulao_gate`: 0 errors, 20 warnings (all `unknown-key`/`unread-param` for keys not yet known to the validator: fire, garrisons, shield, ally_rule, spread, tag, avoid_fire ...).
- Real `BattleCore` bot (`win` mode, damage 30 %, 8 seeds each): yellow 8/8 victory, 162-303 s game time, 137-189 K.O.; hulao 8/8 victory, 372-686 s, 166-260 K.O. Engine `idle` and `dead` modes: PASS for both (defeat `player_dead` at 58/85 s idle, 22 s dead).
- Real `director.gd` harness (mock soldiers, 5 heroes, 5 bot styles): yellow 9/9 victory (173-352 s); hulao 7/9 victory (310-457 s), 3 runs = style "capture every base" stall (harness artefact: bases that objectives target stay inactive). Director warnings empty. Warm and cold wine paths both fire.
- NavMap walk test: all key routes reachable (yellow start to torch 4 s, stockade 27 s; causeway crossing 1.3 s).
- `hard` mode (same bot, normal damage): both campaigns FAIL by `player_dead` at 33-106 s (4 seeds each). Baseline, same bot and mode on dingjun, guandu, hefei, tong_gate: all 4 FAIL too (death or base lost at 28-106 s with 0 K.O., one stall). So the bot cannot judge `hard`; it says nothing about the real difficulty.
Only read / not verified: in-engine visuals (no screenshot run), human-paced length (bot is shorter than the 9-13 min of the brief), real difficulty with a human, ignition hitch of 77-165 ms for fire (sent to `ai` in requests.md), `e_hint*`, `e_wind_fades` (never fire in bot runs: bots are fast), `e_bocai_runs` (1 of 8).

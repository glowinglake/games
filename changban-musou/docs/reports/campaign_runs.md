# Campaign runs in the real battle (owner: Director owner `ai`/Director)

Tool: `next/game/tests/campaign_autoplay.gd` (real BattleCore, CrowdSim, NavMap, Director, OfficerAI; no scene, no world; about 5 to 100 s of
wall time per campaign, depending on the load of the Mac). The engine harness `tests/autoplay.gd` runs the full Battle scene (errors and frame times).

```
tools/godot.sh next/game --headless --script res://tests/campaign_autoplay.gd -- <campaign|a,b|all> <modes> [hero] [max_game_s] [dt] [max_wall_s] [status_every_s] 2>&1 | head -c 5000000 > /tmp/x.log
modes: immortal (hp floor 25%, 30% damage), plain (no help), idle (player stands still), dead (player dies at 20 s)
```
Use `status_every_s` below 45 to get a line with the bases (allies/enemies inside) and the officers (hp, distance) every N seconds.
Always cut the output with `head -c`: a script that does not compile can print 500 MB. The tool refuses to run when BattleCore does not build.
The bot walks to the active objective (nav flow field), strikes what is in reach, defends a player base that a `base_lost` condition watches,
walks with an escorted ally, waits for fire cells to burn out, and aims at an officer in reach.
It does not play stealth, duels or the combat well. A bot failure is not always a campaign failure: read the officers line first.

## Results (2026-12-23 02:45, hero = first `default_heroes`, difficulty normal, seed 7, dt 0.05)
| campaign | hero | win run (immortal) | game s | KOs | loss runs (dead, idle) | script errors |
|---|---|---|---|---|---|---|
| yellow_turban | cao_cao | victory (objectives) | 331 | 177 | defeat player_dead, defeat player_dead 58 s | 0 |
| hulao_gate | guan_yu | victory | 652 | 173 | defeat player_dead, defeat player_dead 85 s | 0 |
| changban | zhao_yun | victory | 526 | 294 | defeat player_dead, defeat player_dead 45 s | 0 |
| hefei | zhang_liao | victory in 1 of 2 runs (572 s); the other run lost the east gate at 53 s | 582 | 268 | defeat player_dead, defeat base_lost 28 s | 0 |
| guandu | cao_cao | not finished in 1500 s: o2 (Yan Liang) took 750 s, then all steps up to o5c ran | 1500 | 439 | defeat player_dead, defeat player_dead 106 s | 0 |
| red_cliffs | huang_gai | defeat timer: o3 (two chain winches) never done, bot stuck on a deck at (52,23) | 1383 | 213 | defeat player_dead, defeat player_dead 75 s | 0 |
| tong_gate | xu_chu | defeat timer: o4 escort Cao Cao never moves (guardian leash, ai bug, see below) | 1203 | 13 | defeat player_dead, still playing at 240 s (timer 1200 s ends it) | 0 |
| dingjun | huang_zhong | 3 runs: base_lost 118 s; ally_dead (Fa Zheng) 522 s with o1 to o4 done; player_dead 416 s in o6 | 522 | 261 | defeat player_dead, defeat player_dead 30 s | 0 |
| yiling | lu_xun | defeat timer 960 s with every objective done except o_liubei (the last one): too slow by a little | 963 | 1062 | defeat player_dead, defeat player_dead 141 s | 0 |
| wuzhang | zhuge_liang | defeat base_lost at 471 s (flags, convoy, withdraw done; lure by the fallback; seal done; o_signal open) | 471 | 85 | defeat player_dead, defeat player_dead 49 s | 0 |

Every campaign can be lost (dead and idle runs: 20 of 20 as expected). `plain` (no help) runs have not been done yet.

## Findings and who fixes them
- Director (fixed today): escort `retry.morale` cut the morale of the enemy, not of the player side; officer `goal` was not used by anything (now
  `ally_order goto`, wuzhang Sima Yi); objective `fallback_after` and a default of 180 s for `reach` with `who`; squad `morale` units (0..1); base
  `lose_time` (default 6 s) as a knob for gates that fall too fast.
- ai (officer_ai.gd): a guardian officer cannot obey `ally_order goto`: `_leashed()` is always true for `guardian`, `_leash_limit` clamps its movement
  to the anchor. tong_gate o4 (Cao Cao is a guardian) cannot finish. Fix: `_leashed()` returns false while `ord == O_ATTACK`. Asked, not in yet.
- engine (fixed): `BattleCore._order_ai` passed a Vector2 where OfficerAI.order wants a Dictionary: every `ally_order` and `retreat` raised a script error.
- camp-3 (red_cliffs o3): the bot stood at (52,23) with the goal winch at (40,17), 13 m away, for 400 s (decks and links: is the winch reachable on foot?).
- camp-4 (hefei): the east gate (base_lost watch) falls in the first minute in some runs (6 allies against 6 enemies at 45 s); give the gate `lose_time` or
  more garrison.
- camp-2 (guandu): o2 needs 750 s of fighting with the bot; the campaign timer is 1500 s, so a slow player cannot finish. Consider a lower hp for Yan Liang
  or a longer timer.
- Cost: Director `tick()` averages 0.15 to 0.5 ms; its worst tick was 60 to 190 ms on a loaded Mac (hulao_gate: `sim.spawn_wave` of 12 soldiers took 21 ms).
  CrowdSim.step averages 5 to 13 ms in the big battles.

## Documented keys that nothing reads (survey of the 10 campaign files against all scripts)
- `outro_win`, `outro_lose` (campaign level, all 10 files): no script uses them (ui must show them on the result screen).
- Officer `defeat_style`, `elevation`: only forwarded by the Director; BattleCore does not build them (engine list, not built).
- `officer_set` `waver`, `ai`: not built. `duel` (arena, bare stats), `stealth` command, `link`, `fire_node` visuals beyond `World.ignite`: not built in
  BattleCore (the Director keeps the logic: duel ends by hp or time, the alert meter runs, fire spreads by `fire_attack`).
- `fire_attack.network`: accepted and ignored by design.
- Everything else in the 10 files has a reader (the Director, BattleCore, CrowdSim, NavMap, World or GameData).

## State at 03:05
- Director changes after the table was made (all in gdsim 121 checks 0 failed, official tool; real Godot: 121 checks 0 failed before the last free-mode fix):
  fair `base_lost` (warn, hold, grace), capture needs the player or an allied officer inside, tokens `{player}` and `{courtesy}`, Free Battle,
  ally_order with time 0 (escort), `Director.fill_text`. The real-battle rerun of tong_gate, yiling, dingjun, hefei, red_cliffs and the free-mode runs
  was blocked: the permission classifier denied the next tools/godot.sh command, so they are not done. Free battle was seen working once on
  yellow_turban (officers done at 124 s, commander phase started) before the fix that spawns event officers and clears story flags at tick 1.

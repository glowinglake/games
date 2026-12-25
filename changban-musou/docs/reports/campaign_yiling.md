# campaign yiling (campaign 9): author notes

File: `next/game/data/campaigns/yiling.json`. Source of truth for regeneration: `work/campaign_gen/yiling/gen.py (copy of /tmp/gen_yiling/gen.py)` (writes the file). Preview and walking distances: `work/campaign_gen/yiling/preview.py` -> `preview.png`. Flow test with the real Director: `tools/check/tests/camp5_flow.gd`, started by `tools/check/tests/camp5_run.gd` through `tools/godot.sh` (copy of camp4_flow.gd with ally orders, officer goals, base orders, escort accompany, optional paths).

## Flow (objectives in order)
o_east (escort Xu Sheng's torch team to the East Stockade) -> o_plain (Ding Feng to Wu Ban's plain camp) -> o_ambush (survive 60 s inside the plain, `survive.area`) -> o_west (Han Dang to the West Stockade) ; o_burn (`burn` objective, group `camps`, 6 of 6, active from the start) -> o_liubei (defeat, Liu Bei spawns when the sixth camp burns, retreats at 35 percent hp to Baidi). o_maze is optional (reach `maze_heart`).

## Changes against the brief, with the reason
- o_burn is a `burn` objective, not `capture`: `capture` counts the CURRENT owner, and a burnt camp can flip back to Shu when Shu soldiers outnumber ours (base rule, 6 s). `burn` counts nodes that burnt, which never reverses. The fire node still has `burn_capture`, so the base becomes ours (morale cut, `base_captured`).
- Maze: three `ruin` wall rings (regular 16-, 12- and 8-gons, edge midpoints on the axes) instead of boulder rings, because boulders are not a closed wall for the AI. Gaps east / west / east as in the brief, south gates are `postern` gates (a `small` gate does not fit an edge of 5.4 m). Centre moved to [-92,-68] (the outer ring clears the camp_zhang palisade by about 6 m). Corridors are 4.0-5.5 m wide.
- Soldiers: enemy 240 and ally 60 at the start (brief: 380 and 130), as `garrisons` per camp. Hard cap of living soldiers by CrowdSim slots (slot formula of `crowd_sim.gd _allocate`, tool `work/campaign_gen/slots.py`): enemy 339 slots (`reserve` 71), ally 152 slots (`reserve_field` 119, which only sizes the ally slots because `ally_reserve` is absent), total 491. Scripted waves (about 430 enemy, 160 ally in all) come in batches with `repeat` so that the cap is rarely reached; a wave that finds no free slot is cut short.
- Wind: start [-0.95,-0.31] (west, a little north), dusk [-0.6,0.8] (south-south-west) instead of [-0.7,0.7]. With the Director's wind classes (dot product 0.5) this gives exactly the table of the brief: east to pond 90 s before the shift and a firebreak after; plain to feng 35 s before and 20 s after; zhang to imperial 40 s and 20 s. `gen.py` asserts it.
- Camps are fired by `fire_attack {base}`; the Director's node for the base also exists in the `fire` block (links, `burn_capture`). Pond to plain and feng to zhang have no link (firebreaks).
- The test charge (y_test) has no scripted retreat: 40 Wu soldiers against 52 Shu soldiers die on their own.
- Torch teams: `escort` with `route`, `wait_player 35`, `stop_enemy 7`, `plant 3`, `retry` (reserve captain `torch_res_n` spawns at the start of the route after 20 s, twice; `morale 0` because the Director subtracts the retry morale from team 1). Torch soldiers: `spawn_wave torch true follow <captain>`.
- Rewards and par as in the brief (gold 1800, xp 1400, par 780 s and 460 K.O.).
- Maze fog: two events with `cond` (before or after the wind shift) set the dust and restore the right look after 80 s.
- Added `y_sunset` (message at 840 s) so that the timer is not a surprise.

## Fallbacks (the campaign stays winnable)
| mechanic | if the engine does not build it |
|---|---|
| fire network | `fire_attack` is a circle; camps fall to normal capture; but o_burn needs the nodes (Director logic, no engine part needed) |
| escort route, plant, retry | plain escort to the camp; if the captain dies the old rule is a defeat (retry is in director.gd already) |
| torch soldiers | ordinary Wu soldiers follow the captain |
| `survive.area`, `cond`, `delay`, `grant`, `light` | all read by director.gd today |
| maze | pure geometry, optional |

## Checks
- verified by tool: `python3 tools/check/validate_data.py --campaign yiling` = 0 errors; the 19 warnings are `unread-param`/`unknown-key` for DIRECTOR.md forms that director.gd reads but the validator does not know (checker told).
- verified by tool: `preview.png` LOOKED at; walking times (7 m/s): start to East Stockade 8 s (first goal within 10 s), East to plain 8 s, plain to West Stockade 11 s, start to maze gate 27 s, maze gate to heart 91 m.
- verified by tool (Godot headless through `tools/godot.sh`, the REAL Director with a mock crowd, scripted player that accompanies the torch teams): victory at 317 s; all six main objectives; fire jumps at 139 s (pond, 90 s after east), 160 s (feng, 35 s after plain, before the shift) and 282 s (imperial, 20 s after zhang, after the shift); an idle player loses to the timer at 960 s; player death loses; a second run (a torch captain killed, Feng Xi killed, player teleported through the maze) fires y_feng, y_maze, y_maze_dust_pre, y_maze_end, opens maze_s1..3, hq_north, cf_w, spawns `torch_res_1` after 20 s and still wins.
- not fired in any run: y_maze_dust_post (maze entered after the wind shift; same code as `pre`).
- only read / not verified: BattleCore with the real crowd (the project did not compile at 01:20: nav_map.gd `free()` signature, fx_props.gd, `Hero` type in world.gd; none of them my files), real combat length (estimate 11-14 min, 530 + 270 Shu soldiers, about 550 K.O.), the balance of the ambush (180 soldiers and two officers against 60 allied archers), how the crowd AI walks the maze, any screenshot.

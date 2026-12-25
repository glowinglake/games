# campaign wuzhang (campaign 10): author notes

File: `next/game/data/campaigns/wuzhang.json`. Source of truth for regeneration: `work/campaign_gen/wuzhang/gen.py` (copy; the generators still write the JSON to the absolute path) (writes the file; `--baseline` writes a variant without special mechanics), `preview.py` (top-down PNG + walking distances), `logic_sim.py` (logic-level scripted run). Preview: `/tmp/gen_wuzhang/preview.png`.

## Flow (objectives in order)
o_flag_n, o_flag_s, o_flag_m (three parallel `reach` objectives, neutral flag bases with pickets) -> o_convoy (escort Gao Xiang to the depot) -> o_withdraw (player leaves the valley mouth) -> o_lure (Sima Yi in the bowl) -> o_seal (Jiang Wei's men capture the mouth seal) -> o_signal (beacon hill) -> o_hold (defend_base seal_mouth 90 s while the valley burns) -> o_return (command tent) -> o_last (survive 45 s in the camp) -> o_dawn (defend_base shu_camp 20 s, lets the epilogue play).
Changes against the brief, with the reason:
- (camp-5 review) `o_flags` was one `capture` objective for three flags. The real Director counts the CURRENT owner, and Wei pickets or riders retake a flag as soon as the player leaves, so "all three at once" could not be won (the scripted player circled forever). Now three parallel `reach` objectives (`o_flag_n`, `o_flag_s`, `o_flag_m`); `o_convoy` waits for all three (`after`), `w_flag_*` fire on them, `w_convoy` fires on the last one (`cond` of three `.done`).
- `o_withdraw` (new): the player delivers the convoy inside the bowl, so without it the gates would close on the player. o_lure only starts after the player stood at `mouth_out` [16,10].
- `o_seal` (new, capture of `seal_mouth`): the seal bases start `neutral` (not `player`) so that Wei marching through the neck cannot flip them before the seal (a flipped base would make `base_lost from o_lure` fire at once). Allies capture the base after `w_seal`; `defend_base` then counts real time.
- `o_dawn` (new): victory is checked in the same tick as the last objective, so a 20 s objective keeps the dawn epilogue on screen (works with and without the delayed-action wait of DIRECTOR.md 5.2).
- Gates: kinds are `town` for `gate_mouth`, `gate_rear`, `wei_gate_s` (a `great` gate has a 26 m mass and does not fit a 16 m or 32 m wall, MAP_KIT 9.1). Palisade has fixed thickness, stone height is limited to 10, the south valley wall and the rear wall run in the direction that puts the battlements on the outside.
- The `field_mid` enter trigger of the brief is dropped: the convoy walks the same road, so it would fire in phase 1. The counterattack now comes with the rain (`w_counter`, flanks at [-24,-44] and [-24,60]).
- Wei River moved to z = -118 (bank at -98) and the pontoon sits on the north edge, so no water enters the walkable rectangle except the 2 m edge strip.
- Waves larger than 60 are split into several `spawn_wave` actions. Start soldiers: enemy 280, ally 100, `soldiers.reserve` 200 (camp-3 asked the same of engine). Total scripted enemy waves 732 (about 1010 Wei soldiers over the battle).
- The brief's ally retreat in the tent scene is not used (the player already holds the camp alone-ish; it only makes the last fight harder).
- `w_help` (hp below 25 percent): 40 allied soldiers, no `pos` (off-camera near the player, DIRECTOR.md 4).

## Special mechanics (all in `add_specials()`; form of docs/DIRECTOR.md) and their fallbacks
| mechanic | form in the file | if the engine does not build it |
|---|---|---|
| Heaven's Lock | `hp_floor` 0.35 on sima_yi (0.15 on the sons), `officer set hp_floor 0.20` at the rain | `w_lock_fallback`: Sima Yi withdraws below 30 percent (only between o_signal and o_hold with `cond`); `w_decoy`: if he dies before the lure, a "decoy" is replaced by a fresh Sima Yi |
| march into the valley | officer `goal depot`, `officer set speed 0.8`, speed 1.2 after 150 s | the waves use `advance to depot`; Sima Yi hunts the player |
| lure | `reach` `valley_bowl` with `who sima_yi` | Director without `who`: the player entering the bowl completes it (no soft lock, gates still open) |
| seals | `open_gate open false`, lose `base_lost` with `from o_lure until o_hold` for both seals | gates stay open; the seals only matter through o_seal/o_hold |
| valley fire | top-level `fire` block (one field, 5 m/s, no wind, cells burn 85 s), 6 ignition `fire_attack` with `field`/`spread`, one plain circle, 5 timed blasts (r 6, 3 s) | plain circles of r 12 at the 6 points + centre (today's `fire_attack`) |
| rain | `weather` with `ramp`, `fog`, `slick`, `fire_attack stop`, gates reopen | only `weather rain` is applied; the fire ends by itself after 90 s |
| night, dawn | `weather` `time`, `sun`, `fog`, `ramp` | look stays |
| convoy | objective `route`, `speed 3`, `wait_player`, `stop_enemy`, `retry {gao_xiang, 20 s, 2}` | plain escort (follows the player); if Gao Xiang dies the Director ends the battle (old rule) |
| last night | `survive` with `area shu_camp` | survive counts everywhere |
| epilogue | `delay` on says, `camera cinematic` + `lock_input`, fade, Wei retreat at 8 s | everything plays at once, o_dawn keeps the victory 20 s away |

## Checks
- verified by tool: `python3 tools/check/validate_data.py --campaign wuzhang` = 0 errors; the warnings left are only `unread-param`/`unknown-key` for the [new] forms of DIRECTOR.md that the Director/validator do not read yet (checker was told).
- verified by tool: `preview.py` (LOOKED at the image): walls, gates, areas, bases, officers; walking distances at 7 m/s: start to first flag 11 s, flag to flag 10-16 s, camp to depot 26 s, depot to mouth_out 9 s, mouth_out to beacon 16 s, beacon to seal 18 s, mouth to command tent 21 s.
- verified by `logic_sim.py` (my own logic-level run, NOT the real Director, no combat, no AI): ideal scripted player completes 10/10 objectives and wins after 8.1 min of pure movement and waiting; 13 of 17 events fire (the other four are conditional: hp_below for Sima Yi and the player, the decoy); idle player loses to the 1200 s timer; no soft lock in the objective chain.
- not verified: any engine run (Godot not started), gdsim run of the real Director (tools/check/gdsim.py does not exist yet; `tools/check/tests/camp4_flow.gd` is a ready harness for it), real length (estimate 11-14 min with fights), K.O. count (estimate about 550 of about 1010 Wei soldiers), balance of the seal fight (110 outside + the trapped column against 90 allies), `retry`, `route`, `field` fire (not read by director.gd yet when this was written).

## Flow test with the real Director (camp-5, after the review)
`tools/check/tests/camp5_flow.gd` (run by `tools/check/tests/camp5_run.gd` through `tools/godot.sh`): the scripted player wins wuzhang at 401 s (about 513 K.O. of the mock crowd), an idle player loses at 1200 s, player death loses. Not exercised: `w_floor`, `w_lock_fallback`, `w_help`, `w_decoy` (hp conditions) and any real combat.

## Soldier cap (camp-5, 2026-12-23)
Enemy start 150 (was 280), `reserve` 162: CrowdSim slots enemy 340, ally 142, total 482 (`work/campaign_gen/slots.py`). Pickets 12/12/18, flag waves 40/30/40/30, convoy raiders 24+24, Sima column 40+40, seal attackers 28 x2 in two batches (`repeat`), rain 30, counterattack 40/35/30, tent 20+20. `par.kos` 370 (the validator wants at most 2.5 x enemy).
Open: `goal` and `speed` of officers are not implemented in the engine (battle_core.gd spawn_officer ignores them, OfficerAI has no set_goal). Sima Yi therefore walks only when the player is near; o_lure can stall until the timer. Told `ai` (2026-12-23 01:55).

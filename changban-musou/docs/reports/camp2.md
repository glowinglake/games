# Campaign author camp-2: guandu (3) and changban (4)

Files: `next/game/data/campaigns/guandu.json`, `changban.json` (products of `work/camp_author/gen_guandu.py`, `gen_changban.py`; keep both).
Plan render: `python3 work/camp_author/plan.py <id> out.png`. Tests: `tools/check/tests/camp2_flow.gd` (real Director, mock crowd; run by `camp2_run.gd`),
`camp2_autoplay.gd` (real BattleCore, bot; modes win/cheat/idle/dead), `camp2_nav.gd` (NavMap walks), `camp2_grid.gd` (ASCII free map).

## Changban (order 4, difficulty 4, zhao_yun)
- Map 240 x 200 keeps the present look (sky, sun, fog colour, nine fire pits, palisade with 10 m gate, tents, boulders). New: river with 16 m bridge, burnt hamlet and well, wagon ring, Cao mound, east oak wood.
- Flow: 40 KOs -> duel Xiahou En (Qinggang buff) -> capture wagon circle -> search hamlet (hint circle) -> carry A-Dou, escort Lady Mi 280 m (Zhang He chase, fire wall, Wen Pin) -> hold bridge 150 s with Zhang Fei, then Cao Chun. Optional red tent (daughters).
- Forms used: carry, buff, weather (sun/fog ramp), reach hint_radius/reveal, when.cond, delay, speaker "player", skip_if_player, officer hp_floor, retreat, soldiers.garrisons, lose from/until, timer 1500 s.
- Texts use the tokens `{player}` (hero name) and `{courtesy}` (courtesy name) (Director.fill_text; ui fills intro/outro). No line names Zhao Yun or Zilong any more.
- Deviations from the brief: no base_lost lose (bridge hold was unwinnable in the real core): losing the bridge head is a soft failure (event c_head_lost, timer reset, 10 spearmen); Lady Mi hp_mult 2.0 + hp_floor 0.12; Zhang Fei hp_floor 0.15; 20 bridge defenders by event, not garrison.

## Guandu (order 3, difficulty 3, cao_cao)
- Map **250** x 200 (brief: 240; the strip behind Wuchao east wall was 2 m, now 7 m; north postern is a 4 m small gate). Dawn with pre-dawn sun/fog override (no predawn time).
- Flow: Baima siege camp, Yan Liang (Guan Yu, Zhang Liao) -> Guandu briefing, night -> disguise with 3 checkpoints (Guard) -> Wuchao: five granaries, Chunyu Qiong, alarm, Xu Chu -> Yuan Shao arrives (4th granary or hidden timer) -> dawn.
- Forms used: stealth block + alert, fire block + fire_attack, weather light, timer (dawn 960 s lose, relief 540 s hidden), hp_below + retreat counts_as_defeated, cond events.
- Deviations: five capture objectives o5a-e (a checklist) instead of one burn count: done objectives stay done when a base flips back, and `burn` gives no marker pos. Event `g_four_without_*` + helper objective `o_arrived` start Yuan Shao after any four. `alert_above` 99.9 (strict `>` against clamp 100). Exposed relief cut 90 s. Lose timer 1800 s. Yan Liang level 1.1, his guards hold at the canopy. Baima houses moved (hall 0.7): 0 pockets now (were 2). Granaries need the player or an allied officer inside (Director `capture_needs` default "officer").

## Checks
Verified by tool:
- `validate_data.py --partial --campaign changban guandu`: 0 errors; warnings only for [new] forms the validator does not know (delay, cond, garrisons, stealth, fire, hint_radius).
- `tools/world/check_map.py`: both maps, all bases reachable, 0 pockets (changban); guandu 2 small pockets, arena-free warnings only.
- Real BattleCore autoplay, mode `win` = HELPED bot (dmg_in 0.05, dmg_out 3.0; proves flow, not balance), after the capture rule and token changes: changban VICTORY 418 s (A; 294 KOs in the first run), guandu VICTORY 425 s (A; 207 KOs in the first run; g_picket_answer unfired: the bot never answers the pickets). A guandu `cheat` run (bosses at 30 %) won at 442 s.
- Real core, mode `hard` = normal damage values, poor bot (no guard or dodge): changban lost at 302 s in the escort (Wen Pin at the east breach), guandu lost at 80 s to Yan Liang (he was at 95 % hp). After Yan Liang level 1.3 -> 1.1 and his guards holding at the canopy (14 + 8, no hunt waves) the same bot died at 88 s with him at 26 % hp. Balance is NOT tuned beyond that: waiting for the average-player bot of `crowd`.
- Real-core idle player loses (changban 90 s, guandu 212 s: killed); player death loses (both, 22 s).
- Mock flow test (real director.gd): changban 11/11, guandu 9/9: scripted win (changban 6.7 min, guandu 4.3 min), idle loses by timer (1500 / 1800 s), player death, Lady Mi / A-Dou death lose, teleport "strange order" runs finish, forced c_daughters, alert 100 fires g_alarm and g_exposed.
- NavMap walks (`camp2_nav.gd`, fields built first): 8 guandu pairs all reachable (east bank to granary 1 141 m; granary 2 to granary 5 311 m, because trees and the wall close the north strip).
Only read: music/ambience keys, text lengths (validator), look of the map (plan render only).
Not verified: any rendering or screenshot, a human playtest, the stealth success path (Guard at all 3 checkpoints) in the real core (mock only), hard difficulty, hero other than defaults, free-battle override of objectives (lead).

## Known weak points
- Guandu stealth: the real-core bot never guards, so the quiet path is not played with the real crowd. Granary capture rule (player or allied officer inside) is checked by the real-core win run only.
- Nav: the lazily built flow fields starve under the crowd (fields "not ready" for long phases; bot stalled 200 s at a wall until the test forced the build). Officers may idle the same way; owner: engine/ai.
- Changban: Lady Mi and A-Dou use hp_floor and hp_mult to survive the bridge; Hard may still be unfair at the roar. If the player is Zhang Fei, his scripted lines to {courtesy} are spoken to himself. Buff applies to team 0 (Director forwards only team).
- Open requests (sent, no reply seen): ai (buff who/fx, retreat ids skip dead, alert_above 100, lock burned bases / `burn` pos), engine (ally_order at battle_core.gd:871 seems fixed), ui (carry bar, defend timer, escort arrow).

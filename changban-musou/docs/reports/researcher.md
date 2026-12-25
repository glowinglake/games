# Researcher report (2026-12-22)

## Delivered
- `next/game/data/index.json`: 30 playable hero ids (10 Shu, 10 Wei, 10 Wu), 6 enemy-only ids in `other`, 10 campaign ids in difficulty order. Written first; ids did not change afterwards.
- `docs/HEROES.md` (about 560 KB, 1,694 lines): comparison table of 36 figures, proof section, coverage matrix, research notes, then one design brief per figure (36 x 15 move lines = 540), then sources (169 de-duplicated lines).
- `docs/CAMPAIGNS.md` (about 325 KB): overview table, unlock plan, difficulty curve, engine-request summary, then 10 campaign briefs (map sketch with metre coordinates, bases, officers, 4-7 objectives, 14 or 13 events with dialogue, unique mechanic, rewards), then sources (103 lines).
- Working parts (raw per-author files) stay in `/tmp/researcher/parts/`; the assembler is `/tmp/researcher/build/assemble.py` (rerun it after editing a part). /tmp is wiped on reboot; copy the parts if they matter.

## Verified by script (python3, no engine)
- 36 distinct weapon families, rhythm tags, effect tags; no pair shares weapon, rhythm, or effect.
- All 36 ids in index.json have a HERO block; every block has all 15 move ids (L1-L5, H1-H5, JL, JH, DA, MU, MF); all 540 move names are unique (7 duplicates found by the first scan were renamed: Throne Collapse, Magpie Plunge, Dipper Plunge, Iron Cyclone, Keg Drop, Crescent Snag, Girdle Spiral; one more, Landslide Drop, found by the assembler).
- 7 women among the 30 playable heroes (huang_yueying, zhurong, zhen_ji, cai_wenji, sun_shangxiang, da_qiao, xiao_qiao).
- Campaigns: table coordinates for bases, officers, and spawns lie inside each map size; every hero id used in officer tables exists in index.json; unlock lists match the plan (27 unlocks + 3 starters = 30 heroes).

## Only read, not verified
- Historical and novel facts come from what the 12 subagents opened through WebSearch and WebFetch; I did not re-open their pages. Each fact carries a label ([history], [novel], [opera/folk], [invented]); the label inside each brief is the authority.
- Popularity evidence is informal (no large poll exists online). The notes say so.
- No move, number, or map was playtested. No engine was run (rule 1). Damage, timing, and ranges are design values for the authors and the engine owner to tune.

## Things the next owners must know
1. The lead's brief said 17 moves per hero; the required ids are 15 (L1-L5, H1-H5, JL, JH, DA, MU, MF). Every hero has all 15.
2. `lunge` has two units: Shu part 1 (zhao_yun, guan_yu, zhang_fei, zhuge_liang, ma_chao) uses m/s as in `combo.gd`; all other parts give total metres. HEROES.md section 4 explains the conversion.
3. Zhao Yun's block records the real numbers of `combo.gd`; new items are L5, DA, MF, and tiers.
4. Enemy-only officers use boss HP multipliers (hp 400-900 as multiples of 100 are stated in their blocks).
5. Dramatizations that differ from history are listed in each campaign's "Game changes" (for example Zhang Jiao as living boss in the Changshe finale; Liu Bei, Guan Yu, Zhang Fei arriving at the finale).
6. A campaign's default heroes are always selectable in that campaign even if still locked (UI and Profile need this rule).
7. Engine requests (fire simulation, stealth and alert, carry, decks and chains, build site, rider soldiers, duel, reserve counter, zones and buff, squads, escort route, hp_floor, weather params) are summarised in CAMPAIGNS.md. Most blocks state a fallback; the owners decide what to build.
8. Hero authors: the HERO comment line at the top of each block is machine-readable (`id|kingdom|gender|weapon|rhythm|effect|element|stance`).

# CAMPAIGNS: 10 campaigns on 10 different maps (design briefs)

Owner: researcher. Status: complete first version, 2026-12-22. Campaign ids and order are final and match `next/game/data/index.json`. Difficulty rises from 1 to 10 in the order given.
Each block is a brief that a campaign author turns into `data/campaigns/<id>.json` (ARCHITECTURE section 6). Coordinates are `[x, z]` in metres with the origin at the map centre, x east, z south; yaw 0 faces +Z (south). Facts are labelled [history] or [novel]; the "Game changes" list in each block says what the game dramatizes and why.
Every campaign has its own map theme, time of day, weather, and unique mechanic. The mechanics need engine and AI support; the section "Engine requests" lists every "Engine request" and each block states a fallback that uses only the closed event lists of ARCHITECTURE section 6.

## Overview

| # | id | Title | Year, season | Map theme | Time and weather | Kingdom, default hero | Unique mechanic | Difficulty |
|---|---|---|---|---|---|---|---|---|
| 1 | `yellow_turban` | Fire at Changshe 長社火攻 | 184, summer | marsh | night, west gale, clear then storm | wei, cao_cao | Windward fire attack on the reed camps (fire spreads with the wind, creeks stop it), then capture storm altars | 1 |
| 2 | `hulao_gate` | Hulao Gate, the Tiger Cage 虎牢關 | 190, early spring | fortress | misty dawn, fog | shu, guan_yu | Gate ram and siege ladders, Hua Xiong duel, then the Three-Hero Duel with Lu Bu (allies tag in) | 2 |
| 3 | `guandu` | Guandu: The Night Raid on Wuchao 官渡烏巢 | 200, autumn (10th month) | autumn_plateau | pre-dawn to sunrise, cold fog | wei, cao_cao | Night raid in disguise: alert meter, burn five granaries at Wuchao | 3 |
| 4 | `changban` | Changban: The Dragon at the Bridge 長坂 | 208, autumn | plains | dusk, embers, smoke | shu, zhao_yun | Search and rescue of Lady Mi and A-Dou (carry mechanic), break out, hold the bridge with Zhang Fei | 4 |
| 5 | `red_cliffs` | Red Cliffs 赤壁 | 208, winter solstice | river_night | night, south-east wind arrives | wu, huang_gai | Chained fleet of walkable decks: fire ships and winches, fire spreads along the chains | 5 |
| 6 | `tong_gate` | Tong Gate 潼關 | 211, late autumn | snow | overcast noon, first snow, grey | wei, xu_chu | Build and hold the frozen sand fort, bare-hand duel, escape by boat under cavalry charges | 6 |
| 7 | `hefei` | The Eight Hundred at Hefei 合肥之戰·逍遙津 | 215, late summer | castle_town | dawn, heavy rain | wei, zhang_liao | 800 chargers: break through to the banner in a time limit with a reserve counter, then hold the ford and the broken bridge | 7 |
| 8 | `dingjun` | Signal on Mount Dingjun 定軍山 | 219, spring (1st month) | mountain | clear bright afternoon, wind | shu, huang_zhong | Ambush on signal: hold the plateau until the red flag drops, then a downhill charge with speed and damage bonus | 8 |
| 9 | `yiling` | Fire on the Linked Camps 火燒連營 | 222, summer | forest_fire | hazy noon to red dusk, embers, ash | wu, lu_xun | Linked wooden camps burn: escort torch teams, wind-driven fire chain, Shu morale bar | 9 |
| 10 | `wuzhang` | Rain over Shangfang Valley 五丈原 | 234, autumn | canyon | dusk to stormy night, then rain | shu, zhuge_liang | Valley fire trap on Sima Yi, then rain ruins it and the player must survive; epilogue with the wooden statue | 10 |

### Progression and unlock plan

- Starting heroes: zhao_yun (Shu), cao_cao (Wei), sun_ce (Wu). A campaign's `default_heroes` are always selectable in that campaign, even if still locked.
- Each campaign unlocks 3 heroes (`rewards.unlock_heroes`) and the next campaign (`rewards.unlock_campaigns`). 27 unlocks plus 3 starters cover all 30 heroes.

| Campaign | Unlocks heroes | Unlocks campaign |
|---|---|---|
| yellow_turban | guan_yu, zhang_fei, liu_bei | hulao_gate |
| hulao_gate | xiahou_dun, zhang_liao, huang_gai | guandu |
| guandu | xu_chu, xu_huang, dian_wei | changban |
| changban | zhuge_liang, huang_zhong, cai_wenji | red_cliffs |
| red_cliffs | zhou_yu, gan_ning, xiao_qiao | tong_gate |
| tong_gate | ma_chao, sima_yi, zhen_ji | hefei |
| hefei | sun_quan, sun_shangxiang, cao_ren | dingjun |
| dingjun | huang_yueying, taishi_ci, da_qiao | yiling |
| yiling | lu_xun, zhurong, meng_huo | wuzhang |
| wuzhang | none (ending, all free-battle options) | none |

### Difficulty curve

Enemy soldiers on the map and officer level both rise, and each campaign adds one new threat that the earlier one taught: fire (1), duels and gates (2), stealth and timers (3), escort and protection (4), fire on a network (5), cavalry charges and building (6), time limit and reserve (7), signal timing and terrain bonus (8), fire chain with morale (9), a trap that fails and a boss who cannot be killed (10). Officer levels run from about 1.0 (campaign 1) to about 2.2 (campaign 10); see the Difficulty notes of each block.

### Enemy-only officers in campaigns

lu_bu, hua_xiong, dong_zhuo in hulao_gate; zhang_jiao in yellow_turban; yan_liang and yuan_shao in guandu. All other opponents are generic officers or playable heroes on the enemy side (ma_chao in tong_gate, cao_cao in red_cliffs, sun_quan and gan_ning in hefei, liu_bei in yiling, sima_yi in wuzhang).

## Conventions of the authors

> Conventions in campaigns_1_2:

> Conventions used in both blocks (so the author and the engine read the same thing):
> - Map coordinates: [x, z], x east, z south, origin at map centre. Yaw 0 faces +Z (south), 90 faces east, 180 faces north, 270 faces west.
> - `owner: player` means the player side (team 0). `enemy` is team 1.
> - `say(n)` in an event means: show the n dialogue lines of that row, in order, about 3.5 s each. `[H]` = history, `[N]` = novel, `[I]` = invented for the game, `[O]` = opera/folk.
> - Param names inside `do` are proposals that stay inside the closed event list (say, spawn_officer, spawn_wave, open_gate, weather, music, objective_add, fire_attack, morale, camera, retreat, timer); the few params that go beyond are collected under "Engine request" in each block. `say{speaker: "hud", text}` is a HUD message. A win is checked automatically when all main objectives are done.
> - A base that is the target of an objective stays inactive (not drawn, not capturable) until that objective opens. The minimap marks the targets of open objectives, so no extra marker event is needed.
> - A wall archer group is a named soldier group (`wall_w`, `wall_gate`, `wall_e`). `morale{group: <name>, delta: -100}` makes that group abandon its post (removed from play).
> - Sketch scale: 1 column = 4 m, rows as stated in each legend. Objects are snapped to the nearest cell, so +-2 m error is normal. Tick numbers on the borders are metres.
>
> ---

> Conventions in campaigns_3_4:

> Conventions used in both blocks (for the authors):
> - Coordinates are [x, z] in metres, x east, z south, origin at map centre, yaw 0 faces +Z. Both maps are [240, 200]: x in [-120, 120], z in [-100, 100].
> - Speaker `Player` = the hero that the player chose (HUD shows the hero name). Other speaker names are fixed. Every `say` lasts 2.5 s + 0.045 s per character.
> - Level scale: campaign 3 base level 1.27, campaign 4 base level 1.40.
> - `ally` means team 0 (player side), `enemy` means team 1. Where a `when` or `do` param is not in ARCHITECTURE section 6 or in `docs/reports/director.md`, it is marked (param) and is explained in the "Engine request" text of the block. Every Engine request has a fallback that uses only the existing closed lists, so the campaign still works if a request is refused.
> - Chinese lines marked [novel] were checked against the text of Romance of the Three Kingdoms on zh.wikisource.org (chapters 30 and 42).
>
> ---

> Conventions in campaigns_5_6:

> Conventions for both blocks (so the author can read the events table without guessing):
> - Every `do` action may carry `delay` (seconds after the event fires). This is Engine request "delay", shared by both campaigns.
> - `say` {speaker, text}; the speaker "Huang Gai" (campaign 5) and "Xu Chu" (campaign 6) is the player hero, shown under the name of the chosen hero.
> - `spawn_wave` {team, kind (spear|sword|archer|captain|rider), count, at [x,z], spread (m), ai (charge|hold|target:<id>)}.
> - `retreat` {who (officer id or "soldiers"), team, to [x,z]}: the unit runs to `to` and is removed. A retreating officer fires `officer_dead` with `fled:true`, and that satisfies a `defeat` objective. An officer on a deck uses a small-boat fx and ignores the nav mesh (no path needed). If the engine does not do this yet, treat it as a bug report to Engine.
> - `weather` {type, intensity 0..1, wind {dir [x,z] (direction the wind blows TO), speed}, ramp (s)}. `morale` {team, delta}. `music` {track, intensity}. `camera` {mode (focus|pan|shake), at or from/to, time}.
> - Positions are [x,z] in metres inside the map. Yaw 180 faces north (-z).
>
> ---

> Conventions in campaigns_7_8:

>

> Conventions in campaigns_9_10:

> Two campaign briefs (9 yiling, 10 wuzhang) in the CAMPAIGN_TEMPLATE format. Facts are labelled [history], [novel], [opera/folk] or [invented]. Coordinates are [x, z] in metres: x east, z south, origin at map centre, yaw 0 faces +Z (south), yaw 90 faces +X (east), yaw 270 faces west. Every sketch cell is 4 m wide and 6.67 m tall; ticks are every 20 m.
>
> **Event and objective parameter conventions used in both blocks** (these name the params of the closed event list; the engine owner may rename them, but the meaning must stay):
> - `say {speaker, text, time}`; `music {track, intensity 0..1, fade}`; `camera {mode: pan|peek|cinematic|fade, target: id or [x,z], time, lock_input}`; `timer {id, time, text}` (HUD countdown); `morale {team, delta}` (team 1 = enemy).
> - `spawn_wave {team, pos, count, mix, order: attack <id>|defend <id>|follow <id>|roam, retreat_at}`; `spawn_officer {id}` (data from the Officers table, uses its `pos`); `retreat {id or team, to, speed, leave: true|false}` (an officer that reaches `to` with `leave: true` leaves the map and counts as defeated for a `defeat` objective); `open_gate {id, open: true|false}` (false closes it).
> - `weather {kind, fade, time: noon|dusk|night|dawn, sun:{elev,azim,color,energy}, fog:{density,color}, wind:[x,z], slick}` (every field optional; `slick` 0..1 = movement penalty on wet ground).
> - `fire_attack {pos or base, radius, spread, dps, duration, delta, blasts, stop}` (details in each Unique gameplay idea).
> - Any `do` entry may carry `delay` (seconds after the event fired). The result screen waits until all running `do` entries finish (max 40 s), so epilogue scenes play before victory.
> - Objective extras: `escort` has `dest` (base id), `route`, `retry`; `survive` may have `area` (timer runs only while the player is inside); `reach` may have `who` (officer id; default is the player). Lose entries may have `from` and `until` (objective ids; the entry is active only between them).
> - Officer extras: `goal` (base id the AI walks to and attacks; it fights only enemies within 10 m of its path) and `hp_floor` (fraction; the officer cannot fall below it).
>
> ---

## Engine requests (summary; details and fallbacks are in each block)

| Campaign | Request |
|---|---|
| yellow_turban | `fire_attack` simulation on named `dry_reed` fields (wind vector, spread per direction, burn time, damage, panic AI, credit to player); officer `shield {until: objective}`; `spawn_officer.skip_if_player`; `when.cond` and `id_prefix`; ally retreat and return rule |
| hulao_gate | `open_gate` styles (door, ram, ladder) with wall ids and named soldier groups; tag rotation (`retreat` with protect and return, `morale` heal and gauge and waver); officer `defeat_style: withdraw` and cosmetic `elevation` |
| guandu | `stealth` and `alert` system (disguise, alert meter, checkpoints, HUD bar); `light` event (sun and fog blend); `timer` with HUD countdown; objective `progress` |
| changban | `carry` (A-Dou as a pseudo ally on the player's chest with shared damage); `buff`; `light`; `reach` objective `hint_radius` and `reveal` |
| red_cliffs | `map.decks` and `map.links` (walkable deck network over water), `fire_attack` with `network: true`, objective type `burn`, `delay` on every do-action |
| tong_gate | `build_site` bases and `raise_wall`; soldier kind `rider` (charge lines, trample, dismount); do-action `duel`; `delay` |
| hefei | `ally_reserve` counter and `reserve_empty` lose type; `retreat` with `leap` and `counts_as_defeated`; officer `min_hp_pct` |
| dingjun | `map.zones` (plateau and slope with downhill speed and damage modifiers); `buff` (signal); soldier `squad` ids; `enter` on named zones |
| yiling | base-linked `fire_attack` with wind-driven chain and morale bar; `escort` route and torch soldiers; `grant` (hp and gauge); `weather` params and `survive.area` |
| wuzhang | officer `goal` and `hp_floor`; `reach.who` and `enter.who` for officers; lose entries with `from` and `until`; `fire_attack` ignition and blasts; `weather` slick; camera `cinematic` and `fade`; result screen waits for running do-entries |

The engine owner and the ai owner decide which requests to build. Where a request is refused the block's fallback applies (most blocks state one; read the block).

---

## 1. Fire at Changshe 長社火攻 [yellow_turban]

- **Meta:**
  - Year and season: 184, summer (5th-6th month; Wikipedia dates the Changshe victory between 28 May and 25 June 184) [H].
  - Place: Changshe 長社, Yingchuan commandery, east of modern Changge, Henan [H]. The finale is moved here from Guangzong 廣宗 in Ji province (modern Guangzong County area, Hebei) [I].
  - Time: night, from the second watch (about 21:00) to the grey before dawn; steady gale from the west; clear sky, a half moon, no rain until the finale storm.
  - Difficulty: 1. Protagonist kingdom: wei. Playable kingdoms: all (any unlocked hero; the start roster is zhao_yun, cao_cao, sun_ce). default_heroes: ["cao_cao"] (always selectable).
  - Unlock list: guan_yu, zhang_fei, liu_bei. Next campaign: hulao_gate.
  - Music: `bgm_yellow_turban` (mood: tense night march, then roaring fire, then eerie storm). Ambience: `amb_yellow_turban` (crickets, frogs, wind through dry reeds, far drums, fire crackle fades in when the first field burns).
  - Estimated play time: 9-11 minutes.
  - Note on Cao Cao: he is about 29 in 184 [H], the hero model is the older one; write and voice him young, keen, a little cocky.

- **History in short:**
  1. [H] The Yellow Turbans wore yellow headscarves and followed Zhang Jue, a healer-preacher who drew crowds with "curative water" and flute music; the revolt broke out in 184 (Wikipedia, Yellow Turban Rebellion).
  2. [H] In Yingchuan and Runan the rebel general Bo Cai first beat Zhu Jun, then besieged Huangfu Song in Changshe; the garrison was small and afraid (Hou Hanshu, via Baidu and Wikipedia pages on Huangfu Song).
  3. [H] The rebels had camped in grass. A strong wind rose in the night. Huangfu Song had torches prepared on the walls, sent picked troops out beyond the siege ring to set fires and shout, answered with torches from the wall, beat drums and charged. The rebels, who were inexperienced, panicked and scattered (Baidu and Wikipedia pages on Huangfu Song).
  4. [H] Cao Cao, a cavalry commandant, arrived with cavalry by court order; Huangfu Song, Zhu Jun and Cao Cao together broke Bo Cai and killed tens of thousands (Wikipedia: between 28 May and 25 June 184).
  5. [N] Huangfu Song says "the rebels rely on straw for their camp, we should use fire"; every man cuts a bundle of dry grass and lies in ambush; after the second watch a gale blows and they all light their fires at once; the killing lasts until daybreak. Zhang Liang and Zhang Bao run out of the flames and meet a troop with crimson banners led by Cao Cao (5,000 men, narrow eyes, long beard). Liu Bei and his brothers see the flames from far away and arrive too late (Wikisource, Chapter 1).
  6. [H] Zhang Jue himself was not at Changshe. He died of illness in Oct 184 at Guangzong; his body was dug up and beheaded. Huangfu Song then beat Zhang Liang with a feint of weakness and a night attack in Nov-Dec 184 (about 30,000 killed, about 50,000 drowned in a river). Zhang Bao died at Xiaquyang a month later (Wikipedia, Yellow Turban Rebellion).
  7. [N] Zhang Bao calls up wind, thunder and a black haze; Zhu Jun's counter is to pour pig, ram and dog blood and filth from the hilltops, and the storm stops at once (Wikisource, Chapter 2).
  - **Intro text (for `intro`, 4 short paragraphs):** "Summer, the first year of the Yellow Heaven. A hundred thousand yellow headscarves have turned Yingchuan into a sea of tents." / "Huangfu Song holds Changshe with a few thousand frightened men. The gate has been shut for three days." / "Bo Cai's army sleeps in dry reeds, camp touching camp. A west wind has risen. A young cavalry commandant, Cao Cao, has an idea about the wind." / "Take the torches out by the west lane. Fire runs with the wind."
  - **Game changes:**
    - Cao Cao does not arrive after the battle. He leads the torch party and later holds the east lane (the novel's crimson banners). Reason: the player must be the one who sets the fire.
    - "Grass" becomes three dry reed fields in a marsh, split by creeks. Reason: the contract theme is marsh/reeds, and the creeks give the fire a readable shape (firebreaks) and make the player light more than one fire.
    - The wind is a fixed gale from the west, shown on the HUD. History and novel only say "strong wind"; the fixed direction makes the lesson clear.
    - Zhang Jiao is a living boss at a Yellow Heaven altar in the north-east corner [I]. History puts him 600 km away and already dying; the contract asks for a novel-style finale. His storm is taken from Zhang Bao's sorcery [N]; the blood-and-filth counter [N] becomes "capture three storm altars".
    - Liu Bei, Guan Yu and Zhang Fei arrive in time for the finale as allies (the novel has them arrive too late). Reason: this is the unlock reward and a first meeting with the heroes of the next campaign.

- **Map:**
  - Theme: marsh (dry reeds). Size [240, 160] (x -120..120, z -80..80). Seed 184. Time: night. Sky: `night_stars_clear` (any starry HDRI).
  - Sun (moon): {elev: 42, azim: -50, color: "#8fa8d8", energy: 0.30}. Fog: {density: 0.006, color: "#1a2335"}. Weather: clear; events switch to embers (first fire), rain (storm), clear (end).
  - Music: bgm_yellow_turban. Ambience: amb_yellow_turban.
  - Ground layers: `dry_reed` (flammable, tan #b29c52, the three reed fields), `wet_mud` (creek banks and causeways), `packed_earth` (town yard, west lane, east stockade ground, altar ground), `dry_grass` (verges), `ash` (what a burnt cell becomes, dark grey #2b2a28).
  - Flammable fields (ground layer `dry_reed`, polygons):
    - reed_n: [[-82,-80],[62,-80],[62,-34],[-82,-34]] (about 1,650 cells of 2 m).
    - reed_c: [[-82,-26],[62,-26],[62,26],[-82,26]] (about 1,870 cells).
    - reed_s: [[-82,34],[62,34],[62,80],[-82,80]] (about 1,650 cells).
  - Terrain features (all hills lie outside the walkable rectangle; each footprint starts at the border): N ridge hills [-60,-112] r32 h12, [50,-114] r36 h16, [108,-110] r30 h10; S ridge hills [-30,112] r34 h10, [70,112] r32 h14, [-100,108] r24 h8; E foothills [158,-20] r38 h40, [156,50] r36 h30. West side: no hills, the town of Changshe occupies the strip x -120..-100.
  - Walls (polylines): town wall north part [[-100,-80],[-100,-9]], south part [[-100,9],[-100,80]] (gate gap z -9..9, 18 m, open at start, id `g_town`); two gate towers (circle obstacles r3) at [-100,-12] and [-100,12]; rebel carts and wicker shields as short wall pieces [[-88,-22],[-88,-12]] and [[-88,12],[-88,22]] (they squeeze the gate exit into a 24 m lane); east stockade palisade [[80,-10],[108,-10],[108,30]] (open to the west and south).
  - Water (polygons, deep, not walkable, not flammable, stop fire): creek N z -33..-27 and creek S z 27..33, both from x -88 to 68, each cut by three 4 m plank causeways at x -72..-68, -2..2 and 56..60 (causeways are walkable and not flammable). So creek N polygons: x [-88,-72], [-68,-2], [2,56], [60,68]; same for creek S.
  - Props: dry reed tufts about 5,200 (1.5-1.9 m high, sway with `World.wind()`); yellow tents: 14 around Bo Cai's tent, 8 in the north camp, 8 in the south camp; cooking fires 10 per camp (visual only, never ignite anything); yellow banners 45 (camps, stockade, altar); three torch caches (straw bundles, oil jars, a lit brazier) at [-85,0], [-85,-56], [-85,56]; dead willows 12 along the creeks; grain carts 10 and sacks 20 in the east stockade; Han torches on the town wall 20 (warm light); altar platform: 3-tier round stone platform r8 at [95,-56] with six 8 m yellow poles; three storm altars (6 m pole with talisman strips and a bronze drum) at the altar points; siege rubble and dead rebels as decals near the west lane (30).
  - Landmarks (name, pos, radius, purpose):
    - Changshe East Gate: [-100,0] r10 (start area, base to defend).
    - torch_mid: [-85,0] r4 (first, tutorial fire; 25 m from the start).
    - torch_north: [-85,-56] r4; torch_south: [-85,56] r4 (the other two fires).
    - central_camp: [10,0] r14 (Bo Cai's Great Tent). north_camp: [-10,-56] r12 (Zhang Bao). south_camp: [-8,56] r12 (Zhang Liang).
    - causeways: [-70,-30], [0,-30], [58,-30], [-70,30], [0,30], [58,30] (the only dry crossings; chokepoints).
    - east_stockade: [92,10] r14 (where the fleeing army gathers; far from the fire).
    - heaven_altar: [95,-56] r10 (Zhang Jiao's platform). altar_1 [76,-66], altar_2 [112,-66], altar_3 [94,-30], each r6.
    - brothers' road: [118,-10] (arrival point of Liu Bei, Guan Yu, Zhang Fei). Zhu Jun's road: [104,52].

- **ASCII sketch:** 61 columns x 33 rows, 4 m per column, 5 m per row (x -120..120, z -80..80, tick labels every 20 m).

```
     -120 -100 -80  -60  -40  -20  0    20   40   60   80   100  120 
     -------^^^^^^^^^^^^^^^^^----------^^^^^^^^^^^^^^^^^^^^^^^^^^^
 -80 :::::#....""""""""""""""""""""""""""""""""""""...............|
     :::::#....""""""""""""""""""""""""""""""""""""...............|
     :::::#....""""""""""""""""""""""""""""""""""""...............|
     :::::#....""""""""""""""""""""""""""""""""""""...+........+..|
 -60 :::::#...."""""""""""""""""o""""""""""""""""""........J......|
     :::::#...2""""""""""""""""""N"""""""""""""""""...............^
     :::::#....""""""""""""""""""""""""""""""""""""........A......^
     :::::#....""""""""""""""""""""""""""""""""""""...............^
 -40 :::::#....""""""""""""""""""""""""""""""""""""...............^
     :::::#....""""""""""""""""""""""""""""""""""""...............^
     :::::#..~~~~~=~~~~~~~~~~~~~~~~=~~~~~~~~~~~~~~=~~......+......^
     :::::#....""""""""""""""""""""""""""""""""""""...............^
 -20 :::::#....""""""""""""""""""""""""""""""""""""...............^
     :::::#....""""""""""""""""""""""""""""""""""""...............^
     :::::#....""""""""""""""""""""""""""""""""""""....########.>.^
     :::::.....""""""""""""""""""""""""""""""""""""...........#...^
   0 ::::hG...1"""""""""""""""""""""""C""""""""""""...........#...^
     :::@:.....""""""""""""""""""""""""b"""""""""""...........#...^
     :::::#...."""""""""""""""""""""""""""""""""""".......E...#...^
     :::::#....""""""""""""""""""""""""""""""""""""...........#...^
  20 :::::#....""""""""""""""""""""""""""""""""""""...........#...^
     :::::#....""""""""""""""""""""""""""""""""""""...........#...^
     :::::#..~~~~~=~~~~~~~~~~~~~~~~=~~~~~~~~~~~~~~=~~.........#...^
     :::::#....""""""""""""""""""""""""""""""""""""...............^
  40 :::::#....""""""""""""""""""""""""""""""""""""...............^
     :::::#....""""""""""""""""""""""""""""""""""""...............^
     :::::#....""""""""""""""""""""""""""""""""""""..........u....^
     :::::#...3""""""""""""""""""S"""""""""""""""""...............^
  60 :::::#...."""""""""""""""""""l""""""""""""""""...............^
     :::::#....""""""""""""""""""""""""""""""""""""...............^
     :::::#....""""""""""""""""""""""""""""""""""""...............^
     :::::#....""""""""""""""""""""""""""""""""""""...............^
  80 :::::#....""""""""""""""""""""""""""""""""""""...............^
     ^^^^^^^^^^^^--^^^^^^^^^^^^^^^^^^--------^^^^^^^^^^^^^^^^-----
```

  Legend: `"` dry reed field (burns) | `~` creek (stops fire, not walkable) | `=` plank causeway | `#` wall, town gate towers, palisade | `:` Changshe town | `.` open ground | `@` player start | `G` Changshe gate | `h` Huangfu Song | `1` `2` `3` torch caches (mid, north, south) | `C` Bo Cai's tent, `b` Bo Cai | `N` north camp, `o` Zhang Bao | `S` south camp, `l` Zhang Liang | `E` east stockade | `A` Yellow Heaven altar, `J` Zhang Jiao | `+` the three storm altars | `>` brothers arrive | `u` Zhu Jun arrives | `^` hills outside the map. WIND: blows from the west edge to the east edge (left to right) all the time.

- **Start:** pos [-110, 5], yaw 90 (facing east, toward the gate and the reeds). **Soldiers:** enemy 130 at start (besiegers 24 in the west lane, central camp 30, north camp 24, south camp 22, east stockade 30) plus 74 from waves (204 total); ally 40 at start (garrison at the gate) plus 55 from waves. Mix {spear: 0.50, sword: 0.35, archer: 0.10, captain: 0.05}.

- **Bases:**

| id | name | pos | radius | owner | captain |
|---|---|---|---|---|---|
| changshe_gate | Changshe East Gate | [-100, 0] | 10 | player | false |
| central_camp | Bo Cai's Great Tent | [10, 0] | 14 | enemy | true |
| north_camp | North Reed Camp | [-10, -56] | 12 | enemy | true |
| south_camp | South Reed Camp | [-8, 56] | 12 | enemy | true |
| east_stockade | East Stockade | [92, 10] | 14 | enemy | true |
| altar_1 | West Storm Altar (inactive until event e_storm) | [76, -66] | 6 | enemy | false |
| altar_2 | East Storm Altar (inactive until e_storm) | [112, -66] | 6 | enemy | false |
| altar_3 | South Storm Altar (inactive until e_storm) | [94, -30] | 6 | enemy | false |

- **Officers:** (levels: 1.0 is the campaign baseline; nobody here has super armor except Zhang Jiao's shield)

| id | hero id or generic | team | pos | level | ai | boss | arrive | lines {taunt, low, defeat} |
|---|---|---|---|---|---|---|---|---|
| huangfu_song_1 | generic {name: "Huangfu Song", look: "old Han general, black lamellar armour, red helmet plume, calm grey beard", weapon: "long halberd (ji)"} | player | [-106, 0] | 1.0 | guardian | false | start | taunt "Steady. The gate holds while the torches go out." / low "I am old, not finished!" / defeat "Tell Luoyang... we held."  |
| bo_cai_1 | generic {name: "Bo Cai", look: "stocky rebel chief, yellow-lacquered scale armour, gold-wrapped headband, fur collar", weapon: "heavy two-hand battle axe"} | enemy | [14, 4] | 1.0 | guardian (switches to duelist after e_bocai_runs) | false | start | taunt "Sheep in my lane! Come and be skinned!" / low "My reeds... my men... all burning!" / defeat "Great Teacher... forgive me..." |
| zhang_bao_1 | generic {name: "Zhang Bao", look: "lean sorcerer-general, loose hair, yellow robe over leather, talisman strips on the belt", weapon: "talisman-tassel sword"} | enemy | [-12, -60] | 0.9 | charger | false | start | taunt "The winds of Heaven obey the Zhang! Kneel!" / low "My charms... they fail!" / defeat "Brother... the wind left me." |
| zhang_liang_1 | generic {name: "Zhang Liang", look: "tall rebel archer-chief, yellow sash, quiver of white feathers", weapon: "short bow and cleaver"} | enemy | [-6, 60] | 0.9 | ranger | false | start | taunt "Arrows first, blades after. Stay in the reeds!" / low "Too much smoke! I cannot see!" / defeat "Brother... I counted my defeats... seven." |
| zhu_jun_1 | generic {name: "Zhu Jun", look: "veteran Han general, blue-black armour, white horse-tail helmet plume", weapon: "long Han sword"} | player | [104, 52] | 1.0 | charger | false | event (e_bocai_runs) | taunt "Bo Cai beat me once. Not twice!" / low "Hold the line!" / defeat "Take the east lane... Commandant..." |
| zhang_jiao_1 | zhang_jiao | enemy | [95, -60] | 1.1 | tactician | true | event (e_storm); shield `{until: "o4"}` | taunt "蒼天已死，黃天當立！" / low "My storm... listen to me..." / defeat "Heaven... I was only... your mouth..." |
| liu_bei_1 | liu_bei | player | [118, -10] | 1.0 | duelist | false | event (e_brothers); skip_if_player | taunt "Rebels, lay down the yellow cloth!" / low "Brothers, close up!" / defeat "Forgive... the people..." |
| guan_yu_1 | guan_yu | player | [118, -6] | 1.0 | duelist | false | event (e_brothers); skip_if_player | taunt "My blade is thirsty for your altar." / low "Not yet." / defeat "Unworthy... end." |
| zhang_fei_1 | zhang_fei | player | [118, -14] | 1.0 | charger | false | event (e_brothers); skip_if_player | taunt "Who is the storm? Show me his belly!" / low "Hah, that tickled!" / defeat "Brothers... carry on..." |

  Allied officers are protected: they retreat at 25% HP and return after 20 s (default ally rule, see Engine request C). Up to 5 officers are in view at once (finale: Zhang Jiao, 3 brothers, Zhu Jun).

- **Objectives (6):**

| id | text | type | target | count | time | main | after |
|---|---|---|---|---|---|---|---|
| o1 | Light the middle torch cache at the west edge of the reeds | reach | torch_mid | 1 | 0 | true | [] |
| o2 | Light the north and the south torch caches (each creek-bound field needs its own fire) | reach | [torch_north, torch_south] | 2 | 0 | true | [o1] |
| o3 | Catch Bo Cai at the East Stockade (if he is already dead this completes at once) | defeat | bo_cai_1 | 1 | 0 | true | [o2] |
| o4 | Break the storm: capture the three Heaven altars | capture | [altar_1, altar_2, altar_3] | 3 | 0 | true | [o3] |
| o5 | Defeat Zhang Jiao | defeat | zhang_jiao_1 | 1 | 0 | true | [o4] |
| o6 | Bonus: 100 rebels fall (fire kills count for you) | kos | enemy | 100 | 0 | false | [] |

  A `reach` objective with a list in `target` and `count` n is done when n distinct targets were entered. An objective whose target is already dead when it becomes active completes at once.

- **Lose conditions:** [{type: player_dead}, {type: timer, time: 900} (dawn breaks, the rebels re-form), {type: base_lost, target: changshe_gate}].

- **Events (14):** `{t}` = seconds from battle start. All events `once: true` unless stated.

| id | when | once | do | dialogue |
|---|---|---|---|---|
| e_open | {type: start} | true | [camera{mode: pan, from: [-110,5], to: [-30,0], time: 5}, music{track: bgm_yellow_turban, intensity: 0.2}, say(4), say{speaker: hud, text: "Wind: west. Fire runs east. Light the reeds from the west edge."}] | Huangfu Song: "They sleep in dry reeds, camp touching camp. Our gate has been shut three days."<br>Cao Cao: "Dry reeds and a west gale. Heaven has laid the table, General."<br>Huangfu Song: "Take the torch party out by the west lane. Light them from behind."<br>Cao Cao: "Their camp leans on dry grass and the wind is hard. Time for fire." / "賊營倚草，夜風正急，火攻之時。" |
| e_scouts | {type: time, t: 14} | true | [spawn_wave{team: enemy, at: [-88,-10], count: 14, mix: {sword: 1.0}, ai: charge, goal: changshe_gate}, music{intensity: 0.35}, say(2)] | Rebel scout: "Han men at the gate! Ring the gong, wake the camp!"<br>Huangfu Song: "Cut them down at the lane. Do not chase them into the reeds." |
| e_hint | {type: time, t: 75, cond: "o1.open"} | true | [say(1)] | Huangfu Song: "The torch cache at the lane's end is yours. Light it, then step back." |
| e_fire_mid | {type: enter, target: torch_mid, who: player} | true | [fire_attack{field: reed_c, at: [-80,0], radius: 4, wind: [1,0], credit: player}, weather{kind: embers, fade: 6}, morale{side: enemy, base: central_camp, delta: -40}, music{intensity: 0.6}, say(3)] | Cao Cao: "Fire! Let the wind carry it!" / "火起！借風而行！"<br>Bo Cai: "Smoke? The reeds! The reeds are burning! Out of the tents!"<br>Huangfu Song: "Drums! Open the gate and strike while they run!" |
| e_sally | {type: objective, id: o1} | true | [spawn_wave{team: player, at: changshe_gate, count: 30, mix: {spear: 0.5, sword: 0.5}, ai: advance, goal: central_camp, avoid_fire: true}, say(2), say{speaker: hud, text: "Fire stops at creeks. Light the north and south fields too."}] | Cao Cao: "See how they run. And do not stand in the flame yourself."<br>Huangfu Song: "Two fields left, Commandant. A creek stops fire; each field needs its own torch." |
| e_fire_north | {type: enter, target: torch_north, who: player} | true | [fire_attack{field: reed_n, at: [-80,-56], radius: 4, wind: [1,0], credit: player}, morale{side: enemy, base: north_camp, delta: -40}, music{intensity: 0.8}, say(2)] | Zhang Bao: "Wind demon, answer me! ...Why will the wind not turn?"<br>Cao Cao: "No charm turns a night wind, young sorcerer." |
| e_fire_south | {type: enter, target: torch_south, who: player} | true | [fire_attack{field: reed_s, at: [-80,56], radius: 4, wind: [1,0], credit: player}, morale{side: enemy, base: south_camp, delta: -40}, say(1)] | Zhang Liang: "My archers are choking! Fall back, run for the east lane!" |
| e_bocai_runs | {type: base_captured, id: central_camp} | true | [retreat{id: bo_cai_1, to: east_stockade, speed: 1.3}, spawn_wave{team: enemy, at: [90,8], count: 20, mix: {spear: 0.6, archer: 0.4}, ai: hold, goal: east_stockade}, spawn_officer{id: zhu_jun_1}, spawn_wave{team: player, at: [104,52], count: 25, mix: {spear: 0.6, sword: 0.4}, ai: advance, goal: east_stockade, avoid_fire: true}, say(3), say{speaker: hud, text: "Bo Cai flees to the East Stockade."}] | Bo Cai: "Back! To the east stockade! Leave the tents, leave the grain!"<br>Zhu Jun: "Zhu Jun's column is up! Bo Cai beat me once. Not twice."<br>Cao Cao: "Zhu Jun, take the south edge. I take the lane. Bo Cai runs east." |
| e_wind_fades | {type: time, t: 540} | true | [weather{kind: keep, wind: 0.5}, say(1)] | Huangfu Song: "The wind is dying. Finish it before the dawn!" |
| e_storm | {type: objective, id: o3} | true | [weather{kind: rain, wind: 0.0, fade: 8}, music{intensity: 0.9}, camera{mode: focus, target: heaven_altar, time: 4}, spawn_officer{id: zhang_jiao_1}, spawn_wave{team: enemy, at: heaven_altar, count: 24, mix: {sword: 0.5, spear: 0.5}, ai: hold, goal: heaven_altar}, say(5)] | Cao Cao: "Bo Cai is down. But the wind... it turns, and the sky is closing."<br>Zhang Jiao: "蒼天已死，黃天當立！" ("The Azure Heaven is dead. The Yellow Heaven shall stand!") [H slogan]<br>Zhang Jiao: "Child of Han, your fire is a spark. My storm will drown the world."<br>Zhu Jun: "Old stories say filth and blood break sorcery. Smash the altars!" [N]<br>Cao Cao: "Three altars hold his storm up. We take them down one by one." |
| e_altar | {type: base_captured, id_prefix: "altar_"} | false (3 times) | [morale{side: enemy, delta: -15}, weather{rain_intensity: step -0.33}, say(1 or 2, by firing order)] | 1st: Cao Cao: "One altar down. Hear that? The rain is thinning."<br>1st: Zhang Jiao: "Stop! Those poles are sacred!"<br>2nd: Cao Cao: "Two! His thunder has lost its rhythm."<br>3rd: Cao Cao: "Three! His storm has no roof now." |
| e_brothers | {type: objective, id: o4} | true | [weather{kind: clear, fade: 6}, spawn_officer{id: liu_bei_1}, spawn_officer{id: guan_yu_1}, spawn_officer{id: zhang_fei_1}, camera{mode: focus, target: [118,-10], time: 3}, say(5)] | Liu Bei: "We saw the flames from five li away. Are we late?"<br>Zhang Fei: "Late? I smell burnt reeds and no heads. Is anything left for my spear?"<br>Guan Yu: "Our blades are yours for the last act, Commandant."<br>Cao Cao: "Welcome. The master of the storm stands on that platform."<br>Zhang Jiao: "Three more rats at my altar? Then die in the thunder!" |
| e_jiao_low | {type: hp_below, id: zhang_jiao_1, frac: 0.4} | true | [spawn_wave{team: enemy, at: [95,-48], count: 16, mix: {sword: 0.6, spear: 0.4}, ai: charge, goal: player}, music{intensity: 1.0}, say(2)] | Zhang Jiao: "Rise, my believers! The Yellow Heaven is not finished!"<br>Cao Cao: "Cut through the guards. The old man falls first." |
| e_win | {type: officer_dead, id: zhang_jiao_1} | true | [music{intensity: 0.3}, camera{mode: focus, target: zhang_jiao_1, time: 3}, say(3), hold 4 s then the win check runs] | Huangfu Song: "The rebellion breaks here. But its seed lies in every hungry village."<br>Liu Bei: "Commandant, we will meet again. Heaven has not finished with us."<br>Cao Cao: "Remember this night, Xuande. The fire was only the first spark." |

  Dialogue count in one run: 4+2+1+3+2+2+1+3+1+5+4+5+2+3 = 38 lines (e_altar shows 4 lines over its 3 firings). Every line is 90 characters or shorter. Chinese lines: 賊營倚草，夜風正急，火攻之時。 / 火起！借風而行！ / 蒼天已死，黃天當立！ (the Yellow Turban slogan, [H]; Chinese wording from common knowledge, not copied from a fetched page).

- **Unique gameplay idea: WINDWARD FIRE 火攻.** The player sets the fire; the wind and the map do the killing.
  - State: global wind vector W = [1, 0] (toward +x, from the west), strength 1.0, dropping to 0.5 at t=540 s. HUD: wind arrow at the top right with strength bar; minimap tints the three `dry_reed` fields amber, shows the 3 torch caches as flame icons and burning cells in orange.
  - Flammable cells: the 2 m grid cells that lie inside the `dry_reed` polygons (about 5,200). Water, causeways, packed_earth and ash cells do not burn. Fire never jumps a gap (embers are visual only in v1).
  - Trigger: walking into a torch cache (radius 4, event `enter`) fires `fire_attack{field, at, radius: 4, wind, credit}`. All flammable cells within `radius` of `at` start to burn. Cao Cao plays a 1.0 s torch-toss pose.
  - Spread: a burning cell ignites each of its 8 neighbours after `distance / v`, with v = 2.4 m/s when the neighbour is downwind (within 45 degrees of W), 0.8 m/s crosswind, 0.25 m/s upwind, all times wind strength (rain: times 0.25). Result: the front crosses a 144 m field in about 60 s and a 50 m field crosswind in about 60 s.
  - Burn time 35 s per cell, then the cell becomes `ash` (3 s ground fade, no damage, walkable).
  - Damage to a fighter standing in a burning cell (flame edge 1.5 m): soldier 10/s (dead in 4 s), ally soldier 10/s, officer 3/s, player 4/s (a short dash through is safe, standing is not). Kills by fire count as player KOs when `credit: player`.
  - Soldier AI: a soldier of either team within 10 m of a burning cell, or in a cell that will burn within 6 s, panics: drops its target, runs at speed x1.3 away from the front toward non-flammable ground downwind (east) or the nearest causeway. After 15 m clear of fire the panic ends and the soldier fights with morale -30 (0.3 s slower attacks) for 20 s. Captains panic after 3 s. Officers do not panic but treat burning cells as walls in path finding and fall back when their camp base is burning (Bo Cai does so through the e_bocai_runs event). Allied waves use `avoid_fire: true`.
  - Camp bases: a base whose centre cell burns loses its holding captain (flees) and can be captured as soon as no enemy stands in its radius.
  - What the player learns, in order: (1) the first torch is 25 m from the start, with a hint at 75 s; (2) fire runs east with the wind, so burn from the windward side; (3) a creek stops fire, so each field needs its own torch; (4) do not stand in flames; (5) after the burn the panicked army piles up at the east end, where the player and Zhu Jun wait (bowling lane for musou).
  - Engine request A: `fire_attack` full parameter set and fire simulation as above. Event keys: `field` (id of a `dry_reed` polygon), `at` [x,z], `radius`, `wind` [x,z], `credit` ("player"/"none"). Map-level defaults in `map.fire`: {cell: 2, spread: {down: 2.4, side: 0.8, up: 0.25}, burn: 35, dps: {soldier: 10, officer: 3, player: 4}, flee_speed: 1.3, panic_clear: 15}. Also: ground layer swap to `ash`, the HUD wind arrow, the minimap tint, and `weather` accepting `wind` (0..1) and `rain_intensity`.
  - Engine request B: officer field `shield: {until: "<objective id>"}` - the officer takes no damage (block spark, bubble effect) until that objective is complete (the shield drops by itself when the objective completes; no extra event needed).
  - Engine request C (shared with campaign 2): small param extensions on closed types: `spawn_officer.skip_if_player` (skip the NPC when the player already plays that hero; line speakers of the skipped hero become the player hero), `when.cond` with values like `"o1.open"`, `"o2.failed"`, `when.id_prefix` (match any base or officer whose id starts with the prefix), `spawn_wave.{team, at, count, mix, ai: advance/charge/hold, goal, speed, repeat: {every, times}, avoid_fire, tag}`, the rule that a base targeted by an unopened objective is inactive, and a default ally rule: an allied officer at 25% HP retreats (untargetable) and returns after 20 s with 70% HP.

- **Win / lose / ending:**
  - Win: o1-o5 complete (Zhang Jiao defeated). Lose: any lose condition above.
  - outro_win: "The reeds of Changshe burn until the grey before dawn. Bo Cai's army is smoke and dropped yellow cloth along every road east." / "On the altar the storm dies with the Great Teacher's voice. Liu Bei bows to the Commandant. Guan Yu and Zhang Fei stand like two gate-posts. Cao Cao watches the smoke and says nothing for a long time." / "A cavalry commandant of Pei earned his first great merit that night. The Han has won a battle. It has not won the age."
  - outro_lose: "The wind turned, the reeds stayed dry, and the gate stayed shut." / "At dawn the yellow tents were still standing. Huangfu Song counted his men and did not like the number." / "Fire is patient. Try again tonight."
  - rewards: {gold: 400, xp: 250, unlock_heroes: ["guan_yu", "zhang_fei", "liu_bei"], unlock_campaigns: ["hulao_gate"]}. par: {time: 540, kos: 150}.

- **Difficulty notes:** This is the baseline: officer levels 0.9-1.1, a small enemy count at any one time (the fire thins the crowd for you), no wall archers, no timer pressure except the soft wind fade, and one boss who is shielded until the player has done a simple capture task. Teaching: the first torch is 25 m from the start and the HUD says "wind: west" at once; a skirmish of 14 scouts comes at 14 s so the player fights before burning; the second and third fires add the creek rule; the finale repeats the "capture, then fight" pattern that campaign 2 expands. Hard parts are optional: bonus o6, the ember clean-up, and keeping up with Zhu Jun on the way east.

- **Music:** low big drum (jiangu style) at 60 bpm under a bamboo flute (dizi; also a nod to Zhang Jue's flute music [H]), guzheng pulses, bowed erhu line, wind noise. Intensity curve: 0.2 at the start; 0.35 at the scouts (14 s); 0.6 at the first fire; 0.8 at the north fire; 0.7 while chasing Bo Cai; 0.9 at the storm (low brass-like horns, a swelling choir pad, thunder hits); 1.0 when Zhang Jiao is below 40% (fast drum, flute in the high register); 0.3 for the victory (flute alone).

---

## 2. Hulao Gate, the Tiger Cage 虎牢關 [hulao_gate]

- **Meta:**
  - Year and season: 190, early spring (coalition formed in Feb 190; Luoyang evacuated 9 Apr 190) [H].
  - Place: Hulao Pass, also called Sishui Pass, in Sishui town about 16 km north-west of Xingyang, Henan; Mount Song lies to the south and the Yellow River to the north [H]. "Hulao" means Tiger Cage [H, legend of King Mu of Zhou].
  - Time: misty dawn, thick fog that thins as the battle goes on; frost on the grass; low sun in the east.
  - Difficulty: 2. Protagonist kingdom: shu. Playable kingdoms: all (any unlocked hero; default guan_yu always selectable). default_heroes: ["guan_yu"].
  - Unlock list: xiahou_dun, zhang_liao, huang_gai. Next campaign: guandu.
  - Music: `bgm_hulao_gate` (mood: heavy, ceremonial, then furious). Ambience: `amb_hulao_gate` (wind over banners, creaking timber, ravens, far drums, armour clatter, a stream).
  - Estimated play time: 11-13 minutes.
  - Casting rule: lines of "Guan Yu" are spoken by the player's hero when the player does not play Guan Yu. Officers marked `skip_if_player` are not spawned when the player plays that hero.

- **History in short:**
  1. [H] A coalition against Dong Zhuo formed in Feb 190 with Yuan Shao as leader; Dong Zhuo ordered Luoyang emptied on 9 Apr 190, drove the people west and burned the city (Wikipedia, Campaign against Dong Zhuo).
  2. [H] The records show no battle at Hulao Pass in 190. Hua Xiong died at Yangren, beheaded by Sun Jian after Hu Zhen and Lu Bu quarrelled; Guan Yu did not serve in this war (Wikipedia: Hua Xiong; Campaign against Dong Zhuo).
  3. [H] The pass is a choke point between Mount Song (south) and the Yellow River (north) that guards the eastern road to Luoyang; "Sishui" and "Hulao" are names of one pass that the novel splits into two (Wikipedia: Hulao Pass; Baidu).
  4. [N] Hua Xiong, nine chi tall, holds Sishui Pass and kills four lords' champions (Zu Mao, Pan Feng, Bao Zhong, Yu She). Yuan Shu sneers that Guan Yu is only a mounted archer; Cao Cao pours warm wine; Guan Yu says he will return, comes back with Hua Xiong's head, and the wine is still warm (Wikipedia: Hua Xiong; Wikisource, Chapter 5; Kongming's Archives).
  5. [N] Dong Zhuo splits 200,000 men: Li Jue and Guo Si hold Sishui with 50,000, he holds Hulao himself with 150,000, 50 li from Luoyang; Lu Bu camps in front of the pass with 30,000 (Wikisource, Chapter 5).
  6. [N] Lu Bu, in a red Xichuan gown and beast-head armour on Red Hare, with 3,000 armoured cavalry routs Wang Kuang and cuts down several lords' men; Gongsun Zan lasts only a few rounds. Zhang Fei charges in ("slave of three surnames!") and fights him more than 50 bouts; Guan Yu comes in from the other side with the Green Dragon blade for 30 more; Liu Bei draws his twin swords; Lu Bu breaks out and flees up the pass.
  7. [N] A blue-green silk canopy flutters at the top, Zhang Fei says it must be Dong Zhuo and spurs up the slope; the chapter ends there (the translation names an autumn wind, the game keeps the contract's early spring).
  - **Intro text (for `intro`, 4 short paragraphs):** "Spring, the first year of the alliance. Eighteen lords camp below Hulao Pass, each with his own banner and his own plan." / "Hua Xiong, Dong Zhuo's champion, rides out each dawn and brings back a head. Today the heads of Pan Feng and Yu She lie in front of the gate." / "Behind him stands the Tiger Cage itself: two walls, a river line, and Lu Bu with the Sky-Piercer halberd." / "A mounted archer asks for a cup of wine."
  - **Game changes:**
    - Sishui (outer gate, Hua Xiong) and Hulao (inner pass, Lu Bu, Dong Zhuo) are one fortress with two walls and a plain between them. Reason: one map, two acts.
    - Siege ladders and a gate ram are new [I]. The novel only has sallies and duels; the contract asks for a siege.
    - Hua Xiong dies first, in a duel, with a 90 s bonus timer for the warm wine [N, adapted].
    - Lu Bu's 3,000 cavalry become a wave of fast heavy soldiers with Lu Bu at its head.
    - Allies "tag in" in a rotation: Gongsun Zan, then Zhang Fei, then Liu Bei, with the player as Guan Yu in between [N, adapted]. Allies retreat and return instead of dying.
    - Lu Bu is beaten, not killed: he withdraws at low HP, as in the novel.
    - Dong Zhuo appears only as a cameo on the inner gate tower, out of reach. The novel's canopy becomes a banner on that tower.
    - Spring fog replaces the novel's autumn wind (contract).

- **Map:**
  - Theme: fortress. Size [240, 200] (x -120..120, z -100..100). Seed 190. Time: dawn. Sky: `misty_dawn`.
  - Sun: {elev: 5, azim: 100, color: "#ffd3a1", energy: 1.1} (low, from the east-south-east; shadows fall long to the west). Fog: {density: 0.012, color: "#c6ccd1"}; events thin it to 0.009 (after Hua Xiong) and 0.006 (gate open) so the boss fight stays readable. Weather: fog.
  - Music: bgm_hulao_gate. Ambience: amb_hulao_gate.
  - Ground layers: `frost_grass` (approach field, pale), `packed_earth` (camp, tracks), `mud` (stream banks), `cobble` (gate roads and aprons), `dust` (the plain inside the fortress).
  - Terrain features (outside the walkable rectangle, footprints start at the border): west Yellow River bluffs (cliffs) [-160,0] r40 h30, [-155,-68] r35 h38, [-150,70] r30 h18; east Mount Song foothills [160,-20] r40 h48, [155,62] r35 h26, [150,-85] r30 h32; north pass mountains behind the inner wall [-72,-136] r36 h52, [72,-136] r36 h52, [0,-148] r48 h60; south low hills behind the camp [0,132] r32 h8, [-96,128] r28 h10, [96,128] r28 h10.
  - Walls (polylines with ids, wall thickness 5 m, doors and ladder segments are walls until opened):
    - Outer (Sishui) wall at z=10: wall_o_w1 [[-120,10],[-66,10]]; ladder_1 [[-66,10],[-62,10]]; wall_o_w2 [[-62,10],[-9,10]]; gate_outer [[-9,10],[9,10]] (double door, closed); wall_o_e1 [[9,10],[62,10]]; ladder_2 [[62,10],[66,10]]; wall_o_e2 [[66,10],[100,10]]; ladder_3 [[100,10],[104,10]]; wall_o_e3 [[104,10],[120,10]]. Towers (circle obstacles r3.5): [-14,10], [14,10], [-40,10], [40,10], [-90,10], [90,10].
    - Inner (Hulao) wall at z=-70: wall_i_w [[-120,-70],[-10,-70]]; gate_inner [[-10,-70],[10,-70]] (closed, stays closed); wall_i_e [[10,-70],[120,-70]]. Towers [-14,-70], [14,-70]. Gate tower prop (14 m high) at [0,-78] r8.
    - Lu Bu's stockade palisade (U shape, open to the west): stockade [[44,-50],[70,-50],[70,-22],[44,-22]].
  - Water: the Si River, a stream 5 m wide at z 32..37: west part x -120..-66 and -62..-20, east part x 20..62 and 66..120; the 40 m wide ford between x -20..20 is shallow gravel (walkable, slows nothing); two plank bridges 4 m wide at x -66..-62 and 62..66.
  - Props: abatis (sharpened stake clusters, circle obstacles r1.6) in a row at z=26 at x = -104,-96,-88,-80,-72, -56,-48,-40,-32, 28,36,44,52, 72,80,88,96 (lanes stay open at x -64, x -20..20 and x 64, x 100-104); alliance camp: 14 tents, 18 lord banners in 18 colours, a wine tent with a table and a cup at [-12,80], 20 braziers, 10 supply carts; two lords' mounds (earth knolls, props only) at [-70,58] and [70,58]; the heads of Pan Feng and Yu She on spikes at [-6,44] and [6,44] (cosmetic); wall braziers 30, black Dong Zhuo banners 20 on the walls, boulder piles 12 at the wall base, ladders (3 props, hidden until opened) and a ram (covered cart with an iron head, ram_1) at the staging point [0,58]; Lu Bu's stockade: 6 tents, a red command banner; inner plain: 10 supply wagons, 12 hay stacks (obstacles r2) scattered, 6 dead horses; Dong Zhuo's canopy: a blue-green silk banner on the gate tower at [0,-78]; arrows and debris decals 60.
  - Landmarks (name, pos, radius, purpose):
    - wine_tent: [-12,80] r5 (start, the cup).
    - duel_ring: [0,50] r14 (Hua Xiong's challenge ground; no soldiers within 30 m).
    - ford: [0,34] r20. ram_staging: [0,58] r8.
    - gate_outer: [0,10] r10. ladder points: [-64,18], [64,18], [102,18].
    - gate_ram: [0,18] r9 (ram position when it hits the gate).
    - duel_ground: [-20,-30] r22 (the Three-Hero Duel; the open dust area west of Lu Bu's stockade).
    - stockade: [56,-36] r14. inner_gate: [0,-62] r10. tower: [0,-78] r8.

- **ASCII sketch:** 61 columns x 31 rows, 4 m per column, 6.67 m per row (x -120..120, z -100..100; z tick labels every 3 rows = 20 m).

```
     -120 -100 -80  -60  -40  -20  0    20   40   60   80   100  120   
     ---^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^---
-100 .............................................................^
     .............................................................^
     ..............................D..............................^
 -80 ..............................T..............................^
     .............................................................^
     ############################IIIII############################^
 -60 ..............................i..............................^
     .............................................................^
     .........................................########............^
 -40 ................................................#............^
     ............................................Q...#............^
     .........................X..................L...#............^
 -20 ...............B.........................########............^
     .............................................................^
     ..................F....g.....................................^
   0 .............................................................^
     .............................................................^
     ############################GGGGG############################^
  20 ..............1...............R...............2.........3....^
     ....x.x.x.x.x...x.x.x.x..............x.x.x.x....x.x.x.x......^
     ~~~~~~~~~~~~~~=~~~~~~~~~~~.........~~~~~~~~~~~=~~~~~~~~~~~~~~^
  40 .............................................................^
     .............................................................^
     ..............................H..............................^
  60 .............m..................................m............^
     .............................................................^
     .........................C...................................^
  80 ...........................w..K..............................^
     .............................@...............................^
     .............................................................^
 100 .............................................................^
     ^^^^^^^^^^^^^^--------^^^^^^^^^^^^^^^^^--------^^^^^^^^^^^^^^
```

  Legend: `#` wall or palisade | `G` outer gate (Sishui, closed door) | `I` inner gate (Hulao, stays closed) | `1` `2` `3` ladder points (ladder_1 at x -64, ladder_2 at x 64, ladder_3 at x 102; these are the only wall pieces that can open besides the gate) | `R` gate ram position | `x` abatis stakes | `~` Si River, `=` plank bridge, the gap in `~` at the middle is the ford | `K` alliance camp, `@` start, `w` wine tent, `C` Cao Cao | `H` Hua Xiong at the duel ring | `m` lords' mounds | `Q` Lu Bu's stockade, `L` Lu Bu's start | `X` duel ground | `g` Gongsun Zan arrives, `F` Zhang Fei arrives, `B` Liu Bei arrives | `i` inner gate base | `T` gate tower, `D` Dong Zhuo (cameo, behind the wall) | `^` hills outside the map. The outer wall is drawn one row below its true z=10 (row snap); ladders sit at z=18.

- **Start:** pos [-4, 84], yaw 180 (facing north, toward Hua Xiong and the fortress). **Soldiers:** enemy 100 at start (30 at the three ladder bases, 34 wall archers in three sectors (west 10, gate 14, east 10), 20 in the stockade, 16 at the inner wall) plus 108 from waves (208 total: 24 avengers, 60 ram-sally spearmen, 24 Lu Bu guards); ally 60 at start (camp 40, mounds 20) plus 132-152 from waves (40 vanguard, 20 per ladder crew, 12 ram crew, 40 gate flood). Mix {spear: 0.42, sword: 0.30, archer: 0.23, captain: 0.05}.

- **Bases:**

| id | name | pos | radius | owner | captain |
|---|---|---|---|---|---|
| camp | Alliance Camp | [0, 82] | 18 | player | false |
| mound_w | West Lords' Mound (10 allied archers) | [-70, 58] | 9 | player | false |
| mound_e | East Lords' Mound (10 allied archers) | [70, 58] | 9 | player | false |
| ladder_1 | West Ladder Point | [-64, 18] | 8 | enemy | true |
| ladder_2 | East Ladder Point | [64, 18] | 8 | enemy | true |
| ladder_3 | Far East Ladder Point | [102, 18] | 8 | enemy | true |
| gate_ram | Gate Ram (inactive and owned by player until e_ram_go) | [0, 18] | 9 | player | false |
| stockade | Lu Bu's Stockade | [56, -36] | 14 | enemy | true |
| inner_gate | Hulao Inner Gate | [0, -62] | 10 | enemy | true |

- **Officers:**

| id | hero id or generic | team | pos | level | ai | boss | arrive | lines {taunt, low, defeat} |
|---|---|---|---|---|---|---|---|---|
| hua_xiong_1 | hua_xiong | enemy | [0, 46] | 1.1 | duelist | false (gets a big HP bar) | start | taunt "Another head for my gate!" / low "Cold... my hands are cold." / defeat "A mere archer... Impossible." |
| cao_cao_1 | cao_cao | player | [-20, 76] | 1.0 | guardian | false | start | taunt "Drink, then fight." / low "Not today." / defeat "Remember my wine." |
| gongsun_zan_1 | generic {name: "Gongsun Zan", look: "white-lacquered armour, white feather plume, northern general", weapon: "long spear"} | player | [-30, -14] | 1.0 | duelist | false | event (e_gate_open) | taunt "Youzhou's spears, forward!" / low "He is a tempest! Back!" / defeat "I fall back... tell Yuan Shao..." |
| lu_bu_1 | lu_bu | enemy | [56, -30] | 1.4 | charger | true | event (e_gate_open); defeat_style withdraw | taunt "I am Lu Bu. Which of you dares?" / low "You make me bleed. Good." / defeat "Enough. Another day, big-beard." |
| zhang_fei_1 | zhang_fei | player | [-50, -8] | 1.1 | duelist | false | event (e_gongsun_falls); skip_if_player | taunt "三姓家奴，休走！" / low "Hah! It stings, brother!" / defeat "Carry on... brothers..." |
| liu_bei_1 | liu_bei | player | [-62, -20] | 1.0 | duelist | false | event (e_tag1); skip_if_player | taunt "Fengxian, lay it down!" / low "Not yet, not yet!" / defeat "Forgive me, people..." |
| guan_yu_1 | guan_yu | player | [-40, -4] | 1.0 | duelist | false | event (e_join); skip_if_player (spawned only when the player is not Guan Yu) | taunt "The wine can wait." / low "Fight on." / defeat "I am not done." |
| dong_zhuo_1 | dong_zhuo | enemy | [0, -86] | 1.0 | guardian | false | event (e_gate_open); cameo: invulnerable, unreachable (behind the closed inner wall), elevation 11 m on the tower platform | taunt "Break them, Fengxian! I want my breakfast!" / low "Close the gate!" / defeat (never plays) |

  Up to 6 officers in view: at the duel ground Lu Bu, Zhang Fei, Liu Bei, the player, Gongsun Zan (briefly), and Guan Yu if the player is another hero.

- **Objectives (7):**

| id | text | type | target | count | time | main | after |
|---|---|---|---|---|---|---|---|
| o1 | Answer Hua Xiong: slay him in single combat | defeat | hua_xiong_1 | 1 | 0 | true | [] |
| o2 | Bonus: do it before the wine cools (90 s) | defeat | hua_xiong_1 | 1 | 90 | false | [] |
| o3 | Raise two of the three siege ladders | capture | [ladder_1, ladder_2, ladder_3] | 2 | 0 | true | [o1] |
| o4 | Defend the ram until the gate breaks (45 s) | defend_base | gate_ram | 1 | 45 | true | [o3] |
| o5 | Reach the duel ground and join the fight | reach | duel_ground | 1 | 0 | true | [o4] |
| o6 | Drive Lu Bu from the field | defeat | lu_bu_1 | 1 | 0 | true | [o5] |
| o7 | Chase him to the inner gate | reach | inner_gate | 1 | 0 | true | [o6] |

  `time` on a non-main objective is a limit: when it runs out the objective is marked failed (with a message) and play continues. `time` on `defend_base` is the hold time (counts from the moment the ram is in place). Lu Bu's defeat uses the withdraw rule (Engine request F).

- **Lose conditions:** [{type: player_dead}, {type: timer, time: 1080}, {type: base_lost, target: gate_ram}, {type: ally_dead, target: liu_bei_1}, {type: ally_dead, target: zhang_fei_1}]. The two ally conditions can only trigger if the tag-out rule (retreat at 25% HP, untargetable while away) is not working; they are the safety net that makes "protect your brothers" real.

- **Events (14):**

| id | when | once | do | dialogue |
|---|---|---|---|---|
| e_open | {type: start} | true | [music{track: bgm_hulao_gate, intensity: 0.3}, camera{mode: pan, from: [0,44], to: [-4,84], time: 4}, timer{id: wine, time: 90, text: "The wine is cooling", after_lines: true}, say(5)] | Yuan Shao: "Hua Xiong has taken the heads of Pan Feng and Yu She. Who answers him?"<br>Yuan Shu: "Send a champion, not an archer. Put that man out of the tent!"<br>Cao Cao: "Peace, Yuan Shu. Pour him a cup. Warm wine and a clear head."<br>Guan Yu: "Keep the cup warm. I will be back before it cools." / "酒且斟著，某去便回。"<br>Cao Cao: "Go, Yunchang. The tent will wait with the cup." |
| e_duel_start | {type: enter, target: duel_ring, who: player} | true | [camera{mode: duel, target: hua_xiong_1, time: 3}, music{intensity: 0.55}, weather{fog_density: 0.012}, say(2)] | Hua Xiong: "Another champion? My cleaver is thirsty and the morning is young."<br>Guan Yu: "Hua Xiong. Your cleaver has eaten enough. Today it eats nothing." |
| e_hua_half | {type: hp_below, id: hua_xiong_1, frac: 0.5} | true | [say(1)] | Hua Xiong: "A mere mounted archer? How do you hold the line against me?" |
| e_hua_dead_warm | {type: officer_dead, id: hua_xiong_1, cond: "o2.open"} | true | [weather{fog_density: 0.009, fade: 10}, music{intensity: 0.8}, spawn_wave{team: enemy, at: [-30,14], count: 12, mix: {sword: 0.5, spear: 0.5}, ai: charge, goal: player}, spawn_wave{team: enemy, at: [30,14], count: 12, mix: {sword: 0.5, spear: 0.5}, ai: charge, goal: player}, spawn_wave{team: player, at: camp, count: 40, mix: {spear: 0.5, sword: 0.5}, ai: advance, goal: ford}, say(4), say{speaker: hud, text: "Raise the ladders. Two of three is enough."}] | Guan Yu: "酒尚溫。" ("The wine is still warm.") [N]<br>Cao Cao: "Warm indeed! Drink, Yunchang, and listen to the army roar."<br>Yuan Shu: "A lucky blow. Nothing more."<br>Li Ru: "Hua Xiong is dead? Open the posterns! Cut them down!" |
| e_hua_dead_cold | {type: officer_dead, id: hua_xiong_1, cond: "o2.failed"} | true | [same do-list as e_hua_dead_warm, say(3)] | Guan Yu: "Late. The cup is cold, but his head is here."<br>Cao Cao: "Cold wine, warm blood. Pour another, and take the field!"<br>Li Ru: "Hua Xiong is dead? Open the posterns! Cut them down!" |
| e_ladder_up | {type: base_captured, id_prefix: "ladder_"} | false (up to 3 times; the 3rd firing is silent) | [open_gate{gate: <that ladder id>, style: ladder, time: 3}, spawn_wave{team: player, at: <base>, count: 20, mix: {sword: 1.0}, ai: advance, goal: <base>}, morale{group: <wall_w for ladder_1, wall_e for ladder_2 and ladder_3>, delta: -100}, morale{side: enemy, delta: -8}, say(1 for the 1st and 2nd firing, none for the 3rd)] | 1st: Ally captain: "Ladder is up! Climb, climb! Take the wall!"<br>2nd: Ally captain: "Second ladder up! The wall archers are falling!" |
| e_ram_go | {type: objective, id: o3} | true | [morale{group: wall_gate, delta: -100}, spawn_wave{team: player, at: ram_staging, count: 12, mix: {spear: 1.0}, ai: advance, goal: gate_ram, speed: 0.8, tag: ram_crew}, spawn_wave{team: enemy, at: [-30,12], count: 10, mix: {spear: 1.0}, ai: charge, goal: gate_ram, repeat: {every: 15, times: 3}}, spawn_wave{team: enemy, at: [30,12], count: 10, mix: {spear: 1.0}, ai: charge, goal: gate_ram, repeat: {every: 15, times: 3}}, music{intensity: 0.7}, say(3)] | Yuan Shao: "Bring up the ram! Every lord's banner behind it!"<br>Ram master: "Push, together! The gate must hear us coming!"<br>Wall captain: "Sally! Burn the ram before it touches the gate!" |
| e_gate_open | {type: objective, id: o4} | true | [open_gate{gate: gate_outer, style: ram, time: 2}, camera{mode: shake, amount: 0.6, time: 1.5}, camera{mode: focus, target: tower, time: 3}, weather{fog_density: 0.006, fade: 8}, spawn_officer{id: dong_zhuo_1}, spawn_officer{id: gongsun_zan_1}, spawn_officer{id: lu_bu_1}, spawn_wave{team: enemy, at: [56,-30], count: 24, mix: {sword: 0.7, spear: 0.3}, ai: charge, speed: 1.3, goal: ford}, spawn_wave{team: player, at: ford, count: 40, mix: {spear: 0.5, sword: 0.5}, ai: advance, goal: duel_ground}, music{intensity: 0.85}, say(4)] | Dong Zhuo: "Fengxian! Sweep these rats away. I want my breakfast in peace."<br>Lu Bu: "Rats? I count a few good ones. Open the way!"<br>Lu Bu: "I am Lu Bu. Who dares come into the Tiger Cage?"<br>Gongsun Zan: "Four of the lords' champions are dead. I answer him." |
| e_gongsun_falls | {type: hp_below, id: gongsun_zan_1, frac: 0.55} | true | [retreat{id: gongsun_zan_1, to: [-70,40], protect: true}, spawn_officer{id: zhang_fei_1}, camera{mode: focus, target: lu_bu_1, time: 2}, say(3)] | Gongsun Zan: "He is a tempest! Back! Back!"<br>Zhang Fei: "三姓家奴，休走！燕人張翼德在此！" ("Stop, slave of three surnames! Zhang Fei of Yan is here!") [N]<br>Lu Bu: "Big mouth, big beard. Show me the spear behind the noise." |
| e_join | {type: enter, target: duel_ground, who: player} | true | [spawn_officer{id: guan_yu_1}, music{intensity: 1.0}, say(3)] | Guan Yu: "Yide, I am here. Break right, I take his left."<br>Zhang Fei: "Brother! Be quick, he spins like a top!"<br>Lu Bu: "Two? Come, three is better. It has been a dull week." |
| e_tag1 | {type: hp_below, id: lu_bu_1, frac: 0.7} | true | [retreat{id: zhang_fei_1, to: [-70,-4], return_after: 25, heal_to: 0.8, protect: true}, spawn_officer{id: liu_bei_1}, morale{side: player, heal: 25, gauge: 40}, say(3)] | Zhang Fei: "I am bleeding, brother. Brother Xuande, your turn!"<br>Liu Bei: "Rest, Yide. Yunchang, with me. Fengxian, enough of this!"<br>Lu Bu: "Another brother? How many more?" |
| e_tag2 | {type: hp_below, id: lu_bu_1, frac: 0.4} | true | [morale{target: lu_bu_1, delta: -40, waver: 3}, morale{side: player, heal: 25, gauge: 40}, say(3)] | Liu Bei: "You serve a butcher, Fengxian. Put the halberd down!"<br>Lu Bu: "That face... Your heart is too soft for war."<br>Zhang Fei: "I am back! Three on one, now it is fair!" |
| e_lubu_flee | {type: hp_below, id: lu_bu_1, frac: 0.15} | true | [retreat{id: lu_bu_1, to: [0,-58], speed: 1.5, withdraw: true}, music{intensity: 0.7}, say(3), say{speaker: hud, text: "Lu Bu is running. After him!"}] | Lu Bu: "Enough! Fengxian does not die for a fat man's wine. Another day."<br>Zhang Fei: "He runs! After him, brothers! The old tyrant's canopy is right there!"<br>Guan Yu: "Hurry, Yide. Do not climb alone." |
| e_inner_gate | {type: enter, target: inner_gate, who: player} | true | [camera{mode: focus, target: tower, time: 3}, open_gate{gate: gate_inner, style: door, state: closed, time: 1}, music{intensity: 0.4}, say(3), hold 4 s then the win check runs] | Dong Zhuo: "Close it! Close the gate! Let the bearded ones scratch the stone all day."<br>Cao Cao: "If eighteen lords ever agree on one plan, Luoyang is ours by summer. If."<br>Guan Yu: "The pass is not taken. But the first knot is cut." |

  Dialogue count in one run (warm-wine path): 5+2+1+4+2+3+4+3+3+3+3+3+3 = 39 lines; the cold-wine path shows 38 (the two e_hua_dead rows never both fire). Every line is 90 characters or shorter. Chinese lines: 酒且斟著，某去便回。 / 酒尚溫。 [N] / 三姓家奴，休走！燕人張翼德在此！ [N]. The Chinese wording of the [N] lines is from common knowledge, not copied from a fetched page.

- **Unique gameplay idea: SIEGE LADDERS, THE RAM, AND THE THREE-HERO DUEL.** Three acts, each with a different skill.
  1. Act 1, the duel (0-2 min). The wine timer shows 90 s on the HUD (`timer` event). Hua Xiong stands at [0,46], 38 m from the start, no soldiers within 30 m of the ring, and the wall archers are 36 m away (out of arrow range of 28 m). He is a duelist: quick heavy cleaves with a clear 0.25 s wind-up; the player learns to dodge and strike back in the gaps. At 50% HP he swings faster (say line). Killing him in under 90 s completes the bonus o2 and the warm-wine line is spoken.
  2. Act 2, the siege (2-6 min).
     - Wall fire zones: each wall sector (west x<-30, gate -30..30, east x>30) has its own archer group on the wall (west 10, gate 14, east 10). Anyone of the alliance within 28 m south of the wall (z 10..38) takes arrows: each archer shoots every 1.5 s, 6 damage to the player, 8 to soldiers. The abatis row at z=26 and the lanes at x -64, -20..20, 64 and 100-104 funnel the player to the ladders.
     - Ladders: capturing a ladder base (radius 8, 1 captain + 9 soldiers) raises the ladder (3 s, prop appears, the wall piece becomes a 4 m wide walkable ramp) and sends a crew of 20 allied sword soldiers up for 10 s, which silences that sector's archers. Two ladders silence the west and east sectors; the gate sector is silenced when o3 completes (both crews turn on the gate towers). The ramps are optional shortcuts for the player but all allies still wait for the gate.
     - Ram: the ram crew (12 soldiers, speed x0.8) pushes from [0,58] through the ford to the gate at [0,18] (about 25 s). The base `gate_ram` then holds for 45 s while three sallies of 10 spear soldiers (every 15 s, from each side of the gate) attack the crew. Rules: the ram base has 400 HP; each enemy within 3 m deals 3 HP/s; the base is lost if HP reaches 0 or if enemies outnumber allies in the radius for 8 s (lose condition `base_lost`). When the timer ends: `open_gate{gate_outer, style: ram}` (door bursts, debris, camera shake) and the alliance rushes in.
  3. Act 3, the Three-Hero Duel (6-12 min). Lu Bu (boss, level 1.4, charger: wide spins, leaps, no pause) sorties from his stockade with 24 fast heavy soldiers. The fight is a rotation:
     - Gongsun Zan duels first, breaks at 55% HP and retreats.
     - Zhang Fei tags in (duelist, 3.6 m serpent spear) and trades blows with Lu Bu. The player is told `o5 Reach the duel ground and join the fight` and enters the duel ground (radius 22); the player is Guan Yu (or Guan Yu NPC joins).
     - At Lu Bu 70% HP: Zhang Fei tags out (retreats for 25 s, heals to 80%, untargetable) and Liu Bei tags in. The player gets an "oath boon": +25 HP and +40 musou. This can happen once per tag-in, with a 30 s cooldown.
     - At Lu Bu 40% HP: Lu Bu wavers for 3 s at Liu Bei's face (novel), the second boon is given, and Zhang Fei returns.
     - At Lu Bu 15% HP: he withdraws toward the inner gate (counts as defeated for o6; no loot, no death animation). The player chases (o7) to the inner gate, where Dong Zhuo shows himself on the tower again and the gate stays shut.
     - Lu Bu's attack pattern is for readability: (a) wide spin with a 0.3 s wind-up, (b) leap-slam with a 0.4 s shadow marker, (c) forward thrust line 8 m. The fog is thinned to 0.006 at this point.
  - Engine request D: `open_gate{gate, style: door/ram/ladder, state: open/closed, time}` where `gate` is the `id` of a wall polyline (map.walls items need an optional `id`). `ladder` = the 4 m wall piece becomes a ramp prop and nav-walkable; `ram` = the door piece is removed with debris and camera shake; `state: closed` closes it again. Needed also: soldier groups with names (`wall_w`, `wall_gate`, `wall_e`) so that `morale{group, delta: -100}` can make a group abandon its post.
  - Engine request E: tag rotation: `retreat{id, to, return_after, heal_to, protect}` (protect = untargetable and not counted as dead while away; at return it fights again), `morale{side: player, heal, gauge}` (heals the player by `heal` HP and adds `gauge` musou) and `morale{target: <officer id>, delta, waver}` (the officer stops attacking for `waver` seconds and plays a stagger).
  - Engine request F: officer fields `defeat_style: "withdraw"` (the officer walks away to the retreat point at HP 0, `officer_dead` still fires, a `defeat` objective completes, no corpse), and `elevation` (cosmetic y offset for the Dong Zhuo cameo; invulnerable and unreachable).
  - Uses Engine request C of campaign 1 (`skip_if_player`, `when.cond`, `spawn_wave` params, ally return rule).

- **Win / lose / ending:**
  - Win: o1, o3, o4, o5, o6, o7 complete (o2 is only a bonus). Lose: any lose condition above.
  - outro_win: "The gate of the Tiger Cage is open and the lords cheer. They do not yet know that the pass is only the first door; Dong Zhuo will burn Luoyang before he leaves it." / "Lu Bu rides up the slope with a bleeding arm. A silk canopy is dragged out of sight. Liu Bei counts his brothers, then the day's dead. Nobody feels like a victor." / "Cao Cao fills three cups. 'To the wine that was still warm,' he says, and drinks."
  - outro_lose: "The Sky-Piercer halberd turns the mist red. The lords withdraw thirty li and build a stockade, and Yuan Shu has plenty to say about archers." / "The wine on the table is cold by noon. Nobody drinks it."
  - rewards: {gold: 600, xp: 400, unlock_heroes: ["xiahou_dun", "zhang_liao", "huang_gai"], unlock_campaigns: ["guandu"]}. par: {time: 660, kos: 160}.

- **Difficulty notes:** Harder than campaign 1 because: officers now fight in duels (Hua Xiong) and as a boss (Lu Bu, level 1.4); ranged pressure appears (wall archers, 34 of them, shooting in a zone); a clock (the 90 s wine, the 45 s ram) replaces free pacing; bases are held by captains and must be captured in a chosen order; the crowd is bigger (208 enemies, 60 to 212 allies). Teaching early: the duel arena is quiet (nothing else attacks), so the player meets a heavy officer alone and learns dodge-and-punish; the first ladder shows arrows stop when its base falls; the ram objective repeats "defend" with only 45 s; the boss rotation gives the player free HP and musou at 70% and 40%, so a first attempt at a boss is survivable.

- **Music:** low drone and big war drums (two-note heartbeat), long bronze horns (suona-like, slow), pipa tremolo, bianzhong bells for the wine scene, then rising snare-like drum rolls. Intensity curve: 0.3 at the start (a held chord, cup and wine); 0.55 as the duel starts; 0.8 when Hua Xiong falls (the army roars; drums double); 0.7 at the ram; 0.85 when the gate breaks (horns up); 1.0 when the player joins the duel (full orchestra, driving 6/8 drum figure); 0.7 when Lu Bu flees; 0.4 at the closing gate (bells and a long sustained low note).

---

## 3. Guandu: The Night Raid on Wuchao 官渡烏巢 [guandu]

- **Meta:** Year 200. Baima prologue in the 4th month (spring) [history]; Wuchao raid in the 10th month (autumn) [history]. Place: Baima (Boma) near Hua County and Wuchao near Yanjin County, Henan, with Guandu north-east of Zhongmu County (all on the south bank of the Yellow River). Time of day: pre-dawn, cold fog, then night, then sunrise. Difficulty 3. Protagonist kingdom: wei. Playable: any unlocked hero of any kingdom; default heroes `["cao_cao"]` (always selectable). Unlocks: xu_chu, xu_huang, dian_wei (CONTRACT unlock plan). Next campaign: changban. Music: cold tension, then stealth, then war; track `bgm_guandu`, ambience `amb_guandu`. Estimated play time: 12 minutes (Baima 3, march 1.5, raid 7.5).
- **History in short:**
  1. [history] In spring 200 Yuan Shao sent Yan Liang across the Yellow River with about 10,000 men to besiege Liu Yan, who held Baima for Cao Cao; Yuan Shao himself stayed at Liyang. Advisor Ju Shou warned that Yan Liang was brave but hasty.
  2. [history] On Xun You's advice Cao Cao feinted toward Yan Ford. Yuan Shao split his army to meet it, and Cao Cao doubled back east to Baima. Zhang Liao and Guan Yu led the vanguard (some sources add Xu Huang) and met Yan Liang about ten li from the town. Guan Yu saw Yan Liang's standard, rode through the ranks, killed him and returned with the head.
  3. [novel] Yan Liang has 100,000 elite troops; Song Xian and Wei Xu die in single combat; Xu Huang retreats after twenty bouts; Guan Yu, on Red Hare, spots the command pavilion from a hill, strikes Yan Liang before he can rise from his saddle, and ties the head to his horse.
  4. [history] From autumn the armies faced each other at Guandu. Yuan Shao built earth mounds with towers for crossbowmen and dug tunnels toward Cao Cao's wall. Cao Cao answered with catapults (called thunder carts by Yuan's men) and with trenches that cut the tunnels. Cao Cao's grain ran short.
  5. [history] Xu You, angry that Yuan Shao ignored him, defected and told Cao Cao that Wuchao, about 40 li from Guandu, held Yuan's grain under Chunyu Qiong (more than 10,000 men). Cao Cao left Cao Hong and Xun You at Guandu and led 5,000 infantry and cavalry at night, disguised as a Yuan reinforcement unit. Chunyu Qiong's outer defences fell, he fell back to his forts, the forts and the grain were burned, and Yue Jin took Chunyu Qiong and cut off his nose.
  6. [novel] The raiders carried Yuan banners and bundles of straw and firewood; each man bit a gag stick and the horses' mouths were bound; they left at dusk. At every post they answered that Jiang Qi had ordered them to guard the grain at Wuchao. Chunyu Qiong was drunk. At the fourth watch the fires began. Cao Cao told his men to press on and turn only when the enemy was at their backs.
  7. [history] Yuan Shao followed Guo Tu (attack Cao Cao's camp) and not Zhang He (relieve Wuchao). The attack on Guandu failed; Zhang He and Gao Lan surrendered. Yuan Shao's army broke and he fled over the river with about 800 horsemen.
  - **Game changes:** (a) One map holds both episodes: Baima in the west, Guandu in the middle, Wuchao in the east, so the player marches across the whole map. Baima was in spring and the game keeps the same cold fog for unity. (b) The player lands the blow on Yan Liang, with Guan Yu as an ally who clears the road. History and novel credit Guan Yu. (c) Yuan Shao is a boss who arrives at Wuchao as a late relief commander. In history he stayed in his camp. We invented this to give the finale a face. (d) The five granaries are five bases. History says "most of the food" burned. (e) The 5,000 raiders become 20 raiders who arrive with the alarm. (f) The patrol questions and the disguise become the alert meter and checkpoints (see Unique gameplay idea); Yuan banner colour (ochre with a black character) is [invented]. (g) Wuchao lies east of Guandu to give a west-to-east march and a sunrise in the player's face. (h) Dian Wei died in 197 [history] and does not appear; he is only an unlock reward.
- **Map:**
  - Theme `autumn_plateau`, size [240, 200], seed 200, time `predawn`, sky `autumn_plateau`.
  - Sun baseline (pre-dawn): {elev 3, azim 85, color "#9fb4e0", energy 0.7}. Fog {density 0.0070, color "#8c97b4"}. Weather `fog` (events change it to `embers`, then `leaves`). Music `bgm_guandu`. Ambience `amb_guandu` (wind in dry grass, slow river, a few late crickets, murmur of camps, creaking carts, fire crackle that grows with the burning granaries).
  - Light presets for the `light` event (Engine request 2): NIGHT {sun elev -6, azim 85, color "#6f86c4", energy 0.18; fog 0.0065, "#4d5a82"}; SUNRISE {sun elev 9, azim 85, color "#ffb870", energy 3.0; fog 0.0025, "#d8b890"}. Without the request the map stays at the baseline (fallback).
  - Ground layers: `dry_grass` (base, tint "#d8c27c"), `leaf_litter` (under maple groves), `packed_earth` (roads, camps, compound), `mud` (river bank, stream banks, wet 0.35), `ash` (burn zones; grows around each burned granary).
  - Terrain: hills amp 1.2 everywhere outside. Ridges: east {side e, height 90, dist 60}, south {side s, height 55, dist 80}, west {side w, height 35, dist 110}. Mounds (blocking, obstacle circles): `yan_liang_hill` [-80,-8] radius 10 height 5; Yuan siege mounds `yuan_mound_w` [-26,8], `yuan_mound_c` [-2,2], `yuan_mound_e` [22,8], each radius 6 height 3.5-4, each with a `watchtower` on top.
  - Water: Yellow River along the north edge, `{kind: river, path: [[-120,-94],[0,-96],[120,-94]], width 14, depth 2, flow [1,0]}` (the walkable area ends at z = -87). Stream `wuchao_stream` `{kind: river, path: [[54,-88],[56,-40],[55,10],[57,55],[55,100]], width 5, depth 1.0, flow [0,1], ways: [[50,-50,62,-50,5],[50,12,62,12,5],[51,70,63,70,5]]}` (three fords; ford_post is the middle one).
  - Walls (all `palisade` unless said, height 3.6, with `watch` towers every 30 m where noted):
    - `baima_town` (style rammed, height 7, thick 3, towers every 36): path [[-116,-84],[-80,-84],[-80,-52],[-116,-52],[-116,-84]] (length 136); gate `baima_gate` kind town at 0.63 (point [-98,-52]), open true.
    - `siege_line` palisade: path [[-120,-38],[-96,-40],[-72,-36]], broken [[0.40,0.50]]; 6 `barricade` props along it.
    - `guandu_camp` (style rammed, height 5, thick 2.5, towers every 28): path [[-34,28],[22,28],[22,76],[-34,76],[-34,28]] (length 208); gates `guandu_east` kind town at 0.385 (point [22,52]) open true, `guandu_west` kind town at 0.885 (point [-34,52]) open true.
    - `wuchao_fort` (towers every 30, kind watch): path [[72,-56],[118,-56],[118,48],[72,48],[72,-56]] (length 300); gates `wuchao_gate` kind town at 0.813 (point [72,0]) open false; `wuchao_east` kind small at 0.40 (point [118,18]) open false; `north_postern` kind postern at 0.08 (point [96,-56]) open true.
  - Roads (width 4-5, ruts true): `baima_road` [[-98,-48],[-92,-10],[-80,20],[-60,50],[-34,52]]; `wuchao_road` [[22,52],[40,42],[52,26],[56,12],[72,0],[96,-2],[110,-2]] (width 5); spurs: [[40,42],[46,78]] to granary_1, [[56,-50],[68,-52]] to granary_2, [[96,-2],[100,-34]] to granary_3, [[96,-2],[100,30]] to granary_4, [[96,-56],[104,-80]] to granary_5.
  - Props: `maple` scatter 110 in rect [-120,-86,120,100] avoiding roads, water, walls, landmarks, centre; groves at circles [-30,-50,22], [-10,90,25], [20,-60,18]. `reeds` scatter 40 in rect [-120,-88,120,-80] and along the stream. `bush` scatter 60. `crops` (harvested stubble) 5 patches in rect [-60,60,-36,92]. `shields`, `spears`, `arrows` scatter 70 on the Baima field (rect [-110,-30,-50,90]) and 30 near the mounds. `corpses_pile` (props only) 4 near `siege_line`. `banner_pole` 40 (Yuan ochre banners: along `siege_line`, at both pickets, around the compound) and 16 (Cao banners at the Guandu camp). Compound interior: `crate` 30, `barrel` 30 scattered in poly [[76,-52],[114,-52],[114,44],[76,44]]; `haystack` 10; `wagon` 14 in rows by the granaries; `brazier` 10. Fires at load: `camp` kind at [-88,24], [-96,30], [-6,44], [-6,60], [8,52], [-20,52]; `torch` kind at [40,42], [56,12], [72,0] (x2), [96,-2], [110,-2], [104,-84].
  - Landmarks:

| name | id | [x,z] | radius | purpose |
|---|---|---|---|---|
| Baima Town | baima_town | [-98,-68] | 20 | Liu Yan's walled town; ally garrison spawns at the gate; visual goal of the prologue |
| Yan Liang's Canopy Hill | yan_liang_hill | [-80,-8] | 10 | mound with `tent_big` pavilion and a tall blue-black canopy; boss arena ring of 22 m around it |
| Yuan South Siege Camp | yuan_siege_camp | [-88,30] | 14 | `camp` (10 tents, fires); first capture (base `siege_south`) |
| Guandu Camp | guandu_camp | [-6,52] | 28 | `camp` (14 tents); three `catapult` (thunder carts) at [-22,36], [-6,34], [10,36]; hub for the briefing |
| Yuan Siege Mounds | yuan_mound_w / _c / _e | [-26,8], [-2,2], [22,8] | 6 | towers with crossbow archers; scenery and a small skirmish |
| Yellow Post | picket_1 | [40,42] | 9 | checkpoint 1: fence, 4 `barricade`, 2 `brazier` |
| Ford Post | ford_post | [56,12] | 9 | checkpoint 2 at the middle ford |
| Wuchao Gate | wuchao_gate | [72,0] | 8 | checkpoint 3; palisade gate with two towers |
| Wuchao Plaza | wuchao_plaza | [92,-2] | 20 | open drill ground, main arena (60 m of free space, 40 m wide) |
| Chunyu's Hall | chunyu_hall | [110,-2] | 8 | `tent_big` with 4 braziers; Chunyu Qiong |
| Granary 1: Outer Barn | g1 | [46,78] | 9 | `house_big` + 3 haystacks + 2 wagons; easy first target |
| Granary 2: Cart Park | g2 | [68,-52] | 10 | `house_big` + 8 haystacks + 6 wagons; burns fast |
| Granary 3: North Store | g3 | [100,-34] | 9 | `house_big`; Zhao Rui |
| Granary 4: South Store | g4 | [100,30] | 9 | `house_big`; two captains |
| Granary 5: River Dock | g5 | [104,-80] | 10 | `house_big` + `pier` at [104,-88] + 3 `boat` at [96,-92], [106,-93], [114,-92] |
| East Gate | wuchao_east | [118,18] | 6 | Yuan Shao's entrance |

- **ASCII sketch** (1 column = 4 m, 1 row = 6.67 m; ticks every 20 m):

```
   z\x -120 -100 -80  -60  -40  -20  0    20   40   60   80   100  120
      +----+----+----+----+----+----+----+----+----+----+----+----+
 -100+~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~|
     |~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~:~~~~~~~~~~~~D~~~|
     | ##########                                :                |
  -80+ #        #                                :           .5   |
     | #        #                                :          ..    |
     | #        #                                :          .     |
  -60+ #        #                                :    ############|
     | ####b#####                                :...2#          #|
     |     .                                     :    #          #|
  -40+#############                              ::   #      3   #|
     |      .                                    :    #     .    #|
     |      .                                    :    #     .    #|
  -20+      . oooo                               :    #     .    #|
     |      .o  Y o                              :    #     .    #|
     |       oo  oo                              :    #........H #|
    0+        oooo                 m             :  ..G     .    #|
     |        ..             m           m       :F.  #     .    #|
     |         .                                 .    #     .   X#|
   20+      t  t.                                .    #     .    #|
     |     t  s  .         ###############     ..::   #     .4   #|
     |       t   t..       #             #    ..  :   #          #|
   40+             ..      #             #  ..P   :   #          #|
     |              .......W      C      E..  .   :   ############|
     |                     #             #    .   :               |
   60+                     #             #    .   :               |
     |                     #             #     .  =               |
     |            zS g     ###############     1  :               |
   80+                                           :                |
     |                                           :                |
     |                                           :                |
  100++----+----+----+----+----+----+----+----+----+----+----+----+
```

Legend: S start (relief column); z Zhang Liao, g Guan Yu (allies at start); Y Yan Liang's canopy hill (o = mound ring); b Baima gate (Baima town is the walled box at top left); s siege_south base, t Yuan tents; C Guandu camp (W west gate, E east gate); m Yuan siege mounds; P Yellow Post (checkpoint 1); F Ford Post (checkpoint 2, `=` marks fords of the stream `:`); G Wuchao Gate (checkpoint 3); H Chunyu's hall; X Yuan Shao's entrance (east gate); 1-5 granaries; D river dock; # walls and palisades; ~ Yellow River; . roads. Outside the frame: ridges east (x > 120) and south (z > 100); Yellow River beyond the north edge. The sunrise comes from the right (east).

- **Start:** pos [-66, 74], yaw 180 (facing north toward the siege camp). **Soldiers:** enemy 240, ally 70, mix {spear 0.45, sword 0.25, archer 0.22, captain 0.08} (many crossbowmen: Hebei's strength). Initial enemy spread: Baima field and siege camp 90, mounds 18, pickets 16, granary_1 12, granary_2 16, compound 70, dock 12, stragglers 6. Initial ally spread: relief column 40 around the start, Baima garrison 10 at the town gate, 20 raiders arrive later with the alarm.
- **Bases:**

| id | name | pos | radius | owner | captain |
|---|---|---|---|---|---|
| baima_gate | Baima Gate | [-98,-48] | 10 | ally | false |
| siege_south | Yuan Siege Camp (south) | [-88,30] | 12 | enemy | true |
| guandu_camp | Guandu Camp | [-6,52] | 14 | ally | false |
| granary_1 | Granary 1: Outer Barn | [46,78] | 9 | enemy | true (2 captain soldiers) |
| granary_2 | Granary 2: Cart Park | [68,-52] | 10 | enemy | true (`captain_of`: han_juzi) |
| granary_3 | Granary 3: North Store | [100,-34] | 9 | enemy | true (`captain_of`: zhao_rui) |
| granary_4 | Granary 4: South Store | [100,30] | 9 | enemy | true (2 captain soldiers) |
| granary_5 | Granary 5: River Dock | [104,-80] | 10 | enemy | true (`captain_of`: lu_weihuang) |

  A granary is "burned" when it is captured (captain dead, the player stands inside, fills in 4 s). Capture triggers `fire_attack` (see event g_burn).
- **Officers:**

| id | hero id or generic | team | pos | level | ai | boss | arrive | lines {taunt, low, defeat} |
|---|---|---|---|---|---|---|---|---|
| yan_liang | hero `yan_liang` | enemy | [-76,-2] | 1.30 | charger | true | event (g_yan_liang) | taunt "Under my canopy every Han general is a head not yet taken." low "Where is that red-faced rider? Where is he?!" defeat "My canopy falls. Tell Lord Yuan I was careless." |
| guan_yu | hero `guan_yu` | ally | [-60,78] | 1.50 | guardian | false | start | taunt "I see the banner. Stay behind me." low "Not while his banner stands." defeat "Brother, forgive me." |
| zhang_liao | hero `zhang_liao` | ally | [-72,78] | 1.35 | charger | false | start | taunt "Form on me! Wedge, straight through!" low "Hold the line. Hold!" defeat "Tell Lord Cao I did not retreat." |
| chunyu_qiong | generic {name "Chunyu Qiong", look "heavy, flushed face, rumpled lamellar armour, wine gourd at the belt", weapon "broad-bladed dao"} | enemy | [110,-2] | 1.15 | guardian | false | start (asleep until stage 2 of alert) | taunt "Hic... who let these peasants in?" low "My wine... who took my wine?" defeat "Heaven decides the victor. Why ask me?" |
| han_juzi | generic {name "Han Juzi", look "lean officer, grey scale armour, ochre horsehair plume", weapon "spear"} | enemy | [68,-52] | 1.15 | guardian | false | start, `captain_of` granary_2 | taunt "Not one cart leaves this yard burning!" low "Send for the general!" defeat "The cart park is lost." |
| zhao_rui | generic {name "Zhao Rui", look "stout officer, ochre tabard, round shield", weapon "sabre and shield"} | enemy | [100,-34] | 1.20 | guardian | false | start, `captain_of` granary_3 | taunt "Wuchao is Yuan's larder. You will not eat from it." low "Shields! Close up!" defeat "Forgive me, Chunyu." |
| lu_weihuang | generic {name "Lu Weihuang", look "dock officer, wet cloak, boatman's boots", weapon "halberd"} | enemy | [104,-80] | 1.15 | duelist | false | start, `captain_of` granary_5 | taunt "The dock is mine. The river is at your back." low "Boats! Bring the boats!" defeat "The grain... the grain..." |
| yuan_shao | hero `yuan_shao` | enemy | [112,18] | 1.50 | tactician | true | event (g_yuan_shao) | taunt "I have a hundred thousand men. You have a torch." low "Archers! Bury them in arrows!" defeat "My army, my grain... over the river, every man who can ride!" |
| xu_chu | hero `xu_chu` | ally | [70,2] | 1.40 | charger | false | event (g_alarm or g_exposed) | taunt "Come on, then!" low "Still standing." defeat "Lord Cao... forgive me." |
| xu_huang | hero `xu_huang` | ally | [84,18] | 1.30 | guardian | false | event (g_yuan_shao) | taunt "I hold this ground." low "Hold fast." defeat "I have failed my lord." |

  Speaker-only people (no body): Liu Yan, Xun You, Xu You, Cao Hong, Cao Cao (commander voice), Yuan sentries, Zhang He. Never more than 5 officers in view: the prologue has Yan Liang, Guan Yu, Zhang Liao; the raid has at most Chunyu, one captain, Xu Chu, Yuan Shao, Xu Huang.
- **Objectives:**

| id | text | type | target | count | time | main | after |
|---|---|---|---|---|---|---|---|
| o1 | Break the Yuan siege camp south of Baima | capture | siege_south | 1 | 0 | true | [] |
| o2 | Cut down Yan Liang under his canopy | defeat | yan_liang | 1 | 0 | true | [o1] |
| o3 | Ride to Guandu camp and meet Xu You | reach | pos [-6,52] radius 12 | 0 | 0 | true | [o2] |
| o4 | Pass the Yuan pickets in disguise and reach Wuchao gate | reach | pos [72,0] radius 10 | 0 | 0 | true | [o3] |
| o5 | Burn the five granaries | capture | granary_1 .. granary_5 | 5 | 0 | true | [o4] |
| o6 | Capture Chunyu Qiong in his hall | defeat | chunyu_qiong | 1 | 0 | true | [o4] |
| o7 | Break Yuan Shao's relief column | defeat | yuan_shao (counts as done when he routs at 25% HP) | 1 | 0 | true | added by event g_yuan_shao |

- **Lose conditions:** `player_dead`; `timer` "dawn" of 840 s that starts when the disguise starts (event g_disguise, a `timer` do-event, see Engine request 3; fallback: lose `timer` 1500 s of battle time). No `ally_dead`, no `base_lost`.
- **Events:** (the `do` column uses the types of ARCHITECTURE section 6 plus `message`, `intensity`, `ally_order` from `director.md`; `L` ids point to the dialogue list below)

| id | when | once | do |
|---|---|---|---|
| g_start | {type: start} | true | camera {pos [-80,-8], time 3.5}; message "Baima, spring of 200" (info); music {track bgm_guandu}; intensity 0.35; say g01, g02 |
| g_yan_liang | {type: base_captured, id siege_south} | true | camera {focus yan_liang_hill, time 3}; spawn_officer yan_liang (pos [-76,-2], charger, boss); spawn_wave {team 1, pos [-70,-6], count 24, mix {captain 0.25, sword 0.4, spear 0.35}, order hunt}; intensity 0.85; say g03, g04 |
| g_canopy_guard | {type: hp_below, id yan_liang, frac 0.5} | true | spawn_wave {team 1, pos [-82,-18], count 14, mix {spear 1.0}, order hunt}; say g05 |
| g_baima_relieved | {type: officer_dead, id yan_liang} | true | morale {team 1, delta -0.30}; retreat {team 1}; message "Baima is relieved" (good); say g06, g07, g08; ally_order guan_yu hold [-80,-8]; ally_order zhang_liao goto [-10,50]; intensity 0.3 |
| g_yan_ford | {type: enter, pos [-52,44], radius 18} | true | spawn_wave {team 1, pos [-60,0], count 26, mix {sword 0.4, spear 0.4, archer 0.2}, order hunt}; say g09; intensity 0.65 |
| g_xu_you | {type: enter, pos [-6,52], radius 14} (after o3 is active) | true | message "Tenth month, 200. The grain is nearly gone." (info); camera {pos [-6,50], time 3}; light NIGHT over 10 s (request 2); say g10, g11, g12, g13, g14, g15; music intensity 0.2; spawn_wave {team 1, pos [-2,10], count 16, mix {archer 0.7, spear 0.3}, order advance to [-6,40]} (mound archers harass the camp while Xu You speaks) |
| g_disguise | {type: enter, pos [22,52], radius 8} (after o3 done) | true | stealth on, disguised true (request 1); timer {id relief, time 540, then event g_yuan_shao}; timer {id dawn, time 840, then lose}; objective o4 active; message "Yuan banners up. Walk. Do not draw." (info); say g16, g17; music intensity 0.15; spawn_wave {team 0, pos [26,52], count 20, order follow} (the 20 raiders walk behind the player, 4 m back) |
| g_gate | {type: objective, id o4, state done} | true | open_gate wuchao_gate; objective_add o5, o6; say g23; message "Five granaries. Chunyu Qiong." (info); intensity 0.3 |
| g_burn | {type: base_captured, id granary_*} (repeats, once false; the author may write five events) | false | fire_attack {pos = base pos, radius 8, time 100}; alert add +20 (request 1); weather embers (first time only); morale {team 1, delta -0.06}; message "Granary n of 5 burns" (good); say g24 (first granary only); intensity +0.1 per granary |
| g_alarm | {type: alert_above, value 60} (request 1) | true | open_gate wuchao_gate; spawn_wave {team 1, pos [96,-2], count 36, mix {spear 0.4, sword 0.3, archer 0.3}, order hunt}; spawn_officer xu_chu (ally, pos [70,2], charger); spawn_wave {team 0, pos [68,2], count 20, order advance to [92,-2]}; say g25, g26, g27; intensity 0.85. Fallback (no request): fire on the first `base_captured` or on the first officer KO inside the fort. |
| g_exposed | {type: alert_above, value 100} (request 1) | true | disguise off; message "Discovered! The disguise is gone" (warn); timer {id relief, time 60, then event g_yuan_shao} (cuts the relief time to 60 s if longer); say g28, g29; intensity 0.95 |
| g_yuan_shao | {type: objective, id o5, progress 4} (also fired by timer `relief`) | true | open_gate wuchao_east; camera {pos [114,18], time 3}; spawn_officer yuan_shao (pos [112,18], tactician, boss; a duplicate spawn of the same id is ignored); spawn_wave {team 1, pos [112,20], count 30, mix {spear 0.4, sword 0.3, archer 0.3}, order hunt}; spawn_officer xu_huang (ally, pos [84,18], guardian); objective_add o7; weather embers; say g30, g31, g32; intensity 1.0 |
| g_chunyu | {type: officer_dead, id chunyu_qiong} | true | message "Wuchao's commander is down" (good); morale {team 1, delta -0.12}; say g33, g34 |
| g_dawn | {type: officer_dead, id yuan_shao} (or Yuan Shao routs) | true | retreat {team 1}; light SUNRISE over 14 s (request 2); weather leaves; camera {pos [100,0], time 5}; music victory; say g35, g36, g37 |

  Dialogue (37 lines; each at most 90 characters; 3 iconic Chinese lines marked [novel]):
  - g_start: g01 Zhang Liao: "Baima has held a month. Yan Liang's camp sits between us and the gate." / g02 Guan Yu: "His canopy stands on the mound. Break the south camp and he must come down."
  - g_yan_liang: g03 Yan Liang: "A small army under a smaller man. Stand before my canopy and be counted." / g04 Guan Yu: "He rides on pride alone. Go to him. I will keep the road clear."
  - g_canopy_guard: g05 Yan Liang: "Close up! Not one of them leaves this field with his head!"
  - g_baima_relieved: g06 Guan Yu: "The cut is yours. I only held the road." / g07 Liu Yan: "Baima stands because you came. Take the east road; Cao Cao waits at Guandu." / g08 Zhang Liao: "Yuan Shao will cross the river now. We fall back to Guandu and dig in."
  - g_yan_ford: g09 Zhang Liao: "Yuan riders on our tail! Make them pay at the ford, then keep marching."
  - g_xu_you: g10 Xun You: "Months of siege, my lord. The grain is almost gone." / g11 Cao Cao: "子遠肯來，吾事濟矣。(If Ziyuan has come, my cause is won.)" [novel] / g12 Xu You: "Yuan Shao keeps his grain at Wuchao. Chunyu Qiong guards it, and drinks." / g13 Xu You: "Take five thousand. Fly Yuan's banners. Reach Wuchao before the sun." / g14 Cao Hong: "I hold Guandu. Burn it all, my lord, then come home." / g15 Cao Cao: "Gag the horses. Bundle the straw. We march at dusk."
  - g_disguise: g16 Cao Cao: "From here we are Yuan's men. Walk, do not run. Draw no blade unless you must." / g17 Xu You: "Hold Guard to answer a sentry. A drawn blade tells them everything."
  - checkpoints (spoken by the stealth system): picket_1 enter g18 Yuan Sentry: "Halt! Whose men are you, at this hour?"; the player holds Guard and g19 Player: "蔣奇奉命往烏巢護糧。(Jiang Qi sends us to guard the grain.)" [novel]; pass g20 Yuan Sentry: "Jiang Qi's men? Pass. Tell Chunyu the road is quiet." ford_post (enter and pass): g21 Ford Sentry: "Reinforcements for Wuchao? The gate opens at the third horn." wuchao_gate (enter and pass): g22 Gate Guard: "Wine is flowing inside. The general will not thank you for waking him."
  - g_gate: g23 Xu You: "Five granaries. Stand on each until the flame takes. Kill the captains first."
  - g_burn (first): g24 Cao Cao: "Good. Let the sky tell Yuan Shao what has happened."
  - g_alarm: g25 Yuan Sentry: "Raiders! Those are Cao's men! Sound the horns!" / g26 Chunyu Qiong: "Who woke me? Cut them down! Where is my wine?" / g27 Cao Cao: "諸將只顧奮力向前，待賊至背後，方可回戰！(Press on! Turn when they are at our backs!)" [novel]
  - g_exposed: g28 Xu You: "The banners are useless now. Fight, and keep the fires burning!" / g29 Xu Chu: "Room for one more at this party? I brought my own firewood."
  - g_yuan_shao: g30 Yuan Shao: "Who dares fire the grain of Yuan? Bring me their heads before the sun is up!" / g31 Yuan Shao: "I have a hundred thousand men. You have a torch." / g32 Xu Huang: "I hold the rear. Finish the granaries. He will not pass me."
  - g_chunyu: g33 Chunyu Qiong: "Heaven decides the victor. Why ask me?" [history, Cao Man Zhuan] / g34 Xu You: "Do not spare him. A man like that comes back for revenge." [history]
  - g_dawn: g35 Yuan Shao: "My army... my grain... Over the river, every man who can ride!" / g36 Zhang He: "I am done with a master who will not listen. I kneel to Cao Cao." / g37 Cao Cao: "The sun rises on Guandu. Yuan's grain is ash."
- **Unique gameplay idea: NIGHT RAID WITH DISGUISE AND ALERT METER.**
  - State: `stealth.on` (set by g_disguise), `disguised` (bool), `alert` 0..100, stage 0 Quiet (0-29), stage 1 Suspicious (30-59), stage 2 Alarm (60-99), stage 3 Exposed (100). Enemy soldiers and officers at Wuchao, the pickets and the compound start `unaware` (they walk short patrol loops of 6 m radius, or stand at posts).
  - Stage 0: unaware enemies ignore the player completely (no aggro, no attack tokens). Attacking an unaware soldier is allowed. Stage 1: unaware soldiers within 12 m stop, turn to face the player, and checkpoints take 1.5 times longer. Stage 2: the garrison turns out (all soldiers within 60 m of the player switch to the normal hunt AI; towers fire; the gate opens; allies arrive; the disguise no longer protects). Stage 3: disguise lost for good; the relief timer is cut to 60 s.
  - Alert sources (all numbers per event): KO of a soldier +4 if another living enemy within 14 m has line of sight, else +1; KO of a captain or officer +18 seen, +6 unseen; musou start +30; running (speed above 5 m/s) within 5 m of an unaware soldier +1.5 per second; granary capture starts (the player stands inside the ring with the captain dead) +10; granary burns +20 (event g_burn); failing a checkpoint +35. Decay: -3 per second after 4 s without line of sight from any enemy within 25 m. Floor: alert never falls below 8 times the number of burned granaries (so the night gets louder by itself).
  - Checkpoints (disguised, alert below 60): `picket_1` [40,42] radius 9, 2.5 s; `ford_post` [56,12] radius 9, 3.0 s; `wuchao_gate` [72,0] radius 8, 3.5 s. When the player enters the radius, the nearest sentry challenges (line shown), the HUD ring "Hold Guard to answer" fills over the time (times x1.5 at stage 1). To pass the player must hold Guard, and must not attack, dodge, jump or exceed 3.5 m/s. Success: the post becomes cleared (its soldiers stay unaware, the pass line is spoken). Failure (the player attacks or leaves the ring at speed): alert +35 and the 6 nearest soldiers turn hostile. The first fail is soft: the fight is the normal musou fight.
  - HUD: top-centre bar 220 px wide with three marks (30, 60, 100), colours ochre, amber, red, an eye icon that opens with the stage; the dawn countdown below it ("Dawn 12:30"); granary icons 0/5 under the objective list; the sentry ring at the screen centre during a check. Soldiers show a small "!" over the head when they turn hostile. The minimap shows checkpoints as rings.
  - AI officers: guardians stay at their posts and turn at stage 1; Chunyu Qiong is drunk and asleep in his hall until stage 2: telegraph time x1.4 and he staggers every 6 s; at stage 2 he does not flee but swings wide. Yuan Shao (tactician) calls an arrow volley (ring radius 7 m, delay 1.2 s, 20 arrows, 10 damage each) every 12 s on the player, uses slow grand cuts, calls 8 guards at 60 percent and 30 percent HP and routs at 25 percent HP toward the east gate.
  - The best player plan: burn the two outer granaries (g1, g2) quietly, pass the gate, kill the two inner captains one by one, and take the dock last. A loud player can hit the central plaza first and fight the whole garrison with musou, at the price of an early Yuan Shao.
  - Engine request 1: `stealth`. Campaign key `"stealth": {start false, stages [30,60,100], decay_per_s 3, decay_delay 4, floor_per_granary 8, rules [...numbers above...], checkpoints [{id,pos,radius,time,enter_line,pass_line}]}`; do-events `{type:"stealth", on:bool, disguised:bool}` and `{type:"alert", add:n}` or `{set:n}`; when-type `alert_above` {value}; HUD bar; the per-soldier `unaware` flag that stops targeting the player; the cosmetic disguise (ochre cloak tint and a banner pole on the back [invented colour]). Fallback with the existing lists only: the Wuchao garrison is spawned with `order_team 1 hold`; one `enter` event per checkpoint says the lines; the first `base_captured` or the first officer KO inside the fort runs `order_team 1 hunt` (this is event g_alarm without the meter).
  - Engine request 2: `light` do-event `{type:"light", sun:{elev,azim,color,energy}, fog:{density,color}, time}` (every field optional, linear blend over `time` seconds). Fallback: none needed; the map stays pre-dawn.
  - Engine request 3: `timer` do-event with a HUD countdown `{type:"timer", id, time, show:true, then:"lose"|"<event id>"}`; and when-type `objective` with `progress` (done count of a `capture` objective). Fallback: lose `timer` 1500 and a fixed `time` event for Yuan Shao at 1020 s.
- **Win / lose / ending:**
  - Win: o1 to o7 all done: Chunyu Qiong captured, five granaries burned, Yuan Shao routed. Lose: player dead, or the dawn timer runs out (Yuan Shao's relief column and the full garrison are on the raiders).
  - intro: (1) "Spring, 200. Yuan Shao stands on the Yellow River with a hundred thousand men. Cao Cao has a tenth of that." (2) "Liu Yan holds Baima with a few hundred men. Yan Liang is breaking him. Cut down Yan Liang and relieve the town." (3) "Autumn. The grain is nearly gone. A traitor from Yuan's own table knows where Yuan keeps his."
  - outro_win: (1) "By dawn Wuchao is a field of black ash. Yuan's grain is gone, and with it the nerve of his army." (2) "Zhang He and Gao Lan lay down their banners. Yuan Shao crosses the river with eight hundred riders." (3) "Cao Cao has not won the north yet. He has won the road to it."
  - outro_lose: (1) "The horns of Wuchao wake the whole Yuan camp. The raiders are cut off in the dark." (2) "Yuan's grain still stands. Cao Cao's camp has none, and winter is coming to Guandu."
  - rewards {gold 700, xp 450, unlock_heroes [xu_chu, xu_huang, dian_wei], unlock_campaigns [changban]}; par {time 780, kos 300}.
- **Difficulty notes:** Difficulty 3 against campaign 2 (a fortress with ladders and one duel): 240 enemy soldiers (more than the 220 of the ARCHITECTURE example), a high share of archers (22 percent), two bosses (Yan Liang, Yuan Shao), three field officers at the granaries, a timer and an alert meter. The Baima prologue is a plain musou fight with clear goals and teaches "kill the captain, hold the ring to capture"; the Guandu camp briefing then explains the disguise, and picket 1 is a safe place to learn the answer ring, because failing it costs only one small fight. Granary 1 is far from every officer and has no captain officer, so the first fire is easy. The alert floor makes the second half louder without extra scripts.
- **Music:** Track `bgm_guandu`. Mood: cold tension, then breath-held stealth, then war, then a sunrise release. Instruments: bowed erhu and low strings, sparse plucked guqin, bamboo xiao (flute), big frame drums (heartbeat in the stealth part), suona and low brass for the war parts, a small choir in the final bars. Intensity curve (0..1): start 0.35; Yan Liang appears 0.85; Baima relieved 0.3 (a short fanfare); the march 0.5 then 0.2 in the camp; disguise 0.15 (heartbeat drum and guqin only); picket and checkpoint tension 0.2-0.3; first fire 0.5; each further granary +0.1; alarm 0.85; exposed 0.95; Yuan Shao 1.0; dawn 0.4 then 0.2 (erhu and strings, choir).

---

## 4. Changban: The Dragon at the Bridge 長坂 [changban]

- **Meta:** Year 208, autumn (the 9th lunar month, October) [history]. Place: Changban, near Dangyang, Hubei (south of today's Duodao District, Jingmen). Time of day: dusk, deepening to night. Difficulty 4. Protagonist kingdom: shu. Playable: any unlocked hero; default heroes `["zhao_yun"]` (always selectable). Unlocks: zhuge_liang, huang_zhong, cai_wenji. Next campaign: red_cliffs. Music: dusk war drums, grief, then a stand-and-hold finale; track `bgm_changban`, ambience `amb_changban`. Estimated play time: 11 minutes (ring 2, wagons 2, hamlet and escort 4, bridge 3).
- **History in short:**
  1. [history] After Liu Biao died, his son Liu Cong surrendered Jing Province to Cao Cao. Liu Bei, who was not told, fled south toward Jiangling with more than 100,000 mostly unarmed people and thousands of carts. The mass of villagers slowed him to a crawl.
  2. [history] Cao Cao left his baggage and chased with 5,000 elite cavalry. Sources describe a pursuit of about 300 li in a day and a night (the figure is repeated in modern sources; treat it as approximate). Cao Chun, whose Tiger-Leopard Cavalry were Cao's elite mounted guard (only men who had already commanded 100 or more were admitted), captured Liu Bei's two daughters and much of his equipment.
  3. [history] Liu Bei gave up his family and fled with Zhuge Liang, Zhang Fei, Zhao Yun and a few horsemen. Zhao Yun carried the infant Liu Shan (A-Dou) and protected Lady Gan, Liu Shan's mother. Zhang Fei, with 20 horsemen, guarded the rear; the bridge was already cut when he shouted, in the Wikipedia wording, "I'm Zhang Yide. You can come forth and fight me to the death!", and none dared come near. Guan Yu's boats met the party at Han Ford; Liu Bei reached Xiakou.
  4. [novel] A rumour says Zhao Yun has defected. He rides back with a few riders, finds Jian Yong and Lady Gan, rescues Mi Zhu from Chunyu Dao, spears Xiahou En and takes Cao Cao's Qinggang sword from his back (it cuts iron like mud). Wounded Lady Mi sits by a dry well beside a burned earthen wall, hands him A-Dou, refuses his horse, and throws herself in the well; he pushes the wall over the well, binds A-Dou inside his armour. He falls into a pit with Zhang He above him, and a red glow lifts the horse out. He kills or beats Yan Ming, Ma Yan, Zhang Kai, Jiao Chu, Zhang Nan, Zhong Jin and Zhong Shen. Cao Cao watches from Jingshan Hill and orders no arrows: take him alive.
  5. [novel] At the bridge Zhang Fei has his riders drag branches behind their horses so the dust behind the trees looks like an ambush. He roars three times; Xiahou Jie falls dead from his horse; Cao's army pulls back. Then Zhang Fei breaks the bridge. Liu Bei says "brave but careless". Zhao Yun gives A-Dou to Liu Bei, who throws the child to the ground: "For this child I nearly lost a general!"
  6. [history/novel] Terrain: Changban was a long slope with oak forest at the edge of the old Yunmeng marsh; local tradition places the small bridge where Zhao Yun found Lady Mi and the bridge of Zhang Fei in the fields west of the slope.
  - **Game changes:** (a) Lady Mi lives: the well scene is played, she begs to be left, Zhao Yun refuses. In the novel she dies; in history she is not recorded at Changban (Lady Gan is the survivor) [invented]. (b) A-Dou rides on the player's chest as a carried "pseudo ally" with its own HP bar. (c) Zhao Yun's Qinggang model is in the game from the first second (the contract keeps the present weapon); taking the sword from Xiahou En "awakens" it (a short power-up with a blue-white flare) [invented dramatisation of the novel]. (d) Zhang Fei is an ally on the near end of the bridge, the player fights with him; the bridge-hold is a survive/defend objective, the roar is a scripted morale break. The novel and history disagree on when the bridge is cut; the game cuts it last. (e) The 100,000 refugees are reduced to one wagon circle and a few carts. (f) Cao Cao is a voice from his hill; Cao Chun leads the final charge; Wen Pin guards the breach. (g) The pit trap and Zhao Yun's "seven times in and out" are not played; Zhang He is a pursuer. (h) Optional side rescue: Liu Bei's two daughters, captured by Cao Chun [history], are held in the red tent of the present game's enemy camp.
- **Present game kept (read from `design.md`, `world/world.gd`, `world_props.gd`, `crowd_sim.gd`, `main.gd`):** the hero starts at [0,0] facing south with a ring of soldiers that closes at 3-12 m (soldiers spawn 9-26 m away); no more than 3 soldiers attack at once; nine fire pits around the start at [28,10], [15,26], [-4,24], [-16,13], [-40,0], [-12,-10], [-4,-22], [11,-20], [15,-5]; a cart road runs from [-112,-54] through [4,-3] to [112,32] and a lane from [-46,-112] through [7,16] to [44,112]; Cao's palisade lies south at z 62-65 with a 10 m gate at x -4..6 and a small gap near x 25, plus broken palisades at x -66 (z -12..50) and x 72 (z -30..40); the main camp rows of tents lie south at z 86 and z 100 and the red command tent at [8,96]; outlying tents at [-70,-34], [-74,-20], [64,-60], [78,14], [-62,66]; dusk sun low in the south-south-west (azim -35, elev 13), the fog is cool blue; the design notes plan the officer Xiahou En, base capture and an escape. The campaign adds: the escape becomes a real route to a bridge, and the camp becomes the start of a three-act story.
- **Map:**
  - Theme `plains`, size [240, 200], seed 208, time `dusk`, sky `plains` (the present game uses the `belfast_sunset_puresky_2k` panorama; same file). Sun {elev 13, azim -35, color "#ffc794", energy 2.7} (present values). Fog {density 0.0012, color "#5c6b94"} (present 0.0010 plus volumetric 0.0016; a little denser for smoke). Weather `embers`. Music `bgm_changban`. Ambience `amb_changban` (distant drums, ox lows, crying refugees far away, crackling fire, wind in dry grass; the river rushes louder toward the east).
  - Light presets for the `light` event (Engine request 3): DEEP DUSK {sun elev 7, azim -35, color "#ff9d63", energy 1.8; fog 0.0014, "#54608a"}; NIGHT BRIDGE {sun elev 2, azim -35, color "#ff7f4d", energy 0.9; fog 0.0016, "#3c4668"}; LAST GLOW {sun elev -2, energy 0.5}.
  - Ground layers: `dry_grass` (base, tint "#c7b88a"), `mud` (trampled strips along the cart road, the wagon circle, the camp), `leaf` (patches under dead trees), `ash` (hamlet, fire pits), `packed_earth` (camp interior, bridge approach).
  - Terrain: hills amp 1.0; ridge all {height 150, dist 120} (the far mountains of the present game); mound `cao_hill` [0,-86] radius 12 height 7 (blocking; Cao Cao's silk-canopy pavilion `tent_round` and 6 banner poles on top; a `beacon`); the far (east) bank is a dense `broadleaf` (oak) wood.
  - Water: river `changban_river`, `{kind: river, path: [[96,-100],[99,-40],[98,0],[99,60],[96,100]], width 12, depth 1.6, flow [0,1]}` (x about 92-104; the bridge adds its own way). The east bank strip x 104..120 is walkable (the safe zone of Liu Bei's party).
  - Landmark bridge: `changban_bridge`, type `bridge_wood`, pos [98,27], yaw 90, scale 1.0, params {length 16, width 5, rails true}: a 5 m wide chokepoint.
  - Walls (palisade, height 3.6, thick 0.8; `broken` = damaged parts): `pal_south_a` [[-48,63],[-4,65]] broken [[0.80,0.86]]; `pal_south_b` [[6,65],[52,62]] broken [[0.39,0.46]] (the small gap at x about 25); the 10 m opening between them at x -4..6 is the south gate; `pal_west` [[-66,50],[-66,-12]] broken [[0.20,0.30],[0.62,0.70]]; `pal_east` [[70,40],[72,-30]] broken [[0.26,0.36],[0.70,0.78]] (the 7 m gap at [72,19] is the east breach on the cart road); `hamlet_wall` style ruin [[-98,-38],[-82,-38],[-82,-50]] broken [[0.45,0.55]] (the earth wall beside the well).
  - Roads: `cart_road` [[-112,-54],[-60,-30],[4,-3],[60,15],[72,19],[88,25],[112,32]] width 4 ruts true; `lane` [[-46,-112],[-20,-50],[7,16],[25,64],[44,112]] width 3.
  - Props: present set kept (boulders 70 in the ring 12-92 m, small near the middle; 14 mossy rocks beyond 46 m; dead trees; logs and debris; chevaux-de-frise 12 along the south palisade at z 68-72; broken carts along the roads; barrels and crates by the tents; arrows and spears scatter 120; 9 fire pits). New: burnt hamlet `house` x3 (burning) at [-96,-52], [-90,-56], [-80,-52] plus `burnt` trees x8 and a `well` landmark at [-86,-44]; wagon ring `wagon` x9 and `cart` x6 on a circle radius 9 at [-84,34], `haystack` x3, 14 `crates` and `barrel`; `corpses_pile` x6 (props only) along the cart road west of centre; the east bank wood `broadleaf` scatter 120 in rect [106,-100,120,100], min_dist 3, with 12 `banner_pole` decoys inside the trees (the dust trick [novel]); 40 `banner_pole` Cao banners on the plain; `tent` x5 and `tent_big` red command tent at [8,93] (moved 3 m north from the present game to fit the map; the second tent row moves from z 100 to z 94). Fires at load: the 9 pits (`camp`), the hamlet houses (`burn` x3), the wagon circle (`camp` x2), the breach (`torch` x2), the bridge heads (`torch` x2), the red tent (`camp` x2).
  - Landmarks:

| name | id | [x,z] | radius | purpose |
|---|---|---|---|---|
| Camp South Gate | south_gate | [1,63] | 10 | the 10 m opening in the south palisade; Xiahou En's post |
| Refugee Wagon Circle | wagon_circle | [-84,34] | 12 | Liu Bei's wagons under attack: Jian Yong, Mi Zhu, Lady Gan, civilians |
| Burnt Hamlet and Well | burnt_hamlet | [-86,-44] | 10 | Lady Mi sits by the dry well beside the earth wall |
| Cao's Hill | cao_hill | [0,-86] | 12 | Cao Cao's viewpoint (Jingshan Hill in the novel); blocking mound |
| Battlefield Centre | centre | [4,-3] | 30 | the fires of the present game; the Zhong brothers' ambush |
| East Breach | east_breach | [72,19] | 10 | gap in the east palisade on the cart road; Wen Pin's block |
| Changban Bridge | changban_bridge | [98,27] | 8 | 16 m wooden bridge over the river; the finale |
| Bridge Head (east bank) | bridge_head | [104,27] | 9 | Zhang Fei's post; the base to defend |
| Red Command Tent | red_tent | [8,92] | 12 | Cao Chun's HQ in the camp; Liu Bei's daughters (optional rescue) |

- **ASCII sketch** (1 column = 4 m, 1 row = 6.67 m; ticks every 20 m):

```
   z\x -120 -100 -80  -60  -40  -20  0    20   40   60   80   100  120
      +----+----+----+----+----+----+----+----+----+----+----+----+
 -100+                  ,,       oooooo                    ~~~    |
     |                   ,,      o    o                    ~~~    |
     |                    ,      o  H oo                   ~~~    |
  -80+                     ,     oooooo                    ~~~    |
     |                      ,                              ~~~    |
     |                       ,                             ~~~    |
  -60+..     h               ,,                     t       ~~    |
     | .....h  #h             ,,                            ~~    |
     |     ...W#               ,                            ~~    |
  -40+     #####..t.            ,                           ~~    |
     |            z....         ,,                    #     ~~    |
     |                 ....      , f                  #     ~~    |
  -20+           t         ....   ,   f       j       #     ~~    |
     |             #           ..f,,                  #     ~~    |
     |             #               ,...f              #     ~~    |
    0+             #      f         S  ......         #     ~~    |
     |             #            f   ,,     f......    # C   ~~    |
     |             #                 ,,           ....Et    ~~    |
   20+        ww   #               f  ,f             #..... ~~ F  |
     |       ww w  #                  ,,             #    ====B.  |
     |       w www #                   ,             #      ~~    |
   40+      cwwww  #                    ,            #      ~~    |
     |             #                    ,,                  ~~    |
     |                                   ,                  ~~    |
   60+              t   ############G#############          ~~    |
     |                                    ,,                ~~    |
     |                                     ,,              ~~~    |
   80+                    tt t t tt         ,,             ~~~    |
     |                                R      ,             ~~~    |
     |                     t t t t t          ,,           ~~~    |
  100++----+----+----+----+----+----+----+----+----+----+----+----+
```

Legend: S start (and the centre fires `f`); G south gate (south palisade `#` with the two openings); R red command tent, t tents; W well and Lady Mi (h burnt houses, # ruin wall); w wagon circle, c Chunyu Dao's raiders; z Zhang He's chase trigger on the cart road (he spawns behind the player, at the hamlet exit); j the Zhong brothers' ambush at the centre-east; H Cao's hill (o = mound ring); E east breach in the east palisade (`#` at x 72), C Cao Chun's staging point; ~ river with `=` bridge and B bridge head; F Zhang Fei on the east bank; `.` cart road, `,` lane. North is up. The far (east) bank is a wood. The sun sets at the lower left (south-south-west).

- **Start:** pos [0, 0], yaw 0 (facing south toward the gate, sun ahead on the left). **Soldiers:** enemy 300, ally 40, mix {spear 0.50, sword 0.27, archer 0.13, captain 0.10}. Initial enemy spread: the ring around the start 80 (spawned 9-26 m out as in the present game), south camp and gate 60, wagon circle raiders 36, hamlet looters 30, centre 40, east breach 30, rest roaming the plain. Ally spread: wagon circle guards 14 (being overrun), bridge head 20 (Zhang Fei's 20 horsemen [history]), 6 roaming.
- **Bases:**

| id | name | pos | radius | owner | captain |
|---|---|---|---|---|---|
| south_gate | Camp South Gate | [1,63] | 10 | enemy | true (`captain_of`: xiahou_en) |
| wagon_circle | Refugee Wagon Circle | [-84,34] | 12 | enemy | true (`captain_of`: chunyu_dao) |
| burnt_hamlet | Burnt Hamlet | [-86,-44] | 10 | enemy | true (2 captain soldiers; the looters) |
| east_breach | East Breach | [72,19] | 10 | enemy | true (`captain_of`: wen_pin) |
| bridge_head | Bridge Head | [104,27] | 9 | ally | false |
| red_tent | Cao Chun's Red Tent | [8,92] | 12 | enemy | true (3 captain soldiers; optional) |

  Capturing a base makes the area quieter (the Director aims 70 percent of waves at enemy-owned bases) and gives allies: wagon_circle 12 spearmen who follow Lady Mi, red_tent 12 more.
- **Officers:**

| id | hero id or generic | team | pos | level | ai | boss | arrive | lines {taunt, low, defeat} |
|---|---|---|---|---|---|---|---|---|
| xiahou_en | generic {name "Xiahou En", look "Cao's sword-bearer, scarlet sash, lacquered black armour, a sheathed sword on the back", weapon "Qinggang sword (jian)"} | enemy | [1,58] | 1.25 | duelist | false | event (c_ring_done), `captain_of` south_gate | taunt "A lone horseman? I carry the Chancellor's own Qinggang. Come and die on it." low "The sword... do not touch the sword!" defeat "Lord Cao... forgive me." |
| chunyu_dao | generic {name "Chunyu Dao", look "raider captain, iron lamellar, red tassels", weapon "long spear"} | enemy | [-96,46] | 1.30 | charger | false | event (c_wagons), `captain_of` wagon_circle | taunt "Pretty carts. Hand over the silk and the children." low "Back! Back to the horses!" defeat "Not by a boy in white..." |
| zhang_he | generic {name "Zhang He", look "lean cavalry general, grey cloak, crested helm", weapon "spear"} | enemy | [-96,-36] | 1.50 | charger | false | event (c_chase) | taunt "Run, little dragon! The Chancellor wants you alive. I want your horse!" low "He bleeds, but he does not slow..." defeat "Zhao Yun... another day." |
| zhong_jin | generic {name "Zhong Jin", look "burly officer, green cloak, scarred cheek", weapon "battle axe"} | enemy | [38,-18] | 1.40 | guardian | false | event (c_cao_hill) | taunt "I split helmets with this axe, Zhao Yun! Yours is next!" low "Brother, help!" defeat "My axe..." |
| zhong_shen | generic {name "Zhong Shen", look "younger brother, bare-headed, red sash", weapon "halberd"} | enemy | [42,-10] | 1.40 | guardian | false | event (c_cao_hill) | taunt "And I finish what my brother leaves." low "Jin! Jin, where are you?" defeat "Forgive me, brother." |
| wen_pin | generic {name "Wen Pin", look "Jing Province general, dark blue armour, tall plume", weapon "sabre and shield"} | enemy | [80,19] | 1.50 | guardian | false | start, `captain_of` east_breach | taunt "The road ends here, general. Cao Chun's riders hold the breach." low "Shield wall! Close up!" defeat "The bridge... is open." |
| cao_chun | generic {name "Cao Chun", look "Tiger-Leopard cavalry commander, leopard-spotted cloak, heavy armour", weapon "long glaive"} | enemy | [76,12] | 1.70 | charger | true | event (c_wave2) | taunt "Tiger-Leopard riders, over the planks! He is only one man!" low "Riders, to me! All of you!" defeat "The Chancellor will hear of this beard." |
| xiahou_jie | generic {name "Xiahou Jie", look "young cavalry officer, silk cloak, thin helm", weapon "sword"} | enemy | [84,24] | 1.00 | coward | false | event (c_roar), 1 HP (optional cameo) | taunt "I will take his head myself." low "That voice..." defeat "Mercy..." |
| zhang_fei | hero `zhang_fei` | ally | [106,26] | 1.60 | guardian | false | start (holds at the bridge head until the escort arrives) | taunt "Who dares?" low "Still... not... yet." defeat "Brother, I failed." |
| lady_mi | generic {name "Lady Mi", look "wounded noblewoman, torn blue silk, hair undone, no weapon", weapon "none"} | ally | [-86,-46] | 1.0 (HP 120) | coward (stays close to the player) | false | event (c_well) | taunt "Do not leave me." low "Zilong..." defeat "Tell my lord I tried." |

  Speaker-only: Cao Cao (on cao_hill), Cao Hong, Jian Yong, Mi Zhu, Lady Gan, Liu Bei (east bank), Liu Bei's Daughter. Never more than 5 officers in view at once. If the player picks `zhang_fei`, the ally Zhang Fei is replaced by a generic "Liu Bei's bodyguard"; if the player picks `zhao_yun`'s role-sensitive lines (c07, c24, c33), the lines are said by `Player` with the hero's name.
- **Objectives:**

| id | text | type | target | count | time | main | after |
|---|---|---|---|---|---|---|---|
| o1 | Fight clear of the ring | kos | all soldiers | 40 | 0 | true | [] |
| o2 | Defeat Xiahou En and take the Qinggang sword | defeat | xiahou_en | 1 | 0 | true | [o1] |
| o3 | Relieve the refugee wagon circle | capture | wagon_circle | 1 | 0 | true | [o2] |
| o4 | Find Lady Mi and A-Dou at the burnt hamlet | reach | pos [-86,-44] radius 8; hint_radius 40, reveal 25 (request 4) | 0 | 0 | true | [o3] |
| o5 | Escort Lady Mi and A-Dou to the bridge | escort | lady_mi to bridge_head | 0 | 0 | true | [o4] |
| o6 | Hold the bridge with Zhang Fei | defend_base | bridge_head | 0 | 150 | true | [o5] |
| o7 | Defeat Cao Chun | defeat | cao_chun | 1 | 0 | true | added by event c_wave2 |

  Optional, not an objective: capture `red_tent` (frees Liu Bei's daughters, 12 allies). If `escort` has no destination parameter, use `reach` with `target: lady_mi` inside `bridge_head` and ask the ai owner.
- **Lose conditions:** `player_dead`; `ally_dead` target lady_mi; `ally_dead` target a_dou (the carried child, needs request 1; fallback: Lady Mi carries A-Dou in story only and the condition is dropped); `base_lost` target bridge_head (after o5); `timer` 1500 s (safety net).
- **Events:**

| id | when | once | do |
|---|---|---|---|
| c_start | {type: start} | true | camera {pos [0,0], time 2}; message "Changban, autumn of 208" (info); music {track bgm_changban}; intensity 0.4; say c01, c02 |
| c_ring_done | {type: objective, id o1, state done} | true | camera {focus xiahou_en, time 2.5}; spawn_officer xiahou_en (pos [1,58], duelist); spawn_wave {team 1, pos [1,62], count 8, mix {sword 1.0}, order hunt}; say c03, c04; intensity 0.7 |
| c_qinggang | {type: officer_dead, id xiahou_en} | true | buff {who player, dmg 1.15, reach 1.10, time 0, fx qinggang_awaken} (request 2); message "The Qinggang awakens: +15% damage, +10% reach" (good); say c05, c06, c07; intensity 0.5 |
| c_wagons | {type: enter, pos [-84,34], radius 45} (after o2) | true | camera {focus wagon_circle, time 2}; spawn_officer chunyu_dao (pos [-96,46], charger); spawn_wave {team 1, pos [-100,50], count 30, mix {sword 0.5, spear 0.3, captain 0.2}, order base wagon_circle}; say c08, c09; intensity 0.75 |
| c_wagons_free | {type: base_captured, id wagon_circle} | true | spawn_wave {team 0, pos [-84,34], count 12, mix {spear 1.0}, order follow lady_mi after c_well; until then hold}; objective_add o4 (hint circle); light DEEP DUSK over 20 s (request 3); message "Lady Mi went to the burnt hamlet in the north-west" (info); say c10, c11, c12, c35 |
| c_well | {type: enter, pos [-86,-44], radius 8} (after o3; completes o4) | true | spawn_officer lady_mi (ally, pos [-86,-46], coward); carry {id a_dou, hp 60, share 0.25} (request 1); ally_order lady_mi follow; objective o5 active; spawn_wave {team 1, pos [-100,-60], count 24, mix {sword 0.5, spear 0.5}, order hunt}; say c13, c14, c15; message "A-Dou rides on your chest. Keep Lady Mi alive." (warn); intensity 0.7 |
| c_chase | {type: enter, pos [-62,-30], radius 14} | true | spawn_officer zhang_he (pos [-96,-36], charger); say c16, c17; intensity 0.8 |
| c_cao_hill | {type: enter, pos [4,-3], radius 30} | true | camera {focus cao_hill, time 2.5}; spawn_officer zhong_jin and zhong_shen; spawn_wave {team 1, pos [44,-34], count 30, mix {captain 0.3, sword 0.7}, order hunt} (Tiger-Leopard riders; no archers for 90 s: the "no arrows" order); fire_attack {pos [28,10], radius 9, time 45} (a burning supply wagon train blocks the road; go around); say c18, c19, c20; intensity 0.9 |
| c_breach | {type: enter, pos [62,16], radius 18} | true | camera {pos [104,27], time 2} (the player sees Zhang Fei across the river); spawn_wave {team 1, pos [74,28], count 24, mix {archer 0.3, spear 0.4, sword 0.3}, order hold}; say c21, c22 |
| c_bridge | {type: objective, id o5, state done} | true | ally_order lady_mi hold [114,26]; objective_add o6; light NIGHT BRIDGE over 20 s (request 3); weather fog; spawn_wave {team 1, pos [70,22], count 36, mix {spear 0.5, sword 0.4, captain 0.1}, order advance to bridge_head} (wave 1 after 6 s); say c23, c24, c25; intensity 0.8 |
| c_wave2 | {type: time, t 60, from c_bridge} | true | spawn_officer cao_chun (pos [76,12], charger, boss); spawn_wave {team 1, pos [76,28], count 22, mix {archer 0.8, spear 0.2}, order hold} (volleys across the river); spawn_wave {team 1, pos [74,16], count 20, mix {captain 0.5, sword 0.5}, order advance to bridge_head}; objective_add o7; say c26, c27; camera {focus cao_chun, time 2}; intensity 1.0 |
| c_roar | {type: hp_below, id cao_chun, frac 0.35} | true | spawn_officer xiahou_jie (optional, 1 HP); say c28, c29, c30; morale {team 1, delta -0.60}; retreat {team 1} (all but cao_chun, who falls back to 20 m and fights on); camera {focus zhang_fei, time 2.5}; intensity 1.0 |
| c_daughters | {type: base_captured, id red_tent} | true | spawn_wave {team 0, pos [8,92], count 12, mix {spear 1.0}, order advance to bridge_head}; message "Liu Bei's daughters are free" (good); say c37 |
| c_end | {type: objective, id o6, state done} and o7 done | true | camera {focus changban_bridge, time 4}; light LAST GLOW over 10 s; weather embers; retreat {team 1}; music victory; say c36, c32, c33, c31, c34 |

  Dialogue (37 lines; each at most 90 characters; 3 iconic Chinese lines marked [novel]):
  - c_start: c01 Zhao Yun: "Cao's riders caught the column at dusk. The Lady and the young lord are missing." / c02 Zhao Yun: "First I cut through this ring. Lord Liu, wait for me at the bridge."
  - c_ring_done: c03 Xiahou En: "A lone horseman? I carry the Chancellor's own Qinggang. Come and die on it." / c04 Zhao Yun: "That blade is too fine for a man who guards the baggage."
  - c_qinggang: c05 Zhao Yun: "It cuts as if it were made for my hand. My thanks for carrying it." / c06 Cao Cao: "Who is that general? Take him alive. Not one arrow at him!" [novel] / c07 Cao Hong: "Zhao Zilong of Changshan, my lord." [novel]
  - c_wagons: c08 Jian Yong: "Cao's riders are among the carts! Zilong, help us!" / c09 Chunyu Dao: "Pretty carts. Hand over the silk and the children."
  - c_wagons_free: c10 Mi Zhu: "Zilong, you came back. Lady Mi ran to the burned hamlet, north-west of here." / c11 Jian Yong: "Our guards go east with Lady Gan, to Zhang Fei at the bridge." / c12 Lady Gan: "Bring my sister and the child home, general." / c35 Mi Zhu: "Free the daughters if you can, Zilong! The red tent! Cao Chun keeps them there!"
  - c_well: c13 Lady Mi: "General... take A-Dou. I cannot walk. Leave me by the well." [novel] / c14 Zhao Yun: "No. I carry you both or neither. Keep hold of my cloak, my lady." / c15 Zhao Yun: "A-Dou rides on my chest, under the armour. Stay close behind me."
  - c_chase: c16 Zhang He: "Run, little dragon! The Chancellor wants you alive. I want your horse!" / c17 Zhao Yun: "Keep walking, my lady. I will keep the road open."
  - c_cao_hill: c18 Cao Cao: "Close the ring. Not one arrow. I want that man and that sword." / c19 Zhong Jin: "I split helmets with this axe, Zhao Yun! Yours is next!" / c20 Zhong Shen: "And I finish what my brother leaves."
  - c_breach: c21 Wen Pin: "The road ends here, general. Cao Chun's riders hold the breach." / c22 Zhang Fei: "Zilong! This way! The bridge is at my back!"
  - c_bridge: c23 Zhang Fei: "Cross, and take them to Lord Liu. I hold this bridge until the river dries." / c24 Zhao Yun: "I fight beside you, Yide. Two men on a bridge are an army." / c25 Zhang Fei: "Let them come two at a time. The planks have room for no more."
  - c_wave2: c26 Wen Pin: "Archers, rain on the bridge-head! Riders, trample that beard!" / c27 Cao Chun: "Tiger-Leopard riders, over the planks! He is only one man!"
  - c_roar: c28 Zhang Fei: "我乃燕人張翼德也！誰敢與我決一死戰？(I am Zhang Yide of Yan! Who dares die with me?)" [novel] / c29 Xiahou Jie: "That voice... I cannot... mercy..." [novel] / c30 Cao Cao: "Yunchang once told me Yide takes a general's head from a million men. Hold!" [novel]
  - c_daughters: c37 Liu Bei's Daughter: "Is it true? Father sent his own general for us?" [history: Cao Chun took them]
  - c_end: c36 Liu Bei: "Zilong! Heaven keeps you." / c32 Liu Bei: "為汝這孺子，幾損我一員大將！(For this child I nearly lost a general!)" [novel] / c33 Zhao Yun: "雲雖肝腦塗地，不能報也！(Though I die for you, I cannot repay this.)" [novel] / c31 Zhang Fei: "The bridge is down. Let them swim to the Han if they want us." / c34 Lady Mi: "I owe you two lives, general. His and mine."
- **Unique gameplay idea: ESCORT AND RESCUE, THEN HOLD THE BRIDGE.**
  - Search (o4): the objective marker is a pulsing circle of radius 40 m around [-86,-44] (centre jittered by 12 m) until the player is within 25 m, then it becomes the true marker (Engine request 4). The clue comes from Mi Zhu at the wagon circle, so the search is a story beat and cannot be missed.
  - Carry (o5): at the well A-Dou becomes a pseudo ally `a_dou` carried on the player's chest. HP 60, regenerates 1 HP per second after 6 s without damage. For every hit that lands on the player, 25 percent of the damage (after armour) is also dealt to A-Dou. During MU and MF, and while a perfect guard is active, A-Dou takes no damage. HUD: a small "A-Dou" bar under the player bar, which flashes red below 20 HP. At 0 HP: lose ("A-Dou lost"). Player movement is unchanged (the fun must not slow down); the cost is the extra threat on every hit. (Engine request 1.)
  - Escort (o5): Lady Mi has 120 HP, walks at 5.0 m/s (the hero 6.6), `ally_order follow` at 6-9 m behind. If the player is more than 25 m ahead for 6 s she crouches and stops (the player must return). 35 percent of enemy soldiers within 15 m choose her as the target if she is closer than the player. She recovers 2 HP per second while within 4 m of the player and unhurt for 5 s. HUD: an "Lady Mi" bar and an arrow when she is off screen. The 12 spearmen freed at the wagon circle follow her and soak the first 2 or 3 hits.
  - Route and pressure along the cart road (about 200 m from the hamlet to the bridge): wave of looters at the well, Zhang He's chase on the road at x -62, the fire wall and the Tiger-Leopard riders at the centre (fire zone radius 9 m for 45 s: 6 damage per second to anyone inside, so the player must lead Lady Mi round it), Wen Pin's block with a shield wall at the east breach (capture `east_breach` to open a safe lane), then the bridge.
  - Bridge hold (o6, o7): the bridge is 5 m wide and 16 m long, so the crowd arrives in a line (the best place in the campaign for bowling lines and the musou ring). Zhang Fei holds the east end (ally, 160 percent level, `guardian`); the player and 20 ally soldiers hold the bridge head. Wave 1 (36 soldiers) arrives 6 s after the escort ends; at 60 s Cao Chun and 42 more come, with 22 archers that fire volleys across the river (the ground circle of a volley is shown 1.2 s before it lands; 7 m radius, 10 damage). The roar at Cao Chun's 35 percent HP: a shock ring from Zhang Fei with a morale break of 0.6 on team 1; the army pulls back, and when the 150 s hold has run and Cao Chun is dead or routed the objective is done.
  - Engine request 1: `carry` do-event `{type:"carry", id, hp, share, regen, drop:false}`; pseudo ally id usable by `ally_dead`; HUD bar. Fallback: Lady Mi alone is protected; A-Dou is only in the dialogue.
  - Engine request 2: `buff` do-event `{type:"buff", who:"player", dmg, reach, time, fx}` (time 0 means until the end). Fallback: dialogue only.
  - Engine request 3: `light` do-event `{type:"light", sun:{...}, fog:{...}, time}` (same as the Guandu request). Fallback: the dusk of the present game for the whole campaign.
  - Engine request 4: objective param `hint_radius` and `reveal` for `reach`. Fallback: a normal `reach` marker.
- **Win / lose / ending:**
  - Win: o1 to o7 done: Xiahou En defeated, wagons relieved, Lady Mi and A-Dou escorted to the bridge, the bridge held for 150 s and Cao Chun defeated or routed. Lose: player dead; Lady Mi dead; A-Dou lost; the bridge head lost.
  - intro: (1) "Autumn, 208. Liu Biao is dead and Jing Province has surrendered. Liu Bei flees south with a hundred thousand villagers." (2) "Cao Cao's best cavalry ride a day and a night and catch the column at Changban at dusk." (3) "Liu Bei is gone. His wife and his infant son are lost in the smoke. Zhao Yun turns his horse around."
  - outro_win: (1) "Behind Zhang Fei the planks splinter and fall. Cao's riders stop at the water and stare at one man with a spear." (2) "Liu Bei throws the sleeping child to the ground in a rage, and Zhao Yun weeps. In the old tale a well keeps Lady Mi. Tonight the well keeps nothing." (3) "The road runs on to Han Ford, where Guan Yu's boats are waiting."
  - outro_lose: (1) "The ring closes. The child's cry stops in the smoke." (2) "Liu Bei waits at the bridge until Zhang Fei cuts the planks. No one comes." (3) "Cao Cao rides on to Jiangling."
  - rewards {gold 900, xp 600, unlock_heroes [zhuge_liang, huang_zhong, cai_wenji], unlock_campaigns [red_cliffs]}; par {time 660, kos 380}.
- **Difficulty notes:** Difficulty 4 against campaign 3: 300 soldiers (240 before), 8 enemy officers and 2 allied officers, two protected targets (Lady Mi and A-Dou) instead of one timer, ranged volleys across a river, a fire zone, and a hold fight with a boss. The opener (ring of 80, 40 KOs, then a single duelist officer who gives a power-up) is the present game and teaches the combat in 90 seconds. The wagon circle is the first base fight with allies. The well teaches the carry bar at a calm moment: after the looters the player has 12 m of free space before the chase starts. The roar breaks the final wave, so the hold is hard but not endless.
- **Music:** Track `bgm_changban`. Mood: dusk war, grief, a rescue run, then a stand. Instruments: low war drums and taiko-style hits, long bowed erhu and cello lines, sparse pipa for the Lady Mi scene, horn calls for the cavalry, a solo xiao in the well scene, brass and full drums at the bridge, a hush and one choir note after the roar. Intensity curve (0..1): start 0.4; Xiahou En 0.7; Qinggang 0.5; wagons 0.75; well 0.7 (a quiet bar then drums); chase 0.8; centre 0.9; bridge arrives 0.8; Cao Chun 1.0; roar 1.0 then a hush to 0.3; end 0.3 (erhu alone).

---

---

## 5. Red Cliffs 赤壁 [red_cliffs]

- **Meta:** 208 CE (Jian'an 13), winter solstice night, 11th lunar month. Yangtze River at Red Cliffs; the usual site is near modern Chibi City, Hubei (formerly Puqi), but the exact place is disputed. Time: night, thin river mist, bright winter stars and a low moon. Difficulty 5. Protagonist kingdom: wu. Playable kingdoms: wu. default_heroes: ["huang_gai"]. If the player picks `zhou_yu` or `gan_ning`, that ally officer is not spawned (his lines are skipped). Unlock: zhou_yu, gan_ning, xiao_qiao. Next campaign: tong_gate. Music mood: cold river mist, then war drums, then a burning river. Track `bgm_red_cliffs`, ambience `amb_red_cliffs`. Play time: 17 minutes.

- **History in short:**
  - [history] In winter 208 Cao Cao came down the Yangtze with the captured Jing fleet. He claimed 800,000 men; modern estimates say 200,000-230,000, and 70,000-80,000 of those were Jing troops of doubtful loyalty. The allies had about 50,000 (30,000 of Zhou Yu, Cheng Pu and Lu Su, plus Liu Bei's 20,000).
  - [history] After a first skirmish at Red Cliffs (south bank) Cao Cao withdrew to Wulin on the north bank and moored his ships bow to stern. His northern troops had little river training, suffered seasickness, and an epidemic killed many. Cao Cao himself later blamed the plague for his retreat.
  - [history] Huang Gai saw that the linked ships could burn. He sent Cao Cao a letter of false surrender; Cao Cao answered that he feared a trick but would reward Huang Gai well if it was true.
  - [history] Huang Gai prepared about ten fire ships (mengchong and doujian assault ships; the Sanguozhi says "several tens"), loaded with reeds, firewood and oil, each with a small fast boat tied behind. In a strong south-east wind he sailed mid-river, raised a torch and had his men shout "We surrender!". About 20 li from the enemy base he lit the ships and the crews fled to the small boats. The wind drove the burning ships into the fleet, and the fire spread to the camps on the shore. Huang Gai fell in the river, hit by a stray arrow, and Han Dang recognised his voice and saved him.
  - [history] Cao Cao burned some of his own remaining ships and retreated north through the Huarong road, a marsh where rain and mud killed many; sick soldiers carried grass to fill the road.
  - [novel] Huang Gai and Zhou Yu stage the Bitter Ruse 苦肉計: Huang Gai insults Zhou Yu in council and takes a flogging; the false letter gains credit. Pang Tong tricks Cao Cao into chaining his ships. Zhuge Liang builds the Seven Stars Altar on the Southern Hills and raises the south-east wind on the 20th day of the 11th moon; Zhou Yu fears him and sends Ding Feng and Xu Sheng to kill him; Zhao Yun's arrow cuts the sail rope and Zhuge Liang escapes by boat.
  - [novel] Twenty fire ships, studded with nails, loaded with reeds, fish oil, sulphur and saltpetre, covered in black oiled cloth, with a dragon-tooth flag in each prow and a fighting boat tied at the stern. Cai He (Cao's false deserter) is beheaded as a sacrifice to the black flag. Gan Ning goes to the Black Forest to burn Cao's grain depot. Zhang Liao puts Cao Cao into a small boat; Zhang Liao's arrow hits Huang Gai in the shoulder and he rolls into the water.
  - [novel, from memory, chapter not opened] Cao Cao executes the naval officers Cai Mao and Zhang Yun earlier, after a forged letter.
  - **Game changes:** (1) The altar raid is [invented]: the wind is a [novel] ritual, but a game needs a goal on the south bank, so Wei raiders try to break it. (2) The flogging is a short scene in the council tent, not a mechanic. (3) Cai He is the spy at the pier (novel flag sacrifice, moved from the camp to a fight). (4) Wei crews cut the chains to save decks: [invented], inspired by Cao Cao burning his own ships to retreat [history]. (5) Cai Mao and Zhang Yun stay alive as fleet captains because the roster contract needs them. (6) Xu Chu, Xu Huang and Zhang Liao serve Cao Cao [history], but their place on the burning fleet is drama [invented]. (7) The plague is shown by lower morale and coughing soldiers.

- **Map:**
  - theme river_night; size [240, 200] (x -120..120, z -100..100); seed 20811; time "night"; sky "night_clear_winter" (stars, low moon).
  - sun (the moon) {elev 30, azim 130, color "#86a0d8", energy 0.35}; fog {density 0.0055, color "#0c1322"}; weather "fog" at the start, "embers" from the launch; music `bgm_red_cliffs`; ambience `amb_red_cliffs` (lapping water, creaking rigging, far drums, a cold wind, later fire roar).
  - **Ground layers:** south bank "river_gravel" and "wet_sand" (6 m shore band), "trampled_mud" around the camp; north bank "mud" and "reed_mat"; decks "deck_planks" (swap to "deck_planks_burnt" when burning); links "plank_narrow".
  - **Terrain (outside the walkable area):** Red Cliff rock faces south: [-70,130] r45 h60, [10,138] r50 h70, [85,128] r40 h55 (red-brown, lit orange by the fire). Wulin marsh hills north: [-60,-130] r50 h14, [70,-132] r55 h16. Far low banks: [-175,-20] r45 h12 and [175,-20] r45 h12.
  - **Water:** one river polygon [[-120,-82],[120,-82],[120,54],[-120,54]], flow [1,0.25], speed 0.5. Everything in it that is not a deck, link or plank is impassable water. A deck is a flat walkable rectangle; see the tables below. Fire ships come from the east edge along z 36-48 (view only).
  - **Walls:** camp_wall [24,54]->[24,72] and [24,84]->[24,100], with the closed gate `camp_gate` [24,72]->[24,84] (12 m wide, opens in e_wind). Wulin back palisade [-120,-98]->[-14,-98] and [14,-98]->[120,-98] (28 m gap at x -14..14 for Cao Cao's boat). Mast obstacles (circles r1.2) on each deck at the offsets (-18,-8), (18,-8), (-18,8), (18,8) from the deck centre.
  - **Props:** Wu camp: 16 tents, 36 torches, 8 war drums, 12 weapon racks, 20 crates, 12 blue-green banners, the Seven Stars Altar (3 tiers, 28 + 64 small flags), 1 tutorial `oil_barrel` at [-30,70]. Pier: 6 mooring posts and 5 moored fire ships (hulls of reeds and black cloth, z 36-48, x 60-110). Each deck: 3-5 lashed warship hulls, 2-3 masts with furled sails and black Wei banners, 6 `oil_barrel`, rope coils, crates; C2 has 40 grain sacks; B2 has a dragon banner and a war drum; 8 heavy iron chains drawn between decks (catenary). Wulin camp: 10 tents, 6 grain stacks, 12 torches, 2 watch towers. About 400 props in all.
  - **Landmarks:** Seven Stars Altar [-92,78] r10 (Act 1 defence); Council Tent [-40,84] r8 (intro scene); Camp Gate [24,78] r8 (12 m choke); Fire-Ship Pier [84,60] r12 (Act 2); Vanguard Raft C1 ram point [80,22] r12 (first landing); winches East [40,17], Centre [0,-7], West [-40,-31], North [0,-53], each r5 (on the chain, 6 m wide choke fights); Marine Raft A2 [-80,-31] r18 (Cai Mao); Grain Barges C2 [80,-31] r18 (Gan Ning's raid, Xu Huang); Dragon-Head Flagship B2 [0,-31] r20 (Cao Cao); North Pier B3 [0,-70] r14 (flight route); Wulin Camp [0,-92] r16.

  **Decks (walkable rectangles [x0,z0,x1,z1]):**

  | id | name | rect | centre | role | start enemy soldiers | sink_after (s) |
  |---|---|---|---|---|---|---|
  | C1 | Vanguard Raft | [50,0,110,34] | [80,17] | ram point, first fight | 36 | 100 |
  | B1 | South-Centre Raft | [-30,0,30,34] | [0,17] | Xu Chu | 46 | 120 |
  | A1 | West Squadron | [-110,0,-50,34] | [-80,17] | archers | 26 | 120 |
  | C2 | Grain Barges | [50,-48,110,-14] | [80,-31] | Xu Huang, grain | 30 | 120 |
  | B2 | Dragon-Head Flagship | [-30,-48,30,-14] | [0,-31] | Cao Cao, Zhang Liao | 50 | 300 |
  | A2 | Marine Raft | [-110,-48,-50,-14] | [-80,-31] | Cai Mao | 40 | 120 |
  | B3 | North Pier Raft | [-24,-82,24,-58] | [0,-70] | flight route to Wulin | 12 | 300 |

  **Links (chains, 6 m wide, walkable) and plank gates:**

  | id | joins | rect | winch base | cut_after (s) |
  |---|---|---|---|---|
  | L1 | A1-B1 | [-50,14,-30,20] | none | none |
  | L2 | B1-C1 | [30,14,50,20] | w_e at [40,17] | 60 |
  | L3 | A2-B2 | [-50,-34,-30,-28] | w_w at [-40,-31] | 55 |
  | L4 | B2-C2 | [30,-34,50,-28] | none | none |
  | L5 | A1-A2 | [-83,-14,-77,0] | none | none |
  | L6 | B1-B2 | [-3,-14,3,0] | w_c at [0,-7] | 55 |
  | L7 | C1-C2 | [77,-14,83,0] | none | none |
  | L8 | B2-B3 | [-3,-58,3,-48] | w_n at [0,-53] | 45 |
  | plank_c1 | south bank to C1 | [77,34,83,54] | closed gate, opens in e_launch | |
  | plank_b1 | south bank to B1 | [-3,34,3,54] | closed gate, opens in e_zhou_yu | |
  | plank_a1 | south bank to A1 | [-83,34,-77,54] | closed gate, opens in e_zhou_yu | |

  B3 touches the north bank at z -82; no link is needed there.

- **ASCII sketch** (4 m per column, 6.67 m per row; ticks every 20 m):

```
    -120 -100  -80  -60  -40  -20   0   20   40   60   80   100  120
     ++----+----+----+----+----+----+----+----+----+----+----+----++
-100 |,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,b,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,| N hills
     |,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,| (Wulin)
     |,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,|
 -80 |~~~~~~~~~~~~~~~~~~~~~~~~=============~~~~~~~~~~~~~~~~~~~~~~~~|
     |~~~~~~~~~~~~~~~~~~~~~~~~=============~~~~~~~~~~~~~~~~~~~~~~~~|
     |~~~~~~~~~~~~~~~~~~~~~~~~=============~~~~~~~~~~~~~~~~~~~~~~~~|
 -60 |~~~~~~~~~~~~~~~~~~~~~~~~=============~~~~~~~~~~~~~~~~~~~~~~~~|
     |~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~W~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~|
     |~~=================~~~=================~~~=================~~|
 -40 |~~=================~~~======C=====L====~~~=================~~|
     |~~========M========+W+=================+++========H========~~|
     |~~=================~~~=================~~~=================~~|
 -20 |~~=================~~~=================~~~=================~~|
     |~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~|
     |~~~~~~~~~~+~~~~~~~~~~~~~~~~~~~W~~~~~~~~~~~~~~~~~~~+~~~~~~~~~~|
   0 |~~=================~~~=================~~~=================~~|
     |~~=================~~~=================~~~=================~~|
     |~~=================~~~=================~~~=================~~|
  20 |~~=================+++======X==========+W+=================~~|
     |~~=================~~~=================~~~=================~~|
     |~~=================~~~=================~~~====*===*===*====~~|
  40 |~~~~~~~~~~:~~~~~~~~~~~~~~~~~~~:~y~~~~~~~~~~~~~~~~~:~~~~~~~~~~|
     |~~~~~~~~~~:~~~~~~~~~~~~~~~~~~~:~~~~~~~~~~~~~~~~~~~:~~~~~~<<<~|
     |~~~~~~~~~~:~~~~~~~~~~~~~~~~~~~:~~~~~~~~~~~~~~~~~~~:~~~~~~~~~~|
  60 |.....r................r.............|..............P.g.......|
     |....................................|...................E....|
     |..................S.................G........................|
  80 |.......A............................G........................|
     |....................T...............|........................|
     |....................................|........................| ^ Red
 100 |....................................|........................| Cliff
     ++----+----+----+----+----+----+----+----+----+----+----+----++
```
  Legend: `~` water (impassable); `.` south bank; `,` north bank; `=` deck; `+` chain link; `W` winch (w_e east, w_c centre, w_w west, w_n north); `:` plank gate (closed at start); `|` camp wall; `G` camp gate; `*` ram points of the fire ships (C1 south edge); `<<<` fire ships arrive from here; `S` player start; `T` council tent; `A` Seven Stars Altar (Zhuge Liang on top); `r` Wei raid landings (Zhang Yun); `P` fire-ship pier; `E` Cai He the spy; `g` Gan Ning's arrival; `y` Zhou Yu's arrival (plank_b1); `X` Xu Chu; `M` Cai Mao; `H` Xu Huang; `C` Cao Cao; `L` Zhang Liao; `b` Cao Cao's flight boat. Wind blows from the south-east toward the north-west (up and left on the sketch). Red Cliff hills lie south of the map and the Wulin hills north of it.

- **Start:** pos [-46,74], yaw 180. **Soldiers:** enemy 240 at the start (on decks, see the deck table) plus 116 raiders in Act 1, 26 saboteurs in Act 2 and 60 reinforcements in Act 3 (442 in all); ally 56 at the start (24 at the altar, 20 in camp, 12 at the pier) plus 20 pirates (Gan Ning) and 36 marines (Zhou Yu); mix {spear 0.40, sword 0.25, archer 0.30, captain 0.05}. Wei river troops carry many bows. About 20% of Wei soldiers on decks are "sick" (cough, 15% slower, 34 HP instead of 40) [history: epidemic].

- **Bases:**

  | id | name | pos | radius | owner | captain |
  |---|---|---|---|---|---|
  | wind_altar | Seven Stars Altar | [-92,78] | 10 | ally | no (Zhuge Liang stands on it) |
  | fire_pier | Fire-Ship Pier | [84,60] | 12 | ally | no |
  | w_e | East Chain Winch (L2) | [40,17] | 5 | enemy | yes (chain warden + 4 crew) |
  | w_c | Centre Chain Winch (L6) | [0,-7] | 5 | enemy | yes |
  | w_w | West Chain Winch (L3) | [-40,-31] | 5 | enemy | yes |
  | w_n | North Chain Winch (L8) | [0,-53] | 5 | enemy | yes |

- **Officers:**

  | id | hero id or generic | team | pos | level | ai | boss | arrive |
  |---|---|---|---|---|---|---|---|
  | zhuge_liang_1 | hero zhuge_liang | ally | [-92,80] | 1.4 | guardian | no | start |
  | zhang_yun_1 | generic {name Zhang Yun, look Jing admiral in green lamellar with a jade sash, weapon boarding axe} | enemy | [-30,56] | 1.2 | charger | no | event e_raid2 |
  | cai_he_1 | generic {name Cai He, look plain brown robe, shaved temples, weapon hidden dagger} | enemy | [104,66] | 1.0 | coward | no | event e_wind |
  | cai_mao_1 | generic {name Cai Mao, look Jing fleet admiral in bronze armour with a red plume, weapon curved sabre} | enemy | [-80,-31] | 1.3 | tactician | no | start |
  | xu_chu_1 | hero xu_chu | enemy | [-8,17] | 1.6 | guardian | no | start |
  | xu_huang_1 | hero xu_huang | enemy | [80,-31] | 1.5 | duelist | no | start |
  | zhang_liao_1 | hero zhang_liao | enemy | [14,-40] | 1.6 | charger | no | start |
  | cao_cao_1 | hero cao_cao | enemy | [-6,-40] | 1.8 | tactician | yes | start |
  | gan_ning_1 | hero gan_ning | ally | [92,60] | 1.5 | charger | no | event e_launch |
  | zhou_yu_1 | hero zhou_yu | ally | [0,38] | 1.6 | tactician | no | event e_zhou_yu |

  Officer lines {taunt, low, defeat}:
  - zhuge_liang_1: taunt "Keep close to the altar, General. The flags must not fall." low "My hands shake... a few more breaths of wind, no more!" defeat "The wind... slips away from me..."
  - zhang_yun_1: taunt "A sorcerer's altar! Pull it down before the wind obeys him!" low "Back to the boats! This beach is cursed!" defeat "The river was my home... not this sand..."
  - cai_he_1: taunt "Wu's fire ships? Our lord will hear of this tonight!" low "Wait! I can still be useful to you! Spare me!" defeat "So the black flag drinks my blood..."
  - cai_mao_1: taunt "I built this fleet. No Wu rat will burn it!" low "Cut the chains! Let the lost ships go!" defeat "I trained them for lakes, not for fire..."
  - xu_chu_1: taunt "Come, old man. I have thrown bigger oxen than you." low "Ha! You hit me! Now I am angry!" defeat "The tiger falls... on wet planks. What a shame."
  - xu_huang_1: taunt "Not one sack of grain burns while I stand here!" low "Water! Where is the water?" defeat "My orders were to hold... I could not."
  - zhang_liao_1: taunt "I will take the head of the man who burns my lord's fleet." low "My lord, go! I will hold the bridge!" defeat "Enough... I fell for my lord. Tell him to run."
  - cao_cao_1: taunt "So the traitor is a fire-lighter. You will hang from my mast." low "My ships burn... but I live to fight again." defeat "The river wins tonight, not Wu. I will return."
  - gan_ning_1: taunt "Hear the bells? That is the sound of Wei running!" low "Hah! A scratch! Pirates bleed twice!" defeat "Tell the Brocade Sails I went down laughing."
  - zhou_yu_1: taunt "Every plank here will burn. Show them what Wu fire can do." low "Do not let them reach the winches. I can still stand." defeat "I wanted to see the south... united..."

- **Objectives:**

  | id | text | type | target | count | time | main | after |
  |---|---|---|---|---|---|---|---|
  | o1 | Guard the Seven Stars Altar until the wind turns | defend_base | wind_altar | 0 | 150 | true | [] |
  | o2 | Catch Cao's spy Cai He at the fire-ship pier | defeat | cai_he_1 | 1 | 0 | true | [o1] |
  | o3 | Take the four chain winches before the Wei crews cut the chains | capture | w_e,w_c,w_w,w_n | 4 | 0 | true | [o2] |
  | o4 | Burn the fleet: five of the seven decks aflame | burn | decks | 5 | 0 | true | [o2] |
  | o5 | Defeat Admiral Cai Mao | defeat | cai_mao_1 | 1 | 0 | false | [o2] |
  | o6 | Break Cao Cao on the Dragon-Head flagship | defeat | cao_cao_1 | 1 | 0 | true | [o3, o4] |
  | o7 | Sink the crews: 250 KOs | kos | | 250 | 0 | false | [o2] |

- **Lose conditions:** player_dead; base_lost wind_altar; ally_dead zhuge_liang_1 (only until he leaves after e_wind); ally_dead zhou_yu_1 (only after he arrives); timer 1380 s (the wind drops at dawn [novel: Zhou Yu asks for one night of wind]). The timer starts in e_start and shows on the HUD as "Dawn".

- **Events:**

  | id | when | once | do |
  |---|---|---|---|
  | e_start | {start} | true | camera focus Council Tent 6 s; music {bgm_red_cliffs, 0.25}; timer {id dawn, time 1380, lose true}; say lines 1-8 (delays 0, 3, 6, 9, 12, 15, 18, 22); weather {type fog, intensity 0.5, wind {dir [0.5,0.6], speed 0.3}} |
  | e_raid1 | {time 20} | true | spawn_wave {enemy, 24, mix sword/spear, at [-100,56], spread 14, ai target:wind_altar}; say line 9; music intensity 0.45 |
  | e_raid2 | {time 55} | true | spawn_wave {enemy, 28, at [-30,56], spread 16, ai target:wind_altar}; spawn_officer zhang_yun_1; say line 10 |
  | e_raid3 | {time 95} | true | spawn_wave {enemy, 30 (archer 0.7), at [-60,56], spread 30, ai hold}; fire_attack {at [-80,66], radius 3.5, duration 8, dps 4, network false} and the same at [-96,70]; say line 11; delay 35: spawn_wave {enemy, 34 with 2 captains, at [-100,56], ai target:wind_altar}; say line 12 |
  | e_wind | {objective o1} | true | say lines 13-15; weather {wind {dir [-0.6,-0.8], speed 1.0}, ramp 8}; open_gate camp_gate; retreat {zhuge_liang_1, to [-112,52]} delay 10; objective_add o2; spawn_officer cai_he_1; spawn_wave {enemy, 26, at [96,62], spread 12, ai target:fire_pier}; say line 16; music intensity 0.55 |
  | e_launch | {officer_dead cai_he_1} | true | say lines 17-20; camera pan fire_pier -> C1 6 s; weather {type embers, intensity 0.3}; delay 8: fire_attack {deck C1, at [64,28], radius 8, network true} and the same at [80,28] and [96,28]; delay 12: open_gate plank_c1; spawn_officer gan_ning_1; spawn_wave {ally, 20 (sword), at [88,58], ai charge}; objective_add o3, o4, o5, o6, o7; music {bgm_red_cliffs, 0.8}; morale {enemy, -10} |
  | e_chain_alarm | {enter at [70,17], radius 30} | true | say line 21; music intensity 0.85 |
  | e_zhou_yu | {base_captured w_e} | true | open_gate plank_b1; open_gate plank_a1; spawn_officer zhou_yu_1; spawn_wave {ally, 36 (spear/sword), at [0,36], ai charge}; say lines 22-23 |
  | e_grain | {base_captured w_c} | true | say lines 24-25; fire_attack {deck C2, at [80,-31], radius 14, network true}; morale {enemy, -10} |
  | e_cai_mao_dead | {officer_dead cai_mao_1} | true | morale {enemy, -20}; retreat {soldiers, enemy, near [-80,-31], radius 25} (a rout: the A2 soldiers within 25 m drop their weapons and vanish after 3 s); say lines 26-27 |
  | e_burn5 | {objective o4} | true | morale {enemy, -30}; spawn_wave {enemy, 30 (spear/sword) from the north bank, at [0,-90], ai target:cao_cao_1}; say lines 28-29; music intensity 0.95 |
  | e_cao_flee | {hp_below cao_cao_1, 0.35} | true | say lines 30-31; retreat {cao_cao_1, to [0,-98]}; delay 3: fire_attack {at [-60,-92], radius 10, network false} and {at [60,-92], radius 10}; weather {type embers, intensity 1.0}; music intensity 1.0 |
  | e_end | {objective o6} | true | camera pan over the burning fleet 8 s; say lines 32-33; weather {type embers, intensity 1.0}; music intensity 0.3 |

  Dialogue (each line is one `say`; numbers are used in the table above):
  1. Zhou Yu: "Cao's ships are chained bow to stern. One spark, and the river becomes a furnace."
  2. Huang Gai: "Then let an old man carry the spark. A clean surrender would fool nobody."
  3. Huang Gai: "Your plans are a boy's games, Zhou Yu! Wu will fall under such a commander!"
  4. Zhou Yu: "Insolent! Thirty strokes. Drag him out, and let every tent see it."
  5. Gan Ning: "Commander, he is sixty and served your lord's father. Spare him!"
  6. Zhou Yu: "Then the rod, not the axe. Strike!"
  7. Huang Gai: "Good. The spies at the tent flap saw it all. The Bitter Ruse 苦肉計 is cast."
  8. Zhuge Liang: "Everything is ready but the east wind. 萬事俱備，只欠東風. Guard my altar."
  9. Wu Scout: "Boats on the west shore! Wei marines are landing!"
  10. Zhang Yun: "That altar is a sorcerer's trick. Pull it down!"
  11. Wu Scout: "Fire arrows! Keep clear of the burning patches, General!"
  12. Zhuge Liang: "The flags tremble. Not yet... hold a little longer."
  13. Zhuge Liang: "Do you feel it? The flags turn north-west. The wind is yours, General."
  14. Zhou Yu: "The wind is true. Open the camp gate! Fire ships to the pier!"
  15. Zhuge Liang: "My work here is done. I leave before the commander changes his mind."
  16. Cai He: "Our lord must know the fire ships are ready. Light the beacon!"
  17. Zhou Yu: "That spy's blood will bless the black flag. Raise the sails!"
  18. Huang Gai: "Raise the sails! All hands, shout it loud: we surrender! 黃蓋來降!"
  19. Gan Ning: "Bells on, brothers! The Brocade Sails board first!"
  20. Huang Gai: "Torches to the oil! Over the side into the boats! Then hit them hard!"
  21. Cai Mao: "That is no grain fleet! Cut the chains! Save what you can!"
  22. Zhou Yu: "The first winch is ours. Marines, board! Leave no ship afloat."
  23. Huang Gai: "Hold the winches, lads! If they cut a chain, the fire dies at that gap."
  24. Gan Ning: "The grain barges are mine! Look, Cao's rice makes a fine bonfire!"
  25. Xu Huang: "Hold the barges! Bring water... no, it is too late. Fall back!"
  26. Wei Captain: "The admiral is down! Every man for himself!"
  27. Wei Soldier: "Plague and fire! I cannot even lift my spear!"
  28. Cao Cao: "Half my ships burn and half my men are sick. I trusted my numbers too much. 吾自誤也."
  29. Zhang Liao: "My lord, a small boat waits at the north pier. Hurry!"
  30. Cao Cao: "Remember this fire, Huang Gai. Wei will come back with better ships."
  31. Zhang Liao: "I will hold the bridge. Go, my lord!"
  32. Huang Gai: "Look at the river. Tonight the old man's ruse was worth every stroke."
  33. Zhou Yu: "A hundred li of fire. Let the wind drop whenever it wishes now."

  Line 8 and line 28 contain the iconic Chinese lines 萬事俱備，只欠東風 [novel, chapter 49] and 吾自誤也 [invented]; lines 7 and 18 give 苦肉計 [novel] and 黃蓋來降 [invented].

- **Unique gameplay idea: THE CHAINED FLEET.** The fleet is a network of walkable decks (7 rafts of lashed ships) joined by 6 m wide chain walkways. Water between them is impassable. The player moves over decks and links; the Wu fire ships, then Wu marines, break in through plank gates at the south edge. Fire spreads along the chains with the wind, and Wei crews try to cut the chains to save the far decks. State and numbers (all are tuning knobs for QA):
  - **Deck state:** intact, burning, burnt. A burning deck has a fire density d from 0 to 1 that rises over 60 s from the ignition point(s). Fire patches cover a share of the deck equal to d (patches are 3-5 m wide; lanes stay free until d is about 0.7). Fire deals 8 HP/s to soldiers and 2 HP/s to the player and officers; fire-element heroes (Huang Gai) take half; boss officers take no fire damage. A deck sinks `sink_after` seconds after ignition (table above): 10 s before that the HUD shows "DECK FAILING" and the planks creak; when it sinks, anyone still on it takes 25 damage (never lethal for the player and officers) and is moved to the nearest intact deck or link; soldiers drown.
  - **Spread:** when a deck has d >= 0.5, each link to a neighbour heats. The link is crossed after 50 s if it points downwind (dot(wind dir, link dir) >= 0.5), 75 s if crosswind (|dot| < 0.5) and 110 s if upwind (dot <= -0.5). Before e_wind the wind is calm, so all crossings take 110 s. With the wind dir [-0.6,-0.8] every link points down the line of the fire: C1 ignites first, B1 and C2 at about +80 s, A1 and B2 at +160 s, A2 and B3 at +240 s.
  - **Winch cut:** each link with a winch has `cut_after`. The countdown starts when a deck at either end ignites, if the winch base is still enemy-owned. At zero the chain is cut: the link becomes impassable, fire cannot cross it, units on the link are moved to the nearer deck. Capturing the winch (kill the warden, hold the base) before zero locks the link for good. The HUD shows a chain icon on each winch link: grey = no fire near, red with a countdown = being cut, gold = locked, broken = cut. The cut times are 15-25 s shorter than the fire crossing time, so the player has a real window. Without any locked winch only C1, C2 and B2 can burn (3 decks); locking w_e opens B1 and A1, so o4 (5 decks) needs at least w_e.
  - **Fire sources:** (a) the 3 fire-ship ram points at C1 (e_launch). (b) Every `oil_barrel` prop: breaking it starts a small fire (radius 5, as `fire_attack` with `network true` on its deck). (c) A fire-element hero's musou finisher ignites the deck at the hit point once per 20 s. (b) and (c) let the player re-seed a deck that a cut has saved. Non-network `fire_attack` (Act 1 fire arrows) is a ground patch only, 8 s, 4 dps.
  - **Wind:** `weather` with a `wind` field drives `World.wind()`. It also turns the embers, the banners and the HUD wind arrow. At e_wind the arrow swings from NW (calm) to SE (strong).
  - **HUD:** minimap with the 7 decks coloured grey (intact), orange (burning, brightness = d) and black (burnt); chain icons as above; a burn counter "BURN 3/5"; the dawn timer; the wind arrow.
  - **AI:** Wei soldiers on a deck with d > 0.3 panic: 70% flee along links to the nearest deck that is not burning, 30% stay and fight. Allies avoid fire patches. Chain wardens and winch crews stay at the winch. Wei officers ignore fire until 60% HP, then move to the nearest intact deck. Archers on A1 and C2 shoot at anyone on the links (choke danger).
  - **Engine request: `map.decks` and `map.links`:** a list of deck rectangles (id, rect, sink_after) and link rectangles (id, a, b, rect, winch base id, cut_after) plus plank gates (rect, gate id). NavMap treats everything else inside the water polygon as impassable. `open_gate` works on plank gates.
  - **Engine request: `fire_attack` with `network true`:** `deck` and `at` params; fire state per deck as above; the wind-weighted spread, the winch cut, the sink, the hazard damage, the fire-element and boss rules, `oil_barrel` prop ignition, and the minimap/chain HUD.
  - **Engine request: objective type `burn`:** {target "decks", count N}; counts decks that are burning or burnt; HUD "BURN n/N".
  - **Engine request: `delay` on do-actions** (shared with campaign 6).

- **Win / lose / ending:**
  - Win: o1, o2, o3, o4 and o6 complete. Cao Cao's retreat at 35% HP counts as the defeat (see conventions). o5 and o7 are optional.
  - Lose: see the list above.
  - **intro:** (1) "Winter, 208. Cao Cao has swallowed Jing Province and sails down the Yangtze with a fleet of captured ships and a host that he says counts eight hundred thousand." (2) "Many of his northerners are sick and seasick. They cannot stand on a rolling deck, so the ships are lashed together, bow to stern, into one floating plain." (3) "The old general Huang Gai sees the weakness. He and Zhou Yu will stage a quarrel, a flogging and a false surrender. Tonight the wind must turn." (4) "You are Huang Gai. Guard the wind, light the ships, and break the chain."
  - **outro_win:** (1) "The ships were lashed to keep the northerners steady, and the fire made them a bridge for flame. By dawn the river ran red from bank to bank, and the camps on the north shore burned too." (2) "Cao Cao reached the shore in a small boat. Sick, wet and beaten, he led what was left of his army north through the marshes of Huarong, filling the mud with grass and with the dead." (3) "The south was safe for a generation. Huang Gai, hit by an arrow and pulled from the river by a friend who knew his voice, lived to see the water clear."
  - **outro_lose:** (1) "The wind dropped, or the chains were cut. The fleet that should have burned drifted away, and the sick men on the decks found their courage again." (2) "In the grey light Cao Cao's marines crossed the river. Wu had no second plan." (3) "The cautious ministers who had begged for surrender were right, for one night."
  - rewards {gold 1500, xp 1000, unlock_heroes [zhou_yu, gan_ning, xiao_qiao], unlock_campaigns [tong_gate]}; par {time 1020, kos 380}.

- **Difficulty notes:** More than Changban (campaign 4): 240 enemy soldiers on a deck network, 6 named Wei officers (4 are heroes), 3 allied heroes to protect, and a new world rule (fire). Act 1 teaches fire safely: Wei fire arrows leave 8 s patches near the altar, and the tutorial `oil_barrel` at [-30,70] shows how a barrel burns. The first winch (w_e) is 40 m from the landing plank and its crew is small (captain + 4), so the player learns the chain icon before the countdown hurts. The fire front moves at about the pace of the fight, so the player is pushed forward but not trapped. Cao Cao on a burning flagship is the first boss that uses the environment against the player.

- **Music:** cold mist first: low sustained strings, a lone guqin, soft taiko heartbeat (0.25). Raids: war drums and bowed bass (0.45). The wind turns: a quiet held chord, then a rising pipa line (0.55). The launch: full taiko, erhu and brass swell (0.8). The fleet burns: driving taiko, shouts, fire texture (0.85, 0.95 at e_burn5). Cao Cao's flight: peak (1.0). The ending: a single sustained guzheng and low strings that fade with the embers (0.3).

---

## 6. Tong Gate 潼關 [tong_gate]

- **Meta:** 211 CE (Jian'an 16), late autumn. The south bank of the Wei River near Tong Pass (Weinan, Shaanxi), close to where the Wei joins the Yellow River. Time: overcast noon, grey, the first snow. Difficulty 6. Protagonist kingdom: wei. Playable kingdoms: wei. default_heroes: ["xu_chu"]. If the player picks another Wei hero, that hero plays the Xu Chu scenes (the duel, the saddle, the boat) and no Xu Chu NPC is spawned. Unlock: ma_chao, sima_yi, zhen_ji. Next campaign: hefei. Music mood: bleak and cold, hooves and wind, then a duel, then a hard run for the boat. Track `bgm_tong_gate`, ambience `amb_tong_gate`. Play time: 15 minutes.

- **History in short:**
  - [history] In 211 a coalition of Guanzhong warlords under Ma Chao and Han Sui (with Yang Qiu, Li Kan, Cheng Yi and others; Han Chinese, Qiang and Hu troops) faced Cao Cao at Tong Pass. Cao Ren held the pass, and Cao Cao arrived in late summer or early autumn.
  - [history] Cao Cao sent Xu Huang and Zhu Ling across the river by night at Puban Ford with about 4,000 men to threaten the flank, while the coalition watched the pass. Then he used decoys, boats and pontoon bridges to cross the Wei and camp on the south bank. He moved south behind a lane walled with carts and stakes.
  - [history] The south bank was sand, and Ma Chao's cavalry rode off the builders. Lou Gui's idea, recorded in the Cao Man Zhuan, was to pile sand and pour water on it so that it froze overnight into walls. Pei Songzhi doubted this, because late autumn may not have been cold enough.
  - [history] Xu Chu's Sanguozhi biography: Cao Cao crossed with only Xu Chu and about 100 "Tiger Warriors" in the rear. About 10,000 of Ma Chao's cavalry arrived and shot at the boat. Xu Chu held a saddle up to shield Cao Cao, cut down men climbing aboard, and after the boatman was killed, poled the boat himself. Colonel Ding Fei let loose cattle and horses, and the riders broke off to catch them. The sources I opened disagree on the river (Wei or Yellow at Puban).
  - [history] At a parley on horseback Cao Cao brought only Xu Chu; Ma Chao asked where the "Tiger Marquis" was. Cao Cao pointed to Xu Chu, and Xu Chu's glare kept Ma Chao from acting. Xu Chu was called "Tiger Fool" 虎癡. Cao Cao also said "If the young horse does not die, I will have no burial ground" 馬兒不死，吾無葬地也, when he heard Ma Chao's plan to hold the Wei north bank.
  - [history] Jia Xu's plan worked: Cao Cao met Han Sui and spoke only about old times; a letter with corrections made Ma Chao suspect Han Sui. Then Cao Cao attacked with light troops and cavalry. Cheng Yi and Li Kan died, Yang Qiu fled, and Ma Chao and Han Sui went back to Liang.
  - [novel] Ma Chao's revenge for his father Ma Teng. At the pass Cao Cao drops his red robe and cuts his beard to escape 割鬚棄袍, and Cao Hong blocks Ma Chao. Chapter 59: the hermit Lou Zibo says to build with earth and water when the cold north wind comes; the wall freezes overnight and Ma Chao suspects divine help. Xu Chu fights Ma Chao for over 100 bouts, strips his armour, snaps Ma Chao's spear, and takes arrows in the shoulder. Cao Cao loses more than half his army at the stockade.
  - **Game changes:** (1) The frozen wall is built in 30-45 seconds, not overnight [invented: compression] and it needs the first snow and a bitter north wind as the cue. (2) The duel is a fair one-on-one ring (Xu Chu bare-handed, "naked" is shown by taking off his light gear and a damage trade) [novel]. (3) The boat escape comes after the duel, on foot along a cart-walled lane [history: lane, boat; novel: order]. (4) Ding Fei's cattle trick is kept at the ferry [history]. (5) Cao Cao's red-robe escape is only a dialogue joke. (6) Han Sui is a rear commander who calls arrow volleys; the divide-and-conquer is told in the outro.

- **Map:**
  - theme snow; size [240, 200] (x -120..120, z -100..100); seed 211; time "noon_overcast"; sky "overcast_winter_grey"; sun {elev 34, azim 185, color "#c7ccd4", energy 0.8}; fog {density 0.009, color "#aab1ba"}; weather "snow" (starts at intensity 0.05; see events); music `bgm_tong_gate`; ambience `amb_tong_gate` (wind over sand, ice cracking on the river, horse snorts, far horns).
  - **Ground layers:** "ice_edge" (6 m band along the river), "frozen_sand" (shelf, z -76..-8), "snow_grass" and "frost_dirt" (steppe z > -8), "packed_earth" (camp roads and the lane). Snow cover grows with weather intensity.
  - **Terrain (outside the walkable area):** Qin Mountains south [0,160] r80 h85 (dark, snow-capped); loess plateau east (the Linzhi tableland toward Tong Pass) [150,-10] r55 h38; loess gullies west [-160,20] r50 h24; north far bank bluffs [0,-140] r60 h20 with far Wei campfires.
  - **Water:** the Wei River, polygon [[-120,-100],[120,-100],[120,-76],[-120,-76]], flows west to east, 14 ice floes as props. Impassable except the ferry pier.
  - **Walls (polylines):** the Sand Fort has four wall segments that start DOWN (absent, passable) and RISE when their build site completes: `w_w` [-45,-56]->[-45,-12], `w_s1` [-45,-12]->[-6,-12], `w_s2` [6,-12]->[45,-12], `w_e` [45,-76]->[45,-12]. The 12 m gap x -6..6 at z -12 is the sally gate (always open). `lane_gate` [-45,-76]->[-45,-56] is a closed cart wall (opens in e_duel_end). Cart and stake lane wall (always solid): [-45,-56]->[-100,-56], hooked to [-104,-48]. The Wei river bank ends of the walls touch the water, so riders cannot pass between wall and river.
  - **Props:** Wei camp inside the fort: 8 tents, Cao Cao's command tent [0,-62], 6 braziers, 24 water barrels along the river, 14 supply carts. Lane: 28 carts and 60 stakes. Han Sui's camp: 10 tents, Qiang banners. Ma Chao's camp: 12 tents, a white banner, horse picket lines. Steppe: dead grass tufts, snow patches, 6 rocks. Ferry: 1 ferry boat and 2 skiffs at the pier, a 6x12 m plank pier. Sand pour props: sand heaps and water bags at each build site (visuals when the wall rises: water poured, frost crystals shoot along the line in 2.5 s).
  - **Landmarks:** Sand Fort [0,-44] r36 (build and hold zone); Sally Gate [0,-12] r8 (12 m choke, the cavalry funnel); Command Tent [0,-62] r8 (Cao Cao); Lane Gate [-45,-66] r8; Wagon Lane [-72,-66] r12 (50 m by 20 m corridor between the carts and the river); Ferry Head [-108,-66] r14 (last stand); Charge Ground [0,40] r40 (open flat steppe, where the lines form); Han Sui's Camp [-80,60] r18; Ma Chao's Camp [75,66] r18.

- **ASCII sketch** (4 m per column, 6.67 m per row; ticks every 20 m):

```
    -120 -100  -80  -60  -40  -20   0   20   40   60   80   100  120
     ++----+----+----+----+----+----+----+----+----+----+----+----++
-100 |~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~| far N
     |~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~| bank
     |~~~B~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~|
 -80 |~~~=~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~|
     |,,,,,,,,,,,,,,,,,,,G,,,,,,,,,,,,,,,,,,,,,#,,,,,,,,,,,,,,,,,,,|
     |,,,,,,,,,,,,,,,,,,,G,,,,,,,,,,,,,,,,,,,,,#,,,,,,,,,,,,,,,,,,,|
 -60 |,,,,,D,,,,,,,,,,,,,G,,,,,,,,,,C,,,,,,,,,,#,,,,,,,,,,,,,,,,,,,|
     |,,,,,,%%%%%%%%%%%%%#,,,,,,,,,,,,,,,,,,,,,#,,,,,,,,,,,,,,,,,,,|
     |,,,,%%,,,,,,,,,,,,,#,,,,,,,,,,,,,,,,,,,,,4,,,,,,,,,,,,,,,,,,,|
 -40 |,,,,,,,,,,,,,,,,,,,#,,,,,,,,,,X,,,,,,,,,,#,,,,,,,,,,,,,,,,,,,|
     |,,,,,,,,,,,,,,,,,,,1,,,,,,,,,,,,,,,,,,,,,#,,,,,,,,,,,,,,,,,,,|
     |,,,,,,,,,,,,,,,,,,,#,,h,,,,,,,,,,,,,,,,,,#,,,,,,,,,,,,,,,,,,,|
 -20 |,,,,,,,,,,,,,,,,,,,#,,,,,,,,,,,,,,,,,,,,,#,,,,,,,,,,,,,,,,,,,|
     |,,,,,v,,,,,,,,,,,,,#####2####___####3#####,,,,,,,,,,,,,,,,,,,|
     |.............................................................|
   0 |..........................................................m..|
     |..................................v..........................|
     |.....v.......................................................|
  20 |.............................................................|
     |.......................................v.....................|
     |......v......................................................|
  40 |.............................................................|
     |......P.......................^.............v................|
     |.............................................................|
  60 |..........S..................................................|
     |.................................................M...........|
     |.............................................................|
  80 |.............................................................|
     |......r......................................................|
     |........................................r...........r........| ^ Qin
 100 |.............................................................| Mts
     ++----+----+----+----+----+----+----+----+----+----+----+----++
```
  Legend: `~` river (impassable); `=` ferry pier; `B` ferry boat; `,` frozen sand shelf; `.` snow steppe; `#` sand wall (absent at the start, raised by the build sites); `1` `2` `3` `4` build sites ws_w, ws_s1, ws_s2, ws_e; `_` sally gate (12 m, always open); `G` closed lane gate (cart wall); `%` cart and stake wall of the lane; `X` player start; `C` Cao Cao; `h` Cao Hong; `D` Ding Fei (arrives late); `M` Ma Chao's camp; `S` Han Sui's camp; `P` Ma Dai's west charge start (e_west_charge); `m` east charge start (e_site_e); `r` rider spawn points for the main charges; `v` charge lanes (arrows point toward the fort and the ferry); `^` Charge Ground centre. The Qin Mountains lie south of the map; the far north bank (bluffs) lies beyond the river.

- **Start:** pos [0,-44], yaw 0 (facing south, toward the steppe). **Soldiers:** enemy 130 at the start (60 at each camp, 10 pickets), plus the waves below (about 410 in all); ally 90: 24 engineers (workers, unarmed, 6 at each site), 30 Tiger Guards (elite spear/sword), 36 line infantry. Mix {spear 0.34, sword 0.22, archer 0.14, captain 0.05, rider 0.25}.

- **Bases:**

  | id | name | pos | radius | owner | captain |
  |---|---|---|---|---|---|
  | ws_w | West Wall Site | [-45,-34] | 10 | neutral (build site, 30 s) | no |
  | ws_s1 | South-West Wall Site | [-26,-12] | 10 | neutral (build site, 45 s) | no |
  | ws_s2 | South-East Wall Site | [26,-12] | 10 | neutral (build site, 45 s) | no |
  | ws_e | East Wall Site | [45,-44] | 10 | neutral (build site, 30 s) | no |
  | sand_fort | The Sand Fort | [0,-44] | 36 | ally | no |
  | ferry_head | Ferry Head | [-108,-66] | 12 | ally | no |

- **Officers:**

  | id | hero id or generic | team | pos | level | ai | boss | arrive |
  |---|---|---|---|---|---|---|---|
  | cao_cao_1 | hero cao_cao | ally | [0,-62] | 1.6 | guardian (walks in the escort) | no | start |
  | cao_hong_1 | generic {name Cao Hong, look steady officer in lacquered armour, weapon sabre} | ally | [-30,-27] | 1.4 | guardian | no | start |
  | ma_dai_1 | generic {name Ma Dai, look young Liang cavalry captain in brown lamellar with a short lance, weapon short lance} | enemy | [-95,47] | 1.3 | charger | no | event e_west_charge |
  | han_sui_1 | generic {name Han Sui, look grey-bearded Liang warlord in a fur collar, weapon jian and command banner} | enemy | [-70,45] | 1.3 | ranger | no | event e_wall_done |
  | ma_chao_1 | hero ma_chao | enemy | [0,40] | 1.9 | duelist | yes | event e_challenge |
  | pang_de_1 | generic {name Pang De, look scarred general in dark iron armour with a white scarf, weapon long sabre} | enemy | [0,70] | 1.5 | charger | no | event e_duel_end |
  | ding_fei_1 | generic {name Ding Fei, look rear-guard colonel in a plain cloak, weapon cattle goad and sword} | ally | [-112,-50] | 1.2 | guardian | no | event e_ferry |

  Officer lines {taunt, low, defeat}:
  - cao_cao_1: taunt "Keep the carts between us and them. Move!" low "I am hit... do not stop for me, Xu Chu!" defeat "The river... again..."
  - cao_hong_1: taunt "Not one rider passes this gate while I live!" low "Hold the line, boys! I will not yield!" defeat "Forgive me, my lord..."
  - ma_dai_1: taunt "Cut down the diggers! Cao's mud will never stand!" low "Cousin, I need more riders!" defeat "I was too slow... forgive me, cousin..."
  - han_sui_1: taunt "Archers, to the flanks! Shoot over the wall!" low "Cao smiles when he writes to me... I do not like it." defeat "I should have stayed home in Liang."
  - ma_chao_1: taunt "Which one is the Tiger? Come out, Tiger Fool! 虎癡!" low "You are strong, fat man... but I will not kneel!" defeat "Enough! The sand... was kinder than you."
  - pang_de_1: taunt "Take the boat landing! Do not let the old fox reach the river!" low "My lord, I will hold them here!" defeat "Ma Chao... run..."
  - ding_fei_1: taunt "Open the pens! Let the cattle run!" low "Quick, the herd is thin!" defeat "The cattle... will not stop for me..."

- **Objectives:**

  | id | text | type | target | count | time | main | after |
  |---|---|---|---|---|---|---|---|
  | o1 | Raise the sand wall: finish all four build sites | capture | ws_w,ws_s1,ws_s2,ws_e | 4 | 0 | true | [] |
  | o2 | Hold the Sand Fort against the cavalry | defend_base | sand_fort | 0 | 150 | true | [o1] |
  | o3 | Beat Ma Chao in the ring (he withdraws at 40% HP) | defeat | ma_chao_1 | 1 | 0 | true | [o2] |
  | o4 | Escort Cao Cao to the ferry | escort | cao_cao_1 | 0 | 0 | true | [o3] |
  | o5 | Hold the ferry head while the boat leaves | protect | cao_cao_1 | 0 | 40 | true | [o4] |
  | o6 | Defeat Pang De | defeat | pang_de_1 | 1 | 0 | false | [o3] |
  | o7 | Bowl them over: 220 KOs | kos | | 220 | 0 | false | [o1] |

  The `escort` target destination is the zone [-108,-76] r6 at the pier (HUD marker "Boat").

- **Lose conditions:** player_dead; ally_dead cao_cao_1; base_lost sand_fort (enemy soldiers in its radius outnumber allies 2 to 1 for 15 s); timer 1200 s.

- **Events:**

  | id | when | once | do |
  |---|---|---|---|
  | e_start | {start} | true | weather {type snow, intensity 0.05, wind {dir [-0.4,0.9], speed 0.6}}; music {bgm_tong_gate, 0.2}; camera pan fort -> steppe 6 s; say lines 1-5 (delays 0, 4, 8, 12, 16) |
  | e_charge1 | {time 25} | true | spawn_wave {enemy, rider, 16, at [88,92], spread 20, ai charge}; say lines 6-7; music intensity 0.4 |
  | e_west_charge | {time 80} | true | spawn_officer ma_dai_1; spawn_wave {enemy, rider, 20, at [-92,62], spread 16, ai charge}; say line 8; weather {snow, 0.25} |
  | e_site_w | {base_captured ws_w} | true | say line 9; weather {snow, 0.4, ramp 20} |
  | e_site_e | {base_captured ws_e} | true | spawn_wave {enemy, rider, 22, at [110,2], spread 14, ai charge}; say line 10 |
  | e_wall_done | {objective o1} | true | weather {snow, 0.8, ramp 15}; say lines 11-14; spawn_officer han_sui_1; spawn_wave {enemy, rider, 42 (3 lines of 14), at [60,85], spread 24, ai charge}; delay 20: spawn_wave {enemy, archer, 24, at [-60,10] and [60,10], ai hold}; music intensity 0.65 |
  | e_hold_kos | {kos 120} | true | spawn_wave {enemy, sword (axemen), 24, at [0,75], ai charge}; say line 15; music intensity 0.75 |
  | e_challenge | {objective o2} | true | spawn_officer ma_chao_1; say lines 16-19; delay 4: duel {a player, b ma_chao_1, center [0,6], radius 14, end_hp_pct 0.4, time 90, bare true}; retreat {soldiers, enemy, to [0,70]} delay 4; music intensity 0.9 |
  | e_lance | {hp_below ma_chao_1, 0.65} | true | camera shake 0.5 s; say lines 20-21 |
  | e_duel_end | {officer_dead ma_chao_1} | true | say lines 22-25; spawn_officer pang_de_1; spawn_wave {enemy, rider, 30, at [0,70], spread 20, ai charge}; open_gate lane_gate; objective_add o4; weather {snow, 1.0}; music {bgm_tong_gate, 1.0} |
  | e_lane | {enter at [-72,-66], radius 14} | true | spawn_wave {enemy, rider, 28, at [-118,-20], spread 10, ai target:ferry_head}; spawn_wave {enemy, archer, 24, at [-100,-30], ai hold}; say lines 26-27 |
  | e_ferry | {objective o4} | true | objective_add o5; spawn_officer ding_fei_1; say line 28; delay 18: say line 29; retreat {soldiers, enemy, kind rider, to [-60,60]} (the herd distracts them for 14 s); delay 30: spawn_wave {enemy, rider, 24, at [-70,30], ai charge} |
  | e_away | {objective o5} | true | camera pan to the boat 6 s; say lines 30-32; weather {snow, 1.0}; music intensity 0.3 |

  Dialogue:
  1. Cao Cao: "The sand will not hold a wall, and Ma Chao's riders know it. Xu Chu, what do you see?"
  2. Xu Chu: "Open ground and fast horses, my lord. I do not like it."
  3. Lou Zibo: "Wait for the north wind, General. Pour water on the sand; the cold will make stone."
  4. Cao Cao: "Four sites: west, east, and two on the south. Engineers, carry water!"
  5. Xu Chu: "I will guard the pourers. No horse gets near them."
  6. Scout: "Riders from the south-east! They form a line, wide as a river!"
  7. Xu Chu: "Wide lines break on walls. Stay out of the red lane, then hit their flank!"
  8. Ma Dai: "Cut down the diggers! Cao's mud will never stand against Liang horse!"
  9. Lou Zibo: "It sets! Listen to the ice sing in the sand. One more before the next charge."
  10. Qiang Captain: "From the east, brothers! Take the other wall before they pour it!"
  11. Cao Cao: "馬兒不死，吾無葬地也. Let him look at the wall and wonder who sent the frost."
  12. Ma Chao: "Sand that turns to stone by itself? Heaven helps Cao... but not for long!"
  13. Han Sui: "Archers to the flanks! Shoot over the wall! Break their nerve!"
  14. Ma Chao: "Hide behind your frozen sand, 曹賊! I will wait at your door."
  15. Han Sui: "Ma Chao, the wall is holding. Send the axemen to the gate!"
  16. Ma Chao: "Where is the Tiger? Come out, Tiger Fool, and fight me alone! 虎癡!"
  17. Cao Cao: "Go, Xu Chu. Show them why they call you the Tiger Fool."
  18. Xu Chu: "Armour only slows a man down. Hold my coat, my lord."
  19. Xu Chu: "No horse, no wall. Only you and me."
  20. Xu Chu: "Your spear is long. Let me make it shorter."
  21. Ma Chao: "Then take the pieces! I need only half to kill you!"
  22. Ma Chao: "Enough! Pang De, ride! Cao Cao must not leave this bank alive!"
  23. Pang De: "Take the boat landing! Do not let the old fox reach the river!"
  24. Cao Cao: "Robe off, beard off... 割鬚棄袍. Xu Chu, stay close to me!"
  25. Cao Hong: "The lane gate is open! Fifty paces to the ferry! Keep the carts between you and them!"
  26. Han Sui: "Arrows over the carts! Stop him before he reaches the water!"
  27. Xu Chu: "Stay behind my saddle, my lord. Let them waste their arrows!"
  28. Ding Fei: "Open the pens! Cattle and horses, let them run!"
  29. Qiang Rider: "Loose horses! Catch them before the others do!"
  30. Xu Chu: "The boatman is down. Hold on, my lord. I will pole this boat myself."
  31. Ma Chao: "He runs again. Next time no sand and no frost will save him."
  32. Cao Cao: "I lost a bank, not a war. Han Sui and Ma Chao do not trust each other. Remember."

  Chinese lines: line 11 馬兒不死，吾無葬地也 [history, a remark of Cao Cao on Ma Chao]; line 14 曹賊 "Cao thief" [novel]; line 16 虎癡 "Tiger Fool" [history, the nickname]; line 24 割鬚棄袍 "robe off, beard off" [novel].

- **Unique gameplay idea: THE SAND FORT, THEN THE BOAT.** The player builds a wall under attack, holds the only gate, wins a duel, and escorts Cao Cao along a lane to a boat. State and numbers (tuning knobs for QA):
  - **Build sites.** Four `build_site` bases (ws_w, ws_s1, ws_s2, ws_e). Each has 6 allied engineers (unarmed workers) who carry water bags from the river to the site. Progress: base time 30 s (west and east, near the river) or 45 s (south, 60 m from the river). The rate is 1.0 with 6 engineers; it scales with the live engineers (3 engineers = half speed, fewer than 3 = paused); the player standing in the radius adds +50%. The progress pauses while enemy soldiers in the radius outnumber allies. HUD: a ring on each site (blue = building, grey = paused, white = done). On completion the matching wall segment rises over 2.5 s (frost crystals race along the wall line, a crack sound) and becomes a solid obstacle for every unit. All four finished = o1.
  - **Rider charges.** The riders are the threat. A charge is a line of 8-14 riders abreast with 1.6 m spacing. The engine draws a red chevron decal on the ground along the lane 1.6 s before the line moves, and a horn sounds. The charge speed is 9.5 m/s (trot is 5 m/s). A rider on the path of the line (1.4 m wide) deals 14 damage and knocks back 5 m sideways; the player can sidestep (dodge i-frames) or break the line with a heavy move that fells the horse (the rider falls and then fights as a sword soldier with 30 HP). A line that hits a wall at speed takes 25 damage and falls (bowling pile). Riders have 55 HP. The AI `charge` aims at the nearest unfinished site, then at the sally gate, then at Cao Cao.
  - **Funnel.** With the four walls up, every charge is pushed into the 12 m sally gate, where lines of 14 collapse into a pile. The Xu Chu throw (grab a soldier, hurl him as a bowling ball) hits whole lines. Archers (Han Sui) shoot over the wall at the fort interior; the fort interior is 90 x 64 m so the player can step out of the line of fire.
  - **Hold.** o2 `defend_base` sand_fort for 150 s. Waves: the 42-rider triple line, Han Sui's 24 archers on the flanks (delay 20), and, after 120 KOs, the 24 axemen who rush the gate. Cao Cao and Cao Hong help at the gate.
  - **Duel.** After o2, `duel`: the ring (centre [0,6], radius 14, just outside the sally gate) is drawn on the snow. Soldiers of both sides are pushed back beyond 22 m and stop attacking; archers hold fire; allies cheer and the Qiang beat their shields. The player and Ma Chao fight alone. Xu Chu is "bare" (armour off): +25% damage dealt, +20% damage taken. HUD: two wide HP bars and the title "DUEL". At 65% HP (e_lance) Ma Chao's spear shaft snaps: reach 3.0 m -> 1.8 m, +15% speed. The duel ends when Ma Chao reaches 40% HP (he rides off wounded, `retreat`, counts as defeat) or after 90 s (draw: Ma Chao withdraws and Pang De's charge starts anyway; o3 is then counted done, but with no S rank). If the player falls to 25% HP, Cao Hong runs in and the duel ends as a draw in the same way; o3 still counts as done.
  - **Escape.** At e_duel_end the lane gate opens. Cao Cao walks the lane to the ferry head (4.8 m/s; he waits if the player is more than 12 m away; he is the `escort` target and a lose condition). Riders and archers attack along the lane and from the open end. Arrows stop at the first fighter they touch, so standing between Cao Cao and the shooters shields him; holding guard near him lifts a saddle (view only, a fx request) and blocks arrows aimed at him [history: the saddle]. At the pier o4 completes; o5 `protect` runs 40 s: the boat is poled out, Ding Fei's herd stampedes (the riders go for the horses for 14 s) and then a last 24-rider charge hits the pier (10 m wide, water on both sides: a bowling lane).
  - **HUD:** site rings, wall build count "WALL 2/4", the charge warning, the DUEL title, an escort bar, and a "BOAT 40 s" countdown at the end.
  - **AI:** Ma Dai, Pang De: `charger`. Han Sui: `ranger` (stays 40 m behind the line, calls volleys). Ma Chao: `duelist` in the ring (charges 4-8 m, spear thrust, pole-vault). Cao Cao, Cao Hong: `guardian`.
  - **Engine request: `build_site` bases and `raise_wall`:** base owner "neutral", fields `wall` (wall id), `time` (s), progress rate rules as above; walls with `start: "down"`; action `raise_wall {id}` for scripts; HUD rings.
  - **Engine request: soldier kind `rider`:** crowd model of horse and rider, HP 55, charge lines with the telegraph decal, trample damage and knock, fall on wall hit, dismount into a sword soldier on a felled horse.
  - **Engine request: do-action `duel`:** {a, b, center, radius, end_hp_pct, time, bare}: moves both fighters to the ring, pushes soldiers out, sets "bare" stats, runs the end rules and fires `officer_dead` on a retreat.
  - **Engine request: `delay` on do-actions** (same as campaign 5).

- **Win / lose / ending:**
  - Win: o1, o2, o3, o4 and o5 complete. o6 and o7 are optional.
  - Lose: see the list above.
  - **intro:** (1) "Autumn, 211. Ma Chao and Han Sui hold the plains of the Wei with the Qiang and Hu horsemen of Liang. Cao Cao has slipped across the river by night, but the south bank is sand." (2) "Sand will not stand as a wall. Every camp the engineers raise is ridden down by cold, fast riders from the south." (3) "A hermit says the first frost can help: pour water on the sand, and the north wind will turn it to stone." (4) "You are Xu Chu, the Tiger Fool. Raise the wall, hold the gate, and bring Cao Cao back to the boat."
  - **outro_win:** (1) "The boat crossed the grey river with a torn saddle across its bow and Xu Chu at the pole. The Liang riders stayed on the bank, and the wall of frozen sand shone in the snow behind them." (2) "Cao Cao did not forget how near the bank had come. He wrote a friendly letter to Han Sui, with words crossed out, and the allies of Ma Chao began to fear each other." (3) "By winter the coalition had broken. Ma Chao and Han Sui fled west, and Guanzhong belonged to Wei."
  - **outro_lose:** (1) "The sand fell like dust, and the riders poured through the gate. The Tiger could not hold the bank alone." (2) "Cao Cao's red robe lay in the snow, and the Liang horns sounded over the river." (3) "Wei would try again in spring."
  - rewards {gold 1800, xp 1200, unlock_heroes [ma_chao, sima_yi, zhen_ji], unlock_campaigns [hefei]}; par {time 840, kos 340}.

- **Difficulty notes:** More than Red Cliffs (campaign 5): enemy riders are fast and hit in lines (new unit), a boss duel with a hero at level 1.9, a timed build under attack, and an escort with a lose condition on an ally hero. The first charge (e_charge1) is small (16 riders) and from one side, with a clear red lane warning, so the player sees the rule before the big waves. The two west and east sites near the river come first (30 s) and give a quick win, which teaches the ring and the pause rule. The hold phase teaches the funnel at the sally gate before the duel. The duel is a fair one-on-one and a rest from crowds.

- **Music:** bleak and cold: wind, low frame drum, a bowed erhu with long notes, distant horns (0.2). Charges: galloping hooves as rhythm, sharp brass hits on the telegraph horn (0.4). The wall rises: a held choir-like chord with ice chimes (0.65). The hold: driving drums and low strings (0.75). The duel: almost silent, a single taiko and a slow bamboo flute, tension builds with each exchange (0.9). The escape: fast rhythm with shouting, the full ensemble (1.0). The boat leaves: the same melody slows, a lone erhu, wind (0.3).

---

---

## 7. The Eight Hundred at Hefei 合肥之戰·逍遙津 [hefei]
- **Meta:** 215 (Jian'an 20), 8th lunar month = late summer / early autumn [history: month per Sengoku 3D and zh.wikipedia]. Hefei city and Xiaoyao Ford 逍遙津, east of Hefei, Anhui (the exact modern spot of the ford is not verified). Time: dawn (the sortie is at 平旦, first light); heavy rain [invented, for mood: no source gives the weather]. Difficulty 7. Protagonist kingdom: wei. Playable kingdoms: wei, shu, wu (any unlocked hero; `zhang_liao` is always selectable). default_heroes: `["zhang_liao"]`. Unlocks: sun_quan, sun_shangxiang, cao_ren. Next campaign: dingjun. Music `bgm_hefei` (rain-soaked taiko, urgent flute, no melody until the first banner falls); ambience `amb_hefei` (steady heavy rain, thunder far off, wet banners, shouting over the rain). Play time: 13 min (phase 1 about 5, encirclement and pocket about 2.5, ford and bridge about 5).
- **History in short:**
  1. [history] In 215 Cao Cao marched on Zhang Lu (Hanzhong) and left Zhang Liao, Li Dian and Yue Jin at Hefei with about 7,000 men and a sealed order marked "open when the enemy comes". Sun Quan arrived with a claimed 100,000 (modern writers doubt the number).
  2. [history] The order said: Generals Zhang and Li sally out; Yue Jin guards the city and does not fight. Zhang Liao argued that they must hit the enemy before it gathered; Li Dian put the old quarrel aside ("public duty first").
  3. [history] That night Zhang Liao took 800 volunteers and slaughtered oxen to feed the men: 「椎牛饗將士，明日大戰」 (Sanguozhi, Zhang Liao biography).
  4. [history] At dawn he went out armoured, halberd in hand, broke the lines, killed dozens, beheaded two officers, called out his own name, rushed the camp and reached Sun Quan's banner. Sun Quan ran up a high mound and held it with a long halberd; Zhang Liao shouted at him to come down and fight; Sun Quan did not dare. Seeing how few the raiders were, Wu ringed Zhang Liao several layers deep; he broke out, then went back in for the men left behind. Fighting ran from dawn to midday and Wu "lost its nerve". Chen Wu was killed; Xu Sheng was wounded and lost his banner; Pan Zhang killed two runaways to stop a rout.
  5. [history] Wu besieged Hefei for more than ten days, plague spread, Sun Quan withdrew. His rearguard (about 1,000 guards with Ling Tong, Gan Ning, Lü Meng, Jiang Qin) was struck at Xiaoyao Ford by Zhang Liao, Li Dian and Yue Jin. The bridge had planks removed; the gap is given as "more than a zhang" (about 2.5-3 m); en.wikipedia says about 10 m. His guard Gu Li told him to grip the saddle and loosen the reins, whipped the horse, and Sun Quan jumped the gap. Ling Tong turned back with 300 men, lost them all and swam off in armour. Gan Ning shouted at the drummers for letting the music stop, then shot arrows himself. He Qi came with about 3,000 on the south bank. Later Zhang Liao learned that the purple-bearded rider had been Sun Quan, and regretted not pressing harder.
  6. [novel] Chapter 67: Li Dian waits north of the ford to break the Xiaoshi bridge; Yue Jin feigns defeat to draw in the Wu vanguard (Gan Ning, Lü Meng); explosions signal the attack; the south end of the bridge is gone; Gu Li shouts and the horse clears the gap; Zhang Liao's name afterwards stops children crying at night.
- **Game changes:**
  - The two actions are 10+ days apart in history. The game joins them with a time-skip after the dawn charge (narration, lighter rain). [game change]
  - The 800 are a counted reserve (HUD "Chargers 612/800"); only 80 fight on screen at a time. They are heavy foot soldiers (the Cao Pi decree says "800 foot"), not horse. [game change, engine budget]
  - Heavy rain is added for mood and for two small rules (Wu archers shoot 20% shorter; mud slows soldiers 8% outside the packed-earth lanes). [invented]
  - Sun Quan cannot be killed: he flees at low HP (phase 1) and leaps the bridge (phase 2). Both follow history (he escaped). His weapon is the Tiger Fork of the roster, not the halberd of the sources. [game change]
  - The leap gap is 6 m in the game, so that it reads on screen. [game change]
  - Yue Jin stays at the gate (as ordered) and Li Dian joins in phase 2. [history, compressed]
  - Chen Wu and an unnamed Wu captain stand for "the two officers beheaded". The sources do not name the second one. [game change]
  - Gan Ning is a ranged and bell-and-claw officer here (roster), with a drum-keeping line from the source. [history + roster]
  - The novel's feint by Yue Jin and the Li Dian ambush are left out.
- **Map:** theme `castle_town`, size [240, 160], seed 215, time `dawn`, sky `overcast_storm_dawn`. sun {elev 5, azim 100 (east, behind the Wu lines; degrees clockwise from north; the world artist may flip), color "#a9b9cc", energy 0.9}. fog {density 0.013, color "#7f8c99"}. weather `rain` (heavy at start and in the finale, light in the middle). music `bgm_hefei`. ambience `amb_hefei`.
  - Ground layers: `cobble_wet` (city, x < -92), `mud` (siege field, x -92..84, dark and churned), `packed_earth` (lanes: gate road z -8..8 from x -92 to -56; roads through the camp), `wet_grass` (north and south rims, east bank), `gravel` (ford shallows and bridge approaches), `reed_bank` (river banks x 84..88 and 100..104), `trampled_dark_mud` (inside the stockade).
  - Terrain features (outside the walkable area; foot may overlap the rim by up to 8 m): hill `north_rim_w` [-30,-112] r 36 h 18; hill `north_rim_e` [60,-110] r 32 h 14; hill `south_rim_w` [-60,112] r 36 h 16; hill `south_rim_e` [30,114] r 34 h 12; far lake plane (visual only, Chao Lake mist) x > 130: polygon [[124,-80],[240,-80],[240,80],[124,80]]; distant city towers behind x = -120 (visual).
  - Walls: city wall `[[-92,-80],[-92,-6]]` and `[[-92,6],[-92,80]]` with gate segment `east_gate` `[[-92,-6],[-92,6]]` (closed at start; event e01 opens it); outer palisade `[[-56,-80],[-56,-50]]`, `[[-56,-45],[-56,-14]]` (north breach z -50..-45), `barricade_main` `[[-56,-14],[-56,14]]` (closed until the palisade base is captured), `[[-56,14],[-56,45]]`, `[[-56,50],[-56,80]]` (south breach z 45..50); command stockade (hexagon, r 26, centre [24,-4]): north half `[[1.5,-8],[1.5,-17],[24,-30],[46.5,-17],[46.5,-8]]`, south half `[[1.5,0],[1.5,9],[24,22],[46.5,9],[46.5,0]]`, so two gates 8 m wide, west gate at [1.5,-4] and east gate at [46.5,-4] (both open); rear camp fences `[[52,14],[82,14]]` and `[[52,52],[82,52]]` (the camp lies between them; the open lane z -40..14 north of the camp joins the stockade east gate to the bridge and the ford); bridge rails `[[84,-3],[92,-3]]`, `[[84,3],[92,3]]`, `[[98,-3],[104,-3]]`, `[[98,3],[104,3]]`.
  - Water: river `[[88,-80],[100,-80],[100,80],[88,80]]` (blocks walking); shallow ford (walkable, speed -25%, `gravel`) `[[88,-55],[100,-55],[100,-40],[88,-40]]`; bridge deck walkable x 84..92 and 98..104 at z -3..3; the gap x 92..98 is open water (6 m, cannot be crossed by the player; Sun Quan leaps it by script); backwater inlet `[[100,56],[120,56],[120,80],[100,80]]` with 6 boats (visual).
  - Obstacles (circles): siege towers r 4 at [-38,-24], [-34,22]; rams r 2.5 at [-46,-10], [-46,10]; catapults r 3 at [-24,40], [-18,46], [-30,28]; tent blocks r 6 at [-18,-30], [-12,-40], [-8,26], [-14,56], [58,-30], [70,-10], [60,58]; wagons r 2 scattered; mound banner pole r 0.8 at [24,-4]. Keep the gate lane (z -14..14, x -92..-56) and the central lane (z -12..12, x -56..0) free.
  - Props: city: 18 tile-roofed houses (x -118..-96, z ±20..78), 4 wall towers, 24 stacked boulders and logs along the wall top and 6 fish-oil cauldrons [history: Liu Fu's defences], 10 wet torches, a small market square at [-106,0]. Siege field: 12 ladders against the wall, 30 mantlet carts, trenches (decor), 20 fallen bodies (decor), 6 crimson banners, 8 wet watchfires. Siege park: 5 catapults, 40 tents in rows, 6 wagons, 12 low watchfires. Mound: earth mound r 8 (low sandbag ring, decor only; the ground stays flat), banner pole 8 m with a large crimson banner, 4 drum stands, 14 guard tents, 8 weapon racks. Rear camp: 30 tents, 3 horse lines (24 horses), 14 supply wagons. River: 8 willows, 40 reed clumps, 6 floating planks near the gap, bridge posts. East bank: a stake line, 10 tents, a landing stage.
  - Landmarks (name, [x,z], radius, use): East Gate [-92,0] r 9 (start, Yue Jin, ally base); Outer Palisade [-56,0] r 12 (first capture); Archer Terrace [-34,-38] r 10 (north detour, vanguard captain, arrow harassment); Siege Park [-28,34] r 12 (south detour, Chen Wu, ladder crews); Sun Quan's Mound [24,-4] r 9 (reach target); Rear Pocket [-4,46] r 9 (rescue); Wu Reserve Camp [66,30] r 12 (phase 2 relief spawn); North Ford [94,-48] r 12 (hold); Broken Bridge [92,0] r 8 (finale); South Ferry [86,52] r 10 (secondary Wu landing).
  - Fighting areas: siege field x -92..-56 (36 x 160, long strip with two breaches); siege camp x -56..0 (56 x 160, open centre, siege engines as cover); stockade yard (52 m ring plus 50 m around it); ford and bridge x 50..120 (70 x 160).
- **ASCII sketch:** one cell = 4 m (x) by 5 m (z). x label = left edge of the cell, z label = top edge of the row. Cells are drawn as the data say.
```
      -120 -100 -80  -60  -40  -20  0    20   40   60   80   100  120  x(m)
  z  +----+----+----+----+----+----+----+----+----+----+----+----+
 -80 +:::::::#........#...................................~~~.....+
     |:::::::#........#...................................~~~.....|
     |:::::::#........#...................................~~~.....|
     |:::::::#........#...................................~~~.....|
 -60 +:::::::#........#...................................~~~.....+
     |:::::::#........#...................................===.....|
     |:::::::#..........................................d.=F=..h..|
     |:::::::#........#...................................===.....|
 -40 +:::::::#........#....A.....t........................~~~.....+
     |:::::::#........#.....v..t..........................~~~.....|
     |:::::::#........#........tt.......####......t.t.....~~~.....|
     |:::::::#....T...#...T..........###....###...........~~~.....|
 -20 +:::::::#........#...........t.##........##..........~~~.....+
     |:::::::#........D.............#..........#...t.t....~~~.....|
     |:::::::G..T.....D.T...........#......q...#..........~~~.....|
     |:::::::G........P.............o.....M....o.......lsHHXHH....|
   0 +::::S::G........D.............#..........#.........HHBHH....+
     |::::::yG........D.............#..........#.....g....~~~.....|
     |:::::::#..T.....D.T...........##p......###.########.~~~.....|
     |:::::::#........#................######.............~~~.....|
  20 +:::::::#....T...#....T...t.........##........t..t...~~~.....+
     |:::::::#........#...........t.......................~~~.....|
     |:::::::#........#......Rc.t...................W.....~~~.....|
     |:::::::#........#...................................~~~.....|
  40 +:::::::#........#.......T....................t..t...~~~.....+
     |:::::::#.................T...K......................~~~.....|
     |:::::::#........#..........................########Y~~~.....|
     |:::::::#........#..........t.................t......~~~~~~~~|
  60 +:::::::#........#........t..t..................t....~~~~~~~~+
     |:::::::#........#..........................t........~~~~~~~~|
     |:::::::#........#...................................~~~~~~~~|
     |:::::::#........#...................................~~~~~~~~|
 80  +----+----+----+----+----+----+----+----+----+----+----+-----+
```
  Legend: `:` city ground (cobble); `.` open mud or grass; `#` wall, palisade or fence; `G` city east gate (closed at start); `D` main barricade (closed until the palisade is captured); `o` stockade gate (open); `~` river; `=` shallow ford; `H` bridge deck; `X` broken gap (6 m of water); `t` tents; `T` siege engines; `S` start; `P` palisade base; `A` archer terrace base; `R` siege park base; `M` Sun Quan's mound and banner; `K` rear pocket; `W` Wu reserve camp; `F` north ford base; `B` bridge; `Y` south ferry. Officers: `y` Yue Jin; `c` Chen Wu; `v` Wu vanguard captain; `q` Sun Quan (phase 1); `p` Pan Zhang (arrives at the mound); `d` Li Dian (phase 2); `h` He Qi (relief); `g` Gan Ning (phase 2); `l` Ling Tong (phase 2); `s` Sun Quan (phase 2). Hills lie beyond the north and south borders; the lake lies beyond the east border.
  Route (spread over the whole map): S -> P (48 m) -> [optional A north, R south] -> M (80 m) -> K (55 m back) -> F (125 m east, then north) -> B (48 m south) -> optional Y (52 m south).
- **Start:** pos [-104, 0], yaw 90 (facing east). If the chosen hero is not `zhang_liao`, spawn an ally officer `zhang_liao_ally` (hero `zhang_liao`, level 1.8, ai `charger`, boss false) at [-102, 3]. **Soldiers:** enemy 200 at start (waves add more; never more than 300 soldiers alive in total), ally 80 chargers on the field plus a reserve of 800 (see Unique gameplay idea), plus 20 gate garrison soldiers (squad `gate_garrison`, at the east gate). Enemy mix {spear 0.44, sword 0.30, archer 0.18, captain 0.08}. Ally mix {spear 0.30, sword 0.55, captain 0.10, archer 0.05}.
- **Bases:**

| id | name | pos | radius | owner | captain |
|---|---|---|---|---|---|
| east_gate | East Gate of Hefei | [-92,0] | 9 | ally | true (Yue Jin) |
| palisade | Outer Palisade | [-56,0] | 12 | enemy | true |
| archer_terrace | Archer Terrace | [-34,-38] | 10 | enemy | true |
| siege_park | Siege Park | [-28,34] | 12 | enemy | true |
| mound | Sun Quan's Mound | [24,-4] | 9 | enemy | true |
| pocket | Rear Pocket | [-4,46] | 9 | ally (created by e10) | false |
| wu_reserve | Wu Reserve Camp | [66,30] | 12 | enemy | true |
| ford_north | North Ford | [94,-48] | 12 | ally (created by e11) | false |
| south_ferry | South Ferry | [86,52] | 10 | enemy | false |

- **Officers:**

| id | hero or generic | team | pos | level | ai | boss | arrive | lines {taunt, low, defeat} |
|---|---|---|---|---|---|---|---|---|
| yue_jin_1 | generic {Yue Jin 樂進; short, fierce, dark lamellar, heavy saber} | ally | [-96,8] | 1.8 | guardian | false | start | taunt "Come to my wall, if you like climbing." low "The gate holds. Keep it holding!" defeat "The gate... must not..." |
| chen_wu_1 | generic {Chen Wu 陳武; broad, red-lacquered lamellar, short plumed helm, long spear} | enemy | [-24,30] | 1.7 | duelist | false | start | taunt "Wei dogs! This park is mine. I hold it with my own spear!" low "Hold the line... the banner still stands." defeat "The banner... stands..." |
| wu_vanguard_captain | generic {Wu Vanguard Captain 吳軍前鋒; iron scale, crimson sash, broad saber} | enemy | [-30,-34] | 1.5 | guardian | false | start | taunt "Arrows on the lane! Nobody passes the terrace!" low "Shoot! Shoot! Do not let him by!" defeat "Wu... will hold." |
| pan_zhang_1 | generic {Pan Zhang 潘璋; heavy dark armour, black cloak, curved heavy saber} | enemy | [8,10] | 1.7 | tactician | false | event e08 | taunt "Run and I cut you down. Stand, and I cut you down faster." low "Hold the ring, or I hang you all!" defeat "Who... will ring... them now?" |
| sun_quan_1 | hero sun_quan (phase 1: stands on the mound; does not leave r 9) | enemy | [24,-4] | 2.0 | guardian | true | event e08 | taunt "Count them. There are scarcely eight hundred. Ring them in!" low "Enough. Fall back to the ford." defeat "Not today..." |
| li_dian_1 | generic {Li Dian 李典; scholar-general, grey-green armour, plain helm, long sword} | ally | [70,-34] | 1.8 | guardian | false | event e11 | taunt "State before grudge. Follow me!" low "Hold the planks!" defeat "Tell Zhang Liao... the bridge is down." |
| he_qi_1 | generic {He Qi 賀齊; navy-blue armour with gold trim, boarding axe} | enemy | [112,-48] | 1.7 | charger | false | event e11 | taunt "Three thousand behind you, Wei. Turn and look." low "Back to the boats!" defeat "The ford... is yours." |
| ling_tong_1 | generic {Ling Tong 凌統; lean, dark green armour, sword and round shield} | enemy | [78,-5] | 1.9 | guardian | false | event e12 | taunt "Three hundred of us. Come, one at a time." low "My men... my men are all down." defeat "Water... swim, Ling Tong, swim." |
| gan_ning_1 | hero gan_ning | enemy | [70,10] | 2.0 | ranger | false | event e12 | taunt "Ring the bell, beat the drum, and watch my arrows keep the time." low "My claw still bites! Hold the line!" defeat "Is he across? Then it is enough." |
| sun_quan_2 | hero sun_quan (phase 2: rearguard commander; flees along z=0 to the bridge) | enemy | [82,-2] | 2.0 | coward | true | event e12 | taunt "Gu Li! Find me the way over that gap!" low "The gap! Where is the gap?" defeat "Ride..." |

  Up to 6 officers are in view at once: phase 1 has chen_wu_1, wu_vanguard_captain, pan_zhang_1, sun_quan_1, yue_jin_1 (far); phase 2 has li_dian_1, he_qi_1, ling_tong_1, gan_ning_1, sun_quan_2. Never more than 5 live together.
- **Objectives:** time = a deadline in seconds for `capture`, `reach`, `kos`, `defeat` (0 = none); a hold time for `defend_base` and `survive`. "after" = unlocks when those are done. An expired deadline on a main objective loses the battle; on a non-main objective it only marks it failed. The `timer` lose condition is the real clock here.

| id | text | type | target | count | time | main | after |
|---|---|---|---|---|---|---|---|
| o1 | Break the outer palisade | capture | palisade | 0 | 0 | true | [] |
| o2 | Behead the Wu officers on the flanks (+25 s each) | defeat | chen_wu_1, wu_vanguard_captain | 2 | 0 | false | [o1] |
| o3 | Reach Sun Quan's banner on the mound | reach | mound | 0 | 270 | true | [o1] |
| o4 | Break the encirclement (60 KOs) | kos | any | 60 | 0 | true | [o3] |
| o5 | Bring the men left behind out of the pocket | defend_base | pocket | 0 | 45 | true | [o4] |
| o6 | Hold Xiaoyao Ford | defend_base | ford_north | 0 | 120 | true | [o5] |
| o7 | Cut off the rearguard and strike at Sun Quan on the broken bridge | defeat | sun_quan_2 | 1 | 0 | true | [o6] |

- **Lose conditions:** `player_dead`; `timer` 270 (phase 1; event e08 stops it, e11 sets 420 for phase 2); `base_lost` target `east_gate` (Wu ladder crews take the gate while the player is away; phase 1 only); `ally_dead` target `li_dian_1` (active once spawned); `reserve_empty` (Engine request 1).
- **Events** (assumed parameters on closed types: `delay` (seconds) on any `do` item; `every`/`max` on `time` events; `timer {op: add|set|stop, time}`; `retreat {target|squad, to:[x,z], leap}`; `spawn_wave {team, count, mix, at, spread|ring, goal, squad, reserve}`; `camera {pan|focus, dur, slowmo, fade}`; `fire_attack` follows the yellow_turban spec):

| id | when | once | do |
|---|---|---|---|
| e01 open | start | true | weather {rain, heavy}; music {bgm_hefei, 0.30}; camera {pan [[-104,0],[-56,0],[24,-4]], dur 5}; say x5 (delays 1, 3, 5, 7, 9); open_gate {east_gate, delay 9}; timer {set 270}; objective_add o1 |
| e02 alarm | time 12 | true | spawn_wave {team 1, 36, spear/sword, at [-64,-20] and [-64,20], goal east_gate}; say x2; music {0.45} |
| e03 ladders | time 60, every 70, max 3, unless e07 | false | spawn_wave {team 1, 30, spear/archer, at [-80,-50] and [-80,50], goal base east_gate}; say (first time only) |
| e04 first line | base_captured palisade | true | open_gate {barricade_main}; timer {add 20}; spawn_wave {team 1, 40, at [-6,-24] and [-6,24], goal player}; music {0.55}; objective_add o2; say x2 |
| e05 officer down | officer_dead {chen_wu_1 or wu_vanguard_captain} | false | timer {add 25}; morale {team 1, -10}; say |
| e06 momentum | kos 60, every 90, max 3 | false | timer {add 15}; say |
| e07 siege park | base_captured siege_park | true | morale {team 1, -15}; say (ladder waves stop: e03 `unless`) |
| e08 mound | enter mound (player, r 10) | true | timer {stop}; spawn_officer sun_quan_1; spawn_officer pan_zhang_1; spawn_wave {team 1, 90, ring r 16 around [24,-4], 3 layers, goal player}; camera {focus mound, 2.5}; music {0.80}; say x4 |
| e09 sun flees | hp_below {sun_quan_1, 55%} | true | retreat {sun_quan_1, to [66,-22]}; morale {team 1, -15}; say |
| e10 breakout | objective o4 | true | spawn_wave {team 0, 24, at [-4,46], squad left_behind}; spawn_wave {team 1, 60, ring r 14 around [-4,46], goal pocket}; objective_add o5; music {0.70}; say x3 |
| e11 time skip | objective o5 | true | camera {fade black 1.5}; weather {rain, light}; music {bgm_hefei, 0.40}; timer {set 420}; spawn_wave {team 0, 60, at [30,0], reserve +400}; spawn_officer li_dian_1; spawn_wave {team 1, 40, at [108,-48] (east bank), goal ford_north, delay 25}; spawn_officer he_qi_1 {delay 70}; spawn_wave {team 1, 40, at [108,-48], delay 90}; objective_add o6; say x6 |
| e12 bridge cut | objective o6 | true | weather {rain, heavy}; music {0.95}; spawn_officer ling_tong_1, gan_ning_1, sun_quan_2; spawn_wave {team 1, 100 "tiger guards", at [76,0], goal bridge}; camera {pan to [92,0], 3}; timer {add 60}; objective_add o7; say x4 |
| e13 leap | hp_below {sun_quan_2, 40%} | true | retreat {sun_quan_2, to [101,0], leap true}; camera {focus bridge, slowmo 0.5, dur 2}; morale {team 1, -40}; say x3 |
| e14 end | objective o7 | true | music {resolve}; camera {pull out}; say x2 (battle ends 6 s later in victory) |

  Dialogue by event (speaker: "line"; lines are original; Chinese lines are marked):
  - e01: Narrator: 「椎牛饗將士，明日大戰」 [history, Sanguozhi]. Zhang Liao: "Last night you ate an ox. This morning you earn it. Eight hundred, with me." Li Dian: "State before grudge. Lead, Wenyuan. My banner follows yours." Yue Jin: "I keep the walls and the gate. Bring yourselves back through it." Zhang Liao: "A hundred thousand, still tying their boots. Hit the head before the body wakes."
  - e02: Wu Sentry: "Enemy at the lines! Out of the city, through the rain! Sound the drums!" Wu Captain: "A few hundred, no more. Close the lane behind them!"
  - e03: Yue Jin: "Ladders on the wall! Logs and fish oil, now! They will not climb my gate!"
  - e04: Zhang Liao: "The first line is open. Keep the wedge tight. East, east, east." Li Dian: "Stay on his heels. A wedge that breaks is only a crowd."
  - e05: Zhang Liao: "One general down. Their line bends. Do not let it straighten."
  - e06: Charger: "General! The ox is in our legs and the rain in our faces. Forward!"
  - e07: Yue Jin: "The ladder crews broke and ran. The wall is quiet. Go on, Zhang Liao!"
  - e08: Zhang Liao: 「張遼在此！」 "Zhang Liao is here!" [history: 大呼自名; wording invented]. Zhang Liao: 「孫權，下來一戰！」 "Sun Quan, come down and fight!" [history: 叱權下戰; wording invented]. Sun Quan: "Hold the mound. Look at them. How few they are! Ring them in!" Pan Zhang: "Whoever runs from this ring dies on my sword. Shields up!"
  - e09: Sun Quan: "Enough. Pull back to the ford. I keep the army, not my pride."
  - e10: Zhang Liao: "We are through. But forty of ours are still in the mud behind us. Turn around." Charger Captain: "General! The rams cut them off, there, by the tents! They are surrounded!" Zhang Liao: "Nobody stays behind. Back in!"
  - e11: Zhang Liao: "Count them. All here? Then back behind the wall. Their nerve is gone." Narrator: "Ten days of rain. Fever in the Wu camp. Then the order came: break camp and go home." Yue Jin: "Their rear leaves by the Xiaoyao bridge. Sun Quan marches with the last guard." Li Dian: "Then we hold the ford and cut him from his own army. I will see to the bridge." Zhang Liao: "Bar the shallows. Nothing crosses to help him. Out of the gate, all of you!" He Qi: "Over the shallows! Our lord is alone on that bank! Go, go, go!"
  - e12: Li Dian: "The planks are up. The rearguard has nothing behind it but water." Ling Tong: "Three hundred of us. Wei comes at us one at a time, and none passes." Gan Ning: "Why is no drum beating? Beat it, and my arrows keep the time." [history: he shouted at the drummers, then shot; wording invented] Zhang Liao: "A purple beard among the guards. That is the man we came for."
  - e13: Gu Li: 「持鞍緩控！」 "Hold the saddle! Loose rein, my lord!" [history: Wu Shu; classical wording recalled] Sun Quan: "Ride, then! Ride!" Zhang Liao: "He jumped it. That horse has earned ten years of feed."
  - e14: Gan Ning: "Back to the boats! He is across. Beat the drums, and go!" Zhang Liao: "Eight hundred went out. Let nobody tell the hundred thousand how few we were."
  (36 dialogue lines in total, 4 in Chinese.)
- **Unique gameplay idea:** WEDGE AND CLOCK.
  - State: `reserve` (starts at 800), `field` allies (max 80), a visible `timer`. The result adds `reserve_left`; rank S needs 500 or more left.
  - Reserve rule: every dead ally charger lowers `reserve` by 1. While `field` < 80 and `reserve` > `field`, 8 new chargers appear every 3 s at the latest friendly point (east_gate, then palisade after o1, then mound after o3, then pocket, then ford_north after e11), out of the camera or at the gate with a 1 s dust burst. At `reserve` 0 and `field` 0: lose (`reserve_empty`). e11 gives +400.
  - Clock: 270 s at the start. Each officer in o2 gives +25 s; each 90 KOs from KO 60 give +15 s (three times at most); capture of the palisade gives +20 s. At most +115 s. HUD timer turns red under 30 s. e08 stops it when the player reaches the mound.
  - Gate pressure: ladder crews (30 each, every 70 s, three times at most) go for `east_gate`. Yue Jin's garrison (20 allies) holds two waves; the third takes the gate if the siege park still stands. Capturing `siege_park` (or killing Chen Wu) stops the ladder waves. This pulls the player south for 35 m.
  - Optional bases: `archer_terrace` stops Wu archers firing at the lane (they shoot 6 arrows per second into the lane x -50..-10, z -12..12). `south_ferry` (phase 2) stops the south landing wave.
  - Rain rule (design intent; world or ai owner may skip): Wu archers have 20% less range and a wider spread; soldiers on `mud` move 8% slower, except on `packed_earth`.
  - AI note (ai owner): ally chargers use a V wedge behind the player (slots 1.6 m apart, depth up to 14 m); they leave the wedge to fight anything within 4 m and rejoin after. Zhang Liao's combo moves 8-12 m forward; the 48 m gate lane is about 4-5 combos, which is intended.
  - HUD: "Chargers 612/800", timer, objective list with deadline, the officer bar for each named officer, ford integrity bar in phase 2 (base capture progress, 0-100%).
  - Wu AI: Chen Wu duelist; vanguard captain guardian; Pan Zhang tactician (rallies, buffs soldiers' morale in a 10 m radius); Sun Quan (phase 1) guardian, stays on the mound; Sun Quan (phase 2) coward, runs along z=0 to the bridge; Gan Ning ranger (volley at range, claw-pull and kick up close, bell on the beat); Ling Tong guardian at the bridge head; He Qi charger.
  - Engine request 1: `ally_reserve`. Campaign field `soldiers.ally_reserve` (int), HUD counter "Chargers n/max", replacement spawn rule above (`reserve_rate`: 8 per 3 s, `field_cap` 80), `spawn_wave` param `reserve` (adds to the reserve), new lose type `reserve_empty`, battle result field `reserve_left`. Fallback if not built: ally 80 only, no counter, no `reserve_empty`.
  - Engine request 2: `retreat` extended with `leap` (true, arc height 1.8 m, duration 0.9 s, from the officer position to `to`) and `counts_as_defeated: true` so that `defeat` objectives accept a retreat; optional `min_hp_pct` on an officer (damage cannot lower HP below that value until its retreat event fires, so that Sun Quan cannot die by one hit). Fallback: plain `retreat` run, and `hp_below` at 45%.
- **Win / lose / ending:** Win when o1, o3, o4, o5, o6, o7 are done (o2 is a bonus). Lose by any condition above. outro_win: ["Eight hundred men went through a hundred thousand before the Wu drums were awake. By noon the Wu army no longer believed its own numbers.", "Ten days later rain and fever drove Sun Quan home. At Xiaoyao Ford a purple-bearded rider flew over a broken bridge, and a good horse did what no general could.", "Zhang Liao walked back through the east gate with most of his men. In the east, mothers learned a new way to quiet a crying child: they whispered his name. [novel]"]. outro_lose: ["The rain swallowed the charge. The wedge broke, the banner stayed up, and the gate closed on a smaller Hefei.", "Yue Jin held the walls without them, and the siege dragged on.", "Zhang Liao would remember how few eight hundred are, and how fast a hundred thousand wake."]. rewards {gold 1900, xp 1150, unlock_heroes ["sun_quan","sun_shangxiang","cao_ren"], unlock_campaigns ["dingjun"]}. par {time 780, kos 400}.
  - Note, Wu alternative scenario (not part of the campaign data; for a later free-battle mode): same map, player `sun_quan` (Tiger Fork, bait-and-pounce), team swap. Objectives: hold the mound 90 s against Zhang Liao (boss, `charger`, level 2.0) and 150 chargers, survive the encirclement, reach the bridge, then leap it (a scripted jump when the player presses Jump at [92,0]). Gan Ning and Ling Tong fight as allies; losing 300 men (Ling Tong) is the price of a good rank. Lose if the player dies or time 420 s ends.
- **Difficulty notes:** Previous campaign (tong_gate, 6) has no clock and one boss. Here: a clock, three named Wu officers plus Sun Quan, two map halves, and a base the player can lose while away. The first 60 s teach the loop on a straight lane: a visible timer, a visible palisade, Chen Wu in plain sight beside the lane (the first +25 s). The ladder wave at 60 s teaches that the gate matters. The first encirclement (o4) is bounded: 60 KOs, no officers except Pan Zhang. Phase 2 repeats the shape (hold, then strike) with the ford first, so that the player learns to watch two points 50 m apart.
- **Music:** Rain-soaked taiko (low pulse at 90 bpm), wooden clappers, a thin bamboo flute, no melody before the first captured line. Intensity: start 0.30; gate open 0.45; palisade taken 0.55; mound 0.80 (ring of drums); sun flees 0.70; pocket 0.70; time skip 0.40 (flute alone, rain); ford 0.60 rising to 0.80; bridge cut 0.95; leap: one hit, then 0.50; end: resolve in a minor-to-major lift.

## 8. Signal on Mount Dingjun 定軍山 [dingjun]
- **Meta:** 219 (Jian'an 24), 1st lunar month (about February) [history: en.wikipedia says February 219]; early spring (dry yellow grass with first green). Mount Dingjun, south of Mian County, Hanzhong, Shaanxi (modern name Dingjun Shan, Mianxian). Time: clear bright afternoon, steady wind from the east (the wind blows from the Wei camp's east corner towards its centre: it drives the fire in e07) [wind and sky: invented for the mood]. Difficulty 8. Protagonist kingdom: shu. Playable kingdoms: wei, shu, wu (any unlocked hero; `huang_zhong` always selectable). default_heroes: `["huang_zhong"]`. Unlocks: huang_yueying, taishi_ci, da_qiao. Next campaign: yiling. Music `bgm_dingjun` (wind, low bowed strings, a held pedal tone, slow war drums that wait; one release); ambience `amb_dingjun` (wind in dry grass, flags snapping, a distant hawk, camp murmur, faint hammer sounds). Play time: 12 min (hold about 4-5, charge and gate 2-3, boss and chase 3).
- **History in short:**
  1. [history] In December 217 Liu Bei attacked Hanzhong; Xiahou Yuan held Yangping Pass and the two armies faced each other for nearly a year.
  2. [history] In the first month of 219 Liu Bei crossed the Mian River southward, went along the mountains and built camps at Dingjun and Xingshi 興勢. Xiahou Yuan came to contest the ground (Wikipedia places his camp in Zouma Valley 走馬谷).
  3. [history] At night Liu Bei set fire to the barbed fences round Xiahou Yuan's camp. Xiahou Yuan guarded the south himself and sent Zhang He to the east corner. Liu Bei's main force pressed Zhang He, who began to give way, and Xiahou Yuan sent half of his men to help him.
  4. [history] Fa Zheng then said 「可擊矣」, "now we can strike". Liu Bei ordered Huang Zhong to attack from the high ground with drums and shouting 「乘高鼓譟」; the annotation adds 「金鼓振天，歡聲動谷」. Xiahou Yuan was killed (the Sanguozhi passage says only 「淵等授首」, "Yuan and the others lost their heads"; en.wikipedia names Zhao Yong 趙顒 among the dead); Zhang He fell back to the north bank of the Han and Du Xi and Guo Huai rallied the army and put Zhang He in command.
  5. [history] Xiahou Yuan was known for speed ("500 li in three days, 1,000 li in six") and Cao Cao had warned him not to rely on bravery alone: a general must know fear and use his head.
  6. [novel] Chapter 71: Huang Zhong takes a steep hill west of Dingjun at evening and drives off Du Xi's 100 men. Fa Zheng goes to the summit with two flags: white means "the enemy has come, stay quiet"; the red flag means "attack", to be raised when the enemy is tired and careless. Xiahou Yuan, ignoring Zhang He's warning ("the hill is a trap"), insults the Shu men from the opposite hill. By afternoon the Wei troops are weary; Fa Zheng raises the red flag; drums roll; Huang Zhong rides down, and cuts Xiahou Yuan "between the head and shoulders". Zhang He flees and is stopped by Zhao Yun. Cao Cao mourns Xiahou Yuan as a limb of his own body.
  7. Terrain [modern geography, per Chinese reference pages]: Dingjun is the "Twelve Linked Pearls" ridge 十二連珠山, main peak about 833 m, about 250 m above the plain; the north foot is broad flat ground (the traditional battlefield) running to the Han River; a bowl-shaped basin lies on the south side. Caltrops of Three Kingdoms date have been dug up there [en.wikipedia].
- **Game changes:**
  - The night fire on the fences is moved to the afternoon (the east fence burns at e07). The history gives no hour for the charge; the novel says afternoon. [novel + game]
  - The signal is the novel's flags: the white flag is lowered, the red flag is raised. (The CONTRACT row says "lowers the red flag"; this brief follows the novel and the white/red pair; the HUD effect is the same.) [novel]
  - The high ground is a plateau north of the Wei camp (not the novel's hill to the west) so that the slope and the camp share one map. [game change]
  - Han Hao is used as the camp's north-gate captain (CONTRACT list). In the novel he is dead before this battle, and in history he served elsewhere. [game change]
  - Du Xi appears as the picket captain (novel) and Zhao Yun as a cameo that stops Zhang He (novel).
  - Zhang He both warns (novel) and holds the east corner (history). [history + novel]
  - Xiahou Yuan is a `charger` boss: fast and reckless, as his fame says; his low-HP line is Cao Cao's warning. [history]
  - Xiahou Yuan is killed by Huang Zhong, by the novel's single stroke; the history only says he was killed in the assault. [novel]
  - The slope is flat in data; a `zones` polygon fakes it (see Unique gameplay idea). [engine limit]
  - Huang Zhong is a bow hero (roster), so the charge buff also shortens the bow draw. Liu Bei's main force is shown by ally soldiers at the east flank, not by Liu Bei in person.
- **Map:** theme `mountain`, size [240, 160], seed 219, time `afternoon`, sky `clear_blue_afternoon`. sun {elev 36, azim 235 (west-south-west; clockwise from north; the world artist may flip), color "#fff0d2", energy 3.3}. fog {density 0.0005, color "#cfe1f2"}. weather `clear`, strong wind (World.wind() set to blow east to west, speed 1.0, gusts; flags, grass and banners sway; the fire follows it). music `bgm_dingjun`. ambience `amb_dingjun`.
  - Ground layers: `rock_scree` (slope zone and rocks), `dry_grass` (plateau and open ground: yellow-brown with green shoots), `packed_earth` (Wei camp interior and the north-gate road), `burnt_earth` (east fence strip after e07), `bare_rock` (patches round outcrops), `dark_soil` (stream bank).
  - Terrain features (outside the walkable area): mountain `dingjun_main` [0,-140] r 62 h 90 (behind the plateau); ridge peaks `pearl_1` [-90,-120] r 34 h 55, `pearl_2` [-40,-130] r 30 h 62, `pearl_3` [20,-128] r 32 h 70, `pearl_4` [75,-118] r 30 h 48 (the "linked pearls"); hill `west_ridge` [-170,-20] r 55 h 45; hill `east_ridge` [170,-40] r 50 h 40; distant river plain beyond z > 95 with a glint of the Han River (visual only).
  - Walls and cliffs: Shu stake line on the plateau front `[[-86,-42],[-62,-42]]`, `[[-50,-42],[-14,-42]]`, `[[14,-42],[50,-42]]`, `[[62,-42],[86,-42]]` (three gaps 8-28 m: west lane head x -62..-50, main ramp x -14..14, east lane head x 50..62); cliff lines `[[-86,-34],[-86,12]]` and `[[86,-34],[86,12]]` (they separate the slope from two side corridors); Wei camp palisade `[[-56,16],[-6,16]]`, `[[6,16],[56,16]]` (north gate gap x -6..6 closed by `north_gate` segment `[[-6,16],[6,16]]`), `[[56,16],[56,24]]`, `east_wall` `[[56,24],[56,34]]` (closed until e07), `[[56,34],[56,70]]`, `[[56,70],[-56,70]]`, `[[-56,70],[-56,48]]`, `west_postern` `[[-56,48],[-56,44]]` (open gate 4 m), `[[-56,44],[-56,16]]`.
  - Water: stream (blocks walking) `[[-120,75],[120,75],[120,80],[-120,80]]`; spring pond circle r 5 at [-30,-52] (obstacle, visual).
  - Obstacles: rock outcrops (circles) r 4 at [-46,-18], r 3 at [-28,-4], r 3.5 at [-12,-24], r 3 at [0,-10] (splits the centre lane into two 12 m lanes), r 3 at [14,-2], r 4 at [30,-22], r 4 at [46,-8], r 5 at [62,-20], r 5 at [-64,-12]; abatis and caltrop belt (circles r 1.5, 30 pieces) along z = 8 for x -50..50, with gaps at x -10..10 (north gate road), x -46..-34 (west lane) and x 34..46 (east lane); Wei tents (circles r 3.5, 48 in rows) leaving two 12 m lanes through the camp (x -12..12 and x ±40); horse lines (r 2) at [-30,45], [-22,45]; Shu stakes inside the plateau front.
  - Props: plateau: 16 Shu tents, 12 banners (dark green and gold), signal post with two 9 m flagpoles (one white, one red, at [-66,-68]), 3 big war drums at [-10,-46], [0,-46], [10,-46], firewood stacks, water jars, 18 pines along the edges, 30 rocks. Slope: 40 scree rocks, thorn bushes, 300 grass tufts (wind sway). Wei camp: 48 tents, 3 horse lines (30 horses), 6 granary heaps, 4 corner watchtowers (one at each palisade corner), 30 blue banners, a large banner at the command tent, caltrop belt. East flank: scaling ladders, spent fire arrows, a burning stretch of fence (animated after e07). Corridors: broken carts, ropes. Stream: reeds, stepping stones.
  - Landmarks (name, [x,z], radius, use): Signal Post [-66,-68] r 8 (Fa Zheng, flags); Shu Hill Camp [0,-58] r 14 (start, base); Main Ramp [0,-30] r 12 (centre lane head); West Lane [-62,-8] r 10; East Lane [62,-8] r 10; Picket Rocks [-30,-12] r 10 (o1); West Corridor Mouth [-102,-36] r 8 and East Corridor Mouth [102,-36] r 8 (raider entries to the plateau); Wei North Gate [0,18] r 12; Wei Command Tent [0,56] r 14; Horse Lines [-30,45] r 10; East Corner [76,30] r 14 (Zhang He); West Postern [-56,46] r 8.
  - Zones (new data, see Engine request 3): `plateau` polygon `[[-120,-80],[120,-80],[120,-34],[-120,-34]]` (allies on it: damage taken x0.85, archers +25% range; enemies on `slope` move at x0.80 when going uphill); `slope` polygon `[[-86,-34],[86,-34],[86,10],[-86,10]]` with `downhill [0,1]` (towards +z); `lower_slope` circle [0,2] r 16 (early-charge trigger).
  - Fighting areas: plateau 240 x 46 (long, 3 gaps, two side entries); slope 172 x 44 (3 lanes split by rocks); Wei camp 112 x 54 (two lanes, tents as cover); east flank pocket 64 x 54 (x 56..120, z 10..70).
- **ASCII sketch:** one cell = 4 m (x) by 5 m (z). x label = left edge of the cell, z label = top edge of the row.
```
      -120 -100 -80  -60  -40  -20  0    20   40   60   80   100  120  x(m)
  z  +----+----+----+----+----+----+----+----+----+----+----+----+
 -80 +^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^+
     |^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^|
     |^^^^^^^^^^^^^F^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^|
     |^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^|
 -60 +^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^@^^^^^^^^^^^^^^^^^^^^^^^^^^^^^+
     |^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^|
     |^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^|
     |^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^|
 -40 +^^^^m^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^m^^^^+
     |^^^^^^^^!vvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvv!^^^^^^^^|
     |........!vvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvv!........|
     |........!vvvvvvvvvvvvvvvvvvovvvvvvvvvovvvvvvvvvvvvv!........|
 -20 +........!vvvvvvvvvovvvvvvvvvvvvvvvvvvvvvvvvvvovvvvv!........+
     |........!vvvvvovvvvvvvdvvvvvvvvvvvvvvdvvvvvvvvvvvvv!........|
     |........!vvvvvvvvvvvvvvvvvvvvvovvvvvvvvvvovvvvvvvvv!........|
     |........!vvvvvvvvvvvvvvovvvvvvvvvovvvvvvvvvvvvvvvvv!........|
   0 +........!vvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvv!........+
     |........!vvvvvvvvxvvvvxxxxxvvvvvvxxxxxvvvvxvvvvvvvv!........|
     |....r...!..........................................!....r...|
     |................############GGhG#############...............|
  20 +................#...t.t..t.........t.t..t...#f.........L....+
     |................#...........................f...............|
     |................#...t.t..t.........t.t..t...#f...Z..........|
     |................#...........................#...............|
  40 +...............GG..........t....t...........#...............+
     |...............GG.....H.H...................#...............|
     |................#...........................#...............|
     |................#.............X.............#...............|
  60 +................#...t....t.........t....t...#...............+
     |................#...........................#...............|
     |................#############################...............|
     |~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~|
 80  +----+----+----+----+----+----+----+----+----+----+----+-----+
```
  Legend: `^` plateau (high ground, `plateau` zone); `v` slope zone (downhill is towards the bottom of the page, +z); `!` cliff line; `.` flat open ground (side corridors and Wei ground); `#` palisade; `G` gate (north gate closed at start; west postern open); `x` abatis; `o` rock; `t` tents; `H` horse lines; `~` stream; `@` start and Shu hill camp; `F` Fa Zheng's signal post; `m` corridor mouths onto the plateau; `r` raider spawns; `d` picket spawns; `h` Han Hao at the north gate; `X` Xiahou Yuan at the command tent; `Z` Zhang He at the east corner; `L` Liu Bei's main force; `f` fire (east fence, e07). Three lanes down the slope: West Lane (x -84..-56, steep, rocky), Centre Lane (x -26..26, wide, to the north gate), East Lane (x 40..84, to Zhang He's corner and the fire).
- **Start:** pos [0, -60], yaw 0 (facing south, down the slope). If the chosen hero is not `huang_zhong`, spawn an ally officer `huang_zhong_ally` (hero `huang_zhong`, level 1.9, ai `charger`) at [4,-57]. **Soldiers:** enemy 210 at start (50 of them at the east corner, 40 at the north gate and abatis, 100 inside the camp including the 70 tagged `camp_half`, 20 at the horse lines); waves add more, never above 300 soldiers alive in total. Ally 90 (60 on the plateau, 30 of "Liu Bei's main force" at the east flank [100,24]). Enemy mix {spear 0.40, sword 0.24, archer 0.26, captain 0.10}. Ally mix {spear 0.30, sword 0.15, archer 0.45, captain 0.10}.
- **Bases:**

| id | name | pos | radius | owner | captain |
|---|---|---|---|---|---|
| hill_camp | Shu Hill Camp | [0,-58] | 14 | ally | false |
| signal_post | Signal Post | [-66,-68] | 8 | ally | false |
| north_gate | Wei North Gate | [0,18] | 12 | enemy | true (Han Hao) |
| command_tent | Wei Command Tent | [0,56] | 14 | enemy | true (Xiahou Yuan) |
| east_corner | Zhang He's Corner | [76,30] | 14 | enemy | true |
| west_postern | West Postern | [-56,46] | 8 | enemy | false |

- **Officers:**

| id | hero or generic | team | pos | level | ai | boss | arrive | lines {taunt, low, defeat} |
|---|---|---|---|---|---|---|---|---|
| fa_zheng_1 | generic {Fa Zheng 法正; lean strategist, ink-blue robe over light armour, black cap, a white and a red signal flag on poles; no weapon, a short knife} | ally | [-66,-68] | 1.0 | tactician | false | start | taunt "Not yet. Not yet." low "Guard the flag, not me!" defeat "The flags... fall." |
| han_hao_1 | generic {Han Hao 韓浩; stocky, grey-blue lamellar, tall plumed helm, broad saber and kite shield} | enemy | [0,22] | 1.8 | duelist | false | start | taunt "Old man! Come down and fight, or are your knees tied to the rocks?" low "Hold the gate! Hold!" defeat "The old man... runs like a boy..." |
| du_xi_1 | generic {Du Xi 杜襲; civil-looking officer in light armour, short sword} | enemy | [-30,-14] | 1.5 | coward | false | event e02 | taunt "A hundred men were enough for the hill, before you came." low "Back! Back to the camp!" defeat "Tell... Xiahou..." |
| zhang_he_1 | generic {Zhang He 張郃; lean, handsome, black-lacquered armour with silver trim, long crescent-bladed spear} | enemy | [76,30] | 2.0 | guardian | false | start | taunt "You will not pass my corner." low "The corner is lost! Pull back!" defeat "The river... cross the river!" |
| xiahou_yuan_1 | generic {Xiahou Yuan 夏侯淵; lean, 50s, light brown armour, green sash, small plumed helm, curved long saber, recurve bow and red-fletched arrows on the back, no cloak} | enemy | [0,56] | 2.1 | charger | true | start | taunt "A flag, a drum, an old man. Is that all Liu Bei sends me?" low "Cao Cao told me not to fight with courage alone. I forgot." defeat "I rode... too fast." |
| shu_captain_1 | generic {Shu Captain; green-and-gold armour, spear, Liu Bei's main-force banner} | ally | [100,24] | 1.4 | guardian | false | start | taunt "For Lord Liu! Press the corner!" low "Hold the line!" defeat "The corner... is yours..." |
| zhao_yun_1 | hero zhao_yun | ally | [88,64] | 2.0 | duelist | false | event e12 | taunt "This road is closed, General Zhang." low "Hold him!" defeat "Not... today." |

  Up to 6 officers are in view at once (fewer in the hold phase: fa_zheng_1, shu_captain_1, zhang_he_1, han_hao_1 are the only ones near the plateau and the camp front).
- **Objectives:**

| id | text | type | target | count | time | main | after |
|---|---|---|---|---|---|---|---|
| o1 | Drive Du Xi's pickets off the hill | kos | any | 25 | 0 | true | [] |
| o2 | Hold the high ground until the red flag rises | survive | player | 0 | 200 | true | [o1] |
| o3 | Protect Fa Zheng at the signal post | protect | fa_zheng_1 | 0 | 0 | true | [] |
| o4 | Charge down and break the north gate | capture | north_gate | 0 | 0 | true | [o2] |
| o5 | Cut down Han Hao, vanguard captain | defeat | han_hao_1 | 1 | 0 | false | [o2] |
| o6 | Cut down Xiahou Yuan | defeat | xiahou_yuan_1 | 1 | 0 | true | [o4] |
| o7 | Catch Zhang He before he reaches the stream | defeat | zhang_he_1 | 1 | 45 | false | [o6] |

  (`time` is a deadline for `kos`, `capture`, `defeat` (0 = none); a hold time for `survive`. o2 counts from the moment o1 is done. An expired deadline on a non-main objective only marks it failed; there is no deadline on a main objective here, the `timer` lose condition is the clock.)
- **Lose conditions:** `player_dead`; `ally_dead` target `fa_zheng_1`; `base_lost` target `hill_camp`; `timer` 900.
- **Events** (same assumed parameters as campaign 7; plus `buff {name, team, dur, zone, speed, dmg, flat_speed, flat_dmg, bow_draw, flag}` and `retreat {squad, to}`: see Engine requests 3 and 4):

| id | when | once | do |
|---|---|---|---|
| e01 flags | start | true | music {bgm_dingjun, 0.25}; camera {pan [[0,-58],[0,18],[0,56]], dur 6}; say x4 (delays 1, 3.5, 6, 8); objective_add o1, o3 |
| e02 probe | time 25 | true | spawn_wave {team 1, 36, spear/sword, at [-30,-14] and [30,-14], goal hill_camp, speed x0.8}; spawn_officer du_xi_1; buff {probe, team 0, 14 s, zone slope, speed x1.25, dmg x1.25, flag red}; say x2 |
| e03 pickets gone | objective o1 | true | music {0.40}; say; objective_add o2 |
| e04 assault | time 60, every 65, max 3 (at 60, 125, 190 s) | false | spawn_wave {team 1, 40, spear 0.5 sword 0.3 archer 0.2, at [0,12], goal hill_camp}; say x3 (first time only, delays 0, 4, 8) |
| e05 too early | enter lower_slope (player, white flag) | false (20 s cooldown) | say; spawn_wave {team 1, 24 archers, at [0,16], goal player}; morale {team 0, -8} |
| e06 raiders | time 120 | true | spawn_wave {team 1, 20 light, at [-104,10], goal signal_post, route west corridor}; spawn_wave {team 1, 20 light, at [104,14], goal hill_camp, route east corridor}; say x2 |
| e07 east fire | time 230 | true | fire_attack {at [58,26], radius 12, spread west along the north fence, dur 45}; open_gate {east_wall}; camera {pan [76,30], 4}; retreat {squad camp_half, to [66,30]}; say x3 |
| e08 SIGNAL | objective o2 | true | buff {downhill_charge, team 0, 60 s, zone slope, speed x1.35, dmg x1.40, flat_speed x1.15, flat_dmg x1.25, bow_draw 0.65, flag red}; morale {team 0, +40, order charge to north_gate}; morale {team 1, -25}; music {0.95}; camera {pan [-66,-68] then back, 2.5}; objective_add o4, o5; say x4 |
| e09 gate falls | base_captured north_gate | true | open_gate {north_gate}; spawn_wave {team 1, 30, at [0,52], goal player}; objective_add o6; say |
| e10 Han Hao | officer_dead han_hao_1 | true | buff {extend, +10 s}; say |
| e11 Xiahou low | hp_below {xiahou_yuan_1, 35%} | true | camera {slowmo 0.6, dur 1.2}; say |
| e12 stroke | officer_dead xiahou_yuan_1 | true | camera {slowmo 0.35, dur 1.5, focus xiahou_yuan_1}; morale {team 1, -100}; retreat {zhang_he_1, to [92,70]}; spawn_officer zhao_yun_1; timer {set 45}; objective_add o7; say x3 |
| e13 end | objective o6 | true | music {resolve}; say x2 (battle ends 25 s later in victory, or at once when o7 resolves) |

  Dialogue by event:
  - e01: Fa Zheng: "The hill is ours, General Huang. From here we see their camp, their wells, their horses." Huang Zhong: "Sixty years old and still first up the slope. Tell me when, Master Fa." Fa Zheng: "White flag: wait. When the flag turns red, charge. Not one breath before." Huang Zhong: "An old bow is patient. I will wait."
  - e02: Fa Zheng: "A picket climbs the slope. A short red flag! Drive them off and come back up!" Huang Zhong: "Feel how the slope pushes you? Remember it for the real thing."
  - e03: Fa Zheng: "Good. White flag again. They will be angry now. Let them come."
  - e04 (first time only): Han Hao: "Old man! Come down and fight, or are your knees tied to the rocks?" Huang Zhong: "Let him shout. The longer he shouts, the more tired his men." Zhang He: "That hill is Fa Zheng's trap, General. Do not climb it." [novel]. Xiahou Yuan: "I have crossed five hundred li in three days. I do not fear a hill." [history, from his fame]
  - e05: Fa Zheng: "Back, General! The flag is still white! Alone, you are only one old man."
  - e06: Fa Zheng: "Raiders in the gully! They climb for the signal post! Guard the flag!" Shu Captain: "Both side paths are full of them! Hold the mouths!"
  - e07: Shu Captain: "The east fence is burning! Our main force presses Zhang He's corner!" Zhang He: "Hold the corner! General Xiahou, send men, or the fire eats the camp!" Xiahou Yuan: "Zhang He falters? Half the camp to the east, at once! I hold the rest." [history]
  - e08: Fa Zheng: 「可擊矣！」 "Now! Their camp is thin and their men are tired. Lower the white, raise the red!" [history: 正曰：可擊矣] Huang Zhong: 「乘高鼓譟！」 "Drums! Every drum we have! Downhill, and do not stop for anyone!" [history: 乘高鼓譟] Narrator: 「金鼓振天，歡聲動谷」 "The drums shook the sky, the cheering moved the valley." [history, annotation] Shu Soldier: "The red flag! Charge! Charge!"
  - e09: Huang Zhong: "Where is Xiahou Yuan? I have waited all afternoon for him."
  - e10: Zhang He: "Han Hao is down! Close on the command tent! General Xiahou, look to the north!"
  - e11: Xiahou Yuan: "Cao Cao told me not to fight with courage alone. He was right. I forgot." [history]
  - e12: Narrator: "Huang Zhong rode straight at the standard and struck once." [novel] Zhang He: "General Xiahou is dead! Cross the river! Pull back, pull back!" Zhao Yun: "This road is closed, General Zhang." [novel]
  - e13: Fa Zheng: "You did the hard part: you waited. The slope did the rest." Huang Zhong: "Send word to Liu Bei. The hill is his. So is the mountain."
  - Boss meeting (officer lines, played when the player gets within 14 m of Xiahou Yuan): Xiahou Yuan: "A flag, a drum, an old man. Is that all Liu Bei sends me?" Huang Zhong: "That is all it takes."
  (31 dialogue lines in total, 3 in Chinese.)
- **Unique gameplay idea:** AMBUSH ON SIGNAL (hold, then a flagged downhill charge).
  - State: a signal flag with three states: WHITE (hold), PROBE (red, 14 s, once, tutorial at 25 s), CHARGE (red, 60 s, at o2). The HUD shows a flag icon top centre (white or red), a thin bar "HOLD 4:10" in the hold phase and "CHARGE 0:48" in the charge phase, Fa Zheng's small portrait, and the drum beat as a pulse on the frame.
  - Hold phase (white): the player and the 60 plateau allies have the `plateau` bonus (damage taken x0.85; archers +25% range). Enemy units walking uphill in `slope` move at x0.80. Three assault waves (40 each, at 60, 125 and 190 s) climb the three lanes to the stake line gaps (the gaps are the chokepoints: main ramp 28 m, lane heads 12 m). Two raider squads (20 each) come up the side corridors at 120 s and aim for the signal post and the camp: the player must cross the 140 m plateau to protect Fa Zheng and the camp. Han Hao and his archers shout and shoot from the abatis line; Wei archers hit anyone on the slope.
  - Early charge penalty: if the player enters `lower_slope` (circle [0,2] r 16) while the flag is white, event e05 fires (24 archers at the north gate, morale -8 for allies, Fa Zheng's call). It repeats at most once per 20 s.
  - The fire (e07, 230 s): a fire starts on the east palisade and spreads west along the north fence at 1.2 m/s for 45 s (radius 12 at first, then a moving front 6 m wide); the wind drives it. Burning ground hurts anyone for 6 damage per second. `east_wall` opens (a breach for Liu Bei's force). 70 soldiers tagged `camp_half` leave the camp centre for the east corner (squad move to [66,30]), so the camp is thin. This is the in-game tell for the signal ("Xiahou Yuan sent half his men", [history]).
  - Signal (o2 ends 200 s after o1, so about 4:30 into the battle, 40 s after the fire starts): the flag turns red (white goes down). For 60 s every allied unit (the player and all ally soldiers) that is inside the `slope` zone and moves along `downhill` with speed 50% of its top speed or more gets move speed x1.35, damage x1.40, knock-back x1.25; on flat ground (Wei camp) the bonus stays at speed x1.15 and damage x1.25 until the 60 s end. For bow stance heroes the draw time drops from 0.9 s to 0.65 s. A unit hit by a charging unit gets +0.3 s stun (bowling lanes). Wei soldiers get `morale -25` (they block less and recover slower: "tired and careless"). Allies run an `order charge` to `north_gate`. Han Hao's `extend +10 s` buff on his death keeps the bonus alive for the boss (maximum 80 s in total).
  - Distances: Main Ramp to the north gate is 48 m: about 5.5 s with the bonus (6.6 x 1.35 = 8.9 m/s). The whole run from the plateau start [0,-60] to the command tent [0,56] is 116 m: about 13 s without fights, so 60 s (+10 s on Han Hao's death) leaves time for the gate capture (about 8 s with allies) and the camp fights.
  - AI: Xiahou Yuan (`charger`, boss): speed 8.2 m/s; a dash-slash line (10 m x 2 m, 0.35 s wind-up) every 4-6 s; a 3-arrow fan at range over 12 m (0.7 s wind-up); after a missed dash he is stunned 0.8 s (punishable). Under 35% HP he stops using wind-ups (reckless): damage x1.2, but every attack leaves a 0.5 s opening (the story line: bravery without a plan). Han Hao (`duelist`) fights at the gate. Zhang He (`guardian`) holds his corner and attacks anything within 12 m; at e12 he flees to [92,70] and Zhao Yun cuts him off. Fa Zheng (`tactician`) stays at the post, calls out the raiders, and flees to the post if attacked.
  - Engine request 3: `map.zones` (new campaign data array: `{id, poly|circle, downhill?, team?, mods{def, range_arrow, uphill_speed}}`), do-type `buff` (`{name, team, dur, zone?, speed, dmg, knock, flat_speed, flat_dmg, bow_draw, flag}`, with `extend`/`stop`), HUD flag icon (white while no signal buff; red while one runs) and a buff bar, `enter` event on a named zone. Fallback: apply the buff to the whole map for 60 s, speed x1.2 and damage x1.3, no zones.
  - Engine request 4: soldier `squad` ids. `spawn_wave` and the start spawn accept `squad`; `retreat` and `morale` accept `{squad, to}` meaning "walk to that point and fight there". Fallback: `spawn_wave` of 70 new soldiers at the east corner instead.
- **Win / lose / ending:** Win when o1, o2, o3, o4, o6 are done (o5 and o7 are bonuses). Lose by any condition above. outro_win: ["For a whole afternoon the old archer waited under a white flag. Then the flag turned red, the drums began, and the hill itself seemed to push him down on the camp.", "Xiahou Yuan, who had crossed five hundred li in three days, did not live to cross the last hundred paces. Zhang He took the survivors over the river and never looked back.", "Cao Cao grieved for a general he had warned to think as well as ride. [history: the warning; novel: the grief] Huang Zhong sent a head to Liu Bei and kept the bow."]. outro_lose: ["The flag was still white when the old man left the hill. Alone, a charge is only an old man in the open.", "Xiahou Yuan's riders closed the gap, and the Shu camp learned that a signal is also a leash.", "Fa Zheng would wait for another afternoon. The hill would wait with him."]. rewards {gold 2200, xp 1300, unlock_heroes ["huang_yueying","taishi_ci","da_qiao"], unlock_campaigns ["yiling"]}. par {time 780, kos 380}.
- **Difficulty notes:** Hefei (7) is a sprint with an open clock. Dingjun (8) asks the player to hold position for 4 minutes in the right way: defend three entries on a 240 m plateau with a bow hero at a slope bonus, then move fast on a signal, then beat the fastest boss so far. The probe at 25 s (a short red flag, 14 s, 36 pickets) teaches the bonus and the slope before the real signal. The early-charge penalty, the raiders and the fire keep the hold phase active. Boss and gate captain are higher level (2.1 and 1.8), and Wei archers (26% of the army) punish careless moves on the slope.
- **Music:** Wind on a held low string drone, no drums at first; a slow war drum enters at 0.40 after the pickets; woodwind phrase and pipa (plucked, sparse) while the hold continues, building at 0.55-0.65 with each wave; a bass drum roll at the fire (0.70); silence for one beat when the flag turns red, then full drums, brass and a rising string line (0.95) for the charge; a single sharp hit at the stroke, then a rest and a dignified resolve (0.40). Intensity: start 0.25; pickets gone 0.40; waves 0.55-0.65; fire 0.70; signal 0.95; boss 0.90; stroke: hit then 0.40; end resolve.

---

## 9. Fire on the Linked Camps 火燒連營 [yiling]
- **Meta:** 222, summer (6th lunar month, about July; sources disagree between June and August). Yiling and Xiaoting, Yidu and Changyang counties, Yichang, Hubei, at the foot of the Yangtze gorges. Hazy sweltering noon to red dusk. Difficulty 9. Protagonist kingdom: wu. Playable kingdoms: wu (campaign), any unlocked hero may be picked, as in all campaigns. default_heroes: [lu_xun]. Unlock after victory: lu_xun, zhurong, meng_huo; next campaign: wuzhang. Music mood: heat, dread, then red release; track `bgm_yiling`, ambience `amb_yiling` (cicadas, dry wind in pines, distant drums, later fire roar). Estimated play time: 13 minutes (range 11-16).
- **History in short:**
  1. [history] In 221 Liu Bei marched east to retake Jing Province after Wu had taken it; by 222 his army stood in the wooded hills of the Yangtze gorges near Yiling and Xiaoting, about 40,000-60,000 men against Lu Xun's roughly 50,000 Wu troops.
  2. [history] Lu Xun refused battle for seven to eight months (about February to July 222). His veteran and Sun-clan officers called him a coward; he laid his sword on the table and reminded them that command rules apply to everyone. Lu Xun was about 39 in 222; the game keeps the roster's youthful scholar look.
  3. [history] Wu Ban pitched camps on open flat ground to bait Wu into attacking, and Liu Bei hid 8,000 men in a valley to spring on them. Lu Xun saw through the lure and did not move.
  4. [history] Shu camps were strung out over a huge distance; a remark attributed to Cao Pi (my pages quote the line without the speaker, the speaker is from memory) said Liu Bei did not know war if he laid camps out over 700 li.
  5. [history] A first Wu attack on one camp failed. Lu Xun then ordered every soldier to carry a bundle of straw and set fire to the Shu camps, followed by an all-out assault. More than 40 camps were destroyed; the Shu general Feng Xi and the tribal king Shamoke were killed.
  6. [history] Liu Bei fled to the Ma'an Hills, escaped at night burning piled armour behind him to block pursuit, and reached Baidi (Baidicheng). He lost his boats, gear and supplies. Lu Xun did not chase him to Baidi because Cao Pi was likely to attack Wu.
  7. [novel] Chunyu Dan tests Fu Tong's camp and is beaten back; Lu Xun then burns every second camp (twenty of forty) with straw, sulphur and saltpetre on a south-east wind, Zhu Ran's reed-laden ships work the river, Zhang Bao and Guan Xing rescue Liu Bei, Fu Tong dies as rear guard and Zhao Yun covers the retreat. Lu Xun's pursuit then stalls at the Stone Sentinel Maze (Eight-Array Maze) of Zhuge Liang near Fishbelly Creek, and an old man (Huang Chengyan, Zhuge Liang's father-in-law) leads him out.
  - **Game changes:** (a) Dozens of camps become six bases plus low pickets; the 700 li chain becomes one lane-to-lane serpentine. (b) The straw-and-torch attack becomes three escorted torch teams, because a campaign hero must fight, not command from a tent. (c) The east wind comes from the novel; history names no wind. A wind shift at dusk is [invented] so that the fire can threaten the player and the route to Baidi. (d) Alternate-camp burning [novel] is kept: three camps are lit, the fire jumps to the camps in between. (e) Liu Bei fights in person as final officer [invented]; historically he fled at the Ma'an Hills at about 61 years of age. (f) Zhang Bao is placed at Yiling by the novel [novel]; the Sanguozhi says Zhang Fei's elder son died young (from memory, not checked in my opened pages). (g) The Stone Sentinel Maze moves from Fishbelly Creek to the north-west corner as an optional shortcut. (h) Zhao Yun's rescue is cut: he is a playable hero, not a Yiling extra.
- **Map:**
  - theme `forest_fire`; size [240, 180] (x -120..120, z -90..90); seed 222; sky default (`forest_fire`); time `noon` at start, changed by events to `dusk`.
  - sun at start {elev 64, azim 0, color "#ffe0a8", energy 2.0} (noon sun is in the south); later {elev 7, azim -82, color "#ff5a2a", energy 1.9}. fog start {density 0.0065, color "#c9a97a"} (heat haze); later {density 0.009, color "#7a3b22"}.
  - weather: `leaves` (dry leaves in the east wind) at start, `embers` after the first fire, `ash` at dusk. Heat shimmer is a view-only post effect.
  - music `bgm_yiling`; ambience `amb_yiling`.
  - ground layers: dry_grass (base), packed_earth (camp yards, three lane roads), leaf_litter (needles under pines), ash (burn scar, painted by `fire_attack` over base radius + 4 m).
  - terrain: hills {amp 1.4}; ridge n {height 110, dist 50}; ridge w {height 150, dist 60}; ridge e {height 90, dist 70}; the Yangtze flows outside the south edge (water river path [[-150,118],[0,112],[150,120]], width 48, flow [1,0]); it is scenery only and never blocks the walkable rectangle.
  - roads (width, ruts): lane C (centre) [[100,0],[60,-4],[22,4],[-4,4],[-40,6],[-80,6],[-98,4]] width 12; lane N [[96,-20],[70,-44],[34,-48],[6,-50],[-40,-40],[-62,-36]] width 8; lane S [[96,20],[60,38],[10,50],[-30,52],[-52,52],[-90,66],[-112,72]] width 8. Forest density never closes these lanes (scatter avoids roads).
  - walls (all `palisade`, height 3.6, thick 1.5 unless noted). Each ring path runs NW, NE, SE, SW, back to NW; `at` fractions: north side 0-0.25, east side 0.25-0.5, south side 0.5-0.75, west side 0.75-1.
    - camp_east ring [[47,25],[73,25],[73,51],[47,51],[47,25]]; gates `ce_e` (at 0.375, town, open), `ce_w` (at 0.875, town, open).
    - camp_pond ring [[21,-61],[47,-61],[47,-35],[21,-35],[21,-61]]; gates `cp_e`, `cp_w` (town, open).
    - camp_feng ring [[-65,39],[-39,39],[-39,65],[-65,65],[-65,39]]; gates `cf_e` (at 0.375, town, open), `cf_w` (at 0.875, town, CLOSED until y_feng).
    - camp_zhang ring [[-75,-49],[-49,-49],[-49,-23],[-75,-23],[-75,-49]]; gates `cz_e`, `cz_w` (town, open).
    - camp_imperial ring [[-115,-13],[-81,-13],[-81,21],[-115,21],[-115,-13]] (side 34 m); gates `ci_e` (at 0.375, great, CLOSED until y_west), `ci_s` (at 0.625, town, CLOSED until y_flee), `hq_north` (at 0.125, small, CLOSED until y_maze_end); no west gate.
    - wu_camp ring [[97,-9],[115,-9],[115,9],[97,9],[97,-9]]; gate `wu_w` (at 0.875, town, open).
    - camp_plain (Wu Ban's open camp) has NO palisade: a low `fence` ring of radius 15 around [-4,4] with three 12 m gaps (east, west, south), so it reads as a bait camp on open ground.
    - link fences (style `fence`, height 1.4, gaps of 12 m or more so lanes stay open): C1-C2 [[56,25],[52,12]], [[49,0],[44,-14]], [[40,-24],[37,-33]]; C3-C4 [[-14,18],[-24,30]], [[-30,38],[-38,46]]; C5-C6 [[-75,-25],[-81,-15]].
    - maze gates (style `ruin`, small gates, CLOSED until y_maze_end): `maze_s1` at [-90,-61], `maze_s2` at [-90,-55], `maze_s3` at [-90,-48] (south openings of the inner, middle and outer rings).
  - water: pond polygon [[54,-70],[70,-70],[72,-64],[68,-60],[56,-61]] (not walkable; it is a firebreak and landmark). No other water inside.
  - props: scatter `pine` 260, `broadleaf` 150, `cypress` 40, `bush` 90 in rect [-118,-88,118,88], avoid roads, water, walls, landmarks, center. `dead` 30 around the maze. Inside every ring: `tent` 8, `tent_big` 1, `haystack` 3 (ignition points), `brazier` 2, `banner_pole` 4, `crate` and `barrel` 6, `wagon` 2. camp_plain: `tent` 10 spread on r 15, `wagon` 4, `haystack` 4, `spears` 3, `banner_pole` 3. wu_camp: `tent` 6, `banner_pole` 3, `wagon` 3, `shields` 4. Lanes: `barricade` 12, `arrows` 6. Maze: `boulder` 36 and `rock_spire` 4 on three rings (below), `stump` 6. `fires`: `torch` at every gate (12), `camp` 2 in each ring (12 total).
  - maze layout (centre [-90,-68]): three boulder rings of radius 20, 13 and 7 with corridors 6-7 m wide. Gaps: outer ring east at [-70,-68] (this is `maze_gate`); middle ring west at [-103,-68]; inner ring east at [-83,-68]; heart at the centre. The way in is long (about 85 m of corridor, a half circle per ring). `rock_spire` stones stand at the three gaps. The `maze_s1..s3` gates on the south side give a straight way out after the reward.
  - landmarks (id, [x,z], radius, use):
    - `wu_camp` [106,0] r10: base, start, lose condition.
    - `east_yard` [88,4] r25: open yard, Ding Feng's team spawns at [78,8].
    - `camp_east` [60,38] r13: first torch target.
    - `camp_pond` [34,-48] r13: burns by spread from camp_east.
    - `plain` [-4,4] r45: the Bait Plain, open arena of 90 m; `plain_east` [22,4] r20 is the `enter` trigger.
    - `valley_n` [6,-62] r8 and `valley_s` [-14,66] r8: gaps in the forest where the 8,000 hide (ambush spawns).
    - `camp_feng` [-52,52] r13: Feng Xi's camp, burns by spread from the plain.
    - `camp_zhang` [-62,-36] r13: West Stockade, third torch target.
    - `camp_imperial` [-98,4] r17: Liu Bei's camp.
    - `maze` [-90,-68] r20; `maze_gate` [-66,-66] r6 (enter trigger); `maze_heart` [-90,-68] r4 (reach).
    - `baidi_road` [-112,72] r8: where Liu Bei leaves the map.
- **ASCII sketch** (x across, z down; 4 m per column, 6.67 m per row):
```
    -120 -100  -80  -60  -40  -20   0   20   40   60   80   100  120
      +----+----+----+----+----+----+----+----+----+----+----+----+
 -90 |    ooooooo                                                 |
     |   ooooooooo                                                |
     |  o ooooooo o                                               |
 -70 |  o ooo@ooo o                              ~~~~~            |
     |  ooooooooooog                 V   ####### ~~~~~            |
     |   ooooooooo                       #     #                  |
 -50 |       o   #######   Z ............G..2..G......            |
     |           #   ..#......           #     #     ...          |
     |           G  5. G                 #######       ...        |
 -30 |           #     #                                 ...      |
     |           #######                                   ..     |
     | ####h####                   +                        t     |
 -10 | #   L   #            k    +   +            ...       +++++ |
     | #       #               +          ......... ........+.W + |
     | G   6...G...............+...3..+..e             d   S+++++ |
  10 | #       #                 B   +                            |
     | #########                 + +                      ...     |
     |                                         ########....       |
  30 |                                         #   ...#           |
     |             ########                  ..G...1  G           |
     |             #      #           ........ #      #           |
  50 |             G..F4..G............        ########           |
     |         ....#      #                                       |
     |    .....    ########     K                                 |
  70 |  X.                                                        |
     |                                                            |
  90 |                                                            |
      +----+----+----+----+----+----+----+----+----+----+----+----+
    -120 -100  -80  -60  -40  -20   0   20   40   60   80   100  120
```
  Legend: S start [92,4] facing west; W Wu Camp base [106,0] (ring of +); t Xu Sheng's torch team [96,-14]; d Ding Feng's team spawn [78,8]; 1 East Stockade; 2 Pond Camp; 3 Plain Camp (dashed + ring, no walls); 4 Feng Xi's Camp; 5 West Stockade; 6 Imperial Camp; # palisade rings; G gates; h `hq_north` back gate; e `plain_east` trigger; B Wu Ban; F Feng Xi; Z Zhang Bao (arrives at [-34,-44]); V north valley mouth (bait soldiers and Wu Ban's reserve hide here); K south valley mouth, Shamoke arrives; k Han Dang's team spawn [-30,-6]; L Liu Bei (arrives); o maze boulders; @ maze heart; g maze gate; X Baidi road exit; ~ pond; . lanes (N lane z -50..-40, C lane z 4, S lane z 38..52). Outside the frame: ridges n, w, e; the Yangtze lies beyond the south edge.
- **Start:** pos [92,4], yaw 270. **Soldiers:** enemy 380 at start (plus about 400 from waves), ally 130 at start, mix enemy {spear 0.48, sword 0.27, archer 0.20, captain 0.05}, mix ally {spear 0.45, sword 0.33, archer 0.16, captain 0.06}.
- **Bases:**

| id | name | pos | radius | owner | captain |
|---|---|---|---|---|---|
| wu_camp | Wu Camp | [106,0] | 10 | player | false |
| camp_east | East Stockade 東營 | [60,38] | 13 | enemy | true |
| camp_pond | Pond Camp | [34,-48] | 13 | enemy | true |
| camp_plain | Wu Ban's Plain Camp | [-4,4] | 15 | enemy | true |
| camp_feng | Feng Xi's Camp | [-52,52] | 13 | enemy | true |
| camp_zhang | West Stockade | [-62,-36] | 13 | enemy | true |
| camp_imperial | Imperial Camp 御營 | [-98,4] | 17 | enemy | true |

- **Officers:** (levels 1.7-2.1; at most 6 in view: the ambush has Wu Ban, Shamoke, Zhang Bao against Ding Feng and the player; the finale has Liu Bei and Han Dang.)

| id | hero id or generic | team | pos | level | ai | boss | arrive | lines (taunt / low / defeat) |
|---|---|---|---|---|---|---|---|---|
| feng_xi | generic {name "Feng Xi 馮習", look "Grand Controller, red-brown lamellar armour, black-plumed helm, round iron shield", weapon "Han war-spear (mao) and shield"} | enemy | [-52,52] | 1.7 | guardian | false | start | "This camp has stood for months. It will stand tonight." / "Hold the gates... hold..." / "Tell the king... the line is open." |
| wu_ban | generic {name "Wu Ban 吳班", look "lean, blue-grey scale armour, hawk-feather helm, confident", weapon "straight Han sabre (dao)"} | enemy | [-12,10] | 1.8 | tactician | false | start | "Come down to flat ground! I do not fear a scholar." / "Back to the trees, all of you!" / "You waited... and you were right." |
| zhang_bao | generic {name "Zhang Bao 張苞", look "young, broad, black armour, tiger-fringe collar, short beard", weapon "long black spear with a tiger pennon"} | enemy | [-34,-44] | 1.9 | charger | false | event (y_ambush) | "Zhang Fei's son does not run!" / "Father, watch me... one more charge." / "I could not hold the road." |
| shamoke | generic {name "Shamoke 沙摩柯", look "Wuxi tribal king, bronze mask, tiger-skin cloak, feather crown", weapon "twin bone hatchets and a hunting bow"} | enemy | [-14,66] | 1.8 | ranger | false | event (y_ambush) | "The forest answers to me!" / "Bows, bows! Loose them!" / "The mountain falls." |
| liu_bei | hero liu_bei | enemy | [-98,0] | 2.1 | guardian | true | event (y_burnt) | "I did not come this far to be turned back by fire." / "Not yet. Not while one man still follows me." / "Baidi... take me to Baidi." |
| xu_sheng | generic {name "Xu Sheng 徐盛", look "Wu torch captain, green-blue armour, red sash", weapon "short sword and torch"} | ally | [96,-14] | 1.6 | charger (escort route) | false | start | "Torches up!" / "Cover the flame!" / "Tell Lu Xun... light them anyway." |
| ding_feng | generic {name "Ding Feng 丁奉", look "young, quick, leather brigandine", weapon "short spear and torch"} | ally | [78,8] | 1.6 | charger (escort route) | false | event (y_fire1) | "Lead the way, Commander!" / "Keep the torch dry!" / "Burn... it anyway." |
| han_dang | generic {name "Han Dang 韓當", look "veteran, grey-streaked beard, heavy plate coat", weapon "broadsword and torch"} | ally | [-30,-6] | 1.7 | charger (escort route) | false | event (y_dusk) | "Eight months I waited for this!" / "Shield the torch bearers!" / "Do not let the fire die." |
| zhou_tai | generic {name "Zhou Tai 周泰", look "scar-covered veteran, bare arms, dark mail vest", weapon "two-handed sabre"} | ally | [100,-14] | 1.7 | guardian (goal wu_camp) | false | event (y_raid) | "Come on, then." / "I have taken worse." / "Hold... the camp." |

- **Objectives (7):**

| id | text | type | target | count | time | main | after |
|---|---|---|---|---|---|---|---|
| o_east | Escort Xu Sheng's torch team to the East Stockade | escort | xu_sheng (dest camp_east) | 0 | 0 | true | [] |
| o_plain | Escort Ding Feng's torch team to Wu Ban's plain camp | escort | ding_feng (dest camp_plain) | 0 | 0 | true | [o_east] |
| o_ambush | Survive the Shu ambush in the burning plain | survive | player (area plain) | 0 | 60 | true | [o_plain] |
| o_west | Escort Han Dang's torch team to the West Stockade | escort | han_dang (dest camp_zhang) | 0 | 0 | true | [o_ambush] |
| o_burn | Burn all six linked camps (torches light three, the fire makes the other jumps) | capture | camp_east, camp_pond, camp_plain, camp_feng, camp_zhang, camp_imperial | 6 | 0 | true | [] |
| o_liubei | Break Liu Bei's guard and drive him off to Baidi | defeat | liu_bei | 0 | 0 | true | [o_burn] |
| o_maze | Optional: cross Zhuge Liang's Stone Sentinel Maze | reach | maze_heart | 0 | 0 | false | [] |

- **Lose conditions:** `player_dead`; `timer` 960 s (sunset, the wind dies); `base_lost` target `wu_camp`. Escort failures are NOT a loss: if a team captain dies, a reserve team spawns at wu_camp after 20 s (twice at most per objective).
- **Events (14):**

| id | when | once | do | dialogue lines |
|---|---|---|---|---|
| y_start | {type: start} | true | weather {kind leaves}; music {bgm_yiling, 0.25}; timer {id sunset, time 960, text "Sunset: the wind dies"}; camera {pan from wu_camp to camp_east, time 4} | Lu Xun: "Eight months we waited. Now Liu Bei's camps stretch seven hundred li in the heat."<br>Lu Xun: "Their timber is dry, their men are tired, and the wind blows from the east."<br>Xu Sheng: "You made us wait all spring, scholar. Give us the torches."<br>Lu Xun: "East Stockade first, the windward end. 火借風勢: fire borrows the wind." |
| y_test | {type: time, t: 25} | true | spawn_wave {team 0, pos [90,6], count 40, order attack camp_east, retreat_at 40 s}; HUD message "First assault fails [history]" | Ding Feng: "Our charge died on their arrows, Commander. Was that your plan?"<br>Lu Xun: "A test. Now I know where their archers stand. Send the torch team." |
| y_fire1 | {type: objective, id: o_east} | true | fire_attack {base camp_east, delta -0.12}; spawn_officer ding_feng + spawn_wave {team 0, pos [78,8], count 12, torch true}; spawn_wave {team 1, pos [34,-48], count 60, order attack camp_east}; weather {kind embers, sun {elev 50, azim 10, color "#ffcc88", energy 1.9}, fade 20}; music {0.5} | Xu Sheng: "The East Stockade burns! The wind carries it west!"<br>Feng Xi: "Fire on the east line! Cut the ropes, save the stores, hold the camps!"<br>Lu Xun: "Every camp that burns takes a piece of their courage. Keep moving."<br>Ding Feng: "My team is ready for the plain, Commander. Lead the way." |
| y_bait | {type: enter, area: plain_east} | true | spawn_wave {team 1, pos [-4,4], count 80, order defend camp_plain}; camera {peek to [6,-62], time 2} | Wu Ban: "Come down to the flat ground, scholar! My camp stands alone. Why do you hide?"<br>Lu Xun: "A camp on open ground is a hook. Do not chase it. Light it."<br>Lu Xun: "Look north. Too many birds in the air over those trees." |
| y_raid | {type: time, t: 420} | true | spawn_wave {team 1, pos [70,-70], count 60, order attack wu_camp}; spawn_officer zhou_tai + spawn_wave {team 0, pos [100,-14], count 40, order defend wu_camp} | Camp Captain: "Shu raiders on the north road! The Wu camp needs help!"<br>Zhou Tai: "Let them come. I have bled for Wu since before you could hold a brush."<br>Lu Xun: "Hold the camp, Zhou Tai. I need the west end burning before dusk." |
| y_ambush | {type: objective, id: o_plain} | true | fire_attack {base camp_plain, delta -0.12}; spawn_officer shamoke, spawn_officer zhang_bao; spawn_wave {team 1, pos [6,-62], count 90, order attack player}; spawn_wave {team 1, pos [-14,66], count 90, order attack player}; spawn_wave {team 0, pos [44,4], count 60 (archers 0.5), order defend plain}; camera shake; weather {sun {elev 28, azim -30, color "#ffb870", energy 1.9}, fade 30}; music {0.8} | Shamoke: "Out of the trees, sons of the mountain! Crush the scholar's torches!"<br>Lu Xun: "Eight thousand in the valleys. I counted their cooking fires last week."<br>Wu Captain: "Archers on the east ridge! Loose on the valley men!"<br>Zhang Bao: "Zhang Fei's son does not run from a boy with a brush!" |
| y_dusk | {type: objective, id: o_ambush} | true | weather {kind ash, time dusk, sun {elev 7, azim -82, color "#ff5a2a", energy 1.9}, fog {density 0.009, color "#7a3b22"}, wind [-0.7,0.7], fade 20}; HUD message "WIND SHIFT: the fire now runs south-west"; spawn_officer han_dang + spawn_wave {team 0, pos [-30,-6], count 12, torch true}; spawn_wave {team 0, pos [-24,4], count 40, order follow player}; music {0.7} | Lu Xun: "The wind is turning. The fire will run south-west, toward the Baidi road."<br>Han Dang: "Torches for the west end, Commander. I swore to see Liu Bei's camps burn." |
| y_feng | {type: officer_dead, id: feng_xi} | true | open_gate {cf_w}; morale {team 1, delta -0.08} | Lu Xun: "Feng Xi is down. The south gate stands open. Move!" |
| y_maze | {type: enter, area: maze_gate} | true | weather {kind ash, fog {density 0.02}, fade 3}; spawn_wave {team 1, pos [-100,-60], count 20, order roam}; music {0.35} | Old Man: "Young scholar, those stones are older than your fear. Walk where the wind is quiet."<br>Lu Xun: "Eight gates and one way out. Whoever built this had patience, like me."<br>Old Man: "石不傷人，人自迷耳。 Stones do not hurt. People lose themselves." |
| y_maze_end | {type: objective, id: o_maze} | true | grant {hp 0.5, gauge 0.6}; open_gate {maze_s1, maze_s2, maze_s3, hq_north}; weather {restore dusk look, fade 6}; music {0.7} | Old Man: "Take the living gate to the south. Your fire is waiting, and the sun is low."<br>Lu Xun: "Thank you, elder. I will remember a teacher I never met." |
| y_west | {type: objective, id: o_west} | true | fire_attack {base camp_zhang, delta -0.12}; open_gate {ci_e}; spawn_wave {team 1, pos [-98,4], count 70, order attack camp_zhang}; music {0.85} | Shu Captain: "West Stockade is lost! Back to the Imperial Camp! Guard the king!"<br>Lu Xun: "Their line is broken. Now the Imperial Camp. Han Dang, stay behind me."<br>Han Dang: "For eight months I cursed your patience. Tonight I admire it." |
| y_burnt | {type: objective, id: o_burn} | true | spawn_officer liu_bei; spawn_wave {team 1, pos [-98,4], count 60, captain-heavy mix, order defend camp_imperial}; camera {peek to liu_bei, time 3}; music {1.0} | Liu Bei: "Forty camps of loyal men. Burned by a boy with a book."<br>Lu Xun: "You built a road of wood in a dry summer, my lord. I only lit it."<br>Liu Bei: "莫非天意？Then let Heaven watch me stand. Guards, with me!" |
| y_flee | {type: hp_below, id: liu_bei, pct: 0.35} | true | open_gate {ci_s}; retreat {id liu_bei, to baidi_road, speed 1.25, leave true}; fire_attack {pos [-100,38], radius 8, dps 6, duration 20} (burning armour barrier [history]); morale {team 1, delta -0.15} | Liu Bei: "Enough. To Baidi! Burn the armour behind us. Do not stop!"<br>Lu Xun: "Let him run. If Wei marches on us, Wu will need Shu alive." |
| y_end | {type: objective, id: o_liubei} | true | camera {cinematic, slow motion 0.3 for 3 s, then pan to the burning plain, time 8}; weather {kind embers, fade 10}; music {0.2, guqin and erhu resolve}; fire_attack {stop all after 8 s} | Lu Xun: "The wind is quiet now. Count our dead first. Then count theirs."<br>Lu Xun: "以靜制動，待其疲也。 Meet motion with stillness; wait until they tire." |

  Dialogue count: 38 lines (4 + 2 + 4 + 3 + 3 + 4 + 2 + 1 + 3 + 2 + 3 + 3 + 2 + 2). Four lines carry Chinese (火借風勢, 石不傷人，人自迷耳, 莫非天意, 以靜制動，待其疲也); all four are original wordings.

- **Unique gameplay idea: The Wind and the Torch.**
  - **State:** a wind vector (from `World.wind()`), shown on the HUD as an arrow with the label "WIND". It blows toward the west (to -x) at the start; the `weather` event in y_dusk turns it to the south-west [-0.7, 0.7]. A red Shu morale bar (0..1, starts 1.0) sits beside the minimap with six flame icons, one for each Shu camp (grey, orange when burning, black when burnt out).
  - **Torch team:** an ally captain plus 12 torch soldiers (HP 40 each, torch prop in the left hand). The team walks its `route` at 4.5 m/s. It stops to fight when any enemy is within 7 m and walks on when the zone is clear for 2 s. It waits at its next waypoint when the player is more than 35 m away; a gold HUD marker shows it and an arrow shows the next waypoint. When the captain steps inside the dest base radius, the team plants the torches for 3 s (a 3 s ring fills; any hit on the captain resets it), then the `escort` objective completes and the paired event fires `fire_attack`. If the captain dies, a reserve team spawns at wu_camp after 20 s (twice at most per objective; each loss costs Wu morale 0.05).
  - **Escort routes:** T1 (Xu Sheng) [[96,-14],[88,10],[74,28],[60,38]]; T2 (Ding Feng) [[78,8],[60,0],[36,4],[14,4],[-4,4]]; T3 (Han Dang) [[-30,-6],[-44,-20],[-56,-30],[-62,-36]].
  - **Fire model (`fire_attack {base}`):** the base ring bursts into flame within 2 s; haystack and tent props ignite; a burning zone of base radius + 2 m lasts 70 s, then the camp leaves ash and the base counts as `captured` with cause `burned` for `capture` objectives. Hazard: soldiers take 12 HP/s, officers 4 HP/s, the player 5 HP/s (all teams). Enemy soldiers inside run out for the nearest gate (they die if they stay). KOs caused by the fire count for the player. `delta -0.12` is the Shu morale cut on ignition; every defeated Shu officer cuts a further 0.08 (engine default).
  - **Spread (link table, delays in seconds after the source ignites; "none" means a firebreak):**

| link | before wind shift | after wind shift | why |
|---|---|---|---|
| camp_east to camp_pond | 90 | none | link fences run cross-wind; after the shift the fire runs away from it |
| camp_pond to camp_plain | none | none | pond and open ground: a firebreak, so T2 is needed |
| camp_plain to camp_feng | 35 | 20 | with the wind, faster after the shift |
| camp_feng to camp_zhang | none | none | the south road ditch is a firebreak |
| camp_zhang to camp_imperial | 40 | 20 | the last jump, faster after the shift |

  The three torch teams light camp_east, camp_plain and camp_zhang; the fire jumps to camp_pond, camp_feng and camp_imperial. `o_burn` needs all six: the three jumps are deterministic by design (the delay is fixed when the source camp ignites, before or after the wind shift). o_burn completes when camp_imperial catches fire about 40 s (or 20 s) after camp_zhang, which is also when Liu Bei appears. Burning ring flames (`burning` on walls) show the front.
  - **Morale thresholds (Shu):** below 0.60, 20% of soldiers in the camps flee toward the Imperial Camp; below 0.35, the rout starts (half of the soldiers flee, archers stop volleys); below 0.20, Liu Bei's guard thins. Total possible cut: six camps 0.72 plus officers 0.32.
  - **AI officers:** Wu Ban (tactician) calls waves when the player is within 40 m of his camp. Shamoke (ranger) keeps 12-18 m distance and shoots. Zhang Bao (charger) hunts the player, not the torch teams. Feng Xi (guardian) holds his gate ring and never leaves it. Liu Bei (guardian) stays near his guard; below 35% HP he runs to baidi_road (the walk takes about 14 s along lane S; the player can still hit him and finish him). Wu escort captains fight alongside the player.
  - **Maze:** the optional Stone Sentinel Maze is pure geometry (three boulder rings, staggered gaps). When the player enters `maze_gate`, a dust storm (fog 0.02) hides the rings for the whole time inside. A patrol of 20 Shu soldiers wanders in. Reaching `maze_heart` completes `o_maze`, which heals the player by 50% of max HP, adds 60% musou gauge (event `grant`) and opens `maze_s1..3` plus `hq_north` (a straight 36 m lane from the maze to Liu Bei's back gate, so the player can hit the Imperial Camp from the north).
  - **Engine requests (4):**
    1. Engine request: `fire_attack` full model as above (base-linked fire with link table and `delta`, wind-driven spread, 70 s burn, hazard numbers, burned base counts as captured, `stop`), plus the HUD wind arrow and Shu morale bar with six flame icons.
    2. Engine request: `escort` objective fields `dest` (base id), `route` ([[x,z],...]), `retry` (reserve teams), and the `torch true` flag of `spawn_wave` (torch soldiers that follow an officer on a route, hold on contact, wait for the player).
    3. Engine request: new event type `grant {hp: fraction of max, gauge: fraction of full}` (player only; used for the maze reward).
    4. Engine request: `weather` params `time`, `sun`, `fog`, `wind`, `fade` with smooth lerp, and `survive.area` (timer runs only while the player is inside the area).
- **Win / lose / ending:**
  - **Win:** all main objectives complete (o_east, o_plain, o_ambush, o_west, o_burn, o_liubei); `o_maze` is optional. Liu Bei counts as defeated when his HP is gone or when he leaves the map at baidi_road (`retreat leave true`).
  - **Lose:** player dead; sunset timer 960 s; wu_camp captured.
  - **intro (3 short paragraphs):** "Liu Bei marches to avenge his brother. His camps run through the forest for seven hundred li." / "Lu Xun has said no for eight months. The pine is dry, the wind is in the east, and the torches are ready." / "Light the camps from the windward end. Let the fire do the work of ten thousand men."
  - **outro_win:** "The fire ran west through the pines and did not stop. Over forty camps burned. The king of Shu left his armour smoking behind him and fled to Baidi." / "Lu Xun did not give chase. Wei was watching from the north, and Wu needed her strength for another day." / "In the long autumn that followed, Wu and Shu made peace, for both knew who had gained from the war."
  - **outro_lose:** "The wind died with the sun. Half of the camps stood, and the torch teams lay in the ash." / "Liu Bei's host closed up behind its stockades, and the Wu army fell back toward the river." / "Lu Xun would have to wait again, and this time his officers did not forgive him."
  - **rewards:** {gold 1800, xp 1400, unlock_heroes [lu_xun, zhurong, meng_huo], unlock_campaigns [wuzhang]}; **par** {time 780, kos 460}.
- **Difficulty notes:** Versus Dingjun (8): about 780 soldiers in total (380 at start plus waves), a bigger crowd than any earlier map, five named Shu officers including a boss with level 2.1, and three tasks at once (escort, clear, survive). New threats: friendly fire from the burning camps, an ambush from two valleys at once, and a wind shift that turns the fire toward the player. Teaching: the first 90 seconds are a safe version of the whole loop. Lu Xun states the wind, the first test charge (y_test) fails in front of the player so that the archers' positions are learned, the torch team walks a short 65 m route to camp_east, and the HUD arrow plus the morale bar move as soon as the first camp burns. The bait hint at y_bait ("look north") and the visible birds above valley_n warn of the ambush before it comes.
- **Music:** hot and heavy at first: a low erhu drone, bowed bass, frame drum on every fourth beat, a thin xiao flute for Liu Bei's theme. Fires add bronze bianzhong strikes and guzheng tremolo. Intensity curve: start 0.25; y_fire1 0.5; y_ambush 0.8 (fast frame drums, brass-like horns); y_dusk 0.7 (slower, red, long strings); y_maze 0.35 (hushed, chimes, no drums); y_west 0.85; y_burnt 1.0 (full drums, erhu lament over the fire); y_flee 1.0; y_end 0.2 (single guqin and erhu). All original.

---

## 10. Rain over Shangfang Valley 五丈原 [wuzhang]
- **Meta:** 234, autumn (8th lunar month, about September to October). Wuzhang Plains (五丈原), Qishan County, Baoji, Shaanxi, on the south bank of the Wei River at the foot of the Qinling Mountains; Shangfang Valley (上方谷, also Gourd Valley) is a place of the novel. Evening to stormy night, then a rain-washed pre-dawn. Difficulty 10 (final and hardest). Protagonist kingdom: shu. Playable kingdoms: shu (campaign), any unlocked hero may be picked. default_heroes: [zhuge_liang]. Unlock after victory: none (unlocks the free-battle options: all maps and the hard difficulty tier); unlock_campaigns: none (it is the last campaign). Music mood: cold, patient, then thunder and requiem; track `bgm_wuzhang`, ambience `amb_wuzhang` (loess wind, crickets, camp drums, later rain and thunder). Estimated play time: 15 minutes (range 13-18).
- **History in short:**
  1. [history] In 234 Zhuge Liang led the fifth Northern Expedition (more than 60,000 men) out of Xie Valley and camped south of the Wei River near Wuzhang Plains. Fearing his long supply line, he had his men farm the south bank and forbade them to take civilians' crops; wooden oxen and flowing horses moved grain.
  2. [history] Sima Yi crossed the river and camped with the water at his back. The Wei court (Cao Rui) ordered him to avoid battle. The standoff lasted more than 100 days. Guo Huai warned against letting Shu take the plain and saw a night attack coming.
  3. [history, annotation tradition] Zhuge Liang sent Sima Yi a gift of women's ornaments to shame him into fighting; Sima Yi stayed behind his walls. This is not in the main text of the Sanguozhi but in later annotation and retellings. [history, Wei shi Chunqiu via Pei Songzhi] Sima Yi asked a Shu envoy about Zhuge Liang's sleep, meals and workload and concluded he would not last long.
  4. [history] In the eighth month Zhuge Liang died in the camp at 54. The army withdrew under Yang Yi and Jiang Wei with Wei Yan as rear guard; the death was kept secret. Jiang Wei turned the banners and beat the drums, so Sima Yi held back. He later walked the empty camps and called Zhuge Liang a talent of the realm. The saying "a dead Zhuge frightens a living Zhongda" is recorded [history, Han Jin Chunqiu].
  5. [novel, ch. 103] Zhuge Liang has Ma Dai fill Gourd (Shangfang) Valley with straw, wood and buried mines, and has Wei Yan bait the Wei army while Gao Xiang's wooden oxen and flowing horses are captured on purpose. Sima Yi, told by released prisoners that the grain is in the valley, enters with Sima Shi and Sima Zhao. The mouth is sealed, torches and mines turn the valley into an inferno, and a sudden storm puts the fire out. Zhang Hu and Yue Chen meet Sima Yi at the exit. Zhuge Liang sighs: "Human proposes; God disposes."
  6. [novel, ch. 104] Zhuge Liang dies at Wuzhang in the eighth month at 54. He asks for no mourning, a coffer with seven grains of rice in the mouth, a slow retreat, and a carved wooden image of himself in a small carriage. Sima Yi sees the carriage and banner, flees and asks "Have I still a head?". The Shu rear guard is a thousand soldiers.
  - **Game changes:** (a) The 100-day standoff becomes one evening. (b) Shangfang Valley is placed next to the plateau; its real site is not recorded (the novel puts it near Qishan). (c) The player is Zhuge Liang as a fighter with the Fan [invented]; in the novel he watches from a hill. (d) Sima Yi cannot be killed in the valley: he has an HP floor (the "Heaven's Lock") so that the novel's rain (a [novel] event) can happen on cue; the lock is shown on the HUD so players never feel cheated. (e) Zhang Hu and Yue Chen (sons of Zhang Liao and Yue Jin; from memory, not checked in my opened pages) arrive as the novel says. (f) The death and the statue are one epilogue of the same night; historically the withdrawal took days. (g) Wei Yan's revolt and Yang Yi are mentioned only in the outro; Wei Yan is an ally and survives the campaign. (h) The Qishan feint of the novel is dropped.
- **Map:**
  - theme `canyon`; size [240, 200] (x -120..120, z -100..100); seed 234; sky default (`canyon`); time `dusk` at start, later `night`, `dawn` by events.
  - sun at start {elev 9, azim -80, color "#ff9d57", energy 2.3}; fog {density 0.0016, color "#8d6a55"} with dust haze. Storm look (after y_rain) fog {density 0.012, color "#1b2433"}, no sun, lightning flashes (view only).
  - weather: `clear` at start; `rain` after y_rain (ground wet 0.85, `slick` 0.08).
  - music `bgm_wuzhang`; ambience `amb_wuzhang`.
  - ground layers: dry_loess (yellow, base), packed_earth (roads, camps), scrub_grass (patch), mud (rises with rain), ash (valley floor after the fire).
  - terrain: cliffs side w {height 22, inset 4, terraces 3} (the plateau edge); ridge s {height 220, dist 40} (Qinling); ridge e {height 120, dist 50}; hills {amp 0.9}; mound {pos [68,-50], radius 5, height 6} carrying the beacon. The Wei River flows outside the north edge (water river path [[-160,-122],[0,-118],[160,-124]], width 44, flow [1,0]), scenery only, and the far bank is a ridge n {height 80, dist 70}.
  - roads: main road [[-80,24],[-60,12],[-20,10],[12,10],[38,10],[80,10]] width 10 (the convoy way, the valley way); north road [[-60,12],[-46,-38],[-20,-50],[0,-50]] width 8; south road [[-20,10],[-12,56]] width 6; ridge road [[-20,10],[-8,-30],[26,-36],[48,-46],[68,-44]] width 6 (it runs around the west end of the valley's north wall); Wei bridge road [[0,-82],[26,-96]] width 8.
  - walls (style `palisade` for camps, `stone` for the valley, thick 4, height 12 for valley walls):
    - shu_camp ring [[-116,6],[-80,6],[-80,42],[-116,42],[-116,6]]; gate `gate_shu_e` (at 0.375, great, open); west side is cliff.
    - wei_camp ring [[-16,-82],[16,-82],[16,-50],[-16,-50],[-16,-82]]; gates `wei_gate_s` (at 0.625, great, open), `wei_gate_n` (at 0.125, town, open).
    - valley north wall [[6,-24],[24,-12],[38,2],[50,-14],[60,-24],[84,-26],[102,-20],[110,2],[120,2]] (stone).
    - valley south wall [[6,44],[24,30],[38,18],[50,36],[60,44],[84,46],[102,40],[110,18],[120,18]] (stone).
    - mouth seal wall [[38,2],[38,18]], gate `gate_mouth` (at 0.5, great = 10 m passage, open until y_seal).
    - rear seal wall [[110,2],[110,18]], gate `gate_rear` (at 0.5, town, open until y_seal). Behind it (x 110..120) lies a closed 10 x 16 m pocket that Ma Dai holds; it is not an exit.
  - water: none inside (the river is outside); during the storm, shallow `puddle` decals only (view).
  - props: `bush` (scrub) 120, `dead` 40, `boulder` 50 and `rock_cluster` 20 on the terraces and the bowl rim, `crops` 6 patches at [-70,50], [-58,64], [-84,60], [-46,72], [-30,80], [-96,70] (Shu tuntian fields [history]); tents inside both camps (Shu 14, Wei 18) and `banner_pole` at the three flag posts; `cart` and `wagon` 8 at the depot (wooden oxen and flowing horses; mark them with `cart`); `haystack` 18 and `log` 30 across the bowl floor (the kindling), seven `lantern_post` along the valley road at x 44..92 (the seven star lamps [novel]); `barricade` 10 across the field; `shields` and `spears` 6 at the mouth.
  - landmarks (id, [x,z], radius, use):
    - `shu_camp` [-98,24] r18: base, player's home; `command_tent` [-106,24] r6 (`tent_big`, final `reach`); `zl_carriage` `cart` [-84,32]: Zhuge Liang's small carriage (the statue rides in it in the epilogue, spoken only).
    - `flag_n` [-46,-38], `flag_s` [-12,56], `flag_m` [26,-34] r6: star flag posts (captured by standing inside).
    - `wei_camp_n` [0,-66] r16: Wei forward camp, Sima Yi starts here in y_bait; `pontoon` `boat_bridge` [26,-96]: Wei reinforcements arrive here.
    - `field_mid` [-24,10] r25: `enter` trigger for the counterattack.
    - `seal_mouth` [38,10] r8, `seal_rear` [115,10] r5: seal bases; `valley_bowl` [80,10] r26: lure area; `depot` [80,10] r10: grain depot (haystacks, carts); `signal_hill` [68,-42] r7: `reach` area at the foot of `beacon_hill` (beacon landmark at [68,-50]).
    - `south_gully` [24,92] r10: where Wei cavalry arrive in y_flag_s.
- **ASCII sketch** (x across, z down; 4 m per column, 6.67 m per row):
```
    -120 -100  -80  -60  -40  -20   0   20   40   60   80   100  120
      +----+----+----+----+----+----+----+----+----+----+----+----+
-100 |                                   .P                       |
     |                                ....Z                       |
     |                          NNNNNNNNN                         |
 -80 |                          N       N                         |
     |                          N b  a  N                         |
     |                          N   n   N                         |
 -60 |                         GN Y     N                         |
     |                       ...NNNNNNNNN            H            |
     |                   .....              ..........            |
 -40 |                  f.            ....f..                     |
     |                 ..        ......                           |
     |                 .         .   ##           ############    |
 -20 |                ..        ..     ###      ##           ##   |
     |                .         .        ###   ##             #   |
     |               w.        ..          ## ##              ##  |
   0 | CCCCCCCCCC    .         .             |                 ##M|
     | C        C   ..........x..............m..........D      |r |
     | C        C ...          .           J |                 ###|
  20 | C T      CS             .           ####               ##  |
     | C       cC              ..        ##    #              #   |
     | C        C               .     ###       ##           ##   |
  40 | CCCCCCCCCC               .    ##          #############    |
     |                          .                                 |
     |                           f                                |
  60 |                                                            |
     |                                                            |
     |                                                            |
  80 |                                                            |
     |                                    v                       |
 100 |                                                            |
      +----+----+----+----+----+----+----+----+----+----+----+----+
    -120 -100  -80  -60  -40  -20   0   20   40   60   80   100  120
```
  Legend: C Wuzhang Camp ring (palisade; west is cliff); S start [-76,24] facing east at the east gate; T command tent; c Zhuge Liang's carriage; w Wei Yan [-60,-6]; f the three star flag posts; N Wei Forward Camp ring; n camp centre; Y Sima Yi arrival [0,-62]; a, b Sima Shi, Sima Zhao arrival [6,-72], [-6,-72]; G Guo Huai arrival [-20,-56]; P pontoon bridge [26,-96]; Z Zhang Hu and Yue Chen arrival [26,-90]; v Wei cavalry arrival at the south gully [24,92]; x `field_mid` [-24,10]; # valley stone walls (the funnel arms narrow to the 16 m neck at x = 38); m mouth seal [38,10] (| is the wall with the gate); D depot [80,10]; M Ma Dai in the rear pocket [116,10]; r rear seal [115,10] (the | at x 110 is the rear gate wall); J Jiang Wei arrival in the funnel [28,18]; H beacon hill [68,-50] (reach area just south of it); . roads. The Wei River lies beyond the north edge, the Qinling ridge beyond the south edge.
- **Start:** pos [-76,24], yaw 90. **Soldiers:** enemy 340 at start (plus about 420 from waves), ally 110 at start (plus about 100 from waves), mix enemy {spear 0.46, sword 0.26, archer 0.22, captain 0.06}, mix ally {spear 0.44, sword 0.30, archer 0.20, captain 0.06}.
- **Bases:**

| id | name | pos | radius | owner | captain |
|---|---|---|---|---|---|
| shu_camp | Wuzhang Camp 五丈原營 | [-98,24] | 18 | player | false |
| flag_n | North Star Post | [-46,-38] | 6 | neutral | false |
| flag_s | South Star Post | [-12,56] | 6 | neutral | false |
| flag_m | Mouth Star Post | [26,-34] | 6 | neutral | false |
| wei_camp_n | Wei Forward Camp | [0,-66] | 16 | enemy | true |
| depot | Grain Depot (bait) | [80,10] | 10 | player | false |
| seal_mouth | Mouth Seal | [38,10] | 8 | player | false |
| seal_rear | Rear Seal | [115,10] | 5 | player | false |

  Seal bases count for `base_lost` only between o_lure and o_hold (see Lose). The depot may be captured by Wei without any effect: it is the bait.
- **Officers:** (levels 1.9-2.2; at most 6 in view: in the valley fight Sima Yi, Sima Shi, Sima Zhao inside, Zhang Hu and Yue Chen outside, Jiang Wei at the seal.)

| id | hero id or generic | team | pos | level | ai | boss | arrive | lines (taunt / low / defeat) |
|---|---|---|---|---|---|---|---|---|
| sima_yi | hero sima_yi (goal depot; hp_floor 0.35 until y_rain, then 0.20) | enemy | [0,-62] | 2.2 | tactician | true | event (y_bait) | "Patience wins. Zhuge Liang cannot outlast me." / "Not yet. Heaven is still with me." / "Enough. Back behind the walls; I live to wait another day." |
| sima_shi | generic {name "Sima Shi 司馬師", look "26 years old, cold eyes, black-and-silver armour", weapon "long straight sword"} | enemy | [6,-72] | 2.0 | duelist (goal depot, follows sima_yi) | false | event (y_bait) | "Father, stay behind me." / "Shield my father!" / "Go... father, go." |
| sima_zhao | generic {name "Sima Zhao 司馬昭", look "23 years old, broad shoulders, black lacquer armour, purple tassel", weapon "iron-bound spear"} | enemy | [-6,-72] | 1.9 | charger (goal depot) | false | event (y_bait) | "Open the road for the Marshal!" / "I will not fall in a ditch." / "Brother... the road." |
| guo_huai | generic {name "Guo Huai 郭淮", look "stern governor, grey armour, tall crested helm", weapon "broad polearm (pudao)"} | enemy | [-20,-56] | 2.1 | tactician | false | event (y_flag_n) | "Shu banners on my river. Not one step more." / "Hold the line, hold!" / "The Marshal... will hear of this." |
| zhang_hu | generic {name "Zhang Hu 張虎", look "young Wei general, bright grey armour, blue sash", weapon "twin-edged spear"} | enemy | [26,-90] | 2.0 | charger | false | event (y_seal) | "Break the seal!" / "More men to the gate!" / "I could not reach him." |
| yue_chen | generic {name "Yue Chen 樂綝", look "young Wei general, bronze armour, red scarf", weapon "recurve bow and long knife"} | enemy | [26,-90] | 1.9 | ranger | false | event (y_seal) | "Volleys at the mouth!" / "Cover the Marshal!" / "I... failed him." |
| wei_yan | generic {name "Wei Yan 魏延", look "tall, red-faced, dark red armour, plumed helm", weapon "heavy broadsword"} | ally | [-60,-6] | 2.0 | duelist | false | start | "Sima Yi! Come out and fight!" / "Hold... for the Chancellor!" / "I am not finished." |
| ma_dai | generic {name "Ma Dai 馬岱", look "lean rider, brown-gold armour, white sash", weapon "iron lance"} | ally | [116,10] | 2.0 | guardian (goal seal_rear) | false | start | "The rear holds." / "Bows ready!" / "Chancellor... the gate." |
| gao_xiang | generic {name "Gao Xiang 高翔", look "supply officer, plain brown robe, leather cap", weapon "short sword"} | ally | [-80,24] | 1.2 | coward (escort route) | false | event (y_convoy) | "Oxen on the road!" / "Keep the carts moving!" / "The grain... the grain..." |
| jiang_wei | generic {name "Jiang Wei 姜維", look "young, bright silver-green armour, red scarf", weapon "long spear"} | ally | [28,18] | 2.0 | guardian (goal seal_mouth) | false | event (y_seal) | "For the Chancellor!" / "Hold the line!" / "Do not... open the gate." |

- **Objectives (7):**

| id | text | type | target | count | time | main | after |
|---|---|---|---|---|---|---|---|
| o_flags | Raise the three star flags (north, south, mouth) | capture | flag_n, flag_s, flag_m | 3 | 0 | true | [] |
| o_convoy | Escort Gao Xiang's wooden oxen to the grain depot | escort | gao_xiang (dest depot) | 0 | 0 | true | [o_flags] |
| o_lure | Lure Sima Yi into Shangfang Valley | reach | valley_bowl (who sima_yi) | 0 | 0 | true | [o_convoy] |
| o_signal | Climb Beacon Hill and light the signal | reach | signal_hill | 0 | 0 | true | [o_lure] |
| o_hold | Hold the seals while the valley burns | defend_base | seal_mouth (seal_rear is held by Ma Dai) | 0 | 90 | true | [o_signal] |
| o_return | Survive the storm and return to the Wuzhang camp | reach | command_tent | 0 | 0 | true | [o_hold] |
| o_last | Hold the camp through the last night | survive | player (area shu_camp) | 0 | 45 | true | [o_return] |

- **Lose conditions:** `player_dead`; `timer` 1200 s (the night ends before the work is done); `base_lost` target `seal_mouth` with `from o_lure, until o_hold`; `base_lost` target `seal_rear` with `from o_lure, until o_hold`. There is no loss for Wei Yan or Gao Xiang: if Gao Xiang dies, a reserve convoy spawns at the plateau gate after 20 s (twice at most); the lure works through the bait depot and not through Wei Yan.
- **Events (14):**

| id | when | once | do | dialogue lines |
|---|---|---|---|---|
| w_start | {type: start} | true | music {bgm_wuzhang, 0.25}; timer {id night, time 1200, text "The night"}; camera {pan to wei_camp_n then to valley_bowl, time 6} | Jiang Wei: "A hundred days, Chancellor. Sima Yi will not leave his camp."<br>Zhuge Liang: "He fears fire and he fears me. So I will give him a reason to be brave."<br>Zhuge Liang: "Raise the star flags on three posts. In the dark they will mark our road."<br>Wei Yan: "Give me five hundred men and a clear road. I will drag him out by the beard." |
| w_taunt | {type: time, t: 45} | true | spawn_wave {team 1, pos [-14,-44], count 50, order attack flag_n}; HUD message "Wei sally: the women's gift [history, annotation tradition]" | Herald: "Sima Yi! The Chancellor sends silk and rouge, since you will not fight!"<br>Sima Yi: "堅壁不戰。Let them laugh. Shut gates, full bellies, patience."<br>Sima Shi: "Father, the men are angry. One more insult and they will charge." |
| w_flag_n | {type: base_captured, id: flag_n} | true | spawn_officer guo_huai; spawn_wave {team 1, pos [-20,-56], count 40, order attack flag_n} | Guo Huai: "Shu banners on the north post! Cut them down before the lamps are lit!" |
| w_flag_s | {type: base_captured, id: flag_s} | true | spawn_wave {team 1, pos [24,92], count 50 (cavalry look), order attack flag_s} | Wei Cavalry Captain: "Horsemen from the south gully! Ride them down before they reach the road!" |
| w_convoy | {type: objective, id: o_flags} | true | spawn_officer gao_xiang + spawn_wave {team 0, pos [-80,24], count 6 (carts), order follow gao_xiang}; spawn_wave {team 1, pos [-20,-30], count 70, order attack gao_xiang, delay 25}; music {0.45} | Zhuge Liang: "The road is lit. Gao Xiang, take the grain to the valley. Slowly, so they can see."<br>Gao Xiang: "Wooden oxen are slow, Chancellor, and Wei hunters are fast. We need an escort."<br>Zhuge Liang: "You will have one. Stay close to me and keep the oxen moving."<br>Wei Scout: "Grain carts on the valley road! Tell Marshal Sima at once!" |
| w_bait | {type: objective, id: o_convoy} | true | spawn_officer sima_yi, sima_shi, sima_zhao; spawn_wave {team 1, pos [0,-62], count 120, order follow sima_yi}; camera {peek to wei_camp_n, time 3}; music {0.6} | Wei Yan: "Sima Yi! Shu grain rolls past your nose while you sit behind earth walls!"<br>Sima Yi: "Grain in a valley with few guards. Prisoners talk. Sons, we ride tonight."<br>Sima Zhao: "Father, a valley with one narrow mouth is a trap."<br>Sima Yi: "Only if someone shuts the mouth. Ride fast."<br>Zhuge Liang: "He comes. Jiang Wei, the mouth. Ma Dai, the rear. No one moves until I say." |
| w_seal | {type: objective, id: o_lure} | true | open_gate {gate_mouth, open false}; open_gate {gate_rear, open false}; spawn_officer jiang_wei + spawn_wave {team 0, pos [28,18], count 60, order defend seal_mouth}; spawn_officer zhang_hu, spawn_officer yue_chen + spawn_wave {team 1, pos [26,-90], count 110, order attack seal_mouth}; weather {time night, sun off, fog {density 0.004, color "#101826"}, fade 20}; camera {pan to seal_mouth, time 3}; music {0.75} | Ma Dai: "Rear gate shut and barred, Chancellor. Nothing leaves by this road."<br>Jiang Wei: "The mouth is shut! The Wei column is inside the valley!"<br>Zhang Hu: "That is Zhuge Liang's work! Break the seal, Sima Yi is inside!"<br>Zhuge Liang: "To Beacon Hill. When the signal burns, the valley burns." |
| w_fire | {type: objective, id: o_signal} | true | fire_attack {pos [80,10], radius 27, spread 5, dps 14, duration 90, blasts [[64,0],[72,22],[84,-6],[92,28],[100,10]], ignition [[60,-10],[60,30],[80,-18],[80,38],[100,-8],[100,28]]}; morale {team 1, delta -0.25}; camera {shake}; music {1.0} | Zhuge Liang: "舉火！ Light it!"<br>Sima Yi: "Fire! My sons, to me. If this is the end, we end it together."<br>Sima Shi: "Father! The walls are stone, and the flames are in front of us!" |
| w_floor | {type: hp_below, id: sima_yi, pct: 0.45} | true | morale {team 1, delta -0.1}; spawn_wave {team 0, pos [28,18], count 30, order defend seal_mouth} | Sima Yi: "Cunning, too cunning... Shields up! Keep the shields up, and pray!" |
| w_rain | {type: objective, id: o_hold} | true | weather {kind rain, fog {density 0.012, color "#1b2433"}, slick 0.08, fade 4}; fire_attack {stop}; open_gate {gate_mouth, open true}; open_gate {gate_rear, open true}; retreat {id sima_yi, to pontoon, speed 1.2, leave true} (also sima_shi, sima_zhao); spawn_wave {team 1, pos [26,-90], count 90, order attack player}; music {0.9, thunder} | Zhuge Liang: "Thunder? No... rain. Rain, out of a clear autumn night."<br>Zhuge Liang: "謀事在人，成事在天。 I planned it. Heaven decided otherwise."<br>Sima Yi: "Heaven laughs on my side tonight. Out! Out through the mouth!"<br>Yue Chen: "The seal is cracked! Get the Marshal out!" |
| w_counter | {type: enter, area: field_mid} | true | spawn_wave {team 1, pos [-24,-44], count 110, order attack player}; spawn_wave {team 1, pos [-24,60], count 60, order attack player} | Guo Huai: "The road to their camp is mine. Not a Shu soldier walks west tonight." |
| w_help | {type: hp_below, id: player, pct: 0.25} | true | spawn_wave {team 0, pos 20 m west of the player, count 40, order defend player} | Jiang Wei: "Chancellor, behind me! I will clear your road home!" |
| w_tent | {type: objective, id: o_return} | true | weather {kind rain, thinning to drizzle, fade 20}; music {0.4, requiem}; camera {cinematic, lock_input false}; retreat {team 0 allies, to [-116,10], speed 0.6, delay 20}; spawn_wave {team 1, pos [-30,-20], count 30, order attack command_tent, delay 15} | Zhuge Liang: "The star is low tonight. Jiang Wei, come close. I must be brief."<br>Zhuge Liang: "Wear no mourning. Keep the drums quiet. Carry me home slowly, and in order."<br>Zhuge Liang: "Make a statue of me, seated, with the fan. Put it in the carriage."<br>Jiang Wei: "I will, Chancellor. The army will leave as if you still commanded it." |
| w_end | {type: objective, id: o_last} | true | camera {cinematic, lock_input true, fade to black 3 s, then dawn pan to zl_carriage, time 16}; weather {kind clear, time dawn, fade 12}; retreat {team 1, to [0,-50], speed 1.0, delay 8}; music {0.3, guqin and erhu} | Wei Scout: "The carriage! The banner! Zhuge Liang rides with them, alive!"<br>Sima Yi: "Alive? Back! Back! ... Is my head still on my neck?"<br>Narrator: "死諸葛走生仲達。 The dead Zhuge makes the living Zhongda run." |

  Dialogue count: 39 lines (4 + 3 + 1 + 1 + 4 + 5 + 4 + 3 + 1 + 4 + 1 + 1 + 4 + 3). Four lines carry Chinese (堅壁不戰, 舉火, 謀事在人，成事在天, 死諸葛走生仲達); the second last is the novel's famous line [novel, ch. 103], the last is the recorded saying [history, Han Jin Chunqiu]; all other wording is original.

- **Unique gameplay idea: The Valley Trap and Heaven's Rain.**
  - **Six phases in one night:**
    1. Star flags and convoy (evening). The player moves on a triangle, [-76,24] to flag_n to flag_s to flag_m (about 280 m), then guides the convoy [[-80,26],[-60,12],[-20,10],[12,10],[38,10],[60,10],[80,10]] at 3 m/s. Wei raiders hit the convoy at the field and the flag posts give Wei a reason to move.
    2. Lure. Sima Yi's column (`goal depot`) marches from the Wei camp to the depot; he walks at 80% speed and fights only enemies within 10 m. When he steps inside `valley_bowl` (reach with `who sima_yi`) o_lure completes. Fallback: if o_lure is not complete 150 s after y_bait, Sima Yi's `goal` speed rises to 120% so that he cannot stall on the way.
    3. Seal (y_seal). Both gates close; Jiang Wei holds the mouth with 60 soldiers; Zhang Hu and Yue Chen attack from outside with 110 soldiers; the trapped Wei column (about 150 soldiers inside plus the three Sima officers and 30 guards) attacks the seals from the inside. Seal integrity is the capture-progress bar of each seal; at 100% enemy progress the seal base is lost.
    4. Beacon and fire (y_fire, 90 s). The player runs about 140 m (20 s) from the mouth around the west end of the north wall to the beacon hill (`signal_hill`), and the same way back to help at the seal. The fire lights six ignition points, spreads at 5 m/s across the bowl (radius 27 around [80,10]) and hits everyone inside: soldiers 14 HP/s, officers 2.5% of max HP per second, five mine blasts of 60 damage in a 6 m radius that go off when the fire reaches them. The Shu depot and its carts burn; Ma Dai's pocket (x 110..120) is outside the fire (radius 27 reaches x 107). The HUD shows a 90 s "Valley burning" timer, both seal bars, and the Wei column count.
    5. Heaven's Rain (y_rain). Sima Yi has the "Heaven's Lock" (`hp_floor 0.35`): a chain icon on his HUD bar. He cannot be killed in the valley. Fire and blows can drive him to the floor (HP 35%); then y_floor fires at 45% and the Wei officers shout. After 90 s the rain begins: the fire is put out, the mines fail, the gates burst open, Wei relief rushes the mouth, Sima Yi (floor now 0.20) and his sons retreat to the pontoon bridge. This is the novel's turn and cannot be won against; it is designed so that the player has done everything right.
    6. Storm run and last night (y_counter, y_help, y_tent, y_end). The player must run from the mouth to the Wuzhang camp (about 140 m), through the rain (all movement -8%) and past Guo Huai's counterattack at `field_mid`. At the tent, o_last asks the player to hold 45 s while the army starts its secret withdrawal, then the epilogue plays (see Win).
  - **HUD:** top bar "Wei column in the valley: N" (counts down); two seal bars; Sima Yi's bar with a chain icon and an "Heaven's Lock" label; the rain gauge hidden (a surprise); the "Valley burning" timer; after the rain, a message "Survive: return to camp".
  - **AI:** Wei columns follow their goal; inside the bowl panicked soldiers run toward the seals; Wei Yan (duelist) fights near the plateau until y_bait and then falls back to the funnel; Ma Dai holds the pocket and replaces losses from his reserve (20 soldiers); Jiang Wei (guardian) never leaves the mouth.
  - **Engine requests (4):**
    1. Engine request: officer fields `goal` (base id) and `hp_floor` (fraction; the HUD draws a chain icon at the floor). `hp_floor` can be changed by a `weather`-linked event (y_rain sets it to 0.20).
    2. Engine request: `reach.who` (an officer id) and `enter.who`, so that objectives and events can be triggered by an enemy officer.
    3. Engine request: lose entries with `from` and `until` (objective ids), and `survive.area`.
    4. Engine request: `fire_attack` params `ignition`, `blasts`, `stop`, officer hazard in percent of max HP, plus `weather` params `time`, `sun`, `fog`, `slick`, `fade`; camera modes `cinematic` (with `lock_input`) and `fade`; the result screen waits for running `do` entries (max 40 s).
- **Win / lose / ending:**
  - **Win:** all seven main objectives complete: the star flags raised, the convoy delivered, Sima Yi lured into the bowl, the signal lit, the seals held for 90 s, the player back at the command tent, and the last night survived. Sima Yi escapes by script; the win means the trap was set and sprung and the player lived to the epilogue. After o_last the epilogue (w_end) plays and the result screen follows.
  - **Lose:** player dead; either seal captured between o_lure and o_hold (the trap fails and Sima Yi walks out); timer 1200 s.
  - **intro (3 short paragraphs):** "A hundred days at Wuzhang. Sima Yi sits behind his walls and waits for a sick man to die." / "Zhuge Liang has one more plan: a valley with a narrow mouth, dry straw, and a patient fire." / "Lure the Marshal in. Seal the gates. Light the valley. And be ready, for heaven keeps its own counsel."
  - **outro_win:** "The valley burned, and then the rain came. Sima Yi lived, and the Marshal went home and said less about Shu than before." / "In the eighth month the Chancellor died at Wuzhang. A carved image sat in his carriage, and the Wei army ran from a dead man." / "The Shu army marched home in good order. Wei Yan's anger and Yang Yi's pride would end badly, but that is another story. Here the long road ends in rain, and in quiet."
  - **outro_lose:** "The gates gave way, and the fire went out with the Wei column still alive on the other side." / "Sima Yi walked out of the valley and into history. The army of Shu was far from home, and the autumn was cold." / "Zhuge Liang watched the rain begin, and did not smile."
  - **rewards:** {gold 2600, xp 2200, unlock_heroes [], unlock_campaigns []} (unlocks free-battle options: all maps and the hard difficulty tier); **par** {time 960, kos 520}. Rank S needs: both seals above 50% integrity at all times, kos at least 520, time at most 960 s.
- **Difficulty notes:** Versus Yiling (9): two fronts (inside and outside the seals), an unkillable boss with a clock (90 s of fire, then rain), more officers (six Wei officers, Sima Yi at 2.2) and about 760 Wei soldiers. The player hero is fragile (Zhuge Liang: HP 100, slow, summoner), so allies carry the line and the player must choose when to be at the seal and when at the beacon. The aftermath adds a storm run with a 140 m dash and a last defence. Teaching: w_start names the whole plan in three lines; the first flag post (about 85 m away) shows the capture loop with only light resistance; Guo Huai's picket at flag_n teaches that Wei reacts to what the player lights; the convoy event teaches escort and the funnel; the seal bars and the beacon route are shown by the camera pans in w_start and w_seal. The "Heaven's Lock" label tells players before the fire that Sima Yi cannot be killed, so the rain is a payoff and not a trick.
- **Music:** cold and patient: guqin ostinato, low strings, a single war drum for the standoff; shakuhachi-like bamboo flute is avoided, a xiao and a muted horn carry Sima Yi's wolf-gaze motif (descending minor third). The fire adds taiko-style drums and a harsh bowed erhu; the rain brings thunder, a held string chord and the guqin theme in a lower key; the epilogue is a requiem for solo erhu with soft low voices. Intensity curve: start 0.25; w_convoy 0.45; w_bait 0.6; w_seal 0.75; w_fire 1.0; w_rain 0.9 (drops to 0.5 in 8 s); w_counter 0.8; w_tent 0.4; w_end 0.3 (fades to silence with rain). All original.

---


---

## Sources

Merged and de-duplicated from the five campaign authors. Each line says what the page supported.

Opened and read:
- https://en.wikipedia.org/wiki/Yellow_Turban_Rebellion
- https://en.wikipedia.org/wiki/Huangfu_Song
- https://baike.baidu.com/en/item/Huangfu%20Song/16386
- https://en.wikisource.org/wiki/Translation:Romance_of_the_Three_Kingdoms/Chapter_1
- https://en.wikisource.org/wiki/Translation:Romance_of_the_Three_Kingdoms/Chapter_2
- https://en.wikisource.org/wiki/Translation:Romance_of_the_Three_Kingdoms/Chapter_5
- https://kongming.net/threekingdoms/5
- https://en.wikipedia.org/wiki/Hua_Xiong
- https://en.wikipedia.org/wiki/Campaign_against_Dong_Zhuo
- https://en.wikipedia.org/wiki/Sishui_Pass (the Hulao Pass article)
- https://threekingdomsodyssey.com/en/events/7
Seen in search results only (not opened):
- https://baike.baidu.com/en/item/Hulao%20Pass/1472600
- https://grokipedia.com/page/Hulao_Pass
- https://baike.baidu.com/en/item/Slaying%20Hua%20Xiong%20with%20Wine%20Still%20Warm/1519267
- https://kongming.net/threekingdoms/1
- https://threekingdoms.fandom.com/wiki/Three_sworn_brothers_duel_L%C3%BC_Bu
Opened pages (full text read through the fetch tool):
- https://en.wikipedia.org/wiki/Battle_of_Guandu
- https://en.wikipedia.org/wiki/Battle_of_Boma
- https://en.wikipedia.org/wiki/Chunyu_Qiong
- https://en.wikipedia.org/wiki/Yuan_Shao
- https://sengoku3d.com/en/battles/guandu/
- https://suaveg.com/wuchao-raid-defeat-yuanshao-sgyy/
- https://suaveg.com/battle-of-baima-sgyy/
- https://3konline.samkok911.com/2019/03/chapter-30-shunning-advice-yuan-shao.html
- https://zh.wikisource.org/wiki/%E4%B8%89%E5%9C%8B%E6%BC%94%E7%BE%A9/%E7%AC%AC030%E5%9B%9E
- https://en.wikipedia.org/wiki/Battle_of_Changban
- https://en.wikipedia.org/wiki/Cao_Chun
- https://en.wikipedia.org/wiki/Zhang_Fei
- https://en.wikipedia.org/wiki/Zhao_Yun
- https://baike.baidu.com/en/item/Zhao%20Yun's%20Rescue%20of%20His%20Lord/1425993
- https://baike.baidu.com/en/item/Changban%20Slope/1493018
- https://baike.baidu.com/en/item/Qinggang%20Sword/18972
- https://www.liquisearch.com/battle_of_changban/in_fiction
- https://zh.wikisource.org/zh-hant/%E4%B8%89%E5%9C%8B%E6%BC%94%E7%BE%A9/%E7%AC%AC042%E5%9B%9E
Seen in search results only (the tool snippets were used, not the full page; the first fetch of the Fandom page failed):
- https://threekingdoms.fandom.com/wiki/Battle_of_Guandu
- https://www.scribd.com/document/489394845/Imperial-Warlord-A-Biography-of-Cao-Cao-155-220-AD-pdf (snippet for the firewood bundles and the answer to patrols)
- https://3kingdomspodcast.com/2015/05/11/episode-037-battles-of-guandu/
- https://ctext.org/sanguo-yanyi/ch30
- https://ancientwarhistory.com/the-battle-of-changban-a-pivotal-moment-in-the-three-kingdoms-saga/
- https://www.epochtimes.com/b5/19/12/21/n11737632.htm (snippet for the barefoot welcome)
- https://zh.wikipedia.org/zh-hk/%E9%BA%8B%E5%A4%AB%E4%BA%BA (snippet: Lady Mi's death is a novel detail; the history names Lady Gan)
Repo files read (read-only) for the present game: `docs/ARCHITECTURE.md`, `docs/design.md`, `docs/MAP_KIT.md`, `docs/reports/director.md`, `docs/reports/ai.md`, `docs/INTERFACES.md`, `next/game/scripts/main.gd`, `next/game/scripts/world/world.gd`, `next/game/scripts/world/world_props.gd`, `next/game/scripts/crowd_sim.gd`, `next/game/assets/world/tex/layout.json`.
- https://en.wikipedia.org/wiki/Battle_of_Red_Cliffs (opened)
- https://en.wikipedia.org/wiki/Huang_Gai (opened)
- https://en.wikipedia.org/wiki/Zhou_Yu (opened)
- https://pastinpractice.com/articles/sekiheki (opened)
- https://threekingdoms.com/049.htm (opened; novel chapter 49)
- https://www.thenewslens.com/article/106665 (seen in search results: the east wind prayer is fiction)
- https://en.wikipedia.org/wiki/Battle_of_Tong_Pass (opened)
- https://en.wikipedia.org/wiki/Xu_Chu (opened)
- https://en.wikipedia.org/wiki/Ma_Chao (opened)
- https://threekingdoms.com/058.htm (opened; novel chapter 58)
- https://threekingdoms.com/059.htm (opened; novel chapter 59)
- https://threekingdomsodyssey.com/en/battles/307 (opened)
- https://the3kingdoms.fandom.com/wiki/Battle_of_Tong_Gate (seen in search results; novel boat account)
- https://www.ishou3.com/culture/15590/ (seen in search results; context of 馬兒不死，吾無葬地也)
- https://angelibrary.com/oldies/sango/049.html (seen in search results; Chinese text of chapter 49 with 萬事俱備，只欠東風)
Only pages that I opened with WebFetch or saw in WebSearch results.
- https://en.wikipedia.org/wiki/Battle_of_Xiaoyao_Ford (opened)
- https://zh.wikisource.org/wiki/%E4%B8%89%E5%9C%8B%E5%BF%97/%E5%8D%B717 (Sanguozhi, Zhang Liao biography; opened)
- https://zh.wikipedia.org/wiki/%E9%80%8D%E9%81%99%E6%B4%A5%E4%B9%8B%E6%88%B0 (opened)
- https://sengoku3d.com/en/battles/hefei/ (opened)
- https://threekingdoms.com/067.htm (Romance of the Three Kingdoms, chapter 67; opened)
- https://en.wikipedia.org/wiki/Gu_Li_(Han_dynasty) (seen in search results)
- https://en.wikipedia.org/wiki/Zhang_Liao (seen in search results)
- https://military-history.fandom.com/wiki/Battle_of_Xiaoyao_Ford (seen in search results)
- https://en.wikipedia.org/wiki/Battle_of_Mount_Dingjun (opened)
- https://en.wikipedia.org/wiki/Hanzhong_Campaign (opened)
- https://en.wikipedia.org/wiki/Xiahou_Yuan (opened)
- https://en.wikipedia.org/wiki/Huang_Zhong (opened)
- https://zh.wikisource.org/wiki/%E4%B8%89%E5%9C%8B%E5%BF%97/%E5%8D%B737 (Sanguozhi, Fa Zheng biography; opened)
- https://threekingdoms.com/071.htm (Romance of the Three Kingdoms, chapter 71; opened)
- https://sengoku3d.com/en/battles/dingjunshan/ (seen in search results)
- https://zh.wikipedia.org/zh-tw/%E5%AE%9A%E5%86%9B%E5%B1%B1 (seen in search results; terrain facts via the search snippet)
- https://baike.baidu.com/item/%E5%AE%9A%E8%BB%8D%E5%B1%B1/3108 (seen in search results; terrain facts via the search snippet)
- http://searchsanguo.blogspot.com/2018/04/blog-post_24.html (seen in search results)
Pages I fetched (read in full or by targeted question):
- https://en.wikipedia.org/wiki/Battle_of_Xiaoting
- https://en.wikipedia.org/wiki/Lu_Xun_(Eastern_Wu)
- https://threekingdoms.top/lu-xuns-fire-attack-at-yiling/
- https://threekingdoms.com/084.htm
- https://en.wikipedia.org/wiki/Stone_Sentinel_Maze
- https://en.wikipedia.org/wiki/Battle_of_Wuzhang_Plains
- https://threekingdoms.com/103.htm
- https://threekingdoms.com/104.htm
- https://pastinpractice.com/articles/zhuge-liang-234-wuzhang-plains-death-in-camp-sima-yi
Pages seen as search results only (title and summary, not fetched):
- https://www.imdb.com/title/tt4685962/ (episode title "Lu Xun Sets Aflame Liu Bei's Linked Camps Over 700 li")
- https://grokipedia.com/page/Battle_of_Xiaoting
- https://warexplorer.com/three-kingdoms/battles/battle-of-yiling
- https://rotk.net/chapter/84
- https://baike.baidu.com/en/item/WuZhangYuan/1435977
- https://www.trip.com/moments/detail/qishan-2746-140199585
- https://en.wikipedia.org/wiki/Wuzhang_Plains
- https://sengoku3d.com/en/battles/wuzhang/
- https://en.wikipedia.org/wiki/Repeating_crossbow
- https://baike.baidu.com/en/item/Wooden%20Ox%20and%20Gliding%20Horse/1538328
- https://threekingdoms.fandom.com/wiki/Romance_of_the_Three_Kingdoms/chapter_103
- https://threekingdoms.fandom.com/wiki/Romance_of_the_Three_Kingdoms/chapter_104

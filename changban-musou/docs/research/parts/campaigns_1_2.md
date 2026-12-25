# PART campaigns_1_2

Conventions used in both blocks (so the author and the engine read the same thing):
- Map coordinates: [x, z], x east, z south, origin at map centre. Yaw 0 faces +Z (south), 90 faces east, 180 faces north, 270 faces west.
- `owner: player` means the player side (team 0). `enemy` is team 1.
- `say(n)` in an event means: show the n dialogue lines of that row, in order, about 3.5 s each. `[H]` = history, `[N]` = novel, `[I]` = invented for the game, `[O]` = opera/folk.
- Param names inside `do` are proposals that stay inside the closed event list (say, spawn_officer, spawn_wave, open_gate, weather, music, objective_add, fire_attack, morale, camera, retreat, timer); the few params that go beyond are collected under "Engine request" in each block. `say{speaker: "hud", text}` is a HUD message. A win is checked automatically when all main objectives are done.
- A base that is the target of an objective stays inactive (not drawn, not capturable) until that objective opens. The minimap marks the targets of open objectives, so no extra marker event is needed.
- A wall archer group is a named soldier group (`wall_w`, `wall_gate`, `wall_e`). `morale{group: <name>, delta: -100}` makes that group abandon its post (removed from play).
- Sketch scale: 1 column = 4 m, rows as stated in each legend. Objects are snapped to the nearest cell, so +-2 m error is normal. Tick numbers on the borders are metres.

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

## Sources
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

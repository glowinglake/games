# PART campaigns_9_10

Two campaign briefs (9 yiling, 10 wuzhang) in the CAMPAIGN_TEMPLATE format. Facts are labelled [history], [novel], [opera/folk] or [invented]. Coordinates are [x, z] in metres: x east, z south, origin at map centre, yaw 0 faces +Z (south), yaw 90 faces +X (east), yaw 270 faces west. Every sketch cell is 4 m wide and 6.67 m tall; ticks are every 20 m.

**Event and objective parameter conventions used in both blocks** (these name the params of the closed event list; the engine owner may rename them, but the meaning must stay):
- `say {speaker, text, time}`; `music {track, intensity 0..1, fade}`; `camera {mode: pan|peek|cinematic|fade, target: id or [x,z], time, lock_input}`; `timer {id, time, text}` (HUD countdown); `morale {team, delta}` (team 1 = enemy).
- `spawn_wave {team, pos, count, mix, order: attack <id>|defend <id>|follow <id>|roam, retreat_at}`; `spawn_officer {id}` (data from the Officers table, uses its `pos`); `retreat {id or team, to, speed, leave: true|false}` (an officer that reaches `to` with `leave: true` leaves the map and counts as defeated for a `defeat` objective); `open_gate {id, open: true|false}` (false closes it).
- `weather {kind, fade, time: noon|dusk|night|dawn, sun:{elev,azim,color,energy}, fog:{density,color}, wind:[x,z], slick}` (every field optional; `slick` 0..1 = movement penalty on wet ground).
- `fire_attack {pos or base, radius, spread, dps, duration, delta, blasts, stop}` (details in each Unique gameplay idea).
- Any `do` entry may carry `delay` (seconds after the event fired). The result screen waits until all running `do` entries finish (max 40 s), so epilogue scenes play before victory.
- Objective extras: `escort` has `dest` (base id), `route`, `retry`; `survive` may have `area` (timer runs only while the player is inside); `reach` may have `who` (officer id; default is the player). Lose entries may have `from` and `until` (objective ids; the entry is active only between them).
- Officer extras: `goal` (base id the AI walks to and attacks; it fights only enemies within 10 m of its path) and `hp_floor` (fraction; the officer cannot fall below it).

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

## Sources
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

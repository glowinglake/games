# PART campaigns_3_4

Conventions used in both blocks (for the authors):
- Coordinates are [x, z] in metres, x east, z south, origin at map centre, yaw 0 faces +Z. Both maps are [240, 200]: x in [-120, 120], z in [-100, 100].
- Speaker `Player` = the hero that the player chose (HUD shows the hero name). Other speaker names are fixed. Every `say` lasts 2.5 s + 0.045 s per character.
- Level scale: campaign 3 base level 1.27, campaign 4 base level 1.40.
- `ally` means team 0 (player side), `enemy` means team 1. Where a `when` or `do` param is not in ARCHITECTURE section 6 or in `docs/reports/director.md`, it is marked (param) and is explained in the "Engine request" text of the block. Every Engine request has a fallback that uses only the existing closed lists, so the campaign still works if a request is refused.
- Chinese lines marked [novel] were checked against the text of Romance of the Three Kingdoms on zh.wikisource.org (chapters 30 and 42).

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

## Sources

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
- https://en.wikipedia.org/wiki/Battle_of_Guandu (also seen in several searches)
- https://ancientwarhistory.com/the-battle-of-changban-a-pivotal-moment-in-the-three-kingdoms-saga/
- https://www.epochtimes.com/b5/19/12/21/n11737632.htm (snippet for the barefoot welcome)
- https://zh.wikipedia.org/zh-hk/%E9%BA%8B%E5%A4%AB%E4%BA%BA (snippet: Lady Mi's death is a novel detail; the history names Lady Gan)

Repo files read (read-only) for the present game: `docs/ARCHITECTURE.md`, `docs/design.md`, `docs/MAP_KIT.md`, `docs/reports/director.md`, `docs/reports/ai.md`, `docs/INTERFACES.md`, `next/game/scripts/main.gd`, `next/game/scripts/world/world.gd`, `next/game/scripts/world/world_props.gd`, `next/game/scripts/crowd_sim.gd`, `next/game/assets/world/tex/layout.json`.

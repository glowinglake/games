# PART campaigns_7_8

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

## Sources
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

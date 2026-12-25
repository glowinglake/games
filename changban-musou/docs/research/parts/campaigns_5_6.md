# PART campaigns_5_6

Conventions for both blocks (so the author can read the events table without guessing):
- Every `do` action may carry `delay` (seconds after the event fires). This is Engine request "delay", shared by both campaigns.
- `say` {speaker, text}; the speaker "Huang Gai" (campaign 5) and "Xu Chu" (campaign 6) is the player hero, shown under the name of the chosen hero.
- `spawn_wave` {team, kind (spear|sword|archer|captain|rider), count, at [x,z], spread (m), ai (charge|hold|target:<id>)}.
- `retreat` {who (officer id or "soldiers"), team, to [x,z]}: the unit runs to `to` and is removed. A retreating officer fires `officer_dead` with `fled:true`, and that satisfies a `defeat` objective. An officer on a deck uses a small-boat fx and ignores the nav mesh (no path needed). If the engine does not do this yet, treat it as a bug report to Engine.
- `weather` {type, intensity 0..1, wind {dir [x,z] (direction the wind blows TO), speed}, ramp (s)}. `morale` {team, delta}. `music` {track, intensity}. `camera` {mode (focus|pan|shake), at or from/to, time}.
- Positions are [x,z] in metres inside the map. Yaw 180 faces north (-z).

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

## Sources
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

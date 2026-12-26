# Mir2 M2 research (spawns, monster AI, melee combat, exp, drops, pickup)

Scope: M2 = "Spawns from mongen; monsters hunt, attack, die; melee combat, exp, levels, drops, pickup".
Source root: `/Users/yinyi/tmp/mir2-delphi-src/MIR2-origin-delphi/GameOfMir/`. Server = `M2Server/` (GBK) + `Common/`, client = `MirClient/` (CP949, really GBK text).
Line numbers are the original file lines (CRLF stripped only). `INFERRED` = not read directly.
Format follows `m1-delphi-facts.md`. Wire facts already in M1 (framing, `+GOOD/+FAIL`, SM_WALK/TURN layout, TAbility, feature u32, visibility) are NOT repeated.

Scratch (outside repo, safe to delete): `/tmp/m2r/s/*.pas` (UTF-8 server+Common), `/tmp/m2r/c/*.pas` (UTF-8 client), `/tmp/m2r/geem2/` (mongen.txt, mapinfo.txt, setup.u8, Exps.ini, monitems/*.txt; raw GeeM2 files are UTF-8, NOT GBK, despite the task note), `/tmp/m2r/levelinfo.py` (port of RecalcLevelAbilitys).

Two config sources exist: Delphi compiled defaults (`M2Share.pas`) and GeeM2 `!setup.txt` / `Exps.ini` (what the data was tuned for). Both are listed where they differ. Recommendation: use GeeM2 values.

Constants (`Common/Grobal2.pas:1100-1103` and `M2Share.pas:128-129,140-176`): `RC_PLAYOBJECT=0, RC_NPC=10, RC_GUARD=11, RC_PEACENPC=15, RC_ANIMAL=50, RC_MONSTER=80`, `DEFHIT=5`, `DEFSPEED=15`. Gold item name `sSTRING_GOLDNAME='金币'` (`Grobal2.pas:1084`). Delphi `Random(n)` = integer in `[0,n)`.

---

## 1. Spawning

### 1.1 mongen file (`Envir/mongen.txt`; GeeM2 file name is lower-case `mongen.txt`, Delphi code opens `MonGen.txt`)
`TFrmDB.LoadMonGen` (`LocalDB.pas:1152-1285`). One line = one `TMonGenInfo` (`Grobal2.pas:1540-1552`). Separators: space or TAB. Lines starting with `;` or empty are skipped (`1209`). A line `loadgen <file>` pulls extra lines from `Envir/MonGen/<file>` (`1190-1200`, not used by GeeM2 INFERRED).

| col | meaning | code | notes |
|---|---|---|---|
| 1 | map name (string, e.g. `0`, `D001`) | `1216` | line is dropped unless the map exists (`1245`) |
| 2,3 | centre x, y | `1219,1222` | |
| 4 | monster name (may be `"quoted"`) | `1228` | must equal `Monster.Name` (case-insens.). Unknown name => `nRace=-1` => never spawns (`UsrEngn.pas:333-336`, `RegenMonsters` needs `nRace > 0`, `2014`) |
| 5 | range (cells) | `1231` | spawn square is `centre +- range` |
| 6 | count (max alive) | `1234` | |
| 7 | zen time in MINUTES | `1237` (`* 60 * 1000` -> ms) | `0` => entry dropped (`1244`) |
| 8 | mission gen rate, percent | `1240` | optional, default 0. Chance that a whole batch spawns clustered |
GeeM2 header comment (`mongen.txt:2`): `地图 x y name 半径 数量 时间(分) ??(%)`. Example: `0 270 625 鹿 60 70 4` = map 0, centre (270,625), range 60, 70 deer, 4 min.

### 1.2 Run loop (`UsrEngn.pas:1097-1286` `ProcessMonsters`, `1288-1300` `GetGenMonCount`, `2006-2051` `RegenMonsters`)
- `ProcessMonsters` runs when `now - dwProcessMonstersTick > ProcessMonstersTime` (`UsrEngn.pas:1394-1396`). Default 10 ms (`M2Share.pas:1744`); GeeM2 250 ms (`!setup.txt:52`).
- Regen part: every `RegenMonstersTime` (default 200 ms `M2Share.pas:1745`; GeeM2 10 ms `!setup.txt:53`) it takes the NEXT mongen entry round-robin (`m_nCurrMonGen`, `1140-1156`). One entry per pass, so a full cycle = `entries * RegenMonstersTime`.
- Entry is processed when `dwStartTick == 0` (first time) or `now - dwStartTick > zenTime` (`1158`). `zenTime` is shortened only if online users > `UserFull` (`GetZenTime`, `1100-1115`; ignore).
- Alive count = members of `CertList` that are neither `m_boDeath` nor `m_boGhost` (`1288-1300`). Wanted = `max(1, Round(max(1,count) / (nMonGenRate/10)))`; `nMonGenRate = 10` both in Delphi (`M2Share.pas:1746`) and GeeM2 (INFERRED, key `GenMonRate`, not in `!setup.txt`), so wanted = `count` (`1164-1166`).
- If `wanted > alive`: `RegenMonsters(MonGen, wanted - alive)` spawns the whole deficit at once; on success `dwStartTick = now` (`1167-1172`). So: all spawn at server start; later a dead monster is replaced only when `zenTime` has passed since the LAST regen of that entry (not since the death). Corpses (dead) already do not count.
- `RegenMonsters` (`2006-2051`): if `Random(100) < nMissionGenRate` then pick ONE centre `x = mx - range + Random(2*range+1)` (same for y) and spawn each monster at `(cx-10+Random(20), cy-10+Random(20))`; else each monster gets its own `x = mx - range + Random(2*range+1)`, `y` likewise.
- Time budget `g_dwZenLimit = 5 ms` per call (`M2Share.pas:1383`): if exceeded it stops and returns False (no `dwStartTick` update). Not needed in a TS server.
- Per-monster scheduling (`1186-1256`; `SearchViewRange` `1216`, `Run` `1221/1229`): each monster `Run` when `now - m_dwRunTick > m_nRunTime` (250 ms for TMonster, `ObjMon.pas:255`); `SearchViewRange` when `now - m_dwSearchTick > m_dwSearchTime`. With `PROCESSMONSTMODE = NEWMONSTERMODE` (`M2Share.pas:71-73`) a monster with no player in view (`m_boIsVisibleActive` false, set in `SearchViewRange`/`UpdateVisibleGay`, `ObjBase.pas:19726`) only runs every 3rd due tick (`nProcessMonsterInterval = 2`, `M2Share.pas:2202`, GeeM2 same `!setup.txt:1037`). A TS server can simply skip monsters with no player nearby.
- Dead monsters: `MakeGhost` after `dwMakeGhostTime` = 3 min (Delphi `M2Share.pas:1796`, GeeM2 `MakeGhostTime=180000`, `MakeMonGhostTime=180000`) (`ObjBase.pas:3769-3770`). The object is freed 5 min after ghosting (`UsrEngn.pas:1236-1243`, `Free` at `1240`).

### 1.3 Placement (`AddBaseObject`, `UsrEngn.pas:1819-2003`)
After construction: `m_btDirection = Random(8)` (1943), `m_boCoolEye = Random(100) < CoolEye` (1946), `MonGetRandomItems` (1951; see 6), `Initialize` (`ObjBase.pas:20095-20108`: `WAbil := Abil`, add to map).
Walkability loop (1955-1995): if `CanWalk(x,y)` fails: if `x < width - n24 - 1` then `x += n20` else `x = Random(width div 2) + n24` and `y += n20` (or random). `n20 = 2` if map width < 50 else 3; `n24 = 2/20/50` by map height (<30 / <250 / else). Up to 31 tries, then the monster is freed (spawn lost). So blocked random cells shift +3 in x. A TS port can use "random cell in square; retry up to 31 times with the same +3 x-shift rule, else skip".
Spawn in safe zone is allowed. Map 0 gens cover the safe-zone start area (see 1.5).

### 1.4 Spawn-time class selection and item roll
See 2.2 (class by race). Deer (race 52): `Random(30) = 0` => `TChickenDeer` (flees from players) else plain `TMonster` (`UsrEngn.pas:1840-1852`). Chicken/deer/wolf set `m_boAnimal`, `m_nMeatQuality`, `m_nBodyLeathery` (butcher data).

### 1.5 Entries for map 0 near (289,618) (`/tmp/m2r/geem2/mongen.txt`, line numbers are file lines)
Square cover test `|x-cx| <= range && |y-cy| <= range` for (289,618):
- `188: 0 270 625 鹿 r60 n70 t4` (square x 210..330, y 565..685) covers.
- `189: 0 270 625 稻草人 r60 n60 t5` covers.
- `192: 0 295 625 鸡 r50 n90 t5` covers.
Just outside (not covering): `186: 0 247 565 鹿 r50 n50 t4` (y range 515..615 misses 618 by 3), `187: 0 330 530 稻草人 r40 n60 t6`, `185: 0 340 550 钉耙猫/多钩猫 r50 n50 t6, 鹿 r50 n40 t4`.
Safe zone: `StartPoint.txt:2 "0 289 618 0 10 ..."` and `SafeZoneSize=10` (`!setup.txt:161`, Delphi `M2Share.pas:1715`): cells within 10 of (289,618) are "safe" (`InSafeZone`, `ObjBase.pas:21527-21562`). `InSafeZone` is only used for PK rules and `IsProperTarget` between players/slaves (`21258-21262`, `21516`); I found NO safe-zone check for monster -> player attacks (INFERRED: monsters may attack players inside the safe zone). 
Other map-0 gens (lines 114-198) in 1.6; guards `弓箭守卫` (race 112, 20 entries) are out of scope.

### 1.6 Monster sets
- Map 0 (excluding guards): 鸡 (7 entries), 鹿 (13), 稻草人 (8), 钉耙猫 (5), 多钩猫 (6), 半兽人 (9), 蛤蟆 (6), 毒蜘蛛 (6), 食人花 (4), 森林雪人 (3), 幻影寒虎 (2, `193-194`, r75 n1 t60).
- D001 (entry `0 147,33 -> D001 155,358`, `mapinfo.txt:234`): 蝎子, 骷髅, 骷髅战士, 洞蛆, 山洞蝙蝠 (+ `...0` variants). Lines `mongen.txt:328-342`; all `200 200` centre with range 200 (whole map).
- D002: 洞蛆, 骷髅战士, 掷斧骷髅, 骷髅战将, 骷髅, 山洞蝙蝠, 骷髅精灵 (boss, n1 t60) (`345-358`). D011 (from map 0 at 41,108) / D012: same family (`379-410`).
- `...0` names (`骷髅0`, `山洞蝙蝠0`) are separate `Monster` rows that differ only in `HIT`.

---

## 2. Monster creation

### 2.1 `Monster` table -> object (`LocalDB.pas:1288-1364` LoadMonsterDB; `UsrEngn.pas:2578-2611` MonInitialize)
GeeM2 DB columns (`/tmp/geem2.sql:50-77`): `Name, Race, RaceImg, Appr, Lvl, Undead, CoolEye, Exp, HP, MP, AC, MAC, DC, DCMAX, MC, SC, SPEED, HIT, WALK_SPD, WalkStep, WalkWait, ATTACK_SPD, AttackState, ExploreItem, AttackSource, DisableSimpleActor` (the last 4 are unused by the Delphi loader).

| column | field | note |
|---|---|---|
| Race | `m_btRaceServer` (`2582`) | picks class (2.2) and `>= RC_ANIMAL` makes it a monster |
| RaceImg | `m_btRaceImg` | low byte of the feature u32 = CLIENT race (class + frame table) |
| Appr | `m_wAppr` | high word of feature = look index inside the lib |
| Lvl | `m_Abil.Level` | used in exp formula and `Struck` delay |
| Undead | `m_btLifeAttrib` | 1 = undead: `+= attacker.AddAbil.btUndead` damage (`GetHitStruckDamage`, `ObjBase.pas:22425-22428`); 0 for normal gear |
| CoolEye | `m_btCoolEye` | percent chance of `m_boCoolEye` (sees hidden players) |
| Exp | `m_dwFightExp` | base exp for the killer |
| HP | `m_Abil.HP = MaxHP` | `Round(HP * MonsterPowerRate/10)`, rate = 10 => unchanged (`LocalDB.pas:1325-1333`); race 110/111 unscaled |
| MP | `m_Abil.MaxMP`, `MP = 0`, `m_btMonsterWeapon = LoByte(MP)` (`2589-2592`) | `m_btMonsterWeapon` is the weapon byte of the feature (6=? unused for MP 0) |
| AC, MAC | `m_Abil.AC = MakeLong(AC,AC)`, same for MAC | lo = hi, so armour roll is deterministic |
| DC, DCMAX | `m_Abil.DC = MakeLong(DC, DCMAX)` | damage roll range |
| MC, SC | `MakeLong(x,x)` | not used by melee monsters |
| SPEED | `m_btSpeedPoint` (agility) | enemy accuracy roll (see 4.2) |
| HIT | `m_btHitPoint` (accuracy) | |
| WALK_SPD | `m_nWalkSpeed = max(200, WALK_SPD)` ms between steps | `LocalDB.pas:1348,1356` |
| WalkStep | `m_nWalkStep = max(1, WalkStep)` | steps before a pause |
| WalkWait | `m_dwWalkWait` ms pause | GeeM2 all 0 |
| ATTACK_SPD | `m_nNextHitTime = max(200, ATTACK_SPD)` ms between attacks | |
`m_WAbil := m_Abil` (`UsrEngn.pas:1945`). `MonsterRecalcAbilitys` only matters for slaves (`m_btSlaveExpLevel = 0` => no change) (`ObjBase.pas:19235-19260`).
Defaults set in constructors: `TBaseObject.m_nViewRange = 5` (`ObjBase.pas:1218`), `m_btHitPoint=5, m_btSpeedPoint=15` overwritten by DB (`1241-1242`); `TAnimalObject`: `m_dwHitTick = now - Random(3000)`, `m_dwWalkTick = now - Random(3000)` (`2700-2705`); `TMonster`: `m_nRunTime = 250`, `m_dwSearchTime = 3000 + Random(2000)` (`ObjMon.pas:249-259`); `TATMonster`: `m_dwSearchTime = Random(1500) + 1500` (`602-606`).

### 2.2 Race -> server class (`UsrEngn.pas:1832-1938`, constants `M2Share.pas:140-176`)
Classes needed for map 0 + D001/D002/D011/D012 (races from the GeeM2 DB):
| race | monsters | class | base | behaviour |
|---|---|---|---|---|
| 51 | 鸡 | `TMonster` (+`m_boAnimal`, 1840-1845) | `TAnimalObject` | passive; fights back when hit |
| 52 | 鹿 | `TMonster` 29/30, `TChickenDeer` 1/30 (`ObjMon.pas:531-600`) | | passive / runs away |
| 81 | 山洞蝙蝠, 多钩猫, 钉耙猫, 幻影寒虎 | `TATMonster` (1854) | `TMonster` | aggressive melee |
| 82 | 毒蜘蛛 | `TSpitSpider` (`ObjMon.pas:660-745`) | `TATMonster` | ranged 5x5 spit pattern (`SpitMap`) + poison. DEFER |
| 83 | 半兽人, 森林雪人, 稻草人, 蛤蟆 | `TSlowATMonster` (no overrides, `634-645`) | `TATMonster` | same as 81 |
| 84 | 蝎子 | `TScorpion` (`647-658`, `m_boAnimal`) | `TATMonster` | melee |
| 85 | 食人花 | `TStickMonster` (`ObjMon2.pas:154-290`) | `TAnimalObject` | rooted, hidden until a player is within 3 cells (`nComeOutValue=4`), `RM_DIGUP/RM_DIGDOWN`. DEFER |
| 86, 88, 89 | 骷髅, 骷髅战士, 骷髅战将, 骷髅精灵 | `TATMonster` | | aggressive melee |
| 87 | 掷斧骷髅 | `TDualAxeMonster` (`ObjAxeMon.pas`) | `TMonster` | ranged axe (`RM_FLYAXE`) up to 7 cells. DEFER |
| 90 | 洞蛆 | `TGasAttackMonster` (`ObjMon.pas:861-935`, `m_boAnimal`) | `TATMonster` | melee-like; 1/(AntiPoison+20) paralysis |
| 112 | 弓箭守卫 | `TArcherGuard` | | guard NPC; out of scope |
M2 melee set = races 51, 52 (use plain TMonster), 81, 83, 84, 86, 88, 89 (all `TATMonster`), plus 90 if wanted. Everything else needs projectile/hide logic: skip in M2.
`m_boAnimal` monsters (51, 52, 53, 82, 84, 85, 90) do NOT drop bag items or gold on death (see 6.1); items are taken by butchering.

---

## 3. Monster AI

### 3.1 Per-tick structure (`TMonster.Run`, `ObjMon.pas:415-529`)
`Run` is called every `m_nRunTime` = 250 ms (see 1.2). Order:
1. Skip if ghost/dead/`FixedHideMode`/stone/paralysed (`418-423`).
2. `Think` (`359-381`, only each 3 s): if two objects share the cell -> `m_boDupMode`, step in a random direction until moved; `if not IsProperTarget(target) then target := nil`.
3. If `walkWait` lock: release when `now - m_dwWalkWaitTick > m_dwWalkWait` (`432-438`).
4. Action gate: `not locked and now - m_dwWalkTick > m_nWalkSpeed` (`439`). EVERYTHING below only happens on this gate, i.e. once per `WALK_SPD` ms (plus up to 250 ms grid jitter): `m_dwWalkTick = now`; `m_nWalkCount++`; if `> m_nWalkStep` then count=0 and lock for `WalkWait` ms (`440-448`).
5. If `m_TargetCret <> nil`: `AttackTarget`; if it returned True -> done for this tick. If no target: `m_nTargetX := -1` (`449-466`).
6. If `m_nTargetX <> -1`: `GotoTargetXY`; else if no target: `Wondering` (`516-526`).
Master/slave branches (`468-514`) are summoned-pet logic: ignore.

### 3.2 Target acquisition
- `TATMonster.Run` (`ObjMon.pas:614-632`): `SearchTarget` when `now - m_dwSearchEnemyTick > 8000`, or `> 1000` and no target (`623-627`). Plain `TMonster` (hen, deer) never searches: it only gets a target via `Struck`.
- `SearchViewRange` (`ObjBase.pas:19812-19975`, called from `ProcessMonsters` every `m_dwSearchTime`) fills `m_VisibleActors` with objects in the square `+-m_nViewRange` (5 for TMonster/TATMonster/TDualAxe, 7 for TStickMonster). A monster (`m_btRaceServer >= RC_ANIMAL`, no master) only lists PLAYERS (`19887-19893`). The list is therefore up to 1.5-5 s stale.
- `TAnimalObject.SearchTarget` (`ObjBase.pas:22667-22692`): nearest by Manhattan distance among visible, not dead, `IsProperTarget`, and `not hideMode or CoolEye`. -> `SetTargetCreat` (`21929-21933`: `m_TargetCret`, `m_dwTargetFocusTick = now`).
- `IsProperTarget`/`IsAttackTarget` (`21332-21519`): for a monster without master, a player is always a valid target (`21374-21376`); stone mode / admin mode are not (`21490`).
- Retarget when hit: `TAnimalObject.Struck` (`ObjBase.pas:2794-2816`): `if m_TargetCret = nil or GetAttackDir(target) (target adjacent) or Random(6) = 0 then if IsProperTarget(hiter) then SetTargetCreat(hiter)`; also `m_dwHitTick += 150 - min(130, Level*4)` (monster's next attack is delayed a bit); animals lose meat quality.
- `TAnimalObject.Operate` (`2761-2786`): on `RM_STRUCK` for itself: `SetLastHiter(attacker)` + `Struck`.

### 3.3 Chase / attack
- `TMonster.AttackTarget` (`383-413`): `GetAttackDir(target, dir)` (`ObjBase.pas:18449-18500`): true iff target is in the 8 neighbour cells (Chebyshev 1, not same cell); `dir` = the direction toward it. If adjacent: if `now - m_dwHitTick > m_nNextHitTime` -> `m_dwHitTick = now; m_dwTargetFocusTick = now; Attack(target, dir)`; returns True (also when waiting for the timer). If not adjacent: `SetTargetXY(target.x,y)` (same map) else `DelTargetCreat`; returns False so the same tick then runs `GotoTargetXY`.
- `Attack` = `AttackDir(target, 0, dir)` (`2689-2692`): sets direction, `_Attack(0,target)` (damage is applied immediately, see 4.2), `SetTargetCreat`, then `SendRefMsg(RM_HIT, dir, x, y, 0)` (`18697-18866`, wIdent stays `RM_HIT` for non-players).
- `GotoTargetXY` (`ObjBase.pas:2709-2759`): greedy direction toward `(m_nTargetX, m_nTargetY)` using the 8 compass dirs from the sign of dx,dy; `WalkTo(dir)`; if the cell did not change try up to 8 times: `n20 = Random(3)`; if `n20 <> 0` then `dir++` (wrap 7->0) else `dir--` (0->7). No pathfinding. One step per action tick (so speed = 1 cell per `WALK_SPD` ms; GeeM2 values 1200-1500 ms for most map-0 monsters, `幻影寒虎` 800).
- `Wondering` (`22723-22728`): `if Random(20) = 0 then (if Random(4) = 1 then TurnTo(Random(8)) else WalkTo(m_btDirection))`.
- `WalkTo` (`ObjBase.pas:1995-2072`) moves 1 cell in `btDir` if inside the map and `MoveToMovingObject` succeeds (cell has no living, non-hidden, non-observer object, `Envir.pas:287-340`; dead bodies do not block), then `Walk(RM_WALK)`, which broadcasts `SM_WALK` (M1).
- Target loss (`TBaseObject.Run`, `ObjBase.pas:3886-3902`): `m_TargetCret := nil` if `now - m_dwTargetFocusTick > 30000`, or target dead/ghost/other map, or `|dx| > 15` or `|dy| > 15`. `m_dwTargetFocusTick` is refreshed on each `SetTargetCreat` and each attack attempt. `m_LastHiter` clears after 30 s (`3905`), `m_ExpHitter` after 6 s (`3917`).
- No "return home" or leash: I read `TMonster`, `TATMonster`, `TAnimalObject` fully and none reads the spawn point. After losing a target the monster just wanders (`Wondering`). INFERRED: same for all M2 classes.
- Regeneration (also monsters): every `nHealthFillTime * 20 ms` (Delphi 300 -> 6 s, GeeM2 450 -> 9 s `!setup.txt:134`): `HP += MaxHP div 75 + 1`; every `nSpellFillTime*20 ms` (800 -> 16 s): `MP += MaxMP div 18 + 1` (`ObjBase.pas:3724-3750`). Player `m_nHealthTick` resets to 0 on being struck (`5496`), monster's does not.

### 3.4 Messages to clients (all via `SendRefMsg` = every PLAYER within 12 cells, refreshed every 500 ms, M1 §visibility)
| event | internal | wire | notes |
|---|---|---|---|
| step | `RM_WALK` | `SM_WALK 11` | M1 |
| turn | `RM_TURN` | `SM_TURN 10` + `SM_FEATURECHANGED 41` (no name) | `5430-5463` |
| monster attack | `RM_HIT` after damage is already applied | `SM_HIT 14`: Recog=id, Param=x, Tag=y, Series=dir, no body | `5322-5328`; NOT sent to the attacker itself (`<> Self`) |
| damage taken (any object) | `RM_10101` delayed 200 ms -> `SendRefMsg(RM_STRUCK, dmg, HP, MaxHP, attackerId)` | `SM_STRUCK 31`: Recog=id, Param=HP, Tag=MaxHP, Series=damage, body `TMessageBodyWL` (16 B: lParam1=feature, lParam2=status, lTag1=attacker id, lTag2=1 if magic else 0) | `ObjBase.pas:4542-4549`, `5468-5521`; sent to every player in range including the victim. Only if `dmg > 0`. HP/MaxHP are the victim's CURRENT values at send time |
| death | `Die` -> `SendRefMsg(RM_DEATH, dir, x, y, 1)` | `SM_NOWDEATH 34`: Recog=id, Param=x, Tag=y, Series=dir, body `TCharDesc` (feature,status) | `ObjBase.pas:21071`, `5523-5550`. `nParam3=0` gives `SM_DEATH 32` (used for already-dead objects shown to a player who walks into view, `25704-25715`) |
| bones (butchered animal) | `RM_SKELETON` | `SM_SKELETON 33` (same layout) | only after butchering |
| disappear | `MakeGhost` -> `DisappearA` -> `RM_DISAPPEAR` | `SM_DISAPPEAR 30` (M1) | after 3 min of corpse (`3769`) |
| HP/MP regen of a player | `HealthSpellChanged` -> `RM_HEALTHSPELLCHANGED` (self only unless `m_boShowHP`) | `SM_HEALTHSPELLCHANGED 53`: Recog=id, Param=HP, Tag=MP, Series=MaxHP | `2239-2247`, `5715-5721` |
Timing facts: the HP loss is applied to the server object at attack time; `SM_STRUCK` follows 200 ms later; `Die` runs inside the victim's next `Run` (`TBaseObject.Run` `3753-3763`, `HP = 0 -> Die`, i.e. <= ~250 ms for a monster, immediately next 10 ms loop for a player). A monster that reached HP 0 can still make one last attack in that tick (`TMonster.Run` attacks before calling `inherited`). `m_dwDeathTick` is set in `Die` (`20786`); corpse stays `dwMakeGhostTime` (3 min).
Client reaction: `SM_STRUCK` -> `Actor.CancelAction` if possible, play `ActStruck`, set HP/MaxHP (`ClMain.pas:4844-4863`); `SM_NOWDEATH` -> `ActDie` animation then holds the last frame; `SM_DEATH` -> last frame only (`Actor.pas:1411-1440`).

---

## 4. Melee combat (player side)

### 4.1 Client -> server
- Client ids (`Common/Grobal2.pas`): `CM_HIT 3014`, `CM_HEAVYHIT 3015`, `CM_BIGHIT 3016`, `CM_POWERHIT 3018`, `CM_LONGHIT 3019`, `CM_WIDEHIT 3024`, `CM_FIREHIT 3025`, `CM_CRSHIT 3036`, `CM_TWINHIT 3038`, `CM_PICKUP 1001`, `CM_BUTCH 1007`, `CM_SITDOWN 3012`.
- Wire (`UsrEngn.pas:1744-1777`): `Recog = MakeLong(x, y)` (player's own cell), `Tag = dir`; `Param/Series` unused. The server queues it as `(ident, wParam=dir, nParam1=x, nParam2=y)`. M2 needs only `CM_HIT` family; the client sends `CM_HIT + Random(3)` (3014..3016) for shift-click/in-place hits (`ClMain.pas:2878`) and `CM_HEAVYHIT` when the weapon `StdMode = 6` (`2693`).
- Server handler `ClientHitXY` (`ObjBase.pas:8751-8884`), reached from `Operate` (`5115-5160`):
  1. reject if `not m_boCanHit`, dead, or paralysed (`8761-8763`).
  2. `CheckActionStatus` (`25225-25330`): if `now - m_dwStruckTick < dwStruckTime` (100 ms; `boDisableStruck=False`) delay; plus the "different action too soon" rules (`ActionIntervalTime`, GeeM2 200 ms).
  3. Min interval between hits: `max(0, HitIntervalTime - m_nHitSpeed * btItemSpeed)`: Delphi 900 - hitSpeed*25 (`M2Share.pas:2117,2170`), GeeM2 520 (`!setup.txt:996`). If too soon the message is re-queued with the remaining delay, or `+FAIL` if the queue already has `nMaxHitMsgCount = 1` hit (`5125-5160`).
  4. `if (nX = m_nCurrX) and (nY = m_nCurrY)`: success: `m_dwAttackTick = now`, run the attack (below), `Dec(m_nHealthTick,30)`, `Dec(m_nSpellTick,100)`; ack `+GOOD/<tick>`. If x,y differ from the server position: no attack, ack `+FAIL` (INFERRED from the `Result := False` path; `dwDelayTime = 0`).
  5. `CM_HEAVYHIT` with a pickaxe (`StdItem.Shape = 19`) toward an unwalkable cell is mining (`8823-8850`): out of scope.
- Client side rate limit (`ClMain.pas:3986-4003`): `NextHitTime = g_nHitTime - min(800, min(370, Level*14) + hitSpeed*g_nItemSpeed)`; `g_nHitTime` default 1400 (`MShare.pas:413`) but the server overwrites it with `HitIntervalTime + 500` in `SM_SERVERCONFIG` (`ObjBase.pas:16838`) -> GeeM2 1020; `g_nItemSpeed` 60 default. So a level-1 player swings every ~1 s, a level-26+ player every ~650 ms (GeeM2). The server min (520) is a lower bound only.
- Attack starts in `AttackDir(nil, mode, dir)` (`18697`): target is `GetPoseCreate` = the ALIVE object in the cell in front (`GetFrontPosition(dir)` + `GetMovingObject(x,y,True)`, `15875-15882`, `Envir.pas:1203-1231`). Then `_Attack`; then `SendAttackMsg(RM_HIT...)` -> other players get `SM_HIT` (mode 0). For modes 1/2 the ident sent is `RM_HEAVYHIT/RM_BIGHIT` (`18816-18838`); M2 can send `SM_HIT` or the matching `SM_HEAVYHIT 15 / SM_BIGHIT 16` (client plays an attack either way, `ClMain.pas:4676-4704`). The attacking player does not receive its own SM_HIT/SM_STRUCK-for-attack; it animates locally.
- Attacker with target: client `AttackTarget` (`ClMain.pas:2691-2745`) walks next to the target if `|dx|>1 or |dy|>1`, otherwise sends the hit with `dir = GetNextDirection(me, target)`.

### 4.2 Damage / hit chance (`_Attack`, `ObjBase.pas:21967-22405`; same code for monsters and players)
Order of operations (`nPower` is the damage):
1. `nPower = GetAttackPower(LoWord(DC), HiWord(DC) - LoWord(DC))` (`22141`, impl `2416-2449`): with `m_nLuck = 0`: `lo + Random(hi - lo + 1)`. (Luck > 0: `Random(10 - min(9,luck)) = 0` -> max; luck < 0: `Random(10 + luck) = 0` -> min. Player luck starts 0.) For players then `Round(x * m_nPowerRate/100)` (default 100, `15336` INFERRED).
2. Hit check (`22230-22247`): only if target `m_btHitPoint > 0` (always for players; GeeM2 monsters have HIT>0): **miss if `attacker.m_btHitPoint < Random(target.m_btSpeedPoint)`** -> `nPower = 0`. So `P(hit) = min(1, (attackerHit + 1) / targetSpeed)`. Player base accuracy 5 (`DEFHIT`) + gear/skills, agility 15 (+3 Taoist) + gear (`ObjBase.pas:18563-18567,3394-3395`). Examples (warrior L1, accuracy 5): vs hen (SPEED 10) 60 %, deer (12) 50 %, scarecrow (10) 60 %, half-orc (15) 40 %. Monster -> player (agility 15): hen (HIT 3) 27 %, scarecrow (5) 40 %, half-orc (6) 47 %, 骷髅 (11) 80 %, 骷髅精灵 (14) 100 %.
3. `nPower = target.GetHitStruckDamage(attacker, nPower)` (`22414-22439`): `armor = lo(AC) + Random(hi(AC) - lo(AC) + 1)` (monster AC is `lo = hi` so fixed); `dmg = max(0, nPower - armor)`; if target is undead (`Undead = 1`) `dmg += attacker.AddAbil.btUndead` (0 normally); magic-bubble reduction irrelevant.
4. If `dmg > 0`: weapon wear `nWeaponDamage = Random(5) + 2 - weaponStrong`; `target.StruckDamage(dmg)` (`22461-22562`): armour wear `nDam = Random(10) + 5` on the DRESS slot always and on every other equipped slot with `Random(8) = 0` (durability loss, players only matter), then `DamageHealth(dmg)` (`2451-2488`): `HP = max(0, HP - dmg)`; `MagicShield` (skill) ignored.
5. `target.SendDelayMsg(RM_STRUCK via RM_10101, dmg, HP, MaxHP, attacker, 200 ms)` -> everyone nearby gets `SM_STRUCK` 200 ms later (see 3.4).
6. For a non-player target also `target.SendMsg(RM_STRUCK ...)` immediately (`22399`) so the AI reacts (`SetLastHiter`, `Struck`). The delayed `RM_10101` handler sends it to the AI again (`4550-4556`), so `Struck` effects (hit-tick delay) apply twice.
7. If `dmg = 0` (miss or fully armoured) there is NO `SM_STRUCK` (`RM_STRUCK` handler ignores `nPower = 0`, `5470`). The attacker still plays its swing; the target shows nothing. No "miss" text exists in this client (grep `miss`: none).
8. After a successful attack `SetTargetCreat(target)` on the attacker (`18807`).
Dying: `Die` happens at the victim's next `Run` (3.4). `SetLastHiter(attacker)` is done in the victim's `RM_STRUCK` handler (`ObjBase.pas:5481`, players; `2767`, monsters): `m_LastHiter = attacker` (30 s), `m_ExpHitter` = FIRST attacker only while that attacker keeps hitting within 6 s, else cleared (`21205-21217`).

Player base stats at level N: 6 formulas in 5.3. A level-1 warrior with the starter "木剑" (StdItems: `Dc 2 / Dc2 5`, `/tmp/geem2.sql` Idx 6) has `DC = (1+2, 1+5) = (3,6)`: `m_WAbil.DC = MakeLong(lo(AddAbil.DC) + lo(Abil.DC), hi(AddAbil.DC) + hi(Abil.DC))` (`ObjBase.pas:3414`). Cloth `布衣(男)` Ac 2/2, Mac 0/1 (Idx 4).

### 4.3 Player death (M3 owns revival; what M2 must do)
- `Die` (`ObjBase.pas:20765-21061`) for `RC_PLAYOBJECT`: `m_boDeath = True`; broadcast `SM_NOWDEATH` (to the dying player too: `RM_DEATH` has no `<> Self` filter, `5523`); no exp loss for monster kills; `PK` code only if the killer is a player; `AddBodyLuck(-(50 - (50 - Level*5)))` (luck drop, ignore).
- Item loss on death (Delphi defaults `boKillByMonstDropUseItem = True`, `boDieScatterBag = True`, `M2Share.pas:2019,2026`; GeeM2 `KillByMonstDropUseItem=0`, `DieScatterBag=1`, `DieScatterBagRate=200`): `DropUseItems` (each equipped slot `Random(30) = 0` -> drops) and `ScatterBagItems` (the second, active version drops EVERY bag item, `20599-20647`; the old version with `Random(3)` is commented out). M2 can skip both (no bag/equipment yet) but should leave a hook.
- Dead player: `ClientHitXY`/walk reject (`8761`); monsters skip dead targets (`SearchTarget` `22674`, `TBaseObject.Run` drops dead target).
- Respawn: there is no revive message. The player must restart/relogin; at load, `HP <= 0` -> map = `m_sHomeMap`, pos `HomeX-2+Random(5)`, `HomeY-2+Random(5)`, `HP = 14` (`UsrEngn.pas:576-607`); red-name players go to `sRedDieHomeMap` (`3`) instead. Client gray-screens when dead (M1 §1.5.7). `ReAlive` -> `SM_ALIVE 27` only via GM command (`ObjBase.pas:21199`).

---

## 5. Exp and levels

### 5.1 Kill exp (`Die`, `ObjBase.pas:20809,20863`; `CalcGetExp` `2250-2261`; `TPlayObject.WinExp` `1828-1842`; `GetExp` `1844-1872`)
- Receiver: `m_ExpHitter` if still set (first hitter, 6 s window) else `m_LastHiter`, only if it is a player (a slave's exp goes to its master). No exp split between players (groups: `GainExp` `15557-15597`, party out of scope).
- `exp = CalcGetExp(monsterLevel, Monster.Exp)`: `if HighLevelKillMonFixExp or playerLevel < monLevel + 10 then exp else exp - Round(exp/15 * (playerLevel - (monLevel + 10)))`; min 1. Delphi default `boHighLevelKillMonFixExp = False` (`M2Share.pas:2141`); GeeM2 `Exps.ini` `HighLevelKillMonFixExp=1` => always the full `Exp`.
- `WinExp`: `exp *= KillMonExpMultiple (1) * player.m_nKillMonExpMultiple (1)`, `Round(m_nKillMonExpRate(100)/100 * exp)`, map `EXPRATE` flag (none) -> `GetExp(exp)`.
- `GetExp`: `Exp += exp`; `AddBodyLuck(exp*0.002)`; queue `RM_WINEXP`; `if Exp >= MaxExp then Exp -= MaxExp; Level += 1` (only ONE level per kill; overflow stays in Exp), `HasLevelUp`, `IncHealthSpell(2000, 2000)` = HP and MP set to max immediately (`ObjBase.pas:1844-1872`, `3615-3623`).
- Examples (GeeM2 `Exp`): hen 9, deer 18, scarecrow 15 (lvl 10), cats 23-27, 半兽人 30, 骷髅 140, 骷髅精灵 960, 幻影寒虎 3000. 100 exp for level 1->2: 12 hens or 7 scarecrows.

### 5.2 Exp table (`MaxExp = GetLevelExp(Level) = dwNeedExps[Level]`, exp needed to leave level N)
`M2Share.pas:2216-2339` default table = GeeM2 `Exps.ini` for levels 1-45; differ from 46.
L1-10: 100, 200, 300, 400, 600, 900, 1200, 1700, 2500, 6000. L11-20: 8000, 10000, 15000, 30000, 40000, 50000, 70000, 100000, 120000, 140000. L21-30: 250000, 300000, 350000, 400000, 500000, 700000, 1000000, 1400000, 1800000, 2000000. L31-40: 2400000, 2800000, 3200000, 3600000, 4000000, 4800000, 5600000, 8200000, 9000000, 12000000. L41-45: 16000000, 30000000, 50000000, 80000000, 120000000. L46-50 GeeM2 (`Exps.ini` `Level46..50`): 160000000, 200000000, 250000000, 300000000, 350000000 (Delphi default: 480000000, 1000000000, 3000000000, 3500000000, 4000000000). `GetLevelExp` clamps above `MAXLEVEL` (`19184-19194`).

### 5.3 Per-level base stats (`RecalcLevelAbilitys`, `ObjBase.pas:1874-1936`; config `nLevelValueOf*` = 6/2.5/8, 15/1.8, 4/4.5: `M2Share.pas:2195-2201`, GeeM2 identical `!setup.txt` `LevelValueOf*`)
`L = level`, all `Round` = banker's rounding (M1 note), `\` = integer div. `MaxHP/MaxMP` clamp 65535. Script `/tmp/m2r/levelinfo.py` reproduces these.
- Warrior: `HP = 14 + Round((L/4 + 4.5 + L/20) * L)`, `MP = 11 + Round(L*3.5)`, `DC = (max(L\5 - 1, 1), max(1, L\5))`, `AC = (0, L\7)`, `MC=SC=MAC=0`.
- Wizard: `HP = 14 + Round((L/15 + 1.8) * L)`, `MP = 13 + Round((L/5 + 2) * 2.2 * L)`, `n = L\7`, `DC = MC = (max(n-1,0), max(1,n))`, `SC=AC=MAC=0`.
- Taoist: `HP = 14 + Round((L/6 + 2.5) * L)`, `MP = 13 + Round((L/8) * 2.2 * L)`, `n = L\7`, `DC = SC = (max(n-1,0), max(1,n))`, `MC=AC=0`, `m = Round(L/6)`, `MAC = (m\2, m+1)`.
- Also `MaxWeight = 50 + Round(L/3*L)` (W) / `L/5` (Wiz) / `L/4` (Tao); `MaxWearWeight = 15 + Round(L/20*L | L/100*L | L/50*L)`; `MaxHandWeight = 12 + Round(L/13*L | L/90*L | L/42*L)`.
Table (HP/MP, DC lo-hi) :
| L | Warrior HP/MP | DC | AC | Wizard HP/MP | MC | Taoist HP/MP | SC | MAC |
|---|---|---|---|---|---|---|---|---|
| 1 | 19/15 | 1-1 | 0-0 | 16/18 | 0-1 | 17/13 | 0-1 | 0-1 |
| 2 | 24/18 | 1-1 | 0-0 | 18/24 | 0-1 | 20/14 | 0-1 | 0-1 |
| 3 | 30/21 | 1-1 | 0-0 | 20/30 | 0-1 | 23/15 | 0-1 | 0-1 |
| 5 | 44/29 | 1-1 | 0-0 | 25/46 | 0-1 | 31/20 | 0-1 | 0-2 |
| 7 | 60/35 | 1-1 | 0-1 | 30/65 | 0-1 | 40/26 | 0-1 | 0-2 |
| 10 | 89/46 | 1-2 | 0-1 | 39/101 | 0-1 | 56/41 | 0-1 | 1-3 |
| 15 | 149/63 | 2-3 | 0-2 | 56/178 | 1-2 | 89/75 | 1-2 | 1-3 |
| 20 | 224/81 | 3-4 | 0-2 | 77/277 | 1-2 | 131/123 | 1-2 | 1-4 |
| 25 | 314/99 | 4-5 | 0-3 | 101/398 | 2-3 | 181/185 | 2-3 | 2-5 |
| 30 | 419/116 | 5-6 | 0-4 | 128/541 | 3-4 | 239/261 | 3-4 | 2-6 |
| 35 | 539/133 | 6-7 | 0-5 | 159/706 | 4-5 | 306/350 | 4-5 | 3-7 |
| 40 | 674/151 | 7-8 | 0-5 | 193/893 | 4-5 | 381/453 | 4-5 | 3-8 |
| 45 | 824/169 | 8-9 | 0-6 | 230/1102 | 5-6 | 464/570 | 5-6 | 4-9 |
| 50 | 989/186 | 9-10 | 0-7 | 271/1333 | 6-7 | 556/701 | 6-7 | 4-9 |
(Wizard/Taoist DC = same lo-hi as their MC/SC column.) These are BASE values; gear adds to them (4.2 end). The M1 server may use its own HP numbers for new characters: check `packages/server/src/game/player.ts` vs this table (new character at level 1 should be warrior 19/15 etc.; INFERRED, I did not read where the M1 server sets `HP`).

### 5.4 Messages (queue `RM_*` -> client)
- `SM_WINEXP 44` (`ObjBase.pas:5577-5580`): Recog = `m_Abil.Exp` (value when the message is processed; after a level-up already reduced), Param = `LoWord(gained)`, Tag = `HiWord(gained)`. Client sets `Exp` and prints "获得 N 点经验" in the chat board (`ClMain.pas:4818-4823`; text is GBK mojibake in my copy).
- `SM_LEVELUP 45` (`5582-5606`): Recog = `Exp`, Param = `Level`; client sets level, system message, level-up effect at the player (`DrawEffectHum(8, ...)`, `ClMain.pas:4825-4833`). Followed immediately by `SM_ABILITY 52` (Recog = gold, Param = `MakeWord(job, 99)`, Tag/Series = gameGold lo/hi, body `TAbility` 50 B: M1 §login item h) and `SM_SUBABILITY 752`: Recog = `MakeLong(MakeWord(antiMagic,0),0)` (lo byte), Param = `MakeWord(hit, speed)`, Tag = `MakeWord(antiPoison, poisonRecover)`, Series = `MakeWord(healthRecover, spellRecover)`; client stores them for the status page (`ClMain.pas:4806-4815`). `SM_ABILITY` carries the NEW `MaxExp`, `MaxHP`, `MaxMP` and full `HP/MP` (since `IncHealthSpell(2000,2000)` ran).
- HP/MP bars: the bottom UI reads `g_MySelf.m_Abil`; HP updates arrive via `SM_STRUCK` (HP/MaxHP, when hit), `SM_HEALTHSPELLCHANGED` (regen, level-up, potions) and `SM_ABILITY`.

---

## 6. Drops and pickup

### 6.1 Roll at SPAWN, not at death
- `TFrmDB.LoadMonitems` (`LocalDB.pas:1366-1409`) reads `Envir/MonItems/<MonsterName>.txt` (one file per `Monster.Name`; GeeM2 `Envir/MonItems/` has 300 files; 弓箭守卫 has none). Lines: `;` comment, blank skipped. Format: `N/M <itemName> [count]`, separators space, `/` or TAB; item name optional `"quoted"`; `count` default 1. Probability is `N/M` (`MaxPoint = M`, `SelPoint = N - 1`; `N, M > 0` else the line is dropped).
  Examples (GeeM2): `稻草人.txt`: `1/4 金币 30`, `1/20 金创药(小量)`, `1/30 魔法药(小量)`, `1/600 布衣(男)` ...; `半兽人.txt`: `1/2 金币 100`, `1/10000 金币 1000`; `鸡.txt`: `1/1 鸡肉`; `鹿.txt`: `1/1 肉`, `1/10 肉`, `1/10000 鹿血`.
- `MonGetRandomItems` (`UsrEngn.pas:1536-1607`), called from `AddBaseObject` before `Initialize`: for each line: `if Random(MaxPoint) <= SelPoint` (== probability `N/M`):
  - gold: `m_nGold += Count div 2 + Random(Count)` (e.g. `1/4 金币 30` => 15..44 gold) (`1561`). Count is the line's third field.
  - item: `CopyToUserItemFromName` (`1609-1630`, `Dura = DuraMax`, new `MakeIndex`), then `Dura = Round(DuraMax/100 * (20 + Random(80)))`, then `if Random(nMonRandomAddValue) = 0 then StdItem.RandomUpgradeItem` (Delphi 10 => 10 %; GeeM2 `MonRandomAddValue=1` => always) and unknown-ring randomisation for `StdMode 15,19..24,26` with `Shape 130-132`. Item list `m_ItemList`. M2 can skip the random-upgrade roll.
  So gold/items are decided once when the monster spawns and carried until death (respawn = new roll).
- At death (`Die`, `ObjBase.pas:20987-20996`) only if the map is not a fight zone and `not m_boAnimal`: `AttackBaseObject = ExpHitter (or its master)`; `DropUseItems` (no-op for monsters: empty equipment, only RNG consumption), `ScatterBagItems(owner)` (all `m_ItemList`, `20599-20647`; `MonDropLimitList` caps are empty in GeeM2), `ScatterGolds(owner)` (`20655-20687`: split into piles of `nMonOneDropGoldCount = 2000` (`M2Share.pas:1959`), max 17 piles).
- Animals (`m_boAnimal`: races 51 hen, 52 deer, 53, 82 spider, 84 scorpion, 85 flower, 90 maggot) skip all that. Their `m_ItemList` is taken by the butcher action (`CM_BUTCH`, `ObjBase.pas:17460-17499` + `TakeBagItems` `20537-20556`; needs `CM_SITDOWN`, several attempts `m_nBodyLeathery` 50/150 - `Random(16)+5` per try; meat quality `StdMode 40` item `Dura = m_nMeatQuality`). Items for these come only that way. Recommend DEFERRING butchering and either skipping hen/deer drops in M2 or giving them as scatter drops (design choice; the Delphi game does not).

### 6.2 Drop position (`GetDropPosition`, `ObjBase.pas:1534-1584`; `DropItemDown` `1586-1646`; `DropGoldDown` `2301-2344`)
- Monsters use `nScatterRange = 3` (`ScatterBagItems` const `DropWide = 3`; gold `3`).
- `GetDropPosition(x, y, range)`: for `i = 1..range`: for `dy = -i..i` (outer) and `dx = -i..i` (inner): candidate `(x+dx, y+dy)`; take the FIRST candidate that has no item (`GetItemEx = nil`) and `bo2C` (cell flag 0 = walkable, no gate, no LIVING moving object; corpses allowed, `Envir.pas:1276-1314`). So the first item goes to `(x-1, y-1)` (top-left of the 3x3 square, which includes the centre), the next to `(x, y-1)`, `(x+1, y-1)`, `(x-1, y)`, ... then the 5x5, 7x7 squares. If none free: the walkable cell with the fewest items if that count < 8, else the monster's own cell.
- `Envir.AddToMap` for items (`Envir.pas:181-263`): a gold item merges into an existing gold item on the same cell while the sum <= 2000; any other item fails if the cell already holds >= 5 objects (the item is lost).
- Gold appearance (`GetGoldShape`, `M2Share.pas:3568-3578`): `Looks = 112`; `>=30` 113; `>=70` 114; `>=300` 115; `>=1000` 116 (index in `DnItems.wil`, `Share.pas:68`; client draws `g_WDnItemImages.Images[Looks]` centred in the cell, `PlayScn.pas:1273-1289`). Other items: `MapItem.Looks = StdItem.Looks` (`StdMode 45` random look) (`1620-1624`).
- `TMapItem` (`Grobal2.pas:1340-1349`): `Name, Looks, AniCount, Count (gold amount), DropBaseObject (who dropped), OfBaseObject (owner), dwCanPickUpTick (drop time), UserItem`.

### 6.3 Messages
- On drop: `SendRefMsg(RM_ITEMSHOW, Looks, itemId, x, y, name)` -> `SM_ITEMSHOW 610`: Recog = item id (a server pointer; any unique int works), Param = x, Tag = y, Series = Looks, body `EncodeString(name)` (`ObjBase.pas:5729-5736`, client `ClMain.pas:5032`, `5995-6020`). Name for gold is `金币`.
- Players also learn items by their own view scan: new items in the 12-cell square get `RM_ITEMSHOW`, lost ones `RM_ITEMHIDE` (`25598`, `25745-25757` / `19744-19770`; item discovery only for `RC_PLAYOBJECT`, `25582`).
- `SM_ITEMHIDE 611` (`5738-5745`): Recog = item id, Param = x, Tag = y. Gold pickup sends it to everyone in range (`SendRefMsg`); item pickup sends it only to the picker (`SendMsg(Self)`, `1747`); other players get it from their next view refresh.
- Item pickup adds to bag with `SM_ADDITEM 200`: Recog = player id, Series = 1, body `EncodeBuffer(TClientItem)` (`SendAddItem`, `ObjBase.pas:2094-2150`; client `ClMain.pas:5002-5006`, `ClientGetAddItem` decodes `sizeof(TClientItem)`). `TClientItem` = `TStdItem` (packed: `Name String[20]`(21 B), `StdMode, Shape, Weight, AniCount, Source, Reserved, NeedIdentify` bytes, `Looks u16`, `DuraMax, AC, MAC, DC, MC, SC, Need, NeedLevel, Price` u32 = 66 B) + `MakeIndex i32` + `Dura u16` + `DuraMax u16` (`Grobal2.pas:541-575`). Unpadded size 74; Delphi record alignment may make it 76 (INFERRED, see Open question 4). Bag UI is M3; M2 only needs it if items are really picked up.
- Gold pickup: `SM_GOLDCHANGED 653` (`RM_GOLDCHANGED`, `5927-5934`): Recog = new gold total, Param/Tag = gameGold lo/hi; client plays `s_money` and shows "N 金币" if gold increased (`ClMain.pas:5078-5085`).

### 6.4 Pickup rules (`CM_PICKUP`, `ObjBase.pas:4685-4688`; `ClientPickUpItem` `1664-1790`)
- Client sends `CM_PICKUP` with `Param = x, Tag = y` (own cell) when the player left-clicks his own cell or presses `Z` (`ClMain.pas:3613-3619, 2131, 2904`); auto-pickup exists but is off by default (`boAutoPuckUpItem = False`, `M2Share.pas:2181`). Server requires `x = m_nCurrX and y = m_nCurrY`, so ONLY the item on the player's own cell is taken (`Envir.GetItem(x,y)` returns the FIRST item object in the cell's list, `Envir.pas:694-722`).
- Ownership: `MapItem.OfBaseObject` = killer player (`AttackBaseObject`; `nil` if nobody tracked). If `now - dwCanPickUpTick > dwFloorItemCanPickUpTime` (2 min, Delphi `M2Share.pas:1798`, GeeM2 120000) the owner is cleared. Otherwise only the owner or a member of the owner's group may pick up; others get SysMsg `在一定时间以内无法捡起此物品！！！` (`g_sCanotPickUpItem`). The same expiry is applied by the view scan every refresh (`25596-25621`).
- Gold: `IncGold(count)` if `gold + count <= nHumanMaxGold` (Delphi 10,000,000, GeeM2 200,000,000), `RM_ITEMHIDE` broadcast, `GoldChanged`. Otherwise the pile goes back to the map (`1712-1740`).
- Item: needs bag space (`m_ItemList.Count < MAXBAGITEM`, else `背包已满`) and weight (`IsAddWeightAvailable`, else `物品太重，无法携带`) (`1766-1810`).
- Lifetime on the floor: removed when `now - dwAddTime > dwClearDropOnFloorItemTime` (Delphi 1 h `M2Share.pas:1797`, GeeM2 `ClearDropOnFloorItemTime=1800000` = 30 min) during a player's view scan of that cell (`25583-25595`); the object is disposed silently and the player gets `SM_ITEMHIDE` through the visibility diff.
- The pick-up message has no failure reply other than SysMsg; there is no `+GOOD/+FAIL` for it (it is not an action message, INFERRED).

---

## 7. Client side

### 7.1 Monster actor class and frame tables
- Client "race" = `RACEfeature(feature)` = low byte of the feature = server `RaceImg` (M1 §feature). `NewActor` (`PlayScn.pas:2145-2262`) picks the actor class by RaceImg: 0 human, 9 soccer ball, 13 `TKillingHerb`, 14 `TSkeletonOma`, 15 `TDualAxeOma`, 16 `TGasKuDeGi`, 17 `TCatMon`, 18 `THuSuABi`, 19 `TCatMon`, 32 `TScorpionMon`, 45 `TArcherMon`, 50 `TNpcActor`, else plain `TActor` (so RaceImg 10, 11 = base `TActor`). `m_wAppearance = APPRfeature`.
- Frame table = `GetRaceByPM(RaceImg, Appr)` (`Actor.pas:825-940`): RaceImg 10 -> `MA10`; 11 -> `MA11`; 13,14,17,18 -> `MA14`; 15 -> `MA15`; 16 -> `MA16`; 19, 45 -> `MA19`; 32 -> `MA24`; RaceImg 101 (幻影寒虎) -> NOT in the switch => nil => the actor draws nothing (GeeM2-only monster; skip it in M2).
- Table fields (`Actor.pas:62-71`): `ActStand/ActWalk/ActAttack/ActCritical/ActStruck/ActDie/ActDeath = {start, frame, skip, ftime}`; frame for direction `d` = `start + d*(frame+skip) + i` (8 directions, `CalcActorFrame` `1366-1453`); death-bones uses `ActDeath.start + dir`. Image index in the lib = `GetOffset(Appr) + frame` (`LoadSurface`, `Actor.pas:1936-1948`).
  | table | stand | walk | attack | struck | die | death |
  |---|---|---|---|---|---|---|
  | MA10 (yeti) | 0, 4f, skip4, 200ms | 64, 6f, skip2, 120 | 128, 4f, skip4, 150 | 192, 2f, skip0, 100 | 208, 4f, skip4, 140 | 272, 1f |
  | MA11 (hen, deer) | 0, 4f, skip6, 200 | 80, 6f, skip4, 120 | 160, 6f, skip4, 100 | 240, 2f, 0, 100 | 260, 10f, 0, 140 | 340, 1f |
  | MA14 (flower, skeleton, scarecrow, cats) | 0, 4f, skip6, 200 | 80, 6f, skip4, 160 | 160, 6f, skip4, 100 | 240, 2f, 0, 100 | 260, 10f, 0, 120 | 340, 10f, 100 |
  | MA15 (axe skeleton) | 0, 4f, 6, 200 | 80, 6f, 4, 160 | 160, 6f, 4, 100 | 240, 2f, 0, 100 | 260, 10f, 0, 120 | 1, 1f |
  | MA16 (maggot) | 0, 4f, 6, 200 | 80, 6f, 4, 160 | 160, 6f, 4, 160 | 240, 2f, 0, 100 | 260, 4f, 6, 160 | 0, 1f |
  | MA19 (half-orc, bat, spider, toad, guard) | 0, 4f, 6, 200 | 80, 6f, 4, 160 | 160, 6f, 4, 100 | 240, 2f, 0, 100 | 260, 10f, 0, 140 | 340, 1f |
  | MA24 (scorpion) | 0, 4f, 6, 200 | 80, 6f, 4, 160 | 160, 6f, 4, 100 (+Critical 240) | 320, 2f, 0, 100 | 340, 10f, 0, 140 | 420, 1f |
  (`Actor.pas:104-230`.) Walk plays one cell per animation; the client advances walk frames every 100 ms (`PlayScn.pas:957`), so a 6-frame walk takes ~600 ms (M1 §2.3 timing). `ActStand` idle animation: `m_nCurrentDefFrame` advances every 500 ms (`Actor.pas:2620-2625`). `ActStruck` frame time is `m_dwStruckFrameTime = max(80, 200 - Level*5)` ms using the ACTOR's `m_Abil.Level` (monsters: Level is 0 on the client unless set; INFERRED => 200 ms) (`Actor.pas:1553-1559`). Attack = 6 frames * 100 ms = 600 ms (MA11/14/19). Death: `ActDie` 10 frames * 120-140 ms then holds the last frame as `m_boDeath` stand frame (`Actor.pas:2115-2134 GetDefaultFrame`).
- Libraries (`MShare.pas:825-850`, `Share.pas:71`): `Data\Mon<(Appr div 10)+1>.wil` (Appr >= 1000 => `Graphics\Monster\<Appr>.wil`). `GetOffset(Appr)` (`Actor.pas:1015-1120`): `nrace = Appr div 10, npos = Appr mod 10`; `nrace 0: npos*280`, `1: *230`, `2,3,7..12: *360`, `15,16: *360`, ...
  | monster | Race / RaceImg / Appr | lib | offset |
  |---|---|---|---|
  | 鸡 | 51 / 11 / 160 | Mon17 | 0 |
  | 鹿 | 52 / 11 / 161 | Mon17 | 360 |
  | 稻草人 | 83 / 18 / 27 | Mon3 | 2520 |
  | 钉耙猫 | 81 / 17 / 26 | Mon3 | 2160 |
  | 多钩猫 | 81 / 17 / 25 | Mon3 | 1800 |
  | 半兽人 | 83 / 19 / 100 | Mon11 | 0 |
  | 森林雪人 | 83 / 10 / 1 | Mon1 | 280 |
  | 蛤蟆 | 83 / 19 / 162 | Mon17 | 720 |
  | 毒蜘蛛 | 82 / 19 / 163 | Mon17 | 1080 |
  | 食人花 | 85 / 13 / 10 | Mon2 | 0 |
  | 骷髅 / 战士 / 战将 | 86,88,89 / 14 / 20,22,23 | Mon3 | 0 / 720 / 1080 |
  | 骷髅精灵 | 89 / 14 / 150 | Mon16 | 0 |
  | 掷斧骷髅 | 87 / 15 / 21 | Mon3 | 360 |
  | 山洞蝙蝠 | 81 / 19 / 80 | Mon9 | 0 |
  | 蝎子 | 84 / 32 / 83 | Mon9 | 1080 |
  | 洞蛆 | 90 / 16 / 24 | Mon3 | 1440 |
  (Offsets computed from `GetOffset`; the `Mon*.wzl` files exist in the RAR list, `docs/research/shanda-rar-file-list.txt:407-440`, but only `mon3` is extracted in `packages/assets/source`; the rest need conversion for M2.)
- Drawing order and anchor: M1 §1.3/1.5 (actors at `(X(Rx), Y(Ry))`, sprite at `+ m_nPx/m_nPy + shift`; `m_nPx/Py` = lib offsets).
- Name/HP: names only for the focused (hovered) actor and the player (M1); no HP bar by default (`boShowRedHPLable = False`, `boShowHPNumber = False`, `M2Share.pas:2176-2177`; bars only via `SM_OPENHEALTH 1100` from the Taoist "mind reading" skill, `ObjBase.pas:3606-3612`). No damage numbers exist in this client (grep `damage` in Actor/DrawScrn/PlayScn: none besides a comment). No hit-spark effect: the only feedback is the `ActStruck` pose, the sound, and `Struck` shaking (none).
- Sounds (optional): struck/attack sound ids set in `RunSound`/`m_nStruckSound` (`Actor.pas:2278-2330`).

### 7.2 Mouse targeting and attack input (`ClMain.pas:2691-2745, 2780-2925, 2960-3008`)
- Left click: `GetAttackFocusCharacter(x, y, g_nDupSelection, sel, liveonly = TRUE)` (`PlayScn.pas:1902-1935`): first `GetCharacter` pixel pick, else a bounding-box search over actors `ccy-1 .. ccy+8` rows (a click above/below the sprite still selects it), skipping the player.
- If an actor was hit, not dead, not on a horse: it becomes `g_TargetCret` and `AttackTarget` is called when `race` is not human/guard/merchant AND the name has no `'('` (owned pets) OR Shift is held OR name colour is the enemy colour (`ENEMYCOLOR`) (`2850-2878`). `MouseTimerTimer` repeats `AttackTarget(g_TargetCret)` every timer tick while the button is held / the target lives (`2960-2995`); `g_TargetCret := nil` when it dies or leaves the view.
- Shift + left click with no actor: attack in place in the clicked direction: `tdir = GetNextDirection(me, clickCell)`, `CM_HIT + Random(3)` (`2879-2890`), subject to `CanNextAction and ServerAcceptNextAction and CanNextHit`.
- Left click on own cell: `SendPickup` (`2896-2906`). `Z` also picks up (`ClMain.pas:2122-2134`); `Ctrl+Z` toggles item names (`g_boShowAllItem`).
- Right click: select/turn/run; Alt + left click: sit/butcher (out of scope).
- `AttackTarget` details (`2691-2745`): adjacent (`|dx|<=1 and |dy|<=1`, target alive): send `CM_HIT` (or heavy if `StdMode 6`) with `tdir = GetNextDirection(me, target)`; not adjacent: walk (`caWalk` if within 2 else `caRun`) to `GetBackPosition(target)` (the cell behind the target relative to the player, `ClFunc.pas`), so the player follows the monster.
- Items on the ground: stored in `g_DropedItemList` by `SM_ITEMSHOW` (dedup by id), drawn in the row loop as `DnItems[Looks]` centred in the cell with `HALFX - w/2, HALFY - h/2`; hovered item is drawn bright (`DrawEffect ceBright`) (`PlayScn.pas:1273-1292, 1425-1460`); flashing effect uses `Prguse` flash frames when `BoFlash`; item names show only on hover (`g_FocusItem`, from `GetDropItems` `PlayScn.pas:1992+`, pixel-tested) or for names listed in the client "show item" list / `g_boShowAllItem` (`1441`). Picking up needs the click on your own cell (above) - so a "loot" flow = walk onto the item cell, click own cell or press Z.

---

## 8. Random calls that shape the distributions (seeded RNG notes)
`n` = `Random(n)` uniform `[0,n)`. Exact sequence order does not matter; the distributions do:
- Spawn: position `Random(2*range+1)` per axis; cluster branch `Random(100) < missionRate` then `+-Random(20)-10`; `Random(8)` direction; `Random(100) < CoolEye`; deer `Random(30) = 0` -> fleeing variant; meat quality `Random(...)` (animals only).
- Per-monster timers at creation: `m_dwHitTick = now - Random(3000)`, `m_dwWalkTick = now - Random(3000)` (first action is already "due" in up to the interval), `m_dwSearchTime = 3000 + Random(2000)` (TMonster) / `Random(1500) + 1500` (TATMonster).
- AI: `Wondering` `Random(20) = 0`, then `Random(4) = 1` turn (to `Random(8)`) else step forward; `GotoTargetXY` blocked-cell rotation `Random(3)` (0 -> turn the other way); `Struck` retarget `Random(6) = 0`; `Think` dup-mode `Random(8)`.
- Combat: damage `lo + Random(hi - lo + 1)` of attacker DC; hit test `attacker.HIT < Random(target.SPEED)` => miss; armour `lo(AC) + Random(hi - lo + 1)`; luck branch (none at luck 0). Durability only for players: weapon `Random(5) + 2`, armour `Random(10) + 5` and `Random(8) = 0` per slot.
- Drops (spawn time): per MonItems line `Random(M) <= N-1`; gold `Count div 2 + Random(Count)`; item `Dura = Round(DuraMax/100 * (20 + Random(80)))`; random upgrade `Random(MonRandomAddValue) = 0` (skip in M2). Drop cell order is deterministic (6.2); `ScatterBagItems` itself has no RNG.
- Death-time RNG: none for monsters (the `DropUseItems` `Random(30)` loops only apply to equipped slots).
- Player bag drop on death: `ScatterBagItems` all items; `DropUseItems` `Random(30) = 0` per equipped slot (15 if PK > 2) (`20689-20762`).
- Level-up and exp: no RNG.

## Open questions / uncertain
1. **GeeM2 monster speeds are slow**: `WALK_SPD` 1200-1500 ms and `ATTACK_SPD` 2500-3000 ms for most map-0 monsters (SPEED/HIT also small). Combined with the gate in 3.1 an aggressive scarecrow acts only every 1.5-1.75 s (steps AND attacks share the same gate). I follow the Delphi code literally; verify against the real feel (e.g. `LoadMonsterDB` clamps `max(200, ...)`; GeeM2 rows may have been written for a faster engine variant). If monsters feel too slow, the first thing to try is dropping the `m_dwWalkTick` gate for attacks (attack timer only) - not done in Delphi.
2. **Monsters attacking inside the safe zone**: no check found (1.5). Since the M1 spawn (289,618) is inside map-0 deer/scarecrow/hen squares, test play will have monsters near the start. Decide if M2 adds a "no monster target in `InSafeZone`" rule (non-original).
3. **Which config set for exp/timing**: Delphi default vs GeeM2 differ in `HighLevelKillMonFixExp` (0 vs 1), `HitIntervalTime` (900 vs 520), `HealthFillTime` (300 vs 450), `MonRandomAddValue` (10 vs 1), `FloorItemCanPickUpTime` (same 2 min), `ClearDropOnFloorItemTime` (1 h vs 30 min), `RegenMonstersTime` (200 vs 10 ms), `ProcessMonstersTime` (10 vs 250 ms), exp table for L46+. GeeM2 also has per-job `HealthFillTime_Human_*` keys (`!setup.txt:135-138`) that the Delphi source I read does not use (INFERRED: a later engine variant).
4. **`TClientItem` byte size** (74 vs 76 depending on record alignment) and old-client `TOClientItem` path (`m_nSoftVersionDateEx = 0`, `ObjBase.pas:2094-2150`): decide by the M1/M0 client behaviour; the client decodes `sizeof(TClientItem)` (`ClMain.pas:5002`). Needed for `SM_ADDITEM` on pickup (and `SM_BAGITEMS` at login which M1 may skip).
5. **Animal drops**: hens, deer, spiders, scorpions, maggots, flowers drop nothing on death in the Delphi code (butcher only). Butcher needs `CM_BUTCH 1007` + `CM_SITDOWN 3012`, `SM_BUTCH 637`, `SM_SKELETON` handling and `Alt+click` on the client. Recommend: skip for M2; hens/deer then give only exp. Also deer from `Random(30)` flee variant: `TChickenDeer.Run` flees 5 cells from the nearest player.
6. **TStickMonster 食人花, TSpitSpider 毒蜘蛛, TDualAxe 掷斧骷髅, 幻影寒虎 (RaceImg 101)** need new messages/art (`SM_DIGUP 20/DIGDOWN 21`, `SM_FLYAXE 22`, spit via `SM_HIT`) or have no client frame table; I only summarised them. Not read in detail: `TStickMonster` message handlers (`RM_DIGUP` -> `SM_DIGUP` body is `TMessageBodyWL`, `ClMain.pas:4970-4980`).
7. **`m_btHitPoint` check quirk**: `if AttackTarget.m_btHitPoint > 0` uses the TARGET's accuracy (probably an original bug); for GeeM2 data and normal players it is always true. Keep as `true`.
8. Not read: `m_nPowerRate` default (INFERRED 100 from `ObjBase.pas:15336` area), whether the player's own `SM_STRUCK` triggers a client "ActStruck" pose on `g_MySelf` (it does: `UpdateMsg(SM_STRUCK)` for all actors incl. self, `ClMain.pas:4844-4863`), exact `SM_SERVERCONFIG` content (affects `g_nHitTime`, run flags) - M1 listed it as optional; for M2 either send `wHitIime = 1020` or accept the client default 1400.
9. Player hit when target moved: the server hits whoever stands in the front cell at execution time, not the clicked monster; the client re-sends hits every ~1 s while the target lives, so no extra rule needed.

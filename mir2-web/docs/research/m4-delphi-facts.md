# Mir2 M4 research (skills: data, learn/train, casting, per-skill logic, status, summons, effects, sounds, UI)

Scope: M4 = "All three classes with skills, effects and sounds".
Source root: `/Users/yinyi/tmp/mir2-delphi-src/MIR2-origin-delphi/GameOfMir/` (server `M2Server/` GBK, client `MirClient/`). Line numbers = original file lines (same as the UTF-8 scratch copies `/tmp/m2r/s/*.pas` server, `/tmp/m2r/c/*.pas` client). `INFERRED` = not read directly.
GeeM2 data: `packages/assets/source/geem2/GEEM2.db` table `Magic` (104 rows), config `/tmp/m2r/geem2/setup.u8` (UTF-8 of `!setup.txt`).
Known earlier and NOT repeated: framing, TAbility, level table, `GetAttackPower`/kill exp (M1/M2), item/equip/death (M3).
NOTE: this Delphi source is a GeeM2/LEG-style extended server (skills up to id 113, heroes). Many branches are post-1.76; only 1.76 ones are listed.

---

## 1. Magic data (Q1)

### 1.1 Table columns -> `TMagic` (`Grobal2.pas:633-651`, loader `LocalDB.pas:338-410`)
| Column | Field | Meaning |
|---|---|---|
| MagID | wMagicId | skill id; rows with id 0 are dropped (`LocalDB.pas:392`) |
| MagName | sMagicName | Chinese name (also sent to client) |
| EffectType | btEffectType | sent to the client only in `SM_MAGICFIRE` (Series low byte, `Magic.pas:496`); client picks the effect CLASS from it (`TMagicType`, see Q7). 0 = warrior/no-effect skill (client `UseMagic` skips MP check and sends the toggle form, `ClMain.pas:2362-2392`) |
| Effect | btEffect | effect number: sent in `SM_SPELL` (Series) and `SM_MAGICFIRE` (Series high byte); client uses it for the cast animation and the effect sprite set (Q7) |
| Spell | wSpell | base MP cost |
| DefSpell | btDefSpell | extra flat MP cost |
| Power / MaxPower | wPower / wMaxPower | base power range, `MPow` = `Power + Random(MaxPower-Power)` (`Magic.pas:55-58`) |
| DefPower / DefMaxPower | btDefPower / btDefMaxPower | flat bonus range added by `GetPower` (below) |
| Job | btJob | 0 warrior, 1 wizard, 2 taoist |
| NeedL1..3 | TrainLevel[0..2] | character level needed to have skill level 1, 2, 3 (**NeedL4 is read as NeedL3** `:402`) |
| L1Train..3 | MaxTrain[0..2] | training points needed to reach next level (see Q2) |
| Delay | dwDelayTime | ms; client uses it for per-skill cooldown (Q3) |
| Descr | sDescr | text, empty for 1..33 |
| MaxTrainLv | btTrainLv | **ignored**: loader hard-codes `btTrainLv := 3` (`:409`) so max skill level is 3, the divisor in `GetPower` is 4 |
Columns NeedL4..15, CanUpgrade, MaxUpgradeLv are not loaded (post-1.76 skill levels 4+).

`GetPower(p) = Round(p / (btTrainLv+1) * (btLevel+1)) + (DefPower + Random(DefMaxPower-DefPower))` (`Magic.pas:59-63`, copies inside `DoSpell` `:243-246`). `GetPower13(n)`: `d10=n/3; Round((n-d10)/(4)*(lvl+1) + d10 + DefPower + Random(DefMax-DefPower))` (`:64-72`). Skill level 0..3 => factor 1/4, 2/4, 3/4, 4/4. NOTE Delphi `Random(0)` = 0, so DefMax=DefPower gives exactly DefPower.

### 1.2 1.76 skills in GeeM2 (rows 1..33; use these)
Columns: id, name, job (W/Z/T = warrior/wizard/taoist), NeedL1/2/3, L1Train/L2/L3, Spell(+Def), Power-MaxPower (+DefPower-DefMax), Delay, Effect.
| id | Name (CN / EN) | J | Need L1,2,3 | Train 1,2,3 | MP Spell+Def | Power (Def) | Delay | Eff |
|---|---|---|---|---|---|---|---|---|
| 1 | 火球术 Fireball | Z | 7,9,11 | 20,35,70 | 4+1 | 8-8 (2-2) | 60 | 1 |
| 2 | 治愈术 Healing | T | 7,11,16 | 15,35,70 | 7+0 | 14-14 (0) | 40 | 2 |
| 3 | 基本剑术 Fencing | W | 7,9,12 | 27,60,130 | passive | - | 0 | 0 |
| 4 | 精神力战法 Mental Strength | T | 9,12,15 | 35,130,270 | passive | - | 0 | 0 |
| 5 | 大火球 Great Fireball | Z | 15,18,21 | 200,270,350 | 3+5 | 6-6 (10-10) | 60 | 3 |
| 6 | 施毒术 Poisoning | T | 14,17,20 | 70,130,270 | 4+0 | - | 40 | 4 |
| 7 | 攻杀剑术 Slaying | W | 15,17,20 | 50,110,180 | passive/toggle | - | 0 | 5 |
| 8 | 抗拒火环 Repulsion (Fire Ring) | Z | 12,15,19 | 50,130,220 | 8+0 | 1-1 | 30 | 6 |
| 9 | 地狱火 Hellfire | Z | 16,20,24 | 40,200,350 | 10+10 | 14-14 (6-6) | 60 | 7 |
| 10 | 疾光电影 Lightning Beam | Z | 26,29,32 | 300,600,1200 | 30+30 | 12-12 (12-12) | 100 | 8 |
| 11 | 雷电术 Thunderbolt (Lightning) | Z | 17,20,23 | 80,200,350 | 12+6 | 8-28 (9-9) | 100 | 9 |
| 12 | 刺杀剑术 Thrusting | W | 22,24,27 | 200,350,600 | passive/toggle | - | 0 | 13 |
| 13 | 灵魂火符 Soul Fireball | T | 18,21,24 | 130,270,400 | 5+2 | 8-8 (3-3) | 60 | 10 |
| 14 | 幽灵盾 Soul Shield | T | 22,24,26 | 200,350,700 | 15+0 | - | 40 | 11 |
| 15 | 神圣战甲术 Bless Armour | T | 25,27,29 | 400,600,1000 | 15+0 | - | 40 | 12 |
| 16 | 困魔咒 Trap Hexagon | T | 28,30,32 | 250,500,1000 | 10+5 | - | 50 | 14 |
| 17 | 召唤骷髅 Summon Skeleton | T | 19,22,26 | 100,200,350 | 16+8 | - | 50 | 15 |
| 18 | 隐身术 Hide (Cloak) | T | 20,23,26 | 130,270,530 | 5+0 | - | 50 | 16 |
| 19 | 集体隐身术 Mass Hide | T | 21,25,29 | 130,270,530 | 10+0 | - | 50 | 17 |
| 20 | 诱惑之光 Taming (Charm) | Z | 13,18,24 | 53,110,220 | 3+3 | 3-3 | 60 | 18 |
| 21 | 瞬息移动 Teleport | Z | 19,22,25 | 35,100,200 | 10+8 | - | 50 | 19 |
| 22 | 火墙 Fire Wall | Z | 24,28,33 | 400,1000,2000 | 20+25 | 3-3 (3-3) | 120 | 20 |
| 23 | 爆裂火焰 Fire Explosion | Z | 22,25,28 | 300,500,1000 | 15+10 | 8-8 (6-6) | 60 | 21 |
| 24 | 地狱雷光 Thunder Storm | Z | 30,32,34 | 400,800,1200 | 35+20 | 10-30 (10-30) | 60 | 22 |
| 25 | 半月弯刀 Half Moon | W | 26,28,31 | 500,800,1400 | toggle (3 MP) | - | 0 | 23 |
| 26 | 烈火剑法 Flaming Sword | W | 35,37,40 | 200,400,600 | toggle (7 MP) | - | 0 | 24 |
| 27 | 野蛮冲撞 Shoulder Dash (Rush) | W | 30,32,34 | 300,400,600 | 15+0 | - | 0 | 25 |
| 28 | 心灵启示 Spiritual Revelation (show HP) | T | 23,25,28 | 150,2500,400 | 16+0 | - | 40 | 26 |
| 29 | 群体治愈术 Mass Healing | T | 31,33,36 | 200,400,800 | 12+30 | 10-10 (4-4) | 40 | 27 |
| 30 | 召唤神兽 Summon Shinsu | T | 35,37,40 | 200,400,600 | 16+24 | - | 120 | 28 |
| 31 | 魔法盾 Magic Shield | Z | 31,34,38 | 300,700,1000 | 20+30 | - | 0 | 29 |
| 32 | 圣言术 Turn Undead (Holy Word) | Z | 32,35,39 | 300,700,1000 | 50+40 | - | 120 | 30 |
| 33 | 冰咆哮 Ice Storm (Blizzard) | Z | 35,37,40 | 400,800,1200 | 12+30 | 12-12 (14-14) | 60 | 31 |
EffectType per row (GeeM2 col 3): id1:1 2:2 3:0 4:0 5:1 6:2 7:0 8:4 9:5 10:6 11:7 12:0 13:8 14:9 15:9 16:10 17:4 18:4 19:8 20:2 21:4 22:4 23:2 24:4 25:0 26:0 27:0 28:2 29:2 30:4 31:4 32:2 33:2. Read it from the DB, do not hard-code. Example full row: `1|火球术|EffectType1|Effect1|Spell4|Power8|Max8|DefSpell1|DefPower2|DefMax2|Job1|7/20,9/35,11/70|Delay60`.
Note 2500 in id 28 L2Train is the real GeeM2 value (typo in data, keep or fix to 250 - INFERRED a typo).

### 1.3 Rows to skip (post 1.76 / hero / other)
- ids 34+ : 41 狮子吼, 44 寒冰掌, 45 灭天火, 48 气功波, 50 无极真气, 55 召唤月灵, 56 逐日剑法, 58 流星火雨, 40 双龙斩, 42 龙影剑法, 43 雷霆剑法, 49 净化术, 71 擒龙手, 74 分身术, 1001-1025 (all 4th-5th stage skills). The first 46 rows are 1..33 plus these; the next block (rows named `英雄...`) are **hero duplicates with the same MagID** (second occurrence of ids 1..33 etc.), skip any row whose name starts with `英雄` (they would collide with the human rows on `MagID`).
- Skill ids >40 are also blocked for old clients (`Magic.pas:263`).

---

## 2. Learning and training (Q2)

### 2.1 Skill books (`ObjBase.pas:17340-17400` eat, `23443-23477` ReadBook)
- Eating (double-click) a StdMode 4 item calls `ReadBook`; on success the book is consumed. `FindMagic(StdItem.Name)` = the Magic whose **name equals the item name** (first match in table order, so human rows win over `英雄...` rows).
- Rejected silently when: skill already known (`IsTrainingSkill`), `Magic.Job` is not 99 and not the char job, or `char level < TrainLevel[0]` (= `NeedL1`). **There is no failure message** in this source (client just keeps the book; the book is not deleted).
- New skill: `btLevel = 0, nTranPoint = 0, btKey = 0`, appended to `m_MagicList` (max `HOWMANYMAGICS = 20`, `Grobal2.pas:72`; the 20 limit is not checked in `ReadBook`, INFERRED from client array size), `RecalcAbilitys` (refreshes `m_MagicXxxSkill` pointers for warrior skills, `ObjBase.pas:18560-18650`), then `SM_ADDMAGIC`.
- Right after a book that gives Thrusting / Half Moon the server turns the toggle ON and sends `+LNG` / `+WID` (`17376-17391`).
- GeeM2 books (GEEM2 `StdItems`): Idx for skill ids 1..33 in order: 14,15,16,19,27,28,29,89,90,91,92,93,94,95,105,149..158,183..190 (Name = skill name, StdMode 4, Shape = job code 0 W / 1 Z / 2 T, price 500..20000). Full list by `select Idx,Name,Price from StdItems where StdMode=4 and Name in (select MagName from Magic where MagID<=33)`. Books Idx 353+ are post-1.76 / hero.
- New characters have **no skills**; Fireball/Healing items only via `AddItemSkill` (equipment effect, `ObjBase.pas:18666-18690`, names `g_Config.sFireBallSkill='火球术'`, `sHealSkill='治愈术'`), not used in the 1.76 flow. Starting skills therefore come from shop books (M5 NPC: BookMan sells them). INFERRED for TS: also give each class a free first book if desired (design decision).

### 2.2 `TUserMagic` (`Grobal2.pas:813-819`) and `TClientMagic` (`:652-657`)
- Server: `MagicInfo*, btLevel (0..3), wMagIdx (= MagicID), nTranPoint (int), btKey (byte; 0 = none, otherwise the ASCII char code of the hotkey)`.
- Wire `TClientMagic` (84 B, `Key Char, Level u8, CurTrain int32, Def TMagic`): `Def` carries the whole TMagic row (id, name, effectType, effect, spell, power, TrainLevel[4], MaxTrain[4], trainLv, job, delay, defSpell, defPower, maxPower, defMaxPower, descr). The client reads **everything it needs for MP check, cooldown, effect and window text from `Def`**; TS can send a compact subset: `id, level, curTrain, key`, with the rest from shared data.
- Persistence: level, key, train point per skill (M3 SQLite table to add: char_id, magic_id, level, train, key).

### 2.3 Messages
| Msg | Layout | Source |
|---|---|---|
| `SM_SENDMYMAGIC` | Series = count; body = `EncodeBuffer(TClientMagic)+'/'` per skill; sent once at login via `RM_SENDMYMAGIC` (`ObjBase.pas:16573`, builder `16963-16982`); client replaces its list (`ClMain.pas:6096-6117`) | |
| `SM_ADDMAGIC` | Series = 1; body = one TClientMagic (`23496-23505`); client appends (`ClMain.pas:6074-6081`) | |
| `SM_DELMAGIC` | Recog = magic id (`23507-23511`) | |
| `SM_MAGIC_LVEXP` | Recog = magic id, Param = level, Tag/Series = lo/hi of train points (`ObjBase.pas:5829-5836`); client sets Level + CurTrain (`ClMain.pas:6119-6130`) | |
| `CM_MAGICKEYCHANGE 1008` | client Recog = magic id, Param = key char code (0 clears) (`ClMain.pas:3657`); server just sets `UserMagic.btKey` (`ObjBase.pas:4747, 17506-17519`), no ack | |
- Key binding is client-driven: skill window F-key assignment (Q8); in play the client looks up `GetMagicByKey(Key)` (`ClMain.pas:2350-2360`). The key chars are `'1'..'8'` after F1..F8 mapping (Q8).
- Level-up message is delayed: after a successful level-up the server sends `SM_MAGIC_LVEXP` with 800 ms delay (`SendUpdateDelayMsg`, `ObjBase.pas:21842`); after a plain train gain it sends 1000 ms later (warrior melee: 3000 ms).

### 2.4 Training
- Every successful cast (`boTrain=True`) while `btLevel < 3` and `TrainLevel[btLevel] <= char level`: `nTranPoint += Random(3)+1` (1..3; x3 when `m_boFastTrain`, unset by default), then `CheckMagicLevelup` (`Magic.pas:705-716`, `ObjBase.pas:21815-21848`). **Note: the required char level is `TrainLevel[btLevel]` = the NeedL entry for the NEXT level** (e.g. Fireball at skill level 0 trains only when char level >= 7... skill level 1 needs 9, level 2 needs 11).
- Level-up when `MaxTrain[btLevel] <= nTranPoint`: `nTranPoint -= MaxTrain[btLevel]`, `btLevel += 1`. `MaxTrain[0..2] = L1Train..L3Train`. E.g. Fireball needs 20 / 35 / 70 points (avg 2 per cast => about 10 / 18 / 35 casts). Max level 3 (hard-coded, `btTrainLv=3`).
- `boTrain` is true only when the spell had an effect on a target: e.g. damage spells only when the target race `>= RC_ANIMAL (50)` (monsters, not players), see per-skill notes.
- Warrior passives train on hits: Fencing (3) on every damaging hit `Random(3)+1`; Slaying (7) only when the power hit fired; Thrusting/HalfMoon/FlamingSword/Crs +1 per damaging hit of that mode; Shoulder Dash `Random(3)+1` per successful rush (`ObjBase.pas:22216-22390`, `9111-9140`). Spirit (4) uses `m_MagicOneSwordSkill` too (taoist melee; `18632-18640`).
- On level up, `sub_4C713C` (`9879-9883`): skill 28 at level >= 2 enables `m_boAbilSeeHealGauge`.
- Levels 1-3 passive bonuses (`RecalcAbilitys` `18586-18650`): Fencing `HitPoint += Round(9/3*lv)`, Slaying `HitPoint += Round(3/3*lv)`, Spirit (4) `HitPoint += Round(8/3*lv)`; Slaying `nHitPlus = DEFHIT + lv`; Flaming Sword `nHitDouble = 4 + lv*4`. (DEFHIT = 5 in M1 doc; INFERRED to still apply.)

---

## 3. Casting flow (Q3)

### 3.1 Client side (`ClMain.pas:2362-2460`)
1. Key pressed -> `UseMagic(tx,ty,pcm)`. MP gate: `Def.wSpell + Def.btDefSpell <= MP` (client uses the **level-0 cost**, not the scaled cost), or `EffectType==0` (warrior toggles).
2. Warrior (`EffectType==0`): sends `CM_SPELL` with `Recog = MakeLong(dir, 0)`, `Tag = magic id`, no target. Cooldown in the client: Flaming Sword id 26 blocks 10 s since last use, Shoulder Dash id 27 blocks 3 s (`ClMain.pas:2371-2378`); other toggles gated by `g_dwSpellTime` 500 ms.
3. Other skills: target = `g_FocusCret` (mouse hover) or locked target (`g_boMagicLock`); ids 2,14,15,19 (Healing, Soul Shield, Bless Armour, Mass Hide) always use the hovered actor (so they can target self / friends). No target => tile under mouse (`CXYfromMouseXY`, `targid=0`). Direction `GetFlyDirection(390,175,tx,ty)`.
4. Needs `CanNextAction and ServerAcceptNextAction` (no action in progress, no lock). Sets `g_dwMagicDelayTime = 200 + Def.dwDelayTime` (client side wait before next spell) and `g_dwMagicPKDelayTime = 300+Random(1100)` if target is a player. Queues `CM_SPELL` action (`Actor.pas:1537-1545`: `RealActionMsg.Dir := MagicSerial; msg.Ident := SM_SPELL-style`), which plays the cast animation locally, then `SendSpellMsg` (`ClMain.pas:3586-3595`).
5. `ActionLock = TRUE` until `#+GOOD<tick>` or `#+FAIL<tick>` from the server (`ClMain.pas:4213-4230`).

### 3.2 Wire: `CM_SPELL 3017`
`Recog = MakeLong(targetX, targetY)`, `Param = LoWord(targetId)`, `Tag = magicId`, `Series = HiWord(targetId)` (`ClMain.pas:3590`; server decode `UsrEngn.pas:1647-1665`: `wParam=Tag(magic id), nParam1=X, nParam2=Y, nParam3=target id`). Toggle skills: X = direction.

### 3.3 Server `ClientSpellXY` (`ObjBase.pas:8964-9240`) -> `TPlayObject.DoSpell` (`21857-21876`) -> `TMagicManager.DoSpell` (`Magic.pas:216-731`)
1. Reject when `not m_boCanSpell`, dead, or paralysed (`m_wStatusTimeArr[POISON_STONE]` != 0 unless `ParalyCanSpell`, GeeM2 `ParalyCanSpell=0`, `setup.u8:875`). Skill not known (`GetMagicInfo(id)`) => reject.
2. Speed check (non-warrior): `elapsed = now - m_dwMagicAttackTick`; must be `>= m_dwMagicAttackInterval = Delay + MagicHitIntervalTime`. **GeeM2 `MagicHitIntervalTime=450` (`setup.u8:997`; source default 800)**. Too early => message is delayed/re-queued (anti-speed-hack) or rejected with `#+FAIL`. For a TS server: reject / ignore a cast arriving sooner than `Delay + 450` ms after the last accepted one. Also `HitIntervalTime=520` for melee (`setup.u8:996`), `Run/Walk/LongHitIntervalTime=200`.
3. Warrior skills (`IsWarrSkill`: ids 3,4,7,12,25,26,27 + 34,38) skip the interval and the MP deduction in `DoSpell` (`IsWarrSkill` -> `Result:=False`, no MagicManager); handled in the `case` of `ClientSpellXY`:
   - 3, 4, 7: just accepted (`Result:=True`).
   - 12 Thrusting / 25 Half Moon: **toggle** `m_boUseThrusting` / `m_boUseHalfMoon`; sends `+LNG`/`+ULNG` / `+WID`/`+UWID` tag to the client and sys msg (text `sThrustingOn/Off`, `sHalfMoonOn/Off`). Both turn ON right after learning the book (`ObjBase.pas:17376-17391`). On login only Thrusting is switched ON automatically (`+LNG`, `16602-16606`); Half Moon starts OFF each login (toggle state is not saved).
   - 26 Flaming Sword: `AllowFireHitSkill` (>10 s since last, sets `m_boFireHitSkill`, sys msg "fire spirits summoned"), then deducts `GetSpellPoint` MP, sends `+FIR`.
   - 27 Shoulder Dash: `> 3 s` since last (`m_dwDoMotaeboTick`); direction := `nTargetX`; deducts MP; `DoMotaebo` (see Q4.1).
4. Normal spells: direction = toward target; `CretInNearXY(target, x, y)` keeps the target only if it is within 1 tile (`CretInNearXY` ~ |dx|<=1,|dy|<=1) of the clicked tile, and then x,y := target position. `TPlayObject.DoSpell`: `MP < GetSpellPoint` => silently fail (no message; result False => `RM_MAGICFIREFAIL`). Else **MP is deducted first** (`DamageSpell`, `HealthSpellChanged`) and stays spent even if the spell fails.
5. `MagicManager.DoSpell`: reject if `|x - castX| > nMagicAttackRage` or `|y - castY| > nMagicAttackRage` (GeeM2 `MagicAttackRage=9`, `setup.u8:906`, source default 8) -> returns False (no `SM_SPELL`, MP spent). Then `SendRefMsg(RM_SPELL, btEffect, x, y, magicId)` to everyone **but the caster** (`ObjBase.pas:5346-5353`; caster animates itself from step 4 of the client). Skills with id > 40 are also refused for old clients.
6. Per-skill switch (Q4). Result flags: `boSpellFail` (=> no fire message, DoSpell returns False => `RM_MAGICFIREFAIL` to the caster only), `boSpellFire` (default True), `boTrain`.
7. At the end (`Magic.pas:696-722`): if not failed and `boSpellFire`, `SendRefMsg(RM_MAGICFIRE, 0, MakeWord(EffectType, Effect), MakeLong(x,y), targetObj)` to all in view incl. the caster. Teleport (21) sends it earlier and sets `boSpellFire=False`. Then training (Q2.4). Then `#+GOOD<tick>` is sent to the caster (`ObjBase.pas:5227-5233`); if `ClientSpellXY` returned False with `dwDelayTime == 0` the caster gets `#+FAIL<tick>`.
8. `SM_SPELL` (`RM_SPELL`): Recog = caster id, Param = X, Tag = Y, Series = Effect number, body = decimal string of magic id (`ObjBase.pas:5346-5353`; client `ClMain.pas:4737-4739`, `UseMagicSpell` `2456-2470`). It starts the cast animation + `EffectNumber` on observers.
9. `SM_MAGICFIRE`: Recog = caster id, Param = targetX, Tag = targetY, Series = `MakeWord(EffectType, Effect)` (low byte EffectType, high byte Effect), body = `EncodeBuffer(int32 targetObjectId)` (`ObjBase.pas:5814-5822`; client `4741-4746`, `UseMagicFire` `2472-2490`). The client then spawns the flying/explosion object (Q7). The actual damage lands **600-1200 ms later** (server-side delay), see Q4.
10. `SM_MAGICFIRE_FAIL`: Recog = caster id; client cancels the pending cast state (`Actor.pas:1708-1713`), no animation fired. Only sent to the caster (`SendDefMessage`).
11. Delays (server `SendDelayMsg`): single-target bolts (Fireball, Great Fireball, Thunder, Soul Fire) hit after 600 ms (Soul Fire 1200 ms); line spells (Hellfire, Lightning Beam) after 600 ms each; Healing heal tick 800 ms; Mass Hide 800 ms; AoE explosion types hit immediately (no delay: client explosion plays instantly).
12. MP cost: `GetSpellPoint = Round(Spell/4 * (level+1)) + DefSpell` (`ObjBase.pas:21698-21701`); Delphi `Round` = banker's rounding (x.5 -> even). Warrior toggles: Half Moon `DefSpell(3) + Round(0/4*..)` = 3 MP per swing (`AttackDir` `18690-18700`); Flaming Sword 7 MP once per use; Shoulder Dash 15 MP.
13. `m_nSpellTick` / HP-MP regen penalties: casting lowers `m_nSpellTick` by 450 (`ObjBase.pas:9015-9016`), delaying MP regeneration; not needed for M4.

---

## 4. Per-skill server logic (Q4)

Notation: `MC/SC/DC` = `LoWord`..`HiWord` of the char's WAbil (min..max, includes gear). `GetPower(p)` = `Round(p/4*(lv+1)) + DefPower` (+`Random(DefMax-DefPower)`); `MPow` = `Power + Random(MaxPower-Power)` (Delphi `Random(0)`=0). `GAP(base, range)` = `GetAttackPower` (`ObjBase.pas:2416-2449`): luck>0: `Random(10-min(9,luck))==0 ? base+range : base+Random(range+1)`; luck<0: `Random(10-|luck|)==0 ? base : base+Random(range+1)`; luck 0: `base+Random(range+1)`; then x`m_nPowerRate/100` (player, default 100). `magStruckDamage` (`22441-22456`): `dmg = max(0, dmg - (MAC_lo + Random(MAC_hi-MAC_lo+1)))`, +`btUndead` add-on if target undead, then if the target has Magic Shield `dmg = Round(dmg/100 * (shieldLevel+2) * 8)` and shield time -3 s (min 1). Magic damage lands as `RM_MAGSTRUCK` on the target which also applies the same MAC reduction (`ObjBase.pas:4500-4520`) and sends `SM_STRUCK`-family to clients (HP bar, struck anim, sound). Hit check for all bolt spells: `IsProperTarget(target)` (attack mode / PK / safe-zone rules, M2/M6), `MagCanHitTarget` (a straight Bresenham-like walk caster->target must reach target through valid cells, <=13 steps, `ObjBase.pas:24055-24089`), anti-magic roll `target.m_nAntiMagic` (monster stat, M2): bolt spells pass when `m_nAntiMagic <= Random(10)` (0 = always).
Training flag `boTrain`: when the target race >= `RC_ANIMAL (50)` i.e. a monster (not player/NPC).

### 4.1 Warrior (all passive/toggle; melee path in `_Attack`, `ObjBase.pas:21967-22410`)
Hit idents sent by the client (decided in `AttackTarget`, `ClMain.pas:2690-2740`): plain `CM_HIT 3014` (weapon StdMode 6 uses `CM_HEAVYHIT 3015`), `CM_BIGHIT 3016`, `CM_POWERHIT` (Slaying), `CM_LONGHIT` (Thrusting), `CM_WIDEHIT` (Half Moon), `CM_FIREHIT` (Flaming Sword). Server `ClientHitXY` (`8751-8830`) maps them to `AttackDir` modes: HIT 0, HEAVYHIT 1, BIGHIT 2, POWERHIT 3, LONGHIT 4, WIDEHIT 5, FIREHIT 7 (CRSHIT 8, TWINHIT 9 post-1.76). Same-tile requirement: `nX==m_nCurrX && nY==m_nCurrY`. Hit interval `HitIntervalTime` = 520 ms minus `m_nHitSpeed * btItemSpeed`, floor 0 (`8751-8785`; `btItemSpeed` ClientConf, INFERRED 60).
- Base physical damage: `nPower = GAP(DC_lo, DC_hi-DC_lo)`; then target AC (`GetHitStruckDamage`: `dmg - (AC_lo + Random(AC_hi-AC_lo+1))`, min 0, `22414-22439`); accuracy: miss if `m_btHitPoint < Random(target.m_btSpeedPoint)` (`22128-22136`, target hit point> 0). Weapon loses dura `Random(5)+2 - btWeaponStrong` per damaging hit (`22403`).
- 3 Fencing (Basic Sword): passive accuracy `HitPoint += Round(9/3*lv)` (lv0 0, lv1 3, lv2 6, lv3 9). Train: +Random(3)+1 per damaging hit of any mode (`22290-22306`).
- 7 Slaying: client flag `PWR` armed by the server counter: `m_btAttackSkillCount = 7 - lv`, a random number `m_btAttackSkillPointCount = Random(count)`; each normal swing decrements; when equal the server sends `+PWR` (`ObjBase.pas:8810-8826`). Client then sends the next swing as `CM_POWERHIT` (anim `SM_POWERHIT`). Damage `+ nHitPlus` where `nHitPlus = DEFHIT + lv` (`22078-22083`); also hit-point bonus `Round(3/3*lv)`. Trains only when the power hit connects. No MP cost.
- 12 Thrusting (Ergum): toggle (above). Client sends `CM_LONGHIT` when the target is exactly 2 tiles away in the facing direction (`TargetInSwordLongAttackRange`), else normal hit. Server `SwordLongAttack`: `nSecPwr = Round(nPower / (3+2) * (lv+2))` (btTrainLv=3 -> `/5*(lv+2)`: lv0 40%, lv1 60%, lv2 80%, lv3 100% of normal DC), then `x SwordLongPowerRate(100)/100`, damages the target at distance 2 (`GetNextPosition(dir,2)`) via `DirectAttack` (own accuracy roll, AC reduction through `StruckDamage`? NOTE: `DirectAttack` calls `StruckDamage(nSecPwr)` directly, i.e. **no AC reduction**, `22000-22022`). The normal-hit victim at distance 1 is hit as a normal attack. Trains +1.
- 25 Half Moon (Banwol): toggle. Client sends `CM_WIDEHIT` when `MP >= 3` (any target). Server `AttackDir` first charges `DefSpell + GetMagicSpell` = 3 MP (if MP is 0 it degrades to a normal hit). `SwordWideAttack`: `nSecPwr = Round(nPower / (3+10) * (lv+2))` (lv0 15%, lv1 23%, lv2 31%, lv3 38% of DC) on three cells around: directions `(dir + [7,1,2]) mod 8` (`g_Config.WideAttack = (7,1,2)`, `M2Share.pas:1645`), each `DirectAttack` (no AC reduction). The primary target also gets the normal hit. Trains +1.
- 26 Flaming Sword (Fire sword): `+FIR` sent after a successful use (`AllowFireHitSkill`: >10 s since last, MP `GetSpellPoint` = 7 at all levels since Spell=0, DefSpell=7). Client arms `g_boNextTimeFireHit` and sends the next hit as `CM_FIREHIT` if `MP >= 7` (not charged again at hit). `nPower += Round(nPower/100 * (nHitDouble*10))`, `nHitDouble = 4 + lv*4`: +40%/+80%/+120%/+160% (`22084-22094`). One use per arm; 10 s cooldown also client-side. Trains +1. Sys msg `sFireSpiritsSummoned`.
- 27 Shoulder Dash (Mootebo): `CM_SPELL` Tag 27, X = direction; 3 s cooldown (server `m_dwDoMotaeboTick`), 15 MP. `DoMotaebo` (`ObjBase.pas:21708-21800`): pushes the monster in front (`CanMotaebo`: dasher level > target level, `Random(20) < lv*4 + 6 + (levelDiff)`, `IsProperTarget`) up to `max(2, lv+1)+1` times, moving the dasher forward each time (`RM_RUSH`); lv3 also pushes the unit behind. On a blocked path: dasher takes `Random(n*10)+(n+1)*3` damage (`RM_STRUCK`) with message "冲撞力不够" (`sMateDoTooweak`); damage to the pushed target `Random((n24+1)*10) + (n24+1)*10`, minus AC. Trains +Random(3)+1 on success. Client anim: `SM_RUSH`/`SM_RUSHKUNG`. Details are long; a simplified TS version (push one tile + damage) is acceptable (design decision).
- 4 Spirit (Mental Strength, taoist passive): accuracy bonus `Round(8/3*lv)`; trains on melee hits as Fencing (`m_MagicOneSwordSkill`).
- Skill 3 for taoist/wizard is not learnable (job check).

### 4.2 Wizard
Common: caster MP deducted before; targets must be in `MagicAttackRage`(9). Power uses MC range: `GAP(GetPower(MPow) + MC_lo, MC_hi - MC_lo + 1)`.
- 1 Fireball / 5 Great Fireball (`Magic.pas:272-298`): needs `MagCanHitTarget`, `IsProperTarget`, `AntiMagic <= Random(10)` and target within 1 tile of the aimed tile. Fireball base `MPow = 8`, `DefPower 2`: lv0 `Round(8/4*1)+2 = 4`, lv3 `8+2 = 10`, plus MC roll. Great Fireball `Power 6, Def 10`: lv0 `Round(6/4)=2 +10 = 12`, lv3 `6+10 = 16`. `SendDelayMsg(RM_DELAYMAGIC, power, tile, rage=2, target, 600 ms)` -> after 600 ms the server checks `magStruckDamage>0`, `SetTargetCreat`, **for monsters (`race >= RC_ANIMAL`) power /= 1.2**, and if the target is still within 2 tiles of the aimed tile sends `RM_MAGSTRUCK` (`ObjBase.pas:4565-4584`). `boTrain` if monster. If a check fails the result stays True (no FAIL), the spell just misses; MagicFire is still sent with the target nil only when `TargeTBaseObject := nil` was set.
- 8 Repulsion (Fire Ring, `MagPushArround`, `Magic.pas:146-170`): all visible actors within 1 tile, alive, not the caster, `caster level > target level`, not `m_boStickMode`: pushed when `Random(20) < 6 + lv*3 + levelGap` and `IsProperTarget`; push distance `1 + max(0, lv-1) + Random(2)` tiles away from caster (`CharPushed(dir, n)`). Trains when >=1 pushed. No damage.
- 9 Hellfire (`Magic.pas:350-360`): direction toward target; line of 5 tiles from the caster (first cell adjacent), `MagPassThroughMagic` (`ObjBase.pas:2536-2574`) iterates up to 13 cells from the first tile toward the end tile hitting every proper target (anti-magic roll) with `RM_MAGSTRUCK` delay 600 ms; power `GAP(GetPower(MPow)+MC_lo, ...)`, `Power 14, DefPower 6`. Not x1.5 vs undead. `SM_MAGICFIRE` target tile = 5 tiles ahead.
- 10 Lightning Beam: same with 8 tiles, undead x1.5 (`Round(power*1.5)`), `Power 12, Def 12`.
- 11 Thunderbolt/Lightning (`Magic.pas:361-375`): single target (no `MagCanHitTarget`), `Random(10) >= AntiMagic`, undead x1.5, delayed `RM_DELAYMAGIC` 600 ms, rage 2; `Power 8..28, DefPower 9`.
- 20 Taming (Charm) (`MagTamming`, `Magic.pas:773-900`, this source is "Davy" modified): target must not be a player, `Random(4 - lv)==0` else (`Random(2)==0 -> True without effect`). Then 50%: if `target level <= caster level + 2` and `RandomRange(Lvl, Lvl+20) + lv*5 > targetLevel + MagTammingTargetLevel(GeeM2 1)` and not `m_boNoTame` and not undead and `target level <= MagTammingLevel (50)` and `slaves < MagTammingCount (5)`: `n14 = MaxHP div MagTammingHPRate(GeeM2 1000)` (<=2 => 2 else doubled); if target not already the master's and `Random(n14)==0` => becomes slave (`m_Master = caster`, mutiny time = `Random(Level) + 60*(Level div 10) + lv*4*5` minutes, `m_btSlaveMakeLevel = lv`, `m_boNoTame := True`); failure branches: 1/14 kills target; non-undead may go berserk `OpenCrazyMode(10..29 s)`; other branch `OpenHolySeizeMode(Random(lv*5+10) s)` freeze. Always returns True when the first roll passes (spell "fired"). For TS: simplified chance is acceptable.
- 21 Teleport (`MagSaceMove`, `Magic.pas:951-970`): succeeds if `Random(11) < lv*2 + 4` (lv0 4/11 ... lv3 10/11); sends `RM_SPACEMOVE_FIRE2` then **`MapRandomMove(m_sHomeMap, 1)`** (random point on the char's HOME map, x,y in `[edge, w-edge]`, edge 2/20/50 by map height, `ObjBase.pas:9810-9830`). See open question 2. `SM_MAGICFIRE` is sent before the move (`boSpellFire=False`). Fail = MP lost, no message.
- 22 Fire Wall (`MagMakeFireCross`, `Magic.pas:1135-1169`): creates 5 `TFireBurnEvent` (type `ET_FIRE=5`) at (x,y-1),(x-1,y),(x,y),(x+1,y),(x,y+1) where no event exists; duration `GetPower(10) + (GetRPow(MC) shr 1)` seconds (`GetPower(10)`: `Round(10/4*(lv+1)) + 3`: lv0 `2+3`, lv3 `10+3`; `GetRPow(MC)` = random in MC_lo..MC_hi); damage per event `GAP(GetPower(MPow)+MC_lo, ...)` (`Power 3, Def 3`). Every 3000 ms (first at once) each event does `RM_MAGSTRUCK_MINE` (MAC applies) to every proper target standing on its cell (`Event.pas:239-262`). Refused in safe zone only if `DisableInSafeZoneFireCross` (GeeM2 unset=0). Trains if >=1 event created.
- 23 Fire Explosion (`MagBigExplosion`, `Magic.pas:1170-1190`): all proper targets within `nFireBoomRage = 1` tile (3x3) of the aimed tile get an immediate `RM_MAGSTRUCK`; power `Power 8, Def 6`; `SetTargetCreat`. No LOS/anti-magic roll.
- 24 Thunder Storm (`MagElecBlizzard`, `Magic.pas:1191-1216`): centred on the CASTER, radius `nElecBlizzardRange = 2` (5x5), every proper target; **non-undead take `power div 10`**, undead full power. `Power 10..30, Def 10..30`.
- 33 Ice Storm (Blizzard): same as Fire Explosion with `nSnowWindRange = 1`, `Power 12, Def 14`.
- 31 Magic Shield (`MagBubbleDefenceUp`, `ObjBase.pas:24331-24348`): self only; refuse if already on. Duration (seconds) `GetPower(GetRPow(MC) + 15)` (`Round((rand(MC)+15)/4*(lv+1)) + DefPower 0`, e.g. MC 20, lv0 about 9 s... lv3 about 35 s). Sets `STATE_BUBBLEDEFENCEUP` (index 11), `m_boAbilMagBubbleDefence`, `m_btMagBubbleDefenceLevel = lv`. Effect: **all** incoming damage (physical `GetHitStruckDamage` and magic `GetMagStruckDamage`, after AC/MAC) is multiplied by `(lv+2)*8/100` = 16 / 24 / 32 / 40 % ; each hit reduces the remaining time by 3 s (`DamageBubbleDefence`). Client draws the bubble (Q7). GeeM2 config `MagicShieldRate=150`, `Skill31Rate*` are for post-1.76 versions; ignore. Spell is cast with `Delay 0` in the table.
- 32 Turn Undead (`MagTurnUndead`, `Magic.pas:901-925`): target must be undead (monster `Undead=1` flag) and not GM; makes the target flee 10 s if it has no target; kills (`HP := 0`, credit to caster) when `(Random(2) + (casterLvl-1)) > targetLvl`, `targetLvl < MagTurnUndeadLevel (GeeM2 60)` and `Random(100) < lv*7 + 15 + (casterLvl - targetLvl)`.
- 2 other wizard-ish: none. (10, 24 are the expensive ones; MP e.g. 10 = 60 MP at lv0.)

### 4.3 Taoist
SC range for power. Needs an equipped **amulet/poison** in `U_BUJUK(9)` or `U_ARMRINGL(5)` (`CheckAmulet`, `Magic.pas:81-132`): `StdMode 25`; type 1 = amulet requires `Shape == 5`; type 2 = poison requires `Shape <= 2`; count units = `Dura/100` (Round) >= required. `UseAmulet` subtracts `n*100` Dura (sends `SM_DURACHANGE`, deletes the item at 0). GeeM2 items: poison grey (Shape 1, `灰色药粉`, green poison) Idx 44,50,51,479; yellow (Shape 2, red poison) 45,52,53,480; amulet (Shape 5) 104 (DuraMax 10000 = 100 uses), 270 (200), 478 (600).
- 2 Healing (`Magic.pas:299-312`): target = hovered actor or self; `IsProperFriend` (same-attack-mode rules; players/pets); power `GAP(GetPower(MPow) + SC_lo*2, (SC_hi-SC_lo)*2 + 1)` (`Power 14`: lv0 `Round(3.5)=4`(banker's) ... lv3 14); if target HP < MaxHP, `RM_MAGHEALING` after 800 ms: `m_nIncHealing += power` (cap 300), consumed 5 HP per heal tick; tick every `600 - min(400, level*10)` ms (`ObjBase.pas:3782-3840`). Trains only if the target needed healing. No amulet needed.
- 6 Poisoning (`Magic.pas:316-355`): needs poison powder (type 2, 1 unit), `IsProperTarget` (no LOS check). `boSpellFail=True` until the powder is found: **no powder => FAIL, MP still spent**. Resist roll `Random(target.m_btAntiPoison + 7) <= 6` (monsters have AntiPoison 0 => 100%). Green (Shape 1): `power = GetPower13(40) + GetRPow(SC)*2` seconds, green poison `POISON_DECHEALTH` (idx 0) : 1 HP... `m_btGreenPoisoningPoint = Round(lv/3 * (power/AmyOunsulPoint(10)))`; every 2500 ms the victim loses `point+1` HP (`ObjBase.pas:4278-4290`). Red (Shape 2): `GetPower13(30) + GetRPow(SC)*2` seconds `POISON_DAMAGEARMOR` (idx 1): all damage taken is x1.2 (`nPosionDamagarmor 12/10`, `StruckDamage` `22458-22470`; INFERRED also reduces armour dura). Applied via `RM_POISON` after 1000 ms (`MakePosion`, `22731-22757`; target on poison again extends only if new time is larger). Trains for monster/player targets. `GetPower13(n) = Round((n - n/3)/4*(lv+1) + n/3 + DefPower)`: for 40: lv0 `Round(7.5+13.3)=21`, lv3 `40`.
- 13 Soul Fireball (Fire Charm) (`Magic.pas:384-399`): amulet (1) required (consumed; no amulet => FAIL); `MagCanHitTarget`, `IsProperTarget`, `Random(10) >= AntiMagic`, target within 1 tile of aim; power `GAP(GetPower(MPow)+SC_lo, ...)` (`Power 8, Def 3`), `RM_DELAYMAGIC` **1200 ms**. Trains if monster.
- 14 Soul Shield / 15 Bless Armour (`Magic.pas:401-411`, `MagMakeDefenceArea`, `ObjBase.pas:24207-24250`): amulet required; target tile x,y (the hovered friend or the clicked tile); affects every friend (`IsProperFriend`, includes self if in range) within **3 tiles** (7x7) of the target tile. Duration seconds = `GAP(GetPower13(60) + SC_lo*10, ...)` (e.g. SC 10 -> about 130 s at lv0). Soul Shield (14) -> `MagDefenceUp`: status idx 10 (`STATE_MAGDEFENCEUP`), `RecalcAbilitys` MAC_hi `+ 2 + level div 7`; Bless Armour (15) -> `DefenceUp`: idx 9 (`STATE_DEFENCEUP`), AC_hi `+ 2 + level div 7` (`ObjBase.pas:3418-3421`); sys msg with seconds; on expiry "防御力恢复正常" / "魔法防御力恢复正常" (`4172-4187`). Longer time replaces shorter. (Mapping verified: id 14 passes state 1, id 15 state 0.) Trains if anyone affected.
- 16 Trap Hexagon (`MagMakeHolyCurtain`, `Magic.pas:1217-1285`): amulet; target cell must be walkable; all monsters (`race >= RC_ANIMAL`, no master) within 1 tile of the cell with `(Random(4) + casterLvl - 1) > targetLvl` are frozen (`OpenHolySeizeMode(power s)`; frozen monsters cannot move/attack, grey tint) for `power = GetPower13(40) + GetRPow(SC)*3` seconds; 8 `THolyCurtainEvent` (`ET_HOLYCURTAIN=4`) visuals at offsets (-1,-2),(+1,-2),(-2,-1),(+2,-1),(-2,+1),(+2,+1),(-1,+2),(+1,+2) around the cell for the same time; fails (False, trains nothing) if none was frozen.
- 17 Summon Skeleton (`MagMakeSlave`, `Magic.pas:1387-1416`): amulet (1) required; see Q6.
- 18 Hide (`MagMakePrivateTransparent`, `Magic.pas:734-770`): amulet; if not already hidden: monsters within 9 tiles that have the caster as target: lose target when `|dx|>1 or |dy|>1 or Random(2)==0` (adjacent ones keep it 50%); `m_wStatusTimeArr[STATE_TRANSPARENT idx 8] = GetPower13(30) + GetRPow(SC)*3` seconds; `m_boHideMode = True`; `charStatus` bit 0x00800000; the status ends when the time runs out, or **about 1 s after the caster walks** (every successful `WalkTo` sets the transparent time to 1, `ObjBase.pas:2061`, horse run `8947, 9560`; changing map clears it `15473`). Attacking/casting does not clear it in this source (INFERRED). Monsters ignore hidden targets (`m_boHideMode`, M2 AI).
- 19 Mass Hide: amulet; friends within 1 tile of target tile that are not hidden get `RM_TRANSPARENT` after 800 ms (same duration formula).
- 28 Spiritual Revelation (Show HP, `Magic.pas:425-433`): no amulet; target must exist and not already shown; chance `Random(6) <= lv + 3` (lv0 4/6 ...); `m_dwShowHPInterval = GetPower13(GetRPow(SC)*2 + 30)*1000` ms, sends `RM_DOOPENHEALTH` after 1500 ms; client shows the target HP bar (`m_boOpenHealth`, state bit `STATE_OPENHEATH 0x00000002` in Feature state, `Actor.pas:1471-1474`). At skill lv>=2 Healing also shows heal gauge (`sub_4C713C`).
- 29 Mass Healing (`MagBigHealing`, `Magic.pas:172-206`): no amulet; all friends within 1 tile of the target tile with HP < Max get `RM_MAGHEALING` after 800 ms; power `GAP(GetPower(MPow) + SC_lo*2, (SC_hi-SC_lo)*2+1)` (`Power 10, Def 4`).
- 30 Summon Shinsu: amulet **5 units** (`CheckAmulet(5,1)`); see Q6.
- Skill 4 Spirit: passive, see 4.1.

---

## 5. Status effects (Q5)

- Server: `m_wStatusTimeArr: array[0..11] of Word` (`Grobal2.pas:75, 828`) = remaining **seconds**; `m_dwStatusArrTick[i]` = last 1-second decrement tick. Indices (`Grobal2.pas:83-93`): 0 `POISON_DECHEALTH` (green poison), 1 `POISON_DAMAGEARMOR` (red poison), 2 `POISON_LOCKSPELL` (unused by 1.76 skills), 4 `POISON_DONTMOVE` (frozen/web), 5 `POISON_STONE` (paralysis), 8 `STATE_TRANSPARENT` (hide), 9 `STATE_DEFENCEUP` (AC buff), 10 `STATE_MAGDEFENCEUP` (MAC buff), 11 `STATE_BUBBLEDEFENCEUP` (Magic Shield). (Indices 3, 6, 7 unused; the source comments `0x60..0x76` are byte offsets.)
- Tick (`TBaseObject.Run`, `ObjBase.pas:4155-4237`): every >1000 ms each active entry (`0 < t < 60000`) is decremented; at 0: Transparent -> `m_boHideMode=False`; DefenceUp / MagDefenceUp -> `RecalcAbilitys` + `RM_ABILITY` + green sys msg; Bubble -> `m_boAbilMagBubbleDefence=False`; then `m_nCharStatus = GetCharStatus()` and `StatusChanged()`. Poison damage: every `PosionDecHealthTime = 2500` ms (`ObjBase.pas:4265-4278`) if `[0] > 0`: `DamageHealth(m_btGreenPoisoningPoint + 1)` and reset regen ticks (`m_nHealthTick = m_nSpellTick = 0`).
- Paralysis (idx 5, 5 s from `MakePosion(POISON_STONE, 5)` by paralysing weapons, `AttackPosionTime 5`, GeeM2 `AttackPosionRate=5`, `AttackPosionTime=6` at `setup.u8:831-832`): blocks move, run, hit, spell, turn (`ClientHitXY/SpellXY/ChangeDir`: `m_wStatusTimeArr[POISON_STONE] <> 0`, except `ParalyCanHit/Spell/Run` config = 0). Not obtained by the 1.76 player skills (only `MabMabe` post-1.76 and ring items; M4 can skip).
- `charStatus` (32-bit) sent to clients (`GetCharStatus`, `ObjBase.pas:20074-20088`): bit `$80000000 shr i` for each active index `i`, OR `(m_nCharStatusEx and $FFFFF)`: green poison `$80000000`, red `$40000000`, idx2 `$20000000`, idx3 `$10000000`, idx4 `$08000000`, stone `$04000000`, hide `$00800000`, DefenceUp `$00400000`, MagDefenceUp `$00200000`, Bubble `$00100000`. Low 20 bits are `STATE_STONE_MODE 1`, `STATE_OPENHEATH 2` (shown HP) etc.
- Messages: `SM_CHARSTATUSCHANGED 657`: Recog = actor id, Param/Tag = Lo/Hi word of charStatus, Series = `m_nHitSpeed` (`ObjBase.pas:5966-5973`, client `ClMain.pas:5090-5092`). The same 32-bit value also rides in the 4th int of every `SM_WALK/RUN/TURN/...` and `SM_NEWMAP/APPEAR` (M1 desc message `state`), client stores it in `m_nState` (`Actor.pas:1471`, `PlayScn.pas:2261, 2460`).
- Client visuals (`Actor.pas:2043-2075 GetDrawEffectValue`, `1985-1990 DrawEffSurface`): whole-body colour tint on the sprite: green poison -> `ceGreen`, red -> `ceRed`, `$20000000` -> `ceBlue`, `$10000000` -> `ceYellow`, `$08000000` -> `ceFuchsia`, stone `$04000000` -> `ceGrayScale`; later checks override earlier ones (priority stone > 4 > 3 > 2 > red > green). Hidden (`$00800000`): sprite drawn with additive/blend (semi-transparent) for everyone, and the player's own character gets no target-focus (`PlayScn.pas:1365-1380`: you cannot focus or magic-target a hidden char). Magic Shield (`$00100000`): bubble animation `MAGBUBBLEBASE + (genAniCount mod 3)` frames from `g_WMagicImages` blended on the body; when struck (`SM_STRUCK`) `MAGBUBBLESTRUCKBASE + 0..2` (`Actor.pas:3908-3920`; constants in Q7). Soul Shield / Bless Armour have **no** body visual in this client: they only show the cast animation (and green sys message). Show-HP: HP bar above the target.
- `RM_ABILITY` is resent after DefenceUp/MagDefenceUp so the client's AC/MAC displays update.
- Client MP bar / `SM_HEALTHSPELLCHANGED` unchanged from M3.

---

## 6. Summons (Q6)

- `MakeSlave(name, makeLevel, expLevel, maxCount, royaltySec)` (`ObjBase.pas:7159-7186`): refused if `m_SlaveList.Count >= maxCount`; spawns the monster by name in the cell in front of the caster (`GetFrontPosition`; spawns via `RegenMonsterByName`), sets `m_Master = caster`, `m_dwMasterRoyaltyTick = now + royaltySec*1000` (10 days), `m_btSlaveMakeLevel = skill level (0..3)`, `m_btSlaveExpLevel` (start = skill level), `RecalcAbilitys`, HP set to `HP + (MaxHP-HP)/2`, `RefNameColor`, appended to `m_SlaveList`. Failure returns nil -> the spell returns false (no fire message, but MP and the amulet were already consumed).
- Limits: `sub_4DD704` refuses while a map-change summon message is queued. Config (setup.u8:335 / 366): `BoneFammCount=1` (**1 skeleton at a time**), `DogzCount=1` (**1 shinsu**); level-dependent override arrays `BoneFammHumLevelN/CountN/LevelN` and `DogzHumLevelN...` all 0 => unused. Names: `g_Config.sSkeleton` default `变异骷髅` (Mutated skeleton) and `sDragon` default `神兽` (`M2Share.pas:2061-2066`).
- Shinsu on a repeat cast while alive: `MakeSlave` returns nil -> `RecallSlave` teleports the existing shinsu next to the caster (`MagMakeSinSuSlave`, `Magic.pas:1353-1385`; `ObjBase.pas:9185-9200`), still consumes 5 amulets. Skeleton on repeat cast: fails (nothing, amulet consumed).
- Monster rows (GeeM2 `Monster`, `Name=变异骷髅`: Race 100 = `MONSTER_WHITESKELETON`, `RaceImg 23`, `Appr 37`, `Lvl 16`, `HP 60`, `AC 10, MAC 10, DC 10..25`, `Speed 22, Hit 15, WalkSpd 1000, AtkSpd 2800`; `Name=神兽`: Race 113 = `MONSTER_ELFMONSTER`, `RaceImg 54`, `Appr 170`, `Lvl 32`, `HP 100`, `AC 8 MAC 6 DC 6..20`, `WalkSpd 0, AtkSpd 0`). Rows `变异骷髅0` (race 104, lvl 50), `神兽0/1/2` (race 81/114) are unrelated higher-level monsters (e.g. later summon-level tiers in other versions); only the unsuffixed rows are used by `sSkeleton/sDragon`. Wizard/taoist summon level scaling comes only from `SlaveExpLevel` (see below).
- Slave stats scale with `m_btSlaveExpLevel` (`MonsterRecalcAbilitys`, `ObjBase.pas:19234-19262`): skeleton/shinsu (races 100/113/114): `DC_hi += Round((exp*0.1+0.3)*3*exp)`, `MaxHP += Round((exp*0.1+0.3)*MaxHP) * exp` (if exp>0). Speeds: skeleton `m_nNextHitTime = 3000 - makeLevel*600`, `m_nWalkSpeed = 1200 - makeLevel*250` (`ObjMon.pas:1348-1353`); shinsu `m_nWalkSpeed = 500 - makeLevel*50` (`1665`), attack speed from its own AI. Slaves spawn "digging up" (`RM_DIGUP`) for skeleton.
- Slave exp level rises by kills (`GainSlaveExp`, `ObjBase.pas:2267-2296`): needs `Level*16-Level+100+KillCount[expLevel]` kill-exp units, `MonUpLvNeedKillCount = (0,0,50,100,200,300,600,1200)`, max exp level = `makeLevel*2+1`. Name colour `SlaveColor` by exp level. Optional for M4.
- AI basics: slave follows its master (teleports to master when too far, `m_Master` movement code in `TMonster` / `TAnimalObject.Run`, M2 7); attacks the master's target (`m_Master.m_TargetCret` / `m_LastHiter`) and monsters attacking the master; uses `IsProperTarget` so it does not attack the master's group/other pets; dies with the master leaving the map (INFERRED), and when `m_dwMasterRoyaltyTick` expires or master dies it goes wild/dies (`ObjBase.pas:4060-4097`: HP/10 and `m_Master=nil` on "mutiny").
- Client: slaves are ordinary monsters; name colour/`Feature` show owner via name (`RefShowName`). Shinsu uses `RaceImg 54` (library Mon30? see Q7 open question), skeleton `RaceImg 23`.

---

## 7. Client effects and sounds (Q7)

Libraries (`Share.pas:58-64`): `Data\Magic.wil` (`g_WMagicImages`), `Data\Magic2.wil` (`g_WMagic2Images`), `Data\MagIcon.wil` (skill icons), `Data\Main.wil` (UI). Hum/weapon/monster libs as in M1/M2. All effect draws use `DrawBlend` (additive light blend) unless noted; frame times in ms. `UNITX/UNITY = 48/32`. All file refs below are `MirClient/magiceff.pas` (`ME`), `PlayScn.pas` (`PS`), `Actor.pas` (`AC`), `clEvent.pas` (`EV`).

### 7.1 Per-effect base table (`ME:46-81`, `GetEffectBase` `ME:334-399`)
`EffectBase[Effect-1]` = first image index; library = Magic except `mag` (= Effect-1) in {8, 27, 33-35, 37-39, 41-45, 47} which use Magic2 (`ME:339-342`; for 1.76 only effects 9 (Thunderbolt) and 28 (Shinsu) are Magic2).
| Effect# | Skill | Base | Lib |
|---|---|---|---|
| 1 | Fireball | 0 | Magic |
| 2 | Healing | 200 | Magic |
| 3 | Great Fireball | 400 | Magic |
| 4 | Poisoning | 600 | Magic |
| 5, 13, 23, 24, 25 | (warrior, no cast effect) | 0 | - |
| 6 | Repulsion | 900 | Magic |
| 7 | Hellfire | 920 | Magic |
| 8 | Lightning Beam | 940 | Magic |
| 9 | Thunderbolt | 20 | **Magic2** |
| 10, 11, 12, 17 | Soul Fire, Soul Shield, Bless Armour, Mass Hide | 940 | Magic |
| 14 | Trap Hexagon | 1380 | Magic |
| 15 | Summon Skeleton | 1500 | Magic |
| 16 | Hide | 1520 | Magic |
| 18 | Taming | 1560 | Magic |
| 19 | Teleport | 1590 | Magic |
| 20 | Fire Wall | 1620 | Magic |
| 21 | Fire Explosion | 1650 | Magic |
| 22 | Thunder Storm | 1680 | Magic |
| 26 | Spiritual Revelation (Show HP) | 3960 | Magic |
| 27 | Mass Healing | 1790 | Magic |
| 28 | Summon Shinsu | 0 | **Magic2** |
| 29 | Magic Shield | 3880 | Magic |
| 30 | Turn Undead | 3920 | Magic |
| 31 | Ice Storm | 3840 | Magic |
Warrior hit effects `HitEffectBase` (`ME:56-62`, drawn on the human, `AC:3939-3950`): 1 Slaying (`SM_POWERHIT`) 800, 2 Thrusting (`SM_LONGHIT`) 1410, 3 Half Moon (`SM_WIDEHIT`) 1700, 4 Flaming Sword (`SM_FIREHIT`) 3480 (all Magic lib, 6 frames per direction: image = `base + dir*10 + (curFrame - startFrame)`, blended; `m_nMagLight=2`). 5 (3390), 6 and 7 are post-1.76 (Magic2).

### 7.2 Cast animation (`AC:3377-3414`, `2096-2110`, `2536-2625`)
- Hum action `ActSpell` = `start 392, frame 6, skip 2, ftime 60` (`AC:88`), i.e. 6 body frames per direction (8 dirs x 8 slots). The effect is drawn on the caster at `EffectBase[Effect-1] + m_nCurEffFrame` while `m_nCurEffFrame < m_nSpellFrame`. `m_nSpellFrame = DEFSPELLFRAME = 10` (`AC:26`), except Effect 22 (Thunder Storm) 10, Effect 26 (Show HP) 20 with body frame time halved. `m_nMagLight = 2`.
- Timing: each body frame step advances `m_nCurEffFrame` by one; the body cannot go past the last-but-one frame until `m_nCurEffFrame == m_nSpellFrame-2` AND the server answered (`m_CurMagic.ServerMagicCode >= 0`: SM_MAGICFIRE gives 111, MAGICFIRE_FAIL 0) or timeout (`MagicTimeOut` 3 s own / 2 s others). Other players' casting is 1.8x faster (`ftime/1.8`, `AC:2540-2541`). At `m_nCurEffFrame == m_nSpellFrame-1` (the "launch" moment) the client calls `NewMagic(...)` (7.3) if `ServerMagicCode > 0` and plays the fire sound (flying) or the explosion sound (instant).
- Sounds during a cast: `SM_SPELL` start -> `PlaySound(10000 + magicId*10)` (`AC:2318-2321, 2485-2487`); launch -> `+1` if the effect flies else `+2` (explosion). magicId = the **skill id** (`MagicSerial`), NOT the Effect number.

### 7.3 Effect class by EffectType (`PS:1497-1790`)
`TMagicType` order (`ME:155-160`): 0 mtReady, 1 mtFly, 2 mtExplosion, 3 mtFlyAxe, 4 mtFireWind, 5 mtFireGun, 6 mtLightingThunder, 7 mtThunder, 8 mtExploBujauk, 9 mtBujaukGroundEffect, 10 mtKyulKai, 11 mtFlyArrow, 12.. mt12..mt16. (`EffectType` from the Magic table = index into this list; the server also sends it in `SM_MAGICFIRE` Series low byte.)
Coordinates: tile -> screen via `ScreenXYfromMCXY`; the effect starts at the caster tile and goes to `(TargX,TargY)`; `TargetActor = FindActor(targetId)` (homing).
- **1 mtFly (Fireball 1, Great Fireball 5)** `TMagicEff`: lib Magic; frames: `start 0, frame 6` looped every 50 ms (`NextFrameTime := 50`); flying image = `EffectBase + 10 + Dir16*10 + curFrame` (16 directions, `GetFlyDirection16`); explosion image = `EffectBase + 170 + curFrame`, `ExplosionFrame = 10`, 50 ms/frame (`ME:169-171`: `EXPLOSIONBASE=170`). Speed: displacement vector scaled so the major axis moves 500 px per 900 ms when flying to a tile (`ME:826-840`, ~0.56 px/ms) and 500 px per **700 ms** when homing on an actor (`ME:781-783`, ~0.71 px/ms); the explosion triggers when within 15 px of the target (or it passes it); when no actor target the effect explodes at the tile. Max lifetime 10 s. Drawn blended at tile+`UNIT/2` offsets `(FlyX + px - UNITX/2, FlyY + py - UNITY/2)`. Fireball: fly 10..: images `10+dir*10+f`, explosion 170..179; Great Fireball: `410+dir*10+f`, explosion 570..579.
- **2 mtExplosion** (explosion at target/tile, no flight): `TMagicEff` fixed: `MagExplosionBase = EffectBase + 170` by default, 10 frames @ 80 ms (`PS:1696-1700`, default branch), `TargetActor = target` (so it follows the actor). Overrides by **Effect number** (`PS:1535-1640`): 18 Taming: base 1564, 16 frames @60 ms, on target; 21 Fire Explosion: base 1660, 20 frames @80 ms, at the TILE (target nil), light 3; 26 Show HP: base 3990, 10 frames @80, on target, light 2; 27 Mass Healing: base 1800, 10 frames @80 on tile, light 3; 30 Turn Undead: base 3930, 16 frames @80 on target; 31 Ice Storm: base 3850, 20 frames @80 on tile. Default (Effect 2 Healing: 200+170 = **370..379** on target; Effect 4 Poisoning: **770..779** on target).
- **4 mtFireWind (Repulsion, Skeleton, Hide, Teleport, Fire Wall, Thunder Storm, Shinsu, Magic Shield)**: `meff := nil` -> **no projectile / explosion**; only the cast animation of 7.2 (and server events for fire wall; status bits for hide/shield). For Teleport see 7.6.
- **5 mtFireGun (Hellfire 9)** `TFireGunEffect(930)`: flame trail `EffectBase = 930 + (FireNumber-1)` (6 images), up to 6 nodes behind the head, node spacing by `NextFrameTime 50`, stops after 800 ms or 5 tiles from the caster; head flies at the same speed as mtFly toward the aimed tile (the 5th tile ahead, from the server's `SM_MAGICFIRE` tile).
- **6 mtLightingThunder (Lightning Beam 10)** `TLightingThunder(970)`: image `970 + Dir16*10 + curFrame` for `curFrame < 6`, drawn on the CASTER (it is a beam sprite oriented by direction), 50 ms/frame (ExplosionFrame 10 total lifetime).
- **7 mtThunder (Thunderbolt 11)** `TThuderEffect(10)`: lib **Magic2**, images `10 + curFrame`, `ExplosionFrame = 6` (6 frames @50ms), drawn at the target tile (lightning bolt hitting the target). (`PS:1649-1654`)
- **8 mtExploBujauk (Soul Fireball 13, Mass Hide 19)** `TExploBujaukEffect(1160)`: flies as a solid (non-blended) amulet sprite `1160 + Dir16*10 + curFrame` (3 frames, 50 ms) (`ME:1292-1333`); on arrival explosion `MagExplosionBase` = 1360 for Effect 10 (Soul Fireball), 1540 for Effect 17 (Mass Hide), 10 frames @50ms blended. Not drawn within the first 30 px.
- **9 mtBujaukGroundEffect (Soul Shield 14 = Effect 11, Bless Armour 15 = Effect 12)** `TBujaukGroundEffect(1160)`: flies like above (3 frames), then explosion at the tile: Effect 11 -> image `1160 + 16*10 + f` = 1320.., Effect 12 -> `1160 + 18*10 + f` = 1340.., `ExplosionFrame = 16`, 50 ms (`ME:1357-1430`, `PS:1681-1689`).
- **10 mtKyulKai (Trap Hexagon 16)**: nothing drawn by the client for the cast (cast animation 1380..1389 only); the hexagon is the 8 `ET_HOLYCURTAIN` events (7.5).
- Warrior skills: `EffectType 0`; no `NewMagic` (melee animation + hit effects 7.1).
- Post-1.76 types (mt12-mt16, flying axe/arrow) are not needed.

### 7.4 Per-skill summary (what to draw/play)
| Skill (id) | Cast anim base (Effect) | Projectile / explosion |
|---|---|---|
| Fireball 1 | 0..9 | fly `10+d*10`, boom 170..179 (target) |
| Healing 2 | 200..209 | boom 370..379 on target |
| Great Fireball 5 | 400..409 | fly `410+d*10`, boom 570..579 |
| Poisoning 6 | 600..609 | boom 770..779 on target |
| Repulsion 8 | 900..909 | none (server pushes) |
| Hellfire 9 | 920..929 | firegun 930..935 along 5 tiles |
| Lightning Beam 10 | 940..949 | beam `970 + d*10` (6 frames) from caster |
| Thunderbolt 11 | 20..29 (Magic2) | Magic2 `10..15` at target |
| Soul Fireball 13 | 940..949 | amulet `1160+d*10` (3 fr), boom 1360..1369 |
| Soul Shield 14 / Bless Armour 15 | 940..949 | amulet fly, ground boom 1320.. / 1340.. (16 fr) |
| Trap Hexagon 16 | 1380..1389 | holy curtain events 1390..1399 |
| Skeleton 17 | 1500..1509 | none (monster appears with DIGUP anim) |
| Hide 18 | 1520..1529 | none (body goes translucent) |
| Mass Hide 19 | 940..949 | amulet fly, boom 1540.. |
| Taming 20 | 1560..1569 | boom 1564..1579 on target (16 fr) |
| Teleport 21 | 1590..1599 | 7.6 |
| Fire Wall 22 | 1620..1629 | events `ET_FIRE` 1630..1635 per tile |
| Fire Explosion 23 | 1650..1659 | boom 1660..1679 (20 fr) at tile |
| Thunder Storm 24 | 1680..1689 (10 fr, light 4) | none |
| Show HP 28 | 3960..3979 (20 fr) | boom 3990..3999 on target |
| Mass Healing 29 | 1790..1799 | boom 1800..1809 at tile |
| Shinsu 30 | Magic2 0..9 | none |
| Magic Shield 31 | 3880..3889 | body bubble 3890-3892 (+3900-3902 when hit) |
| Turn Undead 32 | 3920..3929 | boom 3930..3945 on target (16 fr) |
| Ice Storm 33 | 3840..3849 | boom 3850..3869 (20 fr) at tile |
(Numbers: skill-table Effect values: Fireball 1, Heal 2, GFB 3, Poison 4, Repulsion 6, Hellfire 7, Beam 8, Bolt 9, Soul fire 10, Soul shield 11, Bless 12, Trap 14, Skel 15, Hide 16, Mass hide 17, Taming 18, Teleport 19, Wall 20, Explosion 21, Storm 22, ShowHP 26, MassHeal 27, Shinsu 28, MagicShield 29, Turn 30, Ice 31.) Note the **EffectBase 940 for Effects 10/11/12/17** is the cast animation only (a generic taoist "amulet" cast glow).

### 7.5 Ground events (`EV:15-170`, `ClMain.pas:4988-4999`)
`SM_SHOWEVENT` -> `TClEvent`; drawn every frame at the tile with `DrawBlend`; frame counter = `(tick since start)/20 ms`.
- `ET_FIRE 5` (Fire Wall): Magic lib `FIREBURNBASE 1630 + ((curframe div 2) mod 6)` => 6 images at 40 ms each, loops; light 1. `ET_HOLYCURTAIN 4` (Trap Hexagon): `HOLYCURTAINBASE 1390 + (curframe mod 10)`, 10 images at 20 ms, loops; light 1. `ET_DIGOUTZOMBI 1`, `ET_PILESTONES 3`, `ET_SCULPEICE` not M4.
- Event lifetime is controlled by the server (`SM_HIDEEVENT` Recog = event id); client never expires them.

### 7.6 Teleport and shield visuals
- Teleport (`AC:1650-1672`): `SM_SPACEMOVE_HIDE2` plays a `TScrollHideEffect(1590, 10 frames, @30 ms)` at the old tile (Magic) with `PlaySound(109)`; `SM_SPACEMOVE_SHOW2` plays `TCharEffect(1600, 10 frames @30 ms)` on the actor at the new tile with `PlaySound(110)`. (Teleport scroll uses 250/260 base.) Own character is re-placed by the map-change flow (M1).
- Magic Shield: bubble images `3890 + (genAniCount mod 3)`, when struck `3900 + curBubbleStruck (0..2)`, blended on the body (`AC:3908-3920`, consts `AC:28-29`).
- Hit flash on the target: magic damage arrives as the normal `SM_STRUCK` (HP/damage) with `lTag2 = 1` = magic (`ObjBase.pas:5516`) -> `m_nMagicStruckSound = 1` -> no weapon struck sound (the commented `s_struck_magic`), just the scream (`AC:2286-2290`). Floating damage numbers are not in 1.76 (HP bar only).

### 7.7 Sounds: numbering and files
- `sound.lst` (`.\wav\sound.lst`, loaded by `LoadSoundList`, `SoundUtil.pas:158-182`): lines `"<id>:<tab/spaces>wav\<file>.wav"`; `;` comments; the Shanda copy is `Shanda Mir 2/Legend of mir/wav/sound.lst` (1037 lines, 753 entries; I extracted it from `shanda.rar` to `/tmp/m4snd/out/`; other archive dirs have no sound.lst). `PlaySound(idx)` = index into that list; blank entries are silent.
- Files exist in the archive as lowercase `wav/*.wav`: `Legend of mir/wav` 396 files (437/753 entries covered), `The return of Legend/wav` 503 (516), **`The sec of Legend/Wav` 796 (738/753) = best**; union covers 741; missing in all: `290-1/2/4/5`, `940-3`, `1500-3`, `2100-3`, `2140-1`, `2150-1`, `9220-4`, `M52-1`. File names are case-insensitive (`M1-1.wav` listed, `m1-1.wav` stored).
- **Magic sounds**: id = `10000 + skillId*10 + k` with k 0 = cast start, 1 = fire (flying effects only), 2 = explosion; file `M<skillId>-<k+1>.wav` (the 1.76 list; e.g. 10010 `M1-1`, 10011 `M1-2`, 10012 `M1-3`). Present entries (id: start / fire / explosion; `-` = silent):
  1 `M1-1` / `M1-2` / `M1-3`; 2 `M2-1` / - / `M2-3`; 5 `M5-1` / `M5-2` / `M5-3`; 6 `M6-1` / `M6-2` / `M6-3`; 8 `M8-2` / - / -; 9 `M9-1` / - / `M9-3`; 10 `M10-1` / - / -; 11 `M11-1` / `M11-1` / `M11-2`; 12 `M12-1` (thrust cast); 13 `M13-1` / `M13-2` / `M13-3`; 14 - / `M14-2` / `M14-3`; 15 - / `M15-2` / `M15-3`; 16 `M16-1` / - / `M16-3`; 17 `M17-1`; 18 `M18-1`; 19 - / `M19-2` / `M19-3`; 20 `M20-1` / - / `M20-3`; 21 `M21-1`; 22 `M22-1` / `M22-2` / `M22-3`; 23 `M23-1` / - / `M23-3`; 24 `M24-1` / `M24-2` / -; 28 `M28-1` / - / `M28-3`; 29 `M29-1` / - / `M29-3`; 30 `M30-1`; 31 `M31-1`; 32 `M32-1` / - / `M32-3`; 33 `M33-1` / - / `M33-3`; skills 3, 4, 7, 25, 26, 27 have no magic sounds (their sounds are the human ids below). Where the list has no entry the id is silent. Every file named above exists in the union of archive dirs (`M11-1` only in `Legend of mir/wav`; `M1-3`, `M5-3`, `M13-3`, `M14-3`, `M15-3` only in `The return`/`The sec`; `M22-2`, `M24-2` only in `The sec`).
- **Human fixed ids** (`SoundUtil.pas:42-134`, files from the list): walk/run footsteps 1..32 (`s_walk_ground_l=1, _r=2, run +2`; stone 5.., lawn 9.., rough 13.., wood 17.., cave 21.., room 25.., water 29..; file `wav\N.wav`), played only for the own char on each step, terrain from the tile image index ranges (`AC:2150-2260`, hard-coded tile ranges: default ground 1/2); weapon swing at action frame 2 (`RunActSound`): `50 short, 51 wooden, 52 sword, 53 "do" (blade), 54 axe, 55 club, 56 long, 57 fist` chosen by `weaponShape` = `m_btWeapon div 2` (`6,20->short; 1->wooden; 2,13,9,5,14,22->sword; 4,17,10,15,16,23->do; 3,7,11->axe; 24->club; 8,12,18,21->long; else fist`, `AC:2272-2282`); struck: weapon-struck sound by attacker's weapon `60..65` (same shape table), body sound `70..73` (clothes) or `80..83` (armour, `m_btDress div 2 == 3`), plus scream `138` (male) / `139` (female); death `144` / `145`; Own death also plays BGM `wav\game over2.wav`. Warrior skill sounds on the swing: Slaying `130` (m) / `131` (f) (`M7-1`/`M7-2`) + swing sound, Thrusting `132` (`M12-1`), Half Moon `133` (`M25-1`), Flaming Sword `137` (`M26-3`; ready `136`), Shoulder Dash `134/135` (`M27-L/R`), Crs/Twin `137`. Teleport out `109`, in `110`; eat potion `107`/click `108`; money `106`; UI clicks `103-105`; item clicks `111-118`.
- **Monster sounds** (`AC:2373-2390`): for appearance index `a` (`m_wAppearance`): `200 + a*10 + k` with k 0 appear (`SM_DIGUP/SM_ALIVE`), 1 normal idle (1/8 chance on frame 1 of walk/turn), 2 attack (start of `SM_HIT`), 3 weapon swing (frame 3 of hit), 4 struck/scream, 5 die, 6 second die sound (bat only, race 80). Files `<200+a*10>-<k>.wav` (e.g. 211 `210-1.wav`, 215 `210-5.wav`); the list contains only the k present (usually 1,2,4,5, sometimes 3). Struck-by-weapon body sounds 70..73 are also played for monsters, chosen by the attacker's weapon. Race 50 (NPC/animal) is silent.
- **Background music**: `PlayMapMusic` (`SoundUtil.pas:197-222`) plays `.\Music\<id>.mp3` where `id` = `SM_MAPDESCRIPTION.Recog` = the map's `MUSIC(id)` flag from server `MapInfo.txt` (`ObjBase.pas:16316-16322`; -1 = none). **GeeM2 `mapinfo.txt` has no `MUSIC` flags at all** (grep count 0) and the Shanda archive has no `Music\*.mp3` folder (only a few named `03kgdc.mp3` ... in `The sec of Legend/Wav` and `The return of Legend/wav`, which the 1.76 client does not reference). So 1.76 data = **no per-map BGM**; only intro (`wav\log-in-long2.wav`), char select (`wav\sellect-loop2.wav`), and game over. Design decision for the TS client: optional BGM per map from those mp3s (e.g. town vs. dungeon), not part of Delphi truth. The commented lines 160-173 of `sound.lst` ("Dungeon01~08", "Field01~04") show an old per-area scheme that is disabled.

---

## 8. Skill window UI (Q8)

All in `MirClient/FState.pas`, positions relative to the status window `DStateWin` (`Main.wil` image 370, `Left = SCREENWIDTH - width`, `Top = 52`, `FState.pas:1019-1021`); screen is 800x600.
- Opened with **F11** (`StatePage := 3; OpenMyStatus`, `ClMain.pas:2056-2059`) or via the status window tab; F10 = status/equipment page 0. The skill list is **page 3 of the status window**, not a separate window. Background drawn from `Main.wil[383]` at the window origin (`FState.pas:3047-3056`).
- 5 skills per page (`magtop = MagicPage*5`); page buttons `DStPageUp` at (213,113) (`Main.wil` 398) and `DStPageDown` at (213,143) (396); `MagicPage` clamped to `(count+4) div 5 - 1`.
- Row `m` (0..4): icon button `DStMag{m+1}` at **(46, 59/96/134/171/208)**, 31x33 (`FState.pas:1107-1130`), image `MagIcon.wil[ Def.btEffect * 2 ]` (up) / `[Effect*2 + 1]` (pressed) (`FState.pas:3652-3665`: skill 1 Fireball Effect 1 -> icons 2/3). Name text at `(85, 62 + m*37)` silver; level icon `Main.wil[112]` at `(85, 77+m*37)` and `Main.wil[111]` (exp) at `(111, 77+m*37)`; level number at `(103, 77+m*37)`; train text `cur/max` at `(133, 77+m*37)` where `max = MaxTrain[level]` (shown "-" when `level == 3`); bound-key badge at `(183, 61+m*37)`: `Main.wil[248..255]` for keys '1'..'8' (the F1..F8 markers). Skill names/levels come from `TClientMagic.Def` / `Level` / `CurTrain`.
- No tooltip on skill icons in page 3 (the hint area is used by the equipment page only).
- Click an icon -> `SetMagicKeyDlg` (`FState.pas:5465-5497`), modal dialog `DKeySelDlg` (`Main.wil[229]`, centred on screen): shows the skill icon at (51,28), text "<name> key setting" at (95,38); buttons F1..F8 at x = 34, 66, 98, 130, 171, 203, 235, 267 (y 83; `Main.wil` 233, 235, ... 247 up-images; selected state draws the next image), `None` at (299,83) (`Main.wil` 230), OK at (220,129) (362). Result key chars `'1'..'8'` (F1..F8) or none (`#0`). On OK `DStMag1Click` first clears the same key from any other skill (sending `CM_MAGICKEYCHANGE` with key 0 for it), then sets the new key and sends `CM_MAGICKEYCHANGE(magicId, keyChar)` (`FState.pas:3668-3695`). Warrior skills (EffectType 0) can also be bound (the `if EffectType <> 0` guard is commented out), which is how Thrusting / Half Moon / Flaming Sword toggles are triggered.
- Using a skill: keyboard **F1..F8** (`ClMain.pas:2038-2050`), allowed only if `now - g_dwLatestSpellTick > g_dwSpellTime (500 ms) + g_dwMagicDelayTime` (the per-skill delay `200 + Delay`); `Ctrl+F1..F8` map to keys `'E'..'L'` (`ClMain.pas:1832-1838`) but the dialog for them is commented out (unused in 1.76). The hover actor / locked target and mouse tile are read at press time.
- Hotkey mouse-free cast also uses the focus actor: `g_FocusCret` is the actor under the cursor (highlighted `ceBright`); `g_boMagicLock` ("lock target" option) keeps the last target.
- No cooldown overlay; the only feedback are the cast animation and system messages.

---

## Open questions / uncertain

1. **Which rows are "1.76"**: not marked in the data. Recommendation: ids 1..33 (matches the Delphi `SKILL_*` constants 1..33 and the books Idx 14..190, `StdItems` rows 353+ are post-1.76). Skills 34+ in GeeM2 are 1.80/1.85+ or custom (Delphi header renumbers them differently from the GeeM2 table: GeeM2 id 40 `双龙斩` vs `SKILL_CROSSMOON = 34`), so cannot be trusted.
2. **Teleport (21) target map**: this server code teleports to a random point of the HOME map (`m_sHomeMap`), which is odd (INFERRED to be a source quirk; real game: random point on the CURRENT map, blocked by `NORANDOMMOVE`). TS recommendation: random walkable point on the current map unless the map has `NORANDOMMOVE`. Unverified against a real client.
3. Hide (18): other players see a hidden player semi-transparent (blend); monsters stop targeting. Whether PvP players can still target you was not verified (server `IsProperTarget` / `m_boHideMode` visibility handling is in M2 `GetMapBaseObjects`; not read).
4. `Skill 28` Spiritual Revelation level-2 effect (heal gauge) and `m_boShowHP` display on the client was not traced (only the server side and the `STATE_OPENHEATH` bit).
5. Damage numbers in this source are the GeeM2/LEG-modified formulas (e.g. Taming "Davy" rewrite, Thunder Storm non-undead `/10`, `RM_DELAYMAGIC /1.2` for monsters, banker's `Round`). They are close to but not guaranteed identical to the unmodified Shanda 1.76 server. If strict fidelity matters, treat balance numbers as tunable.
6. `m_nPowerRate` (player attack-power multiplier) default 100 and `ItemPowerRate`, `btItemSpeed` (`ClientConf`) were not read; assume neutral. `DEFHIT` (5) and the accuracy formula `Random(speed) < hit` are from M2 (not re-verified here).
7. Shoulder Dash (27) exact push semantics are complicated (`DoMotaebo`); a simplified implementation (push 1 tile, no multi-target at lv<3) is a design decision.
8. Monster race for summons (race 100 skeleton, 113 shinsu) AI details (follow master, attack master's target, teleport near master when >N tiles away) were taken from general M2 knowledge; the exact thresholds in `TMonster`/`TAnimalObject.Run` for slaves were not read in this pass. Shinsu uses `RaceImg 54` / skeleton `RaceImg 23` (library names per race image are M2: 54 = `Mon54?`; confirm in the client `GetMonImg`).
9. Sound id 10120 etc.: some magic sounds are listed twice (`10110`/`10111` both `M11-1`, `10350`/`10352`, `300`/`301`): harmless.
10. `Descr` column: empty for 1..33, so skill descriptions in the skill window come from client-side strings, none in 1.76 (name + level only).
11. `EffectType 9` Soul Shield / Bless Armour differ in server state (MAC vs AC) but share the same projectile; the client only varies the ground explosion image (11 vs 12).
12. `NeedL1..3` of Spiritual Revelation `L2Train = 2500` looks like a GeeM2 typo (neighbours are 150/…/400); keep or fix to 250.

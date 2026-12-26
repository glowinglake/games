# Mir2 M5 research (NPC shops, repair, storage, scripts, chat, group)

Scope: M5 = "NPC shops, repair, storage, scripts (coverage-driven), chat, group".
Source root: `/Users/yinyi/tmp/mir2-delphi-src/MIR2-origin-delphi/GameOfMir/`. Server = `M2Server/` (GBK), client = `MirClient/` (CP949 tool, text really GBK).
Line numbers = original file lines (same as the UTF-8 scratch copies `/tmp/m2r/s/*.pas`). Client lines: decode with `iconv -f GBK`. `INFERRED` = not read directly.
Format follows `m1`..`m3-delphi-facts.md`. NOT repeated: framing, Feature packing, kill exp, item drop/pickup, bag/StdItem, `TUserItem`, Dura units (Dura/DuraMax are x1000 on the wire; the client shows `div 1000`).
Data: GeeM2 files downloaded to `/tmp/m5r/` (`market_def/` 448 files incl. 15 in sub-folders `backup/`, `魔龙城/`; `Npc_def/` 32; `MapQuest_def/` 10; `merchant.txt`; `Npcs.txt`; `Command.ini`); mapinfo is `/tmp/m2r/geem2/mapinfo.txt`. Helper scripts: `/tmp/m5r/measure.py` (command counts), `cmdtab.py` (Delphi command table), `dfm.py` (binary .dfm reader), `counts.json`, `table.md`.

**Headline findings**
1. Map 0 is ONE huge open map. The spawn town ("边界村", spawn (289,618)) is open air on map 0; shops there are normal NPCs standing on map 0. Only a few shops (storage 仓库 `0140`, jewelry `0141`, bookstore `0132`) are inside building maps reached by gates. So M5 needs NO map change to buy/sell/repair near spawn, but needs gates for storage and jewelry (Q8).
2. The shop scripts near spawn use almost no script commands (only `MAPMOVE` in a never-linked `@h2`). The command load is in the teleporter (`CHECKGOLD`, `TAKE`, `MAPMOVE`, `CHECKPKPOINT`, `GOTO`) and the helper `9helper-0` (`CHECK`, `SET`, `RESET`, `CHECKLEVEL`, `CHECKJOB`, `GOTO`, `BREAK`, `<$USERNAME>`).
3. Effective shop price quirk (Q4.1): items in `[goods]` get a price-list entry `Round(StdItem.Price*1.1)` on the first refill, so buy price is +10% over `StdItems.Price`.
4. GeeM2 scripts use 38 commands the Delphi parser does not have, but they are 5.2% of command lines and sit in 26 of 490 files (heroes, auctions, mirror maps, extra bag/storage pages, `NOT`, `MUL/DIV`). None is needed for the spawn town (Q3.4).
5. No `Npc.wzl` is in `packages/assets/source` yet (RAR list has `npc.wzl` 2.7 MB, `npc.wzx`, plus `npc2/3/4`). Needed for NPC drawing; the converted libs in `packages/client/public/assets/libs` have no `npc` lib.

---

## 1. NPC definitions

### 1.1 `merchant.txt` (shops) — `LocalDB.pas:1088-1150` `LoadMerchant`
- File `Envir\Merchant.txt` (GeeM2 `merchant.txt`). Skip empty lines and lines starting `;`. Fields split by space/TAB (`GetValidStr3`), 8 columns:
  `script  map  x  y  name  flag  appr  isCastle` (`:1103-1111`).
  - `name`: if it starts with `"` it is unquoted (`ArrestStringEx`) (`:1108`).
  - Accepted only if `script`, `map`, `appr` are non-empty (`:1119`). Missing numeric = 0 (`Str_ToInt(...,0)`). `isCastle <> 0` sets `m_boCastle` (`:1128-1129`). A shop line may omit `isCastle` (e.g. `6Twh 0140 8 9 仓库保管员 0 9`).
  - Fields stored: `m_sScript, m_sMapName, m_nCurrX, m_nCurrY, m_sCharName, m_nFlag, m_wAppr` (`:1121-1127`). `m_nFlag` ("face", header says 正面) is just stored; no use found in the shop path. `m_wAppr` ("body", 主要部分) = NPC picture id.
  - A commented-out 9th/10th column (can-move, move-time) was removed (`:1111-1114, :1131-1135`). `TMerchant.Run` still has the move code (`ObjNpc.pas:1668-1678`) but `m_boCanMove` stays False.
- Object: `TMerchant.Create` (`ObjNpc.pas:1707`) `m_btRaceImg := RCC_MERCHANT (50)`, `m_nPriceRate := 100`. `UserEngine.AddMerchant` puts it in `m_MerchantList`.
- Script file: `Envir\Market_Def\<script>-<map>.txt` (`TMerchant.LoadNpcScript` `ObjNpc.pas:1789-1798`; `sMarket_Def = 'Market_Def\'` `M2Share.pas:1080`). Example: `4Tdu 0 ...` -> `market_def/4Tdu-0.txt`. Several NPCs can share one script+map (`9helper-0.txt` is used by two NPCs on map 0).
- Stock and prices are saved per `<script>-<map>`: `Market_Saved\*.sav` (stock, raw `TUserItem` records), `Market_Prices\*.prc` (`LocalDB.pas:3281-3350, 3529-3600`). `TMerchant.LoadNPCData` `ObjNpc.pas:1655-1661`. TS: persist stock per NPC in SQLite or skip persistence and refill at start (stock is re-derived from `[goods]` within 1 minute anyway).
- Init order: `UserEngine.MerchantInitialize` (`UsrEngn.pas:356-396`): find the map (`g_MapManager.FindMap`), `Initialize` (places on the map), then `LoadNpcScript` + `LoadNPCData`. If the map does not exist the NPC is dropped with a log line.

### 1.2 `Npcs.txt` (non-shop NPCs) — `LocalDB.pas:1429-1481` `LoadNpcs`
- Columns: `name  type  map  x  y  flag  appr` (7). Note: name is column 1 and read with `GetValidStrCap`; `"name"` quotes are stripped (`:1442-1445`). Needs `name`, `map`, `appr` non-empty.
- `type` (`:1458-1462`): `0` -> `TMerchant`, `1` -> `TGuildOfficial` (king / guild), `2` -> `TCastleOfficial` (Sabuk castle official; `TCastleOfficial = class(TMerchant)`, `ObjNpc.pas:394`). Header comment in GeeM2 `Npcs.txt`: 0 = shop owner, 1 = king, 2 = Sabuk castle official.
- These go to `UserEngine.QuestNPCList` (`:1470`), NOT `m_MerchantList`. `NPCinitialize` (`UsrEngn.pas:397-420`) calls `TNormNpc.LoadNpcScript` (non-virtual, static for `TNormNpc` variables): `m_boIsQuest = True` (default, `ObjNpc.pas:5657`) -> script `Envir\Npc_def\<name>-<map>.txt` (`ObjNpc.pas:8542-8556`), loaded with `boFlag=False` so `%`, `+N`, `(...)` header lines and `[goods]` are NOT parsed (`LocalDB.pas:1658, 3040` `(n6C = 0) and boFlag`).
- Consequence: a type-0 NPC from `Npcs.txt` is a pure dialog/script NPC. Buy/sell/repair/storage messages call `UserEngine.FindMerchant` (`m_MerchantList` only, `ObjBase.pas:16165, 24630...`) so they cannot work with it. Dialog (`CM_CLICKNPC`, `CM_MERCHANTDLGSELECT`) uses `FindMerchant` then `FindNPC` (`ObjBase.pas:9838-9841, 16063-16064`), so dialogs work.
- Classes: `TNormNpc` = script engine base (`ObjNpc.pas:~80-345`), `TMerchant` (`:~280-345`) = shop functions (`m_boBuy/Sell/MakeDrug/Prices/Storage/Getback/Upgradenow/GetBackupgnow/Repair/S_repair/Sendmsg/UseItemName`), `TGuildOfficial` (guild build/war, castle war: skip), `TCastleOfficial` (hire guards, repair door: skip), `TTrainer` (training dummy: skip).
- Hidden script holders (not placed on a map): `QFunction` = `TMerchant` loaded from `Market_Def\QFunction-0.txt`, `m_boIsHide=True`, `m_boIsQuest=False`, in `m_MerchantList` (`LocalDB.pas:885-915`, `QFunctionNPC`). `QManage` = `MapQuest_def\QManage.txt` (login script, in `QuestNPCList`, `:927-967`). `RobotManage` = `Robot_def\RobotManage.txt` (skip). Hooks: Q3.5.

### 1.3 NPC appearance -> client libraries
- Server sends the NPC with Feature `MakeMonsterFeature(RaceImg=50, 0, wAppr)` = `MakeLong(MakeWord(50, 0), wAppr)` (`ObjBase.pas:20069` tail of `GetFeature`, `Grobal2.pas:2733`). INFERRED that it goes through the same `RM_TURN` -> `SM_TURN` + `TCharDesc` visible-actor path as monsters (M2 §3.4).
- Client: race 50 -> `TNpcActor` (`PlayScn.pas:2202`). Library `Data\Npc.wil` (`Share.pas:62` `NPCIMAGESFILE`; `g_WNpcImgImages`, `MShare.pas:570,682`). Body frame = `GetNpcOffset(appr) + currentFrame` (`Actor.pas:2893, 3065`).
- `GetNpcOffset(appr)` (`Actor.pas:1168-1216`): `0..22 -> appr*60`; `23 -> 1380`; `24,25 -> (appr-24)*60+1470`; `27,32 -> (appr-26)*60+1620-30`; `26,28..31,33..41 -> (appr-26)*60+1620`; `42,43 -> 2580`; `44..47 -> 2640`; `48..50 -> (appr-48)*60+2700`; `51 -> 2880`; `52 -> 2960`; `53 -> 3020`; `54..57 -> (appr-54)*60+3070`; `58 3270; 59 3290; 60 3330; 61..64 3350; 65 3430; 66 3450; 67 3500; 68 3570; 69..74 (appr-69)*20+3610; 75 3730; 76 3810; 77..80 (appr-77)*20+3850; 81 4070; 82 4110; 83 4150`; others 0. (Real file layout beyond appr 22 depends on the Shanda `npc.wzl`; `npc2/3/4.wzl` are not read by this client path in the lines read.)
- Animation table `GetRaceByPM(50, appr)` (`Actor.pas:886-917`): appr `0..22` (and unknown) -> `MA35` (`Actor.pas:336-344`): stand `start 0, frame 4, skip 6, ftime 200`; attack `start 30, frame 10, ftime 150`. `appr 23 -> MA36` (attack 20 frames), `24,25,27,32 -> MA37` (stand start 30), `35..41,48..50,52,53 -> MA41` (stand only, 4 frames), `42..47 -> MA46`. Direction is `dir mod 3` (NPC sprites have 3 directions). Frame index = `start + dir*(frame+skip) + cf`, i.e. `offset + dir*10 + 0..3` for stand.
- Idle behaviour on the server `TMerchant.Run` (`ObjNpc.pas:1609-1680`), run tick 250 ms (`ObjBase.pas:1367`): each tick `Random(50)=0` -> `TurnTo(Random(8))` else `Random(50)=0` -> `RM_HIT` (plays attack frames 30..39). Refill every 30 s (Q4.1). Effects for appr 33/34/42..47/51/52 (animated overlays) are special; skip them.
- Click: left click on an actor with `m_btRace = RCC_MERCHANT` sends `CM_CLICKNPC` if `GetTickCount - g_dwLastMoveTick > 1500` (`ClMain.pas:2855-2860`); recog = NPC id. Server accepts only if same map and `|dx|<=15, |dy|<=15` (`ObjBase.pas:9833-9853`) and the player is alive (`m_boCanDeal`).

### 1.4 NPCs on map 0 near (289,618)
Spawn point = `startpoint.txt` line 1 `0 289 618`. `merchant.txt` (script, x, y, name, flag, appr):

| script | (x,y) | name | appr | what |
|---|---|---|---|---|
| `4Tdu` | (291,610) | 边界村小店老板 | 1 | potions/scrolls: `+0 +42 +3`, goods 蜡烛 火把 金创药(小量) 魔法药(小量) 地牢逃脱卷 + 3 "包" |
| `2Twe` | (297,612) | 铁匠铺老板 | 0 | weapons `+5 +6 +43`, goods 木剑 青铜剑 铁剑 短剑 匕首 (50 each, refill 1 min), repair + special repair |
| `1Tme` | (293,603) | 屠夫 | 11 | meat `+40 +1`, no goods (buys meat only) |
| `3Tdr` | (305,607) | 白家服装老板 | 7 | `+10 +11 +15`, goods 布衣(男/女) 轻型盔甲(男/女) 中型盔甲(男/女) (50 each) |
| `9helper` | (284,606) | 助手阿姸 | 5 | tutorial / quest helper (flags `[750]..`) |

`Npcs.txt` (name, type 0, map 0): `传送员` (287,614) appr 15 and four more at (297,218) (294,301) (372,310) (640,624); `海边老人` (250,679) appr 1; `雇佣商人` (318,267); `回收商人` (304,254); `拍卖师` (297,255); `宝玉专家` (344,270); `公告板` (335,251) appr 49 (hero/auction/etc. in town 2: skip).
Building maps reachable from the spawn town (Q8.3): storage keeper `6Twh` on map `0140` (8,9) appr 9; jewelry `8Tri/8Tbr/8Tne` on `0141`; bookstore `5Tbo` on `0132` (5,18) appr 2 (`%80`, `+3 +4`).
Other big NPC group on the same map: Bichon town at (300..380, 220..320) (butcher, weapon, potion, books, storage `6Bwh` (301,257), jeweler...), Gingko `(621..650, 591..642)` (e.g. `2Gwe`, `3Gdr`, `6Gwh` storage (621,642)).
Teleporter script `Npc_def/传送员-0.txt` is shared by all 5 map-0 teleporters (2000 gold each): 边界村 `0 290 615`, 银杏山谷 `0 650 624`, 毒蛇山谷 `2 504 486`, 比奇城 `0 333 268`, 盟重土城 `3 333 333`, 白日门 `11 177 324`, 封魔谷 `4 264 251`. First check: `checkpkpoint 2` (PK level >= 2 refuses).

---

## 2. Script format

### 2.1 File structure (as parsed by `TFrmDB.LoadScriptFile`, `LocalDB.pas:1658-3278`)
Pre-processing of the line list (`:3017-3086`):
1. `DeCodeStringList` (encrypted-script support; INFERRED not needed, GeeM2 scripts are plain).
2. 101 passes of `LoadScriptcall` (`:1714-1731`): a line `#CALL [file] @label` loads section `[@label]` from `Envir\QuestDiary\<file>` up to a `}` line and replaces the `#CALL` line by `#ACT` + `goto @label`. (GeeM2 has no `QuestDiary` folder and no `#CALL`.)
3. `LoadDefineInfo` (`:1733-1767`): `#SETHOME <label>` (sets the `@HOME` define; default `@main`), `#DEFINE <name> <text>` (case-insens. textual replace, up to 10 per line, only inside `#IF/#ACT/#ELSEACT` text, `:3051-3077`), `#INCLUDE <file>` (from `Envir\Defines\`). (GeeM2: none used.)
4. Main loop (`:3094-3276`), per line after `Trim`; lines empty or starting with `;` or `/` are skipped (`:3101`), so a SAY line cannot start with `;` or `/`. Leading spaces are trimmed, so SAY indentation is lost.

Header (before the first `[label]`, state `n6C = 0`, ONLY when `boFlag` = merchant script) (`:3102-3178`):
- `%N` price rate: sets `m_nPriceRate = N` only if `N >= 55` (`:3104-3109`).
- `+N` item StdMode list: `m_ItemTypeList.Add(N)` (`:3112-3118`). Says which `StdMode`s the shop buys/prices (Q4.1).
- `( ... )` permissions: words split by space/comma/TAB, case-insens., compared to constants (`M2Share.pas:1032-1061`): `@buy @sell @makedurg @prices @storage @getback @upgradenow @getbackupgnow @repair @s_repair @@sendmsg @@useitemname` -> sets the `m_bo*` flag. `@makedurg` (spelling of the constant is `@makedurg`; GeeM2 writes `@makedrug` so it is IGNORED by Delphi, never matches). Unknown words (`@trading`, `@@createhero`) are ignored. **Every one of the 237 GeeM2 shop headers lists `@buy @sell @storage ...`** i.e. all flags on, except `@makedrug` (spelling) -> make-drug is never enabled in GeeM2.
- `{Quest N}` / `{~Quest}` blocks (`:3180-3190`): quest-conditioned script pages (`#IF [flag]=..`, `#RAND`) (`:3193-3207`). Not used in GeeM2 (0 hits). Skip.
- `[goods]` section (`n6C = 20`, `:3283-3305` shown as `:3244-3273`): each line `name  count  refillMinutes` (3 columns, name may be `"quoted"`), only if `CanSellItem(name)` (not in the disable-sell list). Creates `TGoods{sItemName, nCount, dwRefillTime(min), dwRefillTick=0}` into `m_RefillGoodsList`.

Labels and blocks (`:3210-3240`): `[label]` or `[label] TRUE` (second word `TRUE` = `boExtJmp`, label may be jumped to from outside, i.e. selectable by `CM_MERCHANTDLGSELECT` without being on screen). Each label has a list of `TSayingProcedure` pages. A `[goods]` header sets `n6C=20`. A label line `[@xxx]` creates a `TSayingRecord{sLabel, boExtJmp, ProcedureList}`; the first procedure is created empty.

Inside a label (state `n6C = 10..14`, `:3242-3304`):
| directive | meaning |
|---|---|
| (no directive) / `#SAY` | text lines appended to `sSayMsg` (concatenated with no separator; line breaks are the `\` characters in the text) |
| `#IF` | start a new procedure if the current one already has conditions or text; following lines are conditions (state 11) |
| `#ACT` | following lines are actions, run when ALL conditions hold (state 12) |
| `#ELSEACT` | actions when the conditions fail (13) |
| `#ELSESAY` | text when the conditions fail (14) |

Directives are matched with `CompareText(s34,'#IF')` etc. after `Trim`: case-insensitive, but must be the whole line. `#ELESACT` (typo, 9 hits in GeeM2) matches nothing and the following lines go to whichever list was current. A condition/action line that fails to parse is dropped with the log `脚本错误: <line> 第:n 行: <file>` (`:3277-3300`).

Execution (`TNormNpc.GotoLable`, `ObjNpc.pas:6806-8540`; the condition and action runners are nested functions `QuestCheckCondition` `:6969-7739`, `QuestActionProcess` `:7740-8420`; `SendMerChantSayMsg` `:8428-8450`):
1. If the player has another NPC, reset `m_NPC/m_Script/m_nVal` (`:8454-8460`). For `@main` find the script page whose first matching record is `@main`; otherwise use `PlayObject.m_Script`, else the first `{Quest}` page whose flags match (`CheckQuestStatus`).
2. Find the record whose label equals `sLabel` (case-insens.). If `boExtJmp` (arg) and the record is not `TRUE`-flagged, abort.
3. For each procedure: if `QuestCheckCondition` (AND of all conditions, empty list = true) then `sSENDMSG += sSayMsg`, run `ActionList`; else `sSENDMSG += sElseSayMsg`, run `ElseActionList`. `QuestActionProcess` returns False on `BREAK`, on a `GOTO` that exceeds the jump limit, and the loop stops (`:8470-8500`).
4. At the end, if `sSENDMSG <> ''` it is sent with `SendMerChantSayMsg` (`<$VAR>` replacement, up to 101 tags; `GetScriptLabel` stores the `<text/@label>` targets in `m_CanJmpScriptLableList`; message `RM_MERCHANTSAY` with body `npcName + '/' + text`) (`ObjNpc.pas:8428-8450`, `ObjBase.pas:25372-25399`).
5. `GOTO @x` -> `JmpToLable` (`:7370-7377`): `m_nScriptGotoCount` +1 per jump, fail above `g_Config.nScriptGotoCountLimit` (code default 30, `M2Share.pas:1837`; reset at `Click` and at each `UserSelect` `ObjNpc.pas:4157-4163, 8643`). On fail logs `[脚本死循环]`.
6. Click handling: `TNormNpc.Click` -> `GotoLable('@main')` (`:4157-4164`). `UserSelect(sData)` (`TMerchant` `:1419-1606`): `sData[1] = '@'` required, player not dead, NPC not a castle under siege; `sData` = `label` or `label #13 param` (text typed by the user for labels starting `@@`) (`:1486-1490`); the label must be in the last sent `m_CanJmpScriptLableList` or be `@main` (`LableIsCanJmp` `ObjBase.pas:25401-25423`), else `GotoLable(..., boExtJmp=True)` only runs `TRUE`-flagged labels. After `GotoLable`, the built-in labels run their function (Q4): `@buy @sell @repair @s_repair @makedurg @prices @storage @getback @upgradenow @getbackupgnow @@sendmsg @@useitemname`; `@exit` -> `RM_MERCHANTDLGCLOSE`; `@back` -> goto the previous label (`m_sScriptGoBackLable`, kept by `TNormNpc.UserSelect` `:8639-8672`). Result labels after a successful repair: `~@repair`, `~@s_repair` (`ObjNpc.pas:2480-2486`, `M2Share.pas:1034-1037`).

### 2.2 Text markup (the dialog text)
- `\` = line break (client splits on `\`, `FState.pas:5018`). Empty segments still advance the line (`ly += 16`) only when non-empty (`if data <> ''` draws, but `ly` increments always, `:5055-5065`) so `\ \` or `\\` gives a blank line.
- `<text/@label>`: clickable link (yellow, underlined; red while the mouse button is down); `label` is sent in `CM_MERCHANTDLGSELECT`. `<text>` without `/` is drawn as a link with an empty label. `<C>` / `</C>` = centered mode flag parsed but NOT used for drawing (`:5033-5040`). Plain text is white with black outline (`BoldTextOut`).
- Server-side variables `<$NAME>` are replaced before sending (`TNormNpc.GetVariableText` `ObjNpc.pas:5864-6700`, `TMerchant.GetVariableText` `:1810-1845`). In GeeM2 market/Npc scripts the used ones are (count): `$USERNAME` 88, `$OWNERGUILD` 21, `$STR(` 18 (`$STR(n1)` dynamic var), `$LORD` 4, `$UPGRADEWEAPONFEE` 2, `$USERWEAPON` 2, 1 each `$GUILDWARFEE $CASTLEWARDATE $LISTOFWAR $CASTLEGOLD $TODAYINCOME $CASTLEDOORSTATE $REPAIRDOORGOLD $REPAIRWALLGOLD $GUARDFEE $ARCHERFEE $GUARDRULE`. Full Delphi list (`sVariable = '$...'`): server (`$SERVERNAME $SERVERIP $WEBSITE $BBSSITE $CLIENTDOWNLOAD $QQ $PHONE $BANKACCOUNT0-9 $GAMEGOLDNAME $GAMEPOINTNAME $USERCOUNT $MACRUNTIME $SERVERRUNTIME $DATETIME $HIGHLEVELINFO $HIGHPKINFO $HIGHDCINFO $HIGHMCINFO $HIGHSCINFO $HIGHONLINEINFO`), player (`$USERNAME $GUILDNAME $RANKNAME $LEVEL $HP $MAXHP $MP $MAXMP $AC $MAXAC $MAC $MAXMAC $DC $MAXDC $MC $MAXMC $SC $MAXSC $EXP $MAXEXP $PKPOINT $CREDITPOINT $HW $MAXHW $BW $MAXBW $WW $MAXWW $GOLDCOUNT $GAMEGOLD $GAMEPOINT $HUNGER $LOGINTIME $LOGINLONG $DRESS $WEAPON $RIGHTHAND $HELMET $NECKLACE $RING_R $RING_L $ARMRING_R $ARMRING_L $BUJUK $BELT $BOOTS $CHARM $IPADDR $IPLOCAL`), prefix forms `$HUMAN(...) $GUILD(...) $GLOBAL(...) $STR(...)` (`ObjNpc.pas:6691-6774`), castle/guild ones, and `$CMD_*` command-name strings. `$PRICERATE` is merchant-specific.
- Player variables in scripts: `P0..P9` (`PlayObject.m_nVal[0..9]`, session only, reset when the NPC changes `:8454-8460`), `N0..`/`S..`/`D0..` dynamic vars (`GetDynamicVarList`), `G100..G119` globals (`EQUAL/MOV/INC/DEC/SUM`). Flags: `CHECK [n] v` / `SET [n] v` use quest flags n = 1..1024, bit = `128 shr ((n-1) mod 8)` of byte `(n-1) div 8` (`ObjBase.pas:10012-10055`, `TQuestFlag = array[0..127] of Byte` `Grobal2.pas:832`), persisted in the char data (`HumData.QuestFlag`, `Grobal2.pas:946`).

### 2.3 Internal structures
`pTScript{boQuest, QuestInfo[], RecordList, nQuest}` (`MakeNewScript` `LocalDB.pas:1771-1781`) -> `pTSayingRecord{sLabel, boExtJmp, ProcedureList}` -> `pTSayingProcedure{ConditionList, ActionList, sSayMsg, ElseActionList, sElseSayMsg}` -> `pTQuestConditionInfo` / `pTQuestActionInfo{nCMDCode, sParam1..6, nParam1..6}` (`QuestCondition` `:1790-2323`, `QuestAction` `:2325-3000`). Parsing of one command line: split by space/TAB into `sCmd, p1..p6`, uppercase `sCmd`, look up the code; some commands force a numeric check of params (e.g. `CHECK`, `CHECKOPEN`, `CHECKUNIT` need numeric p1, p2); then `nParamN = Str_ToInt(sParamN, default)` only if numeric (defaults: action p2,p3 default 1; others 0) (`:2960-2975`). So `give 木剑 1` -> p1 text, p2 = 1.

### 2.4 `QFunction` / `QManage` hooks (called through `g_FunctionNPC` / `g_ManageNPC`.GotoLable)
`@Login` (QManage, after login `ObjBase.pas:16614`), `@Member` (`13575, 13589`), `@LevelUp` (`1976`), `@OnDeath` (`5536`), `@OnKillMob` (`20807, 20861`), `@OnMurder` / `@Murdered` (`21126-21127`), `@TakeOff<itemName>` (`17283`), `@StdModeFunc<AniCount>` (item use, `17452`), `@GroupClose @GroupCreate @GroupAddMember @GroupDelMember` (`17539-17644`). Map quest labels via `UsrEngn.pas:3127`. GeeM2: `MapQuest_def/QManage.txt` is EMPTY (0 bytes); `market_def/QFunction-0.txt` has 6.6 KB (slave level, storage pages, `StdModeFunc14..17,31..34,101..106`, `StdmodeShow101/102`, `Auction*`) using many non-Delphi commands (Q3.4). For M5, the hooks are optional. No hook is needed for shops.

---

## 3. Command inventory

### 3.1 Conditions and actions the Delphi parser supports
Constants `sXXX = 'NAME'` / `nXXX = id` in `M2Share.pas` (conditions ~`:200-1000`, actions `:505-760, 860-1010`); parse tables `LocalDB.pas:1790-2323` (conditions) and `2325-3000` (actions); execution `ObjNpc.pas:6969-7739` (conditions) and `7740-8420` (actions, plus `ConditionOf*` / `ActionOf*` methods). Extracted lists:

- 108 conditions: `CASTLECHANGEDAY CASTLEWARAY CHECK CHECKACCOUNTIPLIST CHECKACCOUNTLIST CHECKBAGGAGE CHECKBAGSIZE CHECKBBCOUNT CHECKBONUSPOINT CHECKCASTLEDOOR CHECKCASTLEGOLD CHECKCONTRIBUTION CHECKCREDITPOINT CHECKDC CHECKDURA CHECKDURAEVA CHECKEXP CHECKGAMEGOLD CHECKGAMEPOINT CHECKGOLD CHECKGROUPCLASS CHECKGROUPCOUNT CHECKGUILD*(5) CHECKHP CHECKHUM CHECKINMAPRANGE CHECKIPLIST CHECKISMASTER CHECKITEM CHECKITEMADDVALUE CHECKITEMTYPE CHECKITEMW CHECKJOB CHECKLEVEL CHECKLEVELEX CHECKLISTCOUNT CHECKLUCKYPOINT CHECKMAGICLVL CHECKMAP CHECKMAPHUMANCOUNT CHECKMAPMONCOUNT CHECKMARRY CHECKMARRYCOUNT CHECKMASTER CHECKMC CHECKMEMBERLEVEL CHECKMEMBERTYPE CHECKMONAREA CHECKMONMAP CHECKMP CHECKNAMEDATELIST CHECKNAMEIPLIST CHECKNAMELIST CHECKNAMELISTPOSITION CHECKOFGUILD CHECKOPEN CHECKPAYMENT CHECKPKPOINT CHECKPOS CHECKPOSE* CHECKRANGEMONCOUNT CHECKRENEWLEVEL CHECKSC CHECKSERVERNAME CHECKSLAVECOUNT CHECKSLAVELEVEL CHECKSLAVENAME CHECKUNIT CHECKUSEITEM CHECKVAR DAYOFWEEK DAYTIME EQUAL GENDER HAVEGUILD HAVEMASTER HOUR ISADMIN ISATTACKALLYGUILD ISATTACKGUILD ISCASTLEGUILD ISCASTLEMASTER ISDEFENSE* ISGUILDMASTER ISLOCKPASSWORD ISLOCKSTORAGE ISNEWHUMAN ISSYSOP ISTAKEITEM LARGE MIN ONLINELONGMIN PASSWORDERRORCOUNT POSEHAVEMASTER RANDOM REVIVESLAVES SMALL`
- 127 actions: `ADDACCOUNTLIST ADDBATCH ADDGUILDLIST ADDIPLIST ADDNAMEDATELIST ADDNAMELIST ADDSKILL AUTOADDGAMEGOLD AUTOSUBGAMEGOLD BATCHDELAY BATCHMOVE BONUSPOINT BREAK BREAKTIMERECALL CALCVAR CHANGEEXP CHANGEGENDER CHANGEJOB CHANGELEVEL CHANGEMODE CHANGENAMECOLOR CHANGEPERMISSION CHANGEPKPOINT CHANGEXP CLEARLIST CLEARMAKEITEMS CLEARMAPMON CLEARNAMELIST CLEARNEEDITEMS CLEARPASSWORD CLEARSKILL CLOSE CREDITPOINT DEC DELACCOUNTLIST DELGUILDLIST DELIPLIST DELNAMEDATELIST DELNAMELIST DELNOJOBSKILL DELSKILL ENDQUEST EXCHANGEMAP EXEACTION GAMEGOLD GAMEPOINT GIVE GMEXECUTE GOQUEST GOTO GROUPADDLIST GROUPMOVEMAP GROUPRECALL GUILD*(5) HAIRCOLOR HAIRRNDCOL HAIRSTYLE HORSECALL HUMANHP HUMANMP INC KICK KILL KILLHORSE KILLMONEXPRATE KILLSLAVE LINEMSG LOADVAR MAP MAPMOVE MAPTING MESSAGEBOX MISSION MOBFIREBURN MOBPLACE MONCLEAR MONGEN MONGENEX MONRECALL MOV MOVR PARAM1..4 PKPOINT PKZONE PLAYDICE POWERRATE RANDSETDAILYQUEST RECALLGROUPMEMBERS RECALLMAP RECALLMOB RENEWLEVEL RESET RESETUNIT RESTBONUSPOINT RESTRENEWLEVEL SAVESLAVES SAVEVAR SENDMSG SET SETAUTOGETEXP SETMEMBERLEVEL SETMEMBERTYPE SETMPAMODE SETOPEN SETRANKLEVELNAME SETSCRIPTFLAG SETSENDMSGFLAG SETUNIT SKILLLEVEL SUM TAKE TAKECASTLEGOLD TAKECHECKITEM TAKEW TIMERECALL UPGRADEITEM UPGRADEITEMEX VAR WEARCOLOR` (+ `OPENITEMBOX` = `nSC_OPENMAGICBOX 354`; marry/master commands are commented out `LocalDB.pas:2604-2625`).
- Constant names (`n...`): `nCHECK 1, nRANDOM 2, nGENDER 3, nDAYTIME 4, nCHECKOPEN 5, nCHECKUNIT 6, nCHECKLEVEL 7, nCHECKJOB 8, nCHECKBBCOUNT 9, nCHECKITEM 20, nCHECKITEMW 21, nCHECKGOLD 22, nISTAKEITEM 23, nCHECKDURA 24, nCHECKDURAEVA 25, nDAYOFWEEK 26, nHOUR 27, nMIN 28, nCHECKPKPOINT 29, nCHECKLUCKYPOINT 30, nCHECKMONMAP 31, nCHECKMONAREA 32, nCHECKHUM 33, nCHECKBAGGAGE 34, nEQUAL 35, nLARGE 36, nSMALL 37` ; actions `nSET 1, nTAKE 2, nSC_GIVE 3, nTAKEW 4, nCLOSE 5, nRESET 6, nSETOPEN 7, nSETUNIT 8, nRESETUNIT 9, nBREAK 10, nTIMERECALL 11, nSC_PARAM1..4 12-15, nSC_EXEACTION 16, nMAPMOVE 19, nMAP 20, nTAKECHECKITEM 21, nMONGEN 22, nMONCLEAR 24, nMOV 25, nINC 26, nDEC 27, nSUM 28, nBREAKTIMERECALL 29, nSENDMSG 30, nMOVR 50, nEXCHANGEMAP 51, nRECALLMAP 52, nADDBATCH 53, nBATCHDELAY 54, nBATCHMOVE 55, nPLAYDICE 56, nGOTO 102, nGOQUEST 100, nENDQUEST 101, nSC_* 105+`. Full id list: `/tmp/m5r/cmdtab.json`.

### 3.2 Semantics needed for the M5 script subset (conditions all AND-ed; `ObjNpc.pas` lines)
| command | semantics | line |
|---|---|---|
| `CHECK [n] v` | quest flag n (1..1024) equals 0/1 (`v<>0` means "must be set") | 6982-6995 |
| `RANDOM n` | true when `Random(n) = 0` (1 chance in n) | 6996-7000 |
| `GENDER MAN|WOMAN` | gender match (anything not `MAN` means woman) | 7001-7010 |
| `CHECKLEVEL n` | `Level >= n` | 7056 |
| `CHECKJOB WARRIOR|WIZARD|TAOIST` (prefix match `sWarrior/sWizard/sTaos`) | job match | 7057-7072 |
| `CHECKITEM name n` | bag holds >= n items of that name | 7074-7079 |
| `CHECKGOLD n` | `Gold >= n` | 7086 |
| `CHECKPKPOINT n` | `PKLevel (= PkPoint div 100) >= n` (the teleporter text refuses at 2+) | 7150 |
| `CHECKBAGGAGE [item]` | bag has a free slot (and weight OK for `item` when given; with no param: true) | 7168-7182 |
| `EQUAL P0 n`, `LARGE`, `SMALL` | compare variable (`P0-P9`, `G100..`, `D..`, `N..`) with number | 7187+ |
| `DAYTIME day|night|sunrise|sunset` ... | game time | 7011-7055 |
| `TAKE name n` | `name = 金币` (`sSTRING_GOLDNAME`) -> `DecGold(n)`; else remove n items by name from the bag (no check, the usual pattern is a `CHECKGOLD`/`CHECKITEM` before) | 7473-7520 |
| `GIVE name n` | gold -> `IncGold`; item -> add 1..50 copies (n outside 1..50 becomes 1) if `IsEnoughBag`, else nothing | `ActionOfGiveItem` |
| `SET [n] v` / `RESET [n] k` | set flag / clear k flags from n | 7752-7772 |
| `MAPMOVE map x y` | `SpaceMove(map, x, y, 0)` with fire effect (`RM_SPACEMOVE_FIRE`) | 7835-7840 |
| `MAP map` | `MapRandomMove(map, 0)` (random walkable cell) | 7840-7845 |
| `GOTO @label` | jump (limit, 2.1 step 5) | 8318 |
| `BREAK` | stop the action list | 7790 |
| `CLOSE` | `RM_MERCHANTDLGCLOSE` | 7771 |
| `SENDMSG type text` | message to the player (type = colour class) | 8350+ |
| `TIMERECALL min` | remember position, return after min minutes | 7792 |
| `MOV/INC/DEC/SUM` | variable arithmetic (`MOV P1 5`, `INC P4 1`) | 7900+ |

### 3.3 Measured usage in GeeM2 (`/tmp/m5r/market_def` 448 + `Npc_def` 32 + `MapQuest_def` 10 = 490 files, 34 323 non-comment lines)
Method: split each file into header / `[label]` / `#IF` conditions / `#ACT` + `#ELSEACT` actions / SAY text exactly as the Delphi parser does, count the first word of each condition/action line (`/tmp/m5r/measure.py`). 6 533 command lines, 99 distinct commands. "Delphi parser" = present in the tables of 3.1 (`MAP` and case-insensitive match counted as present).
Totals: 338 lines (5.2%) use 38 commands the Delphi parser lacks; 26 of 490 files contain at least one.

Ranked (top 45 of 99; the rest in `/tmp/m5r/table.md`):

| # | command | kind | count | files | Delphi parser |
|---|---|---|---|---|---|
| 1 | TAKE | act | 886 | 98 | yes |
| 2 | CHECKITEM | cond | 729 | 66 | yes |
| 3 | GOTO | act | 709 | 107 | yes |
| 4 | BREAK | act | 526 | 73 | yes |
| 5 | CHECKGOLD | cond | 476 | 62 | yes |
| 6 | GIVE | act | 455 | 75 | yes |
| 7 | MAPMOVE | act | 250 | 149 | yes |
| 8 | RANDOM | cond | 246 | 53 | yes |
| 9 | CHECK | cond | 192 | 56 | yes |
| 10 | SET | act | 175 | 60 | yes |
| 11 | ADDBATCH | act | 168 | 8 | yes |
| 12 | MESSAGEBOX | act | 167 | 5 | yes |
| 13 | CHECKSLAVECOUNT | cond | 130 | 3 | yes |
| 14 | RECALLMOB | act | 130 | 3 | yes |
| 15 | SENDMSG | act | 98 | 12 | yes |
| 16 | MAP | act | 96 | 61 | yes |
| 17 | CHANGESLAVENAMECOLOR | act | 96 | 1 | NO |
| 18 | TAKEBAGITEM | act | 79 | 1 | NO |
| 19 | CREDITPOINT | act | 61 | 2 | yes |
| 20 | CHECKLEVEL | cond | 59 | 16 | yes |
| 21 | EQUAL | cond | 57 | 10 | yes |
| 22 | CHECKJOB | cond | 56 | 8 | yes |
| 23 | MONGENEX | act | 52 | 6 | yes |
| 24 | BATCHDELAY | act | 48 | 8 | yes |
| 25 | BATCHMOVE | act | 48 | 8 | yes |
| 26 | H.ADDSKILL | act | 43 | 1 | NO (hero) |
| 27 | CHECKLUCKYPOINT | cond | 27 | 1 | yes |
| 28 | MONGEN | act | 25 | 6 | yes |
| 29 | CHECKBAGGAGE | cond | 24 | 23 | yes |
| 30 | CHECKPKPOINT | cond | 24 | 14 | yes |
| 31 | TIMERECALL | act | 24 | 13 | yes |
| 32 | MOV | act | 22 | 9 | yes |
| 33 | CHANGESLAVELEVEL | act | 20 | 1 | NO |
| 34 | MONCLEAR | act | 17 | 6 | yes |
| 35-37 | PARAM1 / PARAM2 / PARAM3 | act | 17 each | 6 | yes |
| 38 | CLOSE | act | 17 | 14 | yes |
| 39 | CHECKHUM | cond | 16 | 13 | yes |
| 40 | RESET | act | 15 | 5 | yes |
| 41 | INC | act | 11 | 10 | yes |
| 42 | UNIT | cond | 10 | 7 | NO (Delphi has `CHECKUNIT` only) |
| 43 | CHECKITEMW | cond | 10 | 4 | yes |
| 44 | CHECKMONMAP | cond | 9 | 9 | yes |
| 45 | CHECKDURAEVA | cond | 9 | 4 | yes |
| 46-48 | MOVR 8, PLAYDICE 8, TAKEW 8 | act | 8 | 8/8/4 | yes |
| 49 | KILLMONEXPRATE | act | 8 | 1 | yes |
| 50 | GETITEMFIELDVALUE | act | 8 | 1 | NO |

Commands used by GeeM2 that the Delphi parser lacks (38, risk R2), by count: `CHANGESLAVENAMECOLOR 96, TAKEBAGITEM 79, H.ADDSKILL 43, CHANGESLAVELEVEL 20, UNIT 10, CHECKHAVEHERO 4, CHECKSKILL 4, CHECKHEROONLINE 3, CHECKHEROJOB 3, NOT 3 (prefix: "not CheckStorageOpen 2"), GETITEMFIELDVALUE 8, CLOSEMERCHANTBIGDLG 7, CREATEHERO 6, DELAYGOTO 6, DELMIRRORMAP 5, ADDMIRRORMAP 5, OPENSTORAGEVIEW 4, OPENSTORATGE 3, MUL 3, ADDFUNITEMDURA 3, CHANGEITEMDURA 3, LINKBAGITEM 2, UPDATEITEM 2, CLEARLINKITEM 2, READSKILLNG 1, DELETEHERO 1, ACTREPAIRALL 1, EXTBAGOPENITEMCOUNT 1, EXTBAGPAGECOUNT 1, STARTAUTOPLAYGAME 1, STOPAUTOPLAYGAME 1, DIV 1, OPENUPGRADEDIALOG 1, OPENCLIENTDLG 1, OPENAUCTIONVIEW 1, CREATGROUP 1, CHECKREPAIRALLGOLD 1, CHECKONLINE 1`. All are hero / auction / mirror-map / extended bag+storage-page / item-edit functions of a later engine. Header words `@trading` (237 files) and `@@createhero` are also GeeM2-only. `#ELESACT` typo 9x. Non-ASCII labels (`@边界村`) are common (case-insensitive compare is ASCII-only in Delphi; JS `toLowerCase` is fine).
Directives used: `#IF #ACT #ELSEACT #SAY #ELSESAY` only (0 `#CALL/#INCLUDE/#DEFINE/#SETHOME/{Quest}`); `[goods]` in 193 of 433 `market_def` root files; `+N` types most used: `+0` 56, `+3` 48, `+42` 47, `+5` 46, `+6` 45, `+10` 39, `+11` 39, `+26` 30, `+43` 29, `+15` 29, `+20..+25` ~25 each, `+30` 18, `+40` 16, `+1` 16, `+4` 13.

### 3.4 What M5 needs (coverage-driven proposal)
- Spawn town only (shops + teleporter + helper): conditions `CHECK CHECKGOLD CHECKLEVEL CHECKJOB CHECKPKPOINT`; actions `GOTO BREAK SET RESET TAKE MAPMOVE`; variable `<$USERNAME>`; structure `[@label] / #IF / #ACT / #ELSEACT / #ELSESAY`. Measured on the 5 spawn-town scripts + teleporter: 4 shops 1x `MAPMOVE`; `9helper-0` `CHECK 5, CHECKLEVEL 4, CHECKJOB 3, GOTO 11, BREAK 7, SET 3, RESET 1, $USERNAME 20`; teleporter `CHECKPKPOINT 1, CHECKGOLD 7, TAKE 7, MAPMOVE 7, GOTO 1`.
- All 22 map-0 shop scripts in `merchant.txt` + 7 `Npc_def` map-0 scripts: add `CHECKITEM, CHECKBAGGAGE, GIVE, RANDOM, MAP, MOV, INC, EQUAL, TIMERECALL, SENDMSG, CLOSE` for the 6Twh storage keeper (`CHECKGOLD CHECKITEM CHECKBAGGAGE TAKE GIVE GOTO MAPMOVE`, gold-bar exchange) and the quest NPCs. Hero/auction NPCs (`英雄使者`, `拍卖师`, `回收商人`, `雇佣商人`) use only unsupported commands: skip those NPCs.
- Parser must: ignore unknown commands (log, drop the line like Delphi), be case-insensitive for directives/commands/labels, trim lines, skip `;`/`/` lines, treat header `%`/`+`/`(` only before the first label.

---

## 4. Merchant functions

Ident table (client messages `CM_*` are handled in `ObjBase.pas:4756-4845`; the server passes the wire fields as `SendMsg(wIdent=series, nParam1=recog, nParam2=param, nParam3=tag, msg)`). NPC id on the wire = the NPC object id (Delphi uses the object address: `Integer(Self)`; TS uses an integer id).

| CM | id | recog | param | tag / series | body (EncodeString) | server |
|---|---|---|---|---|---|---|
| `CM_CLICKNPC` | 1010 | npc id | | | | `ClientClickNPC` `ObjBase.pas:9833` -> `NPC.Click` |
| `CM_MERCHANTDLGSELECT` | 1011 | npc id | | | `label` or `label#13param` | `ClientMerchantDlgSelect` `:16058` -> `NPC.UserSelect` (range `<15` both axes) |
| `CM_MERCHANTQUERYSELLPRICE` | 1012 | npc id | MakeIndex lo | MakeIndex hi | item name | `:16091` (needs `m_boSell`) |
| `CM_USERSELLITEM` | 1013 | npc id | MakeIndex lo | MakeIndex hi | item name | `:16126` |
| `CM_USERBUYITEM` | 1014 | npc id | item MakeIndex lo | hi | item name | `ClientUserBuyItem` `:16156` (needs `m_boBuy`, range `<=15`, not dealing) |
| `CM_USERGETDETAILITEM` | 1015 | npc id | start line index | | item name | same fn -> `ClientGetDetailGoodsList` |
| `CM_USERREPAIRITEM` | 1023 | npc id | MakeIndex lo | hi | item name | `ClientRepairItem` `:24653` |
| `CM_MERCHANTQUERYREPAIRCOST` | 1024 | npc id | MakeIndex lo | hi | item name | `:24618` |
| `CM_USERSTORAGEITEM` | 1031 | npc id | MakeIndex lo | hi | item name | `ClientStorageItem` `:24684` |
| `CM_USERTAKEBACKSTORAGEITEM` | 1032 | npc id | MakeIndex lo | hi | item name | `:24751` |
| `CM_USERMAKEDRUGITEM` | 1034 | npc id | | | drug name | `:18000` |
| `CM_DROPGOLD` | 1016 | amount | | | | `ClientDropGold` `ObjBase.pas:4771-4772` (M3/M5 later) |

Client packers: `ClMain.pas:3664-3755` (`SendMerchantDlgSelect, SendQueryPrice, SendQueryRepairCost, SendSellItem, SendRepairItem, SendStorageItem, SendGetDetailItem, SendBuyItem, SendTakeBackStorageItem, SendMakeDrugItem`); item lookups on the server require MakeIndex AND `GetItemName(UserItem)` equal (case-insens.) to the sent name.
Messages to the client (all `SendDefMessage`: body `EncodeString(msg)` unless noted):

| SM | id | recog | param | tag | series | body | handler |
|---|---|---|---|---|---|---|---|
| `SM_MERCHANTSAY` | 643 | npc id | MakeWord(0,0)=face (always 0 from scripts) | | | `npcName/text` | `ClMain.pas:5130`, `ClientGetMerchantSay :6142` |
| `SM_MERCHANTDLGCLOSE` | 644 | npc id | | | | | `FrmDlg.CloseMDlg` |
| `SM_SENDGOODSLIST` | 645 | npc id | item count | | | `name/subMenu/price/stock/` x count | `:6158` |
| `SM_SENDUSERSELL` | 646 | npc id | | | | | opens sell window (`dmSell`) |
| `SM_SENDUSERREPAIR` | 668 | npc id | | | | | opens repair window (`dmRepair`) (special repair uses the same SM) |
| `SM_SENDUSERSTORAGEITEM` | 700 | npc id | | | | | opens storage window (`dmStorage`) |
| `SM_SAVEITEMLIST` | 704 | npc id | | | count | `EncodeBuffer(TClientItem)+'/'` x count (NOT wrapped by `EncodeString`) | `:6256` (retrieve list) |
| `SM_SENDBUYPRICE` | 647 | sell price (0 = cannot) | | | | | sets `g_sSellPriceStr` |
| `SM_USERSELLITEM_OK` | 648 | new gold | | | | | |
| `SM_USERSELLITEM_FAIL` | 649 | | | | | | re-adds the item, "你不能卖这个物品." |
| `SM_BUYITEM_SUCCESS` | 650 | new gold | MakeIndex lo | MakeIndex hi | | | removes the bought line (`SoldOutGoods`) |
| `SM_BUYITEM_FAIL` | 651 | reason | | | | | 1 / 2 / 3 below |
| `SM_SENDDETAILGOODSLIST` | 652 | npc id | count (<=10) | top line | | `EncodeBuffer(TClientItem)+'/'` x count, whole string `EncodeString`ed | `:6297` |
| `SM_SENDREPAIRCOST` | 671 | cost (-1 = cannot) | | | | | |
| `SM_USERREPAIRITEM_OK` | 669 | new gold | new Dura | new DuraMax | | | |
| `SM_USERREPAIRITEM_FAIL` | 670 | | | | | | "你不能修理该物品。" |
| `SM_STORAGE_OK/FULL/FAIL` | 701/702/703 | | | | | | FULL: "仓库已满。请取出在放"; FAIL: "保管失败。"; either re-adds the item to the bag client-side |
| `SM_TAKEBACKSTORAGEITEM_OK/FAIL/FULLBAG` | 705/706/707 | MakeIndex (OK) | | | | | OK removes the line; FULLBAG "背包已满。"; FAIL "你不能取回。" |
| `SM_SENDUSERMAKEDRUGITEMLIST` | 712 | npc id | | | | `name/0/price/1/` | skip |
| `SM_MAKEDRUG_SUCCESS/FAIL` | 713/714 | gold / reason | | | | | skip |
| `SM_MENU_OK` | 767 | | | | | text | `DMessageDlg` box |
| `SM_GOLDCHANGED` | 653 | gold | lo gameGold | hi | | | M3 |

Client fail texts for `SM_BUYITEM_FAIL` (`ClMain.pas:5241-5249`): 1 = "金钱不足，购买失败。", 2 = "你不能携带更多的东西", 3 = "你的出价太低了". Server uses `1` = item not found in stock, `2` = bag full or too heavy, `3` = not enough gold or price <= 0 (`ObjNpc.pas:1922-2030`). So the original client texts for 1 and 3 do not match what the server means; INFERRED the original client shows the wrong text for "no gold". TS: map the meaning, not the text.

### 4.1 Buy (`@buy`, `ObjNpc.pas:1421-1456` `BuyItem`, `1922-2030` `ClientBuyItem`)
- `@buy` label runs `BuyItem`: builds `name/subMenu/price/stock/` per distinct goods stack in `m_GoodsList`. `subMenu = 0` if `StdMode <= 4 or 42 or 31` (stackable-like: potions, scrolls, books, bundles) else `1` (detail list per instance, e.g. weapons with different Dura). `price = GetUserPrice(GetItemPrice(wIndex))`, `stock = list length` (`:1422-1448`). Sent `RM_SENDGOODSLIST` (nParam1 = npc, nParam2 = count).
- Stock: `m_RefillGoodsList` (from `[goods]`) is re-applied every 30 s (`Run`: `GetTickCount - dwRefillGoodsTick > 30000`, `:1612-1618`) by `RefillGoods` (`:850-980`): for each `Goods` whose own timer (`dwRefillTime` minutes) elapsed, create items up to `nCount` (`CopyToUserItemFromName`, `RefillItems` inserts at index 0) or delete extras (`DelReFillItem`). Player-sold items are also in `m_GoodsList` (not in `[goods]`) and are NOT removed by the refill (except stacks > 1000 are trimmed to 1000, or 5000 for goods in the `[goods]` list, `:947-971`). Everything starts empty; the first refill happens 30 s after the NPC is created (`dwRefillGoodsTick := GetTickCount` at create `:1727`, so the first refill at +30 s; with a saved `.sav` the stock is loaded at start). TS: fill at startup.
- Price: `GetItemPrice(wIndex)` (`:999-1022`): price-list entry (`m_ItemPriceList`) if it exists, else `StdItem.Price` only if `StdMode` is in the shop's `+N` list, else `-1` (not buyable/sellable). **`RefillGoods` calls `CheckItemPrice(nIndex)` (`:798-823`) before creating stock; if no entry exists it adds `Round(StdItem.Price * 1.1)` (`AddItemPrice`, saved to `.prc`).** So for every `[goods]` item the shop price is `Round(Price*1.1)` regardless of the `+N` list (the existing-entry branch computes a local value and exits, so the price never grows further). Effective buy price = `GetUserPrice(...)`.
- `GetUserPrice(nPrice)` (`:1385-1413`): `Round(nPrice / 100 * m_nPriceRate)`. If the NPC is a castle NPC (`m_boCastle`) and the player's guild owns the castle: rate = `max(60, Round(m_nPriceRate * 0.80))` (config `CastleMemberPriceRate` 80, `M2Share.pas:2103`). `m_nPriceRate` from the `%N` header (default 100, only N >= 55 accepted). Castle tax: when `m_boCastle` (or config `CastleGetAllNpcTax`, False) the paid amount is added to the castle's `IncRateGold` (skip: no castle in M5).
- `GetUserItemPrice(UserItem)` (`:1000-1100` region `0049F428`): base `n10 = GetItemPrice(wIndex)`. If `n10 > 0` and `StdMode > 4`, std `DuraMax > 0`, instance `DuraMax > 0`: (a) StdMode 40 (meat) and 43 (ore) use special dura curves; (b) for other `StdMode > 4`: `n14` = sum of `btValue[0..7]` (weapons StdMode 5/6: slot 6 counts `(v-10)*2` if `> 10`); `if n14 > 0 then n10 = n10 div 5 * n14` (upgraded items are priced by their bonus points); `n10 = Round(n10 / Std.DuraMax * Item.DuraMax)`; `n10 = max(2, Round(n10 - n10/2/DuraMax*(DuraMax - Dura)))` (a half-worn item loses 25% of its price, a fully worn one 50%). Items with `StdMode <= 4` use the base price. Generated shop items start with `Dura = DuraMax = Std.DuraMax` so they cost the list price (x rate).
- `ClientBuyItem(name, makeIndex)`: find the stack by exact name; `IsAddWeightAvailable(Std.Weight)` else reason 2; for `StdMode <= 4 / 42 / 31` take any item of the stack, else the one with `MakeIndex == nInt`; `nPrice = GetUserPrice(GetUserItemPrice(item))`; need `Gold >= nPrice and nPrice > 0` else 3; `AddItemToBag(item)` (bag count < 46) else 2; `Gold -= nPrice`; `SendAddItem`; remove from stack (stack list freed when empty); success -> `RM_BUYITEM_SUCCESS` (gold, MakeIndex). Not found -> reason 1.
- Detail list (`CM_USERGETDETAILITEM`, `:2031-2110`): body = up to 10 `TClientItem` of the named stack starting from the END of the list (`ii := Count-1 downto 0`), `DuraMax` field REPLACED by the price (`GetUserPrice(GetUserItemPrice(item))`), `Dura` unchanged, `MakeIndex`. If `nInt` (start index) `> Count-1`, `nInt = max(0, Count-10)`. Client shows `price` (= DuraMax field), `MakeIndex` as `Stock` hidden key, durability `Round(Dura/1000)` (`ClMain.pas:6297-6330`).
- Client buy window: `DMenuDlg` (Q5.4): Buy button sends `SendBuyItem(npc, pg.Stock, pg.Name)` for subMenu 0 (Stock = stack size, ignored by the server for these) and for detail rows `Stock = MakeIndex`. Client throttle: `LastestClickTime + 5000` (5 s) after each action until the server answers.

### 4.2 Sell (`@sell`, `CM_MERCHANTQUERYSELLPRICE`, `CM_USERSELLITEM`)
- `@sell` -> `RM_SENDUSERSELL` -> client opens `DSellDlg` (Q5.4). The player drags a bag item into the spot; client sets `g_boQueryPrice` and after a short delay sends `CM_MERCHANTQUERYSELLPRICE` (`ClMain.pas:4085` area) -> `ClientQuerySellPrice` `ObjNpc.pas:2112-2124`: `nC = GetSellItemPrice(GetUserItemPrice(item))` = `Round(price / 2.0)`; `SM_SENDBUYPRICE` recog = `nC` (or 0 if negative). Client prints `<n> 金币` or `???? 金币`.
- OK -> `CM_USERSELLITEM` -> `ClientSellItem` (`ObjNpc.pas:2133-2230`): `nPrice = Round(GetUserItemPrice(item)/2)`; must be `> 0`; special rule: StdMode 25 (powder) or 30 (candle/torch) with `Dura < 4000` is refused (`sub_4A1C84`). `IncGold(nPrice)` (fails if over the gold limit); castle tax as above; `SM_USERSELLITEM_OK` (gold); the sold item is added to the shop's `m_GoodsList` as a FRESH item built from the std name (`AddItemToGoodsList` `:2232-2260`, skipped if `Dura <= 0`) so the shop re-sells it at full condition and list price; the player's copy is deleted (`ObjBase.pas:16138-16150`, also frees the custom name). Sell price does NOT use `%rate`. Items whose `StdMode` is not in the shop's `+N` list and that have no price entry have price -1 -> `nPrice <= 0` -> `SM_USERSELLITEM_FAIL`. This is how "the weapon smith only buys weapons".
- `1Tme` (butcher): `+40 +1`, no goods: meat priced by the StdMode 40 curve (`UserItem.Dura` vs `DuraMax`, `:~1080-1100`: `n20 = n10/2/DuraMax*(DuraMax-Dura)`, `n10 = max(2, Round(n10 - n20))`; if `Dura > DuraMax` price rises) — meat quality is its `Dura`.

### 4.3 Repair (`@repair`, `@s_repair`, `~@repair`, `~@s_repair`)
- `@repair` -> `RM_SENDUSERREPAIR`, `@s_repair` -> `RM_SENDUSERSREPAIR` (same `SM_SENDUSERREPAIR`; the server remembers the label in `PlayObject.m_sScriptLable`, `ObjBase.pas` `UserSelect` line `m_sScriptLable := sData`, `ObjNpc.pas:1486`). Window = `DSellDlg` in repair mode.
- Cost query (`ClientQueryRepairCost` `ObjNpc.pas:2392-2420`): `nPrice = GetUserPrice(GetUserItemPrice(item))`; if `nPrice > 0 and DuraMax > Dura`: `repair = Round( (nPrice div 3) / DuraMax * (DuraMax - Dura) )` (integer `div 3` first); if the active label is `@s_repair`: `repair *= nSuperRepairPriceRate (3)`; if the NPC lacks the flag -> -1; else not repairable -> -1. `SM_SENDREPAIRCOST` recog = cost.
- Repair (`ClientRepairItem` `:2422-2495`): same price (special: `nPrice *= 3` first, then the formula); refuse if `StdMode = 43` (ore), `DuraMax <= Dura`, no gold, or NPC lacks flag. On success: `DecGold(repair)`; normal repair: `DuraMax -= (DuraMax - Dura) div nRepairItemDecDura (30)`, `Dura = DuraMax`; special repair: `Dura = DuraMax` (no loss). `SM_USERREPAIRITEM_OK` (gold, Dura, DuraMax); then `GotoLable('~@repair')` or `'~@s_repair'` shows the success page (the `[~@repair]` text). `@fail_s_repair` forces a fail with text. Fail -> `SM_USERREPAIRITEM_FAIL`.
- Config: `SuperRepairPriceRate=3`, `RepairItemDecDura=30` (GeeM2 `!setup.txt:809-810`, Delphi defaults the same). Equipped items can be repaired only from the bag (client puts the item from the bag into the spot; worn items cannot be dragged).

### 4.4 Storage (`@storage`, `@getback`)
- `@storage` -> `RM_USERSTORAGEITEM` -> `SM_SENDUSERSTORAGEITEM` (recog = npc id); client opens `DSellDlg` in storage mode (title "保管物品:"). Drag an item, click OK -> `CM_USERSTORAGEITEM` (`SendStorageItem(npc, MakeIndex, name)`).
- Server `ClientStorageItem` (`ObjBase.pas:24684-24750`): name lookup (strips anything after a space), NPC must have `m_boStorage` and be in range `<15` (or be `QFunction`); `m_StorageItemList.Count < 39` else `SM_STORAGE_FULL`; move the item from bag to storage (`m_StorageItemList`), `WeightChanged`, `SM_STORAGE_OK`; any other failure `SM_STORAGE_FAIL`. **Capacity = 39 items, hard-coded** (`:24714`). Trial-mode players (`m_nPayMent = 1`) cannot use it (config, skip).
- `@getback` -> `RM_USERGETBACKITEM` -> `SendSaveItemList(npc)` -> `SM_SAVEITEMLIST` (recog npc, series count, body `TClientItem` list; server uses `m_StorageItemList` order). Client shows `DMenuDlg` in storage mode (columns "保管物品", "持久" `Dura/DuraMax` in /1000). Select a row + Buy button -> `CM_USERTAKEBACKSTORAGEITEM` with `Price` field = MakeIndex (`FState.pas:5223-5247`).
- Server `ClientTakeBackStorageItem` (`:24751-24830`): must be allowed (`m_boCanGetBackItem` = storage password unlocked; default open when no password), weight check `IsAddWeightAvailable`, `AddItemToBag` (bag < 46) else `SM_TAKEBACKSTORAGEITEM_FULLBAG`; on success `SendAddItem`, remove from storage, `SM_TAKEBACKSTORAGEITEM_OK` (recog = MakeIndex). Fee: none (script text "我们不收费").
- Persisted in char data (`HumData` storage list, `m_StorageItemList`; M3 SQLite must add a storage table with a slot-less list). Storage password commands (`@SetPassword @UnLockStorage @Lock @ChgPassword`) are part of chat commands; skip in M5.

### 4.5 Make drugs, book sale, upgrade
- `@makedurg`: unreachable in GeeM2 (header spelling `@makedrug` ignored, Q2.1). Implementation (`ObjNpc.pas:1457-1481, 2276-2390`): goods list shown with price `nMakeDurgPrice` (100), materials from `MakeItem.txt` (`GetMakeItemInfo`). Skip.
- Skill books: ordinary StdMode 4 items sold by the book shops (`5Tbo` `+3 +4`, `%80` price rate => 80% price) through the normal `@buy`; learning is use-item (M4/M3).
- `@upgradenow @getbackupgnow` (weapon upgrade at the smith): `UpgradeWapon` `:1157-1250`: skip.
- `@prices`: empty (`:1480-1483`).

---

## 5. Dialog protocol and client windows

### 5.1 Flow
1. Client left-click NPC -> `CM_CLICKNPC` (recog = NPC id). 2. Server `Click` -> `@main` -> `SM_MERCHANTSAY` (recog = npc id, body `EncodeString(name + '/' + text)`). Client `ClientGetMerchantSay` (`ClMain.pas:6142-6156`): store `g_nMDlgX/Y = my position` (the window auto-closes when the player moves away, INFERRED from these vars; the server also rejects clicks beyond 15 cells), if the NPC id changed reset menus, split `name/text`, `FrmDlg.ShowMDlg(face, name, text)`. 3. Client link click -> `CM_MERCHANTDLGSELECT` (label). 4. Server runs the label (script and/or built-in function), sends the next `SM_MERCHANTSAY` and/or the function message (`SM_SENDGOODSLIST` ...). 5. `@exit` or script `CLOSE` -> `SM_MERCHANTDLGCLOSE` (`CloseMDlg`).
Client throttle: `GetTickCount < LastestClickTime` ignores clicks; each click sets `LastestClickTime = now + 5000`; every received SM sets it back to `now` (`ShowMDlg`, `ShowShopMenuDlg`, `SM_*_OK` handlers). So effectively one request in flight.

### 5.2 `DMerchantDlg` (`FState.pas:4887-5075, 5312-5358`, init `:1372-1384`)
- Image `Prguse.wil` frame 384 (416 x 176 px, from our converted atlas `prguse/c0.idx` entry 384); position `Left=0, Top=0` (top-left of the 800x600 screen, `FState.pas:4891-4892`); close button frame 371 (16x23) at (399,1) relative. Drawn at its position every frame.
- Text origin `lx=30, ly=18` relative to the dialog; each `\`-separated segment is one line, line height 16 px, no wrapping (text must be pre-broken). Within a line: plain parts drawn white with black outline (`BoldTextOut`), links drawn at the running x (`sx += TextWidth`) yellow with underline, red while `SelectMenuStr = cmd`; link hit rectangle = `(lx+sx, ly, lx+sx+TextWidth(cmd), ly+14)` stored in `MDlgPoints` on the first paint (`RequireAddPoints`); hit-test on click against `Left/Top + rc`. Click in the dialog sends `SendMerchantDlgSelect(npc, p.RStr)`. Font: system font (GBK 12 px class; `Canvas.TextWidth`). Mouse down selects (red), mouse up deselects.
- Bag position while the dialog is open: `DItemBag.Left=475, Top=0` (`ShowMDlg :4894-4895`), restored to (0,0) in `CloseMDlg` (`:4977-4981`) (bag moves to the right of the dialog).
- Free-text input: label starting `@@` (e.g. `@@buildguildnow`) pops an input box, sends `label#13text` (`ClMain.pas:3661-3678`).

### 5.3 Menu window `DMenuDlg` (goods list; `FState.pas:4931-4952, 5077-5300`, init `:1399-1425`)
- Frame 385 (308 x 205) at `Left=0, Top=170` (`ShowShopMenuDlg :4941-4942`); buttons (relative to the dialog): prev (388, 24x24) at (43,175), next (387) at (90,175), buy (386, 44x16) at (215,171), close (371) at (291,0). `MAXMENU = 10` rows per page, `LISTLINEHEIGHT = 13` (`FState.pas:20-21`).
- Goods mode (not `BoStorageMenu`): header texts "物品列表" at (27,11), "价格" at (165,11), "持久" at (249,11) (white); row i (0..9): bell mark `char(7)` at (15, 32+13*i) on the selected row (red text); name at (27, 32+13i); sub-menu arrow `#31` at (137, 50+13i) if `SubMenu >= 1`; price `"<n> 金币"` at (165, 32+13i); durability at (255, 32+13i) = `Grade` (`-` if `Grade = -1`, which is the normal goods list; detail list shows `Round(Dura/1000)`).
- Storage mode: header "保管物品" (27,11), "持久" (170,11); rows: name (27, 30+13i), `Dura/DuraMax` (in /1000, from `Stock`/`Grade`) at (170, 32+13i).
- Click: if `14 <= lx <= 279` and `ly >= 32`: `idx = (ly-32) div 13 + MenuTop`, if `idx < Count` select it (`:5164-5173`) and show an item hint (name, stats) at (240, 32+row*13). Prev/next buttons: `MenuTop -= MAXMENU-1` / `+= MAXMENU-1` (overlap by one), or in detail mode `MenuTopLine -= 10 / += 10` and a new `CM_USERGETDETAILITEM` (`:5249-5271`). Buy button (`DMenuBuyClick :5223-5247`): `LastestClickTime + 5s`; `SubMenu > 0` -> `SendGetDetailItem(npc, 0, name)` (opens the detail list); else storage -> `SendTakeBackStorageItem(npc, pg.Price(=MakeIndex), name)`; make-drug -> `SendMakeDrugItem`; else `SendBuyItem(npc, pg.Stock, name)`. `SM_BUYITEM_SUCCESS` removes the row (`SoldOutGoods`, matched on `Stock = MakeIndex` when `Grade >= 0`; for normal goods nothing is removed client-side, so the row stays and stock is not refreshed until the next `@buy`; INFERRED, the server does not resend the list).
- Menu list goods client structure `TClientGoods{Name, SubMenu, Price, Stock, Grade}` filled by `ClientGetSendGoodsList` (`ClMain.pas:6158-6190`).

### 5.4 Sell / repair / storage slot window `DSellDlg` (`FState.pas:4953-4967, 5360-5470`, init `:1427-1447`)
- Frame 392 (140 x 181) at `Left=260, Top=170` (`ShowShopSellDlg :4954-4955`); OK button (393, 24x13) at (85,150); close (371) at (115,0); item slot `DSellDlgSpot` at (27,67) size 61 x 52.
- Text at (6,6): `价格: <price>` (sell), `修理: <cost>` (repair), `保管物品:` (storage) + `g_sSellPriceStr` (set by `SM_SENDBUYPRICE` / `SM_SENDREPAIRCOST`; empty until the answer arrives).
- Item drawing: bag item image `g_WBagItemImages[Looks]` centered in the slot (`:5425-5438`).
- Interaction: spot click: if nothing carried and the slot holds an item, pick it back; if carrying a bag item (`Index >= 0` or `-99`), put it (swap with the item already there); then `g_boQueryPrice` + timer -> `CM_MERCHANTQUERYSELLPRICE` (sell) or `CM_MERCHANTQUERYREPAIRCOST` (repair) (`ClMain.pas:4085-4105`). OK button (`:5447`): sends `SendSellItem/SendRepairItem/SendStorageItem(npc, MakeIndex, name)`, keeps the item in `g_SellDlgItemSellWait` until the answer, clears the slot, `LastestClickTime + 5s`. On close (`CloseDSellDlg :4969-4985`): item returns to the bag.
- The bag is the normal `DItemBag`; the item is removed from the visible bag when carried (M3 drag/drop).

---

## 6. Chat

### 6.1 Send (client)
- Enter/Space opens the edit box; `@`, `!`, `/` also open it prefilled (`ClMain.pas:2286-2330`; `/` prefills `/<last whisper name> `). `SendSay` (`ClMain.pas:3480-3570`): local-only debug commands (`/debug ...`, `/cmd...`, `@password`) are filtered; otherwise `CM_SAY` (3030) with body `EncodeString(text)` (recog/param 0). Whisper (`/name msg`) is echoed locally on the chat board with colour `GetRGB(180)` on white and remembers the name.
- Help text in the client source (`ClMain.pas:2307-2318` comment): `/name` whisper (any distance), `!text` shout (level 8+, others hear it for ~10 s), `!!text` group, `!~text` guild, `@AllowMsg`-style toggles.

### 6.2 Server `CM_SAY` -> `ProcessUserLineMsg` (`ObjBase.pas:5280-5287`, `7188-...`) -> `ProcessSayMsg` (`8601-8730`)
Pre-checks in `ProcessSayMsg` (`:8601-8650`):
- Truncate to `nSayMsgMaxLen = 80` bytes (`M2Share.pas:1770`, GeeM2 80).
- Anti-flood: if `now - m_dwSayMsgTick < 3000 ms` (`dwSayMsgTime`) then `m_nSayMsgCount++`; at `>= 2` (`nSayMsgCount`) the player is muted for `60 s` (`dwDisableSayMsgTime`) with SysMsg "...分钟内你将被禁止发言" (`g_sDisableSayMsg`); else the tick is reset (`m_dwSayMsgTick = now; count = 0`). Note the tick is not refreshed while inside the window, so 3 messages within 3 s of the first one mute.
- Muted (`m_boDisableSayMsg` or name in the deny list) or map flag `NOCHAT` -> SysMsg `g_sYouIsDisableSendMsg` ("禁止聊天") (`:8721`).
Dispatch on first char (`:8660-8720`):
| input | behaviour | message |
|---|---|---|
| `/who` , `/total` (command names `WHO`, `TOTAL`) | GM-permission commands (perm check) -> `HearMsg` | |
| `/name text` | `Whisper(name, text)` (`ObjBase.pas:2168-2230`): target must be online (`GetPlayObject`), `m_boReadyRun`, `m_boHearWhisper` and not in its block list, else SysMsg `<name> 无法发送信息./拒绝私聊/没有在线`; delivered as `RM_WHISPER` -> `SM_WHISPER` text `"<sender>=> <text>"`, colours F=`WhisperMsgFColor 252` B=`255` (GM sender: F 255, B 56). Sender gets NOTHING from the server (the client echoes locally) | `SM_WHISPER 103` |
| `!!text` | `SendGroupText(name + ': ' + text)` -> every group member incl. sender, text prefixed with `g_Config.sGroupMsgPreFix` | `RM_GROUPMESSAGE` -> `SM_SYSMESSAGE 100`, F `196`, B `255` |
| `!~text` | guild members (`SendGuildMsg`) | `SM_GUILDMESSAGE 104`, F 219, B 255 |
| `!text` (shout) | only if map not `QUIZ`; cooldown `10 s` (`m_dwShoutMsgTick`), level must be `> nCanShoutMsgLevel (7)` i.e. >= 8 (`SysMsg(g_sYouNeedLevelMsg [level+1])`), else wait text (`g_sYouCanSendCyCyLaterMsg [seconds left]`); text `"(!)" + name + ': ' + text`; `UserEngine.CryCry(RM_CRY, map, x, y, wide=50, F=0, B=151, msg)` -> every player on the same map with `|dx|<50 and |dy|<50` who has shout enabled (`m_boBanShout`, toggled by `@LetShout`) (`UsrEngn.pas:1508-1530`) | `SM_HEAR 40` with Recog 0 |
| normal text | `TBaseObject.ProcessSayMsg` (`:20401-20407`): `SendRefMsg(RM_HEAR, 0, F=HearMsgFColor 0, B=HearMsgBColor 255, 0, name + ':' + text)` -> every player in view range (12 cells, M1 view scan) incl. the speaker | `SM_HEAR 40` |
| `@command` | GM / player commands (6.4) | `SM_SYSMESSAGE` |
Filter mode (`m_boFilterSendMsg`): messages only echoed to self.

### 6.3 Messages and colours (`ObjBase.pas:5640-5680` `Operate` RM_ -> SM_ mapping)
All five use `MakeDefaultMsg(SM_xxx, Recog = sender object id (0 for CRY), Param = MakeWord(fcolor, bcolor), 0, 1)` + `EncodeString(text)`. `RM_HEAR -> SM_HEAR 40`, `RM_WHISPER -> SM_WHISPER 103`, `RM_CRY -> SM_HEAR 40` (same ident as normal talk; the unused `SM_CRY 102` is not sent), `RM_SYSMESSAGE -> SM_SYSMESSAGE 100`, `RM_GROUPMESSAGE -> SM_SYSMESSAGE 100` (`SM_GROUPMESSAGE 101` exists but is not sent), `RM_GUILDMESSAGE -> SM_GUILDMESSAGE 104`, `RM_MERCHANTSAY -> SM_MERCHANTSAY 643`. Ids: `Grobal2.pas:226, 241-245`.
Param low byte = foreground, high byte = background, both = palette index into the 256-colour Mir palette (`GetRGB` on the client). Defaults (`M2Share.pas:1838-1855`, GeeM2 `!setup.txt:477-498`): hear F 0 / B 255 (black text on white), whisper 252/255, GM whisper 255/56, shout 0/151, green sysmsg 219/255, blue 255/252, red 255/56, guild 219/255, group 196/255. Client prints `SM_CRY/SM_GROUPMESSAGE/SM_GUILDMESSAGE/SM_WHISPER/SM_SYSMESSAGE` only to the chat board (`ClMain.pas:4921-4934`); `SM_HEAR` also makes the actor with that recog show a speech bubble (`Actor.Say`, `Actor.pas:2825-2880`: width 150 px wrap, max `MAXSAY = 5` lines, shown 4 s `DrawScrn.pas:353`). Note shout is `SM_HEAR` with recog 0 -> no bubble.

### 6.4 Player-usable `@commands` (permission 0 in `M2Share.pas:2725-2765, 2925`; names configurable in `Command.ini`; GeeM2 `Command.ini` keeps the English names)
`@Date`, `@PrvMsg`, `@AllowMsg` (toggle whisper hearing `m_boHearWhisper`, texts `[允许私聊]/[禁止私聊]`), `@LetShout` (toggle `m_boBanShout`, `[允许群聊]/[禁止群聊]`), `@LetTrade`, `@LetGuild`, `@EndGuild`, `@BanGuildChat`, `@AuthAlly`, `@联盟`/`@取消联盟`, `@Diary`, `@Move` (random move), `@Searching`, `@AllowGroupRecall`, `@GroupRecall`, `@AllowGuildRecall`, `@GuildRecall`, `@UnLockStorage`, `@UnLock`, `@Lock`, `@PasswordLock`, `@SetPassword`, `@ChgPassword`, `@UnPassword`, `@MemberFunc(Ex)`, `@AttackMode` (cycle PK mode), `@Rest`, `@骑马/@下马`, `@LockLogin`. Handler: `ProcessUserLineMsg` `ObjBase.pas:7188`+ (split `sCmd` + params by space `: , TAB`), toggles at `:7616-7700`. `@PrvMsg <name>` adds a name to the whisper block list. For M5: `@AllowMsg`, `@LetShout`, `@AllowGroupRecall` (needs recall: skip), `@AttackMode` (if not already done).

### 6.5 Client chat window (`DrawScrn.pas:160-250`, `FState.pas:3865-3885`)
- 800x600: text origin `x = 209, y = SCREENHEIGHT - 128 = 472`, `VIEWCHATLINE = 8` lines of 13 px (`y + i*13`), drawn opaque with per-line back colour; box width `BOXWIDTH = (800/2 - 214)*2 = 372` px: the line is split by pixel width of the system font (GBK double-byte aware); the remainder goes to the next line prefixed with a space.
- Buffer `ChatStrs` capped at 200 lines (oldest deleted); `ChatBoardTop` = first visible line; adding a line auto-scrolls when the view is at the end (`ChatStrs.Count - ChatBoardTop > 8 -> Top++`). `Up/Down` arrows scroll by 1, `PageUp/PageDown` by 8 (`ClMain.pas:2262-2282`, only in the main scene). `ClearChatBoard` empties it. The wire text has the speaker name inside the text (`name:text`), and sysmsgs go through the same board. System lines in a separate transient area `m_SysMsgList` (top-left white list, `DrawScrn`): not read in detail.

---

## 7. Group

### 7.1 Messages
| msg | id | fields | notes |
|---|---|---|---|
| `CM_GROUPMODE` | 1019 | `Param` 1 = allow, 0 = disallow | server `ObjBase.pas:4776-4784`: `Param = 0` -> `ClientGroupClose` else `m_boAllowGroup = True`; replies `SM_GROUPMODECHANGED 659` Param 1/0 |
| `CM_CREATEGROUP` | 1020 | body = target name | `ClientCreateGroup :17542` |
| `CM_ADDGROUPMEMBER` | 1021 | body = name | `ClientAddGroupMember :17579` |
| `CM_DELGROUPMEMBER` | 1022 | body = name | `ClientDelGroupMember :17620` |
| `SM_CREATEGROUP_OK/FAIL` | 660/661 | FAIL Recog -1..-4 | client texts `ClMain.pas:5285-5301` |
| `SM_GROUPADDMEM_OK/FAIL` | 662/664 | FAIL Recog -1..-5 | |
| `SM_GROUPDELMEM_OK/FAIL` | 663/665 | OK body = name; FAIL Recog -1..-3 | |
| `SM_GROUPMEMBERS` | 667 | body `EncodeString("name1/name2/...")`, leader FIRST | `SendGroupMembers :21662` sent to every member; client `ClientGetGroupMembers :6205` rebuilds `g_GroupMembers` |
| `SM_GROUPCANCEL` | 666 | | client clears the list |

### 7.2 Rules (`ObjBase.pas:17522-17660`, `18936-18975`, `21636-21660`)
- `m_boAllowGroup` default False (`:1270`); saved in char data (`:24920`). Client toggles it with a button, 5 s client throttle (`g_dwChangeGroupModeTick`).
- Create (by a player not in a group): target must be online, not self, alive, not already in a group (-3), and have `m_boAllowGroup` (-4); fail codes: -1 = I am already in a group, -2 = target invalid/dead/offline. Creator becomes owner (`m_GroupOwner = Self`), member list = [owner, target] in that order. SysMsg to members "X 已加入小组" (`g_sJoinGroup`). Hook `@GroupCreate`.
- Add (owner only, -1 otherwise): `Count > nGroupMembersMax (10)` -> -5, i.e. a group may hold up to **11** members (`GROUPMAX = 11`, `Grobal2.pas:1049`; setup `GroupMembersMax=10`, GeeM2 `!setup.txt:241`); same target checks as create (-2/-3/-4).
- No level range limit and no distance limit in create/add (the client text "不够等级创建" is cosmetic).
- Delete (owner only, -1): target must be online (-2) and in my group (-3); `DelMember(target)`. A non-owner leaves via `CM_GROUPMODE` off (`ClientGroupClose`); the owner cannot leave that way (SysMsg).
- `DelMember` (`:18936`): removing a non-owner calls its `LeaveGroup` ("X 已退出小组" to the group, `RM_GROUPCANCEL` to him) and deletes it; removing the owner dissolves the whole group. After that, if the owner has `<= 1` members left, `CancelGroup` dissolves it ("你的小组已解散") and the owner gets `SM_GROUPCANCEL`, otherwise members are re-sent.
- Death removes the player from the group immediately (`ObjBase.pas:21042-21045`, anti-exp-farming). Logout/disappear also (`Disappear :15470-15480`). Periodic cleanup every 30 s drops dead/ghost members (`:4112-4136`).
- Group chat `!!` -> `SendGroupText` (6.2). Group dialog on the client: `DGroupDlg` (`FState.pas:5651-5780`, init `:1521-1543`): frame 120 (276 x 242) centered `((800-276)/2, (600-242)/2)`, buttons: allow-group (122, 20x19) at (20,18), create (123, 72x19) at (21,202), add (124) at (96,202), delete (125) at (171,202), close (371) at (260,0). Members listed in grey: leader at (28,80), others in two columns from y = 96 (+16 per row, x +100). Create/add/delete open a text-input message box ("请输入邀请加入小组的玩家名." etc.). Toggle key: `S` (`ClMain.pas:2224-2227`, `word('S')`, only when the chat edit box is hidden). Create is only offered when the member list is empty; add/delete when not empty.

### 7.3 Exp sharing (`TPlayObject.GainExp`, `ObjBase.pas:15557-15597`; called from the kill path M2 §5.1, `WinExp` single player)
- Called with the kill exp of the killer. If the killer has a group: over all members of `m_GroupOwner.m_GroupMembers` select those with `not dead` and `same map` and `abs(m_nCurrX - member.X) <= 12` (the code checks the X difference TWICE, Y is never checked: a quirk of the recreated source, INFERRED bug-for-bug option; the intended rule is within 12 cells). `sumlv = sum(Level)`, `n = count`.
- If `n > 1`: `exp = Round(exp * bonus[n])`, `bonus = [1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.8, 1.9, 2, 2.1, 2.2]` (index = n, 0..11); then each qualified member gets `WinExp(Round(exp / sumlv * member.Level))` (proportional to level), or `WinExp(Round(exp / n))` if `boHighLevelKillMonFixExp` (default False, GeeM2 `Exps.ini`/setup `HighLevelKillMonFixExp` `M2Share.pas:2141`, not set in GeeM2 setup). The non-qualified (far/dead) members get nothing. If `n <= 1` or no group: `WinExp(exp)` for the killer alone.
- Group item pickup rights: floor item owner is the killer; members of the owner's group may also pick up within the 2-minute window (M2 §6.4).
- Slave kills still credit the master (M2 §5.1).

---

## 8. Safe zones, map flags, gates, map change

### 8.1 `MapInfo.txt` format (`LocalDB.pas:445-1006` `LoadMapInfo`; GeeM2 `mapinfo.txt`, 3831 lines, 357 maps)
- `loadmapinfo <file>` lines include extra files from `Envir\MapInfo\` (`:490-504`).
- Map header (`:517-780`): `[mapId mapName serverIndex] FLAG FLAG(arg) ...` e.g. `[0 比奇省 0]`, `[0137 竞技之地 0]  NODRUG`, `[01142 高级武士之家 0] NORECALL  NORECONNECT(0114)`. Name may be `"quoted"`; `mapId|oldId` reuses a map file (`:544-553`). `serverIndex` is the multi-server index (0 for us). Map ids are STRINGS (`0`, `0121`, `D001`, `dygw`, `ygfx1`, `fox02`) and are also the names of the `.map` files in `Map/`.
- Flags (case-insens.; `;` comment): `SAFE` (no PK; `RefUserState` bit 2), `DARK`, `FIGHT` (guild-war PK zone, bit 1), `FIGHT3`, `DAY`, `QUIZ` (no shouting), `NORECONNECT(map)` (reconnect goes to that map), `CHECKQUEST(file)` (map quest script `MapQuest_def\<file>`), `NEEDSET_ON(n) / NEEDSET_OFF(n)` (quest flag gate), `MUSIC(id)`, `EXPRATE(n)`, `PKWINLEVEL/PKWINEXP/PKLOSTLEVEL/PKLOSTEXP(n)`, `DECHP(point/seconds)`, `INCHP(..)`, `DECGAMEGOLD/DECGAMEPOINT/INCGAMEGOLD/INCGAMEPOINT(..)`, `RUNHUMAN`, `RUNMON`, `NEEDHOLE`, `NORECALL`, `NOGUILDRECALL`, `NORANDOMMOVE`, `NODRUG`, `MINE`, `MINE2`, `NOTHROWITEM`, `NODROPITEM`, `NOPOSITIONMOVE`, `NOHORSE` (sets `boNOPOSITIONMOVE`, a source bug), `NOCHAT`, `L<n>` (light level). GeeM2 counts over 357 maps: `DARK 218, NORECALL 83, NORECONNECT 50, DAY 36, NORANDOMMOVE 34, MINE 19, FIGHT3 16, SAFE 8, QUIZ 7, NOPOSITIONMOVE 6, THUNDER 4, LAVA 4, FIGHT 3, NEEDHOLE 2, NODRUG 1` (THUNDER/LAVA/NOREBONNECT are not in the Delphi list = ignored). `SAFE` maps are only quiz/football/prison (`G001..G014`, `0162`); **map 0 and all shop/town maps are NOT `SAFE`**.
- Gates / links (`:855-880`): lines (not starting `[` or `;`) `srcMap sx,sy -> dstMap dx,dy` (separators space, `,`, `-`, `>`, TAB; the `;` ends it): `0    346,186  -> 0122    11,41`. Each line creates ONE one-way gate object on the source cell (`TMapManager.AddMapRoute` `Envir.pas:159-178`, `OS_GATEOBJECT`). The return gate is a separate line (usually several cells wide, 1-9 cells). GeeM2: 2 185 lines; 106 with source map `0`.
- Moving onto a gate cell: `TBaseObject.EnterAnotherMap` (`ObjBase.pas:20174-20230`, uses `Envir.pas:716, 1300`): the gate's target map must exist; the player is removed from the old map, visible lists cleared, `m_PEnvir`, `m_nCurrX/Y` set, `RM_CLEAROBJECTS`, then `RM_CHANGEMAP` -> `SM_CHANGEMAP 634` (Recog = player id, Param = x, Tag = y, Series = day brightness, body `EncodeString(mapName)`) (`ObjBase.pas:5794-5797`); `AddToMap`, a fresh view scan follows. Script `MAPMOVE` / `SpaceMove` (`:4400-4430`) uses the same `RM_CLEAROBJECTS + RM_CHANGEMAP` (+ `RM_SPACEMOVE_SHOW` effect `SM_SPACEMOVE_HIDE 800 / _SHOW 801`). Login uses `SM_NEWMAP 51` (`:5618`).
- `SM_AREASTATE` (`RefUserState` `ObjBase.pas:4469-4476`): Recog bits 1 = `FIGHT` zone, 2 = `SAFE`, 4 = in free-PK area; sent on map change.
- Safe zone rule `InSafeZone` (`ObjBase.pas:21527-21562`): `Flag.boSAFE` OR within `nSafeZoneSize (10)` cells of the `RedHome` point (`RedHomeMap=3, 845,674`) OR near entries of `g_StartPoint` (`g_StartPoint` is never filled in the recreated source: `LoadStartPoint` fills `g_StartPointList` only, `LocalDB.pas:1579-1615`) -> so only the map flag and the red-name home area count. `StartPoint.txt` is only used for respawn points (`GetStartPoint`, `ObjBase.pas:9893+`). `InSafeArea` uses +-60 cells of start points (also dead code path). INFERRED decision for TS: the spawn town on map 0 has NO safe zone in the reference data (M2 `InSafeZone` false), so players and monsters can fight in town; keep that.

### 8.2 Maps linked from map 0 (GeeM2, 106 gate cells to 39 maps)
Counts in brackets = number of gate cells. Town/buildings: `0122`[3] 宫殿 (palace, `DAY`), `0110`[2] `0111`[2] `0112`[2] 研究院, `0102`[1] 肉店, `0108`[1] 药店, `0104`[1] 书店, `0107`[1] 会议室, `0125`[3] 东方宫殿, `0103`[4] 商店, `0105`[4] 首饰店, `0106`[4] 服装店, `0101`[2] 客栈, `0128 0129 0123 0124 0135 0134 0133 0130 0131` 密室, `0114/0115/0113` 高级武士/魔法师/道士之家, `0137`[3] 竞技之地 (`NODRUG`), `0118` 入口, `0121` 兵营, `0127` 监狱, `0136` 边界旅馆, `0132`[3] 边界书店, `0138` 旅馆一楼, `0141`[2] 首饰店, `0140` 仓库. Outdoor: `D001`[1] 兽人古墓一层 (`DARK`), `D011`[2] 洞穴一层 (`DARK`), `1`[18] 沃玛森林, `2`[18] 毒蛇山谷, `D401`[2] 废矿入口 (`DARK MINE`), `dygw`[9] 废弃之地.
Gates within +-40 cells of the spawn (289,618): `(309,613)->0121 (3,16)`, `(310,600)->0127 (14,16)`, `(266,630)->0130 (7,11)`, `(272,621)->0131 (5,15)`, `(295,649)->0136 (3,19)`, `(282,636)/(282,635)/(283,635)->0132 (13..15,14..15)` bookstore, `(274,636)->0138 (5,10)`, `(302,622)->0141 (2,11)` and `(311,631)->0141 (17,26)` jewelry, `(307,627)->0140 (2,10)` storage, `(318..321,653..656)->dygw (64,86)`.
Return gates are listed in each building's own lines (e.g. `0140 ... -> 0 ...`). The `.map` files for these maps must be present in the map data (`packages/assets` map conversion: verify `0132/0138/0140/0141` exist before relying on them).

### 8.3 What the spawn town needs
- To buy/sell/repair: nothing (open map).
- Storage keeper: gate `(307,627)->0140 (2,10)` and the `0140` map + NPC `6Twh` at (8,9).
- Jewelry: `0141`; books: `0132`; all `+N`-typed shops.

---

## Open questions / uncertain
1. **Price +10% (4.1)**: `CheckItemPrice` is part of the recreated source; the original Mir2 shop price for 金创药(小量) is likely `StdItems.Price` (40). Decide: follow the recreated code (44) or list price (40). Both give consistent buy/sell halves. INFERRED the 1.76 client shows list price; test against any known screenshot.
2. `@makedrug` is never enabled in GeeM2 (header spelling) so make-drug is out of scope; `@prices`, upgrade weapon, castle/guild NPCs, king: out of scope.
3. `merchant.txt` 7th/8th columns (`flag`, `appr`): `m_nFlag` is stored only; confirm it is not used for NPC `m_btDirection`. NPC direction at start = default (0); random turns only after `Run` (250 ms tick).
4. `GetNpcOffset` for appr > 22 and the frame layout of `npc.wzl` (the converted lib is missing): verify frame counts with the converted `npc` lib; appr 0..22 are 60 frames each (3 dirs x 10 frames + attack frames).
5. Chat ident numbers were read from `Grobal2.pas` (40/100/103/104/643). Group chat goes via `SM_SYSMESSAGE` (not `SM_GROUPMESSAGE`) and shout via `SM_HEAR`, as in `Operate`.
6. Shout reaches `|dx|<50, |dy|<50` on the same map only (not whole server); `RM_CRY` is sent as `SM_HEAR` with Recog 0.
7. GroupExp X-only distance check: keep the quirk or use a full 12-cell box (documented intent). Level-sharing formula uses `Round(exp/sumlv*level)` (default) — GeeM2 default `HighLevelKillMonFixExp=0`.
8. Client `g_nMDlgX/Y` auto-close distance is not confirmed (only the variables read); server side range is 15 cells (dialog select) and `<=15` (click).
9. Safe zone: `g_StartPoint` list empty in the recreated source (dead code). The real Mir2 had safe zones around town centres; GeeM2 map 0 has no `SAFE` flag. Not needed for M5.
10. Storage: capacity 39 items hard-coded; GeeM2 scripts reference extra storage pages (`OpenStoratge`, `CheckStorageOpen`) not present in Delphi: ignore.
11. `ScriptGotoCountLimit` code default 30 (comment says 10); GeeM2 setup does not set it.
12. `QFunction`/`QManage` hooks are optional for M5; `@Login` is empty in GeeM2 (empty `QManage.txt`), so login needs no script.
13. Text encoding: Delphi `Pos`/`Copy` on GBK bytes; label compare is ASCII case-insensitive. In TS use JS strings; the 80-byte chat limit means GBK bytes (a Chinese character = 2): count bytes after GBK encode, or limit to 40 CJK / 80 ASCII chars.
14. The `@trading` link in every shop (`打开/@trading`, "open market"): no server function in this source; ignore (it just shows the same dialog); consider removing the link from the loaded script text.

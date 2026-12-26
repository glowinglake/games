# Bot guilds (行会) and the 沙巴克 siege schedule

Date: 2026-11-26. Branch: `m10-regions`. Sources: M2Server/Guild.pas, Castle.pas:619-700 (TUserCastle.Run), 1220-1230
(AddAttackerInfo), M2Share.pas:1754-1758; GeeM2 `Npc_def/国王-0122.txt`. Existing port: `game/guild.ts`, `game/castle.ts`.

## What Delphi does (research)
- **Create a guild:** 国王 NPC in 比奇皇宫 (0122), `@@buildguildnow`: 1,000,000 gold + 1 沃玛号角; the founder is 掌门人.
- **Members:** the chief adds a player who stands within 2 cells and allows guilds (no consent dialog); 200 members max.
- **Guild war:** chief pays 30,000 gold at the 国王 NPC (`@@guildwar`); 3 hours; members of the two guilds may fight
  anywhere (orange names).
- **Siege sign-up:** chief at the 国王 NPC (`@requestcastlewarnow`) with 1 祖玛头像; Delphi date = today + 4 days.
- **Siege start:** at hour 20 (nStartCastlewarTime) on the sign-up date, if any guild signed up; 3 hours; the castle
  area (map 3 near 644,290, the palace 0150, the secret room) is free PK; walls lose stone mode; the main door closes.
- **Capture:** after the first 10 minutes, when every living player in the palace (0150) is in one attacking guild,
  that guild owns the castle (tax, 80% shop prices, castle gold).
- **Gaps in the port:** no automatic war start (only POST /test/siege); sign-up date is "today" (not +4).

## Decisions (user, 2026-11-26)
- Bot leaders pay less: level 25+ and 10,000 gold, no 沃玛号角. Players keep the Delphi cost.
- Siege: sign up the same day; the war starts at 20:00 local time and lasts 3 hours (players and bots).

## Plan
- [x] 1. Siege schedule in `castle.ts`: CastleManager.tick starts the war at 20:00 local on a day with sign-ups
      (once per day, like m_boStartWar), broadcasts the 10-minute end notice, stops after 3 h. Wall clock injected
      for tests. Unit tests.
- [x] 2. Personality: `leader` (领袖气质, ~8% of bots, from the name hash). Panel shows it.
- [x] 3. Bot guild create: a leader bot at level 25+ with 10,000+ gold (saves for it) walks to the 国王 NPC and
      builds a guild with a generated Chinese name (`GuildManager.buildGuild` with a bot cost option).
- [x] 4. Bot recruit: a chief bot invites guild-less bots (and players who allow guilds) near it; a bot accepts
      when its personality fits (not every bot joins). Guild chat lines (`!~`).
- [x] 5. Guild life: members hunt near the chief sometimes; brawler chiefs declare guild wars (30,000 gold) on
      rival guilds; members attack war enemies on sight.
- [x] 6. Siege for bots: a strong chief bot signs up at the 国王 NPC (bot cost: level 30+, 50,000 gold instead of
      the 祖玛头像); at war time members of attacking and owning guilds go to 沙巴克 (map 3), break the door,
      fight, and hold the palace 0150.
- [x] 7. Panel: guild count, top guilds (members, chief), castle owner, next/active siege.
- [x] 8. Tests (unit + one e2e for the schedule), run 1000 bots on the real server, commit.

## Later (user reports)
- [x] 幻境: bots seldom reach H008-H010 and pile up on H007 (2026-12-01; live DB: 1837 of 7007 bots on H007, 0 on H009).
  Cause: `brain.ts` STATIC_RACES held race 101 (祖玛卫士, 祖玛雕像). H007 is a copy of D505 with 219 of them in a
  466-cell maze. (1) As fixed cells, a stone statue closed a corridor for the planner (no route, bad gate) before the
  bot came near enough (2 cells) to wake it. (2) As non-prey, an awake statue stood on the next path cell and hit the
  bot, which waited for it to move. Fix: STATIC_RACES without 101; `isPreyMonster` = not static and not stone. Test
  `bots/huanjingTravel.test.ts` (real data): a level 55 warrior goes H007 -> H010 through a plug of 3 statues at
  H007 114,17-19 (fails without the fix). Probe on a DB copy, 5000 bots, 430 s: H007 pile 578 -> 87, H007 -> H008
  crossings 19 -> 403, bots on H009 17 -> 77, H010 10 -> 14 (H010 is balance: the 牛魔 kill or turn back the bots).
  `npm run bots:bench` 5000 bots: 7.53 -> 7.27 ms per tick. Not changed: zones.ts NOT_PREY still has 101, so bots do
  not pick statues as hunt-spot monsters.
- [x] 幻境: the mouse cannot select 赤月恶魔 (fixed: RaceImg 34/35 draw with direction 0, like Delphi TBigHeartMon).
- [x] Bot panel 2.0 (2026-11-27, done: tabs 概览 地图 统计 行会 排行; GET /api/bots/map): the bot button opens a large window (like the full map view) with one tab per
  section, each with much more detail:
  - Maps: bot count on every map and dungeon floor; a click on a floor draws that map with the bots' live positions.
  - Stats: aggregates with mean and percentiles (p50/p90/max), e.g. level, gold, gold farmed per hour.
  - The other sections of today's panel (modes, jobs, personalities, guilds, castle, top bots) as their own tabs.
- [ ] 20 000 bots (user, 2026-11-27): plan `docs/superpowers/plans/2026-11-27-bots-20k.md` (10 tasks, a bench gate
  after each). Tasks 1-9 done (results `docs/notes/bots-20k-bench.md`): 20 000 bots now run at 15.2 ms per tick
  (was 4 363 ms), but bots think ~1.7 s late (the 8 ms think limit). Open: far-bot mode (user decision) or smaller levers.
- [x] Boss floors (user, 2026-11-27; done: zones.ts BOSS_FLOORS, x1.5 score; A/B 5000 bots, 15 min: 447 -> 826 bots
  with a boss-floor spot, mostly 幻境 H005/H007): bots want more to farm floors that have a boss: 赤月魔穴 D10062
  (赤月恶魔), 恶魔祭坛 D10061 (user meant this for 恶魔巢穴; high-end monsters), 祖玛 7 层 D5071-D5074 and 祖玛教主之家
  D515, 沃玛 3 层 D024 (沃玛教主), 牛魔 7 层 D2079 (牛魔王), 封魔殿 D2013 (虹魔教主), 幻境 H005-H010.
- [x] 怪物攻城 (user, 2026-11-28; done, plan `~/.claude/plans/delightful-enchanting-river.md`): any player starts it
  with 【触发怪物攻城】 in the bot panel (POST /api/siege/monster/start). idle -> countdown 180 s -> active 600 s (a wave
  every 15 s, 40 waves, 50 monsters per wave for both towns, at most 600 alive) -> cleanup 60 s -> idle; a start in the
  other states is refused. Lv 50+ elites and bosses (more bosses later) march with a flow field through the gates of
  比奇城 / 盟重土城 to the safe point and hit players, summons and bots there (PvP stays off); normal drops; the rest
  is removed at the end. 30% of the bots on town and field maps defend (mode defendMonsterSiege, 守城). All tuning in
  `game/monsterSiegeConfig.ts`. Bench, 5000 bots, 4 workers, 120 s: 5.87 -> 6.27 ms per tick during waves 1-8 (850
  defenders, 400 spawned, 216 killed). No players or bots: 145 of 200 monsters (比奇) and 142 of 200 (盟重) in the
  safe zone after 120 s. Live check in the game: not yet (needs a server restart).
- [x] 怪物攻城 more towns and more pressure (user, 2026-12-01): 苍月岛 (5) and 白日门 (11) join 比奇城 and 盟重土城
  (spawn cells traced by walk distance like 0.map/3.map; equal shares, 12-13 monsters per town per wave). Tiers: 4
  weak melee elites out, 3 ranged in (变异骷髅0, 牛魔法师, 狐月虎虫; ~40% of elites shoot), 古代黄泉教主 /
  古代沃玛教主 / 古代祖玛击雷将 added, boss weights up (first wave 0.65/0.25/0.08/0.02, last 0.3/0.35/0.22/0.13).
  Siege monsters see 14 cells (was 5), search every 0.6 s (was 1-5 s) and look for a nearer target every 3 s (was 8 s).
  Bench, 5000 bots, 4 workers, 120 s: 7.84 ms per tick (was 6.27), 531 defenders, 400 spawned, 119 killed; monsters
  in the safe zones 17/1/10/1 (they fight on the way in). Live check in the game: not yet (needs a server restart).
- [x] 怪物攻城 tuning (user, 2026-12-01): 100 monsters per wave (25 per town), cleanup grace 5 min (was 1 min), boss
  tiers most of each wave (first wave 0.3/0.4/0.2/0.1, last 0.1/0.3/0.35/0.25: ~70% -> ~90% bosses). A bot killed by
  a siege monster revives after 60 s (monsterSiegeConfig botReviveMs; other deaths still BOT_REVIVE_MS 10 s).
  Bench, 5000 bots, 4 workers, 120 s: 7.97 ms per tick, 589 spawned + summons = 604 alive (the 600 cap is full by
  wave 8), 107 killed, 197 bots dead at the end (was 20), monsters in the safe zones 39/17/47/0.

# AI bot heroes (机器人英雄)

Date: 2026-11-26. Branch: `m10-regions`. Not Delphi.

## Goal

N warrior bots live in the world like players. They are saved in the DB like players. They start at 新手村
at level 1, hunt, drink potions, pick up and sell loot, buy and wear gear, level up, move to harder maps,
die and come back in their last town, and say short lines (我要去练级, 我要回城补给). Start with 1000.
A pull-down panel in the client shows bot stats and sets the bot count.

## Decisions (user, 2026-11-26)

- Travel: walk through map gates only (no NPC teleports).
- Death: same as players (bag and gear drop when MIR2_DIE_DROP_BAG is on).
- Any player may change the bot count.

## Design

1. **A bot is a real `Player`.** `World.enter()` makes it, like a session does. Its `send` drops messages.
   Same rules as players: speed, hit timers, weight, bag, death, drops, exp, level-up, saves.
2. **Bots act through the player queue.** The brain pushes the same CM_* actions a client sends
   (walk, run, hit, eat, take on, pick up) into `p.queue`. Shops use the same functions as a client
   (`world.buyItem`, `world.sellItem`, `merchantDlgSelect`). No cheats.
3. **Bots see server state directly** (envir objects, items, merchants). No message parsing.
4. **DB:** bots are normal `characters` rows under the account `#bots` (a login cannot use `#`).
   New table `bot_meta (name, created_at)` is not needed; the account is the marker.
   `meta` key `bot_target` keeps the wanted count across restarts.
5. **Names:** unique 2- or 3-character Chinese names (surname + given name lists); checked against
   `characterExists`.
6. **Brain = a small state machine** per bot, run every 250 ms (bots spread over ticks):
   - `hunt`: pick the nearest monster that fits; walk to it (A*), hit it. Pick up own loot.
   - `drink`: HP < 45% and has potion -> eat. No potion and HP low -> `return`.
   - `return` (回城补给): bag almost full, no potions, or gear broken -> go to the town, then `shop`.
   - `shop`: sell loot (not potions, not better gear), buy potions, buy the best gear it can wear and pay,
     wear it; then `travel` to a hunting map.
   - `travel`: walk the gate path to the target map (BFS over MapInfo gates, A* inside each map).
   - `dead`: wait 10 s, then leave + enter (the same as a player re-login: revive in the home town).
   - Chat: a line on each state change (with a cooldown), and a random line every few minutes.
7. **Hunting zones:** computed at start from mongen + monster levels: for each map, the typical monster
   level. A bot picks a reachable map whose level fits (about bot level - 6 .. bot level + 1). Level 1-7
   stays near the 新手村 start.
8. **Pathing:** A* on the walk grid with a node limit; paths are cached; a blocked step makes a new path.
9. **Online count:** the server keeps `target` bots online. Start: bring offline bots online first,
   then create new level-1 bots; 20 per second so the start is smooth. Lower target: the newest bots
   in the list leave (saved, like a logout).
10. **Client panel ("机器人 F11")**: a pull-down like 画质 F12. It shows total / online / dead, level
    groups, the top maps with bot counts, and a short list (name, level, map, state). It has a number box
    and buttons to set the target. Data: `GET /api/bots`, `POST /api/bots/target` (any player may
    change it; user decision). Vite already proxies `/api`.
11. **Load:** 1000 extra players. Bots skip the client message work where they can (their view scan
    keeps only the sets). Measure the tick time before and after; target < 5 ms per tick on average.

## Files

- `packages/server/src/bots/names.ts` (+ test): unique Chinese names.
- `packages/server/src/bots/path.ts` (+ test): A* and gate routes.
- `packages/server/src/bots/zones.ts` (+ test): hunting maps by level.
- `packages/server/src/bots/gear.ts` (+ test): item scores, best buy, what to sell.
- `packages/server/src/bots/brain.ts` (+ test): the state machine.
- `packages/server/src/bots/botManager.ts` (+ test): online/offline, target, stats, DB.
- `packages/server/src/db/database.ts`: bot account, list bot characters, get/set target.
- `packages/server/src/game/world.ts`: `isBot` skips view-scan messages; a hook to run bots each tick.
- `packages/server/src/net/server.ts`: `/api/bots` endpoints; start the manager (`MIR2_BOTS` = start target,
  default 1000; 0 = off).
- `packages/client/src/ui/botPanel.ts`: the panel (new file; one line in playScene to create it).

## Steps

- [x] 1. Names, DB bot account, BotManager online/offline with an idle brain; tests.
- [x] 2. Pathing (A*, gates) and zones; tests.
- [ ] 3. Brain: hunt, loot, potions, death and respawn; tests on a small built map.
- [ ] 4. Brain: town trips, sell, buy, wear; travel to zones by level; chat lines; tests.
- [ ] 5. Server API + client panel.
- [ ] 6. Run 1000 bots on the real server; measure tick time; watch bots level for 30 min; fix. (2026-11-26: started on :7000, 921 online after 1 min, tick 7.7 ms avg. Gold: keep the fair economy, no bot gold rate.)

# 炼药 and 武器修炼 (Delphi merchant features)

Date: 2026-11-25. Branch: `m10-regions`. Source: ObjNpc.pas (MakeDurg 1467, ClientMakeDrugItem 2276, UpgradeWapon
1034, GetBackupgWeapon 1230), ObjBase.pas 18700 (CheckWeaponUpgrade), MirClient ClMain.pas 5142/5250, Actor.pas 3552.

## Facts

- 炼药: 13 药店 scripts link `@makedrug`. The list is the NPC's `[goods]`; each costs nMakeDurgPrice 100 gold.
  The recipe of each drug is in `Envir/MakeItem.txt` (`[drug]` then `<material> <count>` lines). We do not have
  that file yet: it is in the GeeM2 repo (2633 bytes).
- Messages: SM_SENDUSERMAKEDRUGITEMLIST 712 (`name/0/price/1/` list), CM_USERMAKEDRUGITEM 1034 (item name),
  SM_MAKEDRUG_SUCCESS 713 (recog = gold), SM_MAKEDRUG_FAIL 714 (recog 1..4). The client uses the shop menu
  dialog with a make-drug flag: a click sends CM_USERMAKEDRUGITEM.
- 武器修炼: 兵器店老板 (0151) and the 沙城 refine NPC. `@upgradenow`: needs a weapon on, 10000 gold and a
  黑铁矿石 in the bag. The NPC keeps the weapon; it eats every 黑铁矿石 and accessory (StdMode 19–26) in the
  bag and makes btDc/btSc/btMc/btDura from them. `@getbackupgnow` after 1 hour: durability change, and
  btValue[10] = 10..12 / 20..22 / 30..32 (DC / MC / SC +1..+3) or 1 (it breaks). The first hit with it applies
  the value (if DC+MC+SC < 20), or the weapon breaks: SysMsg, SM_BREAKWEAPON 1102, effect magic 3750 + dir*10,
  5 frames, 120 ms. Answers: `~@upgradenow_ing/_ok/_fail`, `~@getbackupgnow_ok/_fail/_ing/_bagfull`.
- Delphi keeps the NPC's weapon list in a file per NPC; records older than 8 days are cleared.
- Delphi bug, kept: the SC branch reads btMc.

## Plan

- [x] Assets: `fetch` downloads `Envir/MakeItem.txt`; shared parser for it.
- [x] Shared: the 4 + 1 message ids; `@makedrug` / `@upgradenow` / `@getbackupgnow` permissions in the header.
- [x] Server 炼药: `@makedrug` sends the list; CM_USERMAKEDRUGITEM checks gold, materials, bag; takes them, gives
      the drug, answers 713 / 714.
- [x] Client 炼药: the list opens the menu dialog in make mode; a click sends CM_USERMAKEDRUGITEM; 713 sets gold
      and says 药品制作成功; 714 shows the 4 Delphi messages.
- [x] Server 武器修炼: upgrade and get-back as Delphi, the weapon list in a new sqlite table (survives a restart),
      first-hit apply / break, SM_BREAKWEAPON to viewers.
- [x] Client: SM_BREAKWEAPON draws the 5-frame effect on that actor.
- [x] Tests (unit for each Delphi branch, e2e for one drug and one upgrade), NPC link rescan, commit.

## Review

- 炼药 committed first (bc304e4). 武器修炼 next: `server/game/upgradeWeapon.ts`, table `upgrade_weapons`, the attack
  hook, and the client break effect.
- Found and fixed on the way: worn item values did not change real stats (only the client display). recalcAbility now
  uses GetItemAddValue (`withAddValues`), so upgraded and dropped items with values count in combat.
- The two Delphi texts for broken / refined weapons are garbled in the source; close Chinese texts are used.
- Tests: 865 unit (new: makeItem, merchant 炼药, upgradeWeapon ×8, database, items values, break effect), e2e
  smith.spec.ts (make a drug; upgrade and get-back answers), full e2e 43 passed.


# 幻境 (H001–H010): rebuild from client maps, GeeM2 scripts and a player walkthrough (not Delphi data)

Date: 2026-11-25. Branch: `m10-regions`. The user approved the defaults below.

## Facts

- GeeM2 turned 幻境 off: no MapInfo, no mongen, NPC lines commented out in Merchant.txt, `[@h1]` text has no link.
- Shanda client H001–H009 are exact copies of shipped maps; H010 is very likely D2073 (same minimap 184, gate at
  371,376 next to the walkthrough's 圣域之门 370,374). MiniMap.txt has H001–H010.
- Walkthrough (sohu.com/a/872052274_122317256): 盟重 幻境使者 (344,337); exits 1 (12,11), 2 (362,230), 3 NPC 幻境向导
  (83,83), 4 (191,123), 5 (38,228), 6 尸王 tunnel (82,26), 7 (121,12) -> 迷宫 -> 8, 8 (22,29), 9 (151,105), 10 屠龙殿
  圣域之门 NPC (370,374). 7 of 8 exits sit within 3 cells of a twin-map gate.

| Floor | Twin | Back gate -> lands | Forward exit -> lands |
|---|---|---|---|
| H001 幻境一层 | E602 | 72,65 -> 盟重 3 343,338 | 10,9 -> H002 205,198 |
| H002 幻境二层 | D711 | 205,197 -> H001 11,10 | 364,229 -> H003 16,19 |
| H003 幻境三层 | D024 | 16,18 -> H002 363,230 | NPC 幻境向导 83,83 -> H004 12,27 (GeeM2 script) |
| H004 幻境四层 | D606 | 9,25 -> H003 83,85 | 193,124 -> H005 12,155 |
| H005 幻境五层 | D2053 | 12,154 11,155 -> H004 192,123 | 36,225 36,226 -> H006 26,74 |
| H006 幻境六层 | D717 | 25,75 -> H005 37,228 | 83,25 -> H007 96,101 |
| H007 幻境七层 | D505 | 95,102 -> H006 82,26 | 123,10 -> H008 82,81 (迷宫 skipped) |
| H008 幻境八层 | D2013 | 83,82 82,83 81,84 80,85 -> H007 122,11 | 22,29 (new) -> H009 289,150 |
| H009 幻境九层 | D10031 | 290,151 -> H008 24,30 | 149,103 -> H010 156,156 |
| H010 幻境十层 | D2073 | 155,155 155,156 -> H009 151,105 | NPC 圣域引路人 370,374 -> 圣域 (not open) |

## Plan

- [x] `shared/game/huanjing.ts`: floors (id, title, twin); CLIENT_MAPS gets H001–H010.
- [x] Assets: `fetch` copies each twin map file to H00x (no RAR); downloads the scripts of the 幻境 merchants.
- [x] Server `data/huanjing.ts`: MapInfo defs (twin flags, expRate 2), gates above, spawns copied from the twin
      (恶灵僵尸 / 恶灵尸王 -> 尸王: no art; plus one 尸王 at H006 82,26), merchants (commented GeeM2 lines + 幻境使者
      at 盟重 344,337 with our script, + 圣域引路人 Hsender10 at H010 370,374). Only when the twin maps load.
- [x] MapFlags.expRate (default 1); death.ts multiplies kill exp by it.
- [x] Tests: unit (data, exp), real-data check (cells walkable, chain 盟重 -> H010 and back), e2e floor walk.
- [ ] Commit, rebuild client, restart server (user).

## Review

- Pipeline (`npm run fetch` / `convert` with `--maps H001,..`) copied the 10 map files and found all 9 GeeM2 scripts.
- 845 unit tests (5 new in data/huanjing.test.ts incl. real-data walk and reachability checks, 1 in death.test.ts).
- e2e/huanjing.spec.ts: 幻境使者 -> 幻境一层, 幻境向导 三层 -> 四层, 圣域引路人 -> not open, gates 1 -> 10 and back to 盟重.
  Full e2e: 41 passed (one m4 timeout in an earlier run passed alone and on the rerun).
- Other machines must run `npm run assets:fetch` / `convert` again: preflight asks for the H maps (CLIENT_MAPS).
- Bosses (2026-11-25, our choice, not from any source): floors 3, 4, 8 keep the twin's 沃玛教主, 触龙神, 虹魔教主.
  Added near each floor's way forward: 1 尸王 (15,16), 2 白野猪 (359,222), 5 黄泉教主 (43,228), 6 尸王 (82,28),
  7 祖玛教主 (118,12), 9 赤月恶魔 (156,106; the twin's 神石毒魔蛛 cannot show), 10 牛魔王 (373,369).
  Respawn 10 min (small) / 30 min (HP 5000+). Real-data test: cells walkable, monsters in the table and drawable.

# M8: full 比奇, 沃玛森林, 毒蛇山谷, 盟重 and their dungeons

Date: 2026-11-18. Branch: `m8-regions` (from `m7-release`).

## Scope

- Maps: every MapInfo map reached by gates from `0` 比奇省, `1` 沃玛森林, `2` 毒蛇山谷 and `3` 盟重省, plus
  their no-gate copies (`D032`–`D053`, `01132`–`01152`, `0162`). 189 maps (27 shipped now).
- `1` 沃玛森林 is in: map `0` has gates to it, and it is the way into 沃玛寺庙 (D022, D024 already ship).
- Out: GeeM2-only maps `dygw`, `hsdk*`, `ygfx*`, `fox*`. They use `objects8`–`objects256`; the Shanda
  client has only `objects`–`objects51`, and their monsters (race 129–156) are not ported.
- Out: monsters the Delphi 1.76 client cannot draw (幻影寒虎 RaceImg 101, 祖玛击雷将 RaceImg 100), and
  红野猪3 / 黑野猪3 (not in the GeeM2 Monster table; Delphi would not spawn them either).

## Facts found (2026-11-18)

- All 189 map files: GeeM2 repo (`FOX01.map` is upper case; fox maps are out anyway).
- Art: no new tile or object library. New monster libraries `mon12`–`mon15` (野猪, 蜘蛛, 钳虫, 蝎蛇, 触龙神).
- Odd map cells: `D505` smtiles index 32767, `D714` objects3 index 9799 (library has 9229),
  `E702`/`R001` area 255. Check that the client skips them.
- Monsters: 2,114 spawn lines, 27,599 monsters, 110 kinds. All races ported.
- Sounds: `SOUND_MONSTER_APPEARANCES` lists only the M2 appearances; M6 monsters have no sound yet.

## Steps

- [x] 1. Branch `m8-regions`. Add the maps to `CLIENT_MAPS`, `mon12`–`mon15` to `CLIENT_LIBRARIES`.
- [x] 2. `assets:fetch`, `assets:convert`, `assets:scan-map`, `assets:check` (0 decode errors).
- [x] 3. Odd cells: confirm the client skips missing frames; make scan-map ignore the Delphi "no image" values.
- [x] 4. Sounds: derive the monster appearances from the spawned monsters, not a fixed list.
- [x] 5. `data:check`, `scripts:check` on all new maps; fix what fails.
- [x] 6. Server load: measure start time, memory and tick time with 27,599 monsters.
- [x] 7. Tests: unit tests for changed code; e2e walk through gates 0 → D001 → D002, 3 → D501 → D502.
- [x] 8. Live check in the browser: screenshots of new maps in `/tmp/mir2-m8-shots/`.
- [x] 9. Full gate, docs (HANDOVER, m8-check note), commit.

## Review

- Done. Results: `docs/notes/m8-check.md`.
- Changes beyond the plan: `objectLibName` maps btArea > 14 to `objects` (Delphi GetObjs); `MonsterSprite` keeps
  the last frame on an empty frame (the mon12-mon15 copies are partial); scan-map warns on short libraries.
- Gate: 696 unit tests; e2e 26/26 in 2 of 3 runs (run 1: two m5/m6 timeouts on a slow run; both pass alone).

# M9: 白日门, 赤月峡谷, 封魔谷 (2026-11-18, branch `m9-regions`)

- [x] Art check of the 5 remaining classic regions (91 maps): 白日门, 赤月, 封魔谷 good; 苍月岛, 魔龙城 too partial.
- [x] Add 44 maps to `CLIENT_MAPS`; fetch, convert, scan, data, script and sound checks.
- [x] e2e: `e2e/m9.spec.ts` (6 gate hops); gate helpers shared in `e2e/gates.ts`.
- [x] Fix found: own character / focus drawn again over map objects at 50 % (`GhostLayer`, PlayScn.pas:1361-1385).
- [x] Gate: 721 unit tests, 27 e2e tests. Results: `docs/notes/m9-check.md`.
- [x] Full region map on Tab (client option, not Delphi), plus the Delphi `没有可用的小地图。` message. 725 unit, 28 e2e tests.

# M10: Korean client as a second art source; 苍月岛 town, 牛魔寺庙 and 魔龙城 (plan, 2026-11-19)

Branch `m10-regions` from `m9-regions` (= `master` `d1d533c`).

## Facts found (2026-11-19, scripts in `/tmp/mir2-art-scripts/`)

- Korean client: `mirfiles.com/resources/mir2/clients/wemade/Korea%20Client.rar`, 4,168,380,026 bytes (the server
  drops the connection; resume like the Shanda RAR). Libraries are "new WeMade" `.wil` + `.WIX`: count at 0x2C,
  offsets from **0x34** (checked: Korean frame i = Shanda frame i, same size and draw offset). Frame = w, h, px, py
  (int16), 4 unused bytes, int32 size, a flag byte (8 = raw deflate), 5 unused bytes, then RGB565 rows bottom-up.
  (Corrected in step 2: not 8-bit palette art.)
- Same layout as Shanda (same size on 98–100 % of frames both have) and a superset (Korea has every Shanda frame):
  tiles, smtiles, objects–objects7, mon1, mon3–5, mon7–10, mon12–14, mon16–18, mon23. Different art in parts (do
  not merge): mon2 (64 %), mon6 (84 %), mon11 (38 %), mon15 (88 %). New: objects8, objects9, objects10, mon21, mon22.
- Coverage with Korean frames filling empty Shanda frames:
  - 魔龙城 (16 maps): objects 50 % → 99 %; monsters complete 1 % → 99 % (魔龙教主 0 → 100 %).
  - 苍月岛 (23 maps): objects 96 % → 100 %; 牛魔 family, spiders, 蝎子 complete. The 骷髅 / 恶灵 family (mon15 past
    frame 640) is in neither client: Shanda-only art (research session; maybe in the 23 GB 2025 Shanda client).
- Art-less spawns: 苍月岛 town 60 of 717; 牛魔寺庙 0; 尸魔洞 / 骨魔洞 75–85 %.
- Ways in: 魔龙城 only through the NPC 远古比奇传送石 on map 5 (`mapmove 6 76 249`). 苍月岛: NPC 海边老人 on map 0,
  and gates D003 → D2053 (尸魔洞), D422 → D2062 (骨魔洞).
- The server loads every GeeM2 map, so a gate from a shipped map into an unshipped one (D003 → D2053 today) sends
  the client to a map it has no file for. Check what happens now; refuse such moves.

## Scope

- In: 苍月岛 town `5` + shops B351–B356, 牛魔寺庙 D2070–D2079 (incl. no-gate copies D2074, D2077), 魔龙城 16 maps
  (6, 61–66, 611–613, 621, 622, 631, 632, GA1, B357). About 34 maps.
- Out: 尸魔洞 D2051–D2053, 骨魔洞 D2061–D2067 (skeleton art missing); GeeM2-only maps (dygw, hsdk*, ygfx*, fox*).
- Not Delphi-visible change: shipped regions also get the Korean frames where Shanda had none (e.g. spider and 蝎子
  hurt / die frames). Colours come from an 8-bit palette there; check screenshots.

## Steps

- [x] 1. Branch. `assets:fetch` downloads the Korean RAR (resumable loop), lists it, extracts `Data/<lib>.wil/.WIX`
      for the libraries above into `packages/assets/source/korea/` (git-ignored; never run anything from it).
- [x] 2. `wil.ts`: read `.wix` / `.wil` into the existing `Library` interface (RGBA, index 0 transparent). Unit
      tests; prove the decode matches the Shanda RGBA of shared frames (row padding, palette order).
- [x] 3. Merged library: Shanda frame, else the Korean frame, for an allow-list of verified libraries; Korean only
      for objects8–10 / mon21 / mon22. Unit tests. `assets:convert` and `assets:check` use it.
- [x] 4. Server: refuse a gate or script `mapmove` into a map the client does not ship (CLIENT_MAPS); test.
- [x] 5. Add the maps to `CLIENT_MAPS` and the libraries to `CLIENT_LIBRARIES`. Leave the mon15 skeleton /
      恶灵 kinds unspawned (same way as 神石毒魔蛛 in M9). Check minimaps (MiniMap.txt, mmap frames) and tiles.
- [x] 6. `assets:scan-map`, `data:check`, `scripts:check` (NPC scripts on the new maps), monster frame tables and
      sounds for 牛魔 / 魔龙 kinds; fix what fails.
- [x] 7. e2e `e2e/m10.spec.ts`: 海边老人 → 苍月岛, 远古比奇传送石 → 魔龙城, gate hops in 牛魔寺庙 and 魔龙城;
      screenshots in `/tmp/mir2-m10-shots/` (new art and one merged shipped monster).
- [x] 8. Full gate; `docs/notes/m10-check.md`; README region list. Commit per step; ask before updating master.
- Result: 277 maps; 766 unit tests, 35 e2e tests pass. `docs/notes/m10-check.md`.

## Bots: step around, random cached path, lanes (jam fix)

- `walkTo` steps to a free side cell when only bots block the next path cell (not in a pile, not head-on, not onto the last path cell or a gate cell); `PathCache.join` picks a random stored path (`random` argument, brain passes `this.pick`); cached paths are shifted to a per-bot lane -2..+2 (`lanes.ts`: `laneOf`, `shiftLane`). Bench: `travelCellsPerSec`, `blockedSteps`, `sideSteps` added.
- Bench `--bots 5000 --workers 4 --secs 120` (fresh DB copy each run):

| | meanTickMs | travel cells/s | blocked steps | side steps |
|---|---|---|---|---|
| before | 7.35 | 2.301 | 549 489 | 0 |
| after | 7.37 / 6.85 | 2.213 / 2.210 | 303 680 / 309 226 | 83 550 / 86 884 |

- Blocked steps -44%, tick time unchanged, but the mean travel speed did not rise (-4%, same in both after runs). The mean covers all travel bots; most are not in a jam, and side steps and lane detours add cells.
- Tuning (2026-12-01): a side step must touch the cell after the blocked one (the no-progress "touch" fallback is gone),
  and it comes only after one blocked think (`jamTuning.sideDelay` 1). Bench switches `--jam side,random,lanes`
  (`none` = all off) and `--side-delay N`. Same bench, fresh DB copy each, one change at a time:

| jam | meanTickMs | travel cells/s | blocked steps | side steps |
|---|---|---|---|---|
| none (2 runs) | 6.68 / 7.20 | 2.422 / 2.440 | 518 423 / 509 158 | 0 |
| side | 6.90 | 2.451 | 475 697 | 18 962 |
| random | 6.52 | 2.445 | 495 903 | 0 |
| lanes | 6.78 | 2.438 | 494 056 | 0 |
| side, random | 7.06 | 2.451 | 491 182 | 19 714 |
| all (kept) | 7.21 | 2.460 | 493 036 | 19 646 |
| all, side delay 0 | 7.60 | 2.423 | 461 947 | 34 486 |

- The speed loss is gone: all three together are +1.2% travel speed over the baseline mean, the best run; each change
  alone is +0.3..+0.8%. The two baselines differ by 0.7%, so the gains are small and near the noise. Side steps at the
  first block (delay 0) cost the gain again. Tick time is the same within noise. (The baseline is 2.43, not 2.30 as above:
  the live DB moved, e.g. the H007 statue fix.)

## Bots: 地牢逃脱卷 stock (幻境 one-route jam)

- Cause (probe on a live DB copy, 2026-12-01): on 幻境 H001, 75% of the bots were travellers on the one route
  arrival (73,67) <-> exit (10,9). 237 of 343 were going up (leaving 幻境) and 228 of them had no 地牢逃脱卷: each far
  respot reads one, and only a potion trip bought them again (`needTown` never looked at scrolls). Live DB: 30% of
  all bots and 12 of 2018 on H007 had one.
- Fix (brain.ts): `WANT_SCROLLS` 2 -> 4; a bot with no scroll that passes within 30 cells of a town safe point stops
  to shop; a bot with no scroll buys one from a vendor on its map (幻境小贩 H003, H007) when walking out is 2+ maps
  longer (respot and town trip).
- Probe H001, 240 s: mean bots on the floor 117 -> 72, travellers 282 -> 186, bots walking up from H002 65 -> 9.
- Bench 5000 bots, `--warm 600 --secs 120`, scroll changes off / on: tick 10.09 / 10.08 ms, worst 67 / 36 ms, travel
  2.337 / 2.552 cells/s (+9%), blocked steps 324k / 292k, shop mode 51 / 258 (the bots without scrolls catch up).

## Bots: gate pockets (walking vs farming probe)

- Probe (`/tmp/hj1/trips.mts`, 5000 bots, 600 s warm-up, 300 s): 35% of all spot changes were "walkTo fail ->
  dropSpot", nearly all from town maps (3, 0, 4). The bots stood in pockets closed by gate cells (盟重 273,755 and
  513,779: gate clusters to map 2; 4 218,189: gates to B341; 0 323,657): an escape scroll or a revive puts a bot on a
  random cell. Paths never cross gate cells, so it marked every gate bad, dropped its spot and picked again, for ever.
- Fix (brain.ts `leaveGatePocket`): where walkTo would fail, a bot in a pocket (<= 400 cells, closed by gates) steps
  onto the nearest gate of the pocket, like a player, and clears its bad gates. Test `gatePocket.test.ts` (fails
  without the fix).
- Probe before / after: spot changes in 300 s 10 831 / 3 554; drops for an unreachable spot 3 846 / 21; trips that
  arrive 50% / 74%; walking bots with 8+ maps to go 15% / 4%. Bot time hunt / travel 55% / 39% -> 54% / 40%: the
  walking that is left comes from short stays (farm p50 90 s): "floor crowded" respot (90 s) and the 5 min timer.
- 幻境 1-5: monsters Lv 18-35, 236-428 exp per kill; H007-H010 Lv 30-64, 1100-1900 exp. 6348 of 7000 bots are
  Lv 40-49, so few pick H001-H005 (they walk through to H006+; the walk cost of 幻境 floors is capped at 4 maps).

## Bots: canFight without the HP-loss limit; 'spread' spot rule

- `canFight` checks only the level gap (user decision 2026-12-01). Removed: the HP-loss limit (FIT_HP_SHARE,
  FIT_SHARE per focus, HIGH_FIT_SHARE), the HP-loss estimate in `fight()`, `Fighter.fitShare` and `ranged`.
- `zones.ts` `spotRule.mode` 'spread' (default; 'exp' = the old rule): `pickSpotSpread` picks at random weighted by
  free room (`spotRoom` = monsters / 4, x3 on boss floors, x1.5 on endgame floors, minus hunters, at least 0.25)
  x sqrt(exp rate / best) x 0.7 per map hop (0.85 to boss and endgame floors, no cap) x bonus (endgame x1.85,
  赤月 x2.2, boss x1.5, maze x0.35, liking). Monsters at most 25 levels below the bot qualify. brain.ts: repick every
  15 min on an uncrowded floor (crowded = hunters above the floor's room: 90 s), or when the monster is 25+ levels
  below; a bot with an escape scroll counts hops as the fewer of walking and home + 1. Test `spread.test.ts`.
- Probe (`/tmp/hj1/spread.mts`, 5000 bots, 600 s warm-up): 166 huntable maps.

| run | hunt / travel | maps with >= 1 hunter | hunters/room CV | top 10 maps | level-ups |
|---|---|---|---|---|---|
| exp, 300 s | 55.8% / 39.0% | 100 | 1.76 | 46% | 93 |
| spread, 300 s (+ scroll hops) | 63.2% / 31.6% | 102 | 1.31 | 36% | 90 |
| spread, 1200 s | 74.3% / 20.0% | 112 | 1.20 | 33% | 372 |
| spread + deep hop 0.85, 1200 s | 67.3% / 27.2% | 109 | 1.17 | 36% | 334 |

- Deep hop 0.85: H010 18.5 -> 40.9 hunters, D5073 0 -> 9.7, D5074 0 -> 2.8, D2013 65 -> 33; D2079 stays 0 (131 picks):
  the walk there is 9 maps, D2073 alone is 878 steps from its arrival to the D2075 gate, about the 25 min
  TRAVEL_RESPOT_MS. 祖玛教主之家 D515 has no hunt spots (only the boss), so no rule sends bots there.
- bots:bench 5000 bots, 120 s: 6.66 ms per tick.

## Bots keep their state over a server restart

- Cause: `npm run launch` (and `npm start`) ran the `tsx` CLI, whose signal relay ended the server on Ctrl-C before
  the shutdown save of the bots (test on a DB copy, 8000 bots: 1941 of 8000 bot states kept; node or tsx alone: 8000).
  `bot_state` was only written at a bot's logout, and a revive deletes it, so after such a stop most bots had no
  state (live DB: 5977 of 8000 rows missing) and picked a new spot from scratch: the deep floors (H010) emptied.
- Fix: packages/server scripts `start`/`launch` = `node --import tsx ...` (npm run launch + Ctrl-C: 7999 of 8000,
  1 dead); main.ts closes once for repeated signals; the periodic character save also writes the bot state
  (`BotManager.saveState`, test `botState.test.ts`): after a SIGKILL 9 min in, 7792 of 8000 states were saved.
- Also fixed: `backupDatabase` deleted its own new copy at once (old `mir2-preview-*` files sorted after it and
  counted against `keep`); it now prunes only `<base>-YYYYMMDD-HHMMSS[-n].sqlite` (test in backup.test.ts).

## Plan: much more varied bot chat (2026-12-02, done)

Baseline (`/tmp/hj1/chat.mts`, live DB copy, 7000 bots, 300 s): 27 794 lines (93/s), only 312 distinct; top 10 lines
= 67%, top 30 = 90%. Guild chat is 57% of all lines from 5 fixed lines, with no rate limit (guildMgr.chat skips the
chat tokens). Today: 97 lines in 29 kinds (brain.ts LINES), 21 with a variable; no replies to anyone.

Goals (same probe): top 10 lines < 5% of lines; >= 5 000 distinct lines per 5 min; a bot never repeats one of its
last 20 lines; a player in one place sees no exact repeat in 10 min; total chat rate <= today's (guild chat lower).

- [ ] 1. Chat module + metrics. Move LINES and `line()` out of brain.ts into `bots/chat/` (data file per kind,
      engine, persona); keep behavior. Add the probe as `npm run bots:chat-probe` (distinct, top-N share, repeats per
      bot, repeats per viewer). Rate-limit guild chat with the same tokens; cut its share to <= 20%.
- [ ] 2. Grammar engine. Templates with slots, choices `{a|b|c}`, optional parts `[...]`, and shared phrase sets
      (openers, fillers, endings, particles 啊/呀/哈/嘛/~/！！/。。。, slang 666/gg/求组/收/出/顶). Expand at say time with
      the bot's rng; check length (SAY_MAX_BYTES) and no unfilled slot. Target: ~600 base templates -> 100k+ forms.
- [ ] 3. Persona style per bot (from the name hash, like personalityOf): verbosity, punctuation and emoji/颜文字
      habits, slang level, a few catchphrases, rare typos (的/得, 在/再), traditional-vs-simplified quirks off.
      Newbie (< Lv 30) vs veteran voice. Quiet bots stay quiet.
- [ ] 4. Real game facts in lines: map title, monster names it killed, the item it just picked up or bought, gold,
      HP/potions left, boss in view, its guild, the castle owner, siege state, nearby player/bot names, server time
      of day (早上好 / 熬夜). Lines only claim what is true.
- [ ] 5. More events: boss kill, rare drop (by item value), near death, out of potions, bag full, first visit to a
      map, level milestones (every 10), skill level-up, gear upgrade, repair, red name seen, PK nearby, monster
      siege waves, revive after a siege death.
- [ ] 6. Conversations. Bots answer nearby lines: questions from a pool with real answers (谁知道祖玛怎么走 -> the
      route from the gate graph; 有人组队吗 -> +1/来了; 卖药吗 -> price), short reactions (哈哈 / 666 / 恭喜) to level-ups,
      drops and deaths of others, at most 1-2 replies per line, with a delay of 1-4 s. Human players: keyword
      replies (where, price, help, hello) to whispers and nearby says, rate-limited per player.
- [ ] 7. Channels and pacing: say (near), shout `!` for trade/recruit lines (rare), guild for guild topics, whisper
      replies. Anti-repeat: per bot ring of the last 20 lines; per map, the last 50 lines are not said again for
      10 min (re-roll).
- [ ] 8. Content: write the templates (Chinese, Mir2 player style), ~20-40 per kind. Option: draft them once with an
      LLM offline and review them by hand; no LLM at run time (7000 bots).
- [x] 9. Tests: engine (seeded output, no unfilled slot, length), persona stability, anti-repeat, Q&A answers match
      game data; probe before/after; bots:bench tick time unchanged.

Order: 1 -> 2 -> 3 -> 8 (enough content to show the change) -> 4 -> 5 -> 7 -> 6. Each step: probe numbers here.

Result (built 2026-12-02; `npm run bots:chat-probe -- --db <copy> --bots 7000 --warm 300 --secs 300`):

| | before | after |
|---|---|---|
| lines/s | 93 | 40 (the chat tokens; guild chat now counts) |
| distinct lines in 5 min | 312 | 10 829 |
| top 10 / top 30 share | 67% / 90% | 1.0% / 2.3% |
| a bot repeats a line / a map hears a line again in 10 min | - | 0 / 0 |
| guild share | 57% | 5.7% |
| bots:bench 5000 bots mean tick | 6.66 ms | 6.70 ms |

- Files: `bots/chat/engine.ts` (templates: `{a|b}`, `[opt]`, `@set`, `$var`), `lines.ts` (~55 kinds, phrase sets),
  `style.ts` (voice per bot name), `talker.ts` (own last 20 lines, per place 2000 lines for 10 min), `replies.ts`
  (answers by kind / keywords), `bench/chatProbe.ts`. World: `chatListeners` (say/shout/whisper) and `killListeners`.
  BotManager: one gated `chat()` for say/shout/guild/whisper, a reply queue (1-4 s), routes as map titles from the
  gate graph, whisper replies to humans (one per 4 s each), its own chat rng (chat never changes the game's rng).
- Events: level (x10 milestones), loot / rare drop (price >= 20 000), gear put on, boss kill (BOSS_NAMES), kill,
  close call (HP < 15% then > 60%), out of potions, bag full, flee, first visit of a map, skill level-up, repair,
  red name near, siege waves and boss, revive after a siege death.
- Tests: `chat/chat.test.ts` (engine, every template within the say limit, style, memory, replies),
  `chat/conversation.test.ts` (party answer, route answer 比奇省→鸡窝, whisper back).
- Open: guilds.test.ts "SabukDoor is closed" fails also with all bot chat off (the other session's siege work).

## Bots looped between two gates (D602 <-> D611, 祖玛阁) — 2026-12-02

- [x] Live: 8000 bots, 4009 travel. 402 bots on D611 33,40, 202 on D602 177,34, 140 on D5061 8,16, 74 on D505 122,11; the floors behind (D612-D618, D5062-D5069) held 1-18 bots each.
- [x] Cause: GateGraph routed by map only. The D611 arrival from D602 (33,40) is a 272-cell area whose only gates go back to D602 and D603, so the exit to D612 (59,70) is out of reach. The far search failed, leaveGatePocket walked the bot back to D602, and D602 routed it into D611 again. 祖玛阁 (D5061-D5069) is a maze of such rooms.
- [x] Fix: regions.ts labels the walk areas of a map from its gate cells (lazily; 18 of 307 maps have more than one area; 0.8 s for all maps). GateGraph routes by (map, area); walkTo also routes through gates when the goal is on the same map in another area. Test regions.test.ts (synthetic and real D602 -> D612).
- [x] Probe on a copy of the live DB (8000 bots, 330 s): stacks of 15+ bots 272/211/82/30 -> none (except R001 100,99 x29, unchanged); far searches per 30 s ~12 000 -> ~1 000, pool full 500-2 300 -> 0, failed plans ~11 500 -> ~1 500; hunt at 330 s 5106 -> 5268.

## More gear drops, less gold — 2026-12-03

- [x] User decision: the same drop tables for players and bots; fast gearing (x4); top weapons stay rarer (x2.5); gold x10 -> x3.
- [x] data/dropBoost.ts: GEAR_DROP { high: 4, top: 2.5 }. Weapon, armour, helmet and jewellery lines of monsters above level 40 and of every boss (BOSS_NAMES, any level) x4; weapons with a level need of 40+ (屠龙, 龙纹剑, 嗜魂法杖, 独孤九剑, 太极慧剑, 映邪天神) x2.5. A low or mid boss keeps its band boost for its other lines. GOLD_X 10 -> 3.
- [x] Bots: they already wear an upgrade right after pickup (job-aware power, both ring and bracelet slots), keep upgrades and sell the rest in town. New: with a nearly full bag the last slot still takes an upgrade (brain.ts canLoot).
- [x] Bench switch `--gear-drop 4,2.5` (high, top).
- [x] Tests: dropBoost.test.ts (gear x4, top x2.5, boss of any level, gold x3). Not measured, server not restarted (user request).

## Open maps never let bots go (苍月岛, 盟重, 丛林迷宫 full; 幻境 3/5/6/8, deep 封魔 empty) — 2026-12-03

- [x] Live: 苍月岛 948 bots (925 with a spot on 苍月岛), 盟重 665, 丛林迷宫 591; 幻境3 8, 幻境5 6, 幻境6 1, 幻境8 5, D2011-D2013 0-4.
- [x] Cause: isFloorCrowded returned false for every map with a number name (open maps). A bot that had reached a spot there repicked only on that map (respotTaste stayOnFloor), so open maps took bots in and never let them out. 苍月岛 room 38 held 925; 盟重 room (for Lv 47) 1 held 331. Also the room counted all spots, even monsters too weak for the bot (盟重's weak monsters gave it room).
- [x] Fix: open maps are crowded like floors; the room and load count only the spots the bot may hunt (monster level >= bot level - SPREAD_LOW_GAP); a floor with no such spot is crowded. Test openCrowd.test.ts.
- [x] Probe on a copy of the live DB (8000 bots): after 25 min 苍月岛 992 -> 195, 丛林迷宫 592 -> 235 (room 249), hunting 5264 -> 6165 (crowd fix only). Picks in 15 min with both changes: H005 46, H006 43, H008 42, D2008 44, D2009 44, D2011 12, D2013 23 (live before: 0-4 bots had picked each).
- [ ] D515 祖玛教主之家 and D5071 have no spot: D515 spawns only 祖玛教主 (1, every 180 min), boss spawns are not hunt spots (huntSpots skips BOSS_NAMES), D5071 spawns nothing.

## 幻境6 gate loop, 幻境7 outer rings empty, 幻境8 deaths — 2026-12-03

- [x] 幻境6: live, 10-24 bots at a time stood on H007 96,101 with an H006 spot; they went H006 -> H007 -> H006 every 4-6 s. Cause: loot walked onto an item on the H006 tunnel gate (83,25) with near 0 (a gate goal is allowed), and each step there was a map move; the item stayed. Probe (8000 bots, 15 min): 18 bots looped, 6288 crossings. Fix: loot skips items on gate cells (all maps). After: 0 loops, 36 crossings in 10 min. Test lootGate.test.ts.
- [x] 幻境7: H007 (D505) is a diamond of rings 10-15 cells apart; about 230 of its 280 monsters are in the two outer rings, but 0-3 of 40 bots went there. Cause: a bot counted as arrived in its sector at 16 cells (Chebyshev) from its goal, so the ring next to the goal was "arrived"; monsters behind the wall were unreachable. Fix (user decision, all dungeon floors): SECTOR_ARRIVE 16 -> 4 (the walk to the goal stops at 2). Probe: 40 bots on H007, outer rings 0-3 -> 12-15 bots. Test sectorArrive.test.ts (fails at 16: stops 15 cells away).
- [x] Overnight: few bots on 幻境6/7 and on all floors (live 10:05, 10 h after the restart): 6 448 of 8 000 bots in travel, 791 hunt. Bots hunted 90 s on a spot, then travelled 5-10 min. Cause: doShop set `spot = null` without setSpot, so each town trip left +1 load on the old spot; after hours every floor was crowded (isFloorCrowded) and the respot came after CROWDED_RESPOT_MS. Fix: `setSpot(null)`. Test spotLoad.test.ts (fails without the fix). Probe on a copy of the live DB, 8 000 bots, 14 min: load sum = bots with a spot (leak 0), travel 4 720 -> 1 761, hunt 2 805 -> 5 770. Side note: 2 bots loop on the 比奇 0 320,654 gate to dygw (map not shipped, refused).
- [x] 幻境5-7 thin after the spot-load fix (left as is, user decision 2026-12-03). Probe, live DB copy, 30 min: 幻境9 keeps its bots (307 hunting, 16 exits), 幻境5-8 lose most arrivals to town trips and deaths (幻境7: 7 arrive, 26 exit; 幻境5 average stay 42 s). After a town trip doShop drops the spot and the bot picks from town, where 0.7^hops makes the far floors rare. 幻境9 is the only 幻境 floor with monsters above level 50, so brave picks (20% at level 40+) can land there. Option not taken: keep the spot after a town trip.
- [ ] 幻境8 H008 and 封魔殿 D2013 (left alone, user decision): 30 of 40 level-50 bots died there in 4 min (封魔卫士/雕像 level 50, 1440-1620 HP, DC 33). The pick allows them at level 40+ (level gap only).

## Panel: EXP, bot density, monster density and level per floor; split 牛魔 — 2026-12-05

Done (plan confirmed by the user):
- [x] Server, EXP from monsters: in death.ts die(), add the kill EXP that players get (after the group split and KILL_MON_EXP_MULTIPLE) to a per-map counter, by the map where the monster dies. Two sums: all players and bots only. Script/quest EXP does not count.
- [x] Server, EXP rate: BotManager keeps a sample of the per-map counters every 60 s for the last 10 min; EXP per hour = (now - 10 min ago) x 6. Also the world total for the 概览 tab.
- [x] Server, reachable cells per floor: flood fill (8 directions, static walk flags) from the map's gate cells and arrival cells (as regions.ts labelAreas); cached per map. No gate or arrival point: all walkable cells.
- [x] Server, monsters per floor: live monsters (no pets, no dead) per map: count, mean level and max level. Computed when /api/bots is read (every 2 s), one pass over the world's monsters.
- [x] Server, /api/bots maps rows: new fields expHr, cells, botDensity (bots per 1 000 reachable cells), mons, monDensity (monsters per 1 000 cells), monLevel (mean), monLevelMax. Maps with monsters but no bots are listed too (count 0), so empty floors show.
- [x] Panel 地图 tab: new columns 经验/时, 格, 人密, 怪, 怪密, 怪级; the group summary line gets the group EXP per hour. 概览 tab: world EXP per hour.
- [x] Panel groups: 牛魔 is now only D207x 牛魔寺庙; new 尸魔 (D205x 尸魔洞) and 骨魔 (D206x 骨魔洞).
- [x] Tests: EXP counter (a kill on a map adds the gained EXP to that map), reachable cells on a synthetic map, mapGroupOf for D2051/D2061/D2071, the panel columns.
- [x] Added on request: light window, dragged by its head bar; kills per floor in the last 5 min (5分杀, from the same 60 s samples).
- [x] Added on request: 稀有 tab, rare items world-wide by name (dropBoost.rareKind, user choice: top weapons, other weapons 2万+, level 40+ armor and jewelry, jewelry and helmets 2万+): online players' worn slots, bags, storage, and the ground; counted every 30 s. Offline characters are not counted.
- [x] Check: typecheck clean; tests 1 054 of 1 055 (the known guilds.test SabukDoor failure, other session). Browser tools are blocked here, so the panel was not seen in a browser; /api/bots checked on a test server (DB copy, 2 000 bots, 7 min): expHr 1.39亿/h, kills5m 12 530, 186 map rows (79 without bots), 62 rare names / 1 811 items (龙纹剑 34, 屠龙 3). 尸魔洞一层 and 骨魔洞一层 show 0 live monsters with 250-300 kills in 5 min: the bots kill each regen batch at once (real, not a bug).

## 4 heroes per account, 2 pages on the select screen — 2026-12-05

- [x] MAX_CHARACTERS_PER_ACCOUNT 2 -> 4 (shared/game/rules.ts, user decision); CHARACTERS_PER_PAGE 2. Server test: the 5th is refused (code 3).
- [x] Select screen: character i on page i / 2, pedestal i % 2. ◀ ▶ text buttons and "1 / 2" above the start button (introLayout SELECT_PAGES, IntroUi.textButton); shown only with 2 pages, hidden while the create dialog is open. A page turn selects its first character (unfreeze with the light effect). Creating the 3rd character turns to page 2; a cancel turns back to the selected character's page. Message: "You can make four characters only."
- [x] e2e/m7.spec.ts updated (4 characters, pages, 5th refused, delete back to 2).
- [ ] Not seen in a browser and the e2e not run (browser tools are blocked in this session). Check the ◀ ▶ place on the background art (346-454, 424-448) and run `npx playwright test e2e/m7.spec.ts`.

## Bots buy levels with gold (2026-12-05)
- [x] Price: `GOLD_PER_LEVEL_EXP` = 3 gold per exp of the level (user decision). Live data: a level-50 bot netted ~15k gold and ~21k exp per hour, held ~2.2M gold. Lv45 ~180k, Lv50 525k, Lv55 ~1.1M, Lv60 ~2M (with MIR2_EXP_DIVISOR 2000).
- [x] `death.ts` `goldLevelPrice` / `buyLevel`: pays gold (SM_GOLDCHANGED), then `gainExp` of one level, so exp already earned on the level stays.
- [x] `brain.ts` `buyGoldLevel`: at the end of each town visit, at most one level; keeps `goldReserve` and `guildSavings`.
- [x] Panel overview: 金币升级 count and gold paid (`stats().goldLevels`).
- [x] Tests: `bots/goldLevel.test.ts`; `guilds.test` founding check now subtracts the gold paid for levels.
- [ ] Live: restart needed. Watch the level spread and the 幻境 floors after the savings turn into levels.

## Market 寄售 (built 2026-12-06)
User decisions: no new NPC (every warehouse keeper has it), no fee, the seller's gold goes straight into the database when
offline, bots list only gear they do not use, guide prices = column 建议市场价 of `tasks/market-prices.csv` (屠龙 = 10M),
UI from the game's own art.
- [x] `shared/game/marketPrices.ts` (351 guide prices, groups, limits), `shared/protocol/market.ts` (list body), idents
      CM_MARKET_* 9001-9004 and SM_MARKET_* 9101-9103.
- [x] DB `market_listings`; `addGoldOffline` (refused past HUMAN_MAX_GOLD, so no gold is cut off), `characterGold`.
- [x] `game/market.ts`: list / buy / take back / set price. Each move is one transaction: listing row + both players' rows
      (online: memory then save; offline seller: gold UPDATE). On a write error memory is undone. Buy refuses a changed
      price, the own listing, too little gold, a full bag, or a seller whose gold would pass 200M.
- [x] `scriptFixes.ts addMarketLinks`: 13 warehouse keepers get `<寄售/@market>物品` and the [@market] menu; `@mk_*`
      labels are built in (merchant.ts -> world.ts marketSelect). Session dispatch for the 4 CM messages.
- [x] Client: MenuDlg modes `market` / `mine` (Prguse 385 art: item, price in 万, seller; server pages; buy / take back;
      selected item hint under the window); SellDlg mode `market` (guide price label); `ui/priceBox.ts` (Prguse 360
      message box, OK 361 / Cancel 365, `.mir-edit` input, accepts 100万).
- [x] Bots: `planSales` lists gear it would sell to a shop (not an upgrade) with guide ≥ 100k at guide x 0.8-1.2, max 5;
      at the end of a town visit `buyFromMarket` buys the best upgrade above its reserve, and saves (no gold level)
      for one up to 2 x its gold; `repriceMarket` lowers an unsold bot listing 10% after 6 h (≥ 2 x shop price).
      Bots trade without walking to a keeper.
- [x] Panel tab 市场 (listings per group, bot listings, sales and gold in the last hour, last 20 sales).
- [x] Tests: game/market.test.ts (6), bots/marketBots.test.ts (4), client ui/market.test.ts (5); full suite 1083/1084
      (known SabukDoor guild test). Bench 5000 bots on a DB copy: 12.8 ms per tick, bots 7.9 ms; 610 listings in 2 min.
- [x] Wizard 屠夫 set to 199 000 000 gold in the live DB (no human online at the time).
- [x] Live restart 2026-12-07 (clean SIGTERM save, startup backup); bots listed 86 items and made 18 sales in 2 min.
- [x] 2026-12-07 changes (user): lists dearest first; guide prices halved (屠龙 5M, sheet column too); bots list only
      high grade (`botMarketGrade`: need ≥ 29 and guide ≥ 500k, or the 天龙 set / 麻痹·护身·复活); each minute bots take
      back older low/mid listings and bring prices above 1.25 x guide down to it. Suite 1085/1086.
- [ ] Not seen in a browser (browser tools blocked); e2e not written. The 2026-12-07 changes need a restart.

## Wizard 魔法恢复 boost (2026-12-07, user choices)
- [x] MP back from spell damage 25/33/50/67 % (levels 0-3; was 1/7, 1/6, 1/5, 1/4), new HP back 5/7/9/12 %
      (`MANA_RECOVER_PCT`, `HP_RECOVER_PCT` in shared/game/magic.ts; status.ts manaRecover heals both).
- [x] Every human wizard gets 魔法恢复 on login (`HUMAN_JOB_MAGICS`); bots do not. Tests updated; suite 1085/1086.
- [ ] Live restart needed.

## PK name colours for player heroes (2026-12-09, user)
- [x] wyy's PK points set to 0 in the live DB (was 256, red; no human online).
- [x] Humans: a murder sets at most 200 PK points (red) and restarts the timer; every 3 min (`HUMAN_PK_STEP_MS`) the
      name steps down one colour (red -> yellow -> normal). Bots keep the Delphi decay (1 point per 2 min).
- [ ] Live restart needed.

## Heap out-of-memory after 4.5 h (2026-12-11 crash, fixed 2026-12-11)
Crash: "JavaScript heap out of memory" at 3.7 GB (node default limit ~4.1 GB), after 16 257 s, 8 000 bots.
- [x] Probe: `bots/bench/leakProbe.ts` (8 000 bots on a DB copy, GC every minute, prints heap and collection sizes).
      Before the fix: `PathCache` goals 7 -> 41 956 and cells 1 117 -> 3.8 M in 12 min (4 000 goals and 300 000 cells
      per minute, no plateau), heap +22 MB/min (about 1.3 GB/h).
- [x] Cause: `PathCache` (bots/path.ts) had no size limit. Goals are `map:x:y:near` of every long walk, and many goals are
      a monster or a dropped item on a different cell each time, so the key space never ends.
- [x] Fix 1: `PathCache` keeps the paths seeded at the start (`add(..., keep = true)` from sectors.ts: gates, sector hubs,
      town highways) for ever, and the paths found while playing least recently used last, at most
      `PATH_CACHE_MAX_GOALS` 12 000 goals and `PATH_CACHE_MAX_CELLS` 1 500 000 cells (about 60 MB).
- [x] Fix 2: brain.ts `sectorVisited` drops visits older than `SECTOR_COOLDOWN_MS` (they score like no visit), and
      `badSpots` drops entries that ran out (each held every sector / spot a bot ever used).
- [x] After: heap flat at 494-534 MB from minute 4 to minute 30 (rss flat), path goals fixed at 12 000.
- [x] Tests: path.test.ts (limits, least recently used, cell count, kept paths). Suite 1090/1091 (known SabukDoor test).
- [ ] The live server is not running (it died in the crash): start it.

## Stronger wizard spells and luck for 屠夫 (2026-12-11, user choices; human casters only, bots keep Delphi values)
- [x] 火墙: 7x7 (49 cells, none on blocked cells), 7 times as long (`HUMAN_FIRE_WALL_RADIUS` 3, `HUMAN_FIRE_WALL_TIME_MULT` 7).
- [x] 地狱雷光: radius 5 (11x11); non-undead monsters take the full power (was 1/10); players still take 1/10.
- [x] 冰咆哮: radius 3 (7x7). No special effect in this build (pure area damage; the ice look is client animation 31).
- [x] 屠夫: luck +9 (`HERO_LUCK`, `Player.luckBonus`): every damage roll is the maximum.
- [x] Tests: events.test, spells/wizard.test, heroLuck.test; suite 1095/1096 (known SabukDoor test).
- [ ] Live restart needed.

## Bigger spell visuals and the 刷怪 tab (2026-12-11, user)
- [x] SM_MAGICFIRE body: optional radius byte (`encodeMagicFire(id, radius)`, `decodeMagicFireEx`); the server sets it for a
      player wizard's Thunder Storm (5) and Ice Storm (3). Client: `areaScale(r)` = max(1, (2r+1)/5); the Thunder Storm cast
      overlay (effect 22) and the Ice Storm explosion (effect 31) are drawn that much larger around their cell. 火墙
      needs no change: it draws one fire per cell (49 now).
- [x] Bot window tab 刷怪: GET /api/bots?by=<hero> adds `hero` (map, title, dungeon, alive / wanted); POST
      /api/dungeon/refresh {by} fills every mongen line of the hero's map at once (`Spawner.refillMap`; live monsters stay);
      only on a dungeon floor (not `isOpenMap`). Logic in net/floorRefresh.ts.
- [x] Tests: magicBodies, magic (areaScale), wizard (radius sent), humanActor (overlay scale), magicEff (boom scale),
      spawner (refillMap), floorRefresh, server.floorRefresh, botPanel (heroFloorText). Suite 1105/1106 (known SabukDoor).
- [ ] Live restart needed (the client is rebuilt on start).

## Monster dots on the minimap (2026-12-12, user)

- [x] Server: `GET /api/bots/dots` also gives `monsters` (mapDots.ts). Wild and alive only: no guards, castle door/walls, summons or pets.
- [x] Client: red dots on the small map and the Tab map. Inside the view range (12) the live actors draw them.
- [x] Checks: tsc clean; 1108 of 1109 tests (the known SabukDoor guild test fails); map 0: 2900 monsters, 28 KB, about 1 ms.
- [ ] Not seen on screen (browser tools are blocked by policy).
- [x] Restart the live server (2026-12-12). Live reply checked: map 0 2852 monsters, map 3 1714.
- [ ] Reload the page and look at both maps.

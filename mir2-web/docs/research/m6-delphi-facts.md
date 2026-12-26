# Mir2 M6 research (guilds, trade, PK, remaining monster AI, castle siege, late-game systems)

Scope: M6 = "Guilds, trade, remaining monster AI, castle siege".
Source root: `/Users/yinyi/tmp/mir2-delphi-src/MIR2-origin-delphi/GameOfMir/`. Server `M2Server/` (GBK), client `MirClient/` (GBK). Line numbers = original file lines (same as the UTF-8 scratch copies in `/tmp/m6r/s/*.pas` (server) and `/tmp/m6r/c/*.pas` (client), `/tmp/m6r/Grobal2.pas`). `INFERRED` = not read directly.
Format follows `m1`..`m5-delphi-facts.md`. NOT repeated: framing, Feature packing, kill exp, drops, bag, shops, scripts (M5).
WARNING: this M2Server is a modified fork (comments "lzx2022", "Davy 2022"). Marriage, teacher/apprentice and some name display are cut out. Where the stock behaviour differs, both are noted.

**Headline findings (so far)**
1. Guild data is plain text: `GuildBase/GuildList.txt` (names) + `GuildBase/Guilds/<name>.txt` (notice / war / ally / members by rank) + `<name>.ini` (4 "points", unused). Easy to port as SQLite tables.
2. In this fork `TPlayObject.GetShowName` returns only the char name (`ObjBase.pas:25761-25770`), so NO guild/rank string is appended to `SM_USERNAME`. The stock format `name\guild[rank]` (`g_sHumanShowName = '%chrname\%guildname'`, `M2Share.pas:3208-3210`) is in a commented-out block (`ObjBase.pas:25890-25946`). The client already handles `a\b` (Q1.9).
3. Trade (deal) is small (6 CM + 11 SM). Its defaults differ from stock: items cannot be taken back once added (`boCanNotGetBackDeal = True`, `M2Share.pas:1827`), server accepts 12 items but the client grid is 5x2 = 10.
4. PK system: pk point / 100 = level; name colour red from level 2 (point >= 200), yellow at level 1; +100 per murder; -1 every 2 minutes; PK flag (grey/orange `$2F`) lasts 60 s after attacking an innocent.
5. Guild war = 3 hours, paid 30000 gold at the king NPC on map `0122`; guild members get blue/orange name colours; killing in a guild war is not murder.

---

## 1. Guilds

### 1.1 Data model (`Guild.pas`)
- `TGuild` fields (`Guild.pas:16-37`): `sGuildName`, `NoticeList` (strings), `GuildWarList` (name -> `TWarGuild{Guild, dwWarTick, dwWarTime}`), `GuildAllList` (name -> guild), `m_RankList` (list of `TGuildRank{nRankNo, sRankName, MemberList}`), `m_boEnableAuthAlly`, plus 5 counters (`BuildPoint, Aurae, Stability, Flourishing, ChiefItemCount`: stored in `<name>.ini` `[Guild]`, `Guild.pas:574-595`; only used by script variables; skip).
- Rank numbers: `1` = chief (`g_Config.sGuildChief = '行会掌门人'`, `M2Share.pas:2157`), `99` = default member rank (`'行会成员'`, created on first `AddMember`, `Guild.pas:842-871`). Any other rank no. 1..98 is made by the chief via rank edit. `IsGuildMaster` = in guild and `m_nGuildRankNo = 1` (`ObjBase.pas:23850-23855`).
- Limits: guild name <= 16 bytes (`nGuildNameLen`, `M2Share.pas:2030`), no char `< '0'` (so no space, `!"#$%&'()*+,-./`), none of `/ \ : * space " ' < | ? >` (`M2Share.pas:3581-3608`). Rank name <= `nGuildRankNameLen` 16 on load (`Guild.pas:~497`, `M2Share.pas:2028`), clipped to 30 on rank edit (`Guild.pas:945`). Member max 200 (`nGuildMemberMaxLimit`, `M2Share.pas:2029`) BUT `ClientGuildAddMember` checks only `m_RankList.Count < 400` (number of ranks, `ObjBase.pas:18102`). `IsFull` is defined but not used there (INFERRED; port: use 200 members).
- `TGuildManager` (`Guild.pas:98-110`): `AddGuild` (name valid and not existing, `Guild.pas:114-126`), `DELGUILD` (only when `m_RankList.Count <= 1`, backs up file, `:128-147`), `FindGuild` (exact, case-sensitive `=`, `:171-184`), `MemberOfGuild(charName)` (search all), `Run` (`:261-292`): every tick for each guild removes expired wars (`GetTickCount - dwWarTick > dwWarTime`), sends `'***<enemy> 行会战争结束...'` (`:1245-1248`), and saves a changed guild file after 30 s (`CheckSaveGuildFile` `:743-749`).

### 1.2 Files (`GuildBase/`) — `Guild.pas:448-555, 597-643`, paths `M2Share.pas:1600-1601`
- `GuildBase\GuildList.txt`: one guild name per line.
- `GuildBase\Guilds\<name>.txt` (written when `nServerIndex = 0`). Section header lines (not starting `+`): `公告`, `敌对行会`, `联盟行会`, `行会成员` (the 4 strings are config: `M2Share.pas:2152-2156`; `GuildWar` = `'敌对行会'`). `+text` = one data line in the current section. Layout:
```
公告
+<notice line>
 
敌对行会
+<guildName> <remaining ms>
 
联盟行会
+<guildName>
 
行会成员
#1 行会掌门人
+<chiefName>
#99 行会成员
+<name>
```
  Rank header `#<no> <rankname>`, then `+name[ name2 ...]` lines (members split by space/comma). Wars are saved with the REMAINING ms (`Guild.pas:611-615`). On load the parser reads only the name (`Guild.pas:~497-510`) and uses `dwWarTime = Str_ToInt(Trim(s20),0)` where `s20` is never assigned in the war branch, so a loaded war has `dwWarTime = 0` and ends at the next `Run` tick (INFERRED bug: wars do NOT survive a restart; the ally branch reads 2 tokens, the war branch only 1). Port: parse `name remainingMs` properly or drop the persistence. Ally lines: `+name` (2nd token ignored).
- Backup on delete: `BackupGuildFile` (`:807-840`).

### 1.3 Creating a guild
- NPC: `国王` (king) type 1 (`TGuildOfficial`), `Npcs.txt` line `国王 1 0122 29 32 0 8` (map `0122`, (29,32), appr 8; GeeM2 `/tmp/m5r/Npc_def/国王-0122.txt`). Script menu: `<创建行会./@@buildguildnow>`, `<申请行会战争./@guildwar>` -> `@@guildwar`, plus help pages.
- `@@buildguildnow`: the client opens an input box (`DMessageDlg` with edit) and sends `CM_MERCHANTDLGSELECT` with text `@@buildguildnow\r<guildname>` (INFERRED from `TGuildOfficial.UserSelect`: `sMsg := GetValidStr3(sData, sLabel, [#13])`, `ObjNpc.pas:11261-11300`). `ReQuestBuildGuild` (`ObjNpc.pas:11317-11363`):
  1. name empty -> -4; already in a guild -> -1; gold `< nBuildGuildPrice` (**1,000,000**, `M2Share.pas:1760`) -> -2; no bag item named `g_Config.sWomaHorn` (**沃玛号角**, `M2Share.pas:1632`) -> -3.
  2. `g_GuildManager.AddGuild(name, charName)` (name invalid / exists -> -4). OK: delete the horn, `DecGold(1000000)`, `m_MyGuild`, rank name, `RefShowName`.
  3. Reply: `RM_BUILDGUILD_OK` -> `SM_BUILDGUILD_OK`; fail -> `SM_BUILDGUILD_FAIL` with `Recog = -1/-2/-3/-4` (client texts: `ClMain.pas:5503-5514`: -1 '您已经加入其它行会。', -2 '缺少创建费用。', -3 '你没有准备好需要的全部物品。', else '创建行会失败！！！'). (`SM_BUILDGUILD_OK=762`, `FAIL=763`, `Grobal2.pas:377-378`.)
- Disband: chief deletes self via `CM_GUILDDELMEMBER` own name, only when he is the only member (`CancelGuld`, `Guild.pas:896-909`; `ObjBase.pas:18150-18170`) -> guild deleted, `'行会<name>已被取消！！！'`.
- `@@donate` (`DoNate`): only sends `RM_DONATE_OK`; no effect (`ObjNpc.pas:11384`). Skip.

### 1.4 Client -> server messages (`ObjBase.pas:4844-4886`; ids `Grobal2.pas:157-167`)
All are defaults of the 12-byte `TDefaultMessage`; string payloads are `EncodeString` after the 12 bytes.
| CM | id | payload | server handler / effect |
|---|---|---|---|
| `CM_OPENGUILDDLG` | 1035 | - | `ClientOpenGuildDlg` `ObjBase.pas:18012-18052` |
| `CM_GUILDHOME` | 1036 | - | same as above (`:18054`) |
| `CM_GUILDMEMBERLIST` | 1037 | - | `ClientGuildMemberList` `:18058-18074` |
| `CM_GUILDADDMEMBER` | 1038 | name | `ClientGuildAddMember` `:18076-18125` |
| `CM_GUILDDELMEMBER` | 1039 | name | `ClientGuildDelMember` `:18127-18177` |
| `CM_GUILDUPDATENOTICE` | 1040 | text, lines split by `#13` | `:18179-18193` (rank no. 1 only; replaces `NoticeList`, saves, re-sends dialog) |
| `CM_GUILDUPDATERANKINFO` | 1041 | text (rank edit) | `:18195-18215` |
| `CM_GUILDALLY` / `CM_GUILDBREAKALLY` | 1044/1045 | - / guild name | `:18217-18300`. NOT sent by this client: it sends chat `@联盟` / `@取消联盟 <name>` (`FState.pas:6663-6677`), which the server maps to the same handlers (`ObjBase.pas:7699-7708`, only for the chief) |
Chat commands: `@LetGuild` toggles `m_boAllowGuild` (consent to be invited; default False), `@EndGuild` leaves (non-chief only, `CmdEndGuild` `:12841-12863`), `@BanGuildChat` toggles `m_boBanGuildChat` (variable name is inverted: True = receives guild chat; default True), `@AuthAlly` toggles `m_boEnableAuthAlly` (`:7667-7676`, command name `AuthAlly`, `M2Share.pas:2733`). Command table `M2Share.pas:2730-2742`.

### 1.5 Server -> client messages (ids `Grobal2.pas:366-386`)
- `SM_OPENGUILDDLG` (753): `DefMsg(...,tag=1)` + `EncodeString(text)`. Text = lines joined by `#13`: `<guildName>`, `' '`, `'1'` if rank no. 1 else `'0'`, then `<Notice>`, notice lines, `<KillGuilds>`, war guild names, `<AllyGuilds>`, ally names (each section capped at ~5000 chars) (`ObjBase.pas:18018-18047`). `SM_OPENGUILDDLG_FAIL` (754) when no guild -> client text '您还没有加入行会！'.
- `SM_SENDGUILDMEMBERLIST` (756): `EncodeString` of `#<rankNo>/*<rankName>/<member>/<member>/...` repeated (`/`-separated; `*` prefix marks a rank name) (`:18058-18073`).
- `SM_CHANGEGUILDNAME` (750): `EncodeString('<guildName>/<rankName>')` or `''` when none (`:22841-22849`), sent at login, join/leave, rank change (`RefRankInfo` `:25005-25011`).
- `SM_GUILDMESSAGE` (104): guild chat line, see 1.8.
- Replies, `Recog`/`nC` code as the first int: `SM_GUILDADDMEMBER_OK/FAIL` (757/758): FAIL codes 1 no right, 2 target must face the chief (`GetPoseCreate`), 3 already member, 4 in other guild, 5 target has `@LetGuild` off (and the target sees '你拒绝加入行会。 [允许命令为 @LetGuild]'). `SM_GUILDDELMEMBER_OK/FAIL` (759/760): 1 no right, 2 not a member, 3 chief cannot kick himself (unless last member = disband), 4 delete failed. `SM_GUILDRANKUPDATE_FAIL` (761): see 1.6. `SM_GUILDMAKEALLY_OK/FAIL` (768/769) and `SM_GUILDBREAKALLY_OK/FAIL` (770/771): codes in 1.7. Client texts: `ClMain.pas:5453-5515`. After ADD/DEL OK the client re-requests the member list.
- Add member requirements (`ObjBase.pas:18076-18125`): sender is chief; target online, in the chief's front cell (chief faces target AND target faces chief: `PlayObject.GetPoseCreate = Self`), `m_boAllowGuild`, not already member, `PlayObject.m_MyGuild = nil`. Result: `AddMember` (rank 99), `SysMsg('你已加入行会: <name> 当前封号为: <rank>')` green.

### 1.6 Rank editing text (`Guild.pas:911-1174`)
- Client shows `Memo` with `GuildMembers` lines: `#<rankNo> <<rankName>>` then member names (one per line, from `ClientGetSendGuildMemberList` `ClMain.pas:6451-6488`), chief edits and sends lines joined by `#13` (max 5000 chars) (`FState.pas:6657-6715`).
- Parse: line starts `#` -> `<no>` up to space or `<`, name between `<` and `>` (<= 30 chars); other lines are member names split by space/comma, max 10 per line. Rank no. default 99 if not numeric.
- Validation (returns code, client shows the text, `ClMain.pas:5476-5485`):
  - nothing changed -> -1 (silent); first rank must be no. 1 else -2; its name empty -> -3; chief rank has >2 members -> -4 (INFERRED text 'only 2 chiefs'); chief(s) must be online else -5; every old member must still be present and every new name must be a known member (no add, no delete) else -6; rank numbers unique and 1..99 else -7. OK: replace list, refresh each online member (`RefRankInfo`, `RefShowName`), save.
  - Real members can only be moved between ranks, never added or removed here.

### 1.7 Alliance and guild war
- Ally (`ClientGuildAlly`, `ObjBase.pas:18217-18268`): both chiefs face each other, the FACED chief's guild has `m_boEnableAuthAlly` on (he toggled `@AuthAlly`; only that side is checked, `ObjBase.pas:18232`), neither guild is at war with the other. Codes: OK 0; -1 not facing / not a guild player; -2 at war; -3 not both chiefs; -4 other chief did not enable. Each side adds the other to `GuildAllList` and saves; both get `'<x>行会已经和您的行会联盟成功。'`.
- Break ally: chief types the name; -1 no right, -2 not ally, -3 no such guild (`:18270-18300`). Both sides messaged `'<x> 行会与您的行会解除联盟成功！！！'`.
- Guild war (`TPlayObject.ReQuestGuildWar`, `ObjBase.pas:26722-26762`): king NPC `@@guildwar` with a guild name: guild must exist; player gold `>= nGuildWarPrice` (**30000**, `M2Share.pas:1761`), pays it (`ObjNpc.pas:11365-11383`); only the chief, only on server index 0. `AddWarGuild` on both sides (not when allied): duration `dwGuildWarTime` = **3 h = 10,800,000 ms** (`M2Share.pas:1759`), re-request resets the timer. Messages: `'***<enemy> 行会战争开始(三个小时)..'` / `'...将持续三个小时..'` to own guild; end `'***<enemy> 行会战争结束...'`. Login warning for each war: `'<guild> is on guild war with your guild.'` (`ObjBase.pas:~10538`).
- Relation (`GetGuildRelation`, `ObjBase.pas:2346-2360`): 0 none; needs both in guilds, neither in the safe area (`InSafeArea`, 60 tiles of a start point, `:19214-19240`), and the first guild has any war. 1 same guild, 2 mutual war, 3 mutual ally (1 and 3 override).
- Name colours (`GetCharColor`, `ObjBase.pas:19091-19180`): base = `GetNamecolor` (PK level colours); if target `PKLevel < 2`: PK flag -> `$2F`; relation 1/3 -> `$B4` (`btAllyAndGuildNameColor`), 2 -> `$45` (`btWarGuildNameColor`, "orange"); map flag `FIGHT3` (guild team fight map) -> own guild `$B4`, all others `$45`. Castle war area colours in section 5.
- Kill rule: death by a player is murder (+PK) unless `GetGuildRelation(victim, killer) = 2` (`ObjBase.pas:20909-20911`) or the map is castle-war / `m_boInFreePKArea` (`:20913-20915`).
- Attack mode `HAM_GUILD`: cannot hit own guild members, and (when `m_boGuildWarArea`) allies (`ObjBase.pas:21443-21459`).
- The client has war buttons `DGDWar` (img 202) / `DGDCancelWar` (img 188), but no click handler exists; war is only via NPC. Skip the buttons.
- Team fight (`boTeamFight`, `TeamFightWhoDead`, map flag `FIGHT3`): guild vs guild arena, skip.

### 1.8 Guild chat `!~`
- Client: Space/Enter with the guild dialog "chat" tab open prefills `!~` (`ClMain.pas:2305-2310`). Server: `sData[1]='!' and sData[2]='~'` -> if in a guild `TGuild.SendGuildMsg('<name>: <text>')` (`ObjBase.pas:8683-8697`). Not in guild: silently dropped.
- `SendGuildMsg` (`Guild.pas:645-689`): prefix `'〖行会〗'` (`sGuildMsgPreFix`, `M2Share.pas:2145`, only when `boShowPreFixMsg`), sends `RM_GUILDMESSAGE` with colours `btGuildMsgFColor=$DB`, `BColor=$FF` to every ONLINE member whose `m_boBanGuildChat` is True. Wire: `SM_GUILDMESSAGE` with `Recog = id`, `Param = MakeWord(fColor,bColor)`, `tag=1`, string = text (`ObjBase.pas:5644-5672`). The same function carries system messages (war start/end, ally, `RM_SYSMESSAGE3` variant uses colours `$FF/$FC`).
- Client (`ClMain.pas:4923-4943`): shows in the chat board; when `msg.Ident = SM_GUILDMESSAGE` also `FrmDlg.AddGuildChat` (guild window chat tab, max 500 lines).

### 1.9 Name above head with guild/rank
- Wire `SM_USERNAME` (42): `DefMsg(Recog=objId, Param=nameColor)` + `EncodeString(showName)` (`ObjBase.pas:2640-2652, 5569-5575`); client splits at `\`: `m_sUserName` = left part, `m_sDescUserName` = right part (`ClMain.pas:4944-4953`). Drawn only for the focused actor / own selection as `desc + '\' + name` with `NameTextOut` (a `\` starts a new line) (`DrawScrn.pas:325-342`): the guild line is drawn above the name.
- Stock formats (commented out in this fork): `name\<guild>[<rank>]`; castle owner: `(<castle>)<guild>[<rank>]` (`g_sCastleGuildName`, `M2Share.pas:3197-3198`), shown only if `boShowGuildName` (default True, `:1775`) or castle war/free-PK area. In THIS fork: no guild string at all. DECISION for M6: choose stock format `name\guild[rank]`.
- `RefShowName` (`ObjBase.pas:4477-4479`) rebroadcasts `RM_USERNAME` to the view after any guild/war/ally change, so names/colours update at once.

### 1.10 Client window `DGuildDlg` (`FState.pas:1580-1640`)
- Background `g_WMainImages` (Prguse `Main`) image **180**, Left 0, Top -3 (`ShowGuildDlg`, `:6438-6440`); title (guild name) at (+320,+13); text lines from (+24,+41), 14 px per line, max 356/14 lines (~26), scroll by 3 lines with up/down buttons.
- Buttons (image index @ Left,Top): close 371 @(584,6); home 198 @(13,411); member list 200 @(13,429); chat 190 @(94,429); add member 182 @(243,411); delete member 192 @(243,429); edit notice 196 @(325,411); edit rank 194 @(325,429); ally 184 @(407,411); break ally 186 @(407,429); war 202 @(529,411); cancel war 188 @(529,429); up arrow 373 @(595,239); down arrow 372 @(595,291). Chief-only buttons (add/del/notice/rank/ally/break/war/cancelwar) visible only when the open-dialog flag is `'1'`.
- Notice/rank editor `DGuildEditNotice`: image 204, OK 362 @(514,287), close 64 @(584,6); a Memo at (+16,+36) size 571x246; hint text at (+18,+291) (`:1636-1644, 6460-6566`).
- Hot key `G` opens the dialog (`ClMain.pas:2198`, INFERRED: `CM_OPENGUILDDLG` via `SendGuildDlg` `:3816`), `Ctrl-H` attack mode, `W` deal (Q2).
- Prompt strings are in Chinese (`DMessageDlg`).

---

## 2. Trade (deal) (`ObjBase.pas`, client `FState.pas`/`ClMain.pas`)

### 2.1 Messages (`Grobal2.pas:147-152, 332-344`)
| CM | id | params | payload |
|---|---|---|---|
| `CM_DEALTRY` | 1025 | - | `EncodeString(name)` (the client sends `''`/any; server ignores it and uses the facing player) |
| `CM_DEALADDITEM` | 1026 | `Recog = MakeIndex` | `EncodeString(item name)` |
| `CM_DEALDELITEM` | 1027 | `Recog = MakeIndex` | `EncodeString(item name)` |
| `CM_DEALCHGGOLD` | 1029 | `Recog = new total gold in the deal window` | - |
| `CM_DEALEND` | 1030 | - | - (confirm) |
| `CM_DEALCANCEL` | 1028 | - | - |
Server -> client: `SM_DEALMENU` 673 (open window; body `EncodeString(otherPlayerName)`), `SM_DEALTRY_FAIL` 674, `SM_DEALADDITEM_OK/FAIL` 675/676 (to the adder), `SM_DEALREMOTEADDITEM` 682 (to the partner: `Recog = adder id`, `tag=1`, body = `EncodeBuffer(TClientItem)` or `TOClientItem` for old clients), `SM_DEALDELITEM_OK/FAIL` 677/678, `SM_DEALREMOTEDELITEM` 683, `SM_DEALCHGGOLD_OK/FAIL` 684/685 (`Recog = deal gold`, `Param/Tag = LoWord/HiWord of the player's remaining gold`), `SM_DEALREMOTECHGGOLD` 686 (`Recog = partner's deal gold`), `SM_DEALCANCEL` 681, `SM_DEALSUCCESS` 687. Server messages come via `RM_*`/`SendDefMessage` (`ObjBase.pas:17647-18000, 23888-24046`).

### 2.2 Flow and rules
1. Open (`ClientDealTry`, `ObjBase.pas:17647-17698`): fail with a system message unless all hold: `boDisableDeal` False (`M2Share.pas:1828`); not already dealing; last deal action >= `dwTryDealTime` 3000 ms ago (`:1825`) else '请稍候再交易'; `m_boCanDeal` (a script/`LockDealAction` option, default True after login `ObjBase.pas:15350`); the player has a target in the FRONT cell (`GetPoseCreate`), the target is a player (`RC_PLAYOBJECT`), the target faces back (`BaseObject.GetPoseCreate = Self`), target not already dealing, `m_boAllowDeal` (chat `@LetTrade` toggles, default True; `M2Share.pas:2729`) and its `m_boCanDeal`. If the target is not facing us -> `SM_DEALTRY_FAIL` (client: '交易被取消.\要正确交易你必须和对方面对面.'). Both clients get `SM_DEALMENU` (`OpenDealDlg` `:24039-24046`) and sysmsg `<name> + g_sOpenedDealMsg`.
   So "distance" = ADJACENT and FACING each other (no range value).
2. Add item (`ClientAddDealItem` `:17700-17745`): requires both in the deal and the PARTNER NOT having pressed OK; the item must be in the bag by `MakeIndex` and its name must match (`GetItemName`, so renamed items match); at most **12** items (`m_DealItemList.Count < 12`, but the client grid has only **10** slots: `DDGrid` 5x2, `g_DealItems[10]`, `FState.pas:1560-1563, 5834`) so use 10. The item MOVES from `m_ItemList` to `m_DealItemList` (it is out of the bag during the deal). Success: `SM_DEALADDITEM_OK` to adder + `SM_DEALREMOTEADDITEM` to partner, and BOTH `m_DealLastTick` updated (`:23995-24035`). No filter on bind/`NoDeal` item flags is applied here (INFERRED: checked on the client or via `Reserved`; not seen).
3. Delete item (`ClientDelDealItem` `:17747-17790`): moves back to the bag. **Disabled by default**: `boCanNotGetBackDeal = True` (`M2Share.pas:1827`) -> `SM_DEALDELITEM_FAIL` + message; same for lowering gold (`ClientChangeDealGold` `:17792-17832`). Cancel is the only way to get things back.
4. Gold (`:17792-17832`): `Recog` = the new TOTAL for the deal window (not a delta): needs `m_nGold + m_nDealGolds >= new`; the difference leaves the player's `m_nGold` immediately; `new < 0` or partner already OK -> `SM_DEALCHGGOLD_FAIL` (still returns the current numbers).
5. Confirm (`ClientDealEnd` `:17834-17975`): sets own `m_boDealOK`. If `< dwDealOKTime` (1000 ms) since the last change by either side -> cancel both ('交易确认过快'). If partner already OK: checks bag room (`MAXBAGITEM` minus count >= items incoming) and gold cap (`m_nGoldMax`) for BOTH; any failure -> messages and falls to `DealCancel` (`:17976`, via `bo11 = False`). Success: items swapped with `AddItemToBag` + `SendAddItem`, gold added, `SM_DEALSUCCESS` + '交易成功...' to both, deal state cleared. Else (partner not yet OK): '你已经确认交易了' / partner gets '对方已经确认交易了'. So there is a two-step confirm: both press OK; the second press performs the swap in one synchronous function (atomic in the single-threaded server). Client: after pressing OK the client sets `g_boDealEnd` and blocks edits (`FState.pas:5851-5876`).
6. Cancel (`DealCancel` `:15419-15432`): returns items and gold to the owner (`GetBackDealItems` `:15608-15626`), sends `SM_DEALCANCEL`, cancels the partner too, sysmsg '交易取消', `m_DealLastTick = now`. Triggers: `CM_DEALCANCEL`; either side moves/turns so they no longer face each other or `m_DealCreat` died/ghost (check every `TPlayObject.Run`: `(GetPoseCreate <> m_DealCreat) or (m_DealCreat = Self) or nil` `:6413-6417`; `m_DealCreat` ghost -> nil `:4136`); any call to `DealCancelA` (`UsrEngn.pas:952` periodic auto-save of every player, `UsrEngn.pas:987` logout) which first does `m_Abil.HP := m_WAbil.HP` (`ObjBase.pas:15434-15438`). The periodic auto-save cancels active deals (INFERRED side effect: `dwSaveHumanRcdTime`). Death: INFERRED the same `Run` check (dead players cannot stay facing); no explicit death hook was found.
7. While `m_boDealing`: `ClientDropItem`/take-on/etc. return early (`:1695, 16162, 17230`).

### 2.3 Client windows (`FState.pas:1547-1583, 5815-6060`)
- Hot key `W` (`ClMain.pas:2189-2196`) or the bottom bar button (`DBotTradeClick` `:5631`) sends `CM_DEALTRY` (3 s client throttle `g_dwQueryMsgTick`).
- `DDealDlg` (own side) image `g_WMainImages` **389**, `DDealRemoteDlg` (partner side) image **390**. On open: remote at (`SCREENWIDTH-336`, 0), own below at (same x, `Remote.Height-15`); the bag opens at (0,0) (`OpenDealDlg` `:5815-5836`). Own grid `DDGrid` at (21,56) size 36*5 x 33*2 (10 slots); remote `DDRGrid` same geometry (`g_DealRemoteItems[20]`); gold button `DDGold` image 28 at (11, 137); OK button image **391** at (155, 128); close image 64 at (220,42). Gold text at (+64, +131); player names centred at (+59 + (106-textWidth)/2, +3).
- Drag items from the bag onto the grid -> `CM_DEALADDITEM` (4 s client lock after each action `g_dwDealActionTick`); clicking gold -> number prompt -> `CM_DEALCHGGOLD`.
- Strings: `FState.pas` Chinese prompts via `DMessageDlg`.

---

## 3. PK system

### 3.1 Points and levels
- `m_nPkPoint` int (`ObjBase.pas:85`), saved in `HumData.nPKPOINT` (`:24904`, loaded `UsrEngn.pas:2350`). `PKLevel = m_nPkPoint div 100` (`:2234-2237`).
- Gain: `nKillHumanAddPKPoint = 100` per murder (`M2Share.pas:1712`) via `IncPkPoint` (`:2362-2373`); colour refresh when the level changes and the new level `<= 2`.
- Decay: every `dwDecPkPointTime = 2 * 60 * 1000` ms (`:1709`), `nDecPkPointCount = 1` point (`:1710`) in `TBaseObject.Run` (`ObjBase.pas:4040-4049`), only while online, min 0 (`DecPKPoint` `:18893-18904`). So 1 level = 100 points = 200 min online. GM command `@IncPkPoint`, script `CHANGEPKPOINT` (`ObjNpc.pas:3101`, clamps at 10000 `:8172`), `CHECKPKPOINT` condition compares PKLEVEL (`:7150`).
- Murder side effects (`PKDie`-free path, `ObjBase.pas:20933-20950`): '你犯了谋杀罪！！！' to the killer, '你被 <name>杀害了！！！' to the victim, killer luck `AddBodyLuck(-500)` (`nKillHumanDecLuckPoint`, `:1713`), and when the killer's `PKLevel < 1` (white name), 1/5 chance `MakeWeaponUnlock` (`ObjBase.pas:2393-2415`): the equipped weapon's luck `UserItem.btValue[3]` goes down by 1, or when it is already 0 the curse `btValue[4]` goes up by 1 (max 10), msg `g_sTheWeaponIsCursed` (INFERRED naming: `[3]` = luck, `[4]` = curse; client shows them in the item tip).
- Optional modes (all default off): `boKillHumanWinLevel/WinExp`, `PKDie` (`:21075-21135`): level/exp trade when the killer is `nHumanLevelDiffer = 10` levels higher it is still murder. Skip.

### 3.2 Name colours (`GetNamecolor` `ObjBase.pas:19196-19201`, `GetCharColor` `:19091-19180`; `M2Share.pas:2039-2044`)
Palette indices (client `GetRGB`): base `m_btNameColor = 255` ($FF white, `ObjBase.pas:1223`); `PKLevel = 1` -> `$FB` yellow (`btPKLevel1NameColor`); `PKLevel >= 2` -> `$F9` red (`btPKLevel2NameColor`); PK flag (attacked someone innocent in the last 60 s, target `PKLevel < 2`) -> `$2F` ("brown"/grey-orange; INFERRED colour name); guild war own/ally `$B4`, enemy `$45`; castle war area `$DD` (`btInFreePKAreaNameColor`) overridden by `$B4`/`$45` for the attacker/defender relation (section 5). `GetCharColor` is evaluated per observer (`Self` = the viewer, uses guild relation) and sent as `SM_USERNAME.Param` and `SM_CHANGENAMECOLOR` (`RefNameColor`). Slaves use `SlaveColor[level]` (`M2Share.pas:1650`).
- `RM_USERNAME` is only re-sent on change (`RefNameColor`, `RefShowName`).

### 3.3 PK flag and self-defence
- `SetPKFlag(attacker)` (`ObjBase.pas:21220-21234`), called by the VICTIM's `RM_STRUCK` handler (`:5479`) and by `RM_POISON` (`:4609`), by a pet's master (`:2776`): if both players are `PKLevel < 2`, the map is not `FIGHTZONE`/`FIGHT3ZONE` and the victim itself is NOT flagged, the attacker gets `m_boPKFlag = True` and `m_dwPKTick = now` (refreshed on each hit). `CheckPKStatus` (`:18868-18875`) clears the flag after `dwPKFlagTime = 60 s` (`M2Share.pas:1711`), called every 500 ms (`dwDecLightItemDrugTime`).
- `IsGoodKilling(victim) = victim.m_boPKFlag` (`:21251-21255`): killing a currently flagged player is "protected by law" ('[你受到正当规则保护。]') -> no PK point. Hitting back at someone who flagged themselves does not flag you (self-defence).
- Murder = killer is player (or owner of the pet/NPC killer), killing a player, no guild-war, not castle area / free-PK area, victim not flagged (`ObjBase.pas:20884-20950`). INFERRED consequence: killing a RED-name that is not flagged still counts as murder (only the flag matters).

### 3.4 Attack modes (`@AttackMode`, Ctrl-H)
- Client Ctrl-H sends chat `@AttackMode` (`ClMain.pas:2070-2080`); server `CmdChangeAttackMode` (`ObjBase.pas:10679-10705`): no param cycles `HAM_ALL(0) -> PEACE(1) -> GROUP(2) -> GUILD(3) -> PKATTACK(4) -> ALL` (`M2Share.pas:114-118`, the DEAR/MASTER modes of the stock server are cut out), with a numeric param sets it directly. Reply system messages (`M2Share.pas:2940-2949`): `[攻击模式: 全体攻击]` (blue), `[...: 和平攻击]`, `编组攻击`, `行会攻击`, `红名攻击` (green). Saved in `HumData.btAttatckMode` (`:24923`), restored at login (`:16531`).
- `IsAttackTarget` for a PLAYER attacker (`ObjBase.pas:21386-21477`): HAM_ALL: any target except NPC races 10..15 (merchants/guards...), `boNonPKServer` forces True via `sub_4C88E4`; HAM_PEACE: only monsters/animals (race >= 50); HAM_GROUP: as ALL but not group members; HAM_GUILD: as ALL but not own-guild members, and (when `m_boGuildWarArea`) not allied guilds; HAM_PKATTACK: players only if the pair is red vs non-red (red attacks non-red, non-red attacks red; red vs red or white vs white false); non-player attackers: always True. Final: target in `m_boAdminMode`/`m_boStoneMode` -> False.
- `IsProtectTarget` (player vs player, `ObjBase.pas:21258-21328`), in order: either side in a safe zone -> False; if the target is NOT in free-PK area (castle war): (optional `boPKLevelProtect` newbie protection, default False, level 10); ALWAYS: red attacker (PKLevel>=2) with level `> nRedPKProtectLevel (10)` cannot hit a non-red target of level `<= 10`; non-red attacker of level `<= 10` cannot hit a red target of level `> 10`; and if either moved map `< 3000 ms` ago -> False.
- `IsProperTarget` = `IsAttackTarget` and (player vs player: `IsProtectTarget`); plus pet handling: own pet only attackable in mode ALL; foreign pet only if the owner is a valid target and neither is in a safe zone (`:21495-21525`).
- `IsProperFriend` (`:24091`) for heals/buffs uses the same modes (INFERRED, not read).

### 3.5 Safe zone (`InSafeZone` `ObjBase.pas:21527-21590`)
True when: map flag `SAFE` (e.g. `0162` prison, `mapinfo`), or within `nSafeZoneSize = 10` (`M2Share.pas:1715`) tiles (x and y) of the map's start point (`startpoint.txt`), or within 10 of `sRedHomeMap '3'` (845,674) (`:1693-1695`). `InSafeArea` (`:19214-19240`, used for guild-war colour) uses a fixed 60 tiles around start points. Players in a safe zone cannot be attacked by players (`IsProtectTarget`), and pets' attacks on players there are blocked (`IsAttackTarget` `:21372`).

### 3.6 Red-name penalties
- Death drops (`Die`, `ObjBase.pas:20990-21015`): inside the `not FIGHTZONE/FIGHT3` block: equipment `DropUseItems` only when `boKillByHumanDropUseItem` (default **False**, `M2Share.pas:2025`) and killer is a player, or `boKillByMonstDropUseItem` (default **True**, `:2026`) and killer is not a player (or no killer); each of the 14 slots drops with chance `1/nRate`, `nRate = nDieRedDropUseItemRate (15)` when `PKLevel > 2` (NOTE `> 2`, i.e. point >= 300; red name itself starts at level 2) else `nDieDropUseItemRate (30)` (`:15526-15527`, `M2Share.pas:2022-2023`); equipped items with `StdItem.Reserved and 10 = 0` disappear from the equipment slot, others (`Reserved` bit) stay (`:15531-15541`, INFERRED meaning). Bag: `ScatterBagItems` if `boDieScatterBag` (True): each item drops with `1/3` (`nDieScatterBagRate`), but RED names (PKLevel >= 2) drop ALL bag items (`boDieRedScatterBagAll = True`, `M2Share.pas:2021`, `ObjBase.pas:26642-26690`). Gold: `boDieDropGold` False. Not when `m_boAngryRing`/`m_boNoDropItem`/map flag `NODROPITEM`. Luck `-(50 - (50 - level*5))`.
- Respawn (`UsrEngn.pas:575-610`): `PKLevel < 2`: home point (`m_sHomeMap`, +-2) or the castle home when a castle member during a siege; else (`PKLevel >= 2`) map `sRedDieHomeMap '3'` at (839..851, 668..680) (`M2Share.pas:1696-1698`), HP 14.
- Guards: `TSuperGuard` and `TGuardUnit` treat `PKLevel >= 2` players as targets (`ObjGuard.pas:100`, `ObjMon2.pas:878`) (section 4).
- Shops: no refusal found (grep `PKLevel` in `ObjNpc.pas` only hits `CHECKPKPOINT` script condition and `CHANGEPKPOINT`); GeeM2 teleporters use `CHECKPKPOINT` to deny red names (M5 Q3). No other built-in restriction (stores, teleport) found.
- Red-name `@Group`/guild actions: none found.

---

## 4. Remaining monster classes, guards, archers

### 4.0 How the data uses races (GeeM2 `Monster` table x `mongen.txt`)
Computed by `/tmp/m6r/usage.py` (`Name -> Race` from `/tmp/geem2.sql`, `count` = sum of mongen column 6 = "number of monsters", `gens` = mongen lines). Unknown names in mongen: 2. Maps: `0..5, 11, 12` = provinces, `Dxxx`/`Exxx`/`Mxxx` dungeons, `dygw/ygfx*/hsdk*` = GeeM2-only custom maps.
| race | class (`UsrEngn.pas:1832-1938`) | defs | gens | count | example monsters (RaceImg) | main maps (count) |
|---|---|---|---|---|---|---|
| 81 | `TATMonster` (plain melee; GeeM2 reuses it for 120 monsters: 半兽战士 暴牙蜘蛛 多钩猫 骷髅长枪兵 骷髅刀斧手 骷髅锤兵 恶灵尸王 牛魔祭司 ...) | 120 | 1486 | 26398 | RaceImg 17,19,31,37,55,60..67,71,72,101,109 | dygw 1213, 2, 12, 3, D12, 4, D1002 |
| 101 | `TScultureMonster` (stone statue, 祖玛雕像/卫士, 封魔雕像) | 16 | 389 | 5069 | 47 | D2081/2 420, 66, 64, 63, D504/5 |
| 105 | `TGasMothMonster` (楔蛾 月魔蜘蛛) | 3 | 222 | 3739 | 52, 19 | D1002 202, D502, D717 |
| 104 | `TArcherMonster` (弓箭手: 祖玛弓箭手, 骷髅弓箭手, 封魔弓箭手) | 15 | 218 | 3504 | 45, 15, 68 | D2081/2, 66, fox02, D2064 |
| 83 | `TSlowATMonster` (半兽人, 森林雪人, 稻草人, 蛤蟆) | 9 | 81 | 3684 | 10, 18, 19 | 0 1115, 1 1040, D12 |
| 96 | `TZilKinZombi` (僵尸3/4/5, 血僵尸) | 8 | 84 | 2337 | 42 | D421/422 304, D405.. |
| 156 | NOT in the race switch (南蛮 monsters, RaceImg 156) -> `Cert = nil`, never spawns on this M2 | 59 | 161 | 3193 | 156 | ygfx1 1805, ygfx3 |
| 90 | `TGasAttackMonster` (洞蛆, 粪虫) | 3 | 23 | 1169 | 16 | D022, D011, D002 |
| 52 | `TMonster`/`TChickenDeer` (鹿, 羊) | 2 | 17 | 1011 | 11, 19 | 0 630, 3, D12 |
| 82 | `TSpitSpider` (毒蜘蛛, 沙虫, 威思而小虫) | 3 | 24 | 890 | 19 | dygw, 0, 11, 2 |
| 88 / 86 / 89 | `TATMonster` (骷髅战士 / 骷髅 / 骷髅战将, 骷髅精灵) | 3/3/8 | 19/17/23 | 876/785/551 | 14, 19 | D002, D001, D003 |
| 95 | `TDigOutZombi` (僵尸2) | 3 | 36 | 795 | 41 | D421, D401-403 |
| 94 | `TLightingZombi` (僵尸1, 牛魔法师) | 4 | 43 | 846 | 40, 70 | D2078.., D422 |
| 84 | `TScorpion` (蝎子) | 1 | 12 | 714 | 32 | D001, D011 |
| 85 | `TStickMonster` (食人花) | 1 | 17 | 672 | 13 | 0 230, dygw, 1 |
| 53 | `TATMonster` + animal (狼, 猎鹰) | 3 | 9 | 541 | 19 | 3 |
| 97 | `TCowMonster` (沃玛勇士/战将/战士/卫士; 鹿1) | 16 | 66 | 966 | 11, 19 | D022-024, M001 |
| 92 | `TCowKingMonster` (沃玛教主, 魔龙力士/战将) | 7 | 9 | 473 | 19, 21 | M001 401 |
| 87 | `TDualAxeMonster` (掷斧骷髅) | 3 | 12 | 449 | 15 | D012, D12 |
| 103 | `TBeeQueen` (角蝇) | 1 | 179 | 457 | 43 | D505, D715 |
| 51 | `TMonster` + animal (鸡) | 1 | 7 | 330 | 11 | 0 |
| 116 | `TSpiderHouseMonster` (幻影蜘蛛) | 1 | 10 | 200 | 35 | 12, D1001x |
| 91 | `TMagCowMonster` (火焰沃玛) | 3 | 14 | 181 | 20 | D023, D022 |
| 93 | `TThornDarkMonster` (暗黑战士) | 2 | 12 | 155 | 22 | D023, D024 |
| 112 | `TArcherGuard` (弓箭守卫 in towns, 恶魔弓箭手) | 4 | 91 | 91 | 45 | 4, 0, 3, 2, 5, 1, 11, 12 |
| 55 | `TTrainer` (练功师) | 1 | 23 | 23 | 19 | 0111 |
| 107 | `TCentipedeKingMonster` (触龙神) | 1 | 3 | 5 | 33 | 631, 632, D606 |
| 102 | `TScultureKingMonster` (祖玛教主, 封魔祖玛教主) | 2 | 2 | 2 | 49 | D515, D2011 |
| 115 | `TBigHeartMonster` (赤月恶魔) | 1 | 1 | 1 | 34 | D10062 |
| 11 | `TSuperGuard` (卫士, 带刀护卫) | 2 | 0 | 0 | 12, 24 | (not placed via mongen) |
| 110 / 111 | `TCastleDoor` / `TWallStructure` (SabukDoor, SabukW1..3) | 1/3 | 0 | 0 | 99 / 98 | placed by `Castle` (section 5) |
| 100 | `TWhiteSkeleton` (summoned by Taoist spell only; mongen 0) | 2 | 0 | 0 | 19, 23 | - |
| 113/114 | elf (神兽) | 2 | 0 | 0 | 54/55 | slaves from the "dragon" spell (`TElfMonster`) |
| 117 | `TExplosionSpider` | 1 | 0 | 0 | 36 | - |
| 129,130-133,135-137, 144, 145, 150, 207 | GeeM2-only races; 130..133 collide with different Delphi classes (`TDoubleCriticalMonster, TRonObject, TSandMobObject, TMagicMonObject`), 129/135/136/137/144/145/150/207 have NO class (never spawn) | | | | 101, 108, 110, 56, 83, 95 | fox0x maps, D2083, 66.. |
Spawns by CLIENT RaceImg (weighted, port the client in this order): 19 (31081: `TCatMon`, one frame table `MA19` for 半兽人 沃玛 ...), 45 (3247 archers), 156 (3193, no actor), 52 (2378), 42 (2337), 14 (2212), 17 (2026), 47 (1648), 16 (1169), 11 (1144), 10 (1113), 41 (795), 66 (764), 32 (714), 13 (672), 18, 65, 67, 101 (476 fox: no table), 43, 40, 15, 21, 70, 64, 68, 109 (no table), 35, 20, 22, 71, 75 (125, `魔龙石碑`), 33 (5), 49 (2), 34 (1), 83.
`mongen` format reminder (M2 section 1): `map x y name range count time(min) ...`.

### 4.1 Class table (server). Common base = `TMonster` (M2 section 2: `Think`, `Run`, `Wondering`, walk/hit timers, `SearchTarget` every `m_dwSearchTime`); only DIFFERENCES are listed. `ViewRange`=`m_nViewRange`.
| class (race) | file:line | behaviour |
|---|---|---|
| `TATMonster` (81, 86, 88, 89, 53 wolf) | `ObjMon.pas:36-42, 600-632` | adds `SearchTarget` every 8 s or every 1 s without target; melee `Attack` via base `AttackTarget`. This is what M2 already uses. |
| `TSlowATMonster` (83) | `:43-48, 664` | = `TATMonster` (no change; "slow" only via DB `ATTACK_SPD`). |
| `TScorpion` (84) | `:49-54, 680` | `TATMonster` + `m_boAnimal` (leaves a butcherable body). Client `TScorpionMon` has 2 attack kinds. |
| `TSpitSpider` (82) | `ObjMon.pas:55-63, 659-746`, `ObjBase.pas:18504-18530` | RANGED poison spit up to 2 tiles in a straight/diagonal line: `TargetInSpitRange` accepts the 8 neighbours or the 2nd cell in the facing line (`g_Config.SpitMap[dir][y][x]`, `M2Share.pas:1647-1700`: dir UP = (0,-1),(0,-2); UPRIGHT = (1,-1),(2,-2); RIGHT = (1,0),(2,0); ... mirror). `SpitAttack`: `nDamage = rand(DC.lo..DC.hi)`, sends `RM_HIT` (client plays attack frames), then for every cell of the map in that direction: if `IsProperTarget`, `Random(target.SpeedPoint) < m_btHitPoint` -> `GetMagStruckDamage` (magic defence applies!), `StruckDamage`, delayed `RM_STRUCK` 300 ms; if `m_boUsePoison` (default True): `Random(AntiPoison+20) = 0` -> `MakePosion(POISON_DECHEALTH, 30 s, level 1)`. `m_boAnimal` True (butcher). |
| `THighRiskSpider` (118) / `TBigPoisionSpider` (119) | `:64-77, 747, 844` | `TSpitSpider` with animal False; 118 no poison, 119 poison. Not in data. |
| `TGasAttackMonster` (90) | `:78-86, 859-935` | 1-tile attack through `GetPoseCreate` (the facing cell) with MAGIC damage; with chance `1/(AntiPoison+20)` paralyses `POISON_STONE` 5 s (level 0). `m_boAnimal`. `TGasMothMonster` (105): view 7, 1/3 chance to make a hidden (`HideMode`) target visible (`STATE_TRANSPARENT` status 1), uses `sub_4C959C` search (INFERRED: also finds hidden players). `TGasDungMonster` (106) = view 7. |
| `TCowMonster` (97) | `:87-92, 936-949` | `TATMonster`; random 1/2 `bo2BA` = "do not step on cells holding a damaging event (fire wall / poison cloud)" (`ObjBase.pas:2042`, `Envir.pas:1157-1175`). `TZilKinZombi`/`TDigOutZombi`/`TScultureMonster` set it similarly. |
| `TMagCowMonster` (91) | `:93-100, 950-1018` | melee through the facing cell using MAGIC damage (`GetMagStruckDamage`) (no dodge roll). |
| `TCowKingMonster` (92) = WoomaTaurus | `:101-118, 1019-1117` | `Attack`: `HitMagAttackTarget(target, DC/2 hit + DC/2 magic, true)` = damages everything on the target cell (`ObjBase.pas:22631-22660`). Every 30 s in `Run`: (a) if it has a target and >= 5 of its 8 neighbour cells are blocked (`sub_4C3538`): `SpaceMove` to the target's BACK cell (if walkable) else `MapRandomMove`; (b) rage steps: `n560 = 7 - HP/(MaxHP/7)`; when `n560 >= 2` and changed: for 8 s `m_nNextHitTime = 10000` (it stops attacking), then for 8 s `m_nNextHitTime = 500`, `m_nWalkSpeed = 400` (frenzy), then the saved values return. |
| `TThornDarkMonster` (93) | `ObjAxeMon.pas:19-25, 182-195` | = `TDualAxeMonster` with `m_nAttackMax = 3`. |
| `TLightingZombi` (94) | `ObjMon.pas:129-137, 1118-1190` | ranged lightning: if a target is within 4 and not within 2 (or 1/3 of the time within 2) it backs off (`GetBackPosition`), if within 6 and the hit timer allows: `LightingAttack(dir)`: `RM_LIGHTING` to clients, then `MagPassThroughMagic(start 1 tile ahead, end 9 tiles ahead, dir, power = rand(DC), boFlag)` = damages EVERY target on the line up to 9 tiles. |
| `TDigOutZombi` (95) | `:138-146, 1191-1262` | starts hidden (`m_boFixedHideMode`); view 7; when a proper target (not hidden or CoolEye) is within 3 tiles -> `sub_4AA8DC`: creates a 5-minute decoration `TEvent` type 1 (dirt hole) at its cell, leaves hide mode and sends `RM_DIGUP` (body = feature + status + event id), walk tick +1 s. Afterwards plain `SearchTarget` AI. |
| `TZilKinZombi` (96) | `:147-158, 1263-1314` | with 1/3 chance at spawn `nZilKillCount = 1..3`. When it dies: it re-arms a respawn timer 4-23 s (`dw560 = (Random(20)+4)*1000`); in `Run` when dead, not ghost, count >= 0, players visible: `MaxHP = MaxHP shr 1`, `HP = MaxHP`, exp halved (`m_dwFightExp div 2`), `ReAlive()`, walk +1 s. Each death decrements the counter (can revive up to N times, each time with half HP). |
| `TWhiteSkeleton` (100) | `:159-169, 1315-1354` | summoned pet; digs up (`RM_DIGUP`) at first `Run` facing dir 5; speeds scale with `SlaveMakeLevel`. Not placed by mongen. |
| `TScultureMonster` (101) | `:170-179, 1355-1443` | spawns in STONE mode (`m_boStoneMode`, `m_nCharStatusEx = STATE_STONE_MODE`, view 7): invulnerable and inert (`IsAttackTarget` is False for stone mode, `ObjBase.pas:21474`). When a proper target is within 2 tiles: `MeltStoneAll`: it and every `TScultureMonster` in stone mode within 7 tiles melt (`RM_DIGUP`, status cleared). Then `SearchTarget` AI (`TATMonster`-like melee). |
| `TScultureKingMonster` (102) = ZumaTaurus | `:180-192, 1444-1566` | stone mode like above (view 8, direction 5, `m_nDangerLevel = 5`); on melt creates an event type 6 (5-minute effect) and plays dig-up. Attack: `HitMagAttackTarget(target, 0, DC power, true)` (pure magic damage, hits the whole cell). Every `SearchTarget` pass: `if m_nDangerLevel > HP/MaxHP*5` then `Dec(m_nDangerLevel)` and `CallSlave`: spawns `Random(6)+6` (6..11) monsters named `g_Config.sZuma[Random(4)]` = `祖玛卫士, 祖玛雕像, 祖玛弓箭手, 楔蛾` (`M2Share.pas:1629`) at the cell in front (limit 30 live slaves tracked in `m_SlaveObjectList`). Full HP resets `m_nDangerLevel = 5`. So 5 waves at 80/60/40/20/0% HP. |
| `TBeeQueen` (103) | `ObjMon2.pas:24-34, 368-437` | stationary (`m_boStickMode`), view 9; every `m_nNextHitTime`: `SearchTarget`; if it has a target and < 15 children alive: `RM_HIT` then 500 ms later `RM_ZEN_BEE` spawns one `g_Config.sBee` = 小角蝇 at its cell with the same target. Children list pruned of dead. |
| `TArcherMonster` (104) | `ObjAxeMon.pas:26-30, 196-208` | = `TDualAxeMonster` with `m_nAttackMax = 6` and race 104: throws "axes" (arrows) up to 7 tiles. |
| `TDualAxeMonster` (87) | `ObjAxeMon.pas:7-18, 39-181` | RANGED: `FlyAxeAttack`: if `CanFly` line is clear: `rand(DC)`, `GetHitStruckDamage`, delayed `RM_STRUCK` after `max(dx,dy)*50 + 600` ms, `RM_FLYAXE` (client `SM_FLYAXE` 22 = flying projectile). `AttackTarget`: target within 7 (X only: a copy-paste bug: both conditions use X) -> throws up to `nAttackMax - 1` (=1 for 87, 2 for 93, 5 for 104) times, then waits (`1/5` per attempt to reset the counter); if target within 11 -> walk toward. `Run`: retargets nearest every 5 s; keeps distance: if within 4 retreat one step (`GetBackPosition`), within 2 retreat only 1/5. |
| `TStickMonster` (85) 食人花 | `ObjMon2.pas:7-23, 153-300` | hidden (`m_boFixedHideMode`), `m_boStickMode` (cannot be pushed), `m_boAnimal`, view 7: `CheckComeOut` (target within `nComeOutValue = 4`) -> `ComeOut` (`RM_DIGUP`); once out: attack adjacent (`GetAttackDir`) with normal `Attack`; if the target is farther than `nAttackRange = 4` or none -> `ComeDown` (`RM_DIGDOWN`, clears its visible list, hide mode again). Checked each walk tick. |
| `TCentipedeKingMonster` (107) 触龙神 | `ObjMon2.pas:35-45, 438-584` | extends the stick monster: view 6, `nComeOutValue 4`, `nAttackRange 6`, not animal. Hidden; every 10 s when a proper target is within 4: `ComeOut` (and `HP = MaxHP`). Out: after 3 s it attacks: `RM_HIT`, power = rand(DC); for EVERY proper target within view range (<6): delayed `RM_DELAYMAGIC` (power, type 2, 600 ms; `Operate` `ObjBase.pas:4565-4580`: magic damage `RM_MAGSTRUCK`, /1.2 against monsters); each victim 1/4: 2/3 -> poison `POISON_DECHEALTH` 60 s level 3, else 1/3 -> paralysis `POISON_STONE` 5 s; becomes its target. After 10 s out it `ComeDown`s. |
| `TBigHeartMonster` (115) 赤月恶魔 | `ObjMon2.pas:46-55, 585-645` | stationary boss; view 16; while any actor is visible: every hit tick `RM_HIT`, then for each proper target within 16: delayed `RM_DELAYMAGIC` power rand(DC) (type 1, 200 ms) + `RM_10205` (`SM_716` effect message: `Recog = id`, `Param/Tag/Series = x, y, type 1`). Client `TBigHeartMon`. |
| `TSpiderHouseMonster` (116) 幻影蜘蛛 | `ObjMon2.pas:56-66, 646-726` | like `TBeeQueen`: spawns `g_Config.sSpider` = 小蜘蛛 (max 15) on the cell BELOW it (`y+1`) when walkable. |
| `TExplosionSpider` (117) | `ObjMon2.pas:67-77, 727-815` | melee suicide: `sub_4A65C4` sets HP 0 and damages every proper target within 1 tile with half HIT + half MAGIC power; self-explodes after 60 s. Not in data. |
| `TElfMonster` (113)/`TElfWarriorMonster` (114) | `ObjMon.pas:207-232, 1628-1804` | the Taoist "dragon" pet: `TElfMonster` (神兽 small form, appr 54) turns into `g_Config.sDragon1` (神兽1, warrior form appr 55) via `MakeClone` when it or its master has a target, and back after 60 s idle (`RM_CHANGEFACE` `SM_CHANGEFACE` 1104). Pet only (not in mongen). |
| `TElectronicScolpionMon` (200) | `ObjMon.pas:119-128, 1805-1883` | `TMonster`: below 50% HP uses `LightingAttack` (magic, MC power, life-steal `MP.lo` divisor) within 2 tiles. Not in data. |
| `TDoubleCriticalMonster` (130) | `ObjMon.pas:233, 762-843` | spit-pattern double hit. Not in data (collides with GeeM2 foxes). |
| `TSoccerBall` (120) | `ObjMon2.pas:134-139, 301-367` | pushable ball (`Struck` sets distance 4..20). Skip. |
| Classes in `ObjMon3.pas` (130-134, 200-215: `TRonObject, TSandMobObject, TMagicMonObject, TBoneKingMonster, TKhazard, TFireMonster, TFrostTiger, TGreenMonster, TRedMonster, TTeleMonster, TClone, TFireBallMonster`) | `ObjMon3.pas:10-180`, `UsrEngn.pas:1925-1937` | NOT read in detail; none of these races appears with matching monsters in GeeM2 data. |

### 4.2 Guards and archers
- `TSuperGuard` (race 11 `卫士`, `带刀护卫`; `TPetSuperGuard` 12) (`ObjGuard.pas`): view 7, light 4, `Run`: if the hit timer elapsed, scans visible actors: target = first (not dead) with `PKLevel >= 2` or `m_btRaceServer >= RC_MONSTER (80)` that is not a mission monster (`m_boMission`); `m_boAttackPet` True (attacks pets too; the Pet variant does not attack monsters that have a master unless they target it). `AttackTarget`: teleports behind the target (`GetBackPosition` of the target), turns, `RM_HIT`, `_Attack(wHitMode=0, target)`, `SetLastHiter`, restores its own position. So guards one-shot red names and monsters instantly. They have `HP 9999` and huge DC in the DB; NPC-like, `m_Master := nil` forced.
- `TArcherGuard` (race 112 `弓箭守卫`, `恶魔弓箭手`, `带刀护卫1`) (`ObjMon2.pas:78-95, 816-981`): `TGuardUnit` = `TAnimalObject` with its own `IsProperTarget`; view 12; `m_boWantRefMsg`; `Run` every walk tick picks the NEAREST proper target (`|dx|+|dy|`), `SetTargetCreat`/`DelTargetCreat`; when `m_nNextHitTime` elapsed fires `sub_4A6B30`: turns toward it, `rand(DC)`, `GetHitStruckDamage`, `SetLastHiter`, `StruckDamage`, delayed `RM_STRUCK` after `max(dx,dy)*50+600` ms, and sends `RM_FLYAXE` (client draws the arrow); idle -> turns to `m_nDirection` (default -1, castle archers 3). Never moves.
- `TGuardUnit.IsProperTarget` (`ObjMon2.pas:824-886`): NOT castle-bound (`m_Castle = nil`): target if (`m_LastHiter = it`) or (`it.m_TargetCret.m_btRaceServer = 112`, i.e. someone attacking an archer guard) or `PKLevel >= 2`; never admin-mode / stone-mode / itself. Castle-bound: section 5.5.
- `TArcherPolice` (race 20): `TArcherGuard` with `m_btRaceServer = 20`; not in data. (Town "guards" in mongen are race 112 archers: 91 gens, 4: 24, 0: 20, 3: 11 ...).
- Town NPC guards of type `卫士` placed as NPCs: `Npcs.txt`/merchant scripts (not read).

### 4.3 Special messages and effects (server -> client)
All are `TDefaultMessage` (`Recog = object id`, `Param = x`, `Tag = y`, `Series = dir/light`) with optional body:
| SM | id | sender | body / meaning |
|---|---|---|---|
| `SM_DIGUP` | 20 | `RM_DIGUP` (`ObjBase.pas:6077-6090`) | `Series = MakeWord(param, light)`; body `EncodeBuffer(TMessageBodyWL{lParam1 = Feature, lParam2 = CharStatus, lTag1=0})`. Client (`ClMain.pas:4970-4980`) creates/updates the actor and plays the "emerge" (zombies dig out; hide-monsters; stone statues melt; castle door OPENS; wall changes stage) |
| `SM_DIGDOWN` | 21 | `RM_DIGDOWN` (`:6091-6099`) | no body: actor goes underground / door closes |
| `SM_FLYAXE` | 22 | `RM_FLYAXE` (`:6100-6117`) | body `TMessageBodyW{Param1,Param2 = target x,y; Tag1,Tag2 = target id lo/hi}`; `Series` = attack kind; client animates the flying axe/arrow (`magiceff.pas`) |
| `SM_LIGHTING` | 23 | `RM_LIGHTING` (`:6118-6133`) | body `TMessageBodyWL{lParam1,2 = target x,y; lTag1 = target id; lTag2 = wParam}`; `Series = attacker dir`; client draws lightning (zombie / scorpion) |
| `SM_716` (`RM_10205`) | 716 | `TBigHeartMonster` | `Recog = id`, `Param,Tag = x,y`, `Series = type`: boom effect on the victim |
| `SM_CHANGEFACE` | 1104 | `RM_CHANGEFACE` (`:6324`) | `Recog = old id`, `Param/Tag = lo/hi id of the new object`, body = `TCharDesc` of the new object (dragon pets) |
| `SM_ALIVE` | 27 | `RM_ALIVE` (`:6066`) | body `TCharDesc`; used by door/wall `RefStatus` after repair |
Stone mode is carried in `TCharDesc.Status` bit `STATE_STONE_MODE` (client `m_nState and STATE_STONE_MODE`).

### 4.4 Client actor classes per RaceImg (`PlayScn.pas:2145-2262`, frame tables `Actor.pas:95-460, 825-930`)
Frame table notation `start/frame/skip/ftime(ms)`; an animation for direction `d` starts at `start + d*(frame+skip)` (see M2). Libraries: `Data\Mon<(Appr div 10)+1>.wil`, `Appr >= 1000` -> `Graphics\Monster\<Appr>.wil`, unit 80 -> `Dragon.wil`, unit 90 -> `Effect.wil` (`MShare.pas:827-852`); offset in lib `GetOffset(Appr)` (`Actor.pas:1015-1170`). Optional per-appr override file `Graphics\Monster\<Appr>.pm` (a stored `TMonsterAction`, `GetMonAction` `MShare.pas:855-868`, loaded in `NewActor`).
| RaceImg | client class (`PlayScn.pas`) | table | comment |
|---|---|---|---|
| 0 | `THumActor` | - | player |
| 9 | `TSoccerBall` (`HerbActor.pas:100`) | MA9 | ball |
| 10, 24 | `TActor` / `TSuperiorGuard` (24) | MA10 (stand 0/4/4/200 walk 64/6/2/120 atk 128/4/4/150 struck 192/2/0/100 die 208/4/4/140), MA12 for 24 (atk 128/6/2/150) | 半兽人, 森林雪人; guard |
| 11 | `TActor` | MA11 (0/4/6/200, walk 80/6/4/120, atk 160/6/4/100, struck 240/2/0/100, die 260/10/0/140, death 340) | hen, deer, 沃玛 |
| 13 | `TKillingHerb` (`HerbActor.pas:20`) | MA13 (stand 0/4/6/200, walk 10/8/2/160, atk 30/6/4/120, struck 110/2/0/100, die 130/10/0/120, death 20/9/0/150) | 食人花: `SM_DIGUP` (grow) / `SM_DIGDOWN` use walk/`Death` frames |
| 14, 17, 18, 23 | `TSkeletonOma` / `TCatMon` / `THuSuABi` / `TWhiteSkeleton` | MA14 (0/4/6/200, 80/6/4/160, 160/6/4/100, 240/2/0/100, die 260/10/0/120) | 骷髅 family, 钩爪猫, 稻草人 |
| 15, 22 | `TDualAxeOma` | MA15 (same as MA14; death 1/1) | 掷斧骷髅, 暗黑战士: the attack frame spawns the axe (`SM_FLYAXE` effect) |
| 16, 53, 52 | `TGasKuDeGi` (`AxeMon.pas:87`) | MA16 (die 260/4/6/160); 52/53 use MA19 | 洞蛆/粪虫/楔蛾 |
| 19, 20, 21, 30, 31, 37, 40, 45, 52, 53 | `TCatMon` (19, 30, 31), `TFireCowFaceMon` (20), `TCowFaceKing` (21), `TFlyingSpider` (37), `TZombiLighting` (40), `TArcherMon` (45) | MA19 (0/4/6/200, walk 80/6/4/160, atk 160/6/4/100, struck 240/2/0/100, die 260/10/0/140, death 340/1); MA17 for 30/31 (stand ftime 60) | the workhorse table (31081 spawns) |
| 32 | `TScorpionMon` | MA24 (+critical 240/6/4/100, struck 320, die 340/10/0/140) | 蝎子 two attacks |
| 33 | `TCentipedeKingMon` | MA25 (0/4/6/200, walk 70/10/0/200, atk 20/6/4/120, crit 10/6/4/120, struck 50, die 60/10/0/200, death 80/10) | 触龙神, attack effect surface |
| 34 | `TBigHeartMon` | MA30 (0/4/6/200, walk 0/10/0/200, atk 10/6/4/120, struck 20/2, die 30/20/0/150) | 赤月恶魔 |
| 35, 36 | `TSpiderHouseMon`, `TExplosionSpider` | MA31, MA32 | 幻影蜘蛛, 爆裂蜘蛛 |
| 41, 42 | `TZombiDigOut`, `TZombiZilkin` | MA20 (0/4/6/200, walk 80/6/4/160, atk 160/6/4/120, struck 240, die 260/10/0/100, death 340/10/0/170) | zombie 2/3 |
| 43 | `TBeeQueen` (`HerbActor.pas:37`) | MA21 (stand 0/4/6/200, no walk, atk 10/6/4/120, struck 20/2, die 30/10/0/160) | 角蝇巢 |
| 47, 48, 49 | `TSculptureMon` (47, 48), `TSculptureKingMon` (49) (`AxeMon.pas:138-155`) | MA22 (stand 80/4/6/200, walk 160/6/4/160, atk 240/6/4/100, struck 320, die 340/10/0/160, death 0/6/4/170 = the STONE pose), MA23 (stand 20/..., walk 100, atk 180, struck 260, die 280, death 0/20/0/100) | stone pose while `STATE_STONE_MODE` (`SM_TURN` shows death frames), `SM_DIGUP` plays death frames (melt) |
| 50 | `TNpcActor` | MA35..MA46 by appr | M5 |
| 54, 55 | `TSmallElfMonster`, `TWarriorElfMonster` | MA28, MA29 | dragon pet |
| 60-64, 70-72 | `TElectronicScolpionMon`, `TBossPigMon`, `TKingOfSculpureKingMon`, `TSkeletonKingMon`, `TBanyaGuardMon` ... | MA33 (0/4/6/200, walk 80/6/4/200, atk 160/6/4/120, crit 340, struck 240, die 260/10/0/200) / MA34 for 63 | bosses of 虹魔/牛魔/黄泉 temples (not yet needed: only 1-2 spawns each except 70 牛魔法师 395) |
| 64-69, 73, 74, 79 | `TGasKuDeGi`, `TSamuraiMon`, `TSkeletonSoldierMon` (66-68), `TSkeletonArcherMon` (69), `TPBOMA1Mon`, `TCatMon` | MA19 | 骷髅 soldiers (765+580+512 spawns): same MA19 table, but classes add attack effects |
| 75..84 | `TStoneMonster` (75, 77), `TSuperiorGuard` (76), `TBanyaGuardMon` (78), `TMineMon` (80), `TAngel` (81), `TFireDragon` (83), `TDragonStatue` (84) | MA39 / MA38 / MA40 / MA42 / MA43 / MA44 / MA45 | 魔龙石碑 (125 spawns) etc. |
| 90 | `TDragonBody` (`HerbActor.pas:104`) | MA30 | dragon body |
| 98 | `TWallStructure` (`HerbActor.pas:84, 565-700`) | MA27 (stand 0/1/7/200, die 0/10/0/120) | castle wall, Appr 901-903 -> `Effect.wil` offsets 168/184/200 (`Actor.pas:1159-1165`); `m_btDir` 0..3 = damage stage (`3 - round(HP/Max*3)`), 4 = broken; `SM_DIGUP` = stage change anim; broken surface = `offset + 8 + dir`; effects `WALLLEFTBROKENEFFECTBASE 224` (Appr 901), `WALLRIGHTBROKENEFFECTBASE 240`. Holds its cell (`m_boHoldPlace`). |
| 99 | `TCastleDoor` (`HerbActor.pas:67, 366-560`) | MA26 (stand 0/1/7/200; attack 56/6/2/500 = OPEN; critical 64/6/2/500 = CLOSE; struck 0/4/4/100; die 24/10/0/120) | Appr 900 -> `Effect.wil` offset 80 (`GetOffset`); `m_btDir` 0..2 = damage stage (closed), >= 3 = open. Marks cell walkability on the client map (`ApplyDoorState`: closed/blocking cells (x,y),(x,y-1),(x,y-2),(x+1,y-1),(x+1,y-2),(x-1,y-1),(x-1,y),(x-1,y+1),(x-2,y); open frees them except 3 cells), death effect `DOORDEATHEFFECTBASE 120`. Name `' '`. |
| other | `TActor` | nil -> draws nothing | RaceImg 101 (fox), 109, 156, 108, 110 etc. have no frame table |

---

## 5. Castle siege (Sabuk) (`Castle.pas`, `CastleManage.pas` is only a config dialog, `ObjMon2.pas:816-1200`, `ObjNpc.pas:405-760, 11212-11556`)

### 5.1 Data and files
- `TCastleManager` (`Castle.pas:1268-1560`): list file `g_Config.sCastleFile` (`.\Castle\List.txt`, GeeM2 content `0`) = one castle DIRECTORY name per line; each castle reads `Castle\<dir>\SabukW.txt` (INI) and `Castle\<dir>\AttackSabukWall.txt`. If the list is empty it creates castle `0` and adds the shop maps `0151..0156` to its war area (`:1344-1372`). One castle only in practice (`GetCastle(0)`).
- `TUserCastle` fields (`:42-100`): `m_sMapName` (castle map, default `'3'`), `m_sName` (default `沙巴克`, `sCASTLENAME`, `M2Share.pas:2089`), `m_sOwnGuild` / `m_MasterGuild`, `m_ChangeDate`, `m_WarDate`, `m_nTotalGold` (treasury, max `nCastleGoldMax` 10,000,000), `m_nTodayIncome` (cap `nCastleOneDayGold` 2,000,000/day), `m_nTechLevel`/`m_nPower` (unused), `m_sHomeMap/X/Y` (default `'3'` (644,290)), `m_nWarRangeX/Y` (100,100), `m_sPalaceMap` (`'0150'`), `m_sSecretMap` (`'D701'`), `m_nPalaceDoorX/Y` (631,274).
- `SabukW.txt` (`LoadConfig` `:321-423`, `SaveConfigFile` `:424-539`): `[Setup]` `CastleName OwnGuild ChangeDate WarDate IncomeToday TotalGold TodayIncome TechLevel Power`; `[Defense]` `CastleMapList CastleMap CastleHomeMap CastleHomeX/Y CastleWarRangeX/Y CastlePlaceMap CastleSecretMap CastlePalaceDoorX/Y MainDoorX/Y/Name/Open/HP`, `LeftWall/CenterWall/RightWall X/Y/Name/HP`, `Archer_<1..12>_X/Y/Name/HP`, `Guard_<1..4>_X/Y/Name/HP`. GeeM2's file (`https://raw.githubusercontent.com/cjlaaa/Mir2-GeeM2/HEAD/Castle/0/SabukW.txt`; copy `/tmp/m6r/g/SabukW.txt`): `CastleMap=3`, `MainDoorName=SabukDoor` (672,330) open=1 HP 10000; `LeftWall SabukW1 (624,278)`, `CenterWall SabukW2 (627,278)`, `RightWall SabukW3 (634,271)` HP 5000 each; 12 archer + 4 guard slots with positions (archers e.g. (662,333) (664,331) (666,329) (676,319) (678,317) (681,314) (628,271) (632,267) (670,335) (671,334) (675,330) (676,329); guards (671,334) (675,330) (630,277) (633,274)) all with HP 0 (= not hired). The slot KEYS in the GeeM2 file are Chinese (GBK) not `Archer_n_*` (INFERRED `弓箭手_n_X`, `卫士_n_X`), so the Delphi here would read zeros: port reads its own positions.
- `AttackSabukWall.txt`: lines `<guildName>       "<date>"` (`:540-617`), one per registered attacker (empty in GeeM2).
- Monster defs (GeeM2 `Monster`): `SabukDoor` race 110 RaceImg 99 Appr 900, HP 10000, AC 20/MAC 20; `SabukW1/2/3` race 111 RaceImg 98 Appr 901/902/903, HP 5000, AC 20 MAC 99; archers `弓箭守卫` race 112 RaceImg 45 Appr 71 HP 2000 DC 20-35, speed 500/1200 (`/tmp/geem2.sql:369-373`).
- Map ids: castle map `3` (盟重省 Mon Chong, war area x 545..743, y 191..389 around (644,290)); palace `0150` ("城堡内") with gates at map 3 `(630,274)->0150 (15,19)`, `(631,273)->(16,18)`, `(624,270)->(9,23)`, wall gates `(624,278)->(6,21)`, `(627,278)->(11,22)`, `(634,271)->(19,14)`; return `0150 (15,20)->3 (631,275)`; secret passage `D701`; castle shops `0151..0156` (`/tmp/m2r/geem2/mapinfo.txt:630-660`). The castle official NPC `沙巴克城堡官员` is type 2 on `0150` at (7,16) appr 8 (`/tmp/m5r/Npcs.txt:8`). The Bichon king NPC (guild/siege requests) is on `0122` (11,41) reached from map 0 (346..348,186..188).

### 5.2 Scheduling and war lifecycle (`TUserCastle.Run` `Castle.pas:619-727`, called every tick by `TCastleManager.Run`)
- Registration: king NPC label `@requestcastlewarnow<i>` (`ObjNpc.pas:11388-11431`): player must be a guild chief of a guild that is not the owner, carry the item `g_Config.sZumaPiece` = **祖玛头像** (`M2Share.pas:1633`); `AddAttackerInfo` (`Castle.pas:1220-1235`): fails if already listed; stores `AttackDate = now + nStartCastleWarDays` (**4** days, `M2Share.pas:1754`; the script text claims 2 days); item consumed; script label `~@request_ok`. No fee. List shown by `$LISTOFWAR`, date by `$CASTLEWARDATE` (`ObjNpc.pas:6495-6529`). NOTE: the shipped `国王-0122.txt` `@main` does NOT link to `@requestcastlewar` (only build guild / guild war / help), so in GeeM2 the registration page is unreachable (INFERRED); GM command `@ForcedWallconquestWar` (`ObjBase.pas:12877`, perm 10) starts a war.
- Start: once per calendar day, during hour `nStartCastlewarTime` = **20** (20:00-20:59, `M2Share.pas:1755`), `m_boStartWar` False and not under war: `m_boStartWar := True`; every `AttackWarList` entry whose date is TODAY is moved to `m_AttackGuildList` and `m_boUnderWar := True`; then the master guild is appended to the same list (`:670-695`). If nobody is registered for today, no war. `m_dwStartCastleWarTick`, `m_WarDate` set. Broadcast `'[<castle> 攻城战已经开始]'` (system message to all players via `SendBroadCastMsgExt(msg, t_System)` + `SS_204` to other servers), `MainDoorControl(True)` (door CLOSES). `m_boStartWar` is reset at the date change (`:640-650`).
- During: `m_LeftWall/Center/Right BaseObject.m_boStoneMode := False` (walls attackable); outside war they are forced `True` (unattackable, `:707-724`). Reminder `'[<castle> 攻城战离结束还有10分钟]'` at `dwCastleWarTime - dwShowCastleWarEndMsgTime`.
- Duration: `dwCastleWarTime` = **3 h** (`M2Share.pas:1757`) -> `StopWallconquestWar` (`:864-890`): `m_boUnderWar := False`, `m_AttackGuildList.Clear`, `'[<castle> 攻城战已经结束]'`. (The loop meant to teleport non-owners out of the area iterates an EMPTY list because `GetMapOfRangeHumanCount` is a counter: INFERRED bug, nobody is moved; PK status resets via each player's own `Run` once the war is over.)

### 5.3 Ownership change (`TPlayObject.Run` `ObjBase.pas:6468-6550`, `Castle.pas:802-847`)
Every second for each player standing in the palace map (`m_PEnvir = Castle.m_MapPalace`, i.e. ANY cell of `0150`) while the castle is under war: if the player's guild is NOT the owner, IS in `m_AttackGuildList` (`IsAttackGuild`: listed and `<> m_MasterGuild`), and `CanGetCastle(guild)` -> `GetCastle(guild)`. `CanGetCastle`: `GetTickCount - m_dwStartCastleWarTick > dwGetCastleTime` (**10 min** since war start, `M2Share.pas:1758`) AND every NON-dead player currently in `0150` belongs to that same guild (`PlayObject.m_MyGuild <> Guild` -> fail; allies do NOT count, owners inside block it). `GetCastle`: `m_MasterGuild/m_sOwnGuild` = guild, `m_ChangeDate = now`, save, `RefMemberName` of old+new guild, broadcast `'[<castle> 已被 <guild> 占领]'`, `SS_211`. The war then continues until the 3 h timer (the old owner stays in `m_AttackGuildList`, so it automatically becomes an "attacker" and the new owner a "defender"; `StopWallconquestWar` on `InPalaceGuildCount <= 1` never triggers because the list has >= 2 entries: INFERRED).
- "Castle member" = member of the owner guild only (`IsMember = IsMasterGuild(Cert.m_MyGuild)`, allies excluded). Allies of attackers: `IsAttackAllyGuild`, of the owner: `IsDefenseAllyGuild` (only during war).

### 5.4 Entering the palace and the doors
- Gate maps (map 3 -> `0150`) checked in `EnterAnotherMap` (`ObjBase.pas:20312-20314`): players may enter only if `Castle.CheckInPalace(x, y, player)` (`Castle.pas:936-967`): owner guild member, OR the player stands exactly on a DEAD wall's cell (the wall object's own x,y = the gate tile). So the three wall gates (624,278), (627,278), (634,271) open only after the matching wall is destroyed. 
- The palace door at (631,274) (`m_nPalaceDoorX/Y`, door `Status` linked in `Initialize` `:300-314`): `TBaseObject.OpenDoor` (`ObjBase.pas:17046-17058`) opens it for monsters, for doors that are not the palace door, and for players satisfying `CheckInPalace`.
- Main door `TCastleDoor` (race 110) / walls `TWallStructure` (race 111) (`ObjMon2.pas:997-1200`; both `TGuardUnit` descendants with `m_Castle` set in `Initialize`): door `m_boAnimal False`, `m_boStickMode`, AntiPoison 200 (immune to poison). `Open` (`:1043`): dir 7, `RM_DIGUP`, `m_boOpened`, `m_boStoneMode := True` (invulnerable while open), clears blocking flags (`SetMapXYFlag(0)`); `Close`: dir = `3 - round(HP/MaxHP*3)`, `RM_DIGDOWN`, blocks cells, attackable. Blocking pattern: 9 cells around (x,y): see client list in 4.4. `Die`: cells become walkable (`SetMapXYFlag(2)`) and the body stays (`m_dwDeathTick` refreshed every tick so it is never removed). `Run` sends `RM_TURN` when the damage stage changes. Wall: single cell blocking, `m_boStickMode`, direction = damage stage 0..3 (4 = dead), `RM_DIGUP` on stage change.
- Control via the castle official NPC (owner guild chief only; GM permission >= 3 may click): `@openmaindoor`/`@closemaindoor` (`TUserCastle.MainDoorControl`, `Castle.pas:1136-1148`).

### 5.5 Who attacks whom
- `TGuardUnit.IsProperTarget` castle-bound (`ObjMon2.pas:824-886`): True if it was hit by the target (`m_LastHiter`); True if the castle is under war (everybody); but False for anyone in the owner guild or its allies (and their pets) unless they hit it; False for admin/stone-mode/NPC races 10..49/itself/units of the same castle. (Outside war an archer only shoots players that attacked something of the castle; there is a `bo2B0/m_dw2B4Tick` 2-minute "aggressor" flag, set in `TGuardUnit.Struck` on the guard itself: INFERRED decompile quirk.)
- Player vs player in the war area: `m_boInFreePKArea` (set True every tick for players inside the war area while the castle is under war; False otherwise, `ObjBase.pas:6468-6550`; `InCastleWarArea` = map 3 within (|dx|<100 and |dy|<100) of the castle home, or map `0150`/`D701`/castle list maps `Castle.pas:734-761`). In it: no murder (`ObjBase.pas:20913-20915`), `IsProtectTarget` skips newbie rules, name colour `$DD`; for the owner side: own guild/ally -> `$B4`, listed attacker -> `$45`; attacker side: own/ally -> `$B4`, owner members -> `$45` (`GetCharColor` `:19119-19180`). Client shows '攻城区域' at the top-left when `SM_AREASTATE` bit 4 is set (`RefUserState` `ObjBase.pas:4466-4476`, `DrawScrn.pas:388`; the icon loop `$01 shr i` only ever shows bit 0: client bug).
- Respawn (`UsrEngn.pas:575-590`): a dead non-red player who is a castle member (owner guild) while the castle is under war respawns at the castle home (`m_sHomeMap` map 3, (644 +-4, 290 +-4)); everybody else at their normal home (`m_sHomeMap` of the player). Attackers have no special spawn.

### 5.6 Castle official NPC (`TCastleOfficial`, `ObjNpc.pas:405-760, 11434-11556`)
- Click works only for the owner guild (any member) or GM >= 3; actions only for the owner guild CHIEF (`UserSelect`). Script `Npc_def/沙巴克城堡官员-0150.txt` (GeeM2 `/tmp/m5r/Npc_def/`): `@main` shows `<$CASTLEGOLD>` treasury and `<$TODAYINCOME>`; links `@@withdrawal`, `@@receipts` (text prompts), `@treatdoor` (`@openmaindoor`/`@closemaindoor`, state `<$CASTLEDOORSTATE>` = 毁坏/打开/关闭), `@repaircastle` (`@repairdoornow`, `@repairwallnow1..3`), `@guardcmd` (`@hirearchernow1..12`; `@hireguardnow1..4` is commented out), `@commandorder` (guard rule labels unimplemented: `<$GUARDRULE>` returns '无效').
- Withdraw / deposit (`Castle.pas:1069-1135`): chief of the owner guild; withdraw needs `nGold <= treasury` and `player.gold + nGold <= m_nGoldMax`; deposit needs `nGold <= player.gold` and `treasury + nGold <= 10,000,000`. Result codes: 1 ok, -1 not chief, -2 not enough, -3 limit, -4 bad number (messages in the NPC code).
- Repair: door `nRepairDoorPrice` **2,000,000**, wall `nRepairWallPrice` **500,000**, paid from the TREASURY, only outside war, only when the object is damaged and not struck for 60 s (`m_dwStruckTick`); a dead door/wall is revived with full HP (`Castle.pas:1150-1219`).
- Hire archer/guard: `nHireArcherPrice` / `nHireGuardPrice` **300,000** each from the treasury, only outside war, only if that slot has no live unit; spawns the unit named by the slot (`m_Archer[n].sName`) at the slot's (x,y) with `m_Castle` set and direction 3 (`ObjNpc.pas:619-760`). (Both guard checks use `n10 <= MAX` instead of `<`: off-by-one in index range.)
- Tax: castle shops (`merchant.txt` column 8 = 1, `m_boCastle`; GeeM2 lists 12 under `[沙巴克城堡]`: `1Ame` butcher on map 3 (659,301), shops on `0151..0155`, etc.) credit `nCastleTaxRate` **5%** of each sale/repair/upgrade price to the treasury via `IncRateGold` (`Castle.pas:1022-1068`; `ObjNpc.pas:1186-1194, 1974-1987, 2163-2176, 2465-2472`), capped per day (2,000,000) and in total (10,000,000); `boGetAllNpcTax` (default False) would tax every NPC. Owner-guild members pay `nCastleMemberPriceRate` **80%** (min 60%) of the NPC's price rate (`GetUserPrice` `ObjNpc.pas:1385-1412`). During a siege, castle shops refuse service (`UserSelect` `:1517`) and the merchant disappears (`RM_DISAPPEAR`, `:1643-1648`).

### 5.7 Messages to clients
Only chat/system lines (no dedicated opcode): broadcast `[x 攻城战已经开始]`, `[x 攻城战离结束还有10分钟]`, `[x 已被 y 占领]`, `[x 攻城战已经结束]` (`Castle.pas:633-635, 669-690, 840, 872`), name colour refresh (`SM_USERNAME` / `SM_CHANGENAMECOLOR`), `SM_AREASTATE` (766, `Recog` bitmask: 1 fight zone, 2 safe zone, 4 free-PK/castle war), door/wall `SM_DIGUP/DIGDOWN/STRUCK/DEATH`, and the `@castlename` rename (`TUserCastle.m_sName` ... `RefMemberName`).

---

## 6. Other late-game systems (scope list: file:line, status)
| system | where | status for 1.76 / M6 scope |
|---|---|---|
| Mining | `ObjBase.pas:8820-8845` (`CM_HEAVYHIT` with a weapon whose `StdItem.Shape = 19` (鹤嘴锄/pickaxe) while facing a NON-walkable cell), `PileStones` `:21881-21925`, `MakeMine` `:24351-24420`, `svMain.pas:864-879` (`MakeStoneMines`), `Event.pas:84-94` | In 1.76. Map flag `MINE`/`MINE2` (19 mine maps in GeeM2 `mapinfo`: D401-D416 ...). At start EVERY cell of a MINE map gets a hidden `TStoneMineEvent` with `m_nMineCount = Random(200)`. Each swing: count-1; `Random(nMakeMineHitRate=4)=0` -> hit: a pile event (5 min) on your cell; `Random(nMakeMineRate=12)=0` -> `MakeMine`: `Random(120)`: 1-2 gold ore, 3-20 silver, 21-45 steel(iron), 46-56 black iron (names `sGoldStone` 金矿 ...), dura `3000 + Random(13000)` (+`Random(10000)` 1/20); pickaxe `DoDamageWeapon(Random(15)+5)`; `RM_HEAVYHIT` anim; the client gets `'=DIG'`; when the count is 0 it refills (`m_nAddStoneCount` 0..79) after 10 min. Port after M6 core. |
| Butchering | `CM_BUTCH` `ObjBase.pas:4706`, `ClientGetButchItem` (M2 §3.4 `17460-17499`), `SM_BUTCH` 637 | In 1.76; DEFER (M2 doc recommendation). |
| Item wear / repair | `DoDamageWeapon` `ObjBase.pas:18967-19009` (weapon dura per attack), armour wear in `RecalcAbilitys`/hit code, shop repair M5 §4 | In 1.76; Dura x1000 on the wire (M1/M5). |
| Weapon luck / curse | `GetAttackPower` `ObjBase.pas:2414-2432` (`m_nLuck > 0`: 1/(10-luck) chance of max damage; negative luck: min damage), `MakeWeaponUnlock` `:2390-2411`, murder 1/5 chance (§3.1), item tip sends `btValue[3]/[4]` (`:14933`), `@upgradenow` weapon upgrade `ObjNpc.pas:1034-1190` (`UpgradeWapon`, fee `nUpgradeWeaponPrice`, result item via `@getbackupgnow`) | In 1.76 (luck/curse from the stock client item tip); upgrade is an M5 shop flag (not used by GeeM2 map-0 shops). |
| Refine weapon `@refineweapon` | not found in this source (`grep refine` empty) | Post-1.76 / GeeM2 script feature (extra commands from M5 §3.4). |
| Teacher/master, marriage | server blocks commented out (`ObjBase.pas:10719+`, `:25760-25830`, `IsProperTarget` DEAR/MASTER modes `:21390-21420`; names `m_sMasterName`, `m_sDearName`) | Cut in this fork; stock 1.76 server had them but they are post-core: SKIP. No CM_* for them in `Grobal2.pas`. |
| Mini map | `CM_WANTMINIMAP` 1033 `ObjBase.pas:4836`, `ClientGetMinMap` `:18002-18010`: reply `SM_READMINIMAP_OK` 710 with `Param = m_PEnvir.nMinMap` (from mapinfo `MINIMAP n` field) or `SM_READMINIMAP_FAIL` 711 ('没有可用的小地图。'); client `g_nMiniMapIndex = Param-1` draws `Data\mmap.wil` image (`ClMain.pas:6658-6664`), key `M` (`ClMain.pas:2174`), `g_nViewMinMapLv` zoom; the map->minimap index comes from `MiniMap.txt` (`Envir.pas:145, 777`, `nMinMap`) | In 1.76. Needs `mmap.wil` (check `packages/assets`). Cheap: M6 stretch. |
| Big storage / extra bag pages | `SM_SAVEITEMLIST`, scripts | GeeM2 script extras; skip (M5 §3.4). |
| Friend list / mail | no CM_/SM_ opcodes (`Grobal2.pas` has none) | Post-1.76; SKIP. |
| Day/night | `GetGameTime` `FrnEngn.pas:81-92`: from the REAL clock hour: 5-10 and 16-22 -> `g_nGameTime=1` (day), 11 and 23 -> 2 (dusk), 4 and 15 -> 0 (dawn), 0-3 and 12-14 -> 3 (night) (a 12 h cycle twice a day); `m_btBright = g_nGameTime` pushed with `RM_DAYCHANGING` (`ObjBase.pas:15607, 5724`) -> `SM_DAYCHANGING` 46: `Param = m_btBright`, `Tag = DayBright()` = `1` on DARK maps, `0` when `m_btBright=1`(day) or map flag `DAYLIGHT`, `1` when night(3), else `2` (`ObjBase.pas:4283-4294`); client `g_nDayBright = Param`, `DarkLevel = Tag`, `g_boViewFog = DarkLevel <> 0` (`ClMain.pas:4810-4816`). Also `SM_NEWMAP` carries `cdir` = darkness (`PlayScn.pas:2386-2390`). Script conditions `CHECKTIME`-like use `g_nGameTime` (`ObjNpc.pas:7015-7027`). | In 1.76; cheap server side. |
| Light / fog | client `g_boViewFog` -> `ApplyLightMap` + `DrawFog` (`PlayScn.pas:1104-1470`; fog is skipped when `g_boForceNotViewFog`); light radius per actor `m_nChrLight` (`SM_CHANGELIGHT` 654, `Param = light`, `ClMain.pas:4624`); the right-hand slot item (candle/torch, `StdItem.Source = 0`, shape gives light) burns 1 dura per `dwDecLightItemDrugTime` (500 ms) when `boDecLampDura`, `UseLamp` `ObjBase.pas:15825-15868`; at 0 it is deleted, `m_nLight := 0`, `SM_LAMPCHANGEDURA` 655 (`Recog = dura`) every 1000 dura step | In 1.76. Needs fog shader on the web client. |
| Area state HUD | `SM_AREASTATE` 766 | trivial. |

---

## 7. Open questions / uncertain
1. Name format over heads: this fork shows NO guild/rank (`GetShowName` stripped `ObjBase.pas:25761`). The stock 1.76 format `name\guild[rank]` is in a commented block. Decide for the port (recommend stock). Castle-owner format `(<castle>)<guild>[<rank>]`.
2. War persistence bug (Q1.2): war time after load = 0. Decide to persist remaining ms properly.
3. `PKLevel > 2` vs red name `>= 2` for equipment drop rate (`ObjBase.pas:15526`): looks like an original off-by-one; the red-name 1/15 rate applies from 300 points. Bag scatter uses `>= 2`.
4. Killing a non-flagged red name counts as murder (`IsGoodKilling` only checks the flag). Confirm against 1.76 behaviour (INFERRED).
5. Deal limits: server 12 vs client 10 slots; `boCanNotGetBackDeal` default True (changes a classic behaviour: classic Mir allows removing items before confirming). Decide. Deals are cancelled by periodic auto-save (`DealCancelA`): probably unwanted.
6. Castle: the GeeM2 `SabukW.txt` keys for guards/archers are Chinese (mojibake in the repo file) vs `Archer_n_*` in this Delphi; default slot name `'Archer'` is not a monster. For the port use `弓箭守卫` (race 112, `/tmp/geem2.sql:373`) and the positions above.
7. Siege registration is unreachable in the shipped king script (no `@requestcastlewar` link in `@main`, 2 days in text vs `nStartCastleWarDays = 4`). Port: add the link, use 2 or 4 days (needs decision), time 20:00.
8. The palace is `0150` and the walls double as gate tiles; whether `0150` is entered for the throne-room win is "any cell of 0150" (no throne tile).
9. `TGuardUnit.Struck`/`bo2B0` flag semantics (sets the guard's own flag) look like a decompile artefact; the effective outside-war rule is "shoot those who hit the castle units / 112 attackers".
10. Race table gaps: races 129, 135-137, 144, 145, 150, 156, 207 and the `ObjMon3.pas` classes (130-134, 200-215) were not read in detail and are not needed for 1.76 content except race 156 (GeeM2-only custom "南蛮" map 3193 spawns: no class on this M2: skip) and `魔龙石碑` (207, 125 spawns: no class: skip or implement as stationary target).
11. Client actor details (effects drawn by `TSkeletonOma.CalcActorFrame`, `TGasKuDeGi`, `TCentipedeKingMon.LoadEffect`, boss actors 60-84): only the frame tables and message flow were extracted, not the per-class effect image indices. Needed before drawing zombies' lightning, centipede poison cloud, dragons.
12. Guild `Aurae/Stability/BuildPoint/Flourishing/ChiefItemCount` and `GuildBase` team-fight (`FIGHT3` maps `F001..F008`) are not needed for 1.76 core; skipped.
13. `IsProperFriend` rules for heal/buff targets by mode were not read (`ObjBase.pas:24091`).
14. Hotkey letters (`G` guild, `W` deal, `M` minimap, `Ctrl-H` attack mode) come from `ClMain.pas:2070-2200` and may be customised by `g_Config`.

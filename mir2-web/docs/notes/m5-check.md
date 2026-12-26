# M5 check (towns)

Screenshots: `/tmp/mir2-m5-shots/` (not in git; the art belongs to Wemade/Actoz/Shanda)

## Done when (spec section 10)

| Item | Covered by |
|---|---|
| NPC actors, `npc.wil` sprites and invulnerability | `frames.test.ts`, `monsterActor.test.ts`, `monsterSprite.test.ts`, `npc.test.ts`, `server.m5.test.ts`, `m5.spec.ts` |
| NPC script parser, quest flags and runner (`@main`, `@exit`, `CLOSE`, `#IF/#ACT/#ELSESAY`) | `npcScript.test.ts`, `scriptRunner.test.ts`, `gameData.test.ts`, `scripts:check` (`99.5%` town non-hero, `89.6%` all 480 scripts) |
| Merchant shops (`@buy`, `@sell`, detail list, `+10%` refill base and `%rate` discount) | `shop.test.ts`, `m5Bodies.test.ts`, `merchant.test.ts`, `merchantDlg.test.ts`, `menuDlg.test.ts`, `server.m5.test.ts`, `m5.spec.ts` (`青铜剑`, `基本剑术` at 440 gold) |
| Repair (`@repair` with duraMax shrink + `[~@repair]`) and special repair (`@s_repair`, `3x` cost, full duraMax) | `shop.test.ts`, `merchant.test.ts`, `sellDlg.test.ts`, `server.m5.test.ts`, `m5.spec.ts` |
| Warehouse storage (`@storage`, `@getback`, `PLACE_STORAGE = 2`, 39-slot limit, persistence) | `database.test.ts`, `merchant.test.ts`, `menuDlg.test.ts`, `sellDlg.test.ts`, `server.m5.test.ts`, `m5.spec.ts` |
| `StdMode 31` (`AniCount = 0`) 6-item bundle unbinding | `mapInfo.test.ts`, `gameData.test.ts`, `consume.test.ts`, `inventory.test.ts`, `server.m5.test.ts`, `m5.spec.ts` (`金创药(小)包`) |
| `MapInfo.txt` map gates, indoor maps (`0132, 0138, 0140, 0141, 0102..0106, 0108`), `objects2`/`objects3` and `PlayScene.swapMap` | `mapInfo.test.ts`, `archive.test.ts`, `actions.test.ts`, `monster.test.ts`, `assets:scan-map`, `server.m5.test.ts`, `m5.spec.ts` |
| Chat (`CM_SAY`, `/name` whisper, `!` shout, `@AllowMsg`, `!!` group chat, 200-line scrolling board, 4s overhead bubbles, 3s anti-flood) | `chat.test.ts`, `chatInput.test.ts`, `statusBar.test.ts`, `actor.test.ts`, `actorSprite.test.ts`, `palette.test.ts`, `server.m5.test.ts`, `m5.spec.ts` |
| Group formation, `S` key `DGroupDlg`, member cap (11), 2D `12`-cell `1.3x` shared XP and drop pickup | `shop.test.ts`, `group.test.ts`, `death.test.ts`, `drops.test.ts`, `groupWindow.test.ts`, `server.m5.test.ts`, `m5.spec.ts` |

## Decisions and review fixes

- Decisions and Delphi references are documented in [2026-11-17-m5-towns.md](file:///Users/yinyi/tmp/mir2-web/docs/superpowers/plans/2026-11-17-m5-towns.md).
- Libraries `npc` and `objects2` extract from `Legend of mirt/data/` (higher frame counts than `Legend of mir/data/`), while `objects3` keeps `Legend of mir/data/`.
- Shop pricing matches `ObjNpc.pas:821`: `[goods]` stock refills use `refillBasePrice = bankersRound(std.price * 1.1)` (`440` for `基本剑术` at `%80` bookstore rate), while sell offers halve `sellBase` without `%rate`.
- Group XP multiplier uses Delphi `GROUP_EXP_BONUS` `[1, 1.2, 1.3, ...]` (`2` qualified nearby members within `|dx| <= 12 && |dy| <= 12` multiply base exp by `1.3x`).
- Gate transitions hot-swap the map in place via `PlayScene.swapMap` so `inv`, `ability`, `gold`, `magics`, `hud.group`, and chat history stay intact.
- `Hud` and `PlayScene` synchronize `DItemBag` position (`BAG_MERCHANT_POS` `(475, 0)` on `SM_MERCHANTSAY` and `BAG_DEFAULT_POS` `(0, 0)` on merchant dialog close) immediately rather than waiting for the next animation frame.

## Run of 2026-11-17

```text
> typecheck
> tsc -p tsconfig.json

OK   chrsel        618 frames
OK   dnitems      6472 frames
OK   hair2       19200 frames
OK   hum         14400 frames
OK   items        7964 frames
OK   magic        4010 frames
OK   magic2       1218 frames
OK   magicon       836 frames
OK   mon1         1086 frames
OK   mon11        1440 frames
OK   mon17        2617 frames
OK   mon18        1630 frames
OK   mon3         3690 frames
OK   mon4         3670 frames
OK   npc          4850 frames
OK   objects      9999 frames
OK   objects2    10024 frames
OK   objects3     9229 frames
OK   objects4    10062 frames
OK   objects6     7751 frames
OK   prguse       1786 frames
OK   prguse2       761 frames
OK   prguse3       766 frames
OK   smtiles      1276 frames
OK   stateitem    7964 frames
OK   tiles       31775 frames
OK   weapon      45600 frames

assets:scan-map: 16 checks OK across 11 maps (0, 0132, 0138, 0140, 0141, 0102..0106, 0108)
data:check: 378 monsters, 684 items, 3402 mongen lines, spawn lines 57, skipped 32
ALL scripts     : 480 files, 6490 command lines, 5816 supported (89.6%)
TOWN non-hero   : 35 files, 389 command lines, 387 supported (99.5%)

 Test Files  99 passed (99)
      Tests  599 passed (599)

Playwright e2e (MIR2_PORT=7010 MIR2_WEB_PORT=5274 npm run e2e):
  17 passed (2.4m)
```

## Visual check (screenshots from the e2e run)

| Screenshot | Shows | Result |
|---|---|---|
| `m5-merchant-buy.png` | `铁匠铺老板` `DMerchantDlg`, detail `DMenuDlg` with `青铜剑` rows, shifted `DItemBag` at `(475, 0)` | OK |
| `m5-repair.png` | `DSellDlg` in `修理:` mode, `DMerchantDlg` `[~@repair]` reply (`看起来修好了`), restored `青铜剑` in bag | OK |
| `m5-indoor-0140.png` | Indoor warehouse `0140` (`objects2` + `objects3`), `仓库保管员` NPC sprite, `DSellDlg` `保管物品:` mode | OK |
| `m5-chat-bubble.png` | Two players in Border Village with `hello mir2 town` overhead bubble (`4s`) and coloured chat log lines | OK |
| `m5-group-dlg.png` | `DGroupDlg` showing group members (`ChatA*`, `ChatB*`), `@AllowGroup`, and yellow overhead whisper | OK |

# M6 Checks, Visual Verification, and Decisions

Date: 2026-11-18
Branch: `m6-late-game` (`f110212`..`e0356da`)

## What M6 delivers

1. **Assets, maps, and monsters**: `assets:check` validates all `40` converted `.wzl` libraries (`chrsel`, `dnitems`, `effect`, `hair2`, `hum`, `items`, `magic`, `magic2`, `magicon`, `mmap`, `mon1`–`mon11`, `mon16`–`mon18`, `mon23`, `npc`, `objects`, `objects2`–`objects7`, `prguse`, `prguse2`, `prguse3`, `smtiles`, `stateitem`, `tiles`, `weapon`) with `0` decode errors, `27` `.map` files (`0`, `3`, `0102`–`0106`, `0108`, `0122`, `0132`, `0138`, `0140`–`0141`, `0150`–`0156`, `D001`, `D022`, `D024`, `D401`, `D501`, `D515`, `D701`), and `127` `.ogg` sound files. `monsterAi.ts` implements remaining 1.76 monster, guard, boss, summon-morph, and Sabuk structure races (`11`, `12`, `55`, `90`–`96`, `100`–`107`, `110`–`117`).
2. **Guilds and King NPC (`0122`)**: Create guilds at King `0122` (`@@buildguildnow`, `1,000,000` gold + `沃玛号角`), open Guild dialog (`G`) with notice & `#rankNo <rankName>` rank editor, invite/kick members within 2 tiles (`CM_GUILDADDMEMBER` / `SM_GUILDADDMEMBER_*`), declare guild war (`3` hours), form/break alliances, and chat with `!~`.
3. **Face-to-face trade**: `CM_DEALTRY` (`W`) opens `DDealDlg` when two living players stand adjacent and face each other, escrows up to 10 items plus gold atomically, and enforces the `1000 ms` `DEAL_OK_DELAY_MS` lock after any change.
4. **PK, attack modes, and safe zones**: `@AttackMode` / `Ctrl+H` cycles all 5 attack modes (`HAM_ALL`..`HAM_PKATTACK`), town `StartPoint` rings and `SAFE` map flags gate `SM_AREASTATE` and top-right safe icon, `pkFlag` marks aggressors for `60 s` (`NAME_COLOR_PK_FLAG`), murders add `+100` PK points (`0xf9` red name at `200`, weapon curse chance, full bag scatter on red death, respawn at `RedHome` `3 (845, 674)`), and `SM_CHANGENAMECOLOR` / `SM_USERNAME` evaluate per observer (`pk.ts`).
5. **Minimap and D401 mining**: `M` cycles the top-right `120x120` `mmap` radar (`hidden` -> semi-transparent -> opaque) with player, group, and NPC dots (`SM_READMINIMAP_OK`). Equipping `鹤嘴锄` (`Shape 19`) in `MINE` maps (`D401`) strikes adjacent blocked rock cells to spawn `ET_PILESTONES`, wear pickaxe durability, and mine ores (`铜矿`, `铁矿`, `银矿`, `金矿`, `黑铁矿石`).
6. **Sabuk Castle siege & production HTTP**: `SabukDoor` (`race 110`) and `SabukW1`..`SabukW3` (`race 111`) dynamically block and unblock `WalkGrid` cells on open/close/breach; empty `0150` palace occupation transfers castle ownership with `(沙巴克)` nameplate prefix, 80% member shop discount, 5% shop tax, and `沙巴克城堡官员` treasury/door/repair/guard menus. HTTP server serves `packages/client/dist/` and `/assets/*` alongside `/ws` WebSocket.

## Verification fixes and key decisions (Step 8)

- **Synchronous `lastHiter` on lethal hits (`packages/server/src/game/attack.ts`, `monsterAi.ts`)**: `directAttack`, `hit`, `applyPhysicalHit`, and `applyMagicHit` now call `setLastHiter(attacker, now)` immediately when `power > 0` before `struckDamage`, so one-shot lethal blows resolved in `baseRun` before the `200 ms`/`500 ms` `deliverStruck` callback always credit `pkDie` (`pk.test.ts` regression test added).
- **Group kill E2E tolerance (`e2e/m5.spec.ts`)**: Reduced the spawned wandering deer `鹿` (`race 52`) HP from `20` to `3` with up to `15` attempts so level-1 `CharA` reliably lands the killing blow even after M6 added flee-when-struck animal AI.
- **Guild nameplate, siege NPC, and persistence rules (`pk.ts`, `castle.ts`, `world.ts`)**: `actorShowNameFor` formats `name\guild[rank]` and `(<castle>)` prefix per M2 stock rules; `CastleManager.npcRenderMain` appends `<申请攻城战./@requestcastlewar>` to King NPC `@main`; `World.snapshot` preserves escrowed trade items and gold across disconnects; `dropUseItemsOnDeath` honors `killByMonstDropUseItem`.

## Full verification gate

Ran after the final edit (`e0356da`):

```sh
npm run typecheck && npm run build && npm run assets:check && npm run assets:scan-map && npm run data:check && npm run scripts:check && npm test && MIR2_PORT=7010 MIR2_WEB_PORT=5274 npm run e2e
```

Results (exit code `0`, `0` failed, `0` skipped):

- `typecheck`: `tsc -p tsconfig.json` passed.
- `build`: Vite built `@mir2/client` (`797` modules, `3.94 s`).
- `assets:check`: `40` libraries passed (`0` decode errors).
- `assets:scan-map`: all map `objects*` / `tiles` / `smtiles` ranges verified.
- `data:check`: `378` monsters, `684` items, `3402` mongen lines, `53` MonItems files, exp table to level `1000`; `223` spawn lines, `4` skipped (`幻影寒虎`, `RaceImg 101`).
- `scripts:check`: `480` script files (`5816/6490` lines supported, `89.6%`); town non-hero `62` files (`700/703` lines supported, `99.6%`).
- `test`: `Test Files 111 passed (111)`, `Tests 650 passed (650)` (`13.55 s`).
- `e2e`: `21 passed (2.9m)` across `e2e/m0.spec.ts`..`e2e/m6.spec.ts` (`m6` 4/4 in `5.7 s`, `13.9 s`, `45.4 s`, `9.2 s`).

## Visual check (screenshots from M6 e2e run)

| Screenshot | Shows | Result |
|---|---|---|
| `01-guild-dialog.png` | `行会` window in King Palace `0122` (`霸主3512`), guild notice creation, `!~` green guild chat line | OK |
| `02-deal-trade.png` | `DDealDlg` trade boxes on map `0`, `修罗` in local slot, `12,345` gold in remote slot, guild nameplates | OK |
| `03-mengzhong-minimap.png` | Mengzhong map `3`, `[攻击模式: 全体攻击]`, `安全` indicator, `120x120` `mmap` radar with player/NPC dots | OK |
| `04-mining-d401.png` | Cavern map `D401`, equipped `鹤嘴锄`, `铜矿` ore inside open bag (`F9`) | OK |
| `05-sabuk-gate.png` | Sabuk Castle gate `SabukDoor` (`effect[80]`), `攻城区域` label, green guild title, siege broadcast banner | OK |
| `06-sabuk-palace-captured.png` | Sabuk Palace `0150`, `沙巴克城堡官员` NPC menu (`取回资金`..`门卫的命令`), `[沙巴克 已被 攻城4019 占领]` | OK |

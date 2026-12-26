# M8 check (full 比奇, 沃玛森林, 毒蛇山谷, 盟重 and their dungeons)

Date: 2026-11-18
Branch: `m8-regions` (from `m7-release`)
Plan: `tasks/todo.md`

## Gate

```bash
npm run typecheck && npm run build && npm run assets:check && npm run assets:scan-map && npm run data:check && npm run scripts:check && npm test && MIR2_PORT=7010 MIR2_WEB_PORT=5274 npm run e2e
```

| Check | Result |
|---|---|
| Static checks (typecheck, build, assets, scan-map, data, scripts) | pass; scan-map has 2 warnings (below) |
| Unit and sim tests | 116 files, 696 tests, all pass |
| Playwright | 26 tests (24 before M8, plus 2 in `e2e/m8.spec.ts`). Run 1: 24 pass, 2 time out (m5 chat/group, m6 safe zone; both pass alone; the run took 6.4 min against 2.7–4.2 min). Runs 2 and 3: 26 of 26 pass. |

## Maps

`CLIENT_MAPS` has 200 maps (27 before): every MapInfo map that gates reach from `0` 比奇省, `1` 沃玛森林, `2`
毒蛇山谷 and `3` 盟重省, plus their no-gate copies (`0162`, `01132`–`01152`, `D032`–`D053`).

- `1` 沃玛森林 is in: map `0` has gates to it (`0 324,34 -> 1`), and it leads to 沃玛寺庙.
- Provinces have no gates between them except `0 -> 1` and `1 -> 11`. Players travel with the 传送员 NPC scripts
  (`mapmove`). A gate or teleport to a map that is not shipped (for example `11` 白日门) does nothing.
- Out: GeeM2-only maps `dygw`, `hsdk*`, `ygfx*`, `fox*`. Their cells use `objects8`–`objects256`; the Shanda client
  has `objects`–`objects51` only. `FOX01.map` is upper case in the GeeM2 repo.
- All 200 map files come from the GeeM2 repo. Art: 190 maps have no empty tile or object frame; 10 maps have some, each
  under 2 % of cells.

## Art

| Item | Result |
|---|---|
| New libraries | `mon12` (野猪, 蜘蛛), `mon13` (钳虫), `mon14` (蝎蛇), `mon15` (触龙神). Every Shanda folder has partial copies; the default folder decodes the most (mon12 1303/3610, mon13 112/1344, mon14 150/780, mon15 34/3269; "The return of Legend" mon13 123, others 0). |
| Frames per monster | 野猪, 蜘蛛, 蝎蛇, 钳虫: stand, walk, attack complete; die and struck partly empty. 邪恶钳虫 stand 14/32 only, 触龙神 about a third of its frames. |
| Missing frames | `MonsterSprite` keeps the last frame of the same library when a frame is empty (the archive files are partial downloads). Before, the monster disappeared for that frame; now a corpse stays on its last die frame. |
| btArea 255 (`E702`, `R001`) | `objectLibName` follows `GetObjs` (MShare.pas:174, 789): an area outside 0..14 uses `Objects`. |
| Index past the end | `D505` smtiles 32767 (2 cells), `D714` objects3 9799 (4 cells). Delphi draws nothing (`Images[n] = nil`), the client too. `assets:scan-map` now prints WARN for a short library and fails only for a missing one. |
| Minimap | 70 maps have a `MiniMap.txt` entry; all 70 frames decode. The other 130 (shops, rooms, mazes) have no entry, as in Delphi. |
| Sounds | `assets:sounds` takes the monster appearances from `mongen.txt` + GEEM2.db for all client maps (71 appearances) plus the summons, not a fixed M2 list. 360 sound files (127 before), 4.5 MB. |

## Monsters

- 2,114 spawn lines, 27,599 monsters, 110 kinds; all races are ported.
- Skipped, as in Delphi: 红野猪3 and 黑野猪3 (not in the GeeM2 Monster table, 50 lines), 幻影寒虎 (RaceImg 101) and
  祖玛击雷将 (RaceImg 100). The Delphi 1.76 client has no frame table for RaceImg 100 or 101 (`Actor.pas`
  GetRaceByPM).
- Server load (no players, all 200 maps): start 2 s, about 250–320 MB, 7–9 % of one CPU core.

## NPC scripts

`scripts:check` on the client maps: 120 files, 1695 command lines, 98.6 % supported. All unsupported commands are
GeeM2 extensions (non-Delphi).

## Screenshots

In `/tmp/mir2-m8-shots/` (not in git): `hop-D001-D002`, `hop-D002-D003`, `hop-1-D021`, `hop-D022-D023`,
`hop-2-D421`, `hop-0157-D501`, `hop-D501-D502`, `new-monsters`.

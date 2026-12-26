# M10 check (Korean art source; 苍月岛 town, 牛魔寺庙, 魔龙城)

Date: 2026-11-19
Branch: `m10-regions` (from `m9-regions`)

## Gate

| Check | Result |
|---|---|
| Static checks (typecheck, assets, scan-map, data, scripts) | pass; scan-map warnings only for the old stray cells (D505, D714, D10062) |
| Unit and sim tests | 130 files, 766 tests, all pass |
| Playwright | 35 tests, all pass (3.7 min); `e2e/m10.spec.ts` has 4 tests (below) |

`e2e/m10.spec.ts`:

- 海边老人 (map 0) sails to 苍月岛 (`mapmove 5 110 360`); 远古比奇传送石 (map 5, level 40) sends to 魔龙城 (`6 76 249`).
- 6 gate hops: 5 → D2070, D2070 → D2071, D2078 → D2079, 6 → B357, B357 → GA1, 6 → 61.
- The gate D003 → D2053 (尸魔洞, not shipped) leaves the character on D003.
- 牛魔王, 牛魔法师, 魔龙教主 and a merged 天狼蜘蛛 drawn (screenshots).

## Art source: the Korean (Wemade) client

- Download: `Korea Client.rar` (4,168,380,026 bytes, mirfiles.com), resumable like the Shanda RAR. `assets:fetch`
  extracts only `Data/<lib>.wil` + `.WIX` into `packages/assets/source/korea/` (git-ignored).
- Format ("new WeMade", Crystal `WeMadeLibrary.cs` type 2): `.wix` offsets from byte 52; frame = int16 w, h, offX,
  offY, 4 unused bytes, int32 size, flag byte (8 = raw deflate), 5 unused bytes, then RGB565 rows bottom-up; black is
  transparent. `packages/assets/src/wil.ts`.
- Checked against Shanda frames (6 libraries): same transparency mask on 99.98–100 % of pixels, colours within
  1.3–2.0 / 255, 0 decode errors. Tiles: some Korean tiles have other draw offsets or are 4x1 stubs; this does not
  matter, because the merge takes a Korean frame only where Shanda has none, and tiles do not use the offsets.
- Merge (`sourceLibrary.ts`): 24 libraries take the Shanda frame, else the Korean frame (tiles, smtiles,
  objects–objects7, mon1, mon3–5, mon7–10, mon12–14, mon16–18, mon23). Not merged (the Korean art differs in parts):
  mon2, mon6, mon11, mon15. Korean only: objects8, objects9, objects10, mon21, mon22.
- All converted libraries: 0 decode errors; `assets:check` passes.
- Side effect on shipped regions: frames that were empty in Shanda (for example some spider and 蝎子 hurt / die
  frames) now draw.

## Maps

`CLIENT_MAPS` has 277 maps (244 before): 苍月岛 town `5` and shops B351–B356; 牛魔寺庙 D2070–D2079 (with the no-gate
copies D2074, D2077); 魔龙城 `6`, 61–66, 611–613, 621, 622, 631, 632, GA1, B357.

- Minimaps: every big map has one. Shops, D2079 and GA1 have none (the client shows `没有可用的小地图。`).
- Monsters: every 牛魔 (mon21) and 魔龙 (mon22) kind has 100 % of its frames. Partial, as before M10: 食人花 (mon2)
  and 触龙神 (mon15).
- Not spawned: 恶灵僵尸 / 恶灵尸王 (Appr 142, 143; no client has their art; `NO_ART_APPRS`), 魔龙石碑 (race 207 not
  ported), 幻影寒虎 (RaceImg 101, no Delphi frame table).
- Sounds: 471 files (71 new). Ids 943 and 1503 are not in the archive (as before).
- NPC scripts on client maps: 165 files, 98.1 % supported.

## Server: no move into an unshipped map

The server loads every GeeM2 map, so a gate into a map that the client does not have (D003 → D2053 before M10) sent the
client to a map without a file. `World.spaceMove` now refuses a move into a map that is not in `CLIENT_MAPS`
(`WorldOptions.clientMaps`; MapInfo file aliases resolved) and logs it. Not Delphi: Delphi has every map.

## Not shipped

尸魔洞 D2051–D2053 and 骨魔洞 D2061–D2067: their 骷髅 / 恶灵 monsters (mon15 frames 720+) are in neither client.

## Screenshots

`/tmp/mir2-m10-shots/` (not in git).

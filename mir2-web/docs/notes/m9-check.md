# M9 check (白日门, 丛林迷宫 / 赤月峡谷, 封魔谷)

Date: 2026-11-18
Branch: `m9-regions` (from `m8-regions`)

## Gate

| Check | Result |
|---|---|
| Static checks (typecheck, build, assets, scan-map, data, scripts) | pass; scan-map warnings only for stray cells (below) |
| Unit and sim tests | 122 files, 721 tests, all pass |
| Playwright | 27 tests, all pass (3.0 min); `e2e/m9.spec.ts` walks 6 gates (1 → 11, 11 → 1001, 11 → 12, 12 → D10011, 4 → D2001, D2001 → D2002) |

## Maps

`CLIENT_MAPS` has 244 maps (200 before): region `11` 白日门 (10), `12` 丛林迷宫 / 赤月峡谷 (12, plus the no-gate copy
`D10071`), `4` 封魔谷 (21). The 传送员 teleports to 白日门 and 封魔谷 now work.

- No new art library. Map art: under 2 % empty object frames on every new map.
- Stray tile indexes 32764–32766 (5–73 cells on `11`, `4`, `D10031`) and smtiles 32767 on `D10062`: Delphi draws
  nothing for an index past the end; scan-map warns.
- Monsters: 534 new spawn lines; all monster art is in libraries already converted. Coverage: 白日门 100 % good,
  赤月 95 % (幻影蜘蛛 partial, 血僵尸 no art), 封魔谷 84 % (封魔尸王, 封魔邪恶钳虫 partial). Skipped: 神石毒魔蛛
  (RaceImg 101, no Delphi frame table).
- NPC scripts on client maps: 143 files, 98.7 % supported (the rest are GeeM2 extensions).
- Sounds: 400 files (360 before).

## Not shipped: 苍月岛 (5) and 魔龙城 (6)

The archive art is too partial (frame-by-frame merge of all 5 Shanda folders gives nothing more):

| Region | Problem |
|---|---|
| 苍月岛 | 43 % of spawned monsters have no art (骷髅 / 恶灵 families, mon15), 29 % partial (牛魔, mon21); dungeon walls 2–12 % empty |
| 魔龙城 | 魔龙宫殿 (GA1) and 魔龙军营 (B357) 100 % empty object art (objects9/objects10); main troops (mon22) 13–25 % walk, 0 % attack |

## Fix found on the way: the own character behind map objects

PlayScn.pas:1361-1385 draws the own character again after the map objects with DrawChr(blend = TRUE) (DrawBlend
mode 0 = Color256Mix, 50 %), then the focused creature and the spell target, unless invisible (STATE_TRANSPARENT).
The client did not, so walls, roofs and cave edges hid the player (seen on D421, D501, 白日门, 崎路). `GhostLayer`
now draws these see-through copies above `MapRenderer.objects` (self and focus; the client has no spell target).

## Screenshots

`/tmp/mir2-m9-shots/` (not in git).

# M0 UI check (risk R1)

Date: 2026-11-14
Screenshots: `/tmp/mir2-m0-shots/` (not in git; the art belongs to Wemade/Actoz/Shanda)

## Results

| Item | Frame | Matches 1.76? | Notes |
|---|---|---|---|
| Login background | chrsel 22 | yes | Classic stone gate with two lamps, 800×600 |
| Character select background | prguse 65 | yes | Classic two-slot layout. Labels are Chinese (Shanda client), which fits the Chinese GeeM2 data |
| Bottom bar 800×600 | prguse 1 | mostly | 800×251. Layout, HP/MP orb, belt slots and buttons are classic. The chat area is white in this file; 1.76 shows a dark, see-through chat area. M1 draws a dark, half-transparent box over that area |
| Map 0 Bichon (289,618) | tiles, smtiles, objects | yes | Tiles fill the screen without gaps. Buildings stand on the ground. Lamps glow (additive blend) and animate. No cell shift seen |
| Map 0 (327,272) | objects4 | yes | objects4 frames sit correctly |
| Actors | hum, mon3 | yes | Human dress 0 and 1, stand and walk, 8 directions. Skeleton (appearance 20) needs table MA14 (RaceImg 14), not MA10 |

## Conversion report

All 10 libraries: 0 decode errors.

```
OK   chrsel        618 frames
OK   hum         14400 frames
OK   mon3         3690 frames
OK   objects      9999 frames
OK   objects4    10062 frames
OK   prguse       1786 frames
OK   prguse2       761 frames
OK   prguse3       766 frames
OK   smtiles      1276 frames
OK   tiles       31775 frames
```

Findings during conversion:

- `Legend of mir/data/objects.wzl` (2023) does not match `Objects.wzx` (2021): 5823 of 9999 frames failed. The matching pair from `Legend of mirt/data/` (2020) decodes with 0 errors. `LIBRARY_PREFIX_OVERRIDES` in `packages/assets/src/archive.ts` takes `objects` from there.
- The archive holds five client folders: `Legend of mir`, `Legend of mirt`, `The return of Legend`, `The sec of Legend`, `story of the legend`. If another library has a mismatched pair, check these folders first.
- The mirfiles server closes the download about every 80 MB. The fetch tool retries in a loop.

## Decision on R1

Chosen: **A: keep the Shanda UI libraries.**

Reason: the login screen, the character select screen and the bottom bar have the classic 1.76 layout and art. The only difference seen is the white chat area in `prguse 1`, which the client can cover.

This decision was made by the agent while the user had asked for continuous work. The user can change it to B (WeMade 1.4/1.9 `Prguse*.wil`, which needs a `.wil` decoder).

## Notes for M1

- Map draw offsets (risk R4): no shift between tiles and objects seen with the Crystal world convention. M1 still ports the exact Delphi camera math for the player-centred view.
- Monster frame tables depend on `RaceImg` from the GeeM2 `Monster` table (`Actor.pas:826-851` `GetRaceByPM`), not on the appearance number.
- Libraries not converted yet (for example `objects6` in map 0) are treated as empty by the map view. M1 converts all `objects*`, `tiles*` and `smtiles*` libraries that map 0 uses.
- The dev server uses port 5273 (5173 is taken on this machine).

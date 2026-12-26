# M1 check (walk around)

Screenshots: `/tmp/mir2-m1-shots/` (not in git; the art belongs to Wemade/Actoz/Shanda)

## Done when (spec section 10)

| Item | Covered by |
|---|---|
| Log in (new account + login) | e2e `two players ...`; `session.test.ts` |
| Create character | e2e; `session.test.ts` |
| Walk and run on map 0 | e2e (left-click walk, right-button run); `actions.test.ts`, `world.test.ts` |
| Correct layers and animation | `shift.test.ts`, `weaponOrder.test.ts`, `humanActor.test.ts`, `camera.test.ts`, `cellLayers.test.ts`; screenshots |
| Two browsers see each other | e2e; `server.test.ts` (simulation with two WebSocket clients) |

## Decisions

- Hair: feature hair byte = style index (0 = none); library `hair2` from `Legend of mirt` (Shanda `hair.wzl` is an empty stub); creation offers styles 3..10.
- Intervals: walk 400 ms, run 400 ms, turn 100 ms (GeeM2 `!setup.txt:998-1000`).
- SmTiles are drawn 32 px lower than tiles (`PlayScn.pas:555` vs `581`). Visual check: `map-302-614-mid-offset-32.png`.
- Custom idents: `SM_ACTION_GOOD` 60001, `SM_ACTION_FAIL` 60002.
- Server maps: `packages/assets/source/geem2/Map/`; database: `data/mir2.sqlite`.

## Review fixes after the plan

- WebSocket `maxPayload` 64 KiB; per-player action queue capped at 32.
- Ghost actors: each player has a `known` set (ids its client was told about). `leave()` and the 1 s scan send `SM_DISAPPEAR` for every known id that left range.
- Per-player and per-session error isolation in the tick, flush and close paths.

## Run of 2026-11-14

```
      Tests  164 passed (164)
   Start at  05:01:45
   Duration  1.72s (transform 377ms, setup 0ms, collect 1.15s, tests 2.16s, environment 3ms, prepare 1.57s)

typecheck-ok
OK   chrsel        618 frames
OK   hair2       19200 frames
OK   hum         14400 frames
OK   mon3         3690 frames
OK   objects      9999 frames
OK   objects4    10062 frames
OK   objects6     7751 frames
OK   prguse       1786 frames
OK   prguse2       761 frames
OK   prguse3       766 frames
OK   smtiles      1276 frames
OK   tiles       31775 frames
OK   weapon      45600 frames
OK   map 0 objects    max index   8688  frames 9999
OK   map 0 objects4   max index   2846  frames 10062
OK   map 0 objects6   max index   1113  frames 7751
OK   map 0 smtiles    max index    175  frames 1276
OK   map 0 tiles      max index   1873  frames 31775
  ✓  8 e2e/m1.spec.ts:122:1 › map view screenshot for the SmTiles offset check (1.0s)

  8 passed (10.5s)
no-art-check-done
```

## Visual check

| Screenshot | Shows | Result |
|---|---|---|
| `login.png` | Stone gate (ChrSel 22), account/password inputs, Log in / New account | OK (label wrap fixed after the run) |
| `select.png` | Prguse 65, slot 1 with a character and stand frame with hair, slot 2 empty | OK; DOM buttons overlap the art labels (positions approximate) |
| `a-sees-b.png` | Bichon town, two players with hair and names, bottom bar with the dark chat box | OK |
| `a-sees-b-run.png` | Second player in a run pose, both names shown | OK |
| `map-302-614-mid-offset-32.png` | Grass edges around buildings with SmTiles 32 px lower | Edges look aligned; user should confirm |

## Open for the user

- Confirm the R1 decision (Shanda UI) and the SmTiles 32 px offset.
- Login and select use DOM controls over the art; the Delphi canvas widgets come later.

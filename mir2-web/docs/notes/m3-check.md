# M3 check (character)

Screenshots: `/tmp/mir2-m3-shots/` (not in git; the art belongs to Wemade/Actoz/Shanda)

## Done when (spec section 10)

| Item | Covered by |
|---|---|
| Inventory (bag, belt) | `inventory.test.ts`, `database.test.ts`, `world.m3.test.ts`, e2e (bag window, key 1) |
| Equipment | `items.test.ts`, `equipment.test.ts`, `server.m3.test.ts` (`SM_FEATURECHANGED` to the viewer), e2e (double-click) |
| Stats | `items.test.ts` (`recalcAbility`), `equipment.test.ts`, `actions.test.ts` (hit speed), e2e (AC 2-2, DC 3-6) |
| Potions and scrolls | `consume.test.ts`, `server.m3.test.ts`, e2e (HP 5 rises to 19) |
| Death and revival | `death.test.ts`, `world.m3.test.ts`, `session.test.ts`, `server.m3.test.ts`, e2e (grey screen, Restart, HP 14) |
| Saved in SQLite | `database.test.ts` (items, meta, M2 migration, one transaction per save, item moved between characters) |

## Decisions

- Decisions 1-11 of the M3 brief as listed in `docs/superpowers/plans/2026-11-14-m3-character.md`.
- Deviations from the Delphi tree (table in the same plan): double-click to wear, potion stats on the wire, helmet/ring/bracelet AC, no item wear, no worn-item drop on death, no hunger or buffs, bag layout in `localStorage`, map-0 `spaceMove`, doll hair frames.
- `MIR2_DIE_DROP_BAG` (default on): the bag scatters on death.
- TEST ONLY with `MIR2_TEST_HOOKS=1`, loopback only: `POST /test/player`, `POST /test/spawn`, `POST /test/clear`.
- Libraries `items` and `stateitem` from the default folder of the Shanda archive.

## Review fixes after the plan

- Item save collision: an item that moved to another character between saves made the save fail (duplicate key, rollback). Saves now use `INSERT OR REPLACE` for items.
- `SM_DELITEMS` (Delphi `SendDelItemList`) after the death scatter, so the client bag empties at once.
- Dead players cannot take items on or off or drop items or gold.
- Client: no second take-off while one request is pending.
- e2e: the M1 walk click is 4 columns away (at 2 it could land on the other player's sprite); test monsters are cleared before each M2/M3 test (they attacked the next test's player).

## Process note

The Task 9 server files were committed inside the client commit `f8ab3f5` ("client: Delphi window geometry, bag window and belt") because the server and client tracks ran in parallel. The code is complete and tested; only the commit message is wrong. Since then, steps run one at a time (`tasks/lessons.md`).

## Run of 2026-11-17

```
 Test Files  61 passed (61)
      Tests  362 passed (362)
typecheck-ok
OK   chrsel        618 frames
OK   dnitems      6472 frames
OK   hair2       19200 frames
OK   hum         14400 frames
OK   items        7964 frames
OK   mon1         1086 frames
OK   mon11        1440 frames
OK   mon17        2617 frames
OK   mon3         3690 frames
OK   objects      9999 frames
OK   objects4    10062 frames
OK   objects6     7751 frames
OK   prguse       1786 frames
OK   prguse2       761 frames
OK   prguse3       766 frames
OK   smtiles      1276 frames
OK   stateitem    7964 frames
OK   tiles       31775 frames
OK   weapon      45600 frames
OK   map 0 objects    max index   8688  frames 9999
OK   map 0 objects4   max index   2846  frames 10062
OK   map 0 objects6   max index   1113  frames 7751
OK   map 0 smtiles    max index    175  frames 1276
OK   map 0 tiles      max index   1873  frames 31775
spawn lines 57, skipped 32

  11 passed (40.8s)
no-art-check-done
```

## Visual check (screenshots from the e2e run)

| Screenshot | Shows | Result |
|---|---|---|
| `bag-open.png` | Bag window: candle, wooden sword, cloth; red potion on belt slot 1 | OK |
| `equipped.png` | Player wears the cloth and holds the sword; bag shows only the candle | OK |
| `state-equipment.png` | Paper doll with cloth and sword | OK |
| `state-stats.png` | AC 2-2, MAC 0-1, DC 3-6, HP 19/19, MP 15/15 | OK |
| `state-weights.png` | Bag weight 2/50, wear 5/15, hand 4/12, accuracy 5, agility 15 | OK |
| `dead-grey.png` | Grey world, corpse on the ground | OK (bag now empties at once, see review fixes) |
| `after-restart.png` | Back at home in colour, dressed, HP 14 of 19 | OK |

## Open for the user

- Play for two minutes by hand (`npm run server`, `npm run dev`, open `http://localhost:5273`): create a character, wear the starter items, drink the potion, drag an item out of the bag onto the map and pick it up again. The agent could not do this step (the in-app browser is blocked here); the e2e test covers the same actions by script.

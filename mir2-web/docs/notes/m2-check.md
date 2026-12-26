# M2 check (fight)

Screenshots: `/tmp/mir2-m2-shots/` (not in git; the art belongs to Wemade/Actoz/Shanda)

## Done when (spec section 10)

| Item | Covered by |
|---|---|
| Spawns from mongen | `spawner.test.ts`, `spawnPlan.test.ts`, `npm run data:check` (57 spawn lines on map 0, 32 skipped) |
| Monsters hunt, attack, die | `monster.test.ts`, `life.test.ts`, `server.m2.test.ts` (half-orc walks to the player and attacks) |
| Melee combat | `combat.test.ts` (shared formulas), `actions.test.ts`, e2e kill |
| Exp and levels | `levels.test.ts`, `death.test.ts`, e2e (exp message, exp bar) |
| Drops and pickup | `drops.test.ts`, `world.m2.test.ts`, e2e (gold pile, pickup, gold 60) |

## Decisions

- GeeM2 values are used where they differ from the Delphi defaults: hit interval 520 ms, HealthFillTime 450, ProcessMonstersTime 250 ms, floor items cleared after 30 min, HumanMaxGold 200 M, HighLevelKillMonFixExp 1.
- Monsters: map 0 only. Races 51/52 passive; 81/83/84/86/88/89 aggressive. Skipped: 82 (spider), 85 (flower), 87 (axe skeleton), 112 (archer guard), RaceImg 101 (phantom tiger). They come in M6.
- Animals drop nothing on death (faithful); butchering comes later.
- Item codec: our own `ClientItem` layout, not Delphi's 76-byte `TClientItem`.
- Death rule (temporary until M3): respawn at home after 3 s with full HP/MP.
- Test hook: `POST /test/spawn`, only with `MIR2_TEST_HOOKS=1`, only from loopback.
- Libraries `hum`, `mon1`, `mon3`, `mon11`, `mon17`, `dnitems` come from the `Legend of mirt` folder.

## Review fixes after the plan

- Each character is saved every 5 minutes and at once after a level-up (before: only on logout).
- Floor items expire by a 10 s sweep on all maps (before: only in a player's view scan).
- No exp to a logged-out player; an item whose owner logged out is free to pick up; a gold pile over the gold cap stays in place with a message.
- Tick errors are logged at the first and every 1000th occurrence.
- Playwright runs with one worker: the M2 test monsters could attack the M1 test players (one flaky failure seen).

## Not reviewed by a second agent

The review of the M2 shared and client code (formulas against Delphi, monster frame tables, targeting flow) was stopped before it reported. The unit tests and the e2e test pass. A later review should spot-check: level stats per job against `GetLevelInfo`, and the struck/death animation order when `SM_NOWDEATH` arrives before the delayed `SM_STRUCK`.

## Run of 2026-11-14

```
 Test Files  52 passed (52)
      Tests  272 passed (272)
typecheck-ok
OK   chrsel        618 frames
OK   dnitems      6472 frames
OK   hair2       19200 frames
OK   hum         14400 frames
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
OK   tiles       31775 frames
OK   weapon      45600 frames
OK   map 0 objects    max index   8688  frames 9999
OK   map 0 objects4   max index   2846  frames 10062
OK   map 0 objects6   max index   1113  frames 7751
OK   map 0 smtiles    max index    175  frames 1276
OK   map 0 tiles      max index   1873  frames 31775
SKIP  mongen.txt:127 0 120,200 食人花 r60 n40 t9: race 85 not ported
SKIP  mongen.txt:134 0 60,300 毒蜘蛛 r60 n40 t9: race 82 not ported
SKIP  mongen.txt:138 0 570,120 毒蜘蛛 r80 n30 t9: race 82 not ported
SKIP  mongen.txt:139 0 615,110 毒蜘蛛 r50 n20 t9: race 82 not ported
SKIP  mongen.txt:141 0 620,370 毒蜘蛛 r60 n40 t9: race 82 not ported
SKIP  mongen.txt:147 0 475,500 食人花 r90 n70 t9: race 85 not ported
SKIP  mongen.txt:156 0 610,405 食人花 r60 n80 t9: race 85 not ported
SKIP  mongen.txt:157 0 650,420 毒蜘蛛 r30 n30 t9: race 82 not ported
SKIP  mongen.txt:181 0 130,510 食人花 r70 n40 t9: race 85 not ported
SKIP  mongen.txt:193 0 180,465 幻影寒虎 r75 n1 t60: RaceImg 101 has no client frame table
SKIP  mongen.txt:194 0 530,465 幻影寒虎 r75 n1 t60: RaceImg 101 has no client frame table
spawn lines 57, skipped 32

  10 passed (25.6s)
no-art-check-done
```

## Visual check

| Screenshot | Shows | Result |
|---|---|---|
| `monster-next-to-player.png` | Scarecrow next to the player; status line HP/Lv/Exp/Gold | OK |
| `monster-dead.png` | Corpse on the ground, gold pile, HP orb lower, exp bar filled a little, chat `已获得 15 点经验值` | OK |
| `map0-monsters.png` | Hen, deer, scarecrow, two cats, half-orc, toad, yeti with correct art | OK |

## Open for the user

- Monster speed follows GeeM2 (walk 1200-1500 ms, attack 2500-3000 ms). Judge whether it feels right.
- Monsters can attack inside the town (Delphi has no safe-zone check for monsters).

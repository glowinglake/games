# M4 check (skills)

Screenshots: `/tmp/mir2-m4-shots/` (not in git; the art belongs to Wemade/Actoz/Shanda)

## Done when (spec section 10)

| Item | Covered by |
|---|---|
| Skill rows, formulas, MP and training | `magic.test.ts`, `magicBodies.test.ts`, `skills.test.ts`, `database.test.ts`, `server.m4.test.ts` |
| Wizard skills (ids 1, 5, 8-11, 20-24, 31-33) | `spell.test.ts`, `wizard.test.ts`, `events.test.ts`, `summon.test.ts`, `server.m4.test.ts`, e2e (`火球术`, `火墙`, `魔法盾`) |
| Taoist skills (ids 2, 4, 6, 13-19, 28-30) | `taoist.test.ts`, `status.test.ts`, `summon.test.ts`, `server.m4.test.ts`, e2e (`召唤骷髅`, `施毒术`, `隐身术`, amulets/powders) |
| Warrior skills (ids 3, 7, 12, 25-27) | `warrior.test.ts`, e2e (`刺杀剑术` 2-cell `CM_LONGHIT`, `烈火剑法` `CM_FIREHIT`) |
| Skill window (F11) and F1-F8 key dialog | `uiLayout.test.ts`, `keySelDlg.test.ts`, `inventory.test.ts`, e2e (`DStateWin` page 3 + `DKeySelDlg`) |
| Client effects, status visuals and summons | `actor.test.ts`, `humanActor.test.ts`, `frames.test.ts`, `monsterActor.test.ts`, `magicEff.test.ts`, `groundEvents.test.ts`, e2e |
| Sounds (Ogg Opus + Web Audio) | `sounds.test.ts`, `soundFiles.test.ts`, `soundManager.test.ts`, e2e (`10010`, `132`, `137`) |

## Decisions and review fixes

- Decisions 1-16 and Delphi deviations are documented in `docs/superpowers/plans/2026-11-17-m4-skills.md`.
- Libraries `magic`, `magic2` and `mon4` come from `Legend of mirt/data/`; `magicon` and `mon18` come from `Legend of mir/data/`.
- `npm run assets:sounds` extracts 127 `.wav` files from the Shanda archive and converts them to Ogg Opus (`packages/client/public/assets/sounds/`, git-ignored).
- Server review fixes:
  - `Monster.searchTarget` skips hidden creatures (`hideMode` / `STATE_TRANSPARENT`) unless `coolEye` is set (`ObjBase.pas:22680`); `World.leave` clears `STATE_TRANSPARENT` on logout.
  - `clientSpellXY` preserves `p.dir` when casting on `(p.x, p.y)` instead of snapping to `DR_DOWN`.
  - `makePoison` only updates `greenPoisonPoint` for `POISON_DECHEALTH`, so red or paralyse poison does not overwrite active green poison damage.
  - `die` and `World.enter` zero `incHealing` and stale status fields (`ObjBase.pas:20793-20795`, `UsrEngn.pas:576-601`).
- E2E harness honors `MIR2_PORT` and `MIR2_WEB_PORT` (default `7000` and `5273`) so Playwright can run alongside an active local server.

## Run of 2026-11-17

```text
 Test Files  80 passed (80)
      Tests  519 passed (519)
typecheck-ok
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
sounds: 131 ids, 127 ogg, manifest.json present
spawn lines 57, skipped 32

  14 passed (1.1m)
no-art-check-done
```

## Visual check (screenshots from the e2e run)

| Screenshot | Shows | Result |
|---|---|---|
| `skill-window.png` | `DStateWin` page 3: `火球术` (F1), `火墙` (F2), `魔法盾` (F3) with `MagIcon` icons and train counters | OK |
| `keysel-dialog.png` | `DKeySelDlg` centred modal with `火球术` icon, lit `F1` button, `F2-F8`, `NONE`, `确定` | OK |
| `wizard-fire-shield.png` | Wizard inside golden `魔法盾` bubble next to 5 additive `火墙` flames and dead hen corpse | OK |
| `taoist-skeleton-poison.png` | Summoned `变异骷髅` attacking a green-tinted poisoned deer (`CS_GREEN_POISON`) | OK |
| `taoist-hide.png` | Semi-transparent hidden Taoist (`CS_HIDE`) with cast cloud next to poisoned deer | OK |
| `warrior-skills.png` | Dressed Warrior executing `烈火剑法` (`fireHit`) on scarecrow, dead hen 2 cells East from `刺杀剑术` | OK |

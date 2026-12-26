# M7 check (release and polish)

Date: 2026-11-18
Branch: `m7-release` (fast-forwarded into `master`)
Plan: `docs/superpowers/plans/2026-11-18-m7-release.md`
Facts: `docs/research/m7-delphi-facts.md`

## Gate

```bash
npm run typecheck && npm run build && npm run assets:check && npm run assets:scan-map && npm run data:check && npm run scripts:check && npm test && MIR2_PORT=7010 MIR2_WEB_PORT=5274 npm run e2e
```

| Check | Result |
|---|---|
| Unit and sim tests | 116 files, 691 tests, all pass |
| Playwright | 23 tests, all pass (21 before M7, plus 2 in `e2e/m7.spec.ts`) |
| Assets | all libraries 0 decode errors; `chrsel` 618 frames, 451 decoded |

## What changed

| Item | Result |
|---|---|
| Flaky Sabuk siege e2e | Fixed (commit 4f87fef). Causes: the saved castle state left the gate broken from an earlier run; the test read the client state before `SM_ALIVE`; natural HP fill lifted the gate above 1 HP before a hit landed; a `waitForFunction` timeout was passed as the argument. 10 of 10 runs pass. |
| `chrsel` art | Now taken from `Legend of mirt` (the `Legend of mir` pair has 584 empty frames). All select figures, melt frames and the light effect exist. |
| Login screen | Delphi login panel (`prguse` 60) and new-account panel (63) drawn on the canvas. Pressed-button art, message box (`prguse` 360). Text fields stay HTML inputs on the Delphi edit boxes (IME works). |
| Character select | Delphi select scene (`prguse` 65), `chrsel` figures (frozen, unfreeze with light effect, stand loop), create dialog (`prguse` 73) with job and sex buttons, delete and exit through the message box. |
| One-command start | `npm run setup` (once) and `npm start` (preflight check, build when the client is stale, start the server on port 7000). A busy port prints a one-line hint. |
| Player README | `README.md`. |
| `master` | Holds M0–M7. |

## Screenshots

In `/tmp/mir2-m7-shots/` (not in git; the art belongs to Wemade / Actoz / Shanda): `01-login`, `02-newaccount`, `03-msgbox`, `04-login-new-pressed`, `02-select-two`, `03-create-dialog`, `03a-create-dialog-first`, `04-slot1-selected`, `05-mid-unfreeze`, `10-readme-walkthrough`.

## Decisions made by the agent

- Facts win over the plan where they differ: the dark fade runs only after a create-dialog job/sex change; a figure that is selected on load stands at once (no melt); Enter answers only single-button message boxes.
- `MakeDark` is INFERRED as a grey tint `255 * (1 - dark / 30)`.
- The create dialog stays open after OK until the server answers, so a refused name keeps the typed text.
- New-account rules are the Delphi client rules (account 3+ characters, password 4+). The server still accepts 1–10.
- The server name on the select screen is "mir2-web".

## Out of scope

- The in-game dialog (`#dlg-*`) and the chat input stay HTML (spec section 7).
- Change password and the server list are not implemented (the button shows a message).
- SimSun is not on macOS, so intro text uses the fallback font.

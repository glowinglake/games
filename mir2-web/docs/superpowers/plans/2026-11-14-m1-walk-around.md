# M1 Walk Around Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Log in, create a character, walk and run on map 0 with correct layers and animation, and let two browsers see each other (spec section 10, M1).

**Architecture:** A new workspace `packages/server` runs one Node process: a WebSocket endpoint (`ws`, port 7000, path `/ws`), a fixed 10 ms game loop, and SQLite through `node:sqlite`. One connection moves through three stages: Login → Select → Game. `packages/shared` gets the pure code that both sides use: Delphi helpers, a seedable RNG, directions and walk/run rules, feature packing, name rules, and the binary protocol (12-byte `TDefaultMessage` header + `u16` body length + typed body). The client (`packages/client`) gets a game route at `/` with three scenes (login, select, play). The play scene ports the Delphi camera, the walk/run shift table, the human frame tables, the weapon draw order and the client move logic (`ProcessActionMessages`) with prediction and snap-back. The M0 test views stay at `?view=lib|map|actor`.

**Tech Stack:** Node 24, TypeScript 5.8.3 (strict), `tsx` 4 (server runs from source, no build), `ws` 8, `node:sqlite` (`DatabaseSync`), `node:crypto` (`scrypt`), Vitest 3, Vite 6 (dev proxy for `/ws`), PixiJS 8, Playwright 1.64 (system Chrome).

**Read first:** `docs/HANDOVER.md` (sections 4, 8, 9, 10), `docs/superpowers/specs/2026-11-13-mir2-web-design.md` (sections 3, 5, 6, 7, 10), `docs/notes/m0-ui-check.md`. Delphi source root: `/Users/yinyi/tmp/mir2-delphi-src/MIR2-origin-delphi/GameOfMir/` (GBK/CP949 text; read with `LC_ALL=C` and `iconv -f GBK -t UTF-8 -c` or `iconv -f CP949 -t UTF-8 -c`; use `/usr/bin/grep`). All Delphi paths below are relative to that root.

**Commit rule:** Do NOT add `Co-Authored-By` lines to commit messages.

---

## Deviations from the spec (accepted or minor)

| Spec says | Plan does | Why |
|---|---|---|
| Server on Node 22 LTS, player data via `better-sqlite3` | Node 24 + `tsx`, `node:sqlite` `DatabaseSync` | No native npm packages (decision 3); Node 24 is installed |
| Passwords: argon2id | `crypto.scrypt` (N=16384, r=8, p=1, 32-byte key, 16-byte random salt per account) | No native dependency |
| Save on logout, map change, every 5 min | Save position on logout/disconnect only | M1 has one map and no items (decision 3) |
| Per-object queue with `SendMsg`/`SendDelayMsg`/`SendRefMsg` → `RM_*` → `Operate` | Only the inbound `CM_*` queue with delayed re-delivery is ported. Outgoing `SM_*` messages are built at once (no `RM_*` step). `SendRefMsg` recipients are computed at send time (Delphi refreshes a cached list every 500 ms) | Enough for players that walk; M2 ports the full queue for monsters |
| — | `CheckActionStatus` (struck pause, gap between different actions) is not ported | M1 has only walk/run/turn; it matters for hit/spell (M2) |
| Login → Select → Game in one connection | Delphi's server list (`CM_SELECTSERVER`, `SM_SELECTSERVER_OK`), session certificate and the raw `**account/char/cert` run-gate login are dropped. `CM_QUERYCHR`, `CM_NEWCHR`, `CM_SELCHR` bodies do not carry the account (the session knows it). `SM_PASSOK_SELECTSERVER` stays as "login OK" (`Series` = 1, body = server name) and the client then sends `CM_QUERYCHR` | One process replaces three |
| — | Delphi raw strings `+GOOD/<tick>` and `+FAIL/<tick>` become binary idents `SM_ACTION_GOOD` 60001 and `SM_ACTION_FAIL` 60002 (custom range 60000–60999), without the tick | Binary protocol; `CheckSpeedHack` is not ported (decision 11) |
| — | `CM_ADDNEWUSER` body is account + password only (no `TUserEntry`/`TUserEntryAdd` quiz, SSN, phone fields) | Private LAN server |
| — | Delete character = hard `DELETE` (Delphi sets `boDeleted`) | Simpler; no undelete in M1 |
| — | `SM_ABILITY`, `SM_FEATURECHANGED`, `SM_MAPDESCRIPTION`, `SM_SERVERCONFIG`, `SM_CHANGELIGHT` are not sent. Client uses `g_boCanStartRun = False` (Delphi default without `SM_SERVERCONFIG`) and treats HP as ≥ 10 | Not needed to walk and run |
| Canvas UI from `Prguse*` + one hidden `<input>` | Login and select use positioned DOM `<input>`/`<select>`/`<button>` elements over the canvas (`Overlay`). Delphi dialog art and exact select-screen positions come later | Decision 8 allows DOM inputs for M1 |
| Mouse-over names | All names are drawn always, at the Delphi name position | Decision 8 ("names above heads"); makes e2e checks visible |
| — | Self see-through overlay (`PlayScn.pas:1357-1385`, `blend=TRUE`) is not drawn | Optional per research 1.5 |
| — | Run mode with the target closer than 2 cells: Delphi sends `CM_TURN` and then walks (`ClMain.pas:1975-1981`); M1 only walks | Avoids two actions in one step |
| — | Doors are not handled (cells are blocked only by their `0x8000` bits) | Not in the M1 definition |
| — | Naked characters have `weapon = sex` (< 2), so no weapon is drawn in M1. The weapon layer and the `WORDER` table are covered by unit tests | Delphi draws a weapon only if `weapon >= 2` (`Actor.pas:3835`) |
| Middle tiles (M0 used Crystal: same y as background) | Middle tiles are drawn 32 px lower (Delphi `PlayScn.pas:555` vs `581`) | Delphi is the behaviour reference; see Facts |
| Action intervals 600 ms (spec section 2 lists compiled defaults) | Walk 400 ms, run 400 ms, turn 100 ms, from GeeM2 `!setup.txt:998-1000` | Decision 7: use GeeM2's shipped values |
| Server serves client bundle | Vite dev server (port 5273) proxies `/ws` to port 7000 | M1 is dev-only; static hosting later |
| `data/` = GeeM2 data in UTF-8 | M1 only puts the SQLite file `data/mir2.sqlite` there | Text data arrives in M2/M5 |

## Decisions made in this plan

| Topic | Decision | Source |
|---|---|---|
| Hair encoding | Feature hair byte = style index `h` (0 = no hair). Library offset `600 * (2h + sex)` if `h >= 1`, `h` clamped to 15 | Client formula `Actor.pas:3186-3192`; Delphi server packs `hair*2+gender` (`ObjBase.pas:20011`), which does not match its own client |
| Hair library | Shanda `hair.wzl` is a 64-byte stub in every client folder (all 3600 `.wzx` offsets are 0). The art is in `hair2` from `Legend of mirt/data/` (19200 frames = 16 styles × 2 sexes; blocks for styles 3–10 are full for both sexes, styles 1–2 male are empty or partial) | Probe of the archive, 2026-11-14 |
| Hair styles offered at creation | `CREATE_HAIR_STYLES = [3..10]` (Delphi sends `1 + Random(5)`, `IntroScn.pas:1427`) | Only these styles have art for both sexes |
| Library folders | `objects`, `objects6`, `weapon`, `hair2` from `Legend of mirt/data/`; the `Legend of mir/data/` copies are partial on-demand downloads (objects6: 4012 of 7751 frames decode; weapon: 7892 of 45600; hair2: 13200-frame variant with 1891 frames) | Probe, 2026-11-14 |
| Intervals | Walk 400, run 400, turn 100 ms; `MaxWalk/Run/TurnMsgCount = 1`; `DropOverSpeed = 10`; `SpeedControlMode = 0` | GeeM2 `!setup.txt:985-1000` (fetched from `cjlaaa/Mir2-GeeM2/HEAD/!setup.txt`) |
| Mid-layer y | `MIDDLE_Y_OFFSET = 32`. A rendered A/B test (`/tmp/m1r/mid_302_614_off{0,32}.png`) could not decide by eye (grass on dirt); the e2e task takes a map screenshot for the user to check | `PlayScn.pas:555` (`nY := -UNITY*2` for tiles) vs `PlayScn.pas:581` (`nY := -UNITY` for SmTiles), same row loop |
| Server map path | Server reads `packages/assets/source/geem2/Map/<name>.map` (`DEFAULT_MAP_DIR` in `packages/server/src/config.ts`, override `MIR2_MAP_DIR`). The client copy `packages/client/public/assets/maps/<name>.map` comes from `assets:convert` | GeeM2 source is the authority; the client copy is derived |
| DB path | `data/mir2.sqlite` (override `MIR2_DB`; `:memory:` for tests and e2e) | Decision 3 |
| Custom idents | `SM_ACTION_GOOD = 60001`, `SM_ACTION_FAIL = 60002` | Decision 4 |
| Actor ids | Increasing integers from 1 per server run | Delphi uses the object pointer (`ObjBase.pas` `Integer(Self)`); any unique int32 works |
| Spawn | New character: map `0`, `x = 289 - 2 + Random(3)`, `y = 618 - 2 + Random(3)`; every login then retries up to 5 times with `-3 + Random(6)` while the cell is blocked, then falls back to exactly (289, 618) | `UsrEngn.pas:2484-2492`, `629-652`; GeeM2 `!setup.txt:81-83` |

## Facts this plan depends on (verified 2026-11-14)

Delphi (paths relative to `GameOfMir/`):

- Directions 0..7 clockwise from north; dx/dy `0(0,-1) 1(1,-1) 2(1,0) 3(1,1) 4(0,1) 5(-1,1) 6(-1,0) 7(-1,-1)` (`MirClient/Grobal2.pas:17-24`, `M2Server/ObjBase.pas:2007-2037`).
- `GetNextDirection` is the same on both sides, including an asymmetric y test `(sY > dY-1) and (sY <= dY+1)` (`MirClient/ClFunc.pas:399-423`, `M2Server/M2Share.pas:3488-3515`). `PrivDir`/`NextDir` (`ClFunc.pas:594-605`). `GetDistance = max(|dx|,|dy|)` (`ClFunc.pas:352-355`).
- Cell blocked if `wBkImg & 0x8000` or `wFrImg & 0x8000` (`M2Server/Envir.pas:952-961`; client `MirClient/MapUnit.pas:320`). `Envir.CanWalk(x, y, boFlag)`: map flag 0 and, unless `boFlag`, no living object on the cell (`Envir.pas:392-430`). Doors are not checked.
- Server handlers: dispatch `CM_TURN` `ObjBase.pas:4912-4958`, `CM_WALK` `4960-5015`, `CM_RUN` `5063-5120`; `ClientWalkXY` `9586-9693`; `ClientRunXY` `9502-9584`; `RunTo` `9244-9340`; `WalkTo` `1995-2072`; `ClientChangeDir` `16987-17021`. Interval check: if `now - m_dwMoveTick < interval`: `Inc(m_dwMoveCount)`, `delay = interval - elapsed`; if `delay > interval div 3`: if `m_dwMoveCount >= 4` then reset tick/count and `delay = interval div 3`, else `m_dwMoveCount := 0`. A delayed message is re-queued (late delivery skips the check) unless the queue already holds `MaxWalkMsgCount` such messages (then `+FAIL`). A turn delayed by less than `DropOverSpeed` gets `+GOOD` without turning (`4945-4950`). Walk/run success only if the new cell equals the requested cell.
- Broadcast: `Walk(RM_WALK)` → `SendRefMsg` to players within 12 cells, not to the mover (`ObjBase.pas:20169-20270`, `19590-`). `SM_WALK`/`SM_RUN`/`SM_TURN`: Recog = actor id, Param = x, Tag = y, Series = `MakeWord(dir, light)`, body `TCharDesc {Feature, Status}`; `SM_TURN` may add `name/colour` (`ObjBase.pas:5292-5320`, `5430-5463`).
- View: player range 12, scan every 1000 ms (`ObjBase.pas:15292-15294`). New visible actor → `RM_TURN` with name (`25704-25728`); actor leaves the square → `SM_DISAPPEAR` (Recog = id) (`5551-5556`). Entering player → `SendRefMsg(RM_TURN)` without name (`18686-18695`).
- Enter: `SM_NEWMAP` (Recog id, Param x, Tag y, Series darkness, body map name), `SM_LOGON` (Recog id, Param x, Tag y, Series `MakeWord(dir, light)`, body Feature/Status/FeatureEx), `SM_USERNAME` (Recog id, Param colour 255) (`ObjBase.pas:5616-5627`, `16780-16800`, `2638-2652`, `1223`).
- Feature = `race | weapon<<8 | hair<<16 | dress<<24` (`Grobal2.pas:2660-2706`). Naked human: dress = gender, weapon = gender (`ObjBase.pas:19992-20012`). `HUMANFRAME = 600` (`Actor.pas:15`). Body `Hum[600*dress + f]`; weapon `Weapon[600*weapon + f]` only if `weapon >= 2` (`Actor.pas:3721-3769, 3835, 3848`).
- Layer order: weapon (if `WORDER[sex][f] = 0`), body, hair, weapon (if `WORDER = 1`) (`Actor.pas:3787-3788, 3835-3848`; table `465-551`, extracted to `/tmp/m1r/worder.json`).
- Walk/run shift: `TActor.Shift` (`Actor.pas:1779-1884`) with banker's rounding; ported in `/tmp/m1r/shift.js`. Walk and run both take 6 frames × 100 ms (`PlayScn.pas:955-981`, `Actor.pas:2637-2786, 3586-3596`). Other actors with ≥ 2 queued messages advance 2 frames per tick (`Actor.pas:2685-2690`). Turn plays 4 stand frames at 200 ms. Idle: after 200 ms, stand frame changes every 500 ms (`Actor.pas:3669-3681`).
- Camera (800×600): map view 800×445 at (0,0) (`PlayScn.pas:15-16`, `Share.pas:31-32`). Player render cell top-left on screen = (366, 192); `X(x) = (x-Rx)*48 + 366 - sx`, `Y(y) = (y-Ry)*32 + 192 - sy` (`PlayScn.pas:1084-1090, 1130-1131, 1366`; `Actor.pas:3842`). Mouse → cell: `Round((mx-364+sx-48)/48)+Rx`, `Round((my-192+sy-32)/32)+Ry`, banker's `Round` (`PlayScn.pas:1859-1868`).
- Middle tiles: `DrawTileMap` starts the tile rows at `nY := -UNITY*2` (`PlayScn.pas:555`) and the SmTiles rows at `nY := -UNITY` (`PlayScn.pas:581`) for the same `j`, so SmTiles land 32 px lower than tiles and 48×32 front objects of the same cell. The older `Client/PlayScn.pas:551,577` has the same code.
- Names: `m_nSayX = cellX + shiftX + 24`, name top = `m + shiftY - 17` (`PlayScn.pas:1301-1305` + 30 in `DrawScrn.pas:330-345`), centred, 12 px rows, black outline (`BoldTextOut`).
- Client move logic `ProcessActionMessages` (`ClMain.pas:1852-2013`): one step per click (`g_nTargetX := -1` at 1990); walk side-steps with `PrivDir`/`NextDir` only when blocked by the map, not by a person; run needs `g_boCanStartRun` or `g_nRunReadyCount >= 1` (first step is a walk; mouse-down resets the count, `ClMain.pas:2689`), distance ≥ 2 and both cells free, else walks. Holding a button repeats the mouse-down action after 300 ms (`ClMain.pas:2685-2687`). Left click: walk, Ctrl+left: run (`2905-2913`). Right click: turn if the target is within 2 cells, else run (`2786-2793`). `+FAIL` → target cleared, 1000 ms move lock, `MoveFail` restores the old cell and direction (`ClMain.pas:4005-4020`, `Actor.pas:2788-2796`). `ActionLock` until `+GOOD/+FAIL`, auto-clear after 10 s (`ClMain.pas:3962-3973`).
- Login (`LoginSrv/LMain.pas:1190-1300`): `SM_PASSWD_FAIL` Recog 0 = no such account, -1 wrong password (error count + 1), -2 = 5 errors within 60 s, -3 = account already logged in (old session kicked). Account name rule: each char in `'0'..'z'` (GBK pairs not supported here) (`LoginSrv/LSShare.pas:169-191`); `sAccount`/`sPassword` are `String[10]` (`Common/Grobal2.pas:593-594`). `AccountCreate`: `SM_NEWID_FAIL` Recog -1 invalid, 0 taken (`LMain.pas:1019-1075`).
- New character (`DBServer/UsrSoc.pas:758-850`): name trimmed, ≥ 3 bytes, ≤ 14 (`ActorNameLen`, `Common/Grobal2.pas:16`), no ` /@?'"\.,:;`~!#$%^&*()-_+=|[{]}` or GBK `0xA1` punctuation; codes 0 bad name, 2 taken, 3 already 2 characters, 4 internal error.
- Idents (`Common/Grobal2.pas`): `CM_QUERYCHR 100`, `CM_NEWCHR 101`, `CM_DELCHR 102`, `CM_SELCHR 103`, `CM_IDPASSWORD 2001`, `CM_ADDNEWUSER 2002`, `CM_TURN 3010`, `CM_WALK 3011`, `CM_RUN 3013`, `SM_TURN 10`, `SM_WALK 11`, `SM_RUN 13`, `SM_DISAPPEAR 30`, `SM_USERNAME 42`, `SM_LOGON 50`, `SM_NEWMAP 51`, `SM_PASSWD_FAIL 503`, `SM_NEWID_SUCCESS 504`, `SM_NEWID_FAIL 505`, `SM_QUERYCHR 520`, `SM_NEWCHR_SUCCESS 521`, `SM_NEWCHR_FAIL 522`, `SM_DELCHR_SUCCESS 523`, `SM_DELCHR_FAIL 524`, `SM_STARTPLAY 525`, `SM_STARTFAIL 526`, `SM_PASSOK_SELECTSERVER 529`.
- Bottom bar `Prguse[1]` (800×251) at `(0, 600 - 251)` (`FState.pas:13, 1276-1284`). Chat lines hit area starts at x 208, y 470 (`FState.pas:2002-2003`). The white chat area of the Shanda frame is x 208..594, y 469..592 on screen (measured from the converted atlas).

Data (probed 2026-11-14):

- Map 0 (700×700) uses `btArea` 0, 3, 5 → `objects`, `objects4`, `objects6`; highest indices: tiles 1873, smtiles 175, objects 8688, objects4 2846, objects6 1113. Spawn area around (289, 618) is walkable from x 282 to 296 on row 618.
- Expected conversion: `objects6` 7751 frames (7279 decoded, 472 empty), `hair2` 19200 (7512 decoded, 11688 empty), `weapon` 45600 (29670 decoded, 15930 empty), all 0 errors, from `Legend of mirt/data/`.
- `node:sqlite` works under Vitest 3 on Node 24.2 (prints an ExperimentalWarning). `ws` 8.22.1 and `@types/ws` 8.18.2 are on the registry.
- Dry run (2026-11-14): all code blocks of this plan were extracted into a scratch git worktree outside the repo (with isolated asset folders and ports 5274/7001). Result: `tsc` clean, 33 test files / 161 tests pass (M0 + M1), `assets:scan-map` 5 OK, `playwright test` 8 passed. Screenshots showed the login and select screens, both players with hair and names, Bob in a run pose, and the dark chat box over the white Shanda chat area.

## File structure

```
mir2-web/
├── package.json                        + scripts server, assets:scan-map
├── playwright.config.ts                webServer = [game server (MIR2_DB=:memory:), Vite]
├── .gitignore                          + data/*.sqlite-* journal files
├── e2e/m1.spec.ts                      two browser contexts; screenshots to /tmp/mir2-m1-shots
├── docs/notes/m1-check.md              results and the mid-layer visual check
├── packages/
│   ├── shared/src/
│   │   ├── util/delphi.ts (+test)      bankersRound, makeLong, loWord, hiWord, makeWord, loByte, hiByte
│   │   ├── util/rng.ts (+test)         createRng(seed): Delphi-style random(n)
│   │   ├── game/direction.ts (+test)   DIR_DX/DY, nextPos, getNextDirection, prevDir, nextDir, getDistance
│   │   ├── game/movement.ts (+test)    isBlockedCell, walkGridFromMap, canWalkTo, canRunTo
│   │   ├── game/feature.ts (+test)     feature packing, hair/weapon/body offsets, CREATE_HAIR_STYLES
│   │   ├── game/rules.ts (+test)       account/password/character-name rules, job ids
│   │   ├── protocol/idents.ts          CM_/SM_ numbers + custom 60000+
│   │   ├── protocol/codec.ts (+test)   GameMessage, encodeBatch/decodeBatch, BodyWriter/BodyReader
│   │   ├── protocol/messages.ts (+test) typed body codecs, actionMessage, actorHeader
│   │   ├── map/buildMap.ts             test helper: synthetic .map bytes
│   │   ├── map/objectLib.ts            objectLibName (moved from client cellLayers)
│   │   └── assets/clientLibraries.ts   CLIENT_LIBRARIES, CLIENT_MAPS (replaces m0Libraries.ts)
│   ├── assets/src/
│   │   ├── archive.ts (+test)          + objects6/weapon/hair2 from Legend of mirt
│   │   ├── mapLibraries.ts (+test)     scanMapLibraries(map)
│   │   └── scanMap.ts                  CLI: npm run assets:scan-map
│   ├── server/
│   │   ├── package.json                @mir2/server, script start = tsx src/main.ts
│   │   └── src/
│   │       ├── config.ts               ports, paths, intervals, home point
│   │       ├── main.ts                 entry point
│   │       ├── auth/password.ts (+test) scrypt hash/verify
│   │       ├── db/database.ts (+test)  accounts + characters (node:sqlite)
│   │       ├── game/envir.ts (+test)   walk grid + objects on the map
│   │       ├── game/player.ts          Player state and inbound queue
│   │       ├── game/actions.ts (+test) ClientWalkXY / ClientRunXY / ClientChangeDir + result dispatch
│   │       ├── game/world.ts (+test)   enter, leave, tick, SendRefMsg, SearchViewRange
│   │       ├── net/session.ts (+test)  Login / Select / Game stages
│   │       ├── net/server.ts           ws server + 10 ms loop
│   │       ├── net/server.test.ts      two fake WebSocket clients (simulation)
│   │       └── testing/fakeClient.ts   ws test client
│   └── client/
│       ├── index.html, vite.config.ts  title, overlay CSS; /ws proxy
│       └── src/
│           ├── main.ts                 route: / = game, ?view= = M0 views
│           ├── map/cellLayers.ts (+test) + MIDDLE_Y_OFFSET, middlePlacement
│           ├── map/mapRenderer.ts      incremental map layers around the player
│           ├── game/camera.ts (+test)  worldOffset, cellToScreen, mouseToCell, viewWindow
│           ├── game/ownController.ts (+test) planMove (ProcessActionMessages)
│           ├── game/gameApp.ts         connection, scene switch, debug hook window.__mir2
│           ├── actor/shift.ts (+test)  TActor.Shift
│           ├── actor/weaponOrder.ts (+test) WORDER
│           ├── actor/humanActor.ts (+test) action queue, frames, layers
│           ├── actor/actorSprite.ts    Pixi sprites for one actor + name
│           ├── net/connection.ts       browser WebSocket + batch codec
│           ├── ui/overlay.ts           DOM controls over the canvas
│           └── scenes/loginScene.ts, selectScene.ts, playScene.ts
```

Generated data never goes into git: `packages/assets/source/`, `packages/client/public/assets/`, `*.sqlite`.

---

### Task 1: Delphi helpers and seedable RNG (`shared`)

**Files:**
- Create: `packages/shared/src/util/delphi.ts`, `packages/shared/src/util/rng.ts`
- Test: `packages/shared/src/util/delphi.test.ts`, `packages/shared/src/util/rng.test.ts`

- [ ] **Step 1: Write the failing tests**

`packages/shared/src/util/delphi.test.ts`:

```ts
import { describe, expect, it } from 'vitest';
import { bankersRound, hiByte, hiWord, loByte, loWord, makeLong, makeWord } from './delphi';

describe('bankersRound', () => {
  it('rounds x.5 to the even integer, like Delphi Round', () => {
    expect([0.5, 1.5, 2.5, -0.5, -1.5, 0.49, 0.51, -0.51, -0.49].map(bankersRound)).toEqual([0, 2, 2, 0, -2, 0, 1, -1, 0]);
  });
});

describe('word helpers', () => {
  it('packs MakeLong(lo, hi) as a signed 32-bit value', () => {
    expect(makeLong(289, 618)).toBe(618 * 65536 + 289);
    expect(makeLong(0xffff, 0xffff)).toBe(-1);
    expect(loWord(makeLong(289, 618))).toBe(289);
    expect(hiWord(makeLong(289, 618))).toBe(618);
    expect(hiWord(-1)).toBe(0xffff);
  });

  it('packs MakeWord(lo, hi)', () => {
    expect(makeWord(3, 2)).toBe(0x0203);
    expect(loByte(0x0203)).toBe(3);
    expect(hiByte(0x0203)).toBe(2);
  });
});
```

`packages/shared/src/util/rng.test.ts`:

```ts
import { describe, expect, it } from 'vitest';
import { createRng } from './rng';

describe('createRng', () => {
  it('gives the same sequence for the same seed', () => {
    const a = createRng(42);
    expect([0, 1, 2, 3, 4].map(() => a.random(100))).toEqual([60, 44, 85, 66, 17]);
    const b = createRng(42);
    expect(b.next()).toBeCloseTo(0.6011037519201636, 15);
  });

  it('random(n) stays in 0..n-1, like Delphi Random(n)', () => {
    const r = createRng(7);
    for (let i = 0; i < 1000; i++) {
      const v = r.random(3);
      expect(v === 0 || v === 1 || v === 2).toBe(true);
    }
    expect(r.random(1)).toBe(0);
    expect(r.random(0)).toBe(0);
  });
});
```

- [ ] **Step 2: Run the tests to see them fail**

Run: `npx vitest run packages/shared/src/util`
Expected: FAIL, `Failed to resolve import "./delphi"` and `"./rng"`.

- [ ] **Step 3: Write `packages/shared/src/util/delphi.ts`**

```ts
// Small Delphi helpers used by ported code.

/**
 * Delphi Round: banker's rounding (x.5 goes to the even integer).
 * Used by TActor.Shift (MirClient/Actor.pas:1779-1884) and CXYfromMouseXY (MirClient/PlayScn.pas:1859-1868).
 */
export function bankersRound(x: number): number {
  const f = Math.floor(x);
  const d = x - f;
  if (d < 0.5) return f + 0;
  if (d > 0.5) return f + 1;
  return f % 2 === 0 ? f + 0 : f + 1;
}

/** MakeLong (Common/Grobal2.pas): lo word in bits 0-15, hi word in bits 16-31, as a signed int32 (TDefaultMessage.Recog). */
export function makeLong(lo: number, hi: number): number {
  return ((hi & 0xffff) << 16) | (lo & 0xffff);
}

export function loWord(n: number): number {
  return n & 0xffff;
}

export function hiWord(n: number): number {
  return (n >>> 16) & 0xffff;
}

/** MakeWord: lo byte in bits 0-7, hi byte in bits 8-15. */
export function makeWord(lo: number, hi: number): number {
  return ((hi & 0xff) << 8) | (lo & 0xff);
}

export function loByte(n: number): number {
  return n & 0xff;
}

export function hiByte(n: number): number {
  return (n >>> 8) & 0xff;
}
```

- [ ] **Step 4: Write `packages/shared/src/util/rng.ts`**

```ts
// Seedable random number generator (spec section 6: one generator per server, so tests repeat).
// mulberry32: 32-bit state, period 2^32. Not for security.

export interface Rng {
  /** Float in [0, 1). */
  next(): number;
  /** Delphi Random(n): integer in 0..n-1; 0 when n <= 0. */
  random(n: number): number;
}

export function createRng(seed: number): Rng {
  let a = seed >>> 0;
  const next = (): number => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  return {
    next,
    random: (n: number): number => (n <= 0 ? 0 : Math.floor(next() * n)),
  };
}
```

- [ ] **Step 5: Run the tests to see them pass**

Run: `npx vitest run packages/shared/src/util`
Expected: PASS, 2 files, 5 tests.

- [ ] **Step 6: Commit**

```bash
git add packages/shared/src/util
git commit -m "shared: Delphi rounding/word helpers and seedable RNG"
```

---

### Task 2: Directions and walk/run rules (`shared`)

**Files:**
- Create: `packages/shared/src/map/buildMap.ts`, `packages/shared/src/game/direction.ts`, `packages/shared/src/game/movement.ts`
- Test: `packages/shared/src/game/direction.test.ts`, `packages/shared/src/game/movement.test.ts`

- [ ] **Step 1: Write the test helper `packages/shared/src/map/buildMap.ts`**

```ts
// Test helper: builds the bytes of a .map file (layout in mapFile.ts). Cells not listed stay zero.
// Key format of `cells`: "x,y".
import { MAP_CELL_SIZE, MAP_HEADER_SIZE, type MapCell } from './mapFile';

export function buildMapBytes(width: number, height: number, cells: Record<string, Partial<MapCell>> = {}): Uint8Array {
  const bytes = new Uint8Array(MAP_HEADER_SIZE + width * height * MAP_CELL_SIZE);
  const v = new DataView(bytes.buffer);
  v.setUint16(0, width, true);
  v.setUint16(2, height, true);
  for (const [key, c] of Object.entries(cells)) {
    const [x, y] = key.split(',').map(Number);
    const o = MAP_HEADER_SIZE + (x * height + y) * MAP_CELL_SIZE;
    v.setUint16(o, c.bkImg ?? 0, true);
    v.setUint16(o + 2, c.midImg ?? 0, true);
    v.setUint16(o + 4, c.frImg ?? 0, true);
    bytes[o + 6] = c.doorIndex ?? 0;
    bytes[o + 7] = c.doorOffset ?? 0;
    bytes[o + 8] = c.aniFrame ?? 0;
    bytes[o + 9] = c.aniTick ?? 0;
    bytes[o + 10] = c.area ?? 0;
    bytes[o + 11] = c.light ?? 0;
  }
  return bytes;
}
```

- [ ] **Step 2: Write the failing tests**

`packages/shared/src/game/direction.test.ts`:

```ts
import { describe, expect, it } from 'vitest';
import {
  DIR_DX, DIR_DY, DR_DOWN, DR_DOWNRIGHT, DR_LEFT, DR_RIGHT, DR_UP, DR_UPLEFT, DR_UPRIGHT,
  getDistance, getNextDirection, nextDir, nextPos, prevDir,
} from './direction';

describe('direction table', () => {
  it('is clockwise from north with y growing down', () => {
    expect(DIR_DX).toEqual([0, 1, 1, 1, 0, -1, -1, -1]);
    expect(DIR_DY).toEqual([-1, -1, 0, 1, 1, 1, 0, -1]);
  });

  it('nextPos moves 1 cell (walk) or 2 cells (run)', () => {
    expect(nextPos(10, 10, DR_UPRIGHT)).toEqual({ x: 11, y: 9 });
    expect(nextPos(10, 10, DR_LEFT, 2)).toEqual({ x: 8, y: 10 });
  });
});

describe('getNextDirection', () => {
  it('gives the 8 basic directions', () => {
    expect(getNextDirection(0, 0, 0, -5)).toBe(DR_UP);
    expect(getNextDirection(0, 0, 5, -5)).toBe(DR_UPRIGHT);
    expect(getNextDirection(0, 0, 5, 0)).toBe(DR_RIGHT);
    expect(getNextDirection(10, 10, 9, 9)).toBe(DR_UPLEFT);
  });

  it('defaults to DOWN for the same cell', () => {
    expect(getNextDirection(5, 5, 5, 5)).toBe(DR_DOWN);
  });

  it('copies the Delphi near-axis rules, including the asymmetric y test', () => {
    expect(getNextDirection(10, 10, 11, 20)).toBe(DR_DOWN); // |dy| > 2 and x within 1 -> flagx 0
    expect(getNextDirection(10, 10, 20, 9)).toBe(DR_RIGHT); // |dx| > 2, sy > dy-1 and sy <= dy+1 -> flagy 0
    expect(getNextDirection(10, 10, 20, 11)).toBe(DR_DOWNRIGHT); // sy > dy-1 fails (10 > 10) -> flagy stays 1
  });
});

describe('prevDir / nextDir / getDistance', () => {
  it('turns one step and wraps', () => {
    expect(prevDir(0)).toBe(7);
    expect(prevDir(3)).toBe(2);
    expect(nextDir(7)).toBe(0);
    expect(nextDir(3)).toBe(4);
  });

  it('uses the larger axis distance', () => {
    expect(getDistance(0, 0, 3, -5)).toBe(5);
  });
});
```

`packages/shared/src/game/movement.test.ts`:

```ts
import { describe, expect, it } from 'vitest';
import { buildMapBytes } from '../map/buildMap';
import { parseMap } from '../map/mapFile';
import { DR_RIGHT } from './direction';
import { canRunTo, canWalkTo, isBlockedCell, walkGridFromMap } from './movement';

const map = parseMap(buildMapBytes(5, 4, {
  '1,1': { bkImg: 0x8000 | 3 },
  '2,1': { frImg: 0x8000 | 5 },
  '3,1': { bkImg: 3, frImg: 5 },
}));
const grid = walkGridFromMap(map);
const nobody = (): boolean => false;

describe('isBlockedCell', () => {
  it('blocks on bit 0x8000 of wBkImg or wFrImg (Envir.pas:952-961)', () => {
    expect(isBlockedCell(map.cell(1, 1))).toBe(true);
    expect(isBlockedCell(map.cell(2, 1))).toBe(true);
    expect(isBlockedCell(map.cell(3, 1))).toBe(false);
  });
});

describe('walkGridFromMap', () => {
  it('marks blocked cells and everything outside the map as not walkable', () => {
    expect(grid.width).toBe(5);
    expect(grid.height).toBe(4);
    expect(grid.isWalkable(0, 0)).toBe(true);
    expect(grid.isWalkable(1, 1)).toBe(false);
    expect(grid.isWalkable(2, 1)).toBe(false);
    expect(grid.isWalkable(3, 1)).toBe(true);
    expect(grid.isWalkable(-1, 0)).toBe(false);
    expect(grid.isWalkable(5, 0)).toBe(false);
    expect(grid.isWalkable(0, 4)).toBe(false);
  });
});

describe('canWalkTo / canRunTo', () => {
  it('needs a walkable cell without a person', () => {
    expect(canWalkTo(grid, nobody, 0, 0)).toBe(true);
    expect(canWalkTo(grid, (x, y) => x === 0 && y === 0, 0, 0)).toBe(false);
    expect(canWalkTo(grid, nobody, 1, 1)).toBe(false);
  });

  it('run needs both the middle and the landing cell free', () => {
    expect(canRunTo(grid, nobody, 0, 1, DR_RIGHT)).toBe(false); // middle (1,1) blocked
    expect(canRunTo(grid, nobody, 0, 2, DR_RIGHT)).toBe(true);
    expect(canRunTo(grid, (x, y) => x === 2 && y === 2, 0, 2, DR_RIGHT)).toBe(false);
    expect(canRunTo(grid, (x, y) => x === 1 && y === 2, 0, 2, DR_RIGHT)).toBe(false);
  });
});
```

- [ ] **Step 3: Run the tests to see them fail**

Run: `npx vitest run packages/shared/src/game`
Expected: FAIL, `Failed to resolve import "./direction"` and `"./movement"`.

- [ ] **Step 4: Write `packages/shared/src/game/direction.ts`**

```ts
// Directions (MirClient/Grobal2.pas:17-24): clockwise from north, y grows downward.
export const DR_UP = 0;
export const DR_UPRIGHT = 1;
export const DR_RIGHT = 2;
export const DR_DOWNRIGHT = 3;
export const DR_DOWN = 4;
export const DR_DOWNLEFT = 5;
export const DR_LEFT = 6;
export const DR_UPLEFT = 7;

export const DIR_DX: readonly number[] = [0, 1, 1, 1, 0, -1, -1, -1];
export const DIR_DY: readonly number[] = [-1, -1, 0, 1, 1, 1, 0, -1];

/** ClFunc.pas:357-383 GetNextPosXY (step 1) and GetNextRunXY (step 2); ObjBase.pas:2007-2037 WalkTo. */
export function nextPos(x: number, y: number, dir: number, step = 1): { x: number; y: number } {
  return { x: x + DIR_DX[dir & 7] * step, y: y + DIR_DY[dir & 7] * step };
}

/** ClFunc.pas:399-423 = M2Share.pas:3488-3515 GetNextDirection (both copies are equal, including the asymmetric y test). */
export function getNextDirection(sx: number, sy: number, dx: number, dy: number): number {
  let flagx: number;
  if (sx < dx) flagx = 1;
  else if (sx === dx) flagx = 0;
  else flagx = -1;
  if (Math.abs(sy - dy) > 2 && sx >= dx - 1 && sx <= dx + 1) flagx = 0;

  let flagy: number;
  if (sy < dy) flagy = 1;
  else if (sy === dy) flagy = 0;
  else flagy = -1;
  if (Math.abs(sx - dx) > 2 && sy > dy - 1 && sy <= dy + 1) flagy = 0;

  if (flagx === 0 && flagy === -1) return DR_UP;
  if (flagx === 1 && flagy === -1) return DR_UPRIGHT;
  if (flagx === 1 && flagy === 0) return DR_RIGHT;
  if (flagx === 1 && flagy === 1) return DR_DOWNRIGHT;
  if (flagx === 0 && flagy === 1) return DR_DOWN;
  if (flagx === -1 && flagy === 1) return DR_DOWNLEFT;
  if (flagx === -1 && flagy === 0) return DR_LEFT;
  if (flagx === -1 && flagy === -1) return DR_UPLEFT;
  return DR_DOWN;
}

/** ClFunc.pas:594-599 PrivDir: one step counter-clockwise. */
export function prevDir(dir: number): number {
  return dir - 1 < 0 ? 7 : dir - 1;
}

/** ClFunc.pas:600-605 NextDir: one step clockwise. */
export function nextDir(dir: number): number {
  return dir + 1 > 7 ? 0 : dir + 1;
}

/** ClFunc.pas:352-355 GetDistance. */
export function getDistance(sx: number, sy: number, dx: number, dy: number): number {
  return Math.max(Math.abs(sx - dx), Math.abs(sy - dy));
}
```

- [ ] **Step 5: Write `packages/shared/src/game/movement.ts`**

```ts
// Walk and run rules shared by the client (prediction) and the server (authority).
// Server: Envir.pas:392-430 CanWalk, ObjBase.pas:9244-9340 RunTo. Client: PlayScn.pas:2016-2080 CanWalk/CanRun.
import type { MapCell, MirMap } from '../map/mapFile';
import { nextPos } from './direction';

/** Envir.pas:952-961: chFlag 1 if wBkImg & $8000, chFlag 2 if wFrImg & $8000; any flag blocks. Client: MapUnit.pas:320 CanMove. */
export function isBlockedCell(cell: MapCell): boolean {
  return (cell.bkImg & 0x8000) !== 0 || (cell.frImg & 0x8000) !== 0;
}

export interface WalkGrid {
  readonly width: number;
  readonly height: number;
  /** False for blocked cells and for cells outside the map. */
  isWalkable(x: number, y: number): boolean;
}

export function walkGridFromMap(map: MirMap): WalkGrid {
  const { width, height } = map;
  const cells = new Uint8Array(width * height);
  for (let x = 0; x < width; x++) {
    for (let y = 0; y < height; y++) cells[y * width + x] = isBlockedCell(map.cell(x, y)) ? 0 : 1;
  }
  return {
    width,
    height,
    isWalkable: (x: number, y: number): boolean =>
      x >= 0 && y >= 0 && x < width && y < height && cells[y * width + x] === 1,
  };
}

/** True if a living, visible actor stands on the cell. */
export type Occupied = (x: number, y: number) => boolean;

/** Envir.CanWalk(x, y, False) / PlayScene.CanWalk: walkable map cell and nobody on it. */
export function canWalkTo(grid: WalkGrid, occupied: Occupied, x: number, y: number): boolean {
  return grid.isWalkable(x, y) && !occupied(x, y);
}

/** RunTo / PlayScene.CanRun: the middle and the landing cell must both pass canWalkTo. */
export function canRunTo(grid: WalkGrid, occupied: Occupied, x: number, y: number, dir: number): boolean {
  const mid = nextPos(x, y, dir, 1);
  const land = nextPos(x, y, dir, 2);
  return canWalkTo(grid, occupied, mid.x, mid.y) && canWalkTo(grid, occupied, land.x, land.y);
}
```

- [ ] **Step 6: Run the tests to see them pass**

Run: `npx vitest run packages/shared/src/game`
Expected: PASS, 2 files, 11 tests.

- [ ] **Step 7: Commit**

```bash
git add packages/shared/src/map/buildMap.ts packages/shared/src/game
git commit -m "shared: directions, GetNextDirection and walk/run rules"
```

---

### Task 3: Feature packing, hair encoding and name rules (`shared`)

**Files:**
- Create: `packages/shared/src/game/feature.ts`, `packages/shared/src/game/rules.ts`
- Test: `packages/shared/src/game/feature.test.ts`, `packages/shared/src/game/rules.test.ts`

- [ ] **Step 1: Write the failing tests**

`packages/shared/src/game/feature.test.ts`:

```ts
import { describe, expect, it } from 'vitest';
import {
  bodyOffset, CREATE_HAIR_STYLES, dressOf, hairOf, hairOffset, makeHumanFeature, nakedHumanFeature,
  raceOf, sexOfDress, weaponOf, weaponOffset,
} from './feature';

describe('feature packing (Grobal2.pas:2660-2706)', () => {
  it('packs race | weapon<<8 | hair<<16 | dress<<24 as an unsigned value', () => {
    const f = makeHumanFeature(0, 3, 4, 5);
    expect(f).toBe((3 << 24) + (5 << 16) + (4 << 8));
    expect([raceOf(f), dressOf(f), weaponOf(f), hairOf(f)]).toEqual([0, 3, 4, 5]);
    expect(makeHumanFeature(0, 255, 0, 0)).toBe(4278190080);
  });

  it('a naked human has dress = weapon = sex (ObjBase.pas:19992-20012)', () => {
    const f = nakedHumanFeature(1, 3);
    expect([dressOf(f), weaponOf(f), hairOf(f)]).toEqual([1, 1, 3]);
  });
});

describe('library offsets', () => {
  it('hair: 600 * (2h + sex) for h >= 1, none for h = 0, h clamped to 15', () => {
    expect(hairOffset(0, 1)).toBe(-1);
    expect(hairOffset(3, 0)).toBe(3600);
    expect(hairOffset(3, 1)).toBe(4200);
    expect(hairOffset(99, 0)).toBe(18000);
  });

  it('weapon only from 2 up; body = 600 * dress; sex = dress mod 2', () => {
    expect(weaponOffset(1)).toBe(-1);
    expect(weaponOffset(2)).toBe(1200);
    expect(bodyOffset(1)).toBe(600);
    expect(sexOfDress(3)).toBe(1);
  });

  it('offers hair styles 3..10 at creation', () => {
    expect(CREATE_HAIR_STYLES).toEqual([3, 4, 5, 6, 7, 8, 9, 10]);
  });
});
```

`packages/shared/src/game/rules.test.ts`:

```ts
import { describe, expect, it } from 'vitest';
import { charNameWidth, isValidAccountName, isValidCharName, isValidPassword } from './rules';

describe('isValidAccountName (LSShare.pas:169-191)', () => {
  it('accepts 1..10 characters in 0..z', () => {
    expect(isValidAccountName('abc123')).toBe(true);
    expect(isValidAccountName('a_b')).toBe(true);
    expect(isValidAccountName('')).toBe(false);
    expect(isValidAccountName('abcdefghijk')).toBe(false);
    expect(isValidAccountName('ab c')).toBe(false);
    expect(isValidAccountName('a{b')).toBe(false);
  });
});

describe('isValidPassword', () => {
  it('accepts 1..10 printable ASCII characters', () => {
    expect(isValidPassword('pw')).toBe(true);
    expect(isValidPassword('')).toBe(false);
    expect(isValidPassword('12345678901')).toBe(false);
    expect(isValidPassword('p w')).toBe(false);
  });
});

describe('isValidCharName (UsrSoc.pas:758-791)', () => {
  it('needs 3..14 bytes (non-ASCII counts 2), trimmed, without the forbidden characters', () => {
    expect(isValidCharName('Ann')).toBe(true);
    expect(isValidCharName('An')).toBe(false);
    expect(isValidCharName('Ann Lee')).toBe(false);
    expect(isValidCharName('abc_')).toBe(false);
    expect(isValidCharName(' Ann')).toBe(false);
    expect(isValidCharName('abcdefghijklmno')).toBe(false);
    expect(isValidCharName('张三丰')).toBe(true);
    expect(isValidCharName('A　B')).toBe(false);
    expect(charNameWidth('张三')).toBe(4);
  });
});
```

- [ ] **Step 2: Run the tests to see them fail**

Run: `npx vitest run packages/shared/src/game/feature.test.ts packages/shared/src/game/rules.test.ts`
Expected: FAIL, `Failed to resolve import "./feature"` and `"./rules"`.

- [ ] **Step 3: Write `packages/shared/src/game/feature.ts`**

```ts
// Actor feature packing and human library offsets.
// Feature = MakeLong(MakeWord(race, weapon), MakeWord(hair, dress)) (Grobal2.pas:2660-2706).

/** Actor.pas:15 HUMANFRAME: frames per human appearance block. */
export const HUMAN_FRAME = 600;

export function makeHumanFeature(race: number, dress: number, weapon: number, hair: number): number {
  return (((dress & 0xff) << 24) | ((hair & 0xff) << 16) | ((weapon & 0xff) << 8) | (race & 0xff)) >>> 0;
}

export const raceOf = (f: number): number => f & 0xff;
export const weaponOf = (f: number): number => (f >>> 8) & 0xff;
export const hairOf = (f: number): number => (f >>> 16) & 0xff;
export const dressOf = (f: number): number => (f >>> 24) & 0xff;

/** ObjBase.pas:19992-20012 GetFeature without items: dress = 0*2 + gender, weapon = 0*2 + gender. */
export function nakedHumanFeature(sex: number, hair: number): number {
  return makeHumanFeature(0, sex, sex, hair);
}

/** PlayScn.pas:2262: sex = dress mod 2. */
export function sexOfDress(dress: number): number {
  return dress % 2;
}

/** Actor.pas:1903 m_nBodyOffset = HUMANFRAME * dress. */
export function bodyOffset(dress: number): number {
  return HUMAN_FRAME * dress;
}

/** Actor.pas:3752-3768, 3835: weapon drawn only if weapon >= 2; offset HUMANFRAME * weapon. -1 = none. */
export function weaponOffset(weapon: number): number {
  return weapon >= 2 ? HUMAN_FRAME * weapon : -1;
}

/**
 * Hair encoding for mir2-web (we own both ends): the feature hair byte is the style index h, 0 = no hair.
 * Delphi does not agree with itself here: the server packs m_btHair*2+gender (ObjBase.pas:20011), while
 * the client treats the byte as a style and computes HUMANFRAME*(2h+sex) (Actor.pas:3186-3192). We keep
 * the client formula. Library: hair2 from "Legend of mirt" (Shanda hair.wzl is an empty stub):
 * 19200 frames = 16 styles x 2 sexes.
 */
export const HAIR_STYLE_COUNT = 16;

/** Actor.pas:3186-3192: h clamped to haircount-1; offset HUMANFRAME*(2h+sex) if h >= 1, else -1 (no hair). */
export function hairOffset(hair: number, sex: number): number {
  const h = Math.min(hair, HAIR_STYLE_COUNT - 1);
  return h >= 1 ? HUMAN_FRAME * (2 * h + sex) : -1;
}

/** Styles whose 600-frame blocks in hair2 hold a full set for both sexes (probe 2026-11-14). */
export const CREATE_HAIR_STYLES: readonly number[] = [3, 4, 5, 6, 7, 8, 9, 10];
```

- [ ] **Step 4: Write `packages/shared/src/game/rules.ts`**

```ts
// Account and character rules from the Delphi login and DB servers.

/** M2Share.pas:130-132. */
export const JOB_WARRIOR = 0;
export const JOB_WIZARD = 1;
export const JOB_TAOIST = 2;

/** DBServer/UsrSoc.pas:812: ChrCountOfAccount(sAccount) < 2. */
export const MAX_CHARACTERS_PER_ACCOUNT = 2;

/** Common/Grobal2.pas:16 ActorNameLen (bytes in GBK). */
export const ACTOR_NAME_LEN = 14;

/** LoginSrv/LSShare.pas:169-191 CheckAccountName: every char in '0'..'z' (GBK pairs are not supported here); String[10]. */
export function isValidAccountName(s: string): boolean {
  if (s.length < 1 || s.length > 10) return false;
  for (let i = 0; i < s.length; i++) {
    const c = s.charCodeAt(i);
    if (c < 0x30 || c > 0x7a) return false;
  }
  return true;
}

/** TUserEntry.sPassword String[10] (Common/Grobal2.pas:594); printable ASCII only. */
export function isValidPassword(s: string): boolean {
  if (s.length < 1 || s.length > 10) return false;
  for (let i = 0; i < s.length; i++) {
    const c = s.charCodeAt(i);
    if (c < 0x21 || c > 0x7e) return false;
  }
  return true;
}

/** DBServer/UsrSoc.pas:758-791: characters a new name must not contain. */
const FORBIDDEN = new Set(' /@?\'"\\.,:;`~!#$%^&*()-_+=|[{]}');

/** Name length in GBK bytes: ASCII 1, other 2. */
export function charNameWidth(s: string): number {
  let n = 0;
  for (const ch of s) n += ch.codePointAt(0)! < 0x80 ? 1 : 2;
  return n;
}

/**
 * UsrSoc.pas:782-813: trimmed, 3..ActorNameLen bytes, no forbidden character. GBK lead byte $A1
 * (full-width punctuation and the ideographic space) maps to U+3000..U+303F.
 */
export function isValidCharName(s: string): boolean {
  if (s !== s.trim()) return false;
  const width = charNameWidth(s);
  if (width < 3 || width > ACTOR_NAME_LEN) return false;
  for (const ch of s) {
    const c = ch.codePointAt(0)!;
    if (c < 0x20 || c === 0x7f || FORBIDDEN.has(ch) || (c >= 0x3000 && c <= 0x303f)) return false;
  }
  return true;
}
```

- [ ] **Step 5: Run the tests to see them pass**

Run: `npx vitest run packages/shared/src/game/feature.test.ts packages/shared/src/game/rules.test.ts`
Expected: PASS, 2 files, 8 tests.

- [ ] **Step 6: Commit**

```bash
git add packages/shared/src/game/feature.ts packages/shared/src/game/feature.test.ts packages/shared/src/game/rules.ts packages/shared/src/game/rules.test.ts
git commit -m "shared: feature packing, hair encoding and name rules"
```

---

### Task 4: Protocol idents and binary framing (`shared`)

**Files:**
- Create: `packages/shared/src/protocol/idents.ts`, `packages/shared/src/protocol/codec.ts`
- Test: `packages/shared/src/protocol/codec.test.ts`

- [ ] **Step 1: Write the failing test**

`packages/shared/src/protocol/codec.test.ts`:

```ts
import { describe, expect, it } from 'vitest';
import { BodyReader, BodyWriter, decodeBatch, encodeBatch, makeMessage, ProtocolError } from './codec';
import * as I from './idents';

describe('idents', () => {
  it('keep the Delphi numbers and put custom idents at 60000+', () => {
    expect([I.CM_IDPASSWORD, I.CM_WALK, I.CM_RUN, I.CM_TURN]).toEqual([2001, 3011, 3013, 3010]);
    expect([I.SM_TURN, I.SM_WALK, I.SM_RUN, I.SM_DISAPPEAR, I.SM_LOGON, I.SM_NEWMAP]).toEqual([10, 11, 13, 30, 50, 51]);
    expect(I.SM_ACTION_GOOD).toBeGreaterThanOrEqual(I.CUSTOM_IDENT_MIN);
    expect(I.SM_ACTION_FAIL).toBeGreaterThanOrEqual(I.CUSTOM_IDENT_MIN);
  });
});

describe('encodeBatch / decodeBatch', () => {
  it('writes the 12-byte header, the body length and the body, little-endian', () => {
    const m = makeMessage(I.SM_WALK, { recog: -2, param: 289, tag: 618, series: 0x0102 }, new Uint8Array([9, 8]));
    expect([...encodeBatch([m])]).toEqual([
      0xfe, 0xff, 0xff, 0xff, 0x0b, 0x00, 0x21, 0x01, 0x6a, 0x02, 0x02, 0x01, 0x02, 0x00, 0x09, 0x08,
    ]);
  });

  it('round-trips several messages in one batch', () => {
    const msgs = [
      makeMessage(I.CM_WALK, { recog: 123456, tag: 3 }),
      makeMessage(I.SM_USERNAME, { recog: 7, param: 255 }, new Uint8Array([1, 2, 3])),
      makeMessage(I.SM_ACTION_GOOD),
    ];
    expect(decodeBatch(encodeBatch(msgs))).toEqual(msgs);
  });

  it('rejects empty and truncated batches', () => {
    expect(() => decodeBatch(new Uint8Array(0))).toThrow(ProtocolError);
    const bytes = encodeBatch([makeMessage(I.SM_WALK, {}, new Uint8Array([1, 2, 3]))]);
    expect(() => decodeBatch(bytes.subarray(0, 10))).toThrow(ProtocolError);
    expect(() => decodeBatch(bytes.subarray(0, bytes.length - 1))).toThrow(ProtocolError);
  });

  it('refuses header values outside u16', () => {
    expect(() => encodeBatch([makeMessage(I.SM_WALK, { param: 70000 })])).toThrow(RangeError);
  });
});

describe('BodyWriter / BodyReader', () => {
  it('round-trips u8, u16, u32, i32 and UTF-8 strings', () => {
    const body = new BodyWriter().u8(200).u16(65535).u32(0xffffffff).i32(-5).str('张三 abc').finish();
    const r = new BodyReader(body);
    expect([r.u8(), r.u16(), r.u32(), r.i32(), r.str()]).toEqual([200, 65535, 0xffffffff, -5, '张三 abc']);
    r.end();
  });

  it('throws ProtocolError on short bodies, extra bytes and bad UTF-8', () => {
    expect(() => new BodyReader(new Uint8Array([1])).u16()).toThrow(ProtocolError);
    const r = new BodyReader(new Uint8Array([1, 2]));
    r.u8();
    expect(() => r.end()).toThrow(ProtocolError);
    expect(() => new BodyReader(new Uint8Array([1, 0, 0xff])).str()).toThrow(ProtocolError);
  });

  it('refuses values outside the field range', () => {
    expect(() => new BodyWriter().u8(256)).toThrow(RangeError);
    expect(() => new BodyWriter().u32(-1)).toThrow(RangeError);
  });
});
```

- [ ] **Step 2: Run the test to see it fail**

Run: `npx vitest run packages/shared/src/protocol`
Expected: FAIL, `Failed to resolve import "./codec"`.

- [ ] **Step 3: Write `packages/shared/src/protocol/idents.ts`**

```ts
// Message idents. Numbers are the Delphi values (Common/Grobal2.pas, line in comments).
// mir2-web custom idents use 60000-60999 (Delphi sends those as raw strings, not as TDefaultMessage).

// Client -> server
export const CM_QUERYCHR = 100; // :114
export const CM_NEWCHR = 101; // :115
export const CM_DELCHR = 102; // :116
export const CM_SELCHR = 103; // :117
export const CM_IDPASSWORD = 2001; // :171
export const CM_ADDNEWUSER = 2002; // :172
export const CM_TURN = 3010; // :177
export const CM_WALK = 3011; // :178
export const CM_RUN = 3013; // :180

// Server -> client
export const SM_TURN = 10; // :199
export const SM_WALK = 11; // :200
export const SM_RUN = 13; // :202
export const SM_DISAPPEAR = 30; // :220
export const SM_USERNAME = 42; // :228
export const SM_LOGON = 50; // :234
export const SM_NEWMAP = 51; // :235
export const SM_PASSWD_FAIL = 503; // :258
export const SM_NEWID_SUCCESS = 504; // :259
export const SM_NEWID_FAIL = 505; // :260
export const SM_QUERYCHR = 520; // :263
export const SM_NEWCHR_SUCCESS = 521; // :264
export const SM_NEWCHR_FAIL = 522; // :265
export const SM_DELCHR_SUCCESS = 523; // :266
export const SM_DELCHR_FAIL = 524; // :267
export const SM_STARTPLAY = 525; // :268
export const SM_STARTFAIL = 526; // :269
export const SM_PASSOK_SELECTSERVER = 529; // :272

// mir2-web custom range
export const CUSTOM_IDENT_MIN = 60000;
/** Delphi '+GOOD/<tick>' (sSTATUS_GOOD, Common/Grobal2.pas:1335): the last CM_TURN/CM_WALK/CM_RUN was accepted (ObjBase.pas:4916, 4964, 5067). */
export const SM_ACTION_GOOD = 60001;
/** Delphi '+FAIL/<tick>' (sSTATUS_FAIL, Common/Grobal2.pas:1336): rejected; the client snaps back (ClMain.pas:4005-4011). */
export const SM_ACTION_FAIL = 60002;
```

- [ ] **Step 4: Write `packages/shared/src/protocol/codec.ts`**

```ts
// Binary framing (spec section 5). One WebSocket binary message = a batch of game messages.
// Each message: the 12-byte TDefaultMessage header (Common/Grobal2.pas:498-504), little-endian:
//   i32 Recog, u16 Ident, u16 Param, u16 Tag, u16 Series
// then u16 bodyLength and the body bytes. Strings in bodies: u16 byte length + UTF-8.

export const HEADER_SIZE = 12;
export const FRAME_OVERHEAD = HEADER_SIZE + 2;
export const MAX_BODY_LENGTH = 0xffff;

export interface GameMessage {
  recog: number;
  ident: number;
  param: number;
  tag: number;
  series: number;
  body: Uint8Array;
}

/** Malformed input from the other side. The server closes the connection on it. */
export class ProtocolError extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'ProtocolError';
  }
}

const EMPTY = new Uint8Array(0);
const encoder = new TextEncoder();
const decoder = new TextDecoder('utf-8', { fatal: true });

export function makeMessage(
  ident: number,
  fields: { recog?: number; param?: number; tag?: number; series?: number } = {},
  body: Uint8Array = EMPTY,
): GameMessage {
  return { recog: fields.recog ?? 0, ident, param: fields.param ?? 0, tag: fields.tag ?? 0, series: fields.series ?? 0, body };
}

function checkInt(name: string, v: number, min: number, max: number): void {
  if (!Number.isInteger(v) || v < min || v > max) throw new RangeError(`${name} value ${v} is outside ${min}..${max}`);
}

export function encodeBatch(msgs: readonly GameMessage[]): Uint8Array {
  let size = 0;
  for (const m of msgs) {
    checkInt('body length', m.body.length, 0, MAX_BODY_LENGTH);
    size += FRAME_OVERHEAD + m.body.length;
  }
  const out = new Uint8Array(size);
  const v = new DataView(out.buffer);
  let o = 0;
  for (const m of msgs) {
    checkInt('recog', m.recog, -0x80000000, 0x7fffffff);
    checkInt('ident', m.ident, 0, 0xffff);
    checkInt('param', m.param, 0, 0xffff);
    checkInt('tag', m.tag, 0, 0xffff);
    checkInt('series', m.series, 0, 0xffff);
    v.setInt32(o, m.recog, true);
    v.setUint16(o + 4, m.ident, true);
    v.setUint16(o + 6, m.param, true);
    v.setUint16(o + 8, m.tag, true);
    v.setUint16(o + 10, m.series, true);
    v.setUint16(o + 12, m.body.length, true);
    out.set(m.body, o + FRAME_OVERHEAD);
    o += FRAME_OVERHEAD + m.body.length;
  }
  return out;
}

export function decodeBatch(bytes: Uint8Array): GameMessage[] {
  if (bytes.length === 0) throw new ProtocolError('empty batch');
  const v = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const out: GameMessage[] = [];
  let o = 0;
  while (o < bytes.length) {
    if (bytes.length - o < FRAME_OVERHEAD) throw new ProtocolError(`truncated header at byte ${o}`);
    const len = v.getUint16(o + 12, true);
    if (bytes.length - o - FRAME_OVERHEAD < len) throw new ProtocolError(`truncated body at byte ${o}`);
    out.push({
      recog: v.getInt32(o, true),
      ident: v.getUint16(o + 4, true),
      param: v.getUint16(o + 6, true),
      tag: v.getUint16(o + 8, true),
      series: v.getUint16(o + 10, true),
      body: bytes.slice(o + FRAME_OVERHEAD, o + FRAME_OVERHEAD + len),
    });
    o += FRAME_OVERHEAD + len;
  }
  return out;
}

export class BodyWriter {
  private readonly bytes: number[] = [];

  u8(v: number): this {
    checkInt('u8', v, 0, 0xff);
    this.bytes.push(v);
    return this;
  }

  u16(v: number): this {
    checkInt('u16', v, 0, 0xffff);
    this.bytes.push(v & 0xff, v >>> 8);
    return this;
  }

  u32(v: number): this {
    checkInt('u32', v, 0, 0xffffffff);
    this.bytes.push(v & 0xff, (v >>> 8) & 0xff, (v >>> 16) & 0xff, (v >>> 24) & 0xff);
    return this;
  }

  i32(v: number): this {
    checkInt('i32', v, -0x80000000, 0x7fffffff);
    return this.u32(v >>> 0);
  }

  str(s: string): this {
    const b = encoder.encode(s);
    this.u16(b.length);
    for (const x of b) this.bytes.push(x);
    return this;
  }

  finish(): Uint8Array {
    return Uint8Array.from(this.bytes);
  }
}

export class BodyReader {
  private o = 0;
  private readonly v: DataView;

  constructor(private readonly b: Uint8Array) {
    this.v = new DataView(b.buffer, b.byteOffset, b.byteLength);
  }

  private need(n: number): void {
    if (this.o + n > this.b.length) {
      throw new ProtocolError(`body too short: need ${n} bytes at offset ${this.o} of ${this.b.length}`);
    }
  }

  u8(): number {
    this.need(1);
    return this.v.getUint8(this.o++);
  }

  u16(): number {
    this.need(2);
    const x = this.v.getUint16(this.o, true);
    this.o += 2;
    return x;
  }

  u32(): number {
    this.need(4);
    const x = this.v.getUint32(this.o, true);
    this.o += 4;
    return x;
  }

  i32(): number {
    this.need(4);
    const x = this.v.getInt32(this.o, true);
    this.o += 4;
    return x;
  }

  str(): string {
    const n = this.u16();
    this.need(n);
    const s = this.b.subarray(this.o, this.o + n);
    this.o += n;
    try {
      return decoder.decode(s);
    } catch {
      throw new ProtocolError('string is not valid UTF-8');
    }
  }

  /** Throws if bytes are left over. */
  end(): void {
    if (this.o !== this.b.length) throw new ProtocolError(`${this.b.length - this.o} unexpected bytes at the end of the body`);
  }
}
```

- [ ] **Step 5: Run the test to see it pass**

Run: `npx vitest run packages/shared/src/protocol`
Expected: PASS, 1 file, 8 tests.

- [ ] **Step 6: Commit**

```bash
git add packages/shared/src/protocol
git commit -m "shared: protocol idents and binary batch framing"
```

---

### Task 5: Message body codecs (`shared`)

**Files:**
- Create: `packages/shared/src/protocol/messages.ts`
- Test: `packages/shared/src/protocol/messages.test.ts`

Body layouts used in M1 (header fields not listed are 0):

| Ident | Header | Body |
|---|---|---|
| `CM_IDPASSWORD`, `CM_ADDNEWUSER` | — | `str account, str password` |
| `SM_PASSWD_FAIL` / `SM_NEWID_FAIL` | Recog = code | — |
| `SM_PASSOK_SELECTSERVER` | Series = 1 | `str serverName` |
| `CM_QUERYCHR` | — | — |
| `SM_QUERYCHR` | Recog = count, Tag = 1 | `u8 count`, per char: `str name, u8 job, u8 hair, u16 level, u8 sex, u8 selected` |
| `CM_NEWCHR` | — | `str name, u8 hair, u8 job, u8 sex` |
| `SM_NEWCHR_FAIL` | Recog = code | — |
| `CM_DELCHR`, `CM_SELCHR` | — | `str name` |
| `SM_NEWMAP` | Recog id, Param x, Tag y | `str mapName` |
| `SM_LOGON` | Recog id, Param x, Tag y, Series `MakeWord(dir, light)` | `u32 feature, u32 status, u16 featureEx` |
| `SM_USERNAME` | Recog id, Param colour | `str name` |
| `CM_TURN`/`CM_WALK`/`CM_RUN` | Recog `MakeLong(x, y)`, Tag dir | — |
| `SM_WALK`/`SM_RUN` | Recog id, Param x, Tag y, Series `MakeWord(dir, light)` | `u32 feature, u32 status` |
| `SM_TURN` | same | `u32 feature, u32 status, str name, u8 nameColor` (empty name = none) |
| `SM_DISAPPEAR` | Recog id | — |
| other `SM_*` in M1 | — | — |

- [ ] **Step 1: Write the failing test**

`packages/shared/src/protocol/messages.test.ts`:

```ts
import { describe, expect, it } from 'vitest';
import { ProtocolError } from './codec';
import { CM_WALK } from './idents';
import {
  actionMessage, actorHeader, decodeCharDesc, decodeCharList, decodeCredentials, decodeEmpty, decodeLogon,
  decodeNewChar, decodeString, decodeTurn, encodeCharDesc, encodeCharList, encodeCredentials, encodeLogon,
  encodeNewChar, encodeString, encodeTurn, readAction,
} from './messages';

describe('body codecs round-trip', () => {
  it('credentials', () => {
    const c = { account: 'ann01', password: 'pw!' };
    expect(decodeCredentials(encodeCredentials(c))).toEqual(c);
  });

  it('character list', () => {
    const list = [
      { name: '张三丰', job: 2, hair: 3, level: 1, sex: 1, selected: true },
      { name: 'Bob', job: 0, hair: 10, level: 65535, sex: 0, selected: false },
    ];
    expect(decodeCharList(encodeCharList(list))).toEqual(list);
    expect(decodeCharList(encodeCharList([]))).toEqual([]);
  });

  it('new character', () => {
    const n = { name: 'Ann', hair: 4, job: 1, sex: 1 };
    expect(decodeNewChar(encodeNewChar(n))).toEqual(n);
  });

  it('single string, char desc, logon and turn bodies', () => {
    expect(decodeString(encodeString('0'))).toBe('0');
    expect(decodeCharDesc(encodeCharDesc({ feature: 0xffffffff, status: 0 }))).toEqual({ feature: 0xffffffff, status: 0 });
    const logon = { feature: 16974080, status: 0, featureEx: 0 };
    expect(decodeLogon(encodeLogon(logon))).toEqual(logon);
    const turn = { feature: 1, status: 2, name: 'Ann', nameColor: 255 };
    expect(decodeTurn(encodeTurn(turn))).toEqual(turn);
  });

  it('rejects extra bytes and non-empty bodies where none is expected', () => {
    const bytes = new Uint8Array([...encodeString('x'), 0]);
    expect(() => decodeString(bytes)).toThrow(ProtocolError);
    expect(() => decodeEmpty(new Uint8Array([1]))).toThrow(ProtocolError);
    decodeEmpty(new Uint8Array(0));
  });
});

describe('header helpers', () => {
  it('actionMessage packs MakeLong(x, y) into Recog and dir into Tag (ClMain.pas:3575-3583)', () => {
    const m = actionMessage(CM_WALK, 289, 618, 3);
    expect([m.ident, m.recog, m.tag, m.param, m.series]).toEqual([CM_WALK, 618 * 65536 + 289, 3, 0, 0]);
    expect(readAction(m)).toEqual({ x: 289, y: 618, dir: 3 });
  });

  it('actorHeader puts MakeWord(dir, light) in Series', () => {
    expect(actorHeader(5, 289, 618, 3, 2)).toEqual({ recog: 5, param: 289, tag: 618, series: 0x0203 });
  });
});
```

- [ ] **Step 2: Run the test to see it fail**

Run: `npx vitest run packages/shared/src/protocol/messages.test.ts`
Expected: FAIL, `Failed to resolve import "./messages"`.

- [ ] **Step 3: Write `packages/shared/src/protocol/messages.ts`**

```ts
// Typed bodies for the M1 messages (table in the M1 plan, Task 5). Every decoder rejects extra bytes.
import { hiWord, loWord, makeLong, makeWord } from '../util/delphi';
import { BodyReader, BodyWriter, makeMessage, type GameMessage } from './codec';

export interface Credentials {
  account: string;
  password: string;
}

export function encodeCredentials(c: Credentials): Uint8Array {
  return new BodyWriter().str(c.account).str(c.password).finish();
}

export function decodeCredentials(b: Uint8Array): Credentials {
  const r = new BodyReader(b);
  const c = { account: r.str(), password: r.str() };
  r.end();
  return c;
}

/** One SM_QUERYCHR entry (UsrSoc.pas:644-661: [*]name/job/hair/level/sex, '*' = last selected). */
export interface CharSummary {
  name: string;
  job: number;
  hair: number;
  level: number;
  sex: number;
  selected: boolean;
}

export function encodeCharList(list: readonly CharSummary[]): Uint8Array {
  const w = new BodyWriter().u8(list.length);
  for (const c of list) w.str(c.name).u8(c.job).u8(c.hair).u16(c.level).u8(c.sex).u8(c.selected ? 1 : 0);
  return w.finish();
}

export function decodeCharList(b: Uint8Array): CharSummary[] {
  const r = new BodyReader(b);
  const n = r.u8();
  const list: CharSummary[] = [];
  for (let i = 0; i < n; i++) {
    list.push({ name: r.str(), job: r.u8(), hair: r.u8(), level: r.u16(), sex: r.u8(), selected: r.u8() !== 0 });
  }
  r.end();
  return list;
}

/** CM_NEWCHR (ClMain.pas:3440-3446: account/name/hair/job/sex; the account comes from the session here). */
export interface NewCharRequest {
  name: string;
  hair: number;
  job: number;
  sex: number;
}

export function encodeNewChar(n: NewCharRequest): Uint8Array {
  return new BodyWriter().str(n.name).u8(n.hair).u8(n.job).u8(n.sex).finish();
}

export function decodeNewChar(b: Uint8Array): NewCharRequest {
  const r = new BodyReader(b);
  const n = { name: r.str(), hair: r.u8(), job: r.u8(), sex: r.u8() };
  r.end();
  return n;
}

/** Single-string bodies: CM_DELCHR, CM_SELCHR, SM_NEWMAP, SM_USERNAME, SM_PASSOK_SELECTSERVER. */
export function encodeString(s: string): Uint8Array {
  return new BodyWriter().str(s).finish();
}

export function decodeString(b: Uint8Array): string {
  const r = new BodyReader(b);
  const s = r.str();
  r.end();
  return s;
}

/** For messages without a body. */
export function decodeEmpty(b: Uint8Array): void {
  new BodyReader(b).end();
}

/** TCharDesc (Common/Grobal2.pas:719-722). */
export interface CharDesc {
  feature: number;
  status: number;
}

export function encodeCharDesc(d: CharDesc): Uint8Array {
  return new BodyWriter().u32(d.feature).u32(d.status).finish();
}

export function decodeCharDesc(b: Uint8Array): CharDesc {
  const r = new BodyReader(b);
  const d = { feature: r.u32(), status: r.u32() };
  r.end();
  return d;
}

/** SM_LOGON body (ObjBase.pas:16780-16800 SendLogon, TMessageBodyWL). */
export interface LogonBody extends CharDesc {
  featureEx: number;
}

export function encodeLogon(l: LogonBody): Uint8Array {
  return new BodyWriter().u32(l.feature).u32(l.status).u16(l.featureEx).finish();
}

export function decodeLogon(b: Uint8Array): LogonBody {
  const r = new BodyReader(b);
  const l = { feature: r.u32(), status: r.u32(), featureEx: r.u16() };
  r.end();
  return l;
}

/** SM_TURN body: TCharDesc + optional name and colour (ObjBase.pas:5430-5463). Empty name = no name. */
export interface TurnBody extends CharDesc {
  name: string;
  nameColor: number;
}

export function encodeTurn(t: TurnBody): Uint8Array {
  return new BodyWriter().u32(t.feature).u32(t.status).str(t.name).u8(t.nameColor).finish();
}

export function decodeTurn(b: Uint8Array): TurnBody {
  const r = new BodyReader(b);
  const t = { feature: r.u32(), status: r.u32(), name: r.str(), nameColor: r.u8() };
  r.end();
  return t;
}

/** ClMain.pas:3575-3583 SendActMsg: MakeDefaultMsg(ident, MakeLong(x, y), 0, dir, 0). */
export function actionMessage(ident: number, x: number, y: number, dir: number): GameMessage {
  return makeMessage(ident, { recog: makeLong(x, y), tag: dir });
}

/** UsrEngn.pas:1745-1775: x = LoWord(Recog), y = HiWord(Recog), dir = Tag. */
export function readAction(m: GameMessage): { x: number; y: number; dir: number } {
  return { x: loWord(m.recog), y: hiWord(m.recog), dir: m.tag };
}

/** Header of SM_TURN/WALK/RUN/LOGON: Recog id, Param x, Tag y, Series MakeWord(dir, light). */
export function actorHeader(id: number, x: number, y: number, dir: number, light = 0): { recog: number; param: number; tag: number; series: number } {
  return { recog: id, param: x, tag: y, series: makeWord(dir, light) };
}
```

- [ ] **Step 4: Run the test to see it pass**

Run: `npx vitest run packages/shared/src/protocol`
Expected: PASS, 2 files, 15 tests.

- [ ] **Step 5: Commit**

```bash
git add packages/shared/src/protocol/messages.ts packages/shared/src/protocol/messages.test.ts
git commit -m "shared: typed message bodies for login, select and movement"
```

---
### Task 6: Client library list, archive folders and map library scan (`shared` + `assets`)

**Files:**
- Create: `packages/shared/src/assets/clientLibraries.ts`, `packages/shared/src/map/objectLib.ts`, `packages/assets/src/mapLibraries.ts`, `packages/assets/src/scanMap.ts`
- Delete: `packages/shared/src/assets/m0Libraries.ts`
- Modify: `packages/assets/src/archive.ts`, `packages/assets/src/archive.test.ts`, `packages/assets/src/convert.ts`, `packages/assets/src/fetchSources.ts`, `packages/client/src/viewer/libBrowser.ts`, `packages/assets/package.json`, `package.json`
- Test: `packages/assets/src/mapLibraries.test.ts`

- [ ] **Step 1: Write the failing tests**

`packages/assets/src/mapLibraries.test.ts`:

```ts
import { describe, expect, it } from 'vitest';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import { scanMapLibraries } from './mapLibraries';

describe('scanMapLibraries', () => {
  it('finds the highest frame index per library, with animation and door offsets', () => {
    const map = parseMap(buildMapBytes(8, 4, {
      '0,0': { bkImg: 5 },
      '1,0': { bkImg: 9 }, // odd x: no background tile is drawn here
      '2,2': { bkImg: 0x8000 | 7 },
      '1,1': { midImg: 3 },
      '3,1': { frImg: 10 },
      '4,1': { frImg: 0x8000 | 20, area: 5, aniFrame: 0x80 | 4 },
      '5,1': { frImg: 30, area: 3, doorIndex: 0x81, doorOffset: 2 },
    }));
    expect(scanMapLibraries(map)).toEqual({
      maxTile: 6,
      maxSmTile: 2,
      maxObject: { objects: 9, objects6: 22, objects4: 31 },
    });
  });

  it('reports -1 for unused tile libraries', () => {
    expect(scanMapLibraries(parseMap(buildMapBytes(2, 2)))).toEqual({ maxTile: -1, maxSmTile: -1, maxObject: {} });
  });
});
```

Add these cases to `packages/assets/src/archive.test.ts`, inside `describe('libraryPrefix', ...)`, after the test `'uses the Legend of mirt folder for objects, without case'`:

```ts
  it('uses the Legend of mirt folder for objects6, weapon and hair2', () => {
    expect(libraryPrefix('objects6')).toBe(MIRT_PREFIX);
    expect(libraryPrefix('Weapon')).toBe(MIRT_PREFIX);
    expect(libraryPrefix('hair2')).toBe(MIRT_PREFIX);
  });
```

- [ ] **Step 2: Run the tests to see them fail**

Run: `npx vitest run packages/assets/src/mapLibraries.test.ts packages/assets/src/archive.test.ts`
Expected: FAIL: `Failed to resolve import "./mapLibraries"`, and `expected 'Shanda Mir 2/Legend of mir/data/' to be 'Shanda Mir 2/Legend of mirt/data/'`.

- [ ] **Step 3: Write `packages/shared/src/map/objectLib.ts`**

```ts
/** MShare.pas:783-800 GetObjs: btArea 0 -> Objects, n -> Objects{n+1}. */
export function objectLibName(area: number): string {
  return area === 0 ? 'objects' : `objects${area + 1}`;
}
```

- [ ] **Step 4: Write `packages/assets/src/mapLibraries.ts`**

```ts
// Which libraries (and up to which frame) a map needs.
// Tiles: PlayScn.pas:541-594 (background only at even x and y). Front objects: PlayScn.pas:1140-1160
// (frame = fr - 1 + animation step up to ani - 1 + open-door offset).
import type { MirMap } from '@mir2/shared/map/mapFile';
import { objectLibName } from '@mir2/shared/map/objectLib';

export interface MapLibraryUse {
  /** Highest Tiles index, -1 if none. */
  maxTile: number;
  /** Highest SmTiles index, -1 if none. */
  maxSmTile: number;
  /** Highest index per objects library. */
  maxObject: Record<string, number>;
}

export function scanMapLibraries(map: MirMap): MapLibraryUse {
  let maxTile = -1;
  let maxSmTile = -1;
  const maxObject: Record<string, number> = {};
  for (let x = 0; x < map.width; x++) {
    for (let y = 0; y < map.height; y++) {
      const c = map.cell(x, y);
      const bk = c.bkImg & 0x7fff;
      if (x % 2 === 0 && y % 2 === 0 && bk > 0) maxTile = Math.max(maxTile, bk - 1);
      if (c.midImg > 0) maxSmTile = Math.max(maxSmTile, c.midImg - 1);
      const fr = c.frImg & 0x7fff;
      if (fr === 0) continue;
      const ani = c.aniFrame & 0x7f;
      const door = (c.doorIndex & 0x7f) > 0 ? c.doorOffset & 0x7f : 0;
      const index = fr - 1 + (ani > 0 ? ani - 1 : 0) + door;
      const lib = objectLibName(c.area);
      maxObject[lib] = Math.max(maxObject[lib] ?? -1, index);
    }
  }
  return { maxTile, maxSmTile, maxObject };
}
```

- [ ] **Step 5: Replace `packages/assets/src/archive.ts`**

```ts
// Name matching for entries in the Shanda RAR (file names mix case).
export const SHANDA_DATA_PREFIX = 'Shanda Mir 2/Legend of mir/data/';
const MIRT_DATA_PREFIX = 'Shanda Mir 2/Legend of mirt/data/';

// Libraries taken from the "Legend of mirt" folder:
// - objects: in the default folder, objects.wzl (16,229,510 bytes, 2023) does not match Objects.wzx (2021):
//   5823 of 9999 frames fail. The mirt pair (both 2020-01-19) decodes 8359 frames, 1640 empty, 0 errors.
// - objects6, weapon: the default-folder .wzl files are partial on-demand downloads (objects6: 4012 of 7751
//   frames decode; weapon: 7892 of 45600). mirt: objects6 7279 decoded, weapon 29670 decoded, 0 errors.
// - hair2: Shanda hair.wzl is a 64-byte stub in every folder (all 3600 offsets are 0), so hair art comes
//   from hair2. mirt hair2: 19200 frames (16 styles x 2 sexes), 7512 decoded, 0 errors.
export const LIBRARY_PREFIX_OVERRIDES: Readonly<Record<string, string>> = {
  objects: MIRT_DATA_PREFIX,
  objects6: MIRT_DATA_PREFIX,
  weapon: MIRT_DATA_PREFIX,
  hair2: MIRT_DATA_PREFIX,
};

export function libraryPrefix(lib: string): string {
  return LIBRARY_PREFIX_OVERRIDES[lib.toLowerCase()] ?? SHANDA_DATA_PREFIX;
}

export function matchArchiveEntries(entries: readonly string[], libs: readonly string[]): { found: string[]; missing: string[] } {
  const byLower = new Map(entries.map((e) => [e.toLowerCase(), e]));
  const found: string[] = [];
  const missing: string[] = [];
  for (const lib of libs) {
    for (const ext of ['.wzl', '.wzx']) {
      const hit = byLower.get((libraryPrefix(lib) + lib + ext).toLowerCase());
      if (hit) found.push(hit);
      else missing.push(lib + ext);
    }
  }
  return { found, missing };
}
```

- [ ] **Step 6: Run the tests to see them pass**

Run: `npx vitest run packages/assets/src/mapLibraries.test.ts packages/assets/src/archive.test.ts`
Expected: PASS, 2 files, 8 tests.

- [ ] **Step 7: Replace the M0 library list**

Create `packages/shared/src/assets/clientLibraries.ts`:

```ts
// Libraries and maps that the client needs (M0 set + M1 additions).
// Map 0 uses btArea 0, 3, 5 -> objects, objects4, objects6 (check: npm run assets:scan-map).
// hair2 replaces hair (Shanda hair.wzl is an empty stub); weapon is converted for the weapon layer.
export const CLIENT_LIBRARIES = [
  'tiles', 'smtiles', 'objects', 'objects4', 'objects6', 'hum', 'hair2', 'weapon', 'mon3',
  'prguse', 'prguse2', 'prguse3', 'chrsel',
] as const;

export const CLIENT_MAPS = ['0'] as const;
```

Then run:

```bash
git rm -q packages/shared/src/assets/m0Libraries.ts
sed -i '' -e 's#@mir2/shared/assets/m0Libraries#@mir2/shared/assets/clientLibraries#' -e 's/M0_LIBRARIES/CLIENT_LIBRARIES/g' -e 's/M0_MAPS/CLIENT_MAPS/g' \
  packages/assets/src/convert.ts packages/assets/src/fetchSources.ts packages/client/src/viewer/libBrowser.ts
grep -rn "M0_\|m0Libraries" packages/*/src
```

Expected: the `grep` prints nothing.

- [ ] **Step 8: Write the CLI `packages/assets/src/scanMap.ts`**

```ts
// Lists the libraries and the highest frame index that each map needs, and checks them against
// CLIENT_LIBRARIES and the converted manifests. Exit code 1 if a library is missing or too short.
// Usage: npm run assets:scan-map [-- --maps 0,3]
import { existsSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { parseArgs } from 'node:util';
import type { LibraryManifest } from '@mir2/shared/assets/atlasFormat';
import { CLIENT_LIBRARIES, CLIENT_MAPS } from '@mir2/shared/assets/clientLibraries';
import { parseMap } from '@mir2/shared/map/mapFile';
import { scanMapLibraries } from './mapLibraries';
import { GEEM2_MAP_DIR, PUBLIC_ASSETS } from './paths';

const { values } = parseArgs({ options: { maps: { type: 'string' } } });
const maps = values.maps ? values.maps.split(',') : [...CLIENT_MAPS];
const listed = new Set<string>(CLIENT_LIBRARIES);

let failed = false;
for (const m of maps) {
  const use = scanMapLibraries(parseMap(readFileSync(path.join(GEEM2_MAP_DIR, `${m}.map`))));
  const needs: [string, number][] = [['tiles', use.maxTile], ['smtiles', use.maxSmTile], ...Object.entries(use.maxObject)];
  needs.sort((a, b) => a[0].localeCompare(b[0]));
  for (const [lib, max] of needs) {
    if (max < 0) continue;
    const manifest = path.join(PUBLIC_ASSETS, 'libs', lib, 'manifest.json');
    const count = existsSync(manifest) ? (JSON.parse(readFileSync(manifest, 'utf8')) as LibraryManifest).frameCount : -1;
    const ok = listed.has(lib) && count > max;
    failed ||= !ok;
    console.log(
      `${ok ? 'OK  ' : 'FAIL'} map ${m} ${lib.padEnd(10)} max index ${String(max).padStart(6)}  frames ` +
        `${count < 0 ? 'not converted' : count}${listed.has(lib) ? '' : '  (not in CLIENT_LIBRARIES)'}`,
    );
  }
}
process.exit(failed ? 1 : 0);
```

Add to `packages/assets/package.json` `scripts`: `"scan-map": "tsx src/scanMap.ts"`.
Add to the root `package.json` `scripts`, after `"assets:check"`: `"assets:scan-map": "npm run scan-map -w @mir2/assets --",`.

- [ ] **Step 9: Run all tests and the type check**

Run: `npm test && npm run typecheck`
Expected: all tests PASS; `tsc` prints nothing.

- [ ] **Step 10: Commit**

```bash
git add -A packages/shared/src/assets packages/shared/src/map/objectLib.ts packages/assets package.json packages/client/src/viewer/libBrowser.ts
git commit -m "assets: client library list, mirt folders for objects6/weapon/hair2, map library scan"
```

---

### Task 7: Fetch, convert and check the M1 libraries (real data)

No code. Generated files are git-ignored, so this task has no commit.

- [ ] **Step 1: Extract the new libraries from the archive**

Run: `npm run assets:fetch`
Expected (last lines): `Libraries: extracting 6 files ...`, then `Map 0: 700x700`, then `fetch: done`. (If it prints `Libraries: already extracted`, the files are there already.)

- [ ] **Step 2: Convert them**

Run: `npm run assets:convert -- --libs objects6,hair2,weapon`
Expected (times differ):

```
objects6     7751 frames  7279 decoded  472 empty  0 errors  (... s)
hair2       19200 frames  7512 decoded  11688 empty  0 errors  (... s)
weapon      45600 frames  29670 decoded  15930 empty  0 errors  (... s)
map 0: 700x700 copied
```

- [ ] **Step 3: Check all converted libraries**

Run: `npm run assets:check`
Expected: 13 lines that start with `OK`, among them `OK   hair2       19200 frames`, `OK   objects6     7751 frames`, `OK   weapon      45600 frames`; exit code 0; no `FAIL`.

- [ ] **Step 4: Check that map 0 has every library it needs**

Run: `npm run assets:scan-map`
Expected:

```
OK   map 0 objects    max index   8688  frames 9999
OK   map 0 objects4   max index   2846  frames 10062
OK   map 0 objects6   max index   1113  frames 7751
OK   map 0 smtiles    max index    175  frames 1276
OK   map 0 tiles      max index   1873  frames 31775
```

- [ ] **Step 5: Confirm that no art is staged**

Run: `git status --short`
Expected: no output.

---

### Task 8: Server package and password hashing

**Files:**
- Create: `packages/server/package.json`, `packages/server/src/config.ts`, `packages/server/src/auth/password.ts`
- Modify: `.gitignore`
- Test: `packages/server/src/auth/password.test.ts`

- [ ] **Step 1: Write `packages/server/package.json`**

```json
{
  "name": "@mir2/server",
  "version": "0.0.0",
  "private": true,
  "license": "GPL-3.0-only",
  "type": "module",
  "scripts": {
    "start": "tsx src/main.ts"
  },
  "dependencies": {
    "@mir2/shared": "*",
    "ws": "^8.18.0"
  },
  "devDependencies": {
    "@types/ws": "^8.5.12"
  }
}
```

Run: `npm install`
Expected: exit code 0; `ls node_modules/ws node_modules/@types/ws` lists both.

- [ ] **Step 2: Ignore SQLite side files**

Append to `.gitignore`:

```
*.sqlite-journal
*.sqlite-wal
*.sqlite-shm
```

- [ ] **Step 3: Write `packages/server/src/config.ts`**

```ts
// Server constants. Delphi/GeeM2 sources in comments.
import path from 'node:path';

export const REPO_ROOT = path.resolve(import.meta.dirname, '..', '..', '..');
/** The server reads GeeM2 maps from the asset source folder (git-ignored; npm run assets:fetch fills it). */
export const DEFAULT_MAP_DIR = path.join(REPO_ROOT, 'packages', 'assets', 'source', 'geem2', 'Map');
export const DEFAULT_DB_PATH = path.join(REPO_ROOT, 'data', 'mir2.sqlite');
export const DEFAULT_PORT = 7000;
/** Spec section 6: fixed 10 ms tick (Delphi RunTimer Interval 1, svMain.pas:1069). */
export const TICK_MS = 10;
export const SERVER_NAME = 'mir2-web';

/** GeeM2 !setup.txt:81-83 HomeMap/HomeX/HomeY (Delphi defaults M2Share.pas:1690-1692 are the same). */
export const HOME = { map: '0', x: 289, y: 618 } as const;

/** GeeM2 !setup.txt:998-1000 (keys read by M2Share.pas:10629-10639). */
export const WALK_INTERVAL_MS = 400;
export const RUN_INTERVAL_MS = 400;
export const TURN_INTERVAL_MS = 100;
/** GeeM2 !setup.txt:985-987 MaxRunMsgCount/MaxWalkMsgCount/MaxTurnMsgCount. */
export const MAX_RUN_MSG_COUNT = 1;
export const MAX_WALK_MSG_COUNT = 1;
export const MAX_TURN_MSG_COUNT = 1;
/** GeeM2 !setup.txt:993 DropOverSpeed. */
export const DROP_OVER_SPEED_MS = 10;

/** ObjBase.pas:15294 player m_nViewRange; GeeM2 !setup.txt:295 SendRefMsgRange=12. */
export const VIEW_RANGE = 12;
/** ObjBase.pas:15292 player search interval. */
export const SEARCH_INTERVAL_MS = 1000;

/** LoginSrv/LMain.pas:1209-1225: 5 wrong passwords lock the account for 60 s. */
export const LOGIN_LOCK_ERRORS = 5;
export const LOGIN_LOCK_MS = 60000;
```

- [ ] **Step 4: Write the failing test**

`packages/server/src/auth/password.test.ts`:

```ts
import { describe, expect, it } from 'vitest';
import { hashPassword, verifyPassword } from './password';

describe('password hashing (scrypt)', () => {
  it('verifies the right password and rejects a wrong one', async () => {
    const { salt, hash } = await hashPassword('secret1');
    expect(salt.length).toBe(16);
    expect(hash.length).toBe(32);
    expect(await verifyPassword('secret1', salt, hash)).toBe(true);
    expect(await verifyPassword('secret2', salt, hash)).toBe(false);
  });

  it('uses a new salt each time', async () => {
    const a = await hashPassword('same');
    const b = await hashPassword('same');
    expect(Buffer.from(a.salt).equals(Buffer.from(b.salt))).toBe(false);
    expect(Buffer.from(a.hash).equals(Buffer.from(b.hash))).toBe(false);
  });
});
```

- [ ] **Step 5: Run the test to see it fail**

Run: `npx vitest run packages/server/src/auth`
Expected: FAIL, `Failed to resolve import "./password"`.

- [ ] **Step 6: Write `packages/server/src/auth/password.ts`**

```ts
// Password hashing with scrypt from node:crypto (deviation from the spec's argon2id: no native package).
import { randomBytes, scrypt, timingSafeEqual } from 'node:crypto';

const KEY_LENGTH = 32;
const SALT_LENGTH = 16;
const PARAMS = { N: 16384, r: 8, p: 1, maxmem: 64 * 1024 * 1024 };

function derive(password: string, salt: Uint8Array): Promise<Uint8Array> {
  return new Promise((resolve, reject) => {
    scrypt(password, salt, KEY_LENGTH, PARAMS, (err, key) => (err ? reject(err) : resolve(new Uint8Array(key))));
  });
}

export async function hashPassword(password: string): Promise<{ salt: Uint8Array; hash: Uint8Array }> {
  const salt = new Uint8Array(randomBytes(SALT_LENGTH));
  return { salt, hash: await derive(password, salt) };
}

export async function verifyPassword(password: string, salt: Uint8Array, hash: Uint8Array): Promise<boolean> {
  const key = await derive(password, salt);
  return key.length === hash.length && timingSafeEqual(key, hash);
}
```

- [ ] **Step 7: Run the test to see it pass**

Run: `npx vitest run packages/server/src/auth`
Expected: PASS, 1 file, 2 tests.

- [ ] **Step 8: Commit**

```bash
git add .gitignore package-lock.json packages/server
git commit -m "server: package scaffold, config constants and scrypt password hashing"
```

---

### Task 9: SQLite database (`node:sqlite`)

**Files:**
- Create: `packages/server/src/db/database.ts`
- Test: `packages/server/src/db/database.test.ts`

- [ ] **Step 1: Write the failing test**

`packages/server/src/db/database.test.ts`:

```ts
import { describe, expect, it } from 'vitest';
import { Database } from './database';

const salt = new Uint8Array([1, 2, 3]);
const hash = new Uint8Array([4, 5, 6]);

describe('Database accounts', () => {
  it('creates and reads an account, names without case', () => {
    const db = new Database(':memory:');
    expect(db.getAccount('Ann01')).toBeUndefined();
    db.createAccount('Ann01', salt, hash, 1000);
    const a = db.getAccount('ann01')!;
    expect(a.account).toBe('Ann01');
    expect([...a.salt]).toEqual([1, 2, 3]);
    expect([...a.hash]).toEqual([4, 5, 6]);
    expect([a.errorCount, a.errorTick]).toEqual([0, 0]);
    db.setLoginErrors('Ann01', 3, 5000);
    expect([db.getAccount('Ann01')!.errorCount, db.getAccount('Ann01')!.errorTick]).toEqual([3, 5000]);
    expect(() => db.createAccount('ANN01', salt, hash, 1)).toThrow();
  });
});

describe('Database characters', () => {
  it('creates, lists, selects, saves and deletes characters', () => {
    const db = new Database(':memory:');
    db.createAccount('acc', salt, hash, 1);
    db.createCharacter({ name: 'Ann', account: 'acc', job: 1, sex: 1, hair: 3 }, 10);
    db.createCharacter({ name: 'Bob', account: 'acc', job: 0, sex: 0, hair: 4 }, 10);
    expect(db.countCharacters('acc')).toBe(2);
    expect(db.characterExists('ANN')).toBe(true);
    expect(db.characterExists('Cat')).toBe(false);
    expect(db.listCharacters('acc').map((c) => c.name)).toEqual(['Ann', 'Bob']);

    const ann = db.getCharacter('acc', 'Ann')!;
    expect(ann).toEqual({ name: 'Ann', account: 'acc', job: 1, sex: 1, hair: 3, level: 1, map: '', x: 0, y: 0, dir: 0, lastSelected: 0 });
    expect(db.getCharacter('other', 'Ann')).toBeUndefined();

    db.markSelected('acc', 'Bob', 99);
    db.savePosition('Ann', { map: '0', x: 289, y: 618, dir: 4 });
    expect(db.getCharacter('acc', 'Bob')!.lastSelected).toBe(99);
    expect(db.getCharacter('acc', 'Ann')).toMatchObject({ map: '0', x: 289, y: 618, dir: 4 });

    expect(db.deleteCharacter('other', 'Ann')).toBe(false);
    expect(db.deleteCharacter('acc', 'Ann')).toBe(true);
    expect(db.listCharacters('acc').map((c) => c.name)).toEqual(['Bob']);
    db.close();
  });
});
```

- [ ] **Step 2: Run the test to see it fail**

Run: `npx vitest run packages/server/src/db`
Expected: FAIL, `Failed to resolve import "./database"`.

- [ ] **Step 3: Write `packages/server/src/db/database.ts`**

```ts
// Accounts and characters in SQLite through node:sqlite (no native npm package).
// Account and character names compare without case (COLLATE NOCASE).
import { DatabaseSync } from 'node:sqlite';

const SCHEMA = `
CREATE TABLE IF NOT EXISTS accounts (
  account TEXT PRIMARY KEY COLLATE NOCASE,
  salt BLOB NOT NULL,
  hash BLOB NOT NULL,
  error_count INTEGER NOT NULL DEFAULT 0,
  error_tick INTEGER NOT NULL DEFAULT 0,
  created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS characters (
  name TEXT PRIMARY KEY COLLATE NOCASE,
  account TEXT NOT NULL COLLATE NOCASE REFERENCES accounts(account),
  job INTEGER NOT NULL,
  sex INTEGER NOT NULL,
  hair INTEGER NOT NULL,
  level INTEGER NOT NULL DEFAULT 1,
  map TEXT NOT NULL DEFAULT '',
  x INTEGER NOT NULL DEFAULT 0,
  y INTEGER NOT NULL DEFAULT 0,
  dir INTEGER NOT NULL DEFAULT 0,
  last_selected INTEGER NOT NULL DEFAULT 0,
  created_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS characters_account ON characters(account);
`;

export interface AccountRow {
  account: string;
  salt: Uint8Array;
  hash: Uint8Array;
  errorCount: number;
  errorTick: number;
}

export interface CharacterRow {
  name: string;
  account: string;
  job: number;
  sex: number;
  hair: number;
  level: number;
  /** '' = never entered the game (spawn at the home point). */
  map: string;
  x: number;
  y: number;
  dir: number;
  lastSelected: number;
}

export interface NewCharacter {
  name: string;
  account: string;
  job: number;
  sex: number;
  hair: number;
}

export interface Position {
  map: string;
  x: number;
  y: number;
  dir: number;
}

type Row = Record<string, unknown>;

function toAccount(r: Row): AccountRow {
  return {
    account: String(r.account),
    salt: new Uint8Array(r.salt as Uint8Array),
    hash: new Uint8Array(r.hash as Uint8Array),
    errorCount: Number(r.error_count),
    errorTick: Number(r.error_tick),
  };
}

function toCharacter(r: Row): CharacterRow {
  return {
    name: String(r.name),
    account: String(r.account),
    job: Number(r.job),
    sex: Number(r.sex),
    hair: Number(r.hair),
    level: Number(r.level),
    map: String(r.map),
    x: Number(r.x),
    y: Number(r.y),
    dir: Number(r.dir),
    lastSelected: Number(r.last_selected),
  };
}

export class Database {
  private readonly db: DatabaseSync;

  constructor(file: string) {
    this.db = new DatabaseSync(file);
    this.db.exec(SCHEMA);
  }

  getAccount(account: string): AccountRow | undefined {
    const r = this.db.prepare('SELECT * FROM accounts WHERE account = ?').get(account) as Row | undefined;
    return r ? toAccount(r) : undefined;
  }

  createAccount(account: string, salt: Uint8Array, hash: Uint8Array, now: number): void {
    this.db
      .prepare('INSERT INTO accounts (account, salt, hash, error_count, error_tick, created_at) VALUES (?, ?, ?, 0, 0, ?)')
      .run(account, salt, hash, now);
  }

  setLoginErrors(account: string, count: number, tick: number): void {
    this.db.prepare('UPDATE accounts SET error_count = ?, error_tick = ? WHERE account = ?').run(count, tick, account);
  }

  listCharacters(account: string): CharacterRow[] {
    const rows = this.db.prepare('SELECT * FROM characters WHERE account = ? ORDER BY created_at, rowid').all(account) as Row[];
    return rows.map(toCharacter);
  }

  countCharacters(account: string): number {
    const r = this.db.prepare('SELECT COUNT(*) AS n FROM characters WHERE account = ?').get(account) as Row;
    return Number(r.n);
  }

  characterExists(name: string): boolean {
    return this.db.prepare('SELECT 1 FROM characters WHERE name = ?').get(name) !== undefined;
  }

  getCharacter(account: string, name: string): CharacterRow | undefined {
    const r = this.db.prepare('SELECT * FROM characters WHERE account = ? AND name = ?').get(account, name) as Row | undefined;
    return r ? toCharacter(r) : undefined;
  }

  createCharacter(c: NewCharacter, now: number): void {
    this.db
      .prepare('INSERT INTO characters (name, account, job, sex, hair, created_at) VALUES (?, ?, ?, ?, ?, ?)')
      .run(c.name, c.account, c.job, c.sex, c.hair, now);
  }

  deleteCharacter(account: string, name: string): boolean {
    const r = this.db.prepare('DELETE FROM characters WHERE account = ? AND name = ?').run(account, name);
    return Number(r.changes) > 0;
  }

  markSelected(account: string, name: string, now: number): void {
    this.db.prepare('UPDATE characters SET last_selected = ? WHERE account = ? AND name = ?').run(now, account, name);
  }

  savePosition(name: string, p: Position): void {
    this.db.prepare('UPDATE characters SET map = ?, x = ?, y = ?, dir = ? WHERE name = ?').run(p.map, p.x, p.y, p.dir, name);
  }

  close(): void {
    this.db.close();
  }
}
```

- [ ] **Step 4: Run the test to see it pass**

Run: `npx vitest run packages/server/src/db`
Expected: PASS, 1 file, 2 tests (an `ExperimentalWarning` about SQLite may print; that is fine).

- [ ] **Step 5: Commit**

```bash
git add packages/server/src/db
git commit -m "server: accounts and characters in SQLite (node:sqlite)"
```

---

### Task 10: Map environment (walkability + objects on cells)

**Files:**
- Create: `packages/server/src/game/envir.ts`
- Test: `packages/server/src/game/envir.test.ts`

- [ ] **Step 1: Write the failing test**

`packages/server/src/game/envir.test.ts`:

```ts
import { describe, expect, it } from 'vitest';
import { walkGridFromMap } from '@mir2/shared/game/movement';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import { Envir } from './envir';

const grid = walkGridFromMap(parseMap(buildMapBytes(10, 10, { '3,3': { bkImg: 0x8000 } })));

describe('Envir', () => {
  it('canWalk checks the map flag and, unless ignoreObjects, the objects (Envir.pas:392-430)', () => {
    const e = new Envir<{ x: number; y: number }>('t', grid);
    expect([e.name, e.width, e.height]).toEqual(['t', 10, 10]);
    expect(e.canWalk(3, 3)).toBe(false);
    expect(e.canWalk(2, 2)).toBe(true);
    expect(e.canWalk(-1, 2)).toBe(false);
    const o = { x: 2, y: 2 };
    e.add(o);
    expect(e.canWalk(2, 2)).toBe(false);
    expect(e.canWalk(2, 2, true)).toBe(true);
    e.remove(o);
    expect(e.canWalk(2, 2)).toBe(true);
  });

  it('moveTo moves only onto a free, walkable cell', () => {
    const e = new Envir<{ x: number; y: number }>('t', grid);
    const a = { x: 2, y: 2 };
    const b = { x: 2, y: 4 };
    e.add(a);
    e.add(b);
    expect(e.moveTo(a, 3, 3)).toBe(false);
    expect(e.moveTo(a, 2, 4)).toBe(false);
    expect(e.moveTo(a, 2, 3)).toBe(true);
    expect(a).toEqual({ x: 2, y: 3 });
  });

  it('lists objects inside a square range', () => {
    const e = new Envir<{ x: number; y: number }>('t', grid);
    const a = { x: 2, y: 3 };
    e.add(a);
    expect(e.objectsInRange(0, 0, 2)).toEqual([]);
    expect(e.objectsInRange(1, 1, 2)).toEqual([a]);
  });
});
```

- [ ] **Step 2: Run the test to see it fail**

Run: `npx vitest run packages/server/src/game/envir.test.ts`
Expected: FAIL, `Failed to resolve import "./envir"`.

- [ ] **Step 3: Write `packages/server/src/game/envir.ts`**

```ts
// One map instance on the server (TEnvirnoment subset): walk grid + moving objects.
// Linear scans are fine for M1 (up to 50 players).
import type { WalkGrid } from '@mir2/shared/game/movement';

export interface MapObject {
  x: number;
  y: number;
}

export class Envir<T extends MapObject> {
  private readonly objects = new Set<T>();

  constructor(readonly name: string, private readonly grid: WalkGrid) {}

  get width(): number {
    return this.grid.width;
  }

  get height(): number {
    return this.grid.height;
  }

  /** Envir.pas:392-430 CanWalk: map flag 0 and, unless ignoreObjects (boFlag), no object on the cell. */
  canWalk(x: number, y: number, ignoreObjects = false): boolean {
    if (!this.grid.isWalkable(x, y)) return false;
    if (ignoreObjects) return true;
    for (const o of this.objects) if (o.x === x && o.y === y) return false;
    return true;
  }

  add(o: T): void {
    this.objects.add(o);
  }

  remove(o: T): void {
    this.objects.delete(o);
  }

  /** Envir.pas:287-380 MoveToMovingObject with boFlag = False: the target cell must pass CanWalk. */
  moveTo(o: T, x: number, y: number): boolean {
    if (!this.canWalk(x, y)) return false;
    o.x = x;
    o.y = y;
    return true;
  }

  objectsInRange(x: number, y: number, range: number): T[] {
    const out: T[] = [];
    for (const o of this.objects) if (Math.abs(o.x - x) <= range && Math.abs(o.y - y) <= range) out.push(o);
    return out;
  }
}
```

- [ ] **Step 4: Run the test to see it pass**

Run: `npx vitest run packages/server/src/game/envir.test.ts`
Expected: PASS, 1 file, 3 tests.

- [ ] **Step 5: Commit**

```bash
git add packages/server/src/game/envir.ts packages/server/src/game/envir.test.ts
git commit -m "server: map environment with walk grid and object occupancy"
```

---
### Task 11: Player and movement handlers (walk, run, turn with intervals)

**Files:**
- Create: `packages/server/src/game/player.ts`, `packages/server/src/game/actions.ts`
- Test: `packages/server/src/game/actions.test.ts`

- [ ] **Step 1: Write `packages/server/src/game/player.ts`** (state only; tested through `actions`)

```ts
// Server-side human (TPlayObject subset for M1): position, direction, move timers, inbound queue, visible list.
import { nakedHumanFeature } from '@mir2/shared/game/feature';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import type { Envir } from './envir';

export interface CharacterState {
  name: string;
  account: string;
  job: number;
  sex: number;
  hair: number;
  level: number;
}

/** A CM_TURN/CM_WALK/CM_RUN waiting in the object queue (ObjBase.pas:19331-19590 SendMsg/SendDelayMsg/GetMessage). */
export interface QueuedAction {
  ident: number;
  x: number;
  y: number;
  dir: number;
  /** Game clock time from which the action may run. */
  deliverAt: number;
  /** boLateDelivery: re-queued after a delay; skips the interval check (ObjBase.pas:9597). */
  late: boolean;
}

export class Player {
  readonly visible = new Set<Player>();
  readonly queue: QueuedAction[] = [];
  /** m_dwMoveTick (shared by walk and run), m_dwMoveCount, m_dwTurnTick, search tick. -Infinity = long ago. */
  moveTick = Number.NEGATIVE_INFINITY;
  moveCount = 0;
  turnTick = Number.NEGATIVE_INFINITY;
  searchTick = Number.NEGATIVE_INFINITY;
  overSpeedCount = 0;

  constructor(
    readonly id: number,
    readonly character: CharacterState,
    public envir: Envir<Player>,
    public x: number,
    public y: number,
    public dir: number,
    private readonly sendFn: (m: GameMessage) => void,
  ) {}

  get name(): string {
    return this.character.name;
  }

  /** ObjBase.pas:19992-20012 GetFeature (no items in M1). */
  feature(): number {
    return nakedHumanFeature(this.character.sex, this.character.hair);
  }

  send(m: GameMessage): void {
    this.sendFn(m);
  }

  enqueue(ident: number, x: number, y: number, dir: number, now: number): void {
    this.queue.push({ ident, x, y, dir, deliverAt: now, late: false });
  }

  /** GetWalkMsgCount / GetRunMsgCount / GetTurnMsgCount. */
  countQueued(ident: number): number {
    let n = 0;
    for (const a of this.queue) if (a.ident === ident) n++;
    return n;
  }
}
```

- [ ] **Step 2: Write the failing test**

`packages/server/src/game/actions.test.ts`:

```ts
import { describe, expect, it } from 'vitest';
import { nakedHumanFeature } from '@mir2/shared/game/feature';
import { walkGridFromMap } from '@mir2/shared/game/movement';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import { CM_RUN, CM_TURN, CM_WALK, SM_ACTION_FAIL, SM_ACTION_GOOD, SM_RUN, SM_TURN, SM_WALK } from '@mir2/shared/protocol/idents';
import { decodeCharDesc, decodeTurn } from '@mir2/shared/protocol/messages';
import { actorMessage, clientChangeDir, clientRunXY, clientWalkXY, dispatchAction, type ActionContext } from './actions';
import { Envir } from './envir';
import { Player, type QueuedAction } from './player';

function setup() {
  const envir = new Envir<Player>('0', walkGridFromMap(parseMap(buildMapBytes(20, 20, { '7,5': { bkImg: 0x8000 } }))));
  const refs: GameMessage[] = [];
  const ctx: ActionContext = { sendRef: (_p, m) => refs.push(m) };
  const sent: GameMessage[] = [];
  const p = new Player(9, { name: 'Ann', account: 'a', job: 0, sex: 1, hair: 3, level: 1 }, envir, 5, 5, 4, (m) => sent.push(m));
  envir.add(p);
  return { envir, ctx, refs, sent, p };
}

const act = (ident: number, x: number, y: number, dir = 0, late = false): QueuedAction => ({ ident, x, y, dir, deliverAt: 0, late });

describe('clientWalkXY (ObjBase.pas:9586-9693)', () => {
  it('moves one cell and sends SM_WALK to the others', () => {
    const { ctx, refs, p } = setup();
    expect(clientWalkXY(ctx, p, act(CM_WALK, 6, 5), 1000)).toEqual({ ok: true, delay: 0 });
    expect([p.x, p.y, p.dir]).toEqual([6, 5, 2]);
    expect(refs.map((m) => [m.ident, m.recog, m.param, m.tag, m.series])).toEqual([[SM_WALK, 9, 6, 5, 2]]);
    expect(decodeCharDesc(refs[0].body)).toEqual({ feature: nakedHumanFeature(1, 3), status: 0 });
  });

  it('fails without delay on a blocked cell, but turns', () => {
    const { ctx, refs, p } = setup();
    p.x = 6;
    expect(clientWalkXY(ctx, p, act(CM_WALK, 7, 5), 1000)).toEqual({ ok: false, delay: 0 });
    expect([p.x, p.y, p.dir]).toEqual([6, 5, 2]);
    expect(refs).toEqual([]);
  });

  it('succeeds only on the requested cell', () => {
    const { ctx, refs, p } = setup();
    expect(clientWalkXY(ctx, p, act(CM_WALK, 7, 7), 1000)).toEqual({ ok: false, delay: 0 });
    expect([p.x, p.y]).toEqual([6, 6]);
    expect(refs).toHaveLength(1);
  });

  it('delays a second walk inside the 400 ms interval; a late delivery skips the check', () => {
    const { ctx, p } = setup();
    expect(clientWalkXY(ctx, p, act(CM_WALK, 5, 6), 1000).ok).toBe(true);
    expect(clientWalkXY(ctx, p, act(CM_WALK, 5, 7), 1100)).toEqual({ ok: false, delay: 300 });
    expect(p.moveCount).toBe(0);
    expect(clientWalkXY(ctx, p, act(CM_WALK, 5, 7), 1300)).toEqual({ ok: false, delay: 100 });
    expect(p.moveCount).toBe(1);
    expect(clientWalkXY(ctx, p, act(CM_WALK, 5, 7, 0, true), 1300)).toEqual({ ok: true, delay: 0 });
    expect([p.x, p.y]).toEqual([5, 7]);
  });
});

describe('clientRunXY (ObjBase.pas:9502-9584, RunTo 9244-9340)', () => {
  it('moves two cells when both are free', () => {
    const { ctx, refs, p } = setup();
    expect(clientRunXY(ctx, p, act(CM_RUN, 5, 7), 1000)).toEqual({ ok: true, delay: 0 });
    expect([p.x, p.y, p.dir]).toEqual([5, 7, 4]);
    expect(refs.map((m) => [m.ident, m.param, m.tag])).toEqual([[SM_RUN, 5, 7]]);
  });

  it('fails when the landing cell is blocked or the middle cell has a person', () => {
    const { envir, ctx, p } = setup();
    expect(clientRunXY(ctx, p, act(CM_RUN, 7, 5), 1000)).toEqual({ ok: false, delay: 0 });
    expect([p.x, p.y]).toEqual([5, 5]);
    const other = new Player(10, { name: 'Bob', account: 'b', job: 0, sex: 0, hair: 3, level: 1 }, envir, 5, 6, 0, () => {});
    envir.add(other);
    expect(clientRunXY(ctx, p, act(CM_RUN, 5, 7), 2000)).toEqual({ ok: false, delay: 0 });
    expect([p.x, p.y]).toEqual([5, 5]);
  });
});

describe('clientChangeDir (ObjBase.pas:16987-17021)', () => {
  it('turns on the own cell, sends SM_TURN, and keeps the 100 ms turn interval', () => {
    const { ctx, refs, p } = setup();
    expect(clientChangeDir(ctx, p, act(CM_TURN, 5, 5, 3), 1000)).toEqual({ ok: true, delay: 0 });
    expect(p.dir).toBe(3);
    expect(refs[0].ident).toBe(SM_TURN);
    expect(decodeTurn(refs[0].body).name).toBe('');
    expect(clientChangeDir(ctx, p, act(CM_TURN, 5, 5, 4), 1040)).toEqual({ ok: false, delay: 60 });
    expect(clientChangeDir(ctx, p, act(CM_TURN, 6, 5, 4), 2000)).toEqual({ ok: false, delay: 0 });
  });
});

describe('dispatchAction (ObjBase.pas:4912-5120)', () => {
  it('sends GOOD or FAIL and re-queues one delayed move', () => {
    const { ctx, sent, p } = setup();
    dispatchAction(ctx, p, act(CM_WALK, 5, 6), 1000);
    expect(sent.map((m) => m.ident)).toEqual([SM_ACTION_GOOD]);
    dispatchAction(ctx, p, act(CM_WALK, 5, 7), 1100);
    expect(sent).toHaveLength(1);
    expect(p.queue).toEqual([{ ident: CM_WALK, x: 5, y: 7, dir: 0, deliverAt: 1400, late: true }]);
    dispatchAction(ctx, p, act(CM_WALK, 5, 8), 1150);
    expect(sent.map((m) => m.ident)).toEqual([SM_ACTION_GOOD, SM_ACTION_FAIL]);
    expect(p.overSpeedCount).toBe(1);
  });

  it('answers GOOD without turning when a turn is less than DropOverSpeed early', () => {
    const { ctx, sent, p } = setup();
    dispatchAction(ctx, p, act(CM_TURN, 5, 5, 2), 1000);
    dispatchAction(ctx, p, act(CM_TURN, 5, 5, 6), 1095);
    expect(sent.map((m) => m.ident)).toEqual([SM_ACTION_GOOD, SM_ACTION_GOOD]);
    expect(p.dir).toBe(2);
    dispatchAction(ctx, p, act(CM_TURN, 5, 5, 0), 1150);
    expect(p.dir).toBe(0);
    dispatchAction(ctx, p, act(CM_TURN, 5, 5, 6), 1170);
    expect(p.queue).toEqual([{ ident: CM_TURN, x: 5, y: 5, dir: 6, deliverAt: 1250, late: true }]);
  });
});

describe('actorMessage', () => {
  it('adds the name and colour 255 for new viewers', () => {
    const { p } = setup();
    const m = actorMessage(SM_TURN, p, true);
    expect([m.recog, m.param, m.tag, m.series]).toEqual([9, 5, 5, 4]);
    expect(decodeTurn(m.body)).toEqual({ feature: nakedHumanFeature(1, 3), status: 0, name: 'Ann', nameColor: 255 });
  });
});
```

- [ ] **Step 3: Run the test to see it fail**

Run: `npx vitest run packages/server/src/game/actions.test.ts`
Expected: FAIL, `Failed to resolve import "./actions"`.

- [ ] **Step 4: Write `packages/server/src/game/actions.ts`**

```ts
// CM_TURN / CM_WALK / CM_RUN on the server. Ported from TPlayObject (M2Server/ObjBase.pas).
// Not ported: CheckActionStatus (struck pause, gap between different actions), the m_boClientFlag gold
// anti-cheat in ClientWalkXY (ObjBase.pas:9643-9690), SpeedControlMode 1, KickOverSpeed.
import { getNextDirection, nextPos } from '@mir2/shared/game/direction';
import { makeMessage, type GameMessage } from '@mir2/shared/protocol/codec';
import { CM_RUN, CM_TURN, CM_WALK, SM_ACTION_FAIL, SM_ACTION_GOOD, SM_RUN, SM_TURN, SM_WALK } from '@mir2/shared/protocol/idents';
import { actorHeader, encodeCharDesc, encodeTurn } from '@mir2/shared/protocol/messages';
import {
  DROP_OVER_SPEED_MS, MAX_RUN_MSG_COUNT, MAX_TURN_MSG_COUNT, MAX_WALK_MSG_COUNT, RUN_INTERVAL_MS, TURN_INTERVAL_MS,
  WALK_INTERVAL_MS,
} from '../config';
import type { Player, QueuedAction } from './player';

/** ObjBase.pas:1223 default name colour index. */
export const DEFAULT_NAME_COLOR = 255;

export interface ActionContext {
  /** SendRefMsg: deliver to the players that see p (not to p). */
  sendRef(p: Player, m: GameMessage): void;
}

export interface ActionResult {
  ok: boolean;
  /** > 0: too early; re-queue after this many ms (dwDelayTime). */
  delay: number;
}

/** SM_TURN / SM_WALK / SM_RUN about p (ObjBase.pas:5292-5320, 5430-5463). withName: for new viewers (25704-25728). */
export function actorMessage(ident: number, p: Player, withName = false): GameMessage {
  const desc = { feature: p.feature(), status: 0 };
  const body = ident === SM_TURN
    ? encodeTurn({ ...desc, name: withName ? p.name : '', nameColor: DEFAULT_NAME_COLOR })
    : encodeCharDesc(desc);
  return makeMessage(ident, actorHeader(p.id, p.x, p.y, p.dir), body);
}

/** Interval check shared by ClientWalkXY (ObjBase.pas:9599-9631) and ClientRunXY (9512-9550). 0 = go ahead. */
function moveDelay(p: Player, interval: number, now: number): number {
  const elapsed = now - p.moveTick;
  if (elapsed >= interval) return 0;
  p.moveCount++;
  let delay = interval - elapsed;
  const third = Math.floor(interval / 3);
  if (delay > third) {
    if (p.moveCount >= 4) {
      p.moveTick = now;
      p.moveCount = 0;
      delay = third;
    } else {
      p.moveCount = 0;
    }
  }
  return delay;
}

/** ObjBase.pas:1995-2072 WalkTo + Walk(RM_WALK) -> SendRefMsg (20169-20270). The direction changes even if the move fails. */
function walkTo(ctx: ActionContext, p: Player, dir: number): boolean {
  p.dir = dir;
  const n = nextPos(p.x, p.y, dir);
  if (!p.envir.moveTo(p, n.x, n.y)) return false;
  ctx.sendRef(p, actorMessage(SM_WALK, p));
  return true;
}

/** ObjBase.pas:9244-9340 RunTo: the middle and the landing cell must both pass CanWalk. */
function runTo(ctx: ActionContext, p: Player, dir: number): boolean {
  p.dir = dir;
  const mid = nextPos(p.x, p.y, dir, 1);
  const land = nextPos(p.x, p.y, dir, 2);
  if (!p.envir.canWalk(mid.x, mid.y) || !p.envir.moveTo(p, land.x, land.y)) return false;
  ctx.sendRef(p, actorMessage(SM_RUN, p));
  return true;
}

/** ObjBase.pas:9586-9693 TPlayObject.ClientWalkXY. The server computes the direction itself (9640). */
export function clientWalkXY(ctx: ActionContext, p: Player, a: QueuedAction, now: number): ActionResult {
  if (!a.late) {
    const delay = moveDelay(p, WALK_INTERVAL_MS, now);
    if (delay > 0) return { ok: false, delay };
  }
  p.moveTick = now;
  const moved = walkTo(ctx, p, getNextDirection(p.x, p.y, a.x, a.y));
  return { ok: moved && p.x === a.x && p.y === a.y, delay: 0 };
}

/** ObjBase.pas:9502-9584 TPlayObject.ClientRunXY. */
export function clientRunXY(ctx: ActionContext, p: Player, a: QueuedAction, now: number): ActionResult {
  if (!a.late) {
    const delay = moveDelay(p, RUN_INTERVAL_MS, now);
    if (delay > 0) return { ok: false, delay };
  }
  p.moveTick = now;
  const moved = runTo(ctx, p, getNextDirection(p.x, p.y, a.x, a.y));
  return { ok: moved && p.x === a.x && p.y === a.y, delay: 0 };
}

/** ObjBase.pas:16987-17021 TPlayObject.ClientChangeDir: only on the own cell. */
export function clientChangeDir(ctx: ActionContext, p: Player, a: QueuedAction, now: number): ActionResult {
  const elapsed = now - p.turnTick;
  if (elapsed < TURN_INTERVAL_MS) return { ok: false, delay: TURN_INTERVAL_MS - elapsed };
  if (a.x !== p.x || a.y !== p.y) return { ok: false, delay: 0 };
  p.dir = a.dir;
  ctx.sendRef(p, actorMessage(SM_TURN, p));
  p.turnTick = now;
  return { ok: true, delay: 0 };
}

/**
 * ObjBase.pas:4912-5120 (TPlayObject.Operate, CM_TURN/CM_WALK/CM_RUN): ok -> '+GOOD'; no delay -> '+FAIL';
 * delay -> '+FAIL' if the queue already holds MaxXxxMsgCount of this ident (over-speed), a turn less than
 * DropOverSpeed early -> '+GOOD' (4945-4950), else SendDelayMsg (re-queue as a late delivery).
 */
export function dispatchAction(ctx: ActionContext, p: Player, a: QueuedAction, now: number): void {
  let r: ActionResult;
  let maxCount: number;
  switch (a.ident) {
    case CM_TURN:
      r = clientChangeDir(ctx, p, a, now);
      maxCount = MAX_TURN_MSG_COUNT;
      break;
    case CM_WALK:
      r = clientWalkXY(ctx, p, a, now);
      maxCount = MAX_WALK_MSG_COUNT;
      break;
    case CM_RUN:
      r = clientRunXY(ctx, p, a, now);
      maxCount = MAX_RUN_MSG_COUNT;
      break;
    default:
      return;
  }
  if (r.ok) {
    p.send(makeMessage(SM_ACTION_GOOD));
    return;
  }
  if (r.delay === 0) {
    p.send(makeMessage(SM_ACTION_FAIL));
    return;
  }
  if (p.countQueued(a.ident) >= maxCount) {
    p.overSpeedCount++;
    p.send(makeMessage(SM_ACTION_FAIL));
    return;
  }
  if (a.ident === CM_TURN && r.delay < DROP_OVER_SPEED_MS) {
    p.send(makeMessage(SM_ACTION_GOOD));
    return;
  }
  p.queue.push({ ...a, deliverAt: now + r.delay, late: true });
}
```

- [ ] **Step 5: Run the test to see it pass**

Run: `npx vitest run packages/server/src/game/actions.test.ts`
Expected: PASS, 1 file, 10 tests.

- [ ] **Step 6: Commit**

```bash
git add packages/server/src/game/player.ts packages/server/src/game/actions.ts packages/server/src/game/actions.test.ts
git commit -m "server: player state and walk/run/turn handlers with Delphi intervals"
```

---

### Task 12: World — enter, leave, tick, visibility

**Files:**
- Create: `packages/server/src/game/world.ts`
- Test: `packages/server/src/game/world.test.ts`

- [ ] **Step 1: Write the failing test**

`packages/server/src/game/world.test.ts`:

```ts
import { describe, expect, it } from 'vitest';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap, type MapCell } from '@mir2/shared/map/mapFile';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import { CM_WALK, SM_ACTION_GOOD, SM_DISAPPEAR, SM_LOGON, SM_NEWMAP, SM_TURN, SM_USERNAME, SM_WALK } from '@mir2/shared/protocol/idents';
import { decodeString, decodeTurn } from '@mir2/shared/protocol/messages';
import { createRng } from '@mir2/shared/util/rng';
import type { CharacterState } from './player';
import { World } from './world';

const ann: CharacterState = { name: 'Ann', account: 'a', job: 0, sex: 1, hair: 3, level: 1 };
const bob: CharacterState = { name: 'Bob', account: 'b', job: 0, sex: 0, hair: 4, level: 1 };
const NEW = { map: '', x: 0, y: 0, dir: 0 };

function makeWorld(cells: Record<string, Partial<MapCell>> = {}): World {
  return new World({ loadMap: () => parseMap(buildMapBytes(60, 60, cells)), home: { map: '0', x: 20, y: 20 }, rng: createRng(1) });
}

function inbox(): { list: GameMessage[]; send: (m: GameMessage) => void } {
  const list: GameMessage[] = [];
  return { list, send: (m) => list.push(m) };
}

describe('World.enter', () => {
  it('spawns a new character near the home point and sends NEWMAP, LOGON, USERNAME', () => {
    const w = makeWorld();
    const a = inbox();
    const p = w.enter(ann, NEW, a.send);
    expect(p.x).toBeGreaterThanOrEqual(18);
    expect(p.x).toBeLessThanOrEqual(20);
    expect(p.y).toBeGreaterThanOrEqual(18);
    expect(p.y).toBeLessThanOrEqual(20);
    expect(a.list.map((m) => m.ident)).toEqual([SM_NEWMAP, SM_LOGON, SM_USERNAME]);
    expect(decodeString(a.list[0].body)).toBe('0');
    expect([a.list[1].recog, a.list[1].param, a.list[1].tag]).toEqual([p.id, p.x, p.y]);
    expect([a.list[2].param, decodeString(a.list[2].body)]).toEqual([255, 'Ann']);
  });

  it('falls back to the exact home point when the area is blocked (UsrEngn.pas:629-652)', () => {
    const cells: Record<string, Partial<MapCell>> = {};
    for (let x = 0; x < 60; x++) for (let y = 0; y < 60; y++) if (x !== 20 || y !== 20) cells[`${x},${y}`] = { bkImg: 0x8000 };
    const p = makeWorld(cells).enter(ann, NEW, () => {});
    expect([p.x, p.y]).toEqual([20, 20]);
  });

  it('keeps a saved position', () => {
    const p = makeWorld().enter(ann, { map: '0', x: 30, y: 31, dir: 6 }, () => {});
    expect([p.x, p.y, p.dir]).toEqual([30, 31, 6]);
  });
});

describe('World visibility', () => {
  it('sends SM_TURN without name at enter, and with name after the 1 s scan', () => {
    const w = makeWorld();
    const a = inbox();
    const b = inbox();
    const pa = w.enter(ann, { map: '0', x: 10, y: 10, dir: 4 }, a.send);
    w.tick(0);
    a.list.length = 0;
    const pb = w.enter(bob, { map: '0', x: 12, y: 10, dir: 4 }, b.send);
    expect(a.list.map((m) => [m.ident, m.recog])).toEqual([[SM_TURN, pb.id]]);
    expect(decodeTurn(a.list[0].body).name).toBe('');
    a.list.length = 0;
    w.tick(1000);
    const named = a.list.find((m) => m.ident === SM_TURN && m.recog === pb.id)!;
    expect(decodeTurn(named.body).name).toBe('Bob');
    expect(b.list.some((m) => m.ident === SM_TURN && m.recog === pa.id && decodeTurn(m.body).name === 'Ann')).toBe(true);
  });

  it('sends SM_DISAPPEAR when an actor leaves the range (next scan) or the game (at once)', () => {
    const w = makeWorld();
    const a = inbox();
    w.enter(ann, { map: '0', x: 10, y: 10, dir: 4 }, a.send);
    const pb = w.enter(bob, { map: '0', x: 12, y: 10, dir: 4 }, () => {});
    w.tick(0);
    a.list.length = 0;
    pb.x = 30;
    w.tick(1000);
    expect(a.list.filter((m) => m.ident === SM_DISAPPEAR).map((m) => m.recog)).toEqual([pb.id]);
    pb.x = 12;
    w.tick(2000);
    a.list.length = 0;
    expect(w.leave(pb)).toEqual({ map: '0', x: 12, y: 10, dir: 4 });
    expect(a.list.map((m) => [m.ident, m.recog])).toEqual([[SM_DISAPPEAR, pb.id]]);
    expect(w.players.has(pb)).toBe(false);
  });
});

describe('World.tick queue', () => {
  it('answers moves, broadcasts them, and runs a too-early walk after the interval', () => {
    const w = makeWorld();
    const a = inbox();
    const b = inbox();
    const pa = w.enter(ann, { map: '0', x: 10, y: 10, dir: 4 }, a.send);
    w.enter(bob, { map: '0', x: 12, y: 10, dir: 4 }, b.send);
    w.tick(0);
    a.list.length = 0;
    b.list.length = 0;
    pa.enqueue(CM_WALK, 10, 11, 4, 5000);
    w.tick(5000);
    expect(a.list.map((m) => m.ident)).toEqual([SM_ACTION_GOOD]);
    expect(b.list.map((m) => [m.ident, m.recog, m.param, m.tag])).toEqual([[SM_WALK, pa.id, 10, 11]]);
    a.list.length = 0;
    pa.enqueue(CM_WALK, 10, 12, 4, 5100);
    w.tick(5100);
    w.tick(5399);
    expect(a.list).toEqual([]);
    w.tick(5400);
    expect(a.list.map((m) => m.ident)).toEqual([SM_ACTION_GOOD]);
    expect([pa.x, pa.y]).toEqual([10, 12]);
  });
});
```

- [ ] **Step 2: Run the test to see it fail**

Run: `npx vitest run packages/server/src/game/world.test.ts`
Expected: FAIL, `Failed to resolve import "./world"`.

- [ ] **Step 3: Write `packages/server/src/game/world.ts`**

```ts
// The game world: maps, players, the per-tick order and visibility (humans only in M1).
// Tick order follows UserEngine.Run (UsrEngn.pas:1383): humans process their queues, then view scans.
import { walkGridFromMap } from '@mir2/shared/game/movement';
import type { MirMap } from '@mir2/shared/map/mapFile';
import { makeMessage, type GameMessage } from '@mir2/shared/protocol/codec';
import { SM_DISAPPEAR, SM_LOGON, SM_NEWMAP, SM_TURN, SM_USERNAME } from '@mir2/shared/protocol/idents';
import { actorHeader, encodeLogon, encodeString } from '@mir2/shared/protocol/messages';
import type { Rng } from '@mir2/shared/util/rng';
import { SEARCH_INTERVAL_MS, VIEW_RANGE } from '../config';
import { actorMessage, DEFAULT_NAME_COLOR, dispatchAction, type ActionContext } from './actions';
import { Envir } from './envir';
import { Player, type CharacterState } from './player';

export interface HomePoint {
  map: string;
  x: number;
  y: number;
}

export interface SavedPosition {
  /** '' = new character. */
  map: string;
  x: number;
  y: number;
  dir: number;
}

export interface WorldOptions {
  loadMap(name: string): MirMap;
  home: HomePoint;
  rng: Rng;
  log?(line: string): void;
}

function inRange(a: Player, b: Player): boolean {
  return a.envir === b.envir && Math.abs(a.x - b.x) <= VIEW_RANGE && Math.abs(a.y - b.y) <= VIEW_RANGE;
}

export class World implements ActionContext {
  readonly players = new Set<Player>();
  private readonly envirs = new Map<string, Envir<Player>>();
  private nextId = 1;

  constructor(private readonly opts: WorldOptions) {}

  /** Loads a map on first use. Throws if the map file cannot be read. */
  envir(name: string): Envir<Player> {
    let e = this.envirs.get(name);
    if (!e) {
      e = new Envir<Player>(name, walkGridFromMap(this.opts.loadMap(name)));
      this.envirs.set(name, e);
    }
    return e;
  }

  /** TUserEngine login (UsrEngn.pas:496-527, 629-652) + TPlayObject.UserLogon (ObjBase.pas:16344-16570). */
  enter(ch: CharacterState, saved: SavedPosition, send: (m: GameMessage) => void): Player {
    const { home, rng } = this.opts;
    let mapName = saved.map;
    let x = saved.x;
    let y = saved.y;
    if (mapName === '') {
      // GetRandHomeX/Y (UsrEngn.pas:2484-2492)
      mapName = home.map;
      x = home.x - 2 + rng.random(3);
      y = home.y - 2 + rng.random(3);
    }
    let env: Envir<Player>;
    try {
      env = this.envir(mapName);
    } catch (e) {
      this.opts.log?.(`map ${mapName}: ${(e as Error).message}; using the home point`);
      env = this.envir(home.map);
      x = home.x;
      y = home.y;
    }
    for (let n = 0; n < 5 && !env.canWalk(x, y, true); n++) {
      x = x - 3 + rng.random(6);
      y = y - 3 + rng.random(6);
    }
    if (!env.canWalk(x, y, true)) {
      env = this.envir(home.map);
      x = home.x;
      y = home.y;
    }
    const p = new Player(this.nextId++, ch, env, x, y, saved.dir & 7, send);
    env.add(p);
    this.players.add(p);
    // RM_LOGON (ObjBase.pas:5616-5627): SM_NEWMAP, SM_LOGON; then SM_USERNAME for self (2638-2652).
    p.send(makeMessage(SM_NEWMAP, { recog: p.id, param: x, tag: y, series: 0 }, encodeString(env.name)));
    p.send(makeMessage(SM_LOGON, actorHeader(p.id, x, y, p.dir), encodeLogon({ feature: p.feature(), status: 0, featureEx: 0 })));
    p.send(makeMessage(SM_USERNAME, { recog: p.id, param: DEFAULT_NAME_COLOR }, encodeString(p.name)));
    // AddToMap -> SendRefMsg(RM_TURN) without name (ObjBase.pas:18686-18695).
    this.sendRef(p, actorMessage(SM_TURN, p));
    return p;
  }

  /** Logout or disconnect: viewers get SM_DISAPPEAR at once. Returns the position to save. */
  leave(p: Player): SavedPosition {
    p.envir.remove(p);
    this.players.delete(p);
    for (const o of this.players) if (o.visible.delete(p)) o.send(makeMessage(SM_DISAPPEAR, { recog: p.id }));
    return { map: p.envir.name, x: p.x, y: p.y, dir: p.dir };
  }

  tick(now: number): void {
    for (const p of this.players) this.processQueue(p, now);
    for (const p of this.players) {
      if (now - p.searchTick >= SEARCH_INTERVAL_MS) {
        p.searchTick = now;
        this.searchViewRange(p);
      }
    }
  }

  /** SendRefMsg (ObjBase.pas:19590-): to every other player within VIEW_RANGE of p. */
  sendRef(p: Player, m: GameMessage): void {
    for (const o of this.players) if (o !== p && inRange(o, p)) o.send(m);
  }

  /** GetMessage loop: run every queued action whose time has come, in arrival order. */
  private processQueue(p: Player, now: number): void {
    let i = 0;
    while (i < p.queue.length) {
      const a = p.queue[i];
      if (a.deliverAt > now) {
        i++;
        continue;
      }
      p.queue.splice(i, 1);
      dispatchAction(this, p, a, now);
    }
  }

  /** TPlayObject.SearchViewRange (ObjBase.pas:25471-25760), players only. */
  private searchViewRange(p: Player): void {
    const seen = new Set<Player>();
    for (const o of this.players) if (o !== p && inRange(o, p)) seen.add(o);
    for (const o of seen) if (!p.visible.has(o)) p.send(actorMessage(SM_TURN, o, true));
    for (const o of p.visible) if (!seen.has(o)) p.send(makeMessage(SM_DISAPPEAR, { recog: o.id }));
    p.visible.clear();
    for (const o of seen) p.visible.add(o);
  }
}
```

- [ ] **Step 4: Run the test to see it pass**

Run: `npx vitest run packages/server/src/game`
Expected: PASS, 3 files (envir, actions, world), 19 tests.

- [ ] **Step 5: Commit**

```bash
git add packages/server/src/game/world.ts packages/server/src/game/world.test.ts
git commit -m "server: world with enter/leave, tick queue and view scan"
```

---
### Task 13: Session — Login, Select and Game stages

**Files:**
- Create: `packages/server/src/net/session.ts`
- Test: `packages/server/src/net/session.test.ts`

- [ ] **Step 1: Write the failing test**

`packages/server/src/net/session.test.ts`:

```ts
import { describe, expect, it } from 'vitest';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import { decodeBatch, encodeBatch, makeMessage, type GameMessage } from '@mir2/shared/protocol/codec';
import * as I from '@mir2/shared/protocol/idents';
import {
  actionMessage, decodeCharList, decodeString, encodeCredentials, encodeNewChar, encodeString,
} from '@mir2/shared/protocol/messages';
import { createRng } from '@mir2/shared/util/rng';
import { Database } from '../db/database';
import { World } from '../game/world';
import { Session } from './session';

interface Client {
  s: Session;
  sent: GameMessage[];
  closed: boolean;
}

function setup() {
  const db = new Database(':memory:');
  const world = new World({ loadMap: () => parseMap(buildMapBytes(40, 40)), home: { map: '0', x: 20, y: 20 }, rng: createRng(1) });
  const registry = new Map<string, Session>();
  let clock = 1000;
  const client = (): Client => {
    const c = { sent: [], closed: false } as unknown as Client;
    c.s = new Session({
      db, world, registry, now: () => clock, wallClock: () => 1_000_000, log: () => {}, serverName: 'test',
      transport: { send: (bytes) => c.sent.push(...decodeBatch(bytes)), close: () => { c.closed = true; } },
    });
    return c;
  };
  const tick = (ms: number): void => {
    clock += ms;
    world.tick(clock);
  };
  return { db, world, client, tick };
}

/** Sends messages, waits for the handlers, flushes, and returns what the session sent. */
async function exchange(c: Client, ...msgs: GameMessage[]): Promise<GameMessage[]> {
  c.sent.length = 0;
  c.s.receive(encodeBatch(msgs));
  await c.s.idle();
  c.s.flush();
  return [...c.sent];
}

const cred = (account: string, password = 'pw'): Uint8Array => encodeCredentials({ account, password });
const idents = (ms: GameMessage[]): number[] => ms.map((m) => m.ident);

async function loggedIn(env: ReturnType<typeof setup>, account: string): Promise<Client> {
  const c = env.client();
  await exchange(c, makeMessage(I.CM_ADDNEWUSER, {}, cred(account)));
  await exchange(c, makeMessage(I.CM_IDPASSWORD, {}, cred(account)));
  return c;
}

describe('Session login stage', () => {
  it('creates an account and logs in', async () => {
    const env = setup();
    const c = env.client();
    expect(idents(await exchange(c, makeMessage(I.CM_ADDNEWUSER, {}, cred('ann01'))))).toEqual([I.SM_NEWID_SUCCESS]);
    const dup = await exchange(c, makeMessage(I.CM_ADDNEWUSER, {}, cred('ANN01')));
    expect([dup[0].ident, dup[0].recog]).toEqual([I.SM_NEWID_FAIL, 0]);
    const bad = await exchange(c, makeMessage(I.CM_ADDNEWUSER, {}, cred('a b')));
    expect([bad[0].ident, bad[0].recog]).toEqual([I.SM_NEWID_FAIL, -1]);
    const ok = await exchange(c, makeMessage(I.CM_IDPASSWORD, {}, cred('ann01')));
    expect([ok[0].ident, ok[0].series, decodeString(ok[0].body)]).toEqual([I.SM_PASSOK_SELECTSERVER, 1, 'test']);
    expect(c.s.stage).toBe('select');
  }, 20_000);

  it('reports unknown accounts, wrong passwords and the 5-error lock', async () => {
    const env = setup();
    const c = env.client();
    expect((await exchange(c, makeMessage(I.CM_IDPASSWORD, {}, cred('nobody'))))[0].recog).toBe(0);
    await exchange(c, makeMessage(I.CM_ADDNEWUSER, {}, cred('lockme')));
    for (let i = 0; i < 5; i++) {
      const r = await exchange(c, makeMessage(I.CM_IDPASSWORD, {}, cred('lockme', 'wrong')));
      expect([r[0].ident, r[0].recog]).toEqual([I.SM_PASSWD_FAIL, -1]);
    }
    expect((await exchange(c, makeMessage(I.CM_IDPASSWORD, {}, cred('lockme'))))[0].recog).toBe(-2);
    expect(c.s.stage).toBe('login');
  }, 20_000);

  it('ignores messages of another stage', async () => {
    const env = setup();
    const c = env.client();
    expect(await exchange(c, makeMessage(I.CM_QUERYCHR))).toEqual([]);
    expect([c.s.stage, c.closed]).toEqual(['login', false]);
  });

  it('disconnects on a malformed batch or body', async () => {
    const env = setup();
    const c1 = env.client();
    c1.s.receive(new Uint8Array([1, 2, 3]));
    expect([c1.s.stage, c1.closed]).toEqual(['closed', true]);
    const c2 = env.client();
    await exchange(c2, makeMessage(I.CM_IDPASSWORD, {}, new Uint8Array([1])));
    expect([c2.s.stage, c2.closed]).toEqual(['closed', true]);
  });

  it('fails a second login of the same account with -3 and kicks the first session', async () => {
    const env = setup();
    const first = await loggedIn(env, 'dup');
    const second = env.client();
    const r = await exchange(second, makeMessage(I.CM_IDPASSWORD, {}, cred('dup')));
    expect([r[0].ident, r[0].recog]).toEqual([I.SM_PASSWD_FAIL, -3]);
    expect([first.s.stage, first.closed]).toEqual(['closed', true]);
    expect(second.s.stage).toBe('login');
  }, 20_000);
});

describe('Session select and game stages', () => {
  it('applies the new-character rules and deletes characters', async () => {
    const env = setup();
    const c = await loggedIn(env, 'acc');
    const newChr = async (name: string, hair = 3): Promise<number[]> => {
      const r = await exchange(c, makeMessage(I.CM_NEWCHR, {}, encodeNewChar({ name, hair, job: 0, sex: 0 })));
      return [r[0].ident, r[0].recog];
    };
    expect(await newChr('ab')).toEqual([I.SM_NEWCHR_FAIL, 0]);
    expect(await newChr('Ann', 2)).toEqual([I.SM_NEWCHR_FAIL, 0]);
    expect(await newChr('Ann')).toEqual([I.SM_NEWCHR_SUCCESS, 0]);
    expect(await newChr('ann')).toEqual([I.SM_NEWCHR_FAIL, 2]);
    expect(await newChr('Bob')).toEqual([I.SM_NEWCHR_SUCCESS, 0]);
    expect(await newChr('Cat')).toEqual([I.SM_NEWCHR_FAIL, 3]);
    const q = await exchange(c, makeMessage(I.CM_QUERYCHR));
    expect([q[0].ident, q[0].recog]).toEqual([I.SM_QUERYCHR, 2]);
    expect(decodeCharList(q[0].body).map((x) => [x.name, x.hair])).toEqual([['Ann', 3], ['Bob', 3]]);
    expect(idents(await exchange(c, makeMessage(I.CM_DELCHR, {}, encodeString('Bob'))))).toEqual([I.SM_DELCHR_SUCCESS]);
    expect(idents(await exchange(c, makeMessage(I.CM_DELCHR, {}, encodeString('Bob'))))).toEqual([I.SM_DELCHR_FAIL]);
  }, 20_000);

  it('enters the world, walks, and saves the position on close', async () => {
    const env = setup();
    const c = await loggedIn(env, 'walker');
    await exchange(c, makeMessage(I.CM_NEWCHR, {}, encodeNewChar({ name: 'Ann', hair: 3, job: 0, sex: 1 })));
    const start = await exchange(c, makeMessage(I.CM_SELCHR, {}, encodeString('Ann')));
    expect(idents(start)).toEqual([I.SM_STARTPLAY, I.SM_NEWMAP, I.SM_LOGON, I.SM_USERNAME]);
    expect(c.s.stage).toBe('game');
    const logon = start[2];
    expect(await exchange(c, actionMessage(I.CM_WALK, logon.param, logon.tag + 1, 4))).toEqual([]);
    env.tick(10);
    c.s.flush();
    expect(idents(c.sent)).toContain(I.SM_ACTION_GOOD);
    c.s.close('test');
    expect(c.closed).toBe(true);
    expect(env.db.getCharacter('walker', 'Ann')).toMatchObject({ map: '0', x: logon.param, y: logon.tag + 1, dir: 4 });
  }, 20_000);

  it('answers an unknown character with SM_STARTFAIL and closes on a bad direction', async () => {
    const env = setup();
    const c = await loggedIn(env, 'acc2');
    expect(idents(await exchange(c, makeMessage(I.CM_SELCHR, {}, encodeString('Nobody'))))).toEqual([I.SM_STARTFAIL]);
    await exchange(c, makeMessage(I.CM_NEWCHR, {}, encodeNewChar({ name: 'Ann', hair: 3, job: 0, sex: 1 })));
    await exchange(c, makeMessage(I.CM_SELCHR, {}, encodeString('Ann')));
    await exchange(c, actionMessage(I.CM_TURN, 0, 0, 9));
    expect([c.s.stage, c.closed]).toEqual(['closed', true]);
  }, 20_000);
});
```

- [ ] **Step 2: Run the test to see it fail**

Run: `npx vitest run packages/server/src/net/session.test.ts`
Expected: FAIL, `Failed to resolve import "./session"`.

- [ ] **Step 3: Write `packages/server/src/net/session.ts`**

```ts
// One client connection: Login -> Select -> Game (spec section 5). Messages that do not belong to the
// current stage are ignored. A malformed batch or body closes the connection and is logged (spec section 6).
// Messages are handled one after another (a promise chain), because login awaits scrypt.
import { CREATE_HAIR_STYLES } from '@mir2/shared/game/feature';
import { isValidAccountName, isValidCharName, isValidPassword, MAX_CHARACTERS_PER_ACCOUNT } from '@mir2/shared/game/rules';
import { decodeBatch, encodeBatch, makeMessage, ProtocolError, type GameMessage } from '@mir2/shared/protocol/codec';
import {
  CM_ADDNEWUSER, CM_DELCHR, CM_IDPASSWORD, CM_NEWCHR, CM_QUERYCHR, CM_RUN, CM_SELCHR, CM_TURN, CM_WALK,
  SM_DELCHR_FAIL, SM_DELCHR_SUCCESS, SM_NEWCHR_FAIL, SM_NEWCHR_SUCCESS, SM_NEWID_FAIL, SM_NEWID_SUCCESS,
  SM_PASSOK_SELECTSERVER, SM_PASSWD_FAIL, SM_QUERYCHR, SM_STARTFAIL, SM_STARTPLAY,
} from '@mir2/shared/protocol/idents';
import {
  decodeCredentials, decodeEmpty, decodeNewChar, decodeString, encodeCharList, encodeString, readAction,
} from '@mir2/shared/protocol/messages';
import { hashPassword, verifyPassword } from '../auth/password';
import { LOGIN_LOCK_ERRORS, LOGIN_LOCK_MS } from '../config';
import type { Database } from '../db/database';
import type { Player } from '../game/player';
import type { World } from '../game/world';

export interface Transport {
  send(bytes: Uint8Array): void;
  close(): void;
}

export type Stage = 'login' | 'select' | 'game' | 'closed';

export interface SessionDeps {
  db: Database;
  world: World;
  transport: Transport;
  /** Logged-in account -> its session (one session per account). */
  registry: Map<string, Session>;
  /** Game clock in ms (the clock of World.tick). */
  now(): number;
  /** Wall clock in ms (stored login error ticks). */
  wallClock(): number;
  log(line: string): void;
  serverName: string;
}

export class Session {
  stage: Stage = 'login';
  account = '';
  player: Player | null = null;
  private outbox: GameMessage[] = [];
  private chain: Promise<void> = Promise.resolve();

  constructor(private readonly d: SessionDeps) {}

  receive(bytes: Uint8Array): void {
    if (this.stage === 'closed') return;
    let msgs: GameMessage[];
    try {
      msgs = decodeBatch(bytes);
    } catch (e) {
      this.fail(e);
      return;
    }
    for (const m of msgs) this.chain = this.chain.then(() => this.handle(m)).catch((e: unknown) => this.fail(e));
  }

  /** Resolves when all received messages are handled. */
  idle(): Promise<void> {
    return this.chain;
  }

  queue(m: GameMessage): void {
    if (this.stage !== 'closed') this.outbox.push(m);
  }

  /** Sends the queued messages as one batch. The server loop calls this after every tick. */
  flush(): void {
    if (this.outbox.length === 0) return;
    const batch = encodeBatch(this.outbox);
    this.outbox = [];
    this.d.transport.send(batch);
  }

  close(reason: string): void {
    if (this.stage === 'closed') return;
    this.stage = 'closed';
    if (this.player) {
      const pos = this.d.world.leave(this.player);
      this.d.db.savePosition(this.player.name, pos);
      this.player = null;
    }
    if (this.account && this.d.registry.get(this.account) === this) this.d.registry.delete(this.account);
    this.outbox = [];
    this.d.log(`session ${this.account || '-'} closed: ${reason}`);
    this.d.transport.close();
  }

  private fail(e: unknown): void {
    const malformed = e instanceof ProtocolError;
    const text = e instanceof Error ? (malformed ? e.message : (e.stack ?? e.message)) : String(e);
    this.d.log(`${malformed ? 'malformed message' : 'error'} from ${this.account || '-'}: ${text}`);
    this.close(malformed ? 'malformed message' : 'internal error');
  }

  private async handle(m: GameMessage): Promise<void> {
    switch (this.stage) {
      case 'login':
        if (m.ident === CM_IDPASSWORD) return this.login(m);
        if (m.ident === CM_ADDNEWUSER) return this.addNewUser(m);
        return;
      case 'select':
        if (m.ident === CM_QUERYCHR) {
          decodeEmpty(m.body);
          return this.queryChr();
        }
        if (m.ident === CM_NEWCHR) return this.newChr(m);
        if (m.ident === CM_DELCHR) return this.delChr(m);
        if (m.ident === CM_SELCHR) return this.selChr(m);
        return;
      case 'game': {
        if (m.ident !== CM_TURN && m.ident !== CM_WALK && m.ident !== CM_RUN) return;
        decodeEmpty(m.body);
        const a = readAction(m);
        if (a.dir > 7) throw new ProtocolError(`direction ${a.dir} is not 0..7`);
        this.player?.enqueue(m.ident, a.x, a.y, a.dir, this.d.now());
        return;
      }
      default:
        return;
    }
  }

  /** LoginSrv/LMain.pas:1019-1075 AccountCreate: -1 invalid name, 0 taken. */
  private async addNewUser(m: GameMessage): Promise<void> {
    const c = decodeCredentials(m.body);
    if (!isValidAccountName(c.account) || !isValidPassword(c.password)) {
      this.queue(makeMessage(SM_NEWID_FAIL, { recog: -1 }));
      return;
    }
    if (this.d.db.getAccount(c.account)) {
      this.queue(makeMessage(SM_NEWID_FAIL, { recog: 0 }));
      return;
    }
    const { salt, hash } = await hashPassword(c.password);
    if (this.stage !== 'login') return;
    if (this.d.db.getAccount(c.account)) {
      this.queue(makeMessage(SM_NEWID_FAIL, { recog: 0 }));
      return;
    }
    this.d.db.createAccount(c.account, salt, hash, this.d.wallClock());
    this.queue(makeMessage(SM_NEWID_SUCCESS));
  }

  /** LoginSrv/LMain.pas:1190-1300 LoginUser. Codes: 0 no account, -1 wrong password, -2 locked, -3 already in. */
  private async login(m: GameMessage): Promise<void> {
    const c = decodeCredentials(m.body);
    const acc = this.d.db.getAccount(c.account);
    let code = 0;
    if (acc) {
      const now = this.d.wallClock();
      if (acc.errorCount < LOGIN_LOCK_ERRORS || now - acc.errorTick > LOGIN_LOCK_MS) {
        const ok = await verifyPassword(c.password, acc.salt, acc.hash);
        if (ok) {
          this.d.db.setLoginErrors(acc.account, 0, acc.errorTick);
          code = 1;
        } else {
          this.d.db.setLoginErrors(acc.account, acc.errorCount + 1, now);
          code = -1;
        }
      } else {
        this.d.db.setLoginErrors(acc.account, acc.errorCount, now);
        code = -2;
      }
    }
    if (this.stage !== 'login') return;
    if (code === 1 && acc) {
      const old = this.d.registry.get(acc.account);
      if (old) {
        old.close('kicked by a new login');
        code = -3;
      }
    }
    if (code !== 1 || !acc) {
      this.queue(makeMessage(SM_PASSWD_FAIL, { recog: code }));
      return;
    }
    this.account = acc.account;
    this.d.registry.set(acc.account, this);
    this.stage = 'select';
    this.queue(makeMessage(SM_PASSOK_SELECTSERVER, { series: 1 }, encodeString(this.d.serverName)));
  }

  /** DBServer/UsrSoc.pas:606-668: up to 2 characters; 'selected' marks the last one used. */
  private queryChr(): void {
    const list = this.d.db.listCharacters(this.account);
    const latest = list.reduce((best, c) => Math.max(best, c.lastSelected), 0);
    const summaries = list.map((c) => ({
      name: c.name, job: c.job, hair: c.hair, level: c.level, sex: c.sex, selected: latest > 0 && c.lastSelected === latest,
    }));
    this.queue(makeMessage(SM_QUERYCHR, { recog: summaries.length, tag: 1 }, encodeCharList(summaries)));
  }

  /** DBServer/UsrSoc.pas:758-850: 0 bad name or fields, 2 name taken, 3 two characters already, 4 internal error. */
  private newChr(m: GameMessage): void {
    const req = decodeNewChar(m.body);
    const name = req.name.trim();
    const fail = (code: number): void => this.queue(makeMessage(SM_NEWCHR_FAIL, { recog: code }));
    if (!isValidCharName(name) || req.job > 2 || req.sex > 1 || !CREATE_HAIR_STYLES.includes(req.hair)) return fail(0);
    if (this.d.db.characterExists(name)) return fail(2);
    if (this.d.db.countCharacters(this.account) >= MAX_CHARACTERS_PER_ACCOUNT) return fail(3);
    try {
      this.d.db.createCharacter({ name, account: this.account, job: req.job, sex: req.sex, hair: req.hair }, this.d.wallClock());
    } catch (e) {
      this.d.log(`create character ${name}: ${(e as Error).message}`);
      return fail(4);
    }
    this.queue(makeMessage(SM_NEWCHR_SUCCESS));
  }

  /** DBServer/UsrSoc.pas:690-718 (Delphi marks the row deleted; we delete it). */
  private delChr(m: GameMessage): void {
    const name = decodeString(m.body);
    const ok = this.d.db.deleteCharacter(this.account, name);
    this.queue(makeMessage(ok ? SM_DELCHR_SUCCESS : SM_DELCHR_FAIL));
  }

  /** DBServer/UsrSoc.pas:722-815 + the run-gate login, merged: SM_STARTPLAY, then the world sends the enter messages. */
  private selChr(m: GameMessage): void {
    const name = decodeString(m.body);
    const ch = this.d.db.getCharacter(this.account, name);
    if (!ch) {
      this.queue(makeMessage(SM_STARTFAIL));
      return;
    }
    this.d.db.markSelected(this.account, ch.name, this.d.wallClock());
    this.queue(makeMessage(SM_STARTPLAY));
    this.player = this.d.world.enter(
      { name: ch.name, account: ch.account, job: ch.job, sex: ch.sex, hair: ch.hair, level: ch.level },
      { map: ch.map, x: ch.x, y: ch.y, dir: ch.dir },
      (msg) => this.queue(msg),
    );
    this.stage = 'game';
  }
}
```

- [ ] **Step 4: Run the test to see it pass**

Run: `npx vitest run packages/server/src/net/session.test.ts`
Expected: PASS, 1 file, 8 tests.

- [ ] **Step 5: Commit**

```bash
git add packages/server/src/net/session.ts packages/server/src/net/session.test.ts
git commit -m "server: session stages for login, character select and game"
```

---

### Task 14: WebSocket server, entry point and two-client simulation test

**Files:**
- Create: `packages/server/src/net/server.ts`, `packages/server/src/main.ts`, `packages/server/src/testing/fakeClient.ts`
- Modify: `package.json` (root)
- Test: `packages/server/src/net/server.test.ts`

- [ ] **Step 1: Write the test client `packages/server/src/testing/fakeClient.ts`**

```ts
// Scripted WebSocket client for simulation tests.
import WebSocket from 'ws';
import { decodeBatch, encodeBatch, type GameMessage } from '@mir2/shared/protocol/codec';

export class FakeClient {
  readonly received: GameMessage[] = [];
  readonly closed: Promise<void>;
  private waiters: (() => void)[] = [];

  private constructor(private readonly ws: WebSocket) {
    this.closed = new Promise((resolve) => ws.once('close', () => resolve()));
    ws.on('message', (data) => {
      const buf = data as Buffer;
      for (const m of decodeBatch(new Uint8Array(buf.buffer, buf.byteOffset, buf.byteLength))) this.received.push(m);
      for (const w of this.waiters.splice(0)) w();
    });
  }

  static connect(url: string): Promise<FakeClient> {
    return new Promise((resolve, reject) => {
      const ws = new WebSocket(url);
      ws.once('open', () => resolve(new FakeClient(ws)));
      ws.once('error', reject);
    });
  }

  send(...msgs: GameMessage[]): void {
    this.ws.send(encodeBatch(msgs));
  }

  sendRaw(bytes: Uint8Array): void {
    this.ws.send(bytes);
  }

  /** Removes and returns the first received message that matches; waits up to timeoutMs. */
  async take(match: (m: GameMessage) => boolean, timeoutMs = 3000): Promise<GameMessage> {
    const deadline = Date.now() + timeoutMs;
    for (;;) {
      const i = this.received.findIndex(match);
      if (i >= 0) return this.received.splice(i, 1)[0];
      const left = deadline - Date.now();
      if (left <= 0) {
        throw new Error(`no matching message within ${timeoutMs} ms; waiting idents: ${this.received.map((m) => m.ident).join(',')}`);
      }
      await new Promise<void>((resolve) => {
        const t = setTimeout(resolve, left);
        this.waiters.push(() => {
          clearTimeout(t);
          resolve();
        });
      });
    }
  }

  close(): Promise<void> {
    if (this.ws.readyState !== WebSocket.CLOSED) this.ws.close();
    return this.closed;
  }
}
```

- [ ] **Step 2: Write the failing simulation test**

`packages/server/src/net/server.test.ts`:

```ts
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { makeMessage } from '@mir2/shared/protocol/codec';
import * as I from '@mir2/shared/protocol/idents';
import {
  actionMessage, decodeCharList, decodeTurn, encodeCredentials, encodeNewChar, encodeString,
} from '@mir2/shared/protocol/messages';
import { FakeClient } from '../testing/fakeClient';
import { createGameServer, type GameServer } from './server';

let server: GameServer;
let dir: string;
let url: string;

beforeAll(async () => {
  dir = mkdtempSync(path.join(os.tmpdir(), 'mir2-sim-'));
  writeFileSync(path.join(dir, '0.map'), buildMapBytes(40, 40));
  server = await createGameServer({
    port: 0, host: '127.0.0.1', dbPath: ':memory:', mapDir: dir, home: { map: '0', x: 20, y: 20 }, seed: 7, log: () => {},
  });
  url = `ws://127.0.0.1:${server.port}/ws`;
});

afterAll(async () => {
  await server.close();
  rmSync(dir, { recursive: true, force: true });
});

async function login(c: FakeClient, account: string, create: boolean): Promise<void> {
  if (create) {
    c.send(makeMessage(I.CM_ADDNEWUSER, {}, encodeCredentials({ account, password: 'pw' })));
    await c.take((m) => m.ident === I.SM_NEWID_SUCCESS);
  }
  c.send(makeMessage(I.CM_IDPASSWORD, {}, encodeCredentials({ account, password: 'pw' })));
  await c.take((m) => m.ident === I.SM_PASSOK_SELECTSERVER);
}

async function start(c: FakeClient, name: string): Promise<{ id: number; x: number; y: number }> {
  c.send(makeMessage(I.CM_SELCHR, {}, encodeString(name)));
  await c.take((m) => m.ident === I.SM_STARTPLAY);
  await c.take((m) => m.ident === I.SM_NEWMAP);
  const logon = await c.take((m) => m.ident === I.SM_LOGON);
  return { id: logon.recog, x: logon.param, y: logon.tag };
}

async function enter(c: FakeClient, account: string, name: string, sex: number): Promise<{ id: number; x: number; y: number }> {
  await login(c, account, true);
  c.send(makeMessage(I.CM_NEWCHR, {}, encodeNewChar({ name, hair: 3, job: 0, sex })));
  await c.take((m) => m.ident === I.SM_NEWCHR_SUCCESS);
  c.send(makeMessage(I.CM_QUERYCHR));
  const list = decodeCharList((await c.take((m) => m.ident === I.SM_QUERYCHR)).body);
  expect(list.map((x) => x.name)).toEqual([name]);
  return start(c, name);
}

describe('game server simulation (two clients)', () => {
  it('two players see each other, walk, disappear on logout, and the position is saved', async () => {
    const a = await FakeClient.connect(url);
    const b = await FakeClient.connect(url);
    const pa = await enter(a, 'simann', 'Ann', 1);
    const pb = await enter(b, 'simbob', 'Bob', 0);

    const seen = await a.take((m) => m.ident === I.SM_TURN && m.recog === pb.id && decodeTurn(m.body).name === 'Bob');
    expect([seen.param, seen.tag]).toEqual([pb.x, pb.y]);
    await b.take((m) => m.ident === I.SM_TURN && m.recog === pa.id && decodeTurn(m.body).name === 'Ann');

    const tx = pb.x + 1 === pa.x && pb.y === pa.y ? pb.x - 1 : pb.x + 1;
    b.send(actionMessage(I.CM_WALK, tx, pb.y, 2));
    await b.take((m) => m.ident === I.SM_ACTION_GOOD);
    const walk = await a.take((m) => m.ident === I.SM_WALK && m.recog === pb.id);
    expect([walk.param, walk.tag]).toEqual([tx, pb.y]);

    b.send(actionMessage(I.CM_TURN, tx + 5, pb.y, 4));
    await b.take((m) => m.ident === I.SM_ACTION_FAIL);

    await b.close();
    await a.take((m) => m.ident === I.SM_DISAPPEAR && m.recog === pb.id);

    const b2 = await FakeClient.connect(url);
    await login(b2, 'simbob', false);
    const again = await start(b2, 'Bob');
    expect([again.x, again.y]).toEqual([tx, pb.y]);
    await b2.close();
    await a.close();
  }, 20_000);

  it('a second login of the same account gets -3 and the first connection closes', async () => {
    const c1 = await FakeClient.connect(url);
    await login(c1, 'simdup', true);
    const c2 = await FakeClient.connect(url);
    c2.send(makeMessage(I.CM_IDPASSWORD, {}, encodeCredentials({ account: 'simdup', password: 'pw' })));
    const fail = await c2.take((m) => m.ident === I.SM_PASSWD_FAIL);
    expect(fail.recog).toBe(-3);
    await c1.closed;
    await c2.close();
  }, 20_000);

  it('closes the connection on a malformed message', async () => {
    const c = await FakeClient.connect(url);
    c.sendRaw(new Uint8Array([1, 2, 3]));
    await c.closed;
  });
});
```

- [ ] **Step 3: Run the test to see it fail**

Run: `npx vitest run packages/server/src/net/server.test.ts`
Expected: FAIL, `Failed to resolve import "./server"`.

- [ ] **Step 4: Write `packages/server/src/net/server.ts`**

```ts
// WebSocket server (path /ws) and the fixed-tick game loop (spec section 6).
// Each tick: World.tick (humans: queued actions, view scans), then every session flushes one batch.
import { readFileSync } from 'node:fs';
import { createServer } from 'node:http';
import type { AddressInfo } from 'node:net';
import path from 'node:path';
import { WebSocketServer, type RawData } from 'ws';
import { parseMap } from '@mir2/shared/map/mapFile';
import { createRng } from '@mir2/shared/util/rng';
import { HOME, SERVER_NAME, TICK_MS } from '../config';
import { Database } from '../db/database';
import { World, type HomePoint } from '../game/world';
import { Session } from './session';

export interface GameServerOptions {
  port: number;
  host?: string;
  dbPath: string;
  mapDir: string;
  home?: HomePoint;
  seed?: number;
  tickMs?: number;
  log?: (line: string) => void;
}

export interface GameServer {
  readonly port: number;
  close(): Promise<void>;
}

function toBytes(data: RawData): Uint8Array {
  if (Array.isArray(data)) return new Uint8Array(Buffer.concat(data));
  if (data instanceof ArrayBuffer) return new Uint8Array(data);
  return new Uint8Array(data.buffer, data.byteOffset, data.byteLength);
}

export async function createGameServer(o: GameServerOptions): Promise<GameServer> {
  const log = o.log ?? ((line: string) => console.log(`${new Date().toISOString()} ${line}`));
  const now = (): number => Math.floor(performance.now());
  const db = new Database(o.dbPath);
  const home = o.home ?? HOME;
  const world = new World({
    loadMap: (name) => parseMap(readFileSync(path.join(o.mapDir, `${name}.map`))),
    home,
    rng: createRng(o.seed ?? Date.now()),
    log,
  });
  world.envir(home.map); // load the home map now, so a missing map fails at start

  const registry = new Map<string, Session>();
  const sessions = new Set<Session>();
  const http = createServer((_req, res) => {
    res.writeHead(404);
    res.end();
  });
  const wss = new WebSocketServer({ server: http, path: '/ws' });
  wss.on('connection', (ws) => {
    const session = new Session({
      db, world, registry, now, wallClock: Date.now, log, serverName: SERVER_NAME,
      transport: {
        send: (bytes) => {
          if (ws.readyState === ws.OPEN) ws.send(bytes);
        },
        close: () => ws.close(),
      },
    });
    sessions.add(session);
    ws.on('message', (data, isBinary) => {
      if (!isBinary) {
        log('text frame: closing the connection');
        session.close('text frame');
        return;
      }
      session.receive(toBytes(data));
    });
    ws.on('close', () => {
      session.close('disconnect');
      sessions.delete(session);
    });
    ws.on('error', (e) => log(`socket error: ${e.message}`));
  });

  const timer = setInterval(() => {
    try {
      world.tick(now());
    } catch (e) {
      log(`tick error: ${e instanceof Error ? (e.stack ?? e.message) : String(e)}`);
    }
    for (const s of sessions) s.flush();
  }, o.tickMs ?? TICK_MS);

  await new Promise<void>((resolve) => http.listen(o.port, o.host ?? '0.0.0.0', resolve));
  const port = (http.address() as AddressInfo).port;

  return {
    port,
    async close(): Promise<void> {
      clearInterval(timer);
      for (const s of sessions) s.close('shutdown');
      for (const c of wss.clients) c.terminate();
      await new Promise<void>((resolve) => wss.close(() => resolve()));
      http.closeAllConnections();
      await new Promise<void>((resolve) => http.close(() => resolve()));
      db.close();
    },
  };
}
```

- [ ] **Step 5: Run the simulation test to see it pass**

Run: `npx vitest run packages/server/src/net/server.test.ts`
Expected: PASS, 1 file, 3 tests (about 2–4 s).

- [ ] **Step 6: Write the entry point `packages/server/src/main.ts`**

```ts
// Game server entry. Env: MIR2_PORT (7000), MIR2_DB (data/mir2.sqlite; ':memory:' for tests),
// MIR2_MAP_DIR (GeeM2 maps), MIR2_SEED (RNG seed).
import { mkdirSync } from 'node:fs';
import path from 'node:path';
import { DEFAULT_DB_PATH, DEFAULT_MAP_DIR, DEFAULT_PORT } from './config';
import { createGameServer } from './net/server';

const dbPath = process.env.MIR2_DB ?? DEFAULT_DB_PATH;
if (dbPath !== ':memory:') mkdirSync(path.dirname(dbPath), { recursive: true });

const server = await createGameServer({
  port: Number(process.env.MIR2_PORT ?? DEFAULT_PORT),
  dbPath,
  mapDir: process.env.MIR2_MAP_DIR ?? DEFAULT_MAP_DIR,
  seed: process.env.MIR2_SEED ? Number(process.env.MIR2_SEED) : undefined,
});
console.log(`mir2 server: ws://localhost:${server.port}/ws  (db ${dbPath})`);

for (const signal of ['SIGINT', 'SIGTERM'] as const) {
  process.on(signal, () => {
    void server.close().then(() => process.exit(0));
  });
}
```

Add to the root `package.json` `scripts`, after `"dev"`: `"server": "npm run start -w @mir2/server",`.

- [ ] **Step 7: Start the real server once**

Run: `MIR2_DB=:memory: npm run server` in a second terminal (or `run_in_background`).
Expected: `mir2 server: ws://localhost:7000/ws  (db :memory:)` (plus an SQLite ExperimentalWarning). Stop it with Ctrl+C. If it fails with `ENOENT ... 0.map`, run Task 7 first.

- [ ] **Step 8: Run all tests and the type check**

Run: `npm test && npm run typecheck`
Expected: all PASS; `tsc` prints nothing.

- [ ] **Step 9: Commit**

```bash
git add package.json packages/server/src/net/server.ts packages/server/src/net/server.test.ts packages/server/src/main.ts packages/server/src/testing
git commit -m "server: WebSocket endpoint, 10 ms loop, entry point and two-client simulation test"
```

---
### Task 15: Client — mid-layer offset and camera math

**Files:**
- Create: `packages/client/src/game/camera.ts`
- Modify: `packages/client/src/map/cellLayers.ts`, `packages/client/src/map/cellLayers.test.ts`, `packages/client/src/viewer/mapView.ts`
- Test: `packages/client/src/game/camera.test.ts`

- [ ] **Step 1: Write the failing tests**

In `packages/client/src/map/cellLayers.test.ts`, change the import line to:

```ts
import { backgroundRef, flatPlacement, frontRef, middlePlacement, middleRef, MIDDLE_Y_OFFSET, objectLibName, tallPlacement } from './cellLayers';
```

and add at the end of the file:

```ts
describe('middlePlacement', () => {
  it('draws SmTiles one cell lower than the background (PlayScn.pas:555 vs 581)', () => {
    expect(MIDDLE_Y_OFFSET).toBe(32);
    expect(middlePlacement(3, 4)).toEqual({ x: 144, y: 160 });
  });
});
```

`packages/client/src/game/camera.test.ts`:

```ts
import { describe, expect, it } from 'vitest';
import { cellToScreen, mouseToCell, PLAYER_SCREEN_X, PLAYER_SCREEN_Y, viewWindow, worldOffset } from './camera';

const standing = { rx: 289, ry: 618, shiftX: 0, shiftY: 0 };

describe('camera (PlayScn.pas, 800x600)', () => {
  it('puts the player render cell at (366, 192)', () => {
    expect([PLAYER_SCREEN_X, PLAYER_SCREEN_Y]).toEqual([366, 192]);
    expect(cellToScreen(standing, 289, 618)).toEqual({ x: 366, y: 192 });
    expect(cellToScreen(standing, 290, 617)).toEqual({ x: 414, y: 160 });
    expect(cellToScreen({ ...standing, shiftX: 8 }, 289, 618)).toEqual({ x: 358, y: 192 });
  });

  it('worldOffset moves world pixel (x*48, y*32) onto the same screen point', () => {
    const o = worldOffset(standing);
    expect(o).toEqual({ x: 366 - 289 * 48, y: 192 - 618 * 32 });
    expect(290 * 48 + o.x).toBe(414);
    const s = { rx: 289, ry: 618, shiftX: -24, shiftY: 16 };
    const os = worldOffset(s);
    expect(290 * 48 + os.x).toBe(cellToScreen(s, 290, 618).x);
    expect(618 * 32 + os.y).toBe(cellToScreen(s, 290, 618).y);
  });

  it('mouseToCell copies CXYfromMouseXY with banker rounding (PlayScn.pas:1859-1868)', () => {
    expect(mouseToCell(standing, 390, 208)).toEqual({ x: 289, y: 618 });
    expect(mouseToCell(standing, 436, 240)).toEqual({ x: 289, y: 618 });
    expect(mouseToCell(standing, 437, 241)).toEqual({ x: 290, y: 619 });
    expect(mouseToCell(standing, 508, 224)).toEqual({ x: 291, y: 618 });
    expect(mouseToCell({ ...standing, shiftX: 8 }, 404, 224)).toEqual({ x: 289, y: 618 });
  });

  it('viewWindow covers the Delphi tile and object loops', () => {
    expect(viewWindow(289, 618)).toEqual({ x0: 277, x1: 301, y0: 608, y1: 661 });
  });
});
```

- [ ] **Step 2: Run the tests to see them fail**

Run: `npx vitest run packages/client/src/map/cellLayers.test.ts packages/client/src/game/camera.test.ts`
Expected: FAIL: `Failed to resolve import "./camera"`; `middlePlacement is not a function`.

- [ ] **Step 3: Change `packages/client/src/map/cellLayers.ts`**

Replace the first two comment lines with:

```ts
// Delphi map draw rules for one cell. World pixel of cell (x, y) top-left = (x*48, y*32);
// game/camera.ts maps world pixels to the screen with the Delphi camera (PlayScn.pas).
import { objectLibName } from '@mir2/shared/map/objectLib';
```

(keep the existing `import type { MapCell } ...` line below it).

Replace the function `objectLibName` (the 4 lines from `/** MShare.pas:783-800 GetObjs` to its closing `}`) with:

```ts
/** MShare.pas:783-800 GetObjs (shared with the asset scan). */
export { objectLibName };
```

Add after the function `middleRef`:

```ts
/**
 * PlayScn.pas:541-596 DrawTileMap: for the same row j the background starts at nY := -UNITY*2 (line 555)
 * but the SmTiles layer starts at nY := -UNITY (line 581), so a SmTiles image lands 32 px LOWER than the
 * background and the 48x32 front objects of the same cell. Crystal draws both at the same y; we follow
 * Delphi (M1 decision; the e2e map screenshot is the visual check).
 */
export const MIDDLE_Y_OFFSET = UNIT_Y;

export function middlePlacement(x: number, y: number): { x: number; y: number } {
  return { x: x * UNIT_X, y: y * UNIT_Y + MIDDLE_Y_OFFSET };
}
```

- [ ] **Step 4: Use the offset in the M0 map view**

In `packages/client/src/viewer/mapView.ts`, add `middlePlacement` to the import list from `'../map/cellLayers'`, and replace:

```ts
      if (mid) place(midLayer, mid, x * UNIT_X, y * UNIT_Y);
```

with:

```ts
      if (mid) {
        const mp = middlePlacement(x, y);
        place(midLayer, mid, mp.x, mp.y);
      }
```

- [ ] **Step 5: Write `packages/client/src/game/camera.ts`**

```ts
// Delphi camera for the 800x600 client (MirClient/PlayScn.pas). The map view is 800x445 at (0,0);
// the bottom 155 px belong to the UI panel (Share.pas:31-32). The player never moves on screen:
// the world scrolls (PlayScn.pas:1366 + Actor.pas:3842 cancel the player's own shift).
import { bankersRound } from '@mir2/shared/util/delphi';
import { LONGHEIGHT_IMAGE, UNIT_X, UNIT_Y } from '../map/cellLayers';

export const MAP_VIEW_WIDTH = 800;
export const MAP_VIEW_HEIGHT = 445;
/** (Rx-Left)*UNITX + defx with Left = Rx-9 and defx = -UNITX*2 - sx + AAX + 14 (PlayScn.pas:1084-1090, 1130). */
export const PLAYER_SCREEN_X = 366;
/** (Ry-Top-1)*UNITY + defy with Top = Ry-9 and defy = -UNITY*2 - sy (PlayScn.pas:1131, 1366). */
export const PLAYER_SCREEN_Y = 192;

/** The player's render cell (m_nRx, m_nRy) and walk shift (m_nShiftX/Y). */
export interface CameraState {
  rx: number;
  ry: number;
  shiftX: number;
  shiftY: number;
}

/** Position for the world container, whose cell (x, y) sits at world pixel (x*48, y*32). */
export function worldOffset(c: CameraState): { x: number; y: number } {
  return { x: PLAYER_SCREEN_X - (c.rx * UNIT_X + c.shiftX), y: PLAYER_SCREEN_Y - (c.ry * UNIT_Y + c.shiftY) };
}

/** Screen top-left of cell (x, y): X = (x-Rx)*48 + 366 - sx, Y = (y-Ry)*32 + 192 - sy. */
export function cellToScreen(c: CameraState, x: number, y: number): { x: number; y: number } {
  return { x: (x - c.rx) * UNIT_X + PLAYER_SCREEN_X - c.shiftX, y: (y - c.ry) * UNIT_Y + PLAYER_SCREEN_Y - c.shiftY };
}

/** PlayScn.pas:1859-1868 CXYfromMouseXY (800x600). The pick grid is offset from the drawn grid; copied as is. */
export function mouseToCell(c: CameraState, mx: number, my: number): { x: number; y: number } {
  return {
    x: bankersRound((mx - 364 + c.shiftX - UNIT_X) / UNIT_X) + c.rx,
    y: bankersRound((my - 192 + c.shiftY - UNIT_Y) / UNIT_Y) + c.ry,
  };
}

/** Inclusive cell window to keep drawn. Superset of PlayScn.pas:556-558 (tiles) and 1137-1141 (objects down to +LONGHEIGHT_IMAGE). */
export interface CellWindow {
  x0: number;
  x1: number;
  y0: number;
  y1: number;
}

export function viewWindow(rx: number, ry: number): CellWindow {
  return { x0: rx - 12, x1: rx + 12, y0: ry - 10, y1: ry + 8 + LONGHEIGHT_IMAGE };
}
```

- [ ] **Step 6: Run the tests to see them pass**

Run: `npx vitest run packages/client/src/map packages/client/src/game/camera.test.ts`
Expected: PASS, 2 files, 16 tests.

- [ ] **Step 7: Type check and commit**

Run: `npm run typecheck`
Expected: no output.

```bash
git add packages/client/src/map packages/client/src/game/camera.ts packages/client/src/game/camera.test.ts packages/client/src/viewer/mapView.ts
git commit -m "client: Delphi camera math and SmTiles drawn one cell lower (PlayScn.pas:555/581)"
```

---

### Task 16: Client — walk shift table and weapon draw order

**Files:**
- Create: `packages/client/src/actor/shift.ts`, `packages/client/src/actor/weaponOrder.ts`
- Test: `packages/client/src/actor/shift.test.ts`, `packages/client/src/actor/weaponOrder.test.ts`

- [ ] **Step 1: Write the failing tests**

`packages/client/src/actor/shift.test.ts` (tables from `/tmp/m1r/shift.js`, research section 2.3; entry = `[Rx-CurrX, Ry-CurrY, shiftX, shiftY]` for cur = 0..6):

```ts
import { describe, expect, it } from 'vitest';
import { actorShift } from './shift';

const WALK = [
  [[0, 1, 0, 0], [0, 1, 0, -5], [0, 1, 0, -11], [0, 0, 0, 16], [0, 0, 0, 11], [0, 0, 0, 5], [0, 0, 0, 0]],
  [[-1, 1, 0, 0], [-1, 1, 8, -5], [-1, 1, 16, -11], [-1, 1, 24, -16], [-1, 1, 32, -21], [0, 0, -8, 5], [0, 0, 0, 0]],
  [[-1, 0, 0, 0], [-1, 0, 8, 0], [-1, 0, 16, 0], [0, 0, -24, 0], [0, 0, -16, 0], [0, 0, -8, 0], [0, 0, 0, 0]],
  [[-1, -1, 0, 0], [0, 0, -40, -27], [0, 0, -32, -21], [0, 0, -24, -16], [0, 0, -16, -11], [0, 0, -8, -5], [0, 0, 0, 0]],
  [[0, -1, 0, 0], [0, -1, 0, 5], [0, 0, 0, -21], [0, 0, 0, -16], [0, 0, 0, -11], [0, 0, 0, -5], [0, 0, 0, 0]],
  [[1, -1, 0, 0], [0, 0, 40, -27], [0, 0, 32, -21], [0, 0, 24, -16], [0, 0, 16, -11], [0, 0, 8, -5], [0, 0, 0, 0]],
  [[1, 0, 0, 0], [1, 0, -8, 0], [1, 0, -16, 0], [0, 0, 24, 0], [0, 0, 16, 0], [0, 0, 8, 0], [0, 0, 0, 0]],
  [[1, 1, 0, 0], [1, 1, -8, -5], [1, 1, -16, -11], [1, 1, -24, -16], [1, 1, -32, -21], [0, 0, 8, 5], [0, 0, 0, 0]],
];

const RUN = [
  [[0, 2, 0, 0], [0, 2, 0, -11], [0, 2, 0, -21], [0, 0, 0, 32], [0, 0, 0, 21], [0, 0, 0, 11], [0, 0, 0, 0]],
  [[-2, 2, 0, 0], [-2, 2, 16, -11], [-2, 2, 32, -21], [-2, 2, 48, -32], [-2, 2, 64, -43], [0, 0, -16, 11], [0, 0, 0, 0]],
  [[-2, 0, 0, 0], [-2, 0, 16, 0], [-2, 0, 32, 0], [0, 0, -48, 0], [0, 0, -32, 0], [0, 0, -16, 0], [0, 0, 0, 0]],
  [[-2, -2, 0, 0], [0, 0, -80, -53], [0, 0, -64, -43], [0, 0, -48, -32], [0, 0, -32, -21], [0, 0, -16, -11], [0, 0, 0, 0]],
  [[0, -2, 0, 0], [0, -2, 0, 11], [0, 0, 0, -43], [0, 0, 0, -32], [0, 0, 0, -21], [0, 0, 0, -11], [0, 0, 0, 0]],
  [[2, -2, 0, 0], [0, 0, 80, -53], [0, 0, 64, -43], [0, 0, 48, -32], [0, 0, 32, -21], [0, 0, 16, -11], [0, 0, 0, 0]],
  [[2, 0, 0, 0], [2, 0, -16, 0], [2, 0, -32, 0], [0, 0, 48, 0], [0, 0, 32, 0], [0, 0, 16, 0], [0, 0, 0, 0]],
  [[2, 2, 0, 0], [2, 2, -16, -11], [2, 2, -32, -21], [2, 2, -48, -32], [2, 2, -64, -43], [0, 0, 16, 11], [0, 0, 0, 0]],
];

describe('actorShift (TActor.Shift, Actor.pas:1779-1884)', () => {
  for (const [label, step, table] of [['walk', 1, WALK], ['run', 2, RUN]] as const) {
    it(`matches the Delphi ${label} table for all 8 directions and cur 0..6`, () => {
      for (let dir = 0; dir < 8; dir++) {
        for (let cur = 0; cur <= 6; cur++) {
          const [dx, dy, sx, sy] = table[dir][cur];
          expect(actorShift(dir, step, cur, 6, 100, 100), `dir ${dir} cur ${cur}`).toEqual({ rx: 100 + dx, ry: 100 + dy, shiftX: sx, shiftY: sy });
        }
      }
    });
  }

  it('clamps cur to max', () => {
    expect(actorShift(2, 1, 9, 6, 5, 5)).toEqual({ rx: 5, ry: 5, shiftX: 0, shiftY: 0 });
  });
});
```

`packages/client/src/actor/weaponOrder.test.ts`:

```ts
import { describe, expect, it } from 'vitest';
import { WEAPON_ORDER_FRAMES, weaponInFront } from './weaponOrder';

const pattern = (sex: number, from: number, n: number): string =>
  Array.from({ length: n }, (_, i) => (weaponInFront(sex, from + i) ? '1' : '0')).join('');

describe('weaponInFront (WORDER, Actor.pas:465-551)', () => {
  it('has 600 frames per sex', () => {
    expect(WEAPON_ORDER_FRAMES).toBe(600);
  });

  it('stand and walk: behind for dirs 0 and 4-7, in front for 1-3', () => {
    expect(pattern(0, 0, 4)).toBe('0000'); // stand dir 0
    expect(pattern(0, 8, 4)).toBe('1111'); // stand dir 1
    expect(pattern(0, 32, 4)).toBe('0000'); // stand dir 4
    expect(pattern(0, 64 + 16, 6)).toBe('111111'); // walk dir 2
    expect(pattern(0, 64 + 40, 6)).toBe('000000'); // walk dir 5
  });

  it('run dir 4 and 5, hit dir 0 and 3, and the male/female warmode difference', () => {
    expect(pattern(0, 128 + 32, 6)).toBe('001111');
    expect(pattern(0, 128 + 40, 6)).toBe('001110');
    expect(pattern(0, 200, 6)).toBe('111000');
    expect(pattern(0, 224, 6)).toBe('111111');
    expect(pattern(0, 192, 8)).toBe('01110000');
    expect(pattern(1, 192, 8)).toBe('11110000');
  });
});
```

- [ ] **Step 2: Run the tests to see them fail**

Run: `npx vitest run packages/client/src/actor/shift.test.ts packages/client/src/actor/weaponOrder.test.ts`
Expected: FAIL, `Failed to resolve import "./shift"` and `"./weaponOrder"`.

- [ ] **Step 3: Write `packages/client/src/actor/shift.ts`**

```ts
// TActor.Shift (MirClient/Actor.pas:1779-1884): during a walk or run, the cell the actor is drawn
// relative to (m_nRx, m_nRy) and the pixel shift (m_nShiftX/Y). The cell switches from the old to the
// new cell part way; the visual position is continuous. Delphi Round = banker's rounding.
import { bankersRound as R } from '@mir2/shared/util/delphi';
import { UNIT_X, UNIT_Y } from '../map/cellLayers';

export interface ShiftState {
  rx: number;
  ry: number;
  shiftX: number;
  shiftY: number;
}

const z = (n: number): number => (n === 0 ? 0 : n); // no -0

/**
 * @param dir   direction 0..7
 * @param step  1 = walk, 2 = run
 * @param cur   frames shown so far, 0..max (Actor.pas:2706-2711)
 * @param max   frames of the action (6)
 * @param currX destination cell: m_nCurrX/Y is set when the action starts (Actor.pas:1569-1572)
 */
export function actorShift(dir: number, step: number, cur: number, max: number, currX: number, currY: number): ShiftState {
  const unx = UNIT_X * step;
  const uny = UNIT_Y * step;
  const c = Math.min(cur, max);
  let rx = currX;
  let ry = currY;
  let sx = 0;
  let sy = 0;
  let ss: number;
  let v: number;
  switch (dir) {
    case 0:
      ss = R((max - c) / max) * step;
      ry = currY + ss;
      sy = ss === step ? -R((uny / max) * c) : R((uny / max) * (max - c));
      break;
    case 1:
      v = max >= 6 ? 2 : 0;
      ss = R((max - c + v) / max) * step;
      rx = currX - ss;
      ry = currY + ss;
      if (ss === step) {
        sx = R((unx / max) * c);
        sy = -R((uny / max) * c);
      } else {
        sx = -R((unx / max) * (max - c));
        sy = R((uny / max) * (max - c));
      }
      break;
    case 2:
      ss = R((max - c) / max) * step;
      rx = currX - ss;
      sx = ss === step ? R((unx / max) * c) : -R((unx / max) * (max - c));
      break;
    case 3:
      v = max >= 6 ? 2 : 0;
      ss = R((max - c - v) / max) * step;
      rx = currX - ss;
      ry = currY - ss;
      if (ss === step) {
        sx = R((unx / max) * c);
        sy = R((uny / max) * c);
      } else {
        sx = -R((unx / max) * (max - c));
        sy = -R((uny / max) * (max - c));
      }
      break;
    case 4:
      v = max >= 6 ? 1 : 0;
      ss = R((max - c - v) / max) * step;
      ry = currY - ss;
      sy = ss === step ? R((uny / max) * c) : -R((uny / max) * (max - c));
      break;
    case 5:
      v = max >= 6 ? 2 : 0;
      ss = R((max - c - v) / max) * step;
      rx = currX + ss;
      ry = currY - ss;
      if (ss === step) {
        sx = -R((unx / max) * c);
        sy = R((uny / max) * c);
      } else {
        sx = R((unx / max) * (max - c));
        sy = -R((uny / max) * (max - c));
      }
      break;
    case 6:
      ss = R((max - c) / max) * step;
      rx = currX + ss;
      sx = ss === step ? -R((unx / max) * c) : R((unx / max) * (max - c));
      break;
    case 7:
      v = max >= 6 ? 2 : 0;
      ss = R((max - c + v) / max) * step;
      rx = currX + ss;
      ry = currY + ss;
      if (ss === step) {
        sx = -R((unx / max) * c);
        sy = -R((uny / max) * c);
      } else {
        sx = R((unx / max) * (max - c));
        sy = R((uny / max) * (max - c));
      }
      break;
    default:
      break;
  }
  return { rx, ry, shiftX: z(sx), shiftY: z(sy) };
}
```

- [ ] **Step 4: Write `packages/client/src/actor/weaponOrder.ts`**

```ts
// WORDER (MirClient/Actor.pas:465-551): '1' = draw the weapon in front of the body, '0' = behind it,
// per sex and per frame inside the 600-frame human block. THumActor.DrawChr reads
// WORDER[sex][m_nCurrentFrame] (Actor.pas:3787-3788). Extracted from the Delphi table (/tmp/m1r/worder.json).
export const WEAPON_ORDER_FRAMES = 600;

const ROWS: readonly [string, string] = [
  // male (sex 0)
  '0000000011111111111111111111111100000000000011110000111100001111000000001111111111111111111111110000'
  + '0000000000010000000100000001000000001111111111111111111111110011111100111001000000010000000101110000'
  + '1110001111100000111000001111111111111111111000000000000011110011011000110110001111100000111001111111'
  + '1111011111110001110001111011110100001100000011111000110010001110000101100000000011101111100000000011'
  + '0000001100000011100001111111111101111111001100110001001100101111110001000001111111111111111111111111'
  + '1111000111110001111100011111000111110011111101111111111111111111111100011111000111110001111100011111',
  // female (sex 1)
  '0000000011111111111111111111111100000000000011110000111100001111000000001111111111111111111111110000'
  + '0000000000010000000100000001000000001111111111111111111111110011111100111001000000010000000111110000'
  + '1110001111100000111000001111111111111111111000000000000011110011011000110110001111100000111001111111'
  + '1111011111110001110001111011110100001100000011111000110010001110000101100000000011101111100000000011'
  + '0000001100000011100001111111111101111111001100110001001100101111110001000001111111111111111111111111'
  + '1111000111110001111100011111000111110011111101111111111111111111111100011111000111110001111100011111',
];

export function weaponInFront(sex: number, frame: number): boolean {
  return ROWS[sex & 1].charCodeAt(frame) === 0x31;
}
```

- [ ] **Step 5: Run the tests to see them pass**

Run: `npx vitest run packages/client/src/actor/shift.test.ts packages/client/src/actor/weaponOrder.test.ts`
Expected: PASS, 2 files, 6 tests.

- [ ] **Step 6: Commit**

```bash
git add packages/client/src/actor/shift.ts packages/client/src/actor/shift.test.ts packages/client/src/actor/weaponOrder.ts packages/client/src/actor/weaponOrder.test.ts
git commit -m "client: TActor.Shift walk/run table and WORDER weapon draw order"
```

---

### Task 17: Client — human actor animation state

**Files:**
- Create: `packages/client/src/actor/humanActor.ts`
- Test: `packages/client/src/actor/humanActor.test.ts`

- [ ] **Step 1: Write the failing test**

`packages/client/src/actor/humanActor.test.ts`:

```ts
import { describe, expect, it } from 'vitest';
import { makeHumanFeature, nakedHumanFeature } from '@mir2/shared/game/feature';
import { HumanActor } from './humanActor';

const F = nakedHumanFeature(0, 3);

describe('HumanActor remote walk', () => {
  it('plays 6 frames, one per move tick, with the Delphi cell switch, then idles', () => {
    const a = new HumanActor(7, 10, 10, 4, F, 0);
    expect(a.isIdle()).toBe(true);
    a.enqueue({ action: 'walk', x: 11, y: 10, dir: 2 });
    expect(a.isIdle()).toBe(false);
    a.moveTick(100);
    expect([a.action, a.x, a.y, a.dir, a.n]).toEqual(['walk', 11, 10, 2, 0]);
    expect(a.view(100)).toEqual({ rx: 10, ry: 10, shiftX: 8, shiftY: 0, frame: 80 });
    a.moveTick(200);
    expect(a.view(200)).toEqual({ rx: 10, ry: 10, shiftX: 16, shiftY: 0, frame: 81 });
    a.moveTick(300);
    expect(a.view(300)).toEqual({ rx: 11, ry: 10, shiftX: -24, shiftY: 0, frame: 82 });
    a.moveTick(400);
    a.moveTick(500);
    a.moveTick(600);
    expect(a.view(600)).toEqual({ rx: 11, ry: 10, shiftX: 0, shiftY: 0, frame: 85 });
    a.moveTick(700);
    expect(a.action).toBe('stand');
    expect(a.view(700)).toEqual({ rx: 11, ry: 10, shiftX: 0, shiftY: 0, frame: 85 });
    expect(a.view(900).frame).toBe(16);
    expect(a.view(1400).frame).toBe(17);
  });

  it('catches up with 2 frames per tick while 2 or more moves wait', () => {
    const a = new HumanActor(7, 10, 10, 2, F, 0);
    a.enqueue({ action: 'walk', x: 11, y: 10, dir: 2 });
    a.enqueue({ action: 'walk', x: 12, y: 10, dir: 2 });
    a.enqueue({ action: 'walk', x: 13, y: 10, dir: 2 });
    a.moveTick(100);
    a.moveTick(200);
    expect(a.n).toBe(2);
    a.moveTick(300);
    a.moveTick(400);
    expect(a.n).toBe(5);
    a.moveTick(500);
    expect([a.action, a.x, a.n, a.queue.length]).toEqual(['walk', 12, 0, 1]);
    a.moveTick(600);
    expect(a.n).toBe(1);
  });

  it('plays a turn as 4 stand frames of 200 ms', () => {
    const a = new HumanActor(7, 5, 5, 0, F, 0);
    a.enqueue({ action: 'turn', x: 5, y: 5, dir: 3 });
    a.moveTick(100);
    expect([a.action, a.dir]).toEqual(['turn', 3]);
    a.update(550);
    expect(a.n).toBe(2);
    expect(a.frame(550)).toBe(3 * 8 + 2);
    a.update(900);
    expect(a.isIdle()).toBe(true);
  });
});

describe('HumanActor own moves', () => {
  it('moves at once (prediction) and returns to the old cell on MoveFail', () => {
    const me = new HumanActor(1, 10, 10, 4, F, 0, true);
    me.startOwn({ action: 'walk', x: 10, y: 9, dir: 0 }, 0);
    expect([me.x, me.y, me.dir, me.action]).toEqual([10, 9, 0, 'walk']);
    me.moveTick(100);
    me.moveFail(150);
    expect([me.x, me.y, me.dir, me.action]).toEqual([10, 10, 4, 'stand']);
    expect(me.isIdle()).toBe(true);
  });
});

describe('HumanActor layers (Actor.pas:3721-3769)', () => {
  it('gives body, hair and weapon frame indices and the weapon order', () => {
    const female = new HumanActor(1, 0, 0, 0, nakedHumanFeature(1, 3), 0);
    expect(female.layers(8)).toEqual({ body: 608, hair: 4208, weapon: -1, weaponInFront: true });
    const armed = new HumanActor(2, 0, 0, 0, makeHumanFeature(0, 0, 4, 0), 0);
    expect(armed.layers(0)).toEqual({ body: 0, hair: -1, weapon: 2400, weaponInFront: false });
  });
});
```

- [ ] **Step 2: Run the test to see it fail**

Run: `npx vitest run packages/client/src/actor/humanActor.test.ts`
Expected: FAIL, `Failed to resolve import "./humanActor"`.

- [ ] **Step 3: Write `packages/client/src/actor/humanActor.ts`**

```ts
// One human actor on the client: action queue, frame counter, walk/run shift and layer indices.
// Ported from TActor / THumActor (MirClient/Actor.pas). Walk and run frames advance on the 100 ms move
// tick (PlayScn.pas:955-981; HA.walk/run ftime is not used, Actor.pas:3586-3596): 6 frames = 600 ms.
// Turn and idle frames use update(now).
import { bodyOffset, dressOf, hairOf, hairOffset, sexOfDress, weaponOf, weaponOffset } from '@mir2/shared/game/feature';
import { HA, type ActionFrames } from './frames';
import { actorShift } from './shift';
import { weaponInFront } from './weaponOrder';

export const BODY_LIB = 'hum';
/** Shanda hair.wzl is an empty stub; hair2 (Legend of mirt) holds the hair art. */
export const HAIR_LIB = 'hair2';
export const WEAPON_LIB = 'weapon';

/** PlayScn.pas:955-961: actors move one frame per tick of at least 100 ms. */
export const MOVE_TICK_MS = 100;
export const MOVE_FRAMES = 6;
/** Turn plays the stand frames at HA.stand.ftime (Actor.pas:3168-3180). */
export const TURN_FRAME_MS = HA.stand.ftime;
/** DefaultMotion: idle frames start 200 ms after a move and change every 500 ms (Actor.pas:3669-3681). */
export const IDLE_DELAY_MS = 200;
export const IDLE_FRAME_MS = 500;

export type ActorAction = 'stand' | 'walk' | 'run' | 'turn';

export interface ActorMove {
  action: 'walk' | 'run' | 'turn';
  /** Destination cell for walk/run, own cell for turn. */
  x: number;
  y: number;
  dir: number;
}

export interface ActorView {
  rx: number;
  ry: number;
  shiftX: number;
  shiftY: number;
  /** Frame inside the 600-frame block. */
  frame: number;
}

export interface ActorLayers {
  body: number;
  /** -1 = no hair. */
  hair: number;
  /** -1 = no weapon. */
  weapon: number;
  weaponInFront: boolean;
}

export function actionFrame(a: ActionFrames, dir: number, n: number): number {
  return a.start + dir * (a.frame + a.skip) + n;
}

export class HumanActor {
  name = '';
  action: ActorAction = 'stand';
  /** Frame inside the current action (m_nCurrentFrame - m_nStartFrame). */
  n = 0;
  readonly queue: ActorMove[] = [];
  oldX: number;
  oldY: number;
  oldDir: number;
  private actionStart = 0;
  private idleSince: number;
  private lastFrame: number;

  constructor(
    readonly id: number,
    public x: number,
    public y: number,
    public dir: number,
    public feature: number,
    now: number,
    readonly isSelf = false,
  ) {
    this.oldX = x;
    this.oldY = y;
    this.oldDir = dir;
    this.idleSince = now - IDLE_DELAY_MS;
    this.lastFrame = actionFrame(HA.stand, dir, 0);
  }

  isIdle(): boolean {
    return this.action === 'stand' && this.queue.length === 0;
  }

  /** Other actors: server messages go to the actor's message list (PlayScn.pas:2374-2470). */
  enqueue(m: ActorMove): void {
    this.queue.push(m);
  }

  /** Own actor: ReadyAction moves at once (Actor.pas:1454-1600) and keeps the old cell for MoveFail. */
  startOwn(m: ActorMove, now: number): void {
    this.oldX = this.x;
    this.oldY = this.y;
    this.oldDir = this.dir;
    this.queue.length = 0;
    this.begin(m, now);
  }

  /** Actor.pas:2788-2796 MoveFail: stop, go back to the old cell and direction. */
  moveFail(now: number): void {
    this.endAction(now);
    this.x = this.oldX;
    this.y = this.oldY;
    this.dir = this.oldDir;
    this.queue.length = 0;
    this.lastFrame = actionFrame(HA.stand, this.dir, 0);
  }

  /** Every 100 ms: walk/run advance 1 frame (2 for other actors with >= 2 waiting moves, Actor.pas:2685-2690). */
  moveTick(now: number): void {
    if (this.action === 'walk' || this.action === 'run') {
      if (this.n < MOVE_FRAMES - 1) {
        const much = !this.isSelf && this.queue.length >= 2;
        this.n = Math.min(MOVE_FRAMES - 1, this.n + (much ? 2 : 1));
      } else {
        this.endAction(now);
      }
    }
    if (this.action === 'stand' && this.queue.length > 0) this.begin(this.queue.shift()!, now);
  }

  /** Every render frame: the turn animation (Actor.pas:3600-3620). */
  update(now: number): void {
    if (this.action !== 'turn') return;
    const n = Math.floor((now - this.actionStart) / TURN_FRAME_MS);
    if (n >= HA.stand.frame) this.endAction(now);
    else this.n = n;
  }

  frame(now: number): number {
    switch (this.action) {
      case 'walk':
        return actionFrame(HA.walk, this.dir, this.n);
      case 'run':
        return actionFrame(HA.run, this.dir, this.n);
      case 'turn':
        return actionFrame(HA.stand, this.dir, this.n);
      default: {
        const idle = now - this.idleSince;
        if (idle < IDLE_DELAY_MS) return this.lastFrame;
        return actionFrame(HA.stand, this.dir, Math.floor((idle - IDLE_DELAY_MS) / IDLE_FRAME_MS) % HA.stand.frame);
      }
    }
  }

  view(now: number): ActorView {
    const frame = this.frame(now);
    if (this.action === 'walk' || this.action === 'run') {
      const s = actorShift(this.dir, this.action === 'run' ? 2 : 1, this.n + 1, MOVE_FRAMES, this.x, this.y);
      return { ...s, frame };
    }
    return { rx: this.x, ry: this.y, shiftX: 0, shiftY: 0, frame };
  }

  /** THumActor.DrawChr library indices: body, hair, weapon, and WORDER (Actor.pas:3721-3769, 3787-3788). */
  layers(frame: number): ActorLayers {
    const dress = dressOf(this.feature);
    const sex = sexOfDress(dress);
    const hair = hairOffset(hairOf(this.feature), sex);
    const weapon = weaponOffset(weaponOf(this.feature));
    return {
      body: bodyOffset(dress) + frame,
      hair: hair < 0 ? -1 : hair + frame,
      weapon: weapon < 0 ? -1 : weapon + frame,
      weaponInFront: weaponInFront(sex, frame),
    };
  }

  private begin(m: ActorMove, now: number): void {
    this.x = m.x;
    this.y = m.y;
    this.dir = m.dir;
    this.action = m.action;
    this.n = 0;
    this.actionStart = now;
  }

  private endAction(now: number): void {
    this.lastFrame = this.frame(now);
    this.action = 'stand';
    this.n = 0;
    this.idleSince = now;
  }
}
```

- [ ] **Step 4: Run the test to see it pass**

Run: `npx vitest run packages/client/src/actor`
Expected: PASS, 4 files (frames, shift, weaponOrder, humanActor), 15 tests.

- [ ] **Step 5: Commit**

```bash
git add packages/client/src/actor/humanActor.ts packages/client/src/actor/humanActor.test.ts
git commit -m "client: human actor action queue, frames, shift and layers"
```

---

### Task 18: Client — own move planner (`ProcessActionMessages` port)

**Files:**
- Create: `packages/client/src/game/ownController.ts`
- Test: `packages/client/src/game/ownController.test.ts`

- [ ] **Step 1: Write the failing test**

`packages/client/src/game/ownController.test.ts`:

```ts
import { describe, expect, it } from 'vitest';
import type { WalkGrid } from '@mir2/shared/game/movement';
import { planMove, type PlanInput } from './ownController';

function grid(blocked: string[] = []): WalkGrid {
  const set = new Set(blocked);
  return { width: 100, height: 100, isWalkable: (x, y) => x >= 0 && y >= 0 && x < 100 && y < 100 && !set.has(`${x},${y}`) };
}
const nobody = (): boolean => false;
const base: PlanInput = { x: 10, y: 10, dir: 4, targetX: 15, targetY: 10, mode: 'walk', canStartRun: false, runReadyCount: 0 };

describe('planMove (ClMain.pas:1852-2013)', () => {
  it('does nothing on the own cell', () => {
    expect(planMove({ ...base, targetX: 10 }, grid(), nobody)).toEqual({ move: null, runReadyCount: 0 });
  });

  it('walks one cell toward the target', () => {
    expect(planMove(base, grid(), nobody).move).toEqual({ action: 'walk', x: 11, y: 10, dir: 2 });
  });

  it('side-steps a map block: PrivDir first, then NextDir', () => {
    expect(planMove(base, grid(['11,10']), nobody).move).toEqual({ action: 'walk', x: 11, y: 9, dir: 1 });
    expect(planMove(base, grid(['11,10', '11,9']), nobody).move).toEqual({ action: 'walk', x: 11, y: 11, dir: 3 });
  });

  it('turns when all three cells are blocked, or does nothing if it already faces there', () => {
    const g = grid(['11,10', '11,9', '11,11']);
    expect(planMove(base, g, nobody).move).toEqual({ action: 'turn', x: 10, y: 10, dir: 2 });
    expect(planMove({ ...base, dir: 2 }, g, nobody).move).toBeNull();
  });

  it('does not side-step around a person (CrashMan)', () => {
    const someone = (x: number, y: number): boolean => x === 11 && y === 10;
    expect(planMove(base, grid(), someone).move).toEqual({ action: 'turn', x: 10, y: 10, dir: 2 });
  });

  it('run: the first step is a walk until the run-up count is 1', () => {
    expect(planMove({ ...base, mode: 'run' }, grid(), nobody)).toEqual({ move: { action: 'walk', x: 11, y: 10, dir: 2 }, runReadyCount: 1 });
    expect(planMove({ ...base, mode: 'run', runReadyCount: 1 }, grid(), nobody)).toEqual({ move: { action: 'run', x: 12, y: 10, dir: 2 }, runReadyCount: 1 });
    expect(planMove({ ...base, mode: 'run', canStartRun: true }, grid(), nobody).move).toEqual({ action: 'run', x: 12, y: 10, dir: 2 });
  });

  it('run falls back to a walk when the path is blocked or the target is 1 cell away', () => {
    expect(planMove({ ...base, mode: 'run', runReadyCount: 1 }, grid(['11,10']), nobody).move).toEqual({ action: 'walk', x: 11, y: 9, dir: 1 });
    expect(planMove({ ...base, mode: 'run', runReadyCount: 1, targetX: 11 }, grid(), nobody).move).toEqual({ action: 'walk', x: 11, y: 10, dir: 2 });
  });
});
```

- [ ] **Step 2: Run the test to see it fail**

Run: `npx vitest run packages/client/src/game/ownController.test.ts`
Expected: FAIL, `Failed to resolve import "./ownController"`.

- [ ] **Step 3: Write `packages/client/src/game/ownController.ts`**

```ts
// The client's move decision for its own character: TfrmMain.ProcessActionMessages (ClMain.pas:1852-2013),
// walk and run part. Not in M1: doors (CheckDoorAction), horse run, spells. The caller checks the locks
// (CanNextAction, ServerAcceptNextAction, IsUnLockAction) and clears the target after every step (ClMain.pas:1990).
import { getDistance, getNextDirection, nextDir, nextPos, prevDir } from '@mir2/shared/game/direction';
import { canRunTo, canWalkTo, type Occupied, type WalkGrid } from '@mir2/shared/game/movement';

export type MoveMode = 'walk' | 'run';

export interface PlannedMove {
  action: 'walk' | 'run' | 'turn';
  x: number;
  y: number;
  dir: number;
}

export interface PlanInput {
  x: number;
  y: number;
  dir: number;
  targetX: number;
  targetY: number;
  mode: MoveMode;
  /** g_boCanStartRun (SM_SERVERCONFIG; False by default, MShare.pas:423). */
  canStartRun: boolean;
  /** g_nRunReadyCount: run-up steps taken since the mouse went down. */
  runReadyCount: number;
}

export interface PlanResult {
  move: PlannedMove | null;
  runReadyCount: number;
}

export function planMove(i: PlanInput, grid: WalkGrid, occupied: Occupied): PlanResult {
  if (i.targetX === i.x && i.targetY === i.y) return { move: null, runReadyCount: i.runReadyCount };
  const ndir = getNextDirection(i.x, i.y, i.targetX, i.targetY);
  let ready = i.runReadyCount;
  if (i.mode === 'run') {
    if (i.canStartRun || ready >= 1) {
      // ClMain.pas:1945-1972: run needs distance >= 2 and both cells free, else it walks.
      if (getDistance(i.x, i.y, i.targetX, i.targetY) >= 2 && canRunTo(grid, occupied, i.x, i.y, ndir)) {
        const land = nextPos(i.x, i.y, ndir, 2);
        return { move: { action: 'run', x: land.x, y: land.y, dir: ndir }, runReadyCount: ready };
      }
    } else {
      ready += 1; // ClMain.pas:1984-1987: run-up, the first step is a walk
    }
  }
  return { move: planWalk(i, ndir, grid, occupied), runReadyCount: ready };
}

/** ClMain.pas:1870-1925 (caWalk). */
function planWalk(i: PlanInput, ndir: number, grid: WalkGrid, occupied: Occupied): PlannedMove | null {
  const n = nextPos(i.x, i.y, ndir);
  if (canWalkTo(grid, occupied, n.x, n.y)) return { action: 'walk', x: n.x, y: n.y, dir: ndir };
  // Blocked by the map, not by a person: try PrivDir, then NextDir (map test only, Map.CanMove).
  if (!occupied(n.x, n.y)) {
    for (const adir of [prevDir(ndir), nextDir(ndir)]) {
      const s = nextPos(i.x, i.y, adir);
      if (grid.isWalkable(s.x, s.y)) return { action: 'walk', x: s.x, y: s.y, dir: adir };
    }
  }
  // Cannot move: face the target (CM_TURN) if needed.
  return ndir !== i.dir ? { action: 'turn', x: i.x, y: i.y, dir: ndir } : null;
}
```

- [ ] **Step 4: Run the test to see it pass**

Run: `npx vitest run packages/client/src/game/ownController.test.ts`
Expected: PASS, 1 file, 7 tests.

- [ ] **Step 5: Commit**

```bash
git add packages/client/src/game/ownController.ts packages/client/src/game/ownController.test.ts
git commit -m "client: own move planner ported from ProcessActionMessages"
```

---
### Task 19: Client — connection, DOM overlay and game app

These files are browser glue; the e2e test (Task 24) covers them. Each step ends with a type check.

**Files:**
- Create: `packages/client/src/net/connection.ts`, `packages/client/src/ui/overlay.ts`, `packages/client/src/game/gameApp.ts`

- [ ] **Step 1: Write `packages/client/src/net/connection.ts`**

```ts
// Browser WebSocket to the game server. One binary message = one batch (spec section 5).
import { decodeBatch, encodeBatch, type GameMessage } from '@mir2/shared/protocol/codec';

/** Same host as the page; Vite proxies /ws to the game server in dev (vite.config.ts). */
export function defaultServerUrl(): string {
  return `${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws`;
}

export class Connection {
  onMessage: (m: GameMessage) => void = () => {};
  onClose: () => void = () => {};

  private constructor(private readonly ws: WebSocket) {
    ws.binaryType = 'arraybuffer';
    ws.addEventListener('message', (e) => {
      if (!(e.data instanceof ArrayBuffer)) return;
      for (const m of decodeBatch(new Uint8Array(e.data))) this.onMessage(m);
    });
    ws.addEventListener('close', () => this.onClose());
  }

  static open(url = defaultServerUrl()): Promise<Connection> {
    return new Promise((resolve, reject) => {
      const ws = new WebSocket(url);
      ws.addEventListener('open', () => resolve(new Connection(ws)), { once: true });
      ws.addEventListener('error', () => reject(new Error(`cannot connect to ${url}`)), { once: true });
    });
  }

  send(...msgs: GameMessage[]): void {
    if (this.ws.readyState === WebSocket.OPEN) this.ws.send(encodeBatch(msgs));
  }

  close(): void {
    this.ws.close();
  }
}
```

- [ ] **Step 2: Write `packages/client/src/ui/overlay.ts`**

```ts
// DOM controls over the 800x600 canvas. M1 uses positioned <input>/<select>/<button> elements
// (spec section 7 allows HTML input for text entry; real inputs also keep Chinese input methods working).
// Coordinates are game pixels; the layer is scaled by the same whole number as the canvas.
export class Overlay {
  readonly root: HTMLDivElement;

  constructor(host: HTMLElement, scale: number) {
    this.root = document.createElement('div');
    this.root.className = 'mir-ui';
    Object.assign(this.root.style, {
      position: 'absolute', left: '0', top: '0', width: '800px', height: '600px',
      transform: `scale(${scale})`, transformOrigin: '0 0', pointerEvents: 'none',
    });
    host.appendChild(this.root);
  }

  clear(): void {
    this.root.replaceChildren();
  }

  input(id: string, x: number, y: number, w: number, opts: { password?: boolean; maxLength?: number } = {}): HTMLInputElement {
    const el = document.createElement('input');
    el.type = opts.password ? 'password' : 'text';
    if (opts.maxLength) el.maxLength = opts.maxLength;
    el.autocomplete = 'off';
    return this.place(el, id, x, y, w);
  }

  button(id: string, x: number, y: number, w: number, label: string, onClick: () => void): HTMLButtonElement {
    const el = document.createElement('button');
    el.type = 'button';
    el.textContent = label;
    el.addEventListener('click', onClick);
    return this.place(el, id, x, y, w);
  }

  select(id: string, x: number, y: number, w: number, options: readonly (readonly [string, string])[]): HTMLSelectElement {
    const el = document.createElement('select');
    for (const [value, label] of options) {
      const o = document.createElement('option');
      o.value = value;
      o.textContent = label;
      el.appendChild(o);
    }
    return this.place(el, id, x, y, w);
  }

  label(id: string, x: number, y: number, w: number, text = ''): HTMLDivElement {
    const el = document.createElement('div');
    el.className = 'mir-label';
    el.textContent = text;
    this.place(el, id, x, y, w);
    el.style.pointerEvents = 'none';
    return el;
  }

  /** A red line at the top, for example after a disconnect. */
  notice(text: string): void {
    let el = this.root.querySelector<HTMLDivElement>('#notice');
    if (!el) {
      el = this.label('notice', 10, 10, 780);
      el.style.color = '#f66';
    }
    el.textContent = text;
  }

  private place<T extends HTMLElement>(el: T, id: string, x: number, y: number, w: number): T {
    el.id = id;
    Object.assign(el.style, { position: 'absolute', left: `${x}px`, top: `${y}px`, width: `${w}px`, pointerEvents: 'auto' });
    this.root.appendChild(el);
    return el;
  }
}
```

- [ ] **Step 3: Write `packages/client/src/game/gameApp.ts`**

```ts
// The game route: one connection, one scene at a time (login -> select -> play).
// Messages that arrive while a scene loads wait in a backlog. window.__mir2 exposes state for e2e tests.
import type { Application } from 'pixi.js';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import type { LibraryLoader } from '../assets/libLoader';
import { Connection } from '../net/connection';
import type { Overlay } from '../ui/overlay';

export type SceneName = 'login' | 'select' | 'play';

export interface DebugActor {
  id: number;
  name: string;
  x: number;
  y: number;
  dir: number;
  action: string;
}

export interface Scene {
  readonly name: SceneName;
  enter(): Promise<void>;
  leave(): void;
  handle(m: GameMessage): void;
  debugActors?(): DebugActor[];
  debugSelf?(): DebugActor | null;
}

/** Read by e2e/m1.spec.ts. */
export interface Mir2Debug {
  scene(): string;
  actors(): DebugActor[];
  self(): DebugActor | null;
}

export class GameApp {
  private scene: Scene | null = null;
  private switching = false;
  private readonly backlog: GameMessage[] = [];
  private conn: Connection | null = null;

  constructor(readonly pixi: Application, readonly loader: LibraryLoader, readonly overlay: Overlay) {}

  async start(first: (app: GameApp) => Scene): Promise<void> {
    this.conn = await Connection.open();
    this.conn.onMessage = (m) => this.dispatch(m);
    this.conn.onClose = () => this.overlay.notice('Disconnected from the server. Reload the page to connect again.');
    const debug: Mir2Debug = {
      scene: () => this.scene?.name ?? 'none',
      actors: () => this.scene?.debugActors?.() ?? [],
      self: () => this.scene?.debugSelf?.() ?? null,
    };
    (window as unknown as { __mir2: Mir2Debug }).__mir2 = debug;
    await this.switchTo(first(this));
  }

  send(...msgs: GameMessage[]): void {
    this.conn?.send(...msgs);
  }

  async switchTo(next: Scene): Promise<void> {
    this.switching = true;
    this.scene?.leave();
    this.scene = next;
    await next.enter();
    this.switching = false;
    while (!this.switching && this.backlog.length > 0) this.scene!.handle(this.backlog.shift()!);
  }

  private dispatch(m: GameMessage): void {
    if (this.switching || !this.scene) {
      this.backlog.push(m);
      return;
    }
    this.scene.handle(m);
  }
}
```

- [ ] **Step 4: Type check**

Run: `npm run typecheck`
Expected: no output.

- [ ] **Step 5: Commit**

```bash
git add packages/client/src/net packages/client/src/ui packages/client/src/game/gameApp.ts
git commit -m "client: WebSocket connection, DOM overlay and scene switcher"
```

---

### Task 20: Client — map renderer and actor sprites

**Files:**
- Create: `packages/client/src/map/mapRenderer.ts`, `packages/client/src/actor/actorSprite.ts`

- [ ] **Step 1: Write `packages/client/src/map/mapRenderer.ts`**

```ts
// Draws the map around the player with the Delphi layer rules (cellLayers.ts), in world pixels:
// bg (Tiles) < mid (SmTiles) < flat (48x32 front objects, pass 1) < objects (pass 2: tall and blended
// front objects plus actors, sorted by row). Cells are added and removed as the player moves.
import { Container, Sprite } from 'pixi.js';
import type { MapCell, MirMap } from '@mir2/shared/map/mapFile';
import type { FrameTexture, LibraryLoader } from '../assets/libLoader';
import { viewWindow } from '../game/camera';
import {
  ANI_COUNT_MAX, ANI_TICK_MS, backgroundRef, flatPlacement, frontRef, middlePlacement, middleRef, tallPlacement,
  UNIT_X, UNIT_Y, type FramePlacement,
} from './cellLayers';

interface FrontSlot {
  x: number;
  y: number;
  cell: MapCell;
  flat: Sprite;
  tall: Sprite;
  shown: number;
}

interface CellSprites {
  sprites: Sprite[];
  front: FrontSlot | null;
}

/** PlayScn.pas:1195-1320 pass 2, row by row: front objects of row y (left to right), then the actors of row y. */
export function objectZ(row: number, x: number): number {
  return row * 2 + x / 4096;
}

export function actorZ(row: number): number {
  return row * 2 + 1;
}

function apply(sprite: Sprite, ft: FrameTexture | null, p: FramePlacement | null): void {
  if (!ft || !p) {
    sprite.visible = false;
    return;
  }
  sprite.texture = ft.texture;
  sprite.x = p.x;
  sprite.y = p.y;
  sprite.blendMode = p.additive ? 'add' : 'normal';
  sprite.visible = true;
}

export class MapRenderer {
  readonly world = new Container();
  /** Sorted by zIndex: front objects (objectZ) and actors (actorZ). */
  readonly objects = new Container();
  private readonly bg = new Container();
  private readonly mid = new Container();
  private readonly flat = new Container();
  private readonly cells = new Map<number, CellSprites>();
  private readonly animated = new Set<FrontSlot>();
  private readonly missing = new Set<string>();
  private centerKey = -1;
  private aniCount = 0;
  private aniElapsed = 0;

  constructor(private readonly loader: LibraryLoader, readonly map: MirMap) {
    this.objects.sortableChildren = true;
    this.world.addChild(this.bg, this.mid, this.flat, this.objects);
  }

  /** Keeps the cells of viewWindow(rx, ry) drawn. */
  setCenter(rx: number, ry: number): void {
    const key = rx * 65536 + ry;
    if (key === this.centerKey) return;
    this.centerKey = key;
    const w = viewWindow(rx, ry);
    for (const [k, cs] of this.cells) {
      const x = Math.floor(k / 65536);
      const y = k % 65536;
      if (x < w.x0 || x > w.x1 || y < w.y0 || y > w.y1) this.removeCell(k, cs);
    }
    for (let x = Math.max(0, w.x0); x <= Math.min(this.map.width - 1, w.x1); x++) {
      for (let y = Math.max(0, w.y0); y <= Math.min(this.map.height - 1, w.y1); y++) {
        const k = x * 65536 + y;
        if (!this.cells.has(k)) this.cells.set(k, this.createCell(x, y));
      }
    }
  }

  /** Animated front objects: aniCount + 1 every 50 ms (PlayScn.pas:963-968). */
  tick(deltaMs: number): void {
    this.aniElapsed += deltaMs;
    let changed = false;
    while (this.aniElapsed >= ANI_TICK_MS) {
      this.aniElapsed -= ANI_TICK_MS;
      this.aniCount = this.aniCount >= ANI_COUNT_MAX ? 0 : this.aniCount + 1;
      changed = true;
    }
    if (changed) for (const s of this.animated) void this.updateFront(s);
  }

  private createCell(x: number, y: number): CellSprites {
    const c = this.map.cell(x, y);
    const sprites: Sprite[] = [];
    const bg = backgroundRef(x, y, c);
    if (bg) sprites.push(this.place(this.bg, bg.lib, bg.index, x * UNIT_X, y * UNIT_Y));
    const mid = middleRef(c);
    if (mid) {
      const p = middlePlacement(x, y);
      sprites.push(this.place(this.mid, mid.lib, mid.index, p.x, p.y));
    }
    let front: FrontSlot | null = null;
    if ((c.frImg & 0x7fff) > 0) {
      front = { x, y, cell: c, flat: new Sprite(), tall: new Sprite(), shown: -1 };
      front.flat.visible = false;
      front.tall.visible = false;
      front.tall.zIndex = objectZ(y, x);
      this.flat.addChild(front.flat);
      this.objects.addChild(front.tall);
      if ((c.aniFrame & 0x7f) > 0) this.animated.add(front);
      void this.updateFront(front);
    }
    return { sprites, front };
  }

  private removeCell(key: number, cs: CellSprites): void {
    for (const s of cs.sprites) s.destroy();
    if (cs.front) {
      this.animated.delete(cs.front);
      cs.front.flat.destroy();
      cs.front.tall.destroy();
    }
    this.cells.delete(key);
  }

  private place(layer: Container, lib: string, index: number, x: number, y: number): Sprite {
    const s = new Sprite();
    s.x = x;
    s.y = y;
    s.visible = false;
    layer.addChild(s);
    void this.frame(lib, index).then((ft) => {
      if (ft && !s.destroyed) {
        s.texture = ft.texture;
        s.visible = true;
      }
    });
    return s;
  }

  private async updateFront(slot: FrontSlot): Promise<void> {
    const ref = frontRef(slot.cell, this.aniCount);
    if (!ref || ref.index === slot.shown) return;
    slot.shown = ref.index;
    const ft = await this.frame(ref.lib, ref.index);
    if (slot.shown !== ref.index || slot.flat.destroyed) return;
    apply(slot.flat, ft, ft && flatPlacement(slot.x, slot.y, ft));
    apply(slot.tall, ft, ft && tallPlacement(slot.x, slot.y, ft, ref.blend));
  }

  /** A library that is not converted is drawn empty (one warning); errors inside a converted library still throw. */
  private async frame(lib: string, index: number): Promise<FrameTexture | null> {
    if (this.missing.has(lib)) return null;
    try {
      await this.loader.manifest(lib);
    } catch (e) {
      this.missing.add(lib);
      console.warn(`map: library ${lib} is not converted; its frames are skipped`, e);
      return null;
    }
    return this.loader.frame(lib, index);
  }
}
```

- [ ] **Step 2: Write `packages/client/src/actor/actorSprite.ts`**

```ts
// Pixi sprites for one human: weapon (if behind), body, hair, weapon (if in front), and the name.
// THumActor.DrawChr (Actor.pas:3769-3964, layer order 3835-3848): each layer at cell origin + shift +
// its own library offsets (Actor.pas:3841-3842). Name: centre x = cell x + shift + 24 (m_nSayX),
// top y = cell y + shift - 17 (m_nSayY + 30), PlayScn.pas:1301-1305 and DrawScrn.pas:330-345.
import { Container, Sprite, Text } from 'pixi.js';
import type { FrameTexture, LibraryLoader } from '../assets/libLoader';
import { UNIT_X, UNIT_Y } from '../map/cellLayers';
import { actorZ } from '../map/mapRenderer';
import { BODY_LIB, HAIR_LIB, WEAPON_LIB, type HumanActor } from './humanActor';

interface Layer {
  sprite: Sprite;
  frame: FrameTexture | null;
}

function setLayer(l: Layer, f: FrameTexture | null): void {
  l.frame = f;
  l.sprite.visible = f !== null;
  if (f) l.sprite.texture = f.texture;
}

export class ActorSprite {
  /** Goes into MapRenderer.objects (sorted by row). */
  readonly root = new Container();
  /** Goes into a names layer above all actors. */
  readonly label = new Text({
    text: '',
    style: { fontFamily: 'monospace', fontSize: 12, fill: 0xffffff, stroke: { color: 0x000000, width: 3 } },
  });
  private readonly weaponBack: Layer = { sprite: new Sprite(), frame: null };
  private readonly body: Layer = { sprite: new Sprite(), frame: null };
  private readonly hair: Layer = { sprite: new Sprite(), frame: null };
  private readonly weaponFront: Layer = { sprite: new Sprite(), frame: null };
  private key = '';
  private seq = 0;

  constructor(private readonly loader: LibraryLoader) {
    this.label.anchor.set(0.5, 0);
    for (const l of [this.weaponBack, this.body, this.hair, this.weaponFront]) {
      l.sprite.visible = false;
      this.root.addChild(l.sprite);
    }
  }

  update(actor: HumanActor, now: number): void {
    const v = actor.view(now);
    const baseX = v.rx * UNIT_X + v.shiftX;
    const baseY = v.ry * UNIT_Y + v.shiftY;
    this.root.zIndex = actorZ(v.ry);
    if (this.label.text !== actor.name) this.label.text = actor.name;
    this.label.x = baseX + 24;
    this.label.y = baseY - 17;
    const l = actor.layers(v.frame);
    const key = `${l.body}|${l.hair}|${l.weapon}|${l.weaponInFront}`;
    if (key !== this.key) {
      this.key = key;
      void this.load(l.body, l.hair, l.weapon, l.weaponInFront);
    }
    for (const layer of [this.weaponBack, this.body, this.hair, this.weaponFront]) {
      if (!layer.frame) continue;
      layer.sprite.x = baseX + layer.frame.offX;
      layer.sprite.y = baseY + layer.frame.offY;
    }
  }

  destroy(): void {
    this.root.destroy({ children: true });
    this.label.destroy();
  }

  private async load(body: number, hair: number, weapon: number, inFront: boolean): Promise<void> {
    const mine = ++this.seq;
    const [b, h, w] = await Promise.all([
      this.loader.frame(BODY_LIB, body),
      hair >= 0 ? this.loader.frame(HAIR_LIB, hair) : Promise.resolve(null),
      weapon >= 0 ? this.loader.frame(WEAPON_LIB, weapon) : Promise.resolve(null),
    ]);
    if (mine !== this.seq || this.root.destroyed) return;
    setLayer(this.body, b);
    setLayer(this.hair, h);
    setLayer(this.weaponFront, inFront ? w : null);
    setLayer(this.weaponBack, inFront ? null : w);
  }
}
```

- [ ] **Step 3: Type check**

Run: `npm run typecheck`
Expected: no output.

- [ ] **Step 4: Commit**

```bash
git add packages/client/src/map/mapRenderer.ts packages/client/src/actor/actorSprite.ts
git commit -m "client: incremental map renderer and layered actor sprites"
```

---

### Task 21: Client — play scene

**Files:**
- Create: `packages/client/src/scenes/playScene.ts`

- [ ] **Step 1: Write `packages/client/src/scenes/playScene.ts`**

```ts
// Game screen: map and actors with the Delphi camera, the bottom bar, mouse movement with prediction.
// Ports: PlayScn.pas (draw order, camera), ClMain.pas (mouse input, ProcessActionMessages gating,
// ActionLock, ActionFailed), Actor.pas (through HumanActor).
import { Container, Graphics, Sprite, type Ticker } from 'pixi.js';
import { getNextDirection } from '@mir2/shared/game/direction';
import { walkGridFromMap, type WalkGrid } from '@mir2/shared/game/movement';
import { parseMap } from '@mir2/shared/map/mapFile';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import {
  CM_RUN, CM_TURN, CM_WALK, SM_ACTION_FAIL, SM_ACTION_GOOD, SM_DISAPPEAR, SM_RUN, SM_TURN, SM_USERNAME, SM_WALK,
} from '@mir2/shared/protocol/idents';
import { actionMessage, decodeCharDesc, decodeLogon, decodeString, decodeTurn } from '@mir2/shared/protocol/messages';
import { loByte } from '@mir2/shared/util/delphi';
import { ActorSprite } from '../actor/actorSprite';
import { HumanActor, MOVE_TICK_MS, type ActorMove } from '../actor/humanActor';
import { MAP_VIEW_HEIGHT, MAP_VIEW_WIDTH, mouseToCell, worldOffset } from '../game/camera';
import type { DebugActor, GameApp, Scene } from '../game/gameApp';
import { planMove, type MoveMode, type PlannedMove } from '../game/ownController';
import { MapRenderer } from '../map/mapRenderer';

/** FState.pas:13 BOTTOMBOARD800, drawn at (0, 600 - height) (FState.pas:1276-1284). */
const BOTTOM_BAR = 1;
/**
 * The white chat area of the Shanda Prguse[1] (measured in the converted frame: x 208..594, y 469..592 on screen;
 * Delphi chat lines start at x 208, FState.pas:2002-2003). A dark see-through box covers it (docs/notes/m0-ui-check.md).
 */
const CHAT_BOX = { x: 208, y: 469, w: 387, h: 124 };
const CHAT_BOX_ALPHA = 0.8;
/** 600 - 251: a click below this line belongs to the bottom bar (g_DWinMan.MouseDown, ClMain.pas:2760). */
const UI_TOP = 349;
/** ClMain.pas:3962-3973 ServerAcceptNextAction: ActionLock clears itself after 10 s. */
const ACTION_LOCK_TIMEOUT_MS = 10000;
/** ClMain.pas:4013-4020 IsUnLockAction: no move for 1 s after a FAIL. */
const FAIL_LOCK_MS = 1000;
/** ClMain.pas:2685-2687: a held button repeats the mouse-down action after 300 ms. */
const HOLD_REPEAT_MS = 300;
const MAX_CATCH_UP_MS = 1000;

interface ActorEntry {
  actor: HumanActor;
  sprite: ActorSprite;
}

function toDebug(a: HumanActor): DebugActor {
  return { id: a.id, name: a.name, x: a.x, y: a.y, dir: a.dir, action: a.action };
}

export class PlayScene implements Scene {
  readonly name = 'play';
  private readonly root = new Container();
  private readonly view = new Container();
  private readonly names = new Container();
  private readonly actors = new Map<number, ActorEntry>();
  private renderer!: MapRenderer;
  private grid!: WalkGrid;
  private self: ActorEntry | null = null;
  private moveElapsed = 0;
  // ClMain.pas globals: g_nTargetX/Y, g_ChrAction, g_nRunReadyCount, ActionLock, ActionFailLock.
  private target: { x: number; y: number } | null = null;
  private mode: MoveMode = 'walk';
  private runReadyCount = 0;
  private actionLockAt = -1;
  private failLockUntil = 0;
  private buttons = 0;
  private ctrl = false;
  private mouse = { x: 0, y: 0 };
  private mouseDownAt = 0;
  private readonly cleanups: (() => void)[] = [];
  private readonly onTick = (t: Ticker): void => this.frame(t.deltaMS);

  constructor(private readonly app: GameApp, private readonly mapName: string, private readonly logon: GameMessage) {}

  async enter(): Promise<void> {
    const res = await fetch(`/assets/maps/${encodeURIComponent(this.mapName)}.map`);
    if (!res.ok) throw new Error(`map ${this.mapName}: HTTP ${res.status}`);
    const map = parseMap(new Uint8Array(await res.arrayBuffer()));
    this.grid = walkGridFromMap(map);
    this.renderer = new MapRenderer(this.app.loader, map);
    this.renderer.world.addChild(this.names);
    const body = decodeLogon(this.logon.body);
    const now = performance.now();
    this.self = this.addActor(new HumanActor(this.logon.recog, this.logon.param, this.logon.tag, loByte(this.logon.series), body.feature, now, true));

    const mask = new Graphics().rect(0, 0, MAP_VIEW_WIDTH, MAP_VIEW_HEIGHT).fill(0xffffff);
    this.view.addChild(this.renderer.world);
    this.view.mask = mask;
    this.root.addChild(this.view, mask);
    const bar = await this.app.loader.frame('prguse', BOTTOM_BAR);
    if (bar) {
      const s = new Sprite(bar.texture);
      s.y = 600 - bar.height;
      this.root.addChild(s);
    }
    this.root.addChild(new Graphics().rect(CHAT_BOX.x, CHAT_BOX.y, CHAT_BOX.w, CHAT_BOX.h).fill({ color: 0x000000, alpha: CHAT_BOX_ALPHA }));
    this.app.pixi.stage.addChild(this.root);
    this.bindInput();
    this.app.pixi.ticker.add(this.onTick);
    this.frame(0);
  }

  leave(): void {
    this.app.pixi.ticker.remove(this.onTick);
    for (const c of this.cleanups) c();
    this.actors.clear();
    this.root.destroy({ children: true });
    this.app.overlay.clear();
  }

  handle(m: GameMessage): void {
    const now = performance.now();
    switch (m.ident) {
      case SM_TURN:
      case SM_WALK:
      case SM_RUN: {
        if (m.recog === this.self?.actor.id) return; // ClMain.pas:4588-4612: own moves are not echoed
        const dir = loByte(m.series);
        let feature: number;
        let name: string | null = null;
        if (m.ident === SM_TURN) {
          const t = decodeTurn(m.body);
          feature = t.feature;
          if (t.name !== '') name = t.name;
        } else {
          feature = decodeCharDesc(m.body).feature;
        }
        // PlayScn.pas:2434-2443: a message for an unknown id creates the actor (appear).
        const e = this.actors.get(m.recog) ?? this.addActor(new HumanActor(m.recog, m.param, m.tag, dir, feature, now));
        e.actor.feature = feature;
        if (name !== null) e.actor.name = name;
        const action: ActorMove['action'] = m.ident === SM_TURN ? 'turn' : m.ident === SM_WALK ? 'walk' : 'run';
        e.actor.enqueue({ action, x: m.param, y: m.tag, dir });
        return;
      }
      case SM_DISAPPEAR:
        this.removeActor(m.recog); // ClMain.pas:4962-4968, PlayScn.pas:2341-2358
        return;
      case SM_USERNAME: {
        const e = this.actors.get(m.recog);
        if (e) e.actor.name = decodeString(m.body);
        return;
      }
      case SM_ACTION_GOOD:
        this.actionLockAt = -1; // '+GOOD': ActionLock off (ClMain.pas:4214-4217)
        return;
      case SM_ACTION_FAIL:
        this.actionFailed(now);
        return;
      default:
        return;
    }
  }

  debugActors(): DebugActor[] {
    return [...this.actors.values()].filter((e) => e !== this.self).map((e) => toDebug(e.actor));
  }

  debugSelf(): DebugActor | null {
    return this.self ? toDebug(this.self.actor) : null;
  }

  private frame(deltaMs: number): void {
    const me = this.self;
    if (!me) return;
    const now = performance.now();
    this.moveElapsed = Math.min(this.moveElapsed + deltaMs, MAX_CATCH_UP_MS);
    while (this.moveElapsed >= MOVE_TICK_MS) {
      this.moveElapsed -= MOVE_TICK_MS;
      this.moveTick(now);
    }
    for (const e of this.actors.values()) e.actor.update(now);
    this.processAction(now);
    const v = me.actor.view(now);
    const off = worldOffset(v);
    this.renderer.world.position.set(off.x, off.y);
    this.renderer.setCenter(v.rx, v.ry);
    this.renderer.tick(deltaMs);
    for (const e of this.actors.values()) e.sprite.update(e.actor, now);
  }

  private moveTick(now: number): void {
    if (this.buttons !== 0 && now - this.mouseDownAt > HOLD_REPEAT_MS) this.mouseAction(now);
    for (const e of this.actors.values()) e.actor.moveTick(now);
  }

  /** ClMain.pas:1852-2013 ProcessActionMessages: the target is used once and then cleared (line 1990). */
  private processAction(now: number): void {
    const target = this.target;
    this.target = null;
    const me = this.self?.actor;
    if (!target || !me || !this.canAct(now) || now < this.failLockUntil) return;
    const r = planMove(
      { x: me.x, y: me.y, dir: me.dir, targetX: target.x, targetY: target.y, mode: this.mode, canStartRun: false, runReadyCount: this.runReadyCount },
      this.grid,
      (x, y) => this.occupied(x, y),
    );
    this.runReadyCount = r.runReadyCount;
    if (r.move) this.startOwnMove(r.move, now);
  }

  /** CanNextAction (idle) and ServerAcceptNextAction (no ActionLock, or older than 10 s). */
  private canAct(now: number): boolean {
    return !!this.self && this.self.actor.isIdle() && (this.actionLockAt < 0 || now - this.actionLockAt >= ACTION_LOCK_TIMEOUT_MS);
  }

  /** Prediction: the own actor moves at once; the server answers SM_ACTION_GOOD or SM_ACTION_FAIL. */
  private startOwnMove(mv: PlannedMove, now: number): void {
    this.self!.actor.startOwn(mv, now);
    const ident = mv.action === 'walk' ? CM_WALK : mv.action === 'run' ? CM_RUN : CM_TURN;
    this.app.send(actionMessage(ident, mv.x, mv.y, mv.dir));
    this.actionLockAt = now;
  }

  /** ClMain.pas:4005-4011 ActionFailed + Actor.pas:2788-2796 MoveFail (snap back). */
  private actionFailed(now: number): void {
    this.target = null;
    this.failLockUntil = now + FAIL_LOCK_MS;
    this.actionLockAt = -1;
    this.self?.actor.moveFail(now);
  }

  /** PlayScn.pas:2066-2080 CrashMan: another visible actor stands on the cell. */
  private occupied(x: number, y: number): boolean {
    for (const e of this.actors.values()) if (e !== this.self && e.actor.x === x && e.actor.y === y) return true;
    return false;
  }

  /** ClMain.pas:2760-2915 _DXDrawMouseDown, move part. */
  private mouseAction(now: number): void {
    const me = this.self?.actor;
    if (!me || this.mouse.y >= UI_TOP) return;
    const cell = mouseToCell(me.view(now), this.mouse.x, this.mouse.y);
    if ((this.buttons & 2) !== 0) {
      // Right button: turn toward a target within 2 cells, else run (ClMain.pas:2786-2793).
      if (Math.abs(me.x - cell.x) <= 2 && Math.abs(me.y - cell.y) <= 2) {
        if (this.canAct(now)) this.startOwnMove({ action: 'turn', x: me.x, y: me.y, dir: getNextDirection(me.x, me.y, cell.x, cell.y) }, now);
      } else {
        this.mode = 'run';
        this.target = cell;
      }
    } else if ((this.buttons & 1) !== 0) {
      // Left button: walk; Ctrl + left: run (ClMain.pas:2905-2913).
      this.mode = this.ctrl ? 'run' : 'walk';
      this.target = cell;
    }
  }

  private bindInput(): void {
    const canvas = this.app.pixi.canvas;
    const toGame = (e: PointerEvent): { x: number; y: number } => {
      const r = canvas.getBoundingClientRect();
      return { x: ((e.clientX - r.left) * 800) / r.width, y: ((e.clientY - r.top) * 600) / r.height };
    };
    const down = (e: PointerEvent): void => {
      e.preventDefault();
      this.mouse = toGame(e);
      this.buttons = e.buttons;
      this.ctrl = e.ctrlKey;
      if (this.mouse.y >= UI_TOP) return;
      const now = performance.now();
      this.mouseDownAt = now;
      this.runReadyCount = 0; // ClMain.pas:2689 DXDrawMouseDown: run-up starts again
      this.mouseAction(now);
    };
    const move = (e: PointerEvent): void => {
      this.mouse = toGame(e);
      this.buttons = e.buttons;
      this.ctrl = e.ctrlKey;
    };
    const up = (e: PointerEvent): void => {
      this.buttons = e.buttons;
    };
    const menu = (e: Event): void => e.preventDefault();
    canvas.addEventListener('pointerdown', down);
    window.addEventListener('pointermove', move);
    window.addEventListener('pointerup', up);
    canvas.addEventListener('contextmenu', menu);
    this.cleanups.push(() => {
      canvas.removeEventListener('pointerdown', down);
      window.removeEventListener('pointermove', move);
      window.removeEventListener('pointerup', up);
      canvas.removeEventListener('contextmenu', menu);
    });
  }

  private addActor(actor: HumanActor): ActorEntry {
    const sprite = new ActorSprite(this.app.loader);
    this.renderer.objects.addChild(sprite.root);
    this.names.addChild(sprite.label);
    const e = { actor, sprite };
    this.actors.set(actor.id, e);
    return e;
  }

  private removeActor(id: number): void {
    const e = this.actors.get(id);
    if (!e || e === this.self) return;
    e.sprite.destroy();
    this.actors.delete(id);
  }
}
```

- [ ] **Step 2: Type check**

Run: `npm run typecheck`
Expected: no output.

- [ ] **Step 3: Commit**

```bash
git add packages/client/src/scenes/playScene.ts
git commit -m "client: play scene with camera, bottom bar, mouse moves, prediction and snap-back"
```

---
### Task 22: Client — character select scene

**Files:**
- Create: `packages/client/src/scenes/selectScene.ts`

- [ ] **Step 1: Write `packages/client/src/scenes/selectScene.ts`**

```ts
// Character select: background Prguse[65] (IntroScn.pas:1471), two slots, create / delete / start.
// M1 uses DOM controls; the preview is a static stand frame (body + hair). Slot and figure positions are
// approximate (the Delphi select animation and dialog art come later).
import { Container, Sprite } from 'pixi.js';
import { bodyOffset, CREATE_HAIR_STYLES, hairOffset } from '@mir2/shared/game/feature';
import { isValidCharName } from '@mir2/shared/game/rules';
import { makeMessage, type GameMessage } from '@mir2/shared/protocol/codec';
import {
  CM_DELCHR, CM_NEWCHR, CM_QUERYCHR, CM_SELCHR, SM_DELCHR_FAIL, SM_DELCHR_SUCCESS, SM_LOGON, SM_NEWCHR_FAIL,
  SM_NEWCHR_SUCCESS, SM_NEWMAP, SM_QUERYCHR, SM_STARTFAIL,
} from '@mir2/shared/protocol/idents';
import { decodeCharList, decodeString, encodeNewChar, encodeString, type CharSummary } from '@mir2/shared/protocol/messages';
import { HA } from '../actor/frames';
import { actionFrame, BODY_LIB, HAIR_LIB } from '../actor/humanActor';
import type { GameApp, Scene } from '../game/gameApp';
import { PlayScene } from './playScene';

const SELECT_BG = 65;
const JOB_NAMES = ['Warrior', 'Wizard', 'Taoist'];
/** ClMain.pas:4336-4344: texts for SM_NEWCHR_FAIL codes. */
const NEWCHR_FAIL_TEXT: Record<number, string> = {
  0: 'The name is too short or has characters that are not allowed.',
  2: 'This name is already used.',
  3: 'You can make two characters only.',
  4: 'Server error. Try again.',
};
const SLOT_BUTTON = [{ x: 110, y: 470 }, { x: 530, y: 470 }];
const SLOT_FIGURE = [{ x: 170, y: 380 }, { x: 590, y: 380 }];
const PREVIEW_FRAME = actionFrame(HA.stand, 4, 0);

interface Form {
  name: HTMLInputElement;
  job: HTMLSelectElement;
  sex: HTMLSelectElement;
  hair: HTMLSelectElement;
}

export class SelectScene implements Scene {
  readonly name = 'select';
  private selected: number;
  private readonly layer = new Container();
  private readonly figures = new Container();
  private slots: HTMLButtonElement[] = [];
  private panel: HTMLElement[] = [];
  private form!: Form;
  private status!: HTMLDivElement;
  private pendingMap: string | null = null;
  private refreshSeq = 0;

  constructor(private readonly app: GameApp, private chars: CharSummary[]) {
    this.selected = Math.max(0, chars.findIndex((c) => c.selected));
  }

  async enter(): Promise<void> {
    const bg = await this.app.loader.frame('prguse', SELECT_BG);
    if (bg) this.layer.addChild(new Sprite(bg.texture));
    this.layer.addChild(this.figures);
    this.app.pixi.stage.addChild(this.layer);

    const o = this.app.overlay;
    this.slots = SLOT_BUTTON.map((p, i) => o.button(`chr-slot-${i}`, p.x, p.y, 160, '', () => {
      this.selected = i;
      void this.refresh();
    }));
    o.button('chr-start', 360, 500, 80, 'Start', () => this.start());
    o.button('chr-new', 360, 528, 80, 'New', () => this.showPanel(true));
    o.button('chr-delete', 360, 556, 80, 'Delete', () => this.remove());
    this.status = o.label('status', 200, 440, 400);
    this.form = {
      name: o.input('chr-name', 300, 200, 200, { maxLength: 14 }),
      job: o.select('chr-job', 300, 228, 200, JOB_NAMES.map((n, i) => [String(i), n] as const)),
      sex: o.select('chr-sex', 300, 256, 200, [['0', 'Male'], ['1', 'Female']]),
      hair: o.select('chr-hair', 300, 284, 200, CREATE_HAIR_STYLES.map((h) => [String(h), `Hair ${h}`] as const)),
    };
    this.panel = [
      o.label('chr-panel-title', 300, 180, 200, 'New character'),
      this.form.name, this.form.job, this.form.sex, this.form.hair,
      o.button('chr-create', 300, 312, 95, 'Create', () => this.create()),
      o.button('chr-cancel', 405, 312, 95, 'Cancel', () => this.showPanel(false)),
    ];
    this.showPanel(false);
    await this.refresh();
  }

  leave(): void {
    this.layer.destroy({ children: true });
    this.app.overlay.clear();
  }

  handle(m: GameMessage): void {
    switch (m.ident) {
      case SM_QUERYCHR:
        this.chars = decodeCharList(m.body);
        this.selected = Math.max(0, Math.min(this.selected, this.chars.length - 1));
        void this.refresh();
        return;
      case SM_NEWCHR_SUCCESS:
        this.showPanel(false);
        this.status.textContent = '';
        this.app.send(makeMessage(CM_QUERYCHR)); // ClMain.pas:4332-4334
        return;
      case SM_NEWCHR_FAIL:
        this.status.textContent = NEWCHR_FAIL_TEXT[m.recog] ?? `Cannot make the character (code ${m.recog}).`;
        return;
      case SM_DELCHR_SUCCESS:
        this.app.send(makeMessage(CM_QUERYCHR));
        return;
      case SM_DELCHR_FAIL:
        this.status.textContent = 'Cannot delete this character.';
        return;
      case SM_STARTFAIL:
        this.status.textContent = 'Cannot start the game.';
        return;
      case SM_NEWMAP:
        this.pendingMap = decodeString(m.body);
        return;
      case SM_LOGON:
        if (this.pendingMap !== null) void this.app.switchTo(new PlayScene(this.app, this.pendingMap, m));
        return;
      default:
        return;
    }
  }

  private async refresh(): Promise<void> {
    const seq = ++this.refreshSeq;
    this.slots.forEach((b, i) => {
      const c = this.chars[i];
      b.textContent = c ? `${c.name}  ${JOB_NAMES[c.job] ?? '?'}  Lv ${c.level}` : '(empty)';
      b.classList.toggle('selected', i === this.selected && c !== undefined);
    });
    const figures = await Promise.all(this.chars.slice(0, 2).map(async (c, i) => {
      const hair = hairOffset(c.hair, c.sex);
      const frames = await Promise.all([
        this.app.loader.frame(BODY_LIB, bodyOffset(c.sex) + PREVIEW_FRAME),
        hair >= 0 ? this.app.loader.frame(HAIR_LIB, hair + PREVIEW_FRAME) : Promise.resolve(null),
      ]);
      return frames.filter((f) => f !== null).map((f) => {
        const s = new Sprite(f.texture);
        s.x = SLOT_FIGURE[i].x + f.offX;
        s.y = SLOT_FIGURE[i].y + f.offY;
        return s;
      });
    }));
    if (seq !== this.refreshSeq || this.figures.destroyed) return;
    for (const child of this.figures.removeChildren()) child.destroy();
    for (const list of figures) for (const s of list) this.figures.addChild(s);
  }

  private showPanel(show: boolean): void {
    for (const el of this.panel) el.style.display = show ? '' : 'none';
    if (show) this.form.name.focus();
  }

  private create(): void {
    const name = this.form.name.value.trim();
    if (!isValidCharName(name)) {
      this.status.textContent = NEWCHR_FAIL_TEXT[0];
      return;
    }
    this.app.send(makeMessage(CM_NEWCHR, {}, encodeNewChar({
      name, hair: Number(this.form.hair.value), job: Number(this.form.job.value), sex: Number(this.form.sex.value),
    })));
    this.status.textContent = 'Please wait...';
  }

  private remove(): void {
    const c = this.chars[this.selected];
    if (!c || !window.confirm(`Delete ${c.name}? This cannot be undone.`)) return;
    this.app.send(makeMessage(CM_DELCHR, {}, encodeString(c.name)));
  }

  private start(): void {
    const c = this.chars[this.selected];
    if (!c) {
      this.status.textContent = 'Make a character first.';
      return;
    }
    this.app.send(makeMessage(CM_SELCHR, {}, encodeString(c.name)));
    this.status.textContent = 'Entering the game...';
  }
}
```

- [ ] **Step 2: Type check**

Run: `npm run typecheck`
Expected: no output.

- [ ] **Step 3: Commit**

```bash
git add packages/client/src/scenes/selectScene.ts
git commit -m "client: character select scene (create, delete, start)"
```

---

### Task 23: Client — login scene, game route and dev wiring

**Files:**
- Create: `packages/client/src/scenes/loginScene.ts`
- Modify (replace whole files): `packages/client/src/main.ts`, `packages/client/index.html`, `packages/client/vite.config.ts`

- [ ] **Step 1: Write `packages/client/src/scenes/loginScene.ts`**

```ts
// Login screen: background ChrSel[22] (IntroScn.pas:886), account and password in DOM inputs (M1).
// "New account" sends CM_ADDNEWUSER (ClMain.pas:3406-3413); "Log in" sends CM_IDPASSWORD (ClMain.pas:3395-3403).
// After SM_PASSOK_SELECTSERVER the client asks for the character list (no server list in mir2-web).
import { Sprite } from 'pixi.js';
import { isValidAccountName, isValidPassword } from '@mir2/shared/game/rules';
import { makeMessage, type GameMessage } from '@mir2/shared/protocol/codec';
import {
  CM_ADDNEWUSER, CM_IDPASSWORD, CM_QUERYCHR, SM_NEWID_FAIL, SM_NEWID_SUCCESS, SM_PASSOK_SELECTSERVER, SM_PASSWD_FAIL,
  SM_QUERYCHR,
} from '@mir2/shared/protocol/idents';
import { decodeCharList, encodeCredentials } from '@mir2/shared/protocol/messages';
import type { GameApp, Scene } from '../game/gameApp';
import { SelectScene } from './selectScene';

const LOGIN_BG = 22;
/** ClMain.pas:4245-4260: texts for SM_PASSWD_FAIL codes. */
const PASSWD_FAIL_TEXT: Record<number, string> = {
  0: 'This account does not exist.',
  [-1]: 'The password is wrong.',
  [-2]: 'Too many wrong passwords. Wait one minute and try again.',
  [-3]: 'This account was in the game. That session is closed now. Log in again.',
};

export class LoginScene implements Scene {
  readonly name = 'login';
  private bg: Sprite | null = null;
  private account!: HTMLInputElement;
  private password!: HTMLInputElement;
  private status!: HTMLDivElement;

  constructor(private readonly app: GameApp) {}

  async enter(): Promise<void> {
    const ft = await this.app.loader.frame('chrsel', LOGIN_BG);
    if (ft) {
      this.bg = new Sprite(ft.texture);
      this.app.pixi.stage.addChild(this.bg);
    }
    const o = this.app.overlay;
    o.label('login-title', 320, 248, 160, 'Account / Password');
    this.account = o.input('login-account', 320, 268, 160, { maxLength: 10 });
    this.password = o.input('login-password', 320, 296, 160, { password: true, maxLength: 10 });
    o.button('login-ok', 320, 330, 78, 'Log in', () => this.submit(CM_IDPASSWORD));
    o.button('login-new', 402, 330, 78, 'New account', () => this.submit(CM_ADDNEWUSER));
    this.status = o.label('status', 200, 366, 400);
    this.password.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') this.submit(CM_IDPASSWORD);
    });
    this.account.focus();
  }

  leave(): void {
    this.bg?.destroy();
    this.app.overlay.clear();
  }

  handle(m: GameMessage): void {
    switch (m.ident) {
      case SM_NEWID_SUCCESS:
        this.status.textContent = 'Account created. Press Log in.';
        return;
      case SM_NEWID_FAIL:
        this.status.textContent = m.recog === 0 ? 'This account name is already used.' : 'The account name or password is not valid.';
        return;
      case SM_PASSWD_FAIL:
        this.status.textContent = PASSWD_FAIL_TEXT[m.recog] ?? `Cannot log in (code ${m.recog}).`;
        return;
      case SM_PASSOK_SELECTSERVER:
        this.app.send(makeMessage(CM_QUERYCHR));
        return;
      case SM_QUERYCHR:
        void this.app.switchTo(new SelectScene(this.app, decodeCharList(m.body)));
        return;
      default:
        return;
    }
  }

  private submit(ident: number): void {
    const account = this.account.value.trim();
    const password = this.password.value;
    if (!isValidAccountName(account)) {
      this.status.textContent = 'Account: 1 to 10 letters or digits.';
      return;
    }
    if (!isValidPassword(password)) {
      this.status.textContent = 'Password: 1 to 10 characters, no spaces.';
      return;
    }
    this.app.send(makeMessage(ident, {}, encodeCredentials({ account, password })));
    this.status.textContent = 'Please wait...';
  }
}
```

- [ ] **Step 2: Replace `packages/client/src/main.ts`**

```ts
// Entry. Default route (/): the game (login -> select -> play). M0 test views: ?view=lib|map|actor.
// The game view is 800x600; the canvas is scaled by a whole number with pixelated CSS.
import { Application } from 'pixi.js';
import { LibraryLoader } from './assets/libLoader';
import { GameApp } from './game/gameApp';
import { LoginScene } from './scenes/loginScene';
import { Overlay } from './ui/overlay';
import { showActorView } from './viewer/actorView';
import { showLibBrowser } from './viewer/libBrowser';
import { showMapView } from './viewer/mapView';

export const SCREEN_WIDTH = 800;
export const SCREEN_HEIGHT = 600;

/** Playwright (M0 views) waits for this flag. */
function markReady(): void {
  (window as unknown as { __m0Ready: boolean }).__m0Ready = true;
}

async function main(): Promise<void> {
  const params = new URLSearchParams(location.search);
  const view = params.get('view');
  const bar = document.getElementById('bar')!;
  bar.innerHTML = '<a href="/">game</a> | <a href="?view=lib">library</a> | <a href="?view=map">map</a> | <a href="?view=actor">actor</a> &nbsp; <span id="controls"></span>';
  const controls = document.getElementById('controls')!;

  const app = new Application();
  await app.init({
    width: SCREEN_WIDTH,
    height: SCREEN_HEIGHT,
    background: view === 'lib' ? '#303030' : '#000000',
    antialias: false,
    resolution: 1,
    roundPixels: true,
  });
  const scale = Math.max(1, Math.floor(Math.min(window.innerWidth / SCREEN_WIDTH, (window.innerHeight - 40) / SCREEN_HEIGHT)));
  app.canvas.style.width = `${SCREEN_WIDTH * scale}px`;
  app.canvas.style.height = `${SCREEN_HEIGHT * scale}px`;
  const stage = document.getElementById('stage')!;
  stage.appendChild(app.canvas);

  const loader = new LibraryLoader();
  if (view === null) {
    await new GameApp(app, loader, new Overlay(stage, scale)).start((g) => new LoginScene(g));
  } else if (view === 'map') {
    const x = Number(params.get('x') ?? 289);
    const y = Number(params.get('y') ?? 618);
    controls.textContent = `map 0, centre (${x},${y}). Try ?view=map&x=327&y=272 for objects4.`;
    await showMapView(app, loader, { mapUrl: '/assets/maps/0.map', centerX: x, centerY: y });
  } else if (view === 'actor') {
    await showActorView(app, loader);
  } else {
    await showLibBrowser(app, loader, controls, params);
  }
  markReady();
}

main().catch((err: unknown) => {
  console.error(err);
  const pre = document.createElement('pre');
  pre.style.color = '#f66';
  pre.textContent = String(err);
  document.body.appendChild(pre);
});
```

- [ ] **Step 3: Replace `packages/client/index.html`**

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <link rel="icon" href="data:," />
    <title>Mir2 Web</title>
    <style>
      html, body { margin: 0; background: #111; color: #ddd; font: 12px monospace; }
      #bar { padding: 4px 8px; height: 24px; }
      #bar a { color: #9cf; }
      #stage { position: relative; display: inline-block; }
      #stage canvas { display: block; image-rendering: pixelated; }
      .mir-ui input, .mir-ui select, .mir-ui button { box-sizing: border-box; height: 22px; font: 12px monospace; }
      .mir-ui .mir-label { color: #fff; text-shadow: 1px 1px 0 #000; }
      .mir-ui button.selected { outline: 2px solid #fc6; }
    </style>
  </head>
  <body>
    <div id="bar"></div>
    <div id="stage"></div>
    <script type="module" src="/src/main.ts"></script>
  </body>
</html>
```

- [ ] **Step 4: Replace `packages/client/vite.config.ts`**

```ts
import { defineConfig } from 'vite';

// Dev server on 5273 (5173 is taken on this machine). /ws goes to the game server (npm run server, port 7000).
export default defineConfig({
  server: {
    port: 5273,
    strictPort: true,
    proxy: { '/ws': { target: 'ws://localhost:7000', ws: true } },
  },
});
```

- [ ] **Step 5: Type check and unit tests**

Run: `npm run typecheck && npm test`
Expected: `tsc` prints nothing; all tests PASS. (Do not run `vite build`: it would copy the converted art in `public/assets` into `dist/`.)

- [ ] **Step 6: Smoke run by hand (optional if Task 24 runs next)**

Run `npm run server` and `npm run dev` in two terminals, open `http://localhost:5273/`. Expected: the stone-gate login screen with two input boxes. Create an account, log in, create a character, press Start: the Bichon map appears with the character at the centre, the bottom bar at the bottom. Left click 2 cells to the right: the character walks one cell.

- [ ] **Step 7: Commit**

```bash
git add packages/client/src/scenes/loginScene.ts packages/client/src/main.ts packages/client/index.html packages/client/vite.config.ts
git commit -m "client: login scene, game route at /, overlay CSS and /ws dev proxy"
```

---

### Task 24: Playwright — two browsers see each other

**Files:**
- Create: `e2e/m1.spec.ts`
- Modify: `playwright.config.ts`

- [ ] **Step 1: Replace `playwright.config.ts`**

```ts
import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: 'e2e',
  timeout: 60_000,
  use: {
    channel: 'chrome',
    baseURL: 'http://localhost:5273',
    viewport: { width: 1700, height: 1300 },
  },
  webServer: [
    {
      // Game server with a fresh in-memory database for each run.
      command: 'npm run server',
      port: 7000,
      reuseExistingServer: true,
      timeout: 60_000,
      env: { MIR2_DB: ':memory:' },
    },
    {
      command: 'npm run dev',
      url: 'http://localhost:5273',
      reuseExistingServer: true,
      timeout: 60_000,
    },
  ],
});
```

- [ ] **Step 2: Write `e2e/m1.spec.ts`**

```ts
// M1 done-when: log in, create a character, walk and run on map 0, two browsers see each other.
// Screenshots go to /tmp/mir2-m1-shots (the art is not ours; never commit it).
import { mkdirSync, writeFileSync } from 'node:fs';
import { expect, test, type Page } from '@playwright/test';

const SHOTS = '/tmp/mir2-m1-shots';

interface DebugActor { id: number; name: string; x: number; y: number; dir: number; action: string }
interface Mir2Debug { scene(): string; actors(): DebugActor[]; self(): DebugActor | null }
declare global {
  interface Window { __mir2?: Mir2Debug }
}

function watchErrors(page: Page): string[] {
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(e.message));
  page.on('console', (m) => {
    if (m.type() === 'error') errors.push(m.text());
  });
  return errors;
}

async function shot(page: Page, name: string): Promise<void> {
  mkdirSync(SHOTS, { recursive: true });
  writeFileSync(`${SHOTS}/${name}.png`, await page.locator('#stage canvas').screenshot());
}

async function enterGame(page: Page, account: string, charName: string, sex: number, shots: boolean): Promise<void> {
  await page.goto('/');
  await page.waitForFunction(() => window.__mir2?.scene() === 'login');
  if (shots) await shot(page, 'login');
  await page.fill('#login-account', account);
  await page.fill('#login-password', 'pw1234');
  await page.click('#login-new');
  await expect(page.locator('#status')).toContainText('created');
  await page.click('#login-ok');
  await page.waitForFunction(() => window.__mir2?.scene() === 'select');
  await page.click('#chr-new');
  await page.fill('#chr-name', charName);
  await page.selectOption('#chr-sex', String(sex));
  await page.click('#chr-create');
  await expect(page.locator('#chr-slot-0')).toContainText(charName);
  if (shots) await shot(page, 'select');
  await page.click('#chr-start');
  await page.waitForFunction(() => window.__mir2?.scene() === 'play' && window.__mir2.self() !== null);
}

/** Page point that picks cell (self + dx, self + dy) while standing: CXYfromMouseXY gives Round((mx-412)/48) + Rx. */
async function cellPoint(page: Page, dx: number, dy: number): Promise<{ x: number; y: number }> {
  const box = (await page.locator('#stage canvas').boundingBox())!;
  const k = box.width / 800;
  return { x: box.x + (412 + 48 * dx) * k, y: box.y + (224 + 32 * dy) * k };
}

function actorNamed(page: Page, name: string): Promise<DebugActor | null> {
  return page.evaluate((n) => window.__mir2!.actors().find((a) => a.name === n) ?? null, name);
}

test('two players log in, walk, run and see each other', async ({ browser }) => {
  test.setTimeout(120_000);
  const tag = String(Date.now() % 1_000_000).padStart(6, '0');
  const ann = `Ann${tag}`;
  const bob = `Bob${tag}`;
  const ctxA = await browser.newContext();
  const ctxB = await browser.newContext();
  const a = await ctxA.newPage();
  const b = await ctxB.newPage();
  const errorsA = watchErrors(a);
  const errorsB = watchErrors(b);

  await enterGame(a, `a${tag}`, ann, 1, true);
  await enterGame(b, `b${tag}`, bob, 0, false);

  // Names arrive with the 1 s view scan (ObjBase.pas:15292).
  await a.waitForFunction((n) => window.__mir2!.actors().some((x) => x.name === n), bob, { timeout: 10_000 });
  await b.waitForFunction((n) => window.__mir2!.actors().some((x) => x.name === n), ann, { timeout: 10_000 });
  await a.waitForTimeout(1000);
  await shot(a, 'a-sees-b');

  // Walk: one left click = one step (ClMain.pas:1990). Walk away from Ann if she stands next to Bob on his row
  // (the client does not side-step around a person, so a click toward her would only turn him).
  const before = (await actorNamed(a, bob))!;
  const bobSelf = (await b.evaluate(() => window.__mir2!.self()))!;
  const annSeenByB = (await actorNamed(b, ann))!;
  const walkRight = !(annSeenByB.y === bobSelf.y && annSeenByB.x > bobSelf.x);
  const p = await cellPoint(b, walkRight ? 2 : -2, 0);
  await b.mouse.click(p.x, p.y);
  await a.waitForFunction(
    ({ n, x, y }) => {
      const o = window.__mir2!.actors().find((q) => q.name === n);
      return !!o && (o.x !== x || o.y !== y);
    },
    { n: bob, x: before.x, y: before.y },
    { timeout: 10_000 },
  );
  await b.waitForTimeout(800);
  await shot(b, 'b-after-walk');

  // Run: hold the right button far away; the first step is a walk (run-up), then runs follow.
  // Run along Bob's row, away from Ann if she is on that row. Map 0 row 618 is walkable from x 282 to 296.
  const bobNow = (await b.evaluate(() => window.__mir2!.self()))!;
  const annNow = (await actorNamed(b, ann))!;
  const runRight = !(annNow.y === bobNow.y && annNow.x > bobNow.x);
  const r = await cellPoint(b, runRight ? 5 : -5, 0);
  await b.mouse.move(r.x, r.y);
  await b.mouse.down({ button: 'right' });
  await a.waitForFunction((n) => window.__mir2!.actors().find((q) => q.name === n)?.action === 'run', bob, { timeout: 10_000, polling: 50 });
  await shot(a, 'a-sees-b-run');
  await b.mouse.up({ button: 'right' });
  await b.waitForTimeout(1000);
  await shot(b, 'b-after-run');

  // Logout: A sees B disappear at once (World.leave).
  await ctxB.close();
  await a.waitForFunction((n) => !window.__mir2!.actors().some((q) => q.name === n), bob, { timeout: 10_000 });

  expect(errorsA).toEqual([]);
  expect(errorsB).toEqual([]);
  await ctxA.close();
});

test('map view screenshot for the SmTiles offset check', async ({ page }) => {
  const errors = watchErrors(page);
  await page.goto('/?view=map&x=302&y=614');
  await page.waitForFunction(() => (window as unknown as { __m0Ready?: boolean }).__m0Ready === true);
  await page.waitForTimeout(500);
  await shot(page, 'map-302-614-mid-offset-32');
  expect(errors).toEqual([]);
});
```

- [ ] **Step 3: Run the end-to-end tests**

Run: `npm run e2e`
Expected: `8 passed` (6 M0 tests + 2 M1 tests). Files in `/tmp/mir2-m1-shots/`: `login.png`, `select.png`, `a-sees-b.png`, `b-after-walk.png`, `a-sees-b-run.png`, `b-after-run.png`, `map-302-614-mid-offset-32.png`.

- [ ] **Step 4: Look at the screenshots**

Open each PNG (Read tool). Check:
- `login.png`: stone gate, two input boxes, two buttons.
- `select.png`: select background, slot 0 shows the name, a figure with hair stands above the slot.
- `a-sees-b.png`: Bichon town; Ann at the centre (366..414, 192..224 cell) with hair; Bob near her with his name; bottom bar with a dark chat box.
- `a-sees-b-run.png`: Bob in a run pose (body leaning forward).
- `map-302-614-mid-offset-32.png`: grass patches (SmTiles) do not cover the buildings' stone bases; no grass edge runs through a wall. If the grass looks one row too low against the buildings, record that in `docs/notes/m1-check.md` (Task 25) for the user to decide; do not change the offset in this task.

- [ ] **Step 5: Commit**

```bash
git add playwright.config.ts e2e/m1.spec.ts
git commit -m "e2e: two browsers log in, walk, run and see each other"
```

---

### Task 25: Full verification and notes

**Files:**
- Create: `docs/notes/m1-check.md`
- Modify: `docs/HANDOVER.md` (section 2 table)

- [ ] **Step 1: Write the static part of `docs/notes/m1-check.md`**

```markdown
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
```

- [ ] **Step 2: Append the date and the command output**

```bash
{
  echo
  echo "## Run of $(date +%F)"
  echo
  echo '```'
  npm test 2>&1 | tail -5
  npm run typecheck && echo typecheck-ok
  npm run assets:check 2>&1 | tail -15
  npm run assets:scan-map
  npm run e2e 2>&1 | tail -5
  git ls-files | grep -iE '\.(png|wzl|wzx|rar|sqlite)$' ; echo no-art-check-done
  echo '```'
} >> docs/notes/m1-check.md
tail -40 docs/notes/m1-check.md
```

Expected in the tail: `Tests  161 passed (161)` (or more); `typecheck-ok`; 13 `OK` library lines; 5 `OK` scan lines; `8 passed`; nothing between the scan lines' end and `no-art-check-done` from `git ls-files`. If any check fails, fix it before you go on (use superpowers:systematic-debugging).

- [ ] **Step 3: Append the visual check**

Append a section `## Visual check` to `docs/notes/m1-check.md` with one line per screenshot from Task 24 Step 4: the file name, what it shows, and `OK` or the problem you saw. For `map-302-614-mid-offset-32.png`, say whether the grass edges look aligned with the buildings; if not, write "SmTiles offset needs a user decision (MIDDLE_Y_OFFSET in packages/client/src/map/cellLayers.ts)".

- [ ] **Step 4: Update `docs/HANDOVER.md` section 2**

In the status table: set the `Code` row to `M0 and M1 done (branch m1-walk-around): server (packages/server), login/select/play scenes, walk/run with prediction`; set `Next step` to `M2 plan (fight): monsters from mongen, melee, exp, drops`; add a row `M1 plan` → `docs/superpowers/plans/2026-11-14-m1-walk-around.md`; add a row `M1 results` → `docs/notes/m1-check.md`.

- [ ] **Step 5: Commit**

```bash
git add docs/notes/m1-check.md docs/HANDOVER.md
git commit -m "M1: record checks, decisions and handover status"
```

---

## Done when (M1, spec section 10)

- [ ] `npm test`, `npm run typecheck`, `npm run e2e` all pass.
- [ ] `npm run assets:check` (13 OK) and `npm run assets:scan-map` (5 OK) exit 0.
- [ ] Two browsers: log in, create a character, walk and run on map 0, and see each other (names, walk, run, disappear on logout).
- [ ] Screenshots in `/tmp/mir2-m1-shots/` look right to the user, including the SmTiles offset.
- [ ] No art and no database in git.

## Self-review (2026-11-14)

- Coverage against M1 decisions 1-11: server workspace, 10 ms loop, seedable RNG (Tasks 1, 8, 14); SQLite + scrypt (8, 9); binary protocol with round-trip tests for every M1 body (4, 5); stages and malformed-message handling (13, 14); map 0, walkability, spawn, hair encoding (2, 3, 12); shared movement rules, intervals, broadcast, appear/disappear, 1 s scan (2, 11, 12); login/select/play screens, camera, bottom bar, layers, weapon order, shift, idle, names, mouse, prediction and snap-back, mid-layer offset (15-23); libraries and scan CLI (6, 7); unit, simulation and two-browser e2e tests with root scripts (all tasks, 14, 24); GPL comments with Delphi file:line, no CheckSpeedHack.
- No placeholders in code steps. Task 25 fills the run date and outputs by script.
- Names checked across tasks: `CREATE_HAIR_STYLES`, `hairOffset`, `HAIR_LIB = 'hair2'`, `actionFrame`, `objectZ`/`actorZ`, `viewWindow` (x0/x1/y0/y1), `GameApp.start(first)`, `Scene.name`, `SM_ACTION_GOOD`/`SM_ACTION_FAIL`, `World.enter(ch, saved, send)`, `Session.idle()`, `FakeClient.take()`.
- Known limits: Tasks 11, 13, 14 and 21 are longer than 300 plan lines because their test and code files belong together.


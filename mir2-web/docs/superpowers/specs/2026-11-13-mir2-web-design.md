# Mir2 Web — Design Spec

Date: 2026-11-13
Status: Draft for user review

## 1. Goal

Rebuild Legend of Mir 2 (version 1.76 era) so that it runs in a web browser,
with an authoritative game server. Match the original behaviour, appearance
and gameplay feel as closely as possible.

### Decisions

| Topic | Decision |
|---|---|
| Players and hosting | Private / LAN. Up to 50 concurrent players. Not public. |
| Behaviour reference | Delphi source `f3333/MIR2-origin-delphi` (fork of `lzxsz/MIR2`), local clone at `/Users/yinyi/tmp/mir2-delphi-src/MIR2-origin-delphi` |
| Game data | `cjlaaa/Mir2-GeeM2` (1.76 data set: `GEEM2.db`, `Envir/`, `Map/`) |
| Art and sound | Shanda Mir 2 client, `https://mirfiles.com/resources/mir2/clients/Shanda/Shanda%20Mir%202.rar` (2.2 GB, RAR5) |
| Screen | Classic 800×600 view, scaled by whole numbers with nearest-neighbour filtering |
| Approach | TypeScript full stack: new server and new client, with shared code |

### Non-goals

- Public hosting, sharding, or more than one server process.
- Admin web panel.
- Anti-cheat beyond server authority and action speed checks.
- Mobile or touch controls.
- Features newer than 1.76 (Assassin and Archer classes, heroes, and so on).
- Publishing any Shanda, Wemade or Actoz art. Art stays on the private server.

## 2. Source facts that drive the design

| Fact | Source |
|---|---|
| Delphi server is multi-process: LoginGate→LoginSrv, SelGate→DBServer, RunGate→M2Server, plus LogDataServer and GameCenter | `GameOfMir/*` |
| Server code was rebuilt from a compiled binary (function comments carry addresses such as `//004B20B8`). Client code contains original Korean comments. | `M2Server/UsrEngn.pas:1383`, `MirClient/MapUnit.pas:42` |
| Original wire format: `'#' + code + 6-bit-encoded TDefaultMessage + body + '!'` | `MirClient/ClMain.pas:3380`, `Common/EDcode.pas` |
| `TDefaultMessage = {Recog: Integer; Ident, Param, Tag, Series: Word}`. 87 `CM_`, 215 `SM_`, 125 `RM_` IDs. | `Common/Grobal2.pas:498` |
| Main loop: `RunTimer` (Interval 1) → `RunSocket.Run` → `UserEngine.Run` | `M2Server/svMain.pas:1069`, `svMain.dfm:196` |
| Per-object message queue: `SendMsg`, `SendDelayMsg`, `SendRefMsg`, `GetMessage`, `Operate` | `M2Server/ObjBase.pas:19331-19590`, `4486` |
| View scan: `SearchViewRange`. Players range 12 every 1 s; monsters range 5 every 2–4 s. | `ObjBase.pas:19812`, `1218`, `1368`, `15292-15294` |
| Action intervals: walk/run/turn 600 ms, hit 850–900 ms, magic 800–1350 ms | `M2Server/M2Share.pas:2117-2121` |
| Data tables loaded from DB: `STDITEMS`, `Monster`, `Magic` | `M2Server/LocalDB.pas` |
| Monster classes: about 55, created by race number (about 59 cases) | `M2Server/UsrEngn.pas` |
| NPC script commands: about 306 check and action constants | `M2Server/M2Share.pas`, `ObjNpc.pas` |
| Map cell record (12 bytes): `wBkImg, wMidImg, wFrImg, btDoorIndex, btDoorOffset, btAniFrame, btAniTick, btArea, btLight` | `MirClient/MapUnit.pas:38-48` |
| Cell size 48×32. Background tiles drawn only at even x and y (2×2 cells). | `MirClient/Grobal2.pas:45-46`, `PlayScn.pas:541-594` |
| Human animation table, e.g. stand `start 0, frame 4, skip 4, ftime 200`; walk `start 64, frame 6, skip 2, ftime 90` | `MirClient/Actor.pas:76-80` |
| GeeM2 data: `StdItems` 686 rows, `Monster` 378, `Magic` 104; 605 maps; 448 shop/NPC scripts; 300 drop files | `cjlaaa/Mir2-GeeM2` |
| Shanda client art is `.wzl` + `.wzx` (zlib-compressed WIL), plus newer `.uib` UI files. Folder `Legend of mir/` has `data/` (art), `Map/` (370 maps), `wav/` (sounds). All libraries the Delphi client loads exist: `hum`, `hair`, `weapon`, `humeffect`, `magic`, `magic2`, `mon1`–`mon54`, `npc`, `objects`–`objects51`, `tiles*`, `smtiles*`, `prguse`–`prguse3`, `chrsel`, `mmap`, `items`, `dnitems`, `stateitem`, `effect`, `dragon`, `magicon`. Newer extras (`cbo*`, `*_ck*`, horse, wing) are out of scope. | Remote listing of the RAR (`/tmp/shanda_rar_list.txt`) |
| `.wzl` decoder reference (MIT): format byte (5 = 16-bit, else 8-bit palette), Width, Height, X, Y, zlib pixels | `Crystal/LibraryEditor/Graphics/WeMadeLibrary.cs:319-389` |

## 3. Architecture

```
mir2-web/
├── packages/
│   ├── shared/   protocol codecs, enums, map + collision, pathing, formulas, data types (no I/O)
│   ├── server/   authoritative game server (Node 22 LTS), WebSocket
│   ├── client/   browser client (Vite + PixiJS v8), canvas UI
│   └── assets/   offline converter (.wzl/.wzx → PNG atlases + offsets; .map → binary map; .wav → .ogg)
├── data/         GeeM2 data converted to UTF-8
└── reference/    pointers to the Delphi source (read-only)
```

Runtime:

```
Browser ──HTTP──▶ game server static files (client bundle + converted assets)
   └──WebSocket (binary)──▶ game server
                              ├─ main loop (single thread)
                              ├─ GeeM2 data (read-only, loaded at start)
                              └─ SQLite (accounts, characters, items, guilds)
```

- One server process replaces the seven Delphi processes. Login, character
  select and game are stages of one connection.
- `shared` has no I/O. Client and server use the same walk, collision and
  pathing code, so client prediction matches the server.
- Tooling: pnpm workspaces, TypeScript strict mode, Vitest, Playwright, ESLint.

## 4. Asset pipeline (`packages/assets`)

1. Download the Shanda RAR once into `packages/assets/source/` (git-ignored) and extract it.
2. Decode each `.wzx` index and `.wzl` library. Use `WeMadeLibrary.cs` as the reference and its fixed 256-colour palette for 8-bit images. Palette index 0 is transparent.
3. Pack frames into PNG atlas pages (max 2048×2048). Split large libraries into chunks of about 1000 frames.
4. Write one binary offset file per chunk. Record per frame: `page, x, y, w, h, offX, offY`. Keep `offX` and `offY` exactly; the client draws a frame at `cell position + (offX, offY)`.
5. Convert GeeM2 `Map/*.map` to a compact binary map: header plus one 12-byte cell record per cell. The server reads the same files for collision.
6. Convert sounds to `.ogg` and keep the original sound index numbers.
7. Keep a name table from Delphi library names (`Hum.wil`, `Mon%d.wil`, `Objects%d.wil`, `Tiles.wil`, `SmTiles.wil`, `Prguse.wil`, ...) to Shanda names. Fail the build if a library that the Delphi client loads is missing.
8. Record a blend flag for each library (additive for magic effects) and keep the per-cell alpha flag (`btAniFrame & $80`).

Output: `packages/client/public/assets/{libs,maps,sounds}/`. Serve it only on the private server.

Risk R1: the Shanda client is newer than 1.76, so its UI art may differ.
Check in M0 against 1.76 screenshots. Fallback: take the UI libraries
(`Prguse*.wil`) from the WeMade 1.4 or 1.9 client on mirfiles.

## 5. Protocol (`packages/shared/protocol`)

- Transport: one binary WebSocket message carries a batch of game messages.
- Each game message: 12-byte header with the same fields as `TDefaultMessage`
  (`Recog: i32, Ident: u16, Param: u16, Tag: u16, Series: u16`), then a typed body.
- Keep the Delphi `Ident` numbers (`CM_WALK = 3011`, `SM_WALK = 11`, ...).
- Replace the 6-bit encoding and encoded records (`TCharDesc`, `TClientItem`, ...)
  with one binary codec per record type in `shared`. Strings are UTF-8 with a
  length prefix.
- Connection stages: `Login` (`CM_IDPASSWORD`) → `Select` (`CM_QUERYCHR`,
  `CM_NEWCHR`, `CM_DELCHR`, `CM_SELCHR`) → `Game`. Messages that are not valid
  for the current stage are ignored.

## 6. Server core (`packages/server`)

- Main loop: fixed 10 ms tick on one thread. Order per tick follows
  `UserEngine.Run`: humans, then monsters (on their own interval), merchants,
  NPCs, map doors (every 500 ms), events (every 1 s).
- Object model: port `TBaseObject`, `TPlayObject`, `TAnimalObject`, `TMonster`
  and subclasses. Keep the per-object message queue with delayed delivery
  (`SendMsg`, `SendDelayMsg`, `SendRefMsg` → `GetMessage` → `Operate`).
- Visibility: port `SearchViewRange` and the visible-object list. List changes
  produce appear and disappear messages to the client.
- Action speed checks on the server with the Delphi intervals. Rejected actions
  produce the original failure message, and the client snaps back.
- Game data: read `StdItems`, `Monster`, `Magic` directly from `GEEM2.db`
  (SQLite). Convert text data (`mongen.txt`, `mapinfo.txt`, `Npcs.txt`,
  `merchant.txt`, NPC scripts, `MonItems`) from GBK to UTF-8 once, in `data/`.
- Player data: SQLite via `better-sqlite3`. Save each character on logout, on
  map change, and every 5 minutes, each save in one transaction.
- Passwords: argon2id hashes.
- Random numbers: one seedable generator per server, so tests are repeatable.
- Error handling:
  - Malformed message: disconnect that client and log it.
  - Exception in one object's `Run`: catch, log, skip the object for this tick.
  - Unknown NPC script command: log once per command name, skip the line.

## 7. Client (`packages/client`)

- PixiJS v8 (WebGL2; WebGPU when available). Draw everything into an 800×600
  render texture, then scale it by an integer with nearest-neighbour filtering.
- Map rendering ports `PlayScn.DrawTileMap` with `UNITX = 48`, `UNITY = 32`:
  1. background tiles (`wBkImg`) at even x and y, 2×2 cells each;
  2. small tiles (`wMidImg`);
  3. objects and actors row by row, top to bottom;
  4. front objects (`wFrImg`) and animated tiles (`btAniFrame`, `btAniTick`) with alpha or additive blend.
  Cache the background layer in a render texture; redraw it only when the player changes cell.
- Actors port `Actor.pas` frame tables (`HA`, `MA*`) unchanged. Frame index =
  `start + dir × (frame + skip) + n`. Layer order: body, hair, weapon (in front
  or behind by direction), weapon effect, magic effects. Smooth movement between
  cells over the action time.
- Input as in the original: left click walk/attack, right click or Ctrl run,
  Shift attack in place, Alt pick up, F1–F8 skills, mouse-over names.
- Prediction: own character moves at once; server rejection snaps it back.
  Other actors move only from server messages via a per-actor action queue.
- UI: canvas widgets drawn from `Prguse*` sprites. Port the control set
  `DWinCtl.pas` and the layouts from `FState.pas` and `DrawScrn.pas`. One hidden
  HTML `<input>` handles text entry, so Chinese input methods work.
- Sound: Web Audio, original sound index numbers, background music per map.
- Loading: per map, load tile chunks first, then actor chunks on first sight.

## 8. Gameplay port order

| Order | System | Delphi source |
|---|---|---|
| 1 | Map, cells, walk, doors | `Envir.pas`, `MapUnit.pas` |
| 2 | Base object, message queue, view scan | `ObjBase.pas` (`TBaseObject`) |
| 3 | Player and `CM_*` handlers | `ObjBase.pas` (`TPlayObject`), `UsrEngn.ProcessUserMessage` (line 1635) |
| 4 | Items, inventory, equipment, stats | `ItmUnit.pas`, `HumanInfo.pas` |
| 5 | Combat and skills (3 classes) | `Magic.pas` (`TMagicManager.DoSpell`, line 216) |
| 6 | Monsters, AI, spawns, drops | `ObjMon*.pas`, `ObjAxeMon.pas`, `UsrEngn` race switch, `mongen.txt`, `MonItems` |
| 7 | NPCs and scripts | `ObjNpc.pas` |
| 8 | Group, guild, trade, chat | `Guild.pas`, `ObjBase.pas` |
| 9 | Castle siege | `Castle.pas`, `CastleManage.pas` |

Rules:
- Each ported function has a comment with its Delphi source, e.g.
  `// ObjBase.pas:3672 TBaseObject.Run`.
- Copy formulas, random rolls and timings exactly, including odd ones.
- Script coverage tool: parse all GeeM2 scripts, count commands, list
  unsupported ones. Implement commands in order of use count.

Risk R2: GeeM2 scripts may use commands from the later GeeM2 engine that the
Delphi parser lacks. The coverage tool measures this in M5.

## 9. Testing

| Kind | Scope | Method |
|---|---|---|
| Unit (Vitest) | Damage, hit chance, stats, exp, skill power, drop rolls | Expected values derived from the Delphi code, fixed seed |
| Codec round-trip | Every message and record type | Encode, decode, compare |
| Asset checks | Every converted library | Frame count equals `.wzx` count; sample frames pixel-equal to Crystal `LibraryEditor` output |
| Simulation | Walk, fight, die, revive, buy from NPC | Headless server with scripted fake clients, in CI |
| Visual (Playwright) | Login screen, game frame, walking actor, one spell | Compare screenshots with reference 1.76 screenshots |
| Optional reference | Same scripted actions on the Delphi server in a Windows VM | Only if the user sets up the VM |

## 10. Milestones

| # | Milestone | Done when |
|---|---|---|
| M0 | Asset check | Shanda RAR downloaded; UI, one map, `hum` and one monster library converted; test page shows them correctly; risk R1 settled |
| M1 | Walk around | Log in, create character, walk and run on one map with correct layers and animation; two browsers see each other |
| M2 | Fight | Spawns from `mongen`; monsters hunt, attack, die; melee combat, exp, levels, drops, pickup |
| M3 | Character | Inventory, equipment, stats, potions, death and revival; data saved in SQLite |
| M4 | Skills | All three classes with skills, effects and sounds |
| M5 | Towns | NPC shops, repair, storage, scripts (coverage-driven), chat, group |
| M6 | Social and late game | Guilds, trade, remaining monster AI, castle siege |

Estimate (refined after M0): M0–M2 about 4–6 weeks of focused work; M3–M6
about 2–3 more months to full 1.76 parity.

## 11. Legal and safety notes

- The art belongs to Wemade/Actoz (and Shanda in China). Use it only on the
  private server. Do not publish it or commit it to git.
- Treat downloaded archives and any `.exe` from mirfiles or the Delphi repo as
  untrusted. Do not run the prebuilt Delphi executables outside a VM.
- The Delphi repo (server and client) is GPL-3.0. Both our server and client
  port its logic, so license the whole project under GPL-3.0. GPL duties
  (offer source) apply when the code is given to others, which includes
  serving the client bundle to friends' browsers.

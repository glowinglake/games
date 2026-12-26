# Mir2 Web — Handover: Spec, Progress and Next Steps

Written: 2026-11-13. Previous session ID: `cc69c29b-d441-4645-804c-a7424f7bd7b6`
(resume with `claude --resume cc69c29b-d441-4645-804c-a7424f7bd7b6` from `/Users/yinyi/tmp`).

Read this whole file before you do anything. Then read the design spec:
`/Users/yinyi/tmp/mir2-web/docs/superpowers/specs/2026-11-13-mir2-web-design.md`.

---

## 1. Goal (one paragraph)

Rebuild Legend of Mir 2 (1.76 era, 3 classes) so it runs in a web browser with
an authoritative game server. Match the original behaviour, look and gameplay
feel. Behaviour reference: a Delphi source tree. Game data: GeeM2 1.76 data
set. Art and sound: the Shanda Mir 2 client archive. Private/LAN use only, up
to 50 players.

## 2. Status

| Item | State |
|---|---|
| Research on Crystal (C#) and Delphi sources | Done (sections 6–8) |
| Design spec | **Approved by the user** and committed |
| Implementation plan for M0 | Done: `docs/superpowers/plans/2026-11-13-m0-asset-check.md` |
| Code | **M0-M9 complete** (M9 on branch `m9-regions`). M9: 白日门, 赤月峡谷, 封魔谷 (244 maps), own character drawn through map objects (`docs/notes/m9-check.md`). M8: all 200 maps of 比奇, 沃玛森林, 毒蛇山谷, 盟重 and their dungeons, mon12-mon15, spawn-based monster sounds, map title + position display (see `docs/notes/m8-check.md`). M7: canvas login / select / create screens with the Delphi art, `npm run setup` + `npm start`, player `README.md`. Earlier: asset & sound pipeline (`40` libraries + `27` maps + `127` Ogg Opus sounds), authoritative Node/SQLite server & PixiJS v8 client covering login, movement, combat, all 33 1.76 skills, towns/NPCs/shops/storage/groups, dungeons/bosses, mining, minimap, guilds, face-to-face trade, PK/safe-zones, Sabuk Castle siege, and single-port static serving (now `116` test files / `691` unit & sim tests + `23` Playwright E2E tests; see `docs/notes/m7-check.md`) |
| Shanda archive download | Done: `packages/assets/source/shanda.rar` (git-ignored), 40 M0-M6 libraries, 27 maps, and 127 sounds converted with 0 errors |
| Risk R1 (UI art) | Decided A: keep Shanda UI (see `docs/notes/m0-ui-check.md`); user may override |
| M1 plan | `docs/superpowers/plans/2026-11-14-m1-walk-around.md` |
| M1 results | `docs/notes/m1-check.md` |
| M2 plan | `docs/superpowers/plans/2026-11-14-m2-fight.md` |
| M2 results | `docs/notes/m2-check.md` |
| Research for M3-M6 | `docs/research/m3-delphi-facts.md` .. `m6-delphi-facts.md` (all four written) |
| M3 plan | `docs/superpowers/plans/2026-11-14-m3-character.md` |
| M3 results | `docs/notes/m3-check.md` |
| M4 plan | `docs/superpowers/plans/2026-11-17-m4-skills.md` |
| M4 results | `docs/notes/m4-check.md` |
| M5 plan | `docs/superpowers/plans/2026-11-17-m5-towns.md` |
| M5 results | `docs/notes/m5-check.md` |
| M6 plan | `docs/superpowers/plans/2026-11-18-m6-late-game.md` |
| M6 results | `docs/notes/m6-check.md` |
| M8 results | `docs/notes/m8-check.md` (plan: `tasks/todo.md`) |
| M9 results | `docs/notes/m9-check.md` |
| Next step | All milestones M0–M9 complete and verified. 苍月岛 and 魔龙城 wait for more complete art; GeeM2-only maps are not shipped (`docs/notes/m9-check.md`). To play: `npm run setup` once, then `npm start` and open http://localhost:7000 (see `README.md`). |

## 3. Workflow rules for this project (from the user's global CLAUDE.md)

- Communicate in ASD-STE100 Simplified Technical English: short sentences,
  active voice, one instruction per sentence, lists and tables.
- Plan mode / plan first for non-trivial work. Write the plan, check in with the
  user before implementation.
- Use subagents for research; default `model: "sonnet"` for subagents.
- Verify before you say "done": run tests, show output.
- Git: do **not** add `Co-Authored-By: Claude ...` lines to commit messages.
- Artifacts default to `/tmp/` unless they belong to the project.
- After a user correction, record the lesson in `tasks/lessons.md`.
- Superpowers skills are installed. The flow so far: brainstorming (done) →
  writing-plans (next) → subagent-driven-development or executing-plans.

## 4. Locations on disk

| Path | What |
|---|---|
| `/Users/yinyi/tmp/mir2-web/` | **The project repo** (git, 2 commits + this handover) |
| `/Users/yinyi/tmp/mir2-web/docs/superpowers/specs/2026-11-13-mir2-web-design.md` | Approved design spec |
| `/Users/yinyi/tmp/mir2-web/docs/HANDOVER.md` | This file |
| `/Users/yinyi/tmp/mir2-web/docs/research/shanda-rar-file-list.txt` | Partial listing (1575 entries) of files inside the Shanda RAR: `path size` per line |
| `/Users/yinyi/tmp/mir2-web/tools/research/rarlist.py` | Lists files in a remote RAR4/RAR5 via HTTP range requests (no full download). Usage: `python3 -I rarlist.py <url> <max_entries>` |
| `/Users/yinyi/tmp/mir2-web/tools/research/rarlist_stream.py` | Same, writes each name to a file as it goes: `python3 -I rarlist_stream.py <url> <max> <outfile>` (about 0.6 s per entry) |
| `/Users/yinyi/tmp/mir2-delphi-src/MIR2-origin-delphi/` | Delphi source clone (`f3333/MIR2-origin-delphi`, fork of `lzxsz/MIR2`, GPL-3.0). Code in `GameOfMir/` |
| `/Users/yinyi/tmp/Crystal/` | Crystal C# source clone (`Suprcode/Crystal`, full history). Used as a format reference only |
| `/tmp/m0probe/` | Probe files: GeeM2 `0.map`, `3.map`, `D001.map`; `head.rar` (first 30 MB of the Shanda RAR); extracted `Legend.ini` |
| `/tmp/geem2.sql` | GeeM2 `GEEM2.db.sql` dump (downloaded for inspection) |

Delphi files use GBK (server, Chinese) or CP949/EUC-KR (client, Korean)
encoding and CRLF line ends. Read them with `LC_ALL=C` and `iconv -f GBK` or
`iconv -f CP949`. The shell `grep` in this environment is a wrapper function;
use `/usr/bin/grep` for reliable results with POSIX classes (`[[:space:]]`).

## 5. User decisions (all confirmed)

| Question | Answer |
|---|---|
| Who plays, where | Private / LAN, up to ~50 players, not public |
| Game data | GeeM2 1.76 data (`cjlaaa/Mir2-GeeM2`) |
| Viewport | Classic 800×600, scaled by whole numbers, nearest-neighbour |
| Approach | A: TypeScript full stack (new server + new client, shared code) |
| Art source | Shanda Mir 2 client RAR from mirfiles |
| Spec | Approved |

## 6. External sources (URLs)

| Source | URL | Notes |
|---|---|---|
| Shanda client archive | `https://mirfiles.com/resources/mir2/clients/Shanda/Shanda%20Mir%202.rar` | 2,375,244,238 bytes, RAR5, headers not encrypted, last-modified 2023-07-23, supports HTTP range |
| GeeM2 data | `https://github.com/cjlaaa/Mir2-GeeM2` | 1.76 server data. `数据库/GEEM2.db` (SQLite) + `.sql` dump; `Envir/`; `Map/` (605 maps) |
| GeeM2 raw file URL pattern | `https://raw.githubusercontent.com/cjlaaa/Mir2-GeeM2/HEAD/<path>` | e.g. `.../Map/0.map` |
| Delphi source | `https://github.com/f3333/MIR2-origin-delphi` (upstream `https://github.com/lzxsz/MIR2`) | GPL-3.0 |
| Crystal | `https://github.com/Suprcode/Crystal` | Client/Shared/tools MIT, Server GPL-3.0 |
| mirfiles index | `https://mirfiles.com/resources/mir2/` and `.../clients/` | Older WeMade clients for UI fallback: `clients/wemade/mir14full.exe` (281 MB), `mir19full.exe` (445 MB), `Mir%201.3%202002.rar` (294 MB), `clients/RaGEZONE%201.4%20%202004.rar` (341 MB) |
| Shanda official (China) | `https://mir2.web.sdo.com/web7/download.html` | Current official client (~26 GB), formats likely newer than `.wzl` |

Treat all downloaded archives and `.exe` files as untrusted. Do not run the
prebuilt Delphi `.exe` files in `GameOfMir/MirServer/` outside a VM.

## 7. Facts about the Shanda archive

From the remote listing (`docs/research/shanda-rar-file-list.txt`):

- Top folder `Shanda Mir 2/` with `Launcher/` and `Legend of mir/`.
- `Legend of mir/data/`: 396 `.wzl` + 396 `.wzx` (art), `.uib` (newer UI), `.mmap`, `.dat`.
- `Legend of mir/Map/`: 370 `.map` files.
- `Legend of mir/wav/`: sounds (listing stopped inside this folder at `1500-1.wav`).
- Also `SDOA/`, `gpk/`, `Log/`, `Config/` (not needed).
- All libraries that the Delphi client loads exist (lower-case names):
  `hum`, `hair`, `weapon`, `humeffect`, `magic`, `magic2`, `mon1`–`mon54`, `npc`,
  `objects`, `objects2`–`objects51`, `tiles`, `tiles2`–`tiles22`, `smtiles`,
  `smtiles2`–`smtiles36`, `prguse`, `prguse2`, `prguse3`, `chrsel`, `mmap`,
  `items`, `dnitems`, `stateitem`, `effect`, `dragon`, `magicon`.
- Newer extras to ignore: `cbo*`, `*_ck*`, `horse*`, `wing*`, `hum2`–`hum9`, etc.
- Extraction: macOS `bsdtar 3.5.3 (libarchive 3.7.4)` extracts RAR5. Tested:
  `bsdtar -xf head.rar -C x "Shanda Mir 2/Launcher/Legend.ini"` worked.
  No `unrar`, `unar` or `7z` installed. Extract only needed paths with patterns.

## 8. File format facts (verified from code; cite these in the plan)

### 8.1 `.wzx` index (Shanda)

Source: `/Users/yinyi/tmp/Crystal/LibraryEditor/Graphics/WeMadeLibrary.cs:112-155`.
- Skip a 48-byte header. Then read `int32` little-endian offsets until EOF.
- (Expected: bytes 44–47 hold the frame count. Validate `count*4 + 48 == fileLength`;
  if not, derive count from the file length, as Crystal does.)
- Offset `0` = empty frame.

### 8.2 `.wzl` image (Shanda)

Source: `WeMadeLibrary.cs:313-363` (header), `386-394` (zlib), `437-471` (pixels).
- At each offset, a 16-byte header:
  - `u8 format` (5 = 16-bit RGB565; otherwise 8-bit palette), `u8[3]` padding,
  - `i16 width, i16 height, i16 offX, i16 offY`,
  - `i32 compressedSize`. If `compressedSize == 0` the frame is blank.
- Pixel data starts at `offset + 16`: a zlib stream (with zlib header) of
  `compressedSize` bytes. Use Node `zlib.inflateSync`.
- Decompressed rows are stored **bottom-up** (first row = y = height−1).
- Each row is padded to 4 bytes: `stride = (((width * bpp) + 31) >> 5) * 4`
  (bpp = 8 or 16).
- 16-bit → RGB: `r = (c & 0xF800) >> 8`, `g = (c & 0x07E0) >> 3`, `b = (c & 0x001F) << 3`.
- 8-bit: index into the fixed 256-colour palette in `WeMadeLibrary.cs:77`
  (array of 256 signed `int` ARGB values; first `-16777216` = 0xFF000000,
  last `-1` = 0xFFFFFFFF). Crystal is MIT; keep an attribution comment.
- Transparency: palette index 0, or 16-bit value `0x0000`, is transparent
  (Mir colour-key black).

### 8.3 `.map` (GeeM2 maps; same layout as Delphi)

Sources: `GameOfMir/MirClient/MapUnit.pas:25-48`, `GameOfMir/M2Server/Envir.pas:17-35, 936-975`.
- Header 52 bytes: `u16 width, u16 height, string[16] title (1 length byte + 16),
  TDateTime (8 bytes), reserved`.
- Cells: 12 bytes each, **column-major**: offset of cell (x, y) =
  `52 + (x * height + y) * 12`.
- Cell record: `u16 wBkImg, u16 wMidImg, u16 wFrImg, u8 btDoorIndex,
  u8 btDoorOffset, u8 btAniFrame, u8 btAniTick, u8 btArea, u8 btLight`.
- Server rules: `wBkImg & 0x8000` → cell blocked for walking (`chFlag = 1`);
  `wFrImg & 0x8000` → `chFlag = 2`; `btDoorIndex & 0x80` and `(btDoorIndex & 0x7F) > 0`
  → door, door id = `btDoorIndex & 0x7F`.
- Verified: GeeM2 `0.map` 700×700 (5,880,052 bytes), `3.map` 1000×800,
  `D001.map` 400×400. All exactly 12 bytes per cell. Title bytes read
  `"\rLegend of mir"`.

### 8.4 Map drawing rules (Delphi client + Crystal cross-check)

Sources: `MirClient/PlayScn.pas:541-600` (tiles), `1118-1240` (objects),
`MirClient/MShare.pas:783-800` (`GetObjs`), Crystal `Client/MirScenes/GameScene.cs:10689-10990`.
- Cell size: `UNITX = 48`, `UNITY = 32` (`MirClient/Grobal2.pas:45-46`).
- World coordinates for the M0 test page (Crystal convention): cell (x, y) top-left
  = `(x*48, y*32)`.
- Background: if `x % 2 == 0 && y % 2 == 0` and `(wBkImg & 0x7FFF) > 0` →
  draw `Tiles[(wBkImg & 0x7FFF) - 1]` at `(x*48, y*32)`, opaque. (Each tile covers 2×2 cells.)
- Middle: if `wMidImg > 0` → draw `SmTiles[wMidImg - 1]` at `(x*48, y*32)`, with transparency.
- Front: `fr = wFrImg & 0x7FFF`; if `fr > 0`:
  - `ani = btAniFrame`; `blend = (ani & 0x80) != 0`; `ani &= 0x7F`.
  - if `ani > 0`: `fr += floor((aniCount % (ani + ani*btAniTick)) / (1 + btAniTick))`.
  - if `(btDoorOffset & 0x80) && (btDoorIndex & 0x7F) > 0`: `fr += btDoorOffset & 0x7F` (open door).
  - `fr -= 1`.
  - Library: `btArea == 0` → `Objects`, else `Objects{btArea+1}` (`MShare.pas:788-791`).
  - Draw bottom-aligned: `(x*48, (y+1)*32 - frameHeight)`. Additive blend if `blend`.
- `aniCount` increments by 1 every 50 ms (`PlayScn.pas:963-966`), wraps at 100000.
- Exact Delphi camera math (`AAX = 16`, `defx`, `defy`, `m_nShiftX/Y`,
  `MAPSURFACEWIDTH = 800`, `MAPSURFACEHEIGHT = 445`) is an M1 task, not M0.

### 8.5 Actor sprite layout (Delphi client)

Sources: `MirClient/Actor.pas:15-20, 76-112, 1015-1060, 1903-1910`, `MirClient/MShare.pas:824-840`.
- `HUMANFRAME = 600`, `MONFRAME = 280`, `EXPMONFRAME = 360`, `SCULMONFRAME = 440`,
  `ZOMBIFRAME = 430`, `MERCHANTFRAME = 60`.
- Human body offset = `HUMANFRAME * dress`; hair offset = `HUMANFRAME * (hair + sex)`
  (−1 = no hair); weapon offset = `HUMANFRAME * weapon`.
- Frame index = `offset + start + dir * (frame + skip) + n`, dir 0–7.
- Human table `HA` (start, frame, skip, ftime ms): Stand (0,4,4,200); Walk (64,6,2,90);
  Run (128,6,2,120); WarMode (192,1,0,200); Hit (200,6,2,85); HeavyHit (264,6,2,90);
  BigHit (328,8,0,70); Spell (392,6,2,60); Sitdown (456,2,0,300); Struck (472,3,5,70);
  Die (536,4,4,120).
- Monster library: `appr < 1000` → unit = `appr div 10` → file `Mon{unit+1}`
  (unit 80 → Dragon, 90 → Effect). Offset = `GetOffset(appr)`: race `appr div 10`,
  pos `appr mod 10`; race 0 → pos*280; 1 → pos*230; 2,3,7–12 → pos*360; 4 → pos*360
  (pos 1 → 600); 5 → pos*430; 6 → pos*440; more cases in `Actor.pas:1015-1060`.
- Standard monster table `MA10`: Stand (0,4,4,200); Walk (64,6,2,120);
  Attack (128,4,4,150); Struck (192,2,0,100); Die (208,4,4,140); Death (272,1,0,0).
- Test choice for M0: appearance 20 → `Mon3`, offset 0, table `MA10`.

## 9. Delphi architecture facts (for later milestones)

| Fact | Source |
|---|---|
| 7 processes: LoginGate→LoginSrv, SelGate→DBServer, RunGate→M2Server, LogDataServer, GameCenter | `GameOfMir/*` |
| Server code rebuilt from a binary (address comments like `//004B20B8`); client has original Korean comments | `M2Server/UsrEngn.pas:1383`, `MirClient/MapUnit.pas` |
| Wire: `'#' + code + 6-bit encoded msg + '!'` | `MirClient/ClMain.pas:3380`, `Common/EDcode.pas` |
| `TDefaultMessage = {Recog: Integer; Ident, Param, Tag, Series: Word}` (12 bytes) | `Common/Grobal2.pas:498` |
| 87 `CM_`, 215 `SM_`, 125 `RM_` ids. `CM_WALK=3011`, `CM_HIT=3014`, `CM_SPELL=3017`, `SM_TURN=10`, `SM_WALK=11`, `SM_DISAPPEAR=30`, `SM_STRUCK=31` | `Common/Grobal2.pas` |
| Main loop: `RunTimer` Interval 1 → `RunSocket.Run`, `UserEngine.Run` | `M2Server/svMain.pas:1069`, `svMain.dfm:196` |
| `UserEngine`: `ProcessHumans` 440, `ProcessMerchants` 1028, `ProcessMonsters` 1097, `ProcessNpcs` 1303, `Run` 1383, `ProcessUserMessage` 1635, `ProcessMapDoor` 2684, `ProcessEvents` 2706 | `M2Server/UsrEngn.pas` |
| Object message queue: `SendMsg` 19331, `SendDelayMsg` 19367, `GetMessage` 19501, `SendRefMsg` 19590, `Operate` 4486 (`TPlayObject.Operate` 4649) | `M2Server/ObjBase.pas` (26,821 lines) |
| View scan `SearchViewRange` 19812 (`TPlayObject` 25471). View range: default 5 (line 1218), player 12 (15294). Search time: monsters `Random(2000)+2000` (1368), players 1000 (15292) | `M2Server/ObjBase.pas` |
| Action intervals: hit 900 (config default 850), magic 800 (config 1350), run 600, walk 600, turn 600 ms | `M2Server/M2Share.pas:2117-2121` |
| DB tables: `STDITEMS`, `Monster`, `Magic` | `M2Server/LocalDB.pas` |
| ~55 monster classes; race switch ~59 cases (`Cert := T....Create`) | `M2Server/UsrEngn.pas` ~1870 |
| ~306 NPC script command constants (`nSC_...`) | `M2Server/M2Share.pas`, `ObjNpc.pas` (11,556 lines) |
| Magic entry: `TMagicManager.DoSpell` | `M2Server/Magic.pas:216` |
| Code size (lines): MirClient 88.7k, Client (older copy) 87.0k, M2Server 96.7k, RunGate 4.5k, SelGate 3.9k, LoginGate 3.9k, LoginSrv 6.5k, DBServer 9.0k, LogDataServer 3.2k, GameCenter 6.7k, Common 7.5k | |
| Client libs loaded: `Data\Hum.wil`, `Hair.wil`, `Weapon.wil`, `HumEffect.wil`, `Magic.wil`, `Magic2.wil`, `Mon%d.wil`, `Npc.wil`, `Objects.wil`, `Objects%d.wil`, `Tiles.wil`, `SmTiles.wil`, `Prguse.wil`, `Prguse2.wil`, `Prguse3.wil`, `ChrSel.wil`, `mmap.wil`, `Items.wil`, `DnItems.wil`, `StateItem.wil`, `Effect.wil`, `Dragon.wil`, `MagIcon.wil`, `Graphics\FrmMain\Main*.wil`, `Graphics\Monster\%d.wil` | `MirClient/*.pas` |

GeeM2 data (`GEEM2.db.sql`): `StdItems` 686 rows, `Monster` 378, `Magic` 104.
`Envir/`: `mongen.txt`, `mapinfo.txt`, `Npcs.txt`, `merchant.txt`, 448 files in
`market_def/`, 300 in `MonItems/`, 59 in `SmartMonster/`, 48 in `MonUseItems/`,
32 in `Npc_def/`, 13 in `CustomMagic/`. Text is GBK.

## 10. Environment facts

| Tool | State |
|---|---|
| Node | v24.2.0 (`/opt/homebrew/Cellar/node/24.2.0/bin/node`) |
| npm | 11.4.2 (Uber wrapper `/opt/uber/bin/npm`), registry `https://unpm.uberinternal.com` |
| pnpm | **Not installed** (`/opt/uber/bin/pnpm` wrapper fails). Use **npm workspaces** instead (deviation from spec, accepted as minor) |
| bsdtar | 3.5.3, reads RAR5 |
| `timeout` | Not available on macOS |
| Latest versions on registry | pixi.js 8.22.0, vite 8.3.7, vitest 5.0.5, typescript 7.0.2 (native port), pngjs 7.0.0, tsx 4.23.15, iconv-lite 0.7.3, @playwright/test 1.64.1 |
| Planned pins (known APIs) | typescript `5.8.3`, vite `^6.0.7`, vitest `^3.2.2`, pixi.js `^8`, pngjs `^7`, @types/pngjs `^6.0.5`, @types/node `^24`, tsx `^4` |
| Atlas packing | Write a small shelf packer in-house (avoid `maxrects-packer` v3 API uncertainty) |

## 11. Next step: write the M0 plan

Use the superpowers `writing-plans` skill. Save to
`/Users/yinyi/tmp/mir2-web/docs/superpowers/plans/2026-11-13-m0-asset-check.md`.
Header, TDD steps, exact paths, full code, exact commands, commits per task.
Then offer execution choice (subagent-driven recommended, or inline).

### M0 goal (from spec)

Shanda RAR downloaded; UI, one map, `hum` and one monster library converted;
a test page shows them correctly; risk R1 (UI art newer than 1.76) settled.

### Planned file structure for M0

```
mir2-web/
├── package.json                 npm workspaces root ("packages/*"), scripts: test, typecheck, assets:fetch, assets:convert, dev
├── tsconfig.base.json           strict, ES2022, moduleResolution "bundler", noEmit
├── vitest.workspace.ts (or vitest config per package)
├── packages/
│   ├── shared/
│   │   ├── package.json
│   │   └── src/map/mapFile.ts           parseMap(buf) → {width,height,cell(x,y)}; validates 52 + w*h*12
│   │       src/map/mapFile.test.ts
│   ├── assets/
│   │   ├── package.json
│   │   ├── source/                       (git-ignored) RAR + extracted files + GeeM2 maps
│   │   └── src/
│   │       ├── palette.ts                256-colour palette (generated from Crystal, MIT attribution)
│   │       ├── wzx.ts                    readWzx(buf) → number[] offsets
│   │       ├── wzl.ts                    decodeFrame(buf, offset, palette) → {w,h,offX,offY,rgba}|null
│   │       ├── library.ts                loadLibrary(dir, name) → Frame[] (reads .wzl + .wzx)
│   │       ├── packer.ts                 shelf packer: pack(rects, pageSize=2048) → pages with placements; oversize frame gets own page
│   │       ├── atlasWriter.ts            writes PNG pages + .idx + manifest.json per chunk of 1000 frames
│   │       ├── fetchSources.ts           resumable download of RAR (curl -C -), bsdtar extract of needed paths, GeeM2 map download
│   │       ├── convert.ts                CLI: --libs a,b,c --out packages/client/public/assets/libs
│   │       ├── checkAssets.ts            frame count == .wzx count, decode error count = 0
│   │       └── testing/encodeWzl.ts      test helper: builds synthetic .wzl/.wzx (8-bit and 16-bit, odd widths)
│   └── client/
│       ├── package.json, index.html, vite.config.ts
│       └── src/
│           ├── assets/libLoader.ts       loads manifest + .idx + pages → Pixi textures per frame (with offsets)
│           ├── viewer/libBrowser.ts      pick library + frame; show frame with offset crosshair
│           ├── viewer/mapView.ts         draws a map region with bk/mid/front layers, animation (50 ms), additive blend
│           ├── viewer/actorView.ts       hum stand/walk 8 directions (HA table); Mon3 appr 20 stand (MA10)
│           └── main.ts                   800×600 render texture scaled ×2 with nearest filtering
└── docs/notes/m0-ui-check.md            screenshots + decision on risk R1
```

### Atlas output format (decided in the previous session)

- Directory per library: `packages/client/public/assets/libs/<lib>/`.
- `manifest.json`: `{ "name", "frameCount", "chunkSize": 1000, "blend": "normal"|"add", "chunks": [ { "idx": "c0.idx", "pages": ["c0_p0.png", ...] } ] }`.
- Chunk k holds frames `[k*1000, (k+1)*1000)`.
- `.idx` binary, little-endian: header `magic "MIDX"` (4 bytes), `u32 version = 1`,
  `u32 frameCount`, `u16 pageCount`; then per frame 14 bytes:
  `u16 page (0xFFFF = empty), u16 x, u16 y, u16 w, u16 h, i16 offX, i16 offY`.
- PNG pages max 2048×2048, RGBA, no smoothing. A frame bigger than 2048 gets its own page.

### Libraries to convert in M0

`tiles`, `smtiles`, all `objects*` libraries referenced by the chosen map region
(scan `btArea` values), `hum`, `mon3`, `prguse`, `prguse2`, `prguse3`, `chrsel`.
Map: GeeM2 `0.map` (700×700). Pick a town region for the map view.

### M0 task outline (to expand into full TDD tasks)

1. Scaffold npm workspaces, TS config, Vitest; `.gitignore` already ignores
   `node_modules/`, `packages/assets/source/`, `packages/client/public/assets/`, `*.sqlite`.
2. `palette.ts` generated from `WeMadeLibrary.cs:77` with a script; test: 256 entries,
   `[0] = 0xFF000000`, `[255] = 0xFFFFFFFF`.
3. `wzx.ts` + tests (synthetic file, count check, zero offsets).
4. `testing/encodeWzl.ts` + `wzl.ts` + tests (8-bit odd width with row padding,
   16-bit RGB565, bottom-up order, transparency, blank frame `size == 0`, offset 0).
5. `library.ts` + test.
6. `packer.ts` + tests (fits, multiple pages, oversize frame).
7. `atlasWriter.ts` + round-trip test (write, read `.idx`, compare).
8. `shared/src/map/mapFile.ts` + tests (column-major indexing, size validation).
9. `fetchSources.ts`: download RAR to `packages/assets/source/`
   (`curl -L -C - -o ...`), check size `2375244238`, extract with
   `bsdtar -xf <rar> -C <dir> "Shanda Mir 2/Legend of mir/data/<name>.wzl" ...`,
   download GeeM2 `Map/0.map`.
10. `convert.ts` CLI and `checkAssets.ts`; run on real data; expect 0 decode errors.
11. Client test page (Vite + Pixi): library browser, map view, actor view.
12. Playwright smoke test: page loads, canvas non-empty; save screenshots.
13. `docs/notes/m0-ui-check.md`: compare UI/login art with 1.76 screenshots; record
    decision (keep Shanda UI, or fall back to WeMade 1.4/1.9 `Prguse*.wil`).

## 12. Risks and open items

| Id | Risk | Plan |
|---|---|---|
| R1 | Shanda UI art (`prguse*`, `.uib`) is newer than 1.76 | Check in M0. Fallback: UI libraries from WeMade 1.4/1.9 client (mirfiles) |
| R2 | GeeM2 NPC scripts use commands from the later GeeM2 engine | Script coverage tool in M5 |
| R3 | Some `.wzl` variants may differ from Crystal's decoder (e.g. other format bytes) | `checkAssets.ts` reports decode errors per library |
| R4 | Exact Delphi camera offsets for map drawing | M1 task; M0 uses Crystal world-coordinate convention |
| R5 | Licence: art is Wemade/Actoz/Shanda; Delphi code is GPL-3.0 | Never commit art; project licence GPL-3.0; serve art only privately |

## 13. Background research already given to the user (summary)

- Crystal (C#, `Suprcode/Crystal`): one server process, one main thread loop,
  2 mob threads, binary TCP protocol, AOI ±16 cells, no CI, one console test,
  maintenance mode, sole merger Suprcode. Not used as code base; only as format reference.
- Delphi repo: not Wemade's original; server rebuilt from a Chinese binary
  (2002–2004 era); 3 classes; contains no art; contains untrusted prebuilt EXEs.
- Crystal art: patch host `https://mirfiles.com/resources/mir2/crystal/patch/`
  (`PList.gz`, 4,698 files, 8.98 GB). Not used in this project.

# M0 Asset Check Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Download the Shanda client, convert UI, map, `hum` and one monster library to PNG atlases, show them on a browser test page, and settle risk R1 (UI art newer than 1.76).

**Architecture:** npm workspaces monorepo. `packages/shared` holds pure code used by both sides (map file reader, atlas index format). `packages/assets` is an offline Node CLI: it decodes Shanda `.wzl`/`.wzx` libraries and writes PNG atlas pages plus a binary index per chunk of 1000 frames. `packages/client` is a Vite + PixiJS v8 test page with three views: library browser, map view, actor view.

**Tech Stack:** Node 24, TypeScript 5.8.3 (strict), Vitest 3, Vite 6, PixiJS 8, pngjs 7, tsx 4, Playwright 1.64 (system Chrome), `curl` and `bsdtar` for downloads and RAR5 extraction.

**Read first:** `docs/HANDOVER.md` (sections 4, 7, 8) and `docs/superpowers/specs/2026-11-13-mir2-web-design.md` (sections 4, 7, 10, 11).

---

## Deviations from the spec (accepted or minor)

| Spec says | Plan does | Why |
|---|---|---|
| pnpm workspaces | npm workspaces | pnpm is not installed (HANDOVER section 10) |
| 800×600 render texture, scaled by an integer | 800×600 canvas, CSS size × integer, `image-rendering: pixelated` | Same output, less code |
| Asset check: sample frames pixel-equal to Crystal LibraryEditor output | Hand-built byte tests + synthetic encoder round trip + visual check | Crystal LibraryEditor is a Windows .NET tool; we cannot run it here |
| ESLint in tooling | Deferred to M1 | Not needed to settle M0 risks |
| Sounds to `.ogg` | Not in M0 | M0 scope is art and maps only |

## Facts this plan depends on (verified 2026-11-13)

- `.wzx`: 48-byte header, then `int32` LE offsets. File sizes prove it: `hum.wzx` 57,648 = 48 + 4 × 14,400. Crystal `WeMadeLibrary.cs:112-155` (type 1 → default branch, reads 48 bytes).
- `.wzl` frame at `offset`: `u8 format` (5 = 16-bit), 3 bytes pad, `i16 w, h, offX, offY`, `i32 compressedSize`; zlib data at `offset + 16`. Rows bottom-up, stride `((w*bpp+31)>>5)*4`. Crystal `WeMadeLibrary.cs:313-471`.
- Palette: 256 entries at `WeMadeLibrary.cs:77`. Only index 0 is pure black. Mir uses colour-key black: an output pixel with RGB = 0,0,0 is transparent.
- Shanda names mix case: `Tiles.wzl`, `Objects.wzx` with `objects.wzl`, `Prguse.wzl`. Always match names without case.
- Expected frame counts (from `.wzx` sizes in `docs/research/shanda-rar-file-list.txt`): tiles 31775, smtiles 1276, objects 9999, objects4 10062, hum 14400, mon3 3690, prguse 1786, prguse2 761, prguse3 766, chrsel 618.
- Map 0 (Bichon), region centre (289, 618): only `btArea` 0 → `objects`; has doors, 4 animated and blended cells. Region (327, 272): `btArea` 0 and 3 → `objects4`.
- Front objects (`PlayScn.pas:1140-1245`):
  - Pass 1, all rows: a frame of exactly 48×32 is drawn at the cell `(x*48, y*32)`.
  - Pass 2, row by row (top to bottom, rows down to `+LONGHEIGHT_IMAGE = 35`): not blended and not 48×32 → bottom-aligned `(x*48, (y+1)*32 - h)`; blended → additive at `(x*48 + offX - 2, y*32 + offY - 68)`.
- UI frames for the R1 check (Delphi client, `CUSTOMLIBFILE = 0`): login background `ChrSel[22]` (`IntroScn.pas:886`); character select background `Prguse[65]` (`IntroScn.pas:1471`); bottom bar 800×600 `Prguse[1]` (`FState.pas:13`, `BOTTOMBOARD800 = 1`).
- Monster library: `appr < 1000` → unit `appr div 10` → `Mon{unit+1}`; unit 80 → `Dragon`, unit 90 → `Effect` (`MShare.pas:824-840`).
- `objects` mismatch: in `Legend of mir/data/`, `objects.wzl` (16,229,510 bytes, 2023) does not match `Objects.wzx` (2021); 5823 of 9999 frames fail to decode. The `Legend of mirt/data/` pair (30,286,239 bytes, both 2020-01-19) decodes 8359 frames, 1640 empty, 0 errors. `LIBRARY_PREFIX_OVERRIDES` in `archive.ts` takes `objects` from the mirt folder.

## File structure

```
mir2-web/
├── LICENSE                                   GPL-3.0 text
├── package.json                              npm workspaces root + scripts
├── tsconfig.base.json, tsconfig.json         strict TS, noEmit
├── vitest.config.ts                          one config, tests in packages/*/src/**/*.test.ts
├── playwright.config.ts                      system Chrome, Vite dev server
├── e2e/m0.spec.ts                            smoke test + screenshots to /tmp/mir2-m0-shots
├── packages/
│   ├── shared/src/
│   │   ├── map/mapFile.ts (+ .test.ts)       parseMap(bytes) → MirMap
│   │   ├── assets/atlasFormat.ts (+ .test.ts) manifest type, .idx encode/decode
│   │   └── assets/m0Libraries.ts             M0 library and map lists
│   ├── assets/
│   │   ├── scripts/genPalette.ts             writes src/palette.ts from Crystal source
│   │   └── src/
│   │       ├── paths.ts                      all on-disk locations
│   │       ├── palette.ts (+ .test.ts)       generated 256-colour palette
│   │       ├── wzx.ts (+ .test.ts)           readWzx(bytes)
│   │       ├── wzl.ts (+ .test.ts)           decodeWzlFrame(wzl, offset)
│   │       ├── library.ts (+ .test.ts)       openLibrary(dir, name)
│   │       ├── packer.ts (+ .test.ts)        shelf packer
│   │       ├── atlasWriter.ts (+ .test.ts)   writeLibraryAtlas(lib, outRoot, blend)
│   │       ├── assetCheck.ts (+ .test.ts)    checkLibraryDir(dir)
│   │       ├── archive.ts (+ .test.ts)       matchArchiveEntries(entries, libs)
│   │       ├── fetchSources.ts               CLI: download + extract
│   │       ├── convert.ts                    CLI: libraries → atlases, maps → public
│   │       ├── checkAssets.ts                CLI: check all converted libraries
│   │       └── testing/encodeWzl.ts, testing/fakeLibrary.ts   test helpers
│   └── client/
│       ├── index.html, vite.config.ts, package.json
│       └── src/
│           ├── main.ts                       app setup, view switch, ready flag
│           ├── assets/libLoader.ts           manifest + chunk → Pixi textures
│           ├── map/cellLayers.ts (+ .test.ts) pure Delphi draw rules for one cell
│           ├── actor/frames.ts (+ .test.ts)  HA / MA10 tables, frame index
│           └── viewer/libBrowser.ts, mapView.ts, actorView.ts
└── docs/notes/m0-ui-check.md                 R1 decision
```

Generated and downloaded data never goes into git:
`packages/assets/source/` (RAR, extracted files, GeeM2 maps) and `packages/client/public/assets/` (atlases). `.gitignore` already has both.

---

### Task 1: Scaffold the workspace

**Files:**
- Create: `package.json`, `tsconfig.base.json`, `tsconfig.json`, `vitest.config.ts`, `LICENSE`
- Create: `packages/shared/package.json`, `packages/assets/package.json`, `packages/client/package.json`
- Modify: `.gitignore`

- [ ] **Step 1: Write root `package.json`**

```json
{
  "name": "mir2-web",
  "private": true,
  "license": "GPL-3.0-only",
  "type": "module",
  "workspaces": ["packages/*"],
  "engines": { "node": ">=22" },
  "scripts": {
    "test": "vitest run",
    "typecheck": "tsc -p tsconfig.json",
    "assets:fetch": "npm run fetch -w @mir2/assets --",
    "assets:convert": "npm run convert -w @mir2/assets --",
    "assets:check": "npm run check -w @mir2/assets --",
    "dev": "npm run dev -w @mir2/client",
    "e2e": "playwright test"
  },
  "devDependencies": {
    "@playwright/test": "^1.64.1",
    "@types/node": "^24",
    "@types/pngjs": "^6.0.5",
    "pngjs": "^7.0.0",
    "tsx": "^4",
    "typescript": "5.8.3",
    "vitest": "^3.2.2"
  }
}
```

- [ ] **Step 2: Write `tsconfig.base.json` and `tsconfig.json`**

`tsconfig.base.json`:

```json
{
  "compilerOptions": {
    "target": "ES2022",
    "module": "ESNext",
    "moduleResolution": "bundler",
    "lib": ["ES2022", "DOM", "DOM.Iterable"],
    "types": ["node"],
    "strict": true,
    "noEmit": true,
    "isolatedModules": true,
    "esModuleInterop": true,
    "skipLibCheck": true,
    "forceConsistentCasingInFileNames": true
  }
}
```

`tsconfig.json`:

```json
{
  "extends": "./tsconfig.base.json",
  "include": [
    "packages/*/src/**/*.ts",
    "packages/*/scripts/**/*.ts",
    "e2e/**/*.ts",
    "*.config.ts"
  ]
}
```

- [ ] **Step 3: Write `vitest.config.ts`**

```ts
import { defineConfig } from 'vitest/config';

export default defineConfig({
  test: {
    include: ['packages/*/src/**/*.test.ts'],
    environment: 'node',
  },
});
```

- [ ] **Step 4: Write the three package manifests**

`packages/shared/package.json`:

```json
{
  "name": "@mir2/shared",
  "version": "0.0.0",
  "private": true,
  "license": "GPL-3.0-only",
  "type": "module",
  "exports": { "./*": "./src/*.ts" }
}
```

`packages/assets/package.json`:

```json
{
  "name": "@mir2/assets",
  "version": "0.0.0",
  "private": true,
  "license": "GPL-3.0-only",
  "type": "module",
  "scripts": {
    "gen-palette": "tsx scripts/genPalette.ts",
    "fetch": "tsx src/fetchSources.ts",
    "convert": "tsx src/convert.ts",
    "check": "tsx src/checkAssets.ts"
  },
  "dependencies": {
    "@mir2/shared": "*",
    "pngjs": "^7.0.0"
  }
}
```

`packages/client/package.json`:

```json
{
  "name": "@mir2/client",
  "version": "0.0.0",
  "private": true,
  "license": "GPL-3.0-only",
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "vite build"
  },
  "dependencies": {
    "@mir2/shared": "*",
    "pixi.js": "^8"
  },
  "devDependencies": {
    "vite": "^6.0.7"
  }
}
```

- [ ] **Step 5: Add GPL-3.0 licence text and extend `.gitignore`**

Run:

```bash
curl -fsSL https://www.gnu.org/licenses/gpl-3.0.txt -o LICENSE
head -3 LICENSE
```

Expected: first line contains `GNU GENERAL PUBLIC LICENSE`.

Append to `.gitignore`:

```
packages/client/dist/
test-results/
playwright-report/
```

- [ ] **Step 6: Install and check the toolchain**

Run:

```bash
npm install
npx vitest run --passWithNoTests
npx tsc --version
```

Expected: install ends without errors; Vitest prints `No test files found, exiting with code 0`; tsc prints `Version 5.8.3`.

- [ ] **Step 7: Commit**

```bash
git add package.json package-lock.json tsconfig.base.json tsconfig.json vitest.config.ts LICENSE .gitignore packages/*/package.json
git commit -m "Scaffold npm workspaces: shared, assets, client"
```

---

### Task 2: Map file reader (`shared`)

**Files:**
- Create: `packages/shared/src/map/mapFile.ts`
- Test: `packages/shared/src/map/mapFile.test.ts`

- [ ] **Step 1: Write the failing test**

```ts
import { describe, expect, it } from 'vitest';
import { MAP_CELL_SIZE, MAP_HEADER_SIZE, parseMap, type MapCell } from './mapFile';

/** Builds a map file. Cells not listed stay zero. Key format: "x,y". */
function buildMap(width: number, height: number, cells: Record<string, Partial<MapCell>> = {}): Uint8Array {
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

describe('parseMap', () => {
  it('reads width and height from the header', () => {
    const map = parseMap(buildMap(3, 2));
    expect(map.width).toBe(3);
    expect(map.height).toBe(2);
  });

  it('stores cells column-major: offset = 52 + (x * height + y) * 12', () => {
    const bytes = buildMap(3, 2);
    new DataView(bytes.buffer).setUint16(52 + (1 * 2 + 0) * 12, 777, true);
    const map = parseMap(bytes);
    expect(map.cell(1, 0).bkImg).toBe(777);
    expect(map.cell(0, 1).bkImg).toBe(0);
  });

  it('decodes every field of the 12-byte cell record', () => {
    const cell: MapCell = {
      bkImg: 0x8005, midImg: 12, frImg: 0x8123, doorIndex: 0x83, doorOffset: 0x82,
      aniFrame: 0x84, aniTick: 2, area: 3, light: 9,
    };
    const map = parseMap(buildMap(4, 5, { '2,3': cell }));
    expect(map.cell(2, 3)).toEqual(cell);
  });

  it('accepts a DataView over a sub-array (non-zero byteOffset)', () => {
    const inner = buildMap(2, 2, { '1,1': { midImg: 5 } });
    const outer = new Uint8Array(inner.length + 7);
    outer.set(inner, 7);
    expect(parseMap(outer.subarray(7)).cell(1, 1).midImg).toBe(5);
  });

  it('throws when the file is shorter than the header says', () => {
    const bytes = buildMap(3, 3).subarray(0, 52 + 8 * 12);
    expect(() => parseMap(bytes)).toThrow(/map size/);
  });

  it('throws for a cell outside the map', () => {
    const map = parseMap(buildMap(2, 2));
    expect(() => map.cell(2, 0)).toThrow(RangeError);
    expect(() => map.cell(0, -1)).toThrow(RangeError);
  });
});
```

- [ ] **Step 2: Run the test to see it fail**

Run: `npx vitest run packages/shared/src/map/mapFile.test.ts`
Expected: FAIL, `Failed to resolve import "./mapFile"`.

- [ ] **Step 3: Write the implementation**

```ts
// Mir 2 .map file reader.
// Layout: MirClient/MapUnit.pas:25-48, M2Server/Envir.pas:17-35 and 936-975.
// Header 52 bytes: u16 width, u16 height, then title/date/reserved (not used).
// Cells: 12 bytes each, column-major.

export const MAP_HEADER_SIZE = 52;
export const MAP_CELL_SIZE = 12;

export interface MapCell {
  bkImg: number;      // wBkImg; bit 0x8000 = blocked (Envir.pas)
  midImg: number;     // wMidImg
  frImg: number;      // wFrImg; bit 0x8000 = blocked
  doorIndex: number;  // btDoorIndex; bit 0x80 = door, id = & 0x7F
  doorOffset: number; // btDoorOffset; bit 0x80 = open
  aniFrame: number;   // btAniFrame; bit 0x80 = blend
  aniTick: number;    // btAniTick
  area: number;       // btArea: objects library number
  light: number;      // btLight
}

export interface MirMap {
  readonly width: number;
  readonly height: number;
  cell(x: number, y: number): MapCell;
}

export function parseMap(bytes: Uint8Array): MirMap {
  if (bytes.length < MAP_HEADER_SIZE) {
    throw new Error(`map size ${bytes.length} is smaller than the ${MAP_HEADER_SIZE}-byte header`);
  }
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const width = view.getUint16(0, true);
  const height = view.getUint16(2, true);
  const expected = MAP_HEADER_SIZE + width * height * MAP_CELL_SIZE;
  if (bytes.length < expected) {
    throw new Error(`map size ${bytes.length} < ${expected} expected for ${width}x${height}`);
  }
  return {
    width,
    height,
    cell(x: number, y: number): MapCell {
      if (x < 0 || y < 0 || x >= width || y >= height) {
        throw new RangeError(`cell (${x},${y}) is outside ${width}x${height}`);
      }
      const o = MAP_HEADER_SIZE + (x * height + y) * MAP_CELL_SIZE;
      return {
        bkImg: view.getUint16(o, true),
        midImg: view.getUint16(o + 2, true),
        frImg: view.getUint16(o + 4, true),
        doorIndex: view.getUint8(o + 6),
        doorOffset: view.getUint8(o + 7),
        aniFrame: view.getUint8(o + 8),
        aniTick: view.getUint8(o + 9),
        area: view.getUint8(o + 10),
        light: view.getUint8(o + 11),
      };
    },
  };
}
```

- [ ] **Step 4: Run the test to see it pass**

Run: `npx vitest run packages/shared/src/map/mapFile.test.ts`
Expected: PASS, 6 tests.

- [ ] **Step 5: Commit**

```bash
git add packages/shared/src/map
git commit -m "shared: add .map file reader (column-major 12-byte cells)"
```

---

### Task 3: Atlas index format (`shared`)

**Files:**
- Create: `packages/shared/src/assets/atlasFormat.ts`, `packages/shared/src/assets/m0Libraries.ts`
- Test: `packages/shared/src/assets/atlasFormat.test.ts`

- [ ] **Step 1: Write the failing test**

```ts
import { describe, expect, it } from 'vitest';
import { decodeAtlasIndex, EMPTY_ENTRY, EMPTY_PAGE, encodeAtlasIndex, type AtlasIndex } from './atlasFormat';

const sample: AtlasIndex = {
  pageCount: 2,
  entries: [
    { page: 0, x: 0, y: 0, w: 96, h: 64, offX: 0, offY: 0 },
    { ...EMPTY_ENTRY },
    { page: 1, x: 2047, y: 1, w: 3000, h: 5, offX: -32768, offY: 32767 },
  ],
};

describe('atlas index', () => {
  it('round-trips entries, including empty entries and signed offsets', () => {
    expect(decodeAtlasIndex(encodeAtlasIndex(sample))).toEqual(sample);
  });

  it('writes header "MIDX", version 1, frame count, page count; 14 bytes per entry', () => {
    const bytes = encodeAtlasIndex(sample);
    expect(String.fromCharCode(...bytes.subarray(0, 4))).toBe('MIDX');
    const v = new DataView(bytes.buffer);
    expect(v.getUint32(4, true)).toBe(1);
    expect(v.getUint32(8, true)).toBe(3);
    expect(v.getUint16(12, true)).toBe(2);
    expect(bytes.length).toBe(14 + 3 * 14);
    expect(v.getUint16(14 + 14, true)).toBe(EMPTY_PAGE);
  });

  it('decodes from a sub-array with a non-zero byteOffset', () => {
    const inner = encodeAtlasIndex(sample);
    const outer = new Uint8Array(inner.length + 3);
    outer.set(inner, 3);
    expect(decodeAtlasIndex(outer.subarray(3))).toEqual(sample);
  });

  it('rejects bad magic and wrong length', () => {
    const bytes = encodeAtlasIndex(sample);
    const badMagic = bytes.slice();
    badMagic[0] = 0;
    expect(() => decodeAtlasIndex(badMagic)).toThrow(/magic/);
    expect(() => decodeAtlasIndex(bytes.subarray(0, bytes.length - 1))).toThrow(/length/);
  });
});
```

- [ ] **Step 2: Run the test to see it fail**

Run: `npx vitest run packages/shared/src/assets/atlasFormat.test.ts`
Expected: FAIL, `Failed to resolve import "./atlasFormat"`.

- [ ] **Step 3: Write the implementation**

`packages/shared/src/assets/atlasFormat.ts`:

```ts
// Atlas output format. Written by packages/assets, read by packages/client.
// Per library directory: manifest.json, and per chunk of `chunkSize` frames:
// c<k>.idx + c<k>_p<n>.png. Chunk k holds frames [k*chunkSize, (k+1)*chunkSize).
//
// .idx (little-endian): "MIDX", u32 version = 1, u32 frameCount, u16 pageCount,
// then per frame 14 bytes: u16 page (0xFFFF = empty), u16 x, u16 y, u16 w, u16 h,
// i16 offX, i16 offY.

export type BlendMode = 'normal' | 'add';

export interface LibraryManifest {
  name: string;
  frameCount: number;
  chunkSize: number;
  blend: BlendMode;
  chunks: { idx: string; pages: string[] }[];
}

export interface AtlasEntry {
  page: number;
  x: number;
  y: number;
  w: number;
  h: number;
  offX: number;
  offY: number;
}

export interface AtlasIndex {
  pageCount: number;
  entries: AtlasEntry[];
}

export const ATLAS_INDEX_VERSION = 1;
export const EMPTY_PAGE = 0xffff;
export const EMPTY_ENTRY: Readonly<AtlasEntry> = Object.freeze({
  page: EMPTY_PAGE, x: 0, y: 0, w: 0, h: 0, offX: 0, offY: 0,
});

const MAGIC = [0x4d, 0x49, 0x44, 0x58]; // "MIDX"
const HEADER_SIZE = 14;
const ENTRY_SIZE = 14;

export function encodeAtlasIndex(index: AtlasIndex): Uint8Array {
  const bytes = new Uint8Array(HEADER_SIZE + index.entries.length * ENTRY_SIZE);
  const v = new DataView(bytes.buffer);
  bytes.set(MAGIC, 0);
  v.setUint32(4, ATLAS_INDEX_VERSION, true);
  v.setUint32(8, index.entries.length, true);
  v.setUint16(12, index.pageCount, true);
  index.entries.forEach((e, i) => {
    const o = HEADER_SIZE + i * ENTRY_SIZE;
    v.setUint16(o, e.page, true);
    v.setUint16(o + 2, e.x, true);
    v.setUint16(o + 4, e.y, true);
    v.setUint16(o + 6, e.w, true);
    v.setUint16(o + 8, e.h, true);
    v.setInt16(o + 10, e.offX, true);
    v.setInt16(o + 12, e.offY, true);
  });
  return bytes;
}

export function decodeAtlasIndex(bytes: Uint8Array): AtlasIndex {
  if (bytes.length < HEADER_SIZE) throw new Error(`atlas index length ${bytes.length} is too short`);
  if (!MAGIC.every((b, i) => bytes[i] === b)) throw new Error('atlas index has bad magic');
  const v = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const version = v.getUint32(4, true);
  if (version !== ATLAS_INDEX_VERSION) throw new Error(`atlas index version ${version} is not supported`);
  const count = v.getUint32(8, true);
  const pageCount = v.getUint16(12, true);
  if (bytes.length !== HEADER_SIZE + count * ENTRY_SIZE) {
    throw new Error(`atlas index length ${bytes.length} does not match ${count} entries`);
  }
  const entries: AtlasEntry[] = [];
  for (let i = 0; i < count; i++) {
    const o = HEADER_SIZE + i * ENTRY_SIZE;
    entries.push({
      page: v.getUint16(o, true),
      x: v.getUint16(o + 2, true),
      y: v.getUint16(o + 4, true),
      w: v.getUint16(o + 6, true),
      h: v.getUint16(o + 8, true),
      offX: v.getInt16(o + 10, true),
      offY: v.getInt16(o + 12, true),
    });
  }
  return { pageCount, entries };
}
```

`packages/shared/src/assets/m0Libraries.ts`:

```ts
// Libraries and maps converted in milestone M0.
// Map 0 region (289,618) uses only btArea 0 -> objects.
// Map 0 region (327,272) uses btArea 0 and 3 -> objects4 (MShare.pas:788-791: btArea n>0 -> Objects{n+1}).
export const M0_LIBRARIES = [
  'tiles', 'smtiles', 'objects', 'objects4', 'hum', 'mon3', 'prguse', 'prguse2', 'prguse3', 'chrsel',
] as const;

export const M0_MAPS = ['0'] as const;
```

- [ ] **Step 4: Run the test to see it pass**

Run: `npx vitest run packages/shared/src/assets/atlasFormat.test.ts`
Expected: PASS, 4 tests.

- [ ] **Step 5: Commit**

```bash
git add packages/shared/src/assets
git commit -m "shared: add atlas index format and M0 library list"
```

---

### Task 4: Palette generator

**Files:**
- Create: `packages/assets/scripts/genPalette.ts`
- Create (generated): `packages/assets/src/palette.ts`
- Test: `packages/assets/src/palette.test.ts`

- [ ] **Step 1: Write the failing test**

```ts
import { describe, expect, it } from 'vitest';
import { PALETTE } from './palette';

describe('PALETTE', () => {
  it('has 256 opaque ARGB entries', () => {
    expect(PALETTE).toHaveLength(256);
    for (const c of PALETTE) expect(c >>> 24).toBe(0xff);
  });

  it('matches the known first and last entries of WeMadeLibrary.cs:77', () => {
    expect(PALETTE[0]).toBe(0xff000000);
    expect(PALETTE[1]).toBe(0xff800000);
    expect(PALETTE[255]).toBe(0xffffffff);
  });

  it('has pure black only at index 0 (colour key)', () => {
    const black = PALETTE.flatMap((c, i) => ((c & 0xffffff) === 0 ? [i] : []));
    expect(black).toEqual([0]);
  });
});
```

- [ ] **Step 2: Run the test to see it fail**

Run: `npx vitest run packages/assets/src/palette.test.ts`
Expected: FAIL, `Failed to resolve import "./palette"`.

- [ ] **Step 3: Write the generator**

`packages/assets/scripts/genPalette.ts`:

```ts
// Generates src/palette.ts from Crystal's WeMadeLibrary.cs.
// Usage: npm run gen-palette -w @mir2/assets -- <path to WeMadeLibrary.cs>
import { readFileSync, writeFileSync } from 'node:fs';
import path from 'node:path';

const source = process.argv[2];
if (!source) throw new Error('usage: genPalette.ts <path to Crystal LibraryEditor/Graphics/WeMadeLibrary.cs>');

const text = readFileSync(source, 'utf8');
const match = /_palette = new int\[256\] \{([^}]*)\}/.exec(text);
if (!match) throw new Error('palette array not found');
const values = match[1].split(',').map((s) => s.trim()).filter((s) => s.length > 0).map(Number);
if (values.length !== 256) throw new Error(`expected 256 palette values, got ${values.length}`);

const hex = values.map((v) => '0x' + (v >>> 0).toString(16).toUpperCase().padStart(8, '0'));
const rows: string[] = [];
for (let i = 0; i < hex.length; i += 8) rows.push('  ' + hex.slice(i, i + 8).join(', ') + ',');

const out = `// Generated by scripts/genPalette.ts. Do not edit.
// Source: Crystal LibraryEditor/Graphics/WeMadeLibrary.cs:77
// Copyright (c) Suprcode and Crystal contributors, MIT licence (https://github.com/Suprcode/Crystal).
// The fixed 256-colour ARGB palette of WeMade 8-bit images.
export const PALETTE: readonly number[] = [
${rows.join('\n')}
];
`;
const target = path.resolve(import.meta.dirname, '../src/palette.ts');
writeFileSync(target, out);
console.log(`wrote ${target}`);
```

- [ ] **Step 4: Generate the palette and run the test**

Run:

```bash
npm run gen-palette -w @mir2/assets -- /Users/yinyi/tmp/Crystal/LibraryEditor/Graphics/WeMadeLibrary.cs
npx vitest run packages/assets/src/palette.test.ts
```

Expected: `wrote .../packages/assets/src/palette.ts`; then PASS, 3 tests.

- [ ] **Step 5: Commit**

```bash
git add packages/assets/scripts packages/assets/src/palette.ts packages/assets/src/palette.test.ts
git commit -m "assets: generate WeMade 8-bit palette from Crystal (MIT)"
```

---

### Task 5: `.wzx` index reader

**Files:**
- Create: `packages/assets/src/wzx.ts`
- Test: `packages/assets/src/wzx.test.ts`

- [ ] **Step 1: Write the failing test**

```ts
import { describe, expect, it } from 'vitest';
import { readWzx, WZX_HEADER_SIZE } from './wzx';

function buildWzx(offsets: number[], headerCount = offsets.length, trailing = 0): Uint8Array {
  const bytes = new Uint8Array(WZX_HEADER_SIZE + offsets.length * 4 + trailing);
  const v = new DataView(bytes.buffer);
  v.setInt32(44, headerCount, true);
  offsets.forEach((o, i) => v.setInt32(WZX_HEADER_SIZE + i * 4, o, true));
  return bytes;
}

describe('readWzx', () => {
  it('reads int32 offsets after the 48-byte header', () => {
    expect(readWzx(buildWzx([64, 0, 1234567]))).toEqual({ offsets: [64, 0, 1234567], headerCount: 3 });
  });

  it('derives the count from the file length and ignores a partial trailing word', () => {
    expect(readWzx(buildWzx([10, 20], 99, 2))).toEqual({ offsets: [10, 20], headerCount: 99 });
  });

  it('reads an empty library (48-byte file)', () => {
    expect(readWzx(buildWzx([]))).toEqual({ offsets: [], headerCount: 0 });
  });

  it('throws when the file is shorter than the header', () => {
    expect(() => readWzx(new Uint8Array(47))).toThrow(/too short/);
  });
});
```

- [ ] **Step 2: Run the test to see it fail**

Run: `npx vitest run packages/assets/src/wzx.test.ts`
Expected: FAIL, `Failed to resolve import "./wzx"`.

- [ ] **Step 3: Write the implementation**

```ts
// Shanda .wzx index reader.
// Crystal LibraryEditor/Graphics/WeMadeLibrary.cs:112-155: for .wzl (type 1) skip a
// 48-byte header, then read int32 LE offsets while 4 bytes remain.
// Bytes 44-47 seem to hold the frame count; we report it but trust the file length.

export const WZX_HEADER_SIZE = 48;

export interface WzxIndex {
  offsets: number[];
  headerCount: number;
}

export function readWzx(bytes: Uint8Array): WzxIndex {
  if (bytes.length < WZX_HEADER_SIZE) throw new Error(`wzx file is too short: ${bytes.length} bytes`);
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const count = Math.floor((bytes.length - WZX_HEADER_SIZE) / 4);
  const offsets = new Array<number>(count);
  for (let i = 0; i < count; i++) offsets[i] = view.getInt32(WZX_HEADER_SIZE + i * 4, true);
  return { offsets, headerCount: view.getInt32(44, true) };
}
```

- [ ] **Step 4: Run the test to see it pass**

Run: `npx vitest run packages/assets/src/wzx.test.ts`
Expected: PASS, 4 tests.

- [ ] **Step 5: Commit**

```bash
git add packages/assets/src/wzx.ts packages/assets/src/wzx.test.ts
git commit -m "assets: add .wzx index reader"
```

---

### Task 6: `.wzl` frame decoder and test encoder

**Files:**
- Create: `packages/assets/src/testing/encodeWzl.ts`, `packages/assets/src/wzl.ts`
- Test: `packages/assets/src/wzl.test.ts`

- [ ] **Step 1: Write the test helper (synthetic encoder)**

`packages/assets/src/testing/encodeWzl.ts`:

```ts
// Test helper: builds synthetic Shanda .wzl/.wzx files.
// Mirrors the layout read by ../wzl.ts and ../wzx.ts. Only for tests.
import { deflateSync } from 'node:zlib';

export interface TestFrame {
  width: number;
  height: number;
  offX: number;
  offY: number;
  bpp: 8 | 16;
  /** Top-down pixel values, length width*height: palette index (8-bit) or RGB565 (16-bit). */
  pixels: number[];
  /** Write a header with compressedSize 0 and no pixel data. */
  blank?: boolean;
}

export const TEST_WZL_HEADER_SIZE = 64;

/** Rows bottom-up, each row padded to a 4-byte stride. */
export function encodeFramePixels(f: TestFrame): Uint8Array {
  const stride = (((f.width * f.bpp) + 31) >> 5) * 4;
  const raw = new Uint8Array(stride * f.height);
  for (let row = 0; row < f.height; row++) {
    const y = f.height - 1 - row;
    for (let x = 0; x < f.width; x++) {
      const value = f.pixels[y * f.width + x];
      if (f.bpp === 8) {
        raw[row * stride + x] = value;
      } else {
        raw[row * stride + x * 2] = value & 0xff;
        raw[row * stride + x * 2 + 1] = value >> 8;
      }
    }
  }
  return raw;
}

/** `null` frames get offset 0 in the index. */
export function encodeWzl(frames: (TestFrame | null)[]): { wzl: Uint8Array; wzx: Uint8Array } {
  const parts: Uint8Array[] = [new Uint8Array(TEST_WZL_HEADER_SIZE)];
  const offsets: number[] = [];
  let pos = TEST_WZL_HEADER_SIZE;
  for (const f of frames) {
    if (!f) {
      offsets.push(0);
      continue;
    }
    const data = f.blank ? new Uint8Array(0) : deflateSync(encodeFramePixels(f));
    const header = new Uint8Array(16);
    const v = new DataView(header.buffer);
    header[0] = f.bpp === 16 ? 5 : 3;
    v.setInt16(4, f.width, true);
    v.setInt16(6, f.height, true);
    v.setInt16(8, f.offX, true);
    v.setInt16(10, f.offY, true);
    v.setInt32(12, data.length, true);
    offsets.push(pos);
    parts.push(header, data);
    pos += header.length + data.length;
  }
  const wzx = new Uint8Array(48 + offsets.length * 4);
  const xv = new DataView(wzx.buffer);
  xv.setInt32(44, offsets.length, true);
  offsets.forEach((o, i) => xv.setInt32(48 + i * 4, o, true));
  return { wzl: new Uint8Array(Buffer.concat(parts)), wzx };
}
```

- [ ] **Step 2: Write the failing test**

`packages/assets/src/wzl.test.ts`:

```ts
import { deflateSync } from 'node:zlib';
import { describe, expect, it } from 'vitest';
import { PALETTE } from './palette';
import { encodeWzl, TEST_WZL_HEADER_SIZE } from './testing/encodeWzl';
import { decodeWzlFrame } from './wzl';

function rgbaOf(argb: number): number[] {
  return [(argb >>> 16) & 0xff, (argb >>> 8) & 0xff, argb & 0xff, 255];
}
const CLEAR = [0, 0, 0, 0];

describe('decodeWzlFrame', () => {
  it('decodes a hand-built 8-bit frame: bottom-up rows, 4-byte stride, signed offsets', () => {
    // 1x2 image: top pixel = index 1, bottom pixel = index 255. Stride = 4 bytes.
    const raw = Uint8Array.from([255, 0, 0, 0, 1, 0, 0, 0]); // first stored row = bottom row
    const z = deflateSync(raw);
    const file = new Uint8Array(64 + 16 + z.length);
    const v = new DataView(file.buffer);
    file[64] = 3;
    v.setInt16(68, 1, true);
    v.setInt16(70, 2, true);
    v.setInt16(72, -5, true);
    v.setInt16(74, 7, true);
    v.setInt32(76, z.length, true);
    file.set(z, 80);
    const f = decodeWzlFrame(file, 64);
    expect(f).toMatchObject({ width: 1, height: 2, offX: -5, offY: 7 });
    expect(Array.from(f!.rgba)).toEqual([128, 0, 0, 255, 255, 255, 255, 255]);
  });

  it('decodes an 8-bit frame with odd width (row padding) and index 0 as transparent', () => {
    const pixels = [1, 2, 3, 0, 4, 255];
    const { wzl } = encodeWzl([{ width: 3, height: 2, offX: 0, offY: 0, bpp: 8, pixels }]);
    const f = decodeWzlFrame(wzl, TEST_WZL_HEADER_SIZE)!;
    const expected = pixels.flatMap((p) => (p === 0 ? CLEAR : rgbaOf(PALETTE[p])));
    expect(Array.from(f.rgba)).toEqual(expected);
  });

  it('decodes 16-bit RGB565 like Crystal convert16bitTo32bit', () => {
    const { wzl } = encodeWzl([{ width: 3, height: 1, offX: 0, offY: 0, bpp: 16, pixels: [0xf800, 0x07e0, 0x001f] }]);
    const f = decodeWzlFrame(wzl, TEST_WZL_HEADER_SIZE)!;
    expect(Array.from(f.rgba)).toEqual([248, 0, 0, 255, 0, 252, 0, 255, 0, 0, 248, 255]);
  });

  it('makes 16-bit 0x0000 transparent and keeps near-black opaque', () => {
    const { wzl } = encodeWzl([{ width: 3, height: 1, offX: 0, offY: 0, bpp: 16, pixels: [0x0000, 0x0001, 0xffff] }]);
    const f = decodeWzlFrame(wzl, TEST_WZL_HEADER_SIZE)!;
    expect(Array.from(f.rgba)).toEqual([...CLEAR, 0, 0, 8, 255, 248, 252, 248, 255]);
  });

  it('decodes a width that is a multiple of 4 (no padding) in 8-bit and 16-bit', () => {
    const pixels = [1, 2, 3, 4, 5, 6, 7, 8];
    const { wzl, wzx } = encodeWzl([
      { width: 4, height: 2, offX: 0, offY: 0, bpp: 8, pixels },
      { width: 4, height: 2, offX: 0, offY: 0, bpp: 16, pixels: pixels.map((p) => p << 11) },
    ]);
    const second = new DataView(wzx.buffer).getInt32(52, true);
    expect(Array.from(decodeWzlFrame(wzl, TEST_WZL_HEADER_SIZE)!.rgba)).toEqual(pixels.flatMap((p) => rgbaOf(PALETTE[p])));
    expect(Array.from(decodeWzlFrame(wzl, second)!.rgba)).toEqual(pixels.flatMap((p) => [p << 3, 0, 0, 255]));
  });

  it('returns null for offset 0 and for a blank frame (compressedSize 0)', () => {
    const { wzl } = encodeWzl([{ width: 5, height: 5, offX: 0, offY: 0, bpp: 8, pixels: [], blank: true }]);
    expect(decodeWzlFrame(wzl, 0)).toBeNull();
    expect(decodeWzlFrame(wzl, TEST_WZL_HEADER_SIZE)).toBeNull();
  });

  it('throws when the offset or the data is outside the file', () => {
    const { wzl } = encodeWzl([{ width: 2, height: 2, offX: 0, offY: 0, bpp: 8, pixels: [1, 1, 1, 1] }]);
    expect(() => decodeWzlFrame(wzl, wzl.length - 4)).toThrow(/outside/);
    expect(() => decodeWzlFrame(wzl.subarray(0, wzl.length - 2), TEST_WZL_HEADER_SIZE)).toThrow(/outside/);
  });
});
```

- [ ] **Step 3: Run the test to see it fail**

Run: `npx vitest run packages/assets/src/wzl.test.ts`
Expected: FAIL, `Failed to resolve import "./wzl"`.

- [ ] **Step 4: Write the implementation**

`packages/assets/src/wzl.ts`:

```ts
// Shanda .wzl frame decoder.
// Reference: Crystal LibraryEditor/Graphics/WeMadeLibrary.cs (MIT):
//   header 313-363 (type 1), zlib 386-394, pixels 437-471, convert16bitTo32bit 223-229.
// Frame at `offset`: u8 format (5 = 16-bit RGB565, else 8-bit palette), 3 pad bytes,
// i16 width, i16 height, i16 offX, i16 offY, i32 compressedSize; zlib data at offset + 16.
// Rows are bottom-up; each row is padded to a 4-byte stride.
// Mir uses colour-key black: an output pixel with RGB 0,0,0 is transparent.
import { inflateSync } from 'node:zlib';
import { PALETTE } from './palette';

export const WZL_FRAME_HEADER_SIZE = 16;

export interface DecodedFrame {
  width: number;
  height: number;
  offX: number;
  offY: number;
  /** Top-down RGBA, length width*height*4. */
  rgba: Uint8Array;
}

/** Returns null for an empty frame. Throws on data that cannot be decoded. */
export function decodeWzlFrame(wzl: Uint8Array, offset: number): DecodedFrame | null {
  if (offset === 0) return null;
  if (offset < 0 || offset + WZL_FRAME_HEADER_SIZE > wzl.length) {
    throw new Error(`frame header at ${offset} is outside the file (${wzl.length} bytes)`);
  }
  const view = new DataView(wzl.buffer, wzl.byteOffset, wzl.byteLength);
  const is16 = view.getUint8(offset) === 5;
  const width = view.getInt16(offset + 4, true);
  const height = view.getInt16(offset + 6, true);
  const offX = view.getInt16(offset + 8, true);
  const offY = view.getInt16(offset + 10, true);
  const size = view.getInt32(offset + 12, true);
  if (size === 0 || width <= 0 || height <= 0) return null;

  const start = offset + WZL_FRAME_HEADER_SIZE;
  if (size < 0 || start + size > wzl.length) {
    throw new Error(`frame data ${start}+${size} is outside the file (${wzl.length} bytes)`);
  }
  const raw = inflateSync(wzl.subarray(start, start + size));
  const stride = (((width * (is16 ? 16 : 8)) + 31) >> 5) * 4;
  if (raw.length < stride * height) {
    throw new Error(`pixel data ${raw.length} bytes < ${stride * height} for ${width}x${height}`);
  }

  const rgba = new Uint8Array(width * height * 4);
  for (let row = 0; row < height; row++) {
    const y = height - 1 - row;
    const src = row * stride;
    for (let x = 0; x < width; x++) {
      let r: number;
      let g: number;
      let b: number;
      if (is16) {
        const c = raw[src + x * 2] | (raw[src + x * 2 + 1] << 8);
        r = (c & 0xf800) >> 8;
        g = (c & 0x07e0) >> 3;
        b = (c & 0x001f) << 3;
      } else {
        const argb = PALETTE[raw[src + x]];
        r = (argb >>> 16) & 0xff;
        g = (argb >>> 8) & 0xff;
        b = argb & 0xff;
      }
      const d = (y * width + x) * 4;
      rgba[d] = r;
      rgba[d + 1] = g;
      rgba[d + 2] = b;
      rgba[d + 3] = (r | g | b) === 0 ? 0 : 255;
    }
  }
  return { width, height, offX, offY, rgba };
}
```

- [ ] **Step 5: Run the test to see it pass**

Run: `npx vitest run packages/assets/src/wzl.test.ts`
Expected: PASS, 7 tests.

- [ ] **Step 6: Commit**

```bash
git add packages/assets/src/wzl.ts packages/assets/src/wzl.test.ts packages/assets/src/testing/encodeWzl.ts
git commit -m "assets: add .wzl frame decoder (8-bit palette, RGB565, bottom-up, colour key)"
```

---

### Task 7: Library opener (case-insensitive file names)

**Files:**
- Create: `packages/assets/src/library.ts`
- Test: `packages/assets/src/library.test.ts`

- [ ] **Step 1: Write the failing test**

```ts
import { mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { describe, expect, it } from 'vitest';
import { openLibrary } from './library';
import { encodeWzl } from './testing/encodeWzl';

function libDir(): string {
  const dir = mkdtempSync(path.join(tmpdir(), 'mir2-lib-'));
  const { wzl, wzx } = encodeWzl([
    { width: 2, height: 1, offX: 3, offY: -4, bpp: 8, pixels: [1, 2] },
    null,
    { width: 5, height: 5, offX: 0, offY: 0, bpp: 8, pixels: [], blank: true },
  ]);
  // Mixed case on purpose, like Shanda "Objects.wzx" + "objects.wzl".
  writeFileSync(path.join(dir, 'Test.WZL'), wzl);
  writeFileSync(path.join(dir, 'test.Wzx'), wzx);
  return dir;
}

describe('openLibrary', () => {
  it('finds files without case and reports frame kinds', () => {
    const lib = openLibrary(libDir(), 'TEST');
    expect(lib.name).toBe('test');
    expect(lib.frameCount).toBe(3);
    expect(lib.headerCount).toBe(3);
    const first = lib.frame(0);
    expect(first.kind).toBe('frame');
    if (first.kind === 'frame') expect(first.frame).toMatchObject({ width: 2, height: 1, offX: 3, offY: -4 });
    expect(lib.frame(1)).toEqual({ kind: 'empty' });
    expect(lib.frame(2)).toEqual({ kind: 'empty' });
  });

  it('reports a frame that points outside the .wzl as an error, not a throw', () => {
    const dir = libDir();
    const bad = new Uint8Array(52);
    new DataView(bad.buffer).setInt32(48, 999_999, true);
    writeFileSync(path.join(dir, 'test.Wzx'), bad);
    const result = openLibrary(dir, 'test').frame(0);
    expect(result.kind).toBe('error');
  });

  it('throws when a library file is missing', () => {
    expect(() => openLibrary(libDir(), 'nothere')).toThrow(/not found/);
  });
});
```

- [ ] **Step 2: Run the test to see it fail**

Run: `npx vitest run packages/assets/src/library.test.ts`
Expected: FAIL, `Failed to resolve import "./library"`.

- [ ] **Step 3: Write the implementation**

```ts
// Opens a Shanda library (<name>.wzl + <name>.wzx). Shanda file names mix case
// (Tiles.wzl, Objects.wzx with objects.wzl), so names are matched without case.
import { readdirSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { decodeWzlFrame, type DecodedFrame } from './wzl';
import { readWzx } from './wzx';

export type FrameResult =
  | { kind: 'frame'; frame: DecodedFrame }
  | { kind: 'empty' }
  | { kind: 'error'; message: string };

export interface Library {
  /** Lower-case library name, used as the output directory name. */
  name: string;
  frameCount: number;
  headerCount: number;
  frame(index: number): FrameResult;
}

export function findLibraryFile(dir: string, name: string, ext: '.wzl' | '.wzx'): string {
  const wanted = (name + ext).toLowerCase();
  const hit = readdirSync(dir).find((entry) => entry.toLowerCase() === wanted);
  if (!hit) throw new Error(`library file ${name}${ext} not found in ${dir}`);
  return path.join(dir, hit);
}

export function openLibrary(dir: string, name: string): Library {
  const wzl = readFileSync(findLibraryFile(dir, name, '.wzl'));
  const { offsets, headerCount } = readWzx(readFileSync(findLibraryFile(dir, name, '.wzx')));
  return {
    name: name.toLowerCase(),
    frameCount: offsets.length,
    headerCount,
    frame(index: number): FrameResult {
      try {
        const frame = decodeWzlFrame(wzl, offsets[index]);
        return frame ? { kind: 'frame', frame } : { kind: 'empty' };
      } catch (err) {
        return { kind: 'error', message: (err as Error).message };
      }
    },
  };
}
```

- [ ] **Step 4: Run the test to see it pass**

Run: `npx vitest run packages/assets/src/library.test.ts`
Expected: PASS, 3 tests.

- [ ] **Step 5: Commit**

```bash
git add packages/assets/src/library.ts packages/assets/src/library.test.ts
git commit -m "assets: open .wzl/.wzx libraries with case-insensitive names"
```

---

### Task 8: Shelf packer

**Files:**
- Create: `packages/assets/src/packer.ts`
- Test: `packages/assets/src/packer.test.ts`

- [ ] **Step 1: Write the failing test**

```ts
import { describe, expect, it } from 'vitest';
import { pack, type PackRect, type PackResult } from './packer';

function expectValid(rects: PackRect[], res: PackResult, pageSize: number): void {
  const byId = new Map(rects.map((r) => [r.id, r]));
  expect(res.placements.map((p) => p.id)).toEqual(rects.map((r) => r.id).sort((a, b) => a - b));
  for (const p of res.placements) {
    const r = byId.get(p.id)!;
    const page = res.pages[p.page];
    expect(p.x + r.w).toBeLessThanOrEqual(page.width);
    expect(p.y + r.h).toBeLessThanOrEqual(page.height);
    expect(page.width).toBeLessThanOrEqual(Math.max(pageSize, r.w));
    expect(page.height).toBeLessThanOrEqual(Math.max(pageSize, r.h));
  }
  const ps = res.placements;
  for (let i = 0; i < ps.length; i++) {
    for (let j = i + 1; j < ps.length; j++) {
      if (ps[i].page !== ps[j].page) continue;
      const a = { ...ps[i], ...byId.get(ps[i].id)! };
      const b = { ...ps[j], ...byId.get(ps[j].id)! };
      const apart = a.x + a.w <= b.x || b.x + b.w <= a.x || a.y + a.h <= b.y || b.y + b.h <= a.y;
      expect(apart, `rects ${a.id} and ${b.id} overlap`).toBe(true);
    }
  }
}

describe('pack', () => {
  it('returns no pages for no rects', () => {
    expect(pack([])).toEqual({ pages: [], placements: [] });
  });

  it('places rects left to right with 1 px padding', () => {
    const res = pack([{ id: 0, w: 10, h: 10 }, { id: 1, w: 10, h: 10 }]);
    expect(res.placements).toEqual([{ id: 0, page: 0, x: 0, y: 0 }, { id: 1, page: 0, x: 11, y: 0 }]);
    expect(res.pages).toEqual([{ width: 21, height: 10 }]);
  });

  it('opens a new shelf, then a new page, when space runs out', () => {
    const rects = [0, 1, 2, 3, 4].map((id) => ({ id, w: 1000, h: 1000 }));
    const res = pack(rects, 2048);
    expect(res.placements.map((p) => [p.page, p.x, p.y])).toEqual([
      [0, 0, 0], [0, 1001, 0], [0, 0, 1001], [0, 1001, 1001], [1, 0, 0],
    ]);
    expect(res.pages).toEqual([{ width: 2001, height: 2001 }, { width: 1000, height: 1000 }]);
  });

  it('gives an oversize rect its own page of exact size', () => {
    const res = pack([{ id: 0, w: 3000, h: 10 }, { id: 1, w: 10, h: 10 }], 2048);
    expect(res.placements).toEqual([{ id: 0, page: 0, x: 0, y: 0 }, { id: 1, page: 1, x: 0, y: 0 }]);
    expect(res.pages[0]).toEqual({ width: 3000, height: 10 });
  });

  it('packs many random rects without overlap', () => {
    let seed = 1;
    const rnd = (n: number): number => {
      seed = (seed * 1103515245 + 12345) % 2147483648;
      return seed % n;
    };
    const rects = Array.from({ length: 500 }, (_, id) => ({ id, w: 1 + rnd(200), h: 1 + rnd(150) }));
    const res = pack(rects, 512);
    expect(res.pages.length).toBeGreaterThan(1);
    expectValid(rects, res, 512);
  });
});
```

- [ ] **Step 2: Run the test to see it fail**

Run: `npx vitest run packages/assets/src/packer.test.ts`
Expected: FAIL, `Failed to resolve import "./packer"`.

- [ ] **Step 3: Write the implementation**

```ts
// Shelf packer for atlas pages. Tallest rects first; each shelf fills left to right.
// A rect that does not fit in pageSize (with padding) gets its own page of exact size.
// Page size in the result is the used extent, not pageSize.

export interface PackRect { id: number; w: number; h: number }
export interface Placement { id: number; page: number; x: number; y: number }
export interface PageSize { width: number; height: number }
export interface PackResult { pages: PageSize[]; placements: Placement[] }

export function pack(rects: readonly PackRect[], pageSize = 2048, padding = 1): PackResult {
  const pages: PageSize[] = [];
  const placements: Placement[] = [];
  const sorted = [...rects].sort((a, b) => b.h - a.h || b.w - a.w || a.id - b.id);
  let page = -1;
  let shelfY = 0;
  let shelfH = 0;
  let cursorX = 0;

  for (const r of sorted) {
    if (r.w + padding > pageSize || r.h + padding > pageSize) {
      pages.push({ width: r.w, height: r.h });
      placements.push({ id: r.id, page: pages.length - 1, x: 0, y: 0 });
      continue;
    }
    if (page >= 0 && cursorX + r.w + padding > pageSize) {
      shelfY += shelfH;
      cursorX = 0;
      shelfH = 0;
    }
    if (page < 0 || shelfY + r.h + padding > pageSize) {
      page = pages.length;
      pages.push({ width: 0, height: 0 });
      shelfY = 0;
      shelfH = 0;
      cursorX = 0;
    }
    placements.push({ id: r.id, page, x: cursorX, y: shelfY });
    const p = pages[page];
    p.width = Math.max(p.width, cursorX + r.w);
    p.height = Math.max(p.height, shelfY + r.h);
    cursorX += r.w + padding;
    shelfH = Math.max(shelfH, r.h + padding);
  }

  placements.sort((a, b) => a.id - b.id);
  return { pages, placements };
}
```

- [ ] **Step 4: Run the test to see it pass**

Run: `npx vitest run packages/assets/src/packer.test.ts`
Expected: PASS, 5 tests.

- [ ] **Step 5: Commit**

```bash
git add packages/assets/src/packer.ts packages/assets/src/packer.test.ts
git commit -m "assets: add shelf packer for atlas pages"
```

---

### Task 9: Atlas writer

**Files:**
- Create: `packages/assets/src/testing/fakeLibrary.ts`, `packages/assets/src/atlasWriter.ts`
- Test: `packages/assets/src/atlasWriter.test.ts`

- [ ] **Step 1: Write the test helper**

`packages/assets/src/testing/fakeLibrary.ts`:

```ts
// Test helper: an in-memory Library.
import type { FrameResult, Library } from '../library';
import type { DecodedFrame } from '../wzl';

export function solidFrame(width: number, height: number, offX: number, offY: number, rgba: [number, number, number, number]): DecodedFrame {
  const data = new Uint8Array(width * height * 4);
  for (let i = 0; i < width * height; i++) data.set(rgba, i * 4);
  return { width, height, offX, offY, rgba: data };
}

export function fakeLibrary(name: string, frames: FrameResult[]): Library {
  return { name, frameCount: frames.length, headerCount: frames.length, frame: (i) => frames[i] };
}
```

- [ ] **Step 2: Write the failing test**

`packages/assets/src/atlasWriter.test.ts`:

```ts
import { mkdtempSync, readFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { PNG } from 'pngjs';
import { describe, expect, it } from 'vitest';
import { decodeAtlasIndex, EMPTY_PAGE, type LibraryManifest } from '@mir2/shared/assets/atlasFormat';
import { CHUNK_SIZE, writeLibraryAtlas } from './atlasWriter';
import type { FrameResult } from './library';
import { fakeLibrary, solidFrame } from './testing/fakeLibrary';

function frames(count: number): FrameResult[] {
  return Array.from({ length: count }, (_, i): FrameResult => {
    if (i === 1) return { kind: 'empty' };
    if (i === 2) return { kind: 'error', message: 'broken' };
    return { kind: 'frame', frame: solidFrame((i % 7) + 1, (i % 5) + 1, i, -i, [i % 256, 10, 20, 255]) };
  });
}

function pixel(png: PNG, x: number, y: number): number[] {
  const o = (y * png.width + x) * 4;
  return Array.from(png.data.subarray(o, o + 4));
}

describe('writeLibraryAtlas', () => {
  const out = mkdtempSync(path.join(tmpdir(), 'mir2-atlas-'));
  const report = writeLibraryAtlas(fakeLibrary('fake', frames(1203)), out, 'add');
  const dir = path.join(out, 'fake');
  const manifest = JSON.parse(readFileSync(path.join(dir, 'manifest.json'), 'utf8')) as LibraryManifest;

  it('reports decoded, empty and error frames', () => {
    expect(report).toMatchObject({ name: 'fake', frameCount: 1203, headerCount: 1203, decoded: 1201, empty: 1 });
    expect(report.errors).toEqual([{ index: 2, message: 'broken' }]);
    expect(JSON.parse(readFileSync(path.join(dir, 'report.json'), 'utf8'))).toEqual(report);
  });

  it('writes a manifest with chunks of 1000 frames', () => {
    expect(CHUNK_SIZE).toBe(1000);
    expect(manifest).toMatchObject({ name: 'fake', frameCount: 1203, chunkSize: 1000, blend: 'add' });
    expect(manifest.chunks.map((c) => c.idx)).toEqual(['c0.idx', 'c1.idx']);
  });

  it('writes index entries that point at the right pixels', () => {
    for (const frameIndex of [0, 999, 1000, 1202]) {
      const c = Math.floor(frameIndex / CHUNK_SIZE);
      const index = decodeAtlasIndex(readFileSync(path.join(dir, manifest.chunks[c].idx)));
      const e = index.entries[frameIndex - c * CHUNK_SIZE];
      expect(e).toMatchObject({ w: (frameIndex % 7) + 1, h: (frameIndex % 5) + 1, offX: frameIndex, offY: 0 - frameIndex });
      const png = PNG.sync.read(readFileSync(path.join(dir, manifest.chunks[c].pages[e.page])));
      expect(pixel(png, e.x, e.y)).toEqual([frameIndex % 256, 10, 20, 255]);
      expect(pixel(png, e.x + e.w - 1, e.y + e.h - 1)).toEqual([frameIndex % 256, 10, 20, 255]);
    }
  });

  it('marks empty and error frames with the empty page', () => {
    const index = decodeAtlasIndex(readFileSync(path.join(dir, 'c0.idx')));
    expect(index.entries).toHaveLength(1000);
    expect(index.entries[1].page).toBe(EMPTY_PAGE);
    expect(index.entries[2].page).toBe(EMPTY_PAGE);
    expect(decodeAtlasIndex(readFileSync(path.join(dir, 'c1.idx'))).entries).toHaveLength(203);
  });
});
```

- [ ] **Step 3: Run the test to see it fail**

Run: `npx vitest run packages/assets/src/atlasWriter.test.ts`
Expected: FAIL, `Failed to resolve import "./atlasWriter"`.

- [ ] **Step 4: Write the implementation**

`packages/assets/src/atlasWriter.ts`:

```ts
// Writes one library as PNG atlas pages + .idx per chunk + manifest.json + report.json.
// Format: packages/shared/src/assets/atlasFormat.ts.
import { mkdirSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { PNG } from 'pngjs';
import {
  EMPTY_ENTRY, encodeAtlasIndex, type AtlasEntry, type BlendMode, type LibraryManifest,
} from '@mir2/shared/assets/atlasFormat';
import type { Library } from './library';
import { pack } from './packer';
import type { DecodedFrame } from './wzl';

export const CHUNK_SIZE = 1000;

export interface ConvertReport {
  name: string;
  frameCount: number;
  headerCount: number;
  decoded: number;
  empty: number;
  errors: { index: number; message: string }[];
}

function blit(frame: DecodedFrame, png: PNG, x: number, y: number): void {
  const rowBytes = frame.width * 4;
  for (let row = 0; row < frame.height; row++) {
    png.data.set(frame.rgba.subarray(row * rowBytes, (row + 1) * rowBytes), ((y + row) * png.width + x) * 4);
  }
}

export function writeLibraryAtlas(lib: Library, outRoot: string, blend: BlendMode): ConvertReport {
  const outDir = path.join(outRoot, lib.name);
  mkdirSync(outDir, { recursive: true });
  const report: ConvertReport = {
    name: lib.name, frameCount: lib.frameCount, headerCount: lib.headerCount, decoded: 0, empty: 0, errors: [],
  };
  const manifest: LibraryManifest = { name: lib.name, frameCount: lib.frameCount, chunkSize: CHUNK_SIZE, blend, chunks: [] };

  for (let c = 0; c * CHUNK_SIZE < lib.frameCount; c++) {
    const start = c * CHUNK_SIZE;
    const end = Math.min(start + CHUNK_SIZE, lib.frameCount);
    const frames: (DecodedFrame | null)[] = [];
    for (let i = start; i < end; i++) {
      const result = lib.frame(i);
      if (result.kind === 'frame') {
        frames.push(result.frame);
        report.decoded++;
      } else {
        frames.push(null);
        if (result.kind === 'empty') report.empty++;
        else report.errors.push({ index: i, message: result.message });
      }
    }

    const rects = frames.flatMap((f, k) => (f ? [{ id: k, w: f.width, h: f.height }] : []));
    const { pages, placements } = pack(rects);
    const pngs = pages.map((p) => {
      const png = new PNG({ width: p.width, height: p.height });
      png.data.fill(0);
      return png;
    });
    const entries: AtlasEntry[] = frames.map(() => ({ ...EMPTY_ENTRY }));
    for (const pl of placements) {
      const f = frames[pl.id]!;
      blit(f, pngs[pl.page], pl.x, pl.y);
      entries[pl.id] = { page: pl.page, x: pl.x, y: pl.y, w: f.width, h: f.height, offX: f.offX, offY: f.offY };
    }

    const pageNames = pngs.map((png, p) => {
      const name = `c${c}_p${p}.png`;
      writeFileSync(path.join(outDir, name), PNG.sync.write(png));
      return name;
    });
    const idxName = `c${c}.idx`;
    writeFileSync(path.join(outDir, idxName), encodeAtlasIndex({ pageCount: pages.length, entries }));
    manifest.chunks.push({ idx: idxName, pages: pageNames });
  }

  writeFileSync(path.join(outDir, 'manifest.json'), JSON.stringify(manifest, null, 2));
  writeFileSync(path.join(outDir, 'report.json'), JSON.stringify(report, null, 2));
  return report;
}
```

- [ ] **Step 5: Run the test to see it pass**

Run: `npx vitest run packages/assets/src/atlasWriter.test.ts`
Expected: PASS, 4 tests.

- [ ] **Step 6: Commit**

```bash
git add packages/assets/src/atlasWriter.ts packages/assets/src/atlasWriter.test.ts packages/assets/src/testing/fakeLibrary.ts
git commit -m "assets: write libraries as PNG atlas chunks with binary index"
```

---

### Task 10: Converted-library check

**Files:**
- Create: `packages/assets/src/assetCheck.ts`
- Test: `packages/assets/src/assetCheck.test.ts`

- [ ] **Step 1: Write the failing test**

```ts
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { describe, expect, it } from 'vitest';
import { checkLibraryDir } from './assetCheck';
import { writeLibraryAtlas } from './atlasWriter';
import type { FrameResult } from './library';
import { fakeLibrary, solidFrame } from './testing/fakeLibrary';

function writeFake(results: FrameResult[]): string {
  const out = mkdtempSync(path.join(tmpdir(), 'mir2-check-'));
  writeLibraryAtlas(fakeLibrary('fake', results), out, 'normal');
  return path.join(out, 'fake');
}

const good: FrameResult[] = Array.from({ length: 1500 }, () => ({ kind: 'frame', frame: solidFrame(4, 4, 0, 0, [1, 2, 3, 255]) }));

describe('checkLibraryDir', () => {
  it('passes a correct library', () => {
    expect(checkLibraryDir(writeFake(good))).toEqual({ name: 'fake', frameCount: 1500, problems: [], warnings: [] });
  });

  it('reports decode errors', () => {
    const r = checkLibraryDir(writeFake([...good.slice(0, 3), { kind: 'error', message: 'bad zlib' }]));
    expect(r.problems).toEqual(['1 decode errors, first: #3 bad zlib']);
  });

  it('reports a missing page file', () => {
    const dir = writeFake(good);
    rmSync(path.join(dir, 'c1_p0.png'));
    expect(checkLibraryDir(dir).problems).toEqual(['missing c1_p0.png']);
  });

  it('reports a library with no decoded frame', () => {
    expect(checkLibraryDir(writeFake([{ kind: 'empty' }])).problems).toEqual(['no frame decoded']);
  });
});
```

- [ ] **Step 2: Run the test to see it fail**

Run: `npx vitest run packages/assets/src/assetCheck.test.ts`
Expected: FAIL, `Failed to resolve import "./assetCheck"`.

- [ ] **Step 3: Write the implementation**

```ts
// Checks one converted library directory: decode errors, counts, index and page files.
import { existsSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { decodeAtlasIndex, EMPTY_PAGE, type LibraryManifest } from '@mir2/shared/assets/atlasFormat';
import type { ConvertReport } from './atlasWriter';

export interface LibraryCheck {
  name: string;
  frameCount: number;
  problems: string[];
  warnings: string[];
}

export function checkLibraryDir(dir: string): LibraryCheck {
  const problems: string[] = [];
  const warnings: string[] = [];
  const manifest = JSON.parse(readFileSync(path.join(dir, 'manifest.json'), 'utf8')) as LibraryManifest;
  const report = JSON.parse(readFileSync(path.join(dir, 'report.json'), 'utf8')) as ConvertReport;

  if (report.errors.length > 0) {
    const first = report.errors[0];
    problems.push(`${report.errors.length} decode errors, first: #${first.index} ${first.message}`);
  }
  if (manifest.frameCount !== report.frameCount) {
    problems.push(`manifest frameCount ${manifest.frameCount} != wzx count ${report.frameCount}`);
  }
  if (report.headerCount !== report.frameCount) {
    warnings.push(`wzx header count ${report.headerCount} != count from file length ${report.frameCount}`);
  }
  if (report.frameCount > 0 && report.decoded === 0) problems.push('no frame decoded');

  const expectedChunks = Math.ceil(manifest.frameCount / manifest.chunkSize);
  if (manifest.chunks.length !== expectedChunks) {
    problems.push(`${manifest.chunks.length} chunks, expected ${expectedChunks}`);
  }

  let entryCount = 0;
  manifest.chunks.forEach((chunk, c) => {
    const idxPath = path.join(dir, chunk.idx);
    if (!existsSync(idxPath)) {
      problems.push(`missing ${chunk.idx}`);
      return;
    }
    const index = decodeAtlasIndex(readFileSync(idxPath));
    entryCount += index.entries.length;
    if (index.pageCount !== chunk.pages.length) {
      problems.push(`chunk ${c}: index has ${index.pageCount} pages, manifest lists ${chunk.pages.length}`);
    }
    for (const page of chunk.pages) {
      if (!existsSync(path.join(dir, page))) problems.push(`missing ${page}`);
    }
    index.entries.forEach((e, i) => {
      if (e.page !== EMPTY_PAGE && e.page >= index.pageCount) problems.push(`chunk ${c} entry ${i}: page ${e.page} out of range`);
    });
  });
  if (entryCount !== manifest.frameCount) problems.push(`index entries ${entryCount} != frameCount ${manifest.frameCount}`);

  return { name: manifest.name, frameCount: manifest.frameCount, problems, warnings };
}
```

- [ ] **Step 4: Run the test to see it pass**

Run: `npx vitest run packages/assets/src/assetCheck.test.ts`
Expected: PASS, 4 tests.

- [ ] **Step 5: Commit**

```bash
git add packages/assets/src/assetCheck.ts packages/assets/src/assetCheck.test.ts
git commit -m "assets: add converted-library check"
```

---

### Task 11: Archive name matching and fetch CLI

**Files:**
- Create: `packages/assets/src/paths.ts`, `packages/assets/src/archive.ts`, `packages/assets/src/fetchSources.ts`
- Test: `packages/assets/src/archive.test.ts`

- [ ] **Step 1: Write the failing test**

```ts
import { describe, expect, it } from 'vitest';
import { matchArchiveEntries, SHANDA_DATA_PREFIX } from './archive';

const entries = [
  'Shanda Mir 2/Launcher/Legend.ini',
  `${SHANDA_DATA_PREFIX}Tiles.wzl`,
  `${SHANDA_DATA_PREFIX}Tiles.wzx`,
  `${SHANDA_DATA_PREFIX}objects.wzl`,
  `${SHANDA_DATA_PREFIX}Objects.wzx`,
  `${SHANDA_DATA_PREFIX}objects10.wzl`,
];

describe('matchArchiveEntries', () => {
  it('matches .wzl and .wzx without case and keeps the archive spelling', () => {
    expect(matchArchiveEntries(entries, ['tiles', 'objects'])).toEqual({
      found: [
        `${SHANDA_DATA_PREFIX}Tiles.wzl`, `${SHANDA_DATA_PREFIX}Tiles.wzx`,
        `${SHANDA_DATA_PREFIX}objects.wzl`, `${SHANDA_DATA_PREFIX}Objects.wzx`,
      ],
      missing: [],
    });
  });

  it('lists missing files', () => {
    expect(matchArchiveEntries(entries, ['hum', 'objects10']).missing).toEqual(['hum.wzl', 'hum.wzx', 'objects10.wzx']);
  });
});
```

- [ ] **Step 2: Run the test to see it fail**

Run: `npx vitest run packages/assets/src/archive.test.ts`
Expected: FAIL, `Failed to resolve import "./archive"`.

- [ ] **Step 3: Write `archive.ts` and `paths.ts`**

`packages/assets/src/archive.ts`:

```ts
// Name matching for entries in the Shanda RAR (file names mix case).
export const SHANDA_DATA_PREFIX = 'Shanda Mir 2/Legend of mir/data/';

export function matchArchiveEntries(entries: readonly string[], libs: readonly string[]): { found: string[]; missing: string[] } {
  const byLower = new Map(entries.map((e) => [e.toLowerCase(), e]));
  const found: string[] = [];
  const missing: string[] = [];
  for (const lib of libs) {
    for (const ext of ['.wzl', '.wzx']) {
      const hit = byLower.get((SHANDA_DATA_PREFIX + lib + ext).toLowerCase());
      if (hit) found.push(hit);
      else missing.push(lib + ext);
    }
  }
  return { found, missing };
}
```

`packages/assets/src/paths.ts`:

```ts
// On-disk locations used by the asset CLIs. `source/` is git-ignored.
import path from 'node:path';
import { SHANDA_DATA_PREFIX } from './archive';

export const ASSETS_PKG = path.resolve(import.meta.dirname, '..');
export const REPO_ROOT = path.resolve(ASSETS_PKG, '..', '..');
export const SOURCE_DIR = path.join(ASSETS_PKG, 'source');
export const RAR_PATH = path.join(SOURCE_DIR, 'shanda.rar');
export const RAR_LIST_PATH = path.join(SOURCE_DIR, 'shanda-list.txt');
export const SHANDA_DIR = path.join(SOURCE_DIR, 'shanda');
export const SHANDA_DATA_DIR = path.join(SHANDA_DIR, SHANDA_DATA_PREFIX);
export const GEEM2_MAP_DIR = path.join(SOURCE_DIR, 'geem2', 'Map');
export const PUBLIC_ASSETS = path.join(REPO_ROOT, 'packages', 'client', 'public', 'assets');
```

- [ ] **Step 4: Run the test to see it pass**

Run: `npx vitest run packages/assets/src/archive.test.ts`
Expected: PASS, 2 tests.

- [ ] **Step 5: Write the fetch CLI**

`packages/assets/src/fetchSources.ts`:

```ts
// Downloads the Shanda RAR (resumable), extracts the needed libraries, downloads GeeM2 maps.
// Usage: npm run assets:fetch [-- --libs a,b --maps 0,3]
// The RAR and its contents are untrusted data: we only extract named files with bsdtar
// (it refuses absolute paths and ".."), and we never run anything from them.
import { spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, statSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { parseArgs } from 'node:util';
import { M0_LIBRARIES, M0_MAPS } from '@mir2/shared/assets/m0Libraries';
import { parseMap } from '@mir2/shared/map/mapFile';
import { matchArchiveEntries } from './archive';
import { GEEM2_MAP_DIR, RAR_LIST_PATH, RAR_PATH, SHANDA_DIR, SOURCE_DIR } from './paths';

const RAR_URL = 'https://mirfiles.com/resources/mir2/clients/Shanda/Shanda%20Mir%202.rar';
const RAR_SIZE = 2_375_244_238;
const GEEM2_MAP_URL = 'https://raw.githubusercontent.com/cjlaaa/Mir2-GeeM2/HEAD/Map/';

function run(cmd: string, args: string[]): void {
  const r = spawnSync(cmd, args, { stdio: 'inherit' });
  if (r.error) throw r.error;
  if (r.status !== 0) throw new Error(`${cmd} exited with status ${r.status}`);
}

function capture(cmd: string, args: string[]): string {
  const r = spawnSync(cmd, args, { stdio: ['ignore', 'pipe', 'inherit'], encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 });
  if (r.error) throw r.error;
  if (r.status !== 0) throw new Error(`${cmd} exited with status ${r.status}`);
  return r.stdout;
}

function downloadRar(): void {
  mkdirSync(SOURCE_DIR, { recursive: true });
  if (existsSync(RAR_PATH) && statSync(RAR_PATH).size === RAR_SIZE) {
    console.log('Shanda RAR: present');
    return;
  }
  console.log('Shanda RAR: downloading 2.2 GB (resumable; run again after a break) ...');
  run('curl', ['-L', '--fail', '-C', '-', '-o', RAR_PATH, RAR_URL]);
  const size = statSync(RAR_PATH).size;
  if (size !== RAR_SIZE) throw new Error(`RAR size ${size} != ${RAR_SIZE}. Delete ${RAR_PATH} and run again.`);
}

function listRar(): string[] {
  if (!existsSync(RAR_LIST_PATH)) {
    console.log('Shanda RAR: listing entries ...');
    writeFileSync(RAR_LIST_PATH, capture('bsdtar', ['-tf', RAR_PATH]));
  }
  return readFileSync(RAR_LIST_PATH, 'utf8').split('\n').filter((line) => line.length > 0);
}

function extractLibraries(libs: string[]): void {
  const { found, missing } = matchArchiveEntries(listRar(), libs);
  if (missing.length > 0) throw new Error(`not in the archive: ${missing.join(', ')}`);
  const todo = found.filter((entry) => !existsSync(path.join(SHANDA_DIR, entry)));
  if (todo.length === 0) {
    console.log('Libraries: already extracted');
    return;
  }
  mkdirSync(SHANDA_DIR, { recursive: true });
  console.log(`Libraries: extracting ${todo.length} files ...`);
  run('bsdtar', ['-xf', RAR_PATH, '-C', SHANDA_DIR, ...todo]);
}

function downloadMaps(maps: string[]): void {
  mkdirSync(GEEM2_MAP_DIR, { recursive: true });
  for (const m of maps) {
    const file = path.join(GEEM2_MAP_DIR, `${m}.map`);
    if (!existsSync(file)) run('curl', ['-L', '--fail', '-o', file, GEEM2_MAP_URL + encodeURIComponent(m) + '.map']);
    const map = parseMap(readFileSync(file));
    console.log(`Map ${m}: ${map.width}x${map.height}`);
  }
}

const { values } = parseArgs({ options: { libs: { type: 'string' }, maps: { type: 'string' } } });
const libs = values.libs ? values.libs.split(',') : [...M0_LIBRARIES];
const maps = values.maps ? values.maps.split(',') : [...M0_MAPS];
downloadRar();
extractLibraries(libs);
downloadMaps(maps);
console.log('fetch: done');
```

- [ ] **Step 6: Typecheck**

Run: `npm run typecheck`
Expected: no output, exit code 0.

- [ ] **Step 7: Commit**

```bash
git add packages/assets/src/archive.ts packages/assets/src/archive.test.ts packages/assets/src/paths.ts packages/assets/src/fetchSources.ts
git commit -m "assets: add source fetch CLI (resumable RAR download, case-insensitive extract, GeeM2 maps)"
```

---

### Task 12: Convert and check CLIs

**Files:**
- Create: `packages/assets/src/convert.ts`, `packages/assets/src/checkAssets.ts`

- [ ] **Step 1: Write the convert CLI**

`packages/assets/src/convert.ts`:

```ts
// Converts libraries to atlases and copies maps into the client public folder.
// Usage: npm run assets:convert [-- --libs a,b --maps 0 --out <dir>]
// --out is relative to packages/assets (npm runs workspace scripts there).
import { copyFileSync, mkdirSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { parseArgs } from 'node:util';
import { M0_LIBRARIES, M0_MAPS } from '@mir2/shared/assets/m0Libraries';
import { parseMap } from '@mir2/shared/map/mapFile';
import { writeLibraryAtlas } from './atlasWriter';
import { openLibrary } from './library';
import { GEEM2_MAP_DIR, PUBLIC_ASSETS, SHANDA_DATA_DIR } from './paths';

const { values } = parseArgs({ options: { libs: { type: 'string' }, maps: { type: 'string' }, out: { type: 'string' } } });
const libs = values.libs ? values.libs.split(',') : [...M0_LIBRARIES];
const maps = values.maps ? values.maps.split(',') : [...M0_MAPS];
const out = values.out ? path.resolve(values.out) : PUBLIC_ASSETS;

for (const name of libs) {
  const started = Date.now();
  // Blend 'normal' for all M0 libraries. M4 sets additive libraries after checking the Delphi draw calls.
  const r = writeLibraryAtlas(openLibrary(SHANDA_DATA_DIR, name), path.join(out, 'libs'), 'normal');
  console.log(
    `${r.name.padEnd(10)} ${String(r.frameCount).padStart(6)} frames  ${r.decoded} decoded  ${r.empty} empty  ` +
      `${r.errors.length} errors  (${((Date.now() - started) / 1000).toFixed(1)} s)`,
  );
}

mkdirSync(path.join(out, 'maps'), { recursive: true });
for (const m of maps) {
  const src = path.join(GEEM2_MAP_DIR, `${m}.map`);
  const map = parseMap(readFileSync(src));
  copyFileSync(src, path.join(out, 'maps', `${m}.map`));
  console.log(`map ${m}: ${map.width}x${map.height} copied`);
}
```

- [ ] **Step 2: Write the check CLI**

`packages/assets/src/checkAssets.ts`:

```ts
// Checks every converted library. Exit code 1 if any library has a problem.
// Usage: npm run assets:check [-- --libs a,b --out <dir>]
import { readdirSync } from 'node:fs';
import path from 'node:path';
import { parseArgs } from 'node:util';
import { checkLibraryDir } from './assetCheck';
import { PUBLIC_ASSETS } from './paths';

const { values } = parseArgs({ options: { libs: { type: 'string' }, out: { type: 'string' } } });
const libsDir = path.join(values.out ? path.resolve(values.out) : PUBLIC_ASSETS, 'libs');
const names = values.libs ? values.libs.split(',') : readdirSync(libsDir).sort();

let failed = false;
for (const name of names) {
  const r = checkLibraryDir(path.join(libsDir, name));
  const ok = r.problems.length === 0;
  failed ||= !ok;
  const warn = r.warnings.length > 0 ? `  warn: ${r.warnings.join('; ')}` : '';
  console.log(`${ok ? 'OK  ' : 'FAIL'} ${r.name.padEnd(10)} ${String(r.frameCount).padStart(6)} frames${warn}`);
  for (const p of r.problems) console.log(`     - ${p}`);
}
process.exit(failed ? 1 : 0);
```

- [ ] **Step 3: Typecheck and run all unit tests**

Run:

```bash
npm run typecheck
npm test
```

Expected: typecheck exit 0; Vitest PASS for all test files (mapFile, atlasFormat, palette, wzx, wzl, library, packer, atlasWriter, assetCheck, archive).

- [ ] **Step 4: Commit**

```bash
git add packages/assets/src/convert.ts packages/assets/src/checkAssets.ts
git commit -m "assets: add convert and check CLIs"
```

---

### Task 13: Run the real pipeline

This task downloads 2.2 GB. **Confirm with the user before Step 1.** Run Step 1 in the background; Tasks 14–17 do not need its result to be written (only to be viewed).

Disk need: about 2.4 GB for the RAR, about 100 MB extracted, about 200 MB of atlases.

- [ ] **Step 1: Fetch sources**

Run (background, can take 10–60 minutes):

```bash
npm run assets:fetch
```

Expected: ends with lines like

```
Map 0: 700x700
fetch: done
```

If the download stops, run the same command again; `curl -C -` resumes.

- [ ] **Step 2: Check the extracted files**

Run:

```bash
ls -la "packages/assets/source/shanda/Shanda Mir 2/Legend of mir/data/"
```

Expected: 20 files (`.wzl` + `.wzx` for the 10 M0 libraries), for example `Tiles.wzl` 53168895 bytes and `hum.wzx` 57648 bytes.

- [ ] **Step 3: Convert**

Run:

```bash
npm run assets:convert
```

Expected frame counts (from the `.wzx` sizes) and `0 errors` on every line:

```
tiles       31775 frames ...  0 errors
smtiles      1276 frames ...  0 errors
objects      9999 frames ...  0 errors
objects4    10062 frames ...  0 errors
hum         14400 frames ...  0 errors
mon3         3690 frames ...  0 errors
prguse       1786 frames ...  0 errors
prguse2       761 frames ...  0 errors
prguse3       766 frames ...  0 errors
chrsel        618 frames ...  0 errors
map 0: 700x700 copied
```

If a library has errors (risk R3): stop. Print the first error from `packages/client/public/assets/libs/<lib>/report.json`, compare the frame header bytes with `WeMadeLibrary.cs:313-363`, fix `wzl.ts` with a new failing test first, then convert again.

- [ ] **Step 4: Check**

Run:

```bash
npm run assets:check
```

Expected: 10 lines starting with `OK`, exit code 0. Warnings about `wzx header count` are allowed; write them down for Task 19.

- [ ] **Step 5: Make sure nothing from the art is staged**

Run:

```bash
git status --short
```

Expected: no files under `packages/assets/source/` or `packages/client/public/assets/`. Nothing to commit in this task.

---

### Task 14: Client scaffold, library loader, library browser

**Files:**
- Create: `packages/client/index.html`, `packages/client/vite.config.ts`
- Create: `packages/client/src/main.ts`, `packages/client/src/assets/libLoader.ts`, `packages/client/src/viewer/libBrowser.ts`

The loader and views need Pixi and a browser, so their test is the Playwright smoke test in Task 18. Check each view by hand in this and the next tasks.

- [ ] **Step 1: Write `index.html` and `vite.config.ts`**

`packages/client/index.html`:

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <link rel="icon" href="data:," />
    <title>Mir2 Web - M0 asset check</title>
    <style>
      html, body { margin: 0; background: #111; color: #ddd; font: 12px monospace; }
      #bar { padding: 4px 8px; height: 24px; }
      #bar a { color: #9cf; }
      #stage canvas { display: block; image-rendering: pixelated; }
    </style>
  </head>
  <body>
    <div id="bar"></div>
    <div id="stage"></div>
    <script type="module" src="/src/main.ts"></script>
  </body>
</html>
```

`packages/client/vite.config.ts`:

```ts
import { defineConfig } from 'vite';

export default defineConfig({
  server: { port: 5173, strictPort: true },
});
```

- [ ] **Step 2: Write the library loader**

`packages/client/src/assets/libLoader.ts`:

```ts
// Loads converted libraries (manifest + per-chunk .idx and PNG pages) as Pixi textures.
// A chunk loads on the first request for any of its frames.
import { Assets, Rectangle, Texture } from 'pixi.js';
import { decodeAtlasIndex, EMPTY_PAGE, type LibraryManifest } from '@mir2/shared/assets/atlasFormat';

export interface FrameTexture {
  texture: Texture;
  width: number;
  height: number;
  offX: number;
  offY: number;
}

export class LibraryLoader {
  private readonly manifests = new Map<string, Promise<LibraryManifest>>();
  private readonly chunks = new Map<string, Promise<(FrameTexture | null)[]>>();

  constructor(private readonly baseUrl = '/assets/libs') {}

  manifest(lib: string): Promise<LibraryManifest> {
    let m = this.manifests.get(lib);
    if (!m) {
      m = fetch(`${this.baseUrl}/${lib}/manifest.json`).then((r) => {
        if (!r.ok) throw new Error(`manifest for ${lib}: HTTP ${r.status}`);
        return r.json() as Promise<LibraryManifest>;
      });
      this.manifests.set(lib, m);
    }
    return m;
  }

  /** Returns null for an empty frame or an index outside the library. */
  async frame(lib: string, index: number): Promise<FrameTexture | null> {
    const m = await this.manifest(lib);
    if (index < 0 || index >= m.frameCount) return null;
    const c = Math.floor(index / m.chunkSize);
    const frames = await this.chunk(lib, m, c);
    return frames[index - c * m.chunkSize] ?? null;
  }

  private chunk(lib: string, m: LibraryManifest, c: number): Promise<(FrameTexture | null)[]> {
    const key = `${lib}#${c}`;
    let p = this.chunks.get(key);
    if (!p) {
      p = this.loadChunk(lib, m, c);
      this.chunks.set(key, p);
    }
    return p;
  }

  private async loadChunk(lib: string, m: LibraryManifest, c: number): Promise<(FrameTexture | null)[]> {
    const info = m.chunks[c];
    const url = (file: string): string => `${this.baseUrl}/${lib}/${file}`;
    const [idx, pages] = await Promise.all([
      fetch(url(info.idx)).then(async (r) => {
        if (!r.ok) throw new Error(`${lib}/${info.idx}: HTTP ${r.status}`);
        return new Uint8Array(await r.arrayBuffer());
      }),
      Promise.all(info.pages.map((p) => Assets.load<Texture>(url(p)))),
    ]);
    for (const page of pages) page.source.scaleMode = 'nearest';
    return decodeAtlasIndex(idx).entries.map((e) =>
      e.page === EMPTY_PAGE
        ? null
        : {
            texture: new Texture({ source: pages[e.page].source, frame: new Rectangle(e.x, e.y, e.w, e.h) }),
            width: e.w,
            height: e.h,
            offX: e.offX,
            offY: e.offY,
          },
    );
  }
}
```

- [ ] **Step 3: Write the library browser**

`packages/client/src/viewer/libBrowser.ts`:

```ts
// Library browser: pick a library and a frame. Draws the frame at (400,300) + (offX,offY)
// with a magenta cross at (400,300), or at (0,0) when "top-left" is on (UI frames).
// URL: ?view=lib&lib=prguse&frame=1&anchor=tl
import { Container, Graphics, Sprite, type Application } from 'pixi.js';
import { M0_LIBRARIES } from '@mir2/shared/assets/m0Libraries';
import type { LibraryLoader } from '../assets/libLoader';

export async function showLibBrowser(
  app: Application, loader: LibraryLoader, controls: HTMLElement, params: URLSearchParams,
): Promise<void> {
  const state = {
    lib: params.get('lib') ?? 'prguse',
    frame: Number(params.get('frame') ?? 0),
    topLeft: params.get('anchor') === 'tl',
  };
  controls.innerHTML = `
    <select id="lib">${M0_LIBRARIES.map((l) => `<option${l === state.lib ? ' selected' : ''}>${l}</option>`).join('')}</select>
    <button data-step="-100">-100</button><button data-step="-10">-10</button><button data-step="-1">-1</button>
    <input id="frame" type="number" min="0" style="width:6em" value="${state.frame}">
    <button data-step="1">+1</button><button data-step="10">+10</button><button data-step="100">+100</button>
    <label><input id="tl" type="checkbox"${state.topLeft ? ' checked' : ''}> top-left</label>
    <span id="info"></span>`;
  const libSelect = controls.querySelector<HTMLSelectElement>('#lib')!;
  const frameInput = controls.querySelector<HTMLInputElement>('#frame')!;
  const topLeftBox = controls.querySelector<HTMLInputElement>('#tl')!;
  const info = controls.querySelector<HTMLSpanElement>('#info')!;

  const layer = new Container();
  app.stage.addChild(layer);
  let seq = 0;

  const render = async (): Promise<void> => {
    const mine = ++seq;
    const m = await loader.manifest(state.lib);
    state.frame = Math.min(Math.max(0, Math.trunc(state.frame) || 0), m.frameCount - 1);
    const ft = await loader.frame(state.lib, state.frame);
    if (mine !== seq) return; // a newer request is running
    frameInput.value = String(state.frame);
    for (const child of layer.removeChildren()) child.destroy();
    if (ft) {
      const s = new Sprite(ft.texture);
      s.x = state.topLeft ? 0 : 400 + ft.offX;
      s.y = state.topLeft ? 0 : 300 + ft.offY;
      layer.addChild(s);
    }
    if (!state.topLeft) {
      layer.addChild(new Graphics().moveTo(390, 300).lineTo(410, 300).moveTo(400, 290).lineTo(400, 310).stroke({ color: 0xff00ff, width: 1 }));
    }
    info.textContent = `${state.lib} #${state.frame}/${m.frameCount - 1}  ` +
      (ft ? `${ft.width}x${ft.height} off(${ft.offX},${ft.offY})` : 'empty');
    history.replaceState(null, '', `?view=lib&lib=${state.lib}&frame=${state.frame}${state.topLeft ? '&anchor=tl' : ''}`);
  };

  libSelect.addEventListener('change', () => { state.lib = libSelect.value; state.frame = 0; void render(); });
  frameInput.addEventListener('change', () => { state.frame = Number(frameInput.value); void render(); });
  topLeftBox.addEventListener('change', () => { state.topLeft = topLeftBox.checked; void render(); });
  for (const b of controls.querySelectorAll<HTMLButtonElement>('button[data-step]')) {
    b.addEventListener('click', () => { state.frame += Number(b.dataset.step); void render(); });
  }
  window.addEventListener('keydown', (e) => {
    if (e.target instanceof HTMLInputElement) return;
    if (e.key === 'ArrowRight') { state.frame += 1; void render(); }
    if (e.key === 'ArrowLeft') { state.frame -= 1; void render(); }
  });

  await render();
}
```

- [ ] **Step 4: Write `main.ts`**

`packages/client/src/main.ts`:

```ts
// M0 test page. Views: ?view=lib (default), ?view=map, ?view=actor.
// The game view is 800x600; the canvas is scaled by a whole number with pixelated CSS.
import { Application } from 'pixi.js';
import { LibraryLoader } from './assets/libLoader';
import { showActorView } from './viewer/actorView';
import { showLibBrowser } from './viewer/libBrowser';
import { showMapView } from './viewer/mapView';

export const SCREEN_WIDTH = 800;
export const SCREEN_HEIGHT = 600;

/** Playwright waits for this flag. */
function markReady(): void {
  (window as unknown as { __m0Ready: boolean }).__m0Ready = true;
}

async function main(): Promise<void> {
  const params = new URLSearchParams(location.search);
  const view = params.get('view') ?? 'lib';
  const bar = document.getElementById('bar')!;
  bar.innerHTML = '<a href="?view=lib">library</a> | <a href="?view=map">map</a> | <a href="?view=actor">actor</a> &nbsp; <span id="controls"></span>';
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
  document.getElementById('stage')!.appendChild(app.canvas);

  const loader = new LibraryLoader();
  if (view === 'map') {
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

`main.ts` imports `mapView` and `actorView`, which Tasks 16 and 17 create. Create stubs now so the page runs:

`packages/client/src/viewer/mapView.ts` (replaced in Task 16):

```ts
import type { Application } from 'pixi.js';
import type { LibraryLoader } from '../assets/libLoader';

export interface MapViewOptions { mapUrl: string; centerX: number; centerY: number }

export async function showMapView(_app: Application, _loader: LibraryLoader, _opts: MapViewOptions): Promise<void> {
  throw new Error('map view: not built yet (Task 16)');
}
```

`packages/client/src/viewer/actorView.ts` (replaced in Task 17):

```ts
import type { Application } from 'pixi.js';
import type { LibraryLoader } from '../assets/libLoader';

export async function showActorView(_app: Application, _loader: LibraryLoader): Promise<void> {
  throw new Error('actor view: not built yet (Task 17)');
}
```

- [ ] **Step 5: Typecheck and look at the page**

Run:

```bash
npm run typecheck
npm run dev
```

Open `http://localhost:5273/?view=lib&lib=prguse&frame=1&anchor=tl` (needs Task 13 output).
Expected: the 800×600 bottom bar of the game UI at the top-left, sharp pixels, no console errors. Arrow keys step through frames. `?view=lib&lib=hum&frame=0` shows a standing character with the magenta cross near its feet.

- [ ] **Step 6: Commit**

```bash
git add packages/client
git commit -m "client: add Vite + Pixi test page, library loader and library browser"
```

---

### Task 15: Map cell draw rules (pure)

**Files:**
- Create: `packages/client/src/map/cellLayers.ts`
- Test: `packages/client/src/map/cellLayers.test.ts`

- [ ] **Step 1: Write the failing test**

```ts
import { describe, expect, it } from 'vitest';
import type { MapCell } from '@mir2/shared/map/mapFile';
import { backgroundRef, flatPlacement, frontRef, middleRef, objectLibName, tallPlacement } from './cellLayers';

function cell(c: Partial<MapCell>): MapCell {
  return { bkImg: 0, midImg: 0, frImg: 0, doorIndex: 0, doorOffset: 0, aniFrame: 0, aniTick: 0, area: 0, light: 0, ...c };
}

describe('backgroundRef', () => {
  it('draws Tiles[bk-1] only at even x and even y, ignoring the block bit', () => {
    expect(backgroundRef(2, 4, cell({ bkImg: 0x8000 | 10 }))).toEqual({ lib: 'tiles', index: 9 });
    expect(backgroundRef(3, 4, cell({ bkImg: 10 }))).toBeNull();
    expect(backgroundRef(2, 5, cell({ bkImg: 10 }))).toBeNull();
    expect(backgroundRef(0, 0, cell({ bkImg: 0x8000 }))).toBeNull();
  });
});

describe('middleRef', () => {
  it('draws SmTiles[mid-1]', () => {
    expect(middleRef(cell({ midImg: 7 }))).toEqual({ lib: 'smtiles', index: 6 });
    expect(middleRef(cell({}))).toBeNull();
  });
});

describe('objectLibName', () => {
  it('maps btArea 0 to objects and n to objects{n+1}', () => {
    expect(objectLibName(0)).toBe('objects');
    expect(objectLibName(1)).toBe('objects2');
    expect(objectLibName(3)).toBe('objects4');
  });
});

describe('frontRef', () => {
  it('returns null without a front image', () => {
    expect(frontRef(cell({ frImg: 0x8000 }), 0)).toBeNull();
  });

  it('uses frImg-1 and the btArea library, ignoring the block bit', () => {
    expect(frontRef(cell({ frImg: 0x8000 | 100, area: 3 }), 0)).toEqual({ lib: 'objects4', index: 99, blend: false });
  });

  it('animates: fr += (aniCount mod (ani + ani*tick)) div (1 + tick)', () => {
    const c = cell({ frImg: 100, aniFrame: 4, aniTick: 1 });
    expect([0, 1, 2, 3, 7, 8].map((n) => frontRef(c, n)!.index)).toEqual([99, 99, 100, 100, 102, 99]);
  });

  it('reads the blend bit 0x80 from btAniFrame', () => {
    expect(frontRef(cell({ frImg: 5, aniFrame: 0x80 | 2, aniTick: 0 }), 1)).toEqual({ lib: 'objects', index: 5, blend: true });
  });

  it('adds the door offset only for an open door', () => {
    expect(frontRef(cell({ frImg: 50, doorIndex: 0x81, doorOffset: 0x80 | 3 }), 0)!.index).toBe(52);
    expect(frontRef(cell({ frImg: 50, doorIndex: 0x81, doorOffset: 3 }), 0)!.index).toBe(49);
    expect(frontRef(cell({ frImg: 50, doorIndex: 0x80, doorOffset: 0x80 | 3 }), 0)!.index).toBe(49);
  });
});

describe('placements', () => {
  const flat = { width: 48, height: 32, offX: 5, offY: 6 };
  const tall = { width: 96, height: 200, offX: 10, offY: 20 };

  it('pass 1 draws only 48x32 frames, at the cell', () => {
    expect(flatPlacement(3, 4, flat)).toEqual({ x: 144, y: 128, additive: false });
    expect(flatPlacement(3, 4, tall)).toBeNull();
  });

  it('pass 2 draws other frames bottom-aligned', () => {
    expect(tallPlacement(3, 4, tall, false)).toEqual({ x: 144, y: 160 - 200, additive: false });
    expect(tallPlacement(3, 4, flat, false)).toBeNull();
  });

  it('pass 2 draws blended frames additive at (n + offX - 2, m + offY - 68)', () => {
    expect(tallPlacement(3, 4, tall, true)).toEqual({ x: 144 + 10 - 2, y: 128 + 20 - 68, additive: true });
    expect(tallPlacement(3, 4, flat, true)).toEqual({ x: 144 + 5 - 2, y: 128 + 6 - 68, additive: true });
  });
});
```

- [ ] **Step 2: Run the test to see it fail**

Run: `npx vitest run packages/client/src/map/cellLayers.test.ts`
Expected: FAIL, `Failed to resolve import "./cellLayers"`.

- [ ] **Step 3: Write the implementation**

`packages/client/src/map/cellLayers.ts`:

```ts
// Delphi map draw rules for one cell. World pixel of cell (x, y) top-left = (x*48, y*32)
// (Crystal convention; exact Delphi camera math is an M1 task, risk R4).
import type { MapCell } from '@mir2/shared/map/mapFile';

export const UNIT_X = 48; // Grobal2.pas:45
export const UNIT_Y = 32; // Grobal2.pas:46
export const LONGHEIGHT_IMAGE = 35; // PlayScn.pas:18, extra rows below the screen for tall objects
export const ANI_TICK_MS = 50; // PlayScn.pas:963-966
export const ANI_COUNT_MAX = 100000;

export interface DrawRef { lib: string; index: number }
export interface FrontRef extends DrawRef { blend: boolean }
export interface FrameSize { width: number; height: number; offX: number; offY: number }
export interface FramePlacement { x: number; y: number; additive: boolean }

/** PlayScn.pas:541-594: Tiles at even x and y only; each tile covers 2x2 cells. */
export function backgroundRef(x: number, y: number, cell: MapCell): DrawRef | null {
  if (x % 2 !== 0 || y % 2 !== 0) return null;
  const bk = cell.bkImg & 0x7fff;
  return bk > 0 ? { lib: 'tiles', index: bk - 1 } : null;
}

/** PlayScn.pas:541-594: SmTiles. */
export function middleRef(cell: MapCell): DrawRef | null {
  return cell.midImg > 0 ? { lib: 'smtiles', index: cell.midImg - 1 } : null;
}

/** MShare.pas:783-800 GetObjs: btArea 0 -> Objects, n -> Objects{n+1}. */
export function objectLibName(area: number): string {
  return area === 0 ? 'objects' : `objects${area + 1}`;
}

/** PlayScn.pas:1140-1160 and 1200-1221: front image index with animation and open doors. */
export function frontRef(cell: MapCell, aniCount: number): FrontRef | null {
  let fr = cell.frImg & 0x7fff;
  if (fr === 0) return null;
  let ani = cell.aniFrame;
  const blend = (ani & 0x80) !== 0;
  ani &= 0x7f;
  if (ani > 0) fr += Math.floor((aniCount % (ani + ani * cell.aniTick)) / (1 + cell.aniTick));
  if ((cell.doorOffset & 0x80) !== 0 && (cell.doorIndex & 0x7f) > 0) fr += cell.doorOffset & 0x7f;
  return { lib: objectLibName(cell.area), index: fr - 1, blend };
}

/** PlayScn.pas:1162-1175, pass 1: only 48x32 frames, at the cell (m + UNITY - h = m). */
export function flatPlacement(x: number, y: number, f: FrameSize): FramePlacement | null {
  if (f.width !== UNIT_X || f.height !== UNIT_Y) return null;
  return { x: x * UNIT_X, y: y * UNIT_Y, additive: false };
}

/**
 * PlayScn.pas:1223-1245, pass 2 (row by row):
 * not blended and not 48x32 -> bottom-aligned at (n, m + UNITY - h);
 * blended -> DrawBlend at (n + ax - 2, m + ay - 68).
 */
export function tallPlacement(x: number, y: number, f: FrameSize, blend: boolean): FramePlacement | null {
  if (blend) return { x: x * UNIT_X + f.offX - 2, y: y * UNIT_Y + f.offY - 68, additive: true };
  if (f.width === UNIT_X && f.height === UNIT_Y) return null;
  return { x: x * UNIT_X, y: (y + 1) * UNIT_Y - f.height, additive: false };
}
```

- [ ] **Step 4: Run the test to see it pass**

Run: `npx vitest run packages/client/src/map/cellLayers.test.ts`
Expected: PASS, 11 tests.

- [ ] **Step 5: Commit**

```bash
git add packages/client/src/map
git commit -m "client: port Delphi per-cell map draw rules (tiles, smtiles, front passes)"
```

---

### Task 16: Map view

**Files:**
- Modify (replace stub): `packages/client/src/viewer/mapView.ts`

- [ ] **Step 1: Write the map view**

```ts
// Draws one screen of a map: background tiles, small tiles, front pass 1 (48x32),
// front pass 2 (tall and blended, row by row). Animated front cells update every 50 ms.
import { Container, Sprite, type Application } from 'pixi.js';
import { parseMap, type MapCell } from '@mir2/shared/map/mapFile';
import type { FrameTexture, LibraryLoader } from '../assets/libLoader';
import {
  ANI_COUNT_MAX, ANI_TICK_MS, backgroundRef, flatPlacement, frontRef, LONGHEIGHT_IMAGE, middleRef,
  tallPlacement, UNIT_X, UNIT_Y, type DrawRef, type FramePlacement,
} from '../map/cellLayers';

export interface MapViewOptions { mapUrl: string; centerX: number; centerY: number }

interface FrontSlot { x: number; y: number; cell: MapCell; flat: Sprite; tall: Sprite; shown: number }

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

export async function showMapView(app: Application, loader: LibraryLoader, opts: MapViewOptions): Promise<void> {
  const res = await fetch(opts.mapUrl);
  if (!res.ok) throw new Error(`map ${opts.mapUrl}: HTTP ${res.status}`);
  const map = parseMap(new Uint8Array(await res.arrayBuffer()));

  const cols = Math.ceil(app.screen.width / UNIT_X);
  const rows = Math.ceil(app.screen.height / UNIT_Y);
  const left = opts.centerX - Math.floor(cols / 2);
  const top = opts.centerY - Math.floor(rows / 2);
  const inMap = (x: number, y: number): boolean => x >= 0 && y >= 0 && x < map.width && y < map.height;

  const world = new Container();
  world.x = -left * UNIT_X;
  world.y = -top * UNIT_Y;
  const bgLayer = new Container();
  const midLayer = new Container();
  const flatLayer = new Container();
  const tallLayer = new Container();
  world.addChild(bgLayer, midLayer, flatLayer, tallLayer);
  app.stage.addChild(world);

  // Sprites are added in draw order now; textures arrive later.
  const jobs: Promise<void>[] = [];
  const place = (layer: Container, ref: DrawRef, x: number, y: number): void => {
    const s = new Sprite();
    s.x = x;
    s.y = y;
    layer.addChild(s);
    jobs.push(loader.frame(ref.lib, ref.index).then((ft) => { if (ft) s.texture = ft.texture; }));
  };

  for (let y = top - 2; y < top + rows + 2; y++) {
    for (let x = left - 2; x < left + cols + 2; x++) {
      if (!inMap(x, y)) continue;
      const c = map.cell(x, y);
      const bg = backgroundRef(x, y, c);
      if (bg) place(bgLayer, bg, x * UNIT_X, y * UNIT_Y);
      const mid = middleRef(c);
      if (mid) place(midLayer, mid, x * UNIT_X, y * UNIT_Y);
    }
  }

  const slots: FrontSlot[] = [];
  for (let y = top - 2; y < top + rows + LONGHEIGHT_IMAGE; y++) {
    for (let x = left - 2; x < left + cols + 2; x++) {
      if (!inMap(x, y)) continue;
      const c = map.cell(x, y);
      if ((c.frImg & 0x7fff) === 0) continue;
      const slot: FrontSlot = { x, y, cell: c, flat: new Sprite(), tall: new Sprite(), shown: -1 };
      flatLayer.addChild(slot.flat);
      tallLayer.addChild(slot.tall);
      slots.push(slot);
    }
  }

  const update = async (slot: FrontSlot, aniCount: number): Promise<void> => {
    const ref = frontRef(slot.cell, aniCount);
    if (!ref || ref.index === slot.shown) return;
    slot.shown = ref.index;
    const ft = await loader.frame(ref.lib, ref.index);
    if (slot.shown !== ref.index) return; // a newer frame was requested meanwhile
    apply(slot.flat, ft, ft && flatPlacement(slot.x, slot.y, ft));
    apply(slot.tall, ft, ft && tallPlacement(slot.x, slot.y, ft, ref.blend));
  };

  await Promise.all([...jobs, ...slots.map((s) => update(s, 0))]);

  const animated = slots.filter((s) => (s.cell.aniFrame & 0x7f) > 0);
  let aniCount = 0;
  let elapsed = 0;
  app.ticker.add((ticker) => {
    elapsed += ticker.deltaMS;
    while (elapsed >= ANI_TICK_MS) {
      elapsed -= ANI_TICK_MS;
      aniCount = aniCount >= ANI_COUNT_MAX ? 0 : aniCount + 1;
    }
    for (const s of animated) void update(s, aniCount);
  });
}
```

- [ ] **Step 2: Typecheck and look at the map**

Run: `npm run typecheck`, then `npm run dev` (if not running).

Open `http://localhost:5273/?view=map`.
Expected: Bichon town around (289, 618): ground tiles fill the screen without gaps; buildings stand on the ground, not floating or cut; some lights or fires glow and animate. Then open `?view=map&x=327&y=272`: objects from `objects4` appear. No console errors.

Write down anything that looks shifted (for example, objects 1 cell off from tiles). This is risk R4; record it in Task 19, do not fix it in M0.

- [ ] **Step 3: Commit**

```bash
git add packages/client/src/viewer/mapView.ts
git commit -m "client: add map view with tile, small tile and front object passes"
```

---

### Task 17: Actor frame tables and actor view

**Files:**
- Create: `packages/client/src/actor/frames.ts`
- Test: `packages/client/src/actor/frames.test.ts`
- Modify (replace stub): `packages/client/src/viewer/actorView.ts`

- [ ] **Step 1: Write the failing test**

```ts
import { describe, expect, it } from 'vitest';
import { animationFrame, frameIndex, HA, HUMANFRAME, MA10, monsterLibrary } from './frames';

describe('frameIndex', () => {
  it('is offset + start + dir * (frame + skip) + n', () => {
    expect(frameIndex(HUMANFRAME * 1, HA.walk, 3, 2)).toBe(600 + 64 + 3 * 8 + 2);
    expect(frameIndex(0, HA.stand, 7, 3)).toBe(0 + 7 * 8 + 3);
    expect(frameIndex(0, MA10.walk, 1, 5)).toBe(64 + 8 + 5);
  });
});

describe('tables', () => {
  it('match Actor.pas HA and MA10 values', () => {
    expect(HUMANFRAME).toBe(600);
    expect(HA.stand).toEqual({ start: 0, frame: 4, skip: 4, ftime: 200 });
    expect(HA.die).toEqual({ start: 536, frame: 4, skip: 4, ftime: 120 });
    expect(MA10.death).toEqual({ start: 272, frame: 1, skip: 0, ftime: 0 });
  });
});

describe('animationFrame', () => {
  it('steps every ftime ms and wraps at frame count', () => {
    expect([0, 199, 200, 799, 800].map((t) => animationFrame(HA.stand, t))).toEqual([0, 0, 1, 3, 0]);
    expect(animationFrame(MA10.death, 5000)).toBe(0);
  });
});

describe('monsterLibrary', () => {
  it('maps appr div 10 to Mon{unit+1}, with Dragon and Effect exceptions', () => {
    expect(monsterLibrary(20)).toBe('mon3');
    expect(monsterLibrary(9)).toBe('mon1');
    expect(monsterLibrary(805)).toBe('dragon');
    expect(monsterLibrary(901)).toBe('effect');
  });
});
```

- [ ] **Step 2: Run the test to see it fail**

Run: `npx vitest run packages/client/src/actor/frames.test.ts`
Expected: FAIL, `Failed to resolve import "./frames"`.

- [ ] **Step 3: Write the implementation**

`packages/client/src/actor/frames.ts`:

```ts
// Actor animation tables from MirClient/Actor.pas (lines 15-20 and 76-112).
// Frame index = offset + start + dir * (frame + skip) + n, dir 0..7.

export interface ActionFrames { start: number; frame: number; skip: number; ftime: number }

const a = (start: number, frame: number, skip: number, ftime: number): ActionFrames => ({ start, frame, skip, ftime });

export const HUMANFRAME = 600;

/** Human actions (Actor.pas HA). */
export const HA = {
  stand: a(0, 4, 4, 200),
  walk: a(64, 6, 2, 90),
  run: a(128, 6, 2, 120),
  warMode: a(192, 1, 0, 200),
  hit: a(200, 6, 2, 85),
  heavyHit: a(264, 6, 2, 90),
  bigHit: a(328, 8, 0, 70),
  spell: a(392, 6, 2, 60),
  sitdown: a(456, 2, 0, 300),
  struck: a(472, 3, 5, 70),
  die: a(536, 4, 4, 120),
} as const;

/** Standard monster actions (Actor.pas MA10). */
export const MA10 = {
  stand: a(0, 4, 4, 200),
  walk: a(64, 6, 2, 120),
  attack: a(128, 4, 4, 150),
  struck: a(192, 2, 0, 100),
  die: a(208, 4, 4, 140),
  death: a(272, 1, 0, 0),
} as const;

export function frameIndex(offset: number, action: ActionFrames, dir: number, n: number): number {
  return offset + action.start + dir * (action.frame + action.skip) + n;
}

/** Frame number n inside an action after `elapsedMs` of looping. */
export function animationFrame(action: ActionFrames, elapsedMs: number): number {
  return action.ftime > 0 ? Math.floor(elapsedMs / action.ftime) % action.frame : 0;
}

/** MShare.pas:824-840 GetMonImg, for appr < 1000. */
export function monsterLibrary(appr: number): string {
  const unit = Math.floor(appr / 10);
  if (unit === 80) return 'dragon';
  if (unit === 90) return 'effect';
  return `mon${unit + 1}`;
}
```

- [ ] **Step 4: Run the test to see it pass**

Run: `npx vitest run packages/client/src/actor/frames.test.ts`
Expected: PASS, 4 tests.

- [ ] **Step 5: Write the actor view**

`packages/client/src/viewer/actorView.ts`:

```ts
// Grid of actors: one column per direction (0..7), one row per action.
// Each sprite is drawn at its origin + (offX, offY); a small cross marks the origin.
import { Graphics, Sprite, Text, type Application } from 'pixi.js';
import type { LibraryLoader } from '../assets/libLoader';
import { animationFrame, frameIndex, HA, HUMANFRAME, MA10, monsterLibrary, type ActionFrames } from '../actor/frames';

interface Row { label: string; lib: string; offset: number; action: ActionFrames }

// Monster appearance 20: GetOffset(20) = race 2, pos 0 -> 0 * 360 = 0 (Actor.pas:1015-1060).
const MON_APPR = 20;
const ROWS: Row[] = [
  { label: 'hum dress 0 stand', lib: 'hum', offset: HUMANFRAME * 0, action: HA.stand },
  { label: 'hum dress 0 walk', lib: 'hum', offset: HUMANFRAME * 0, action: HA.walk },
  { label: 'hum dress 1 stand', lib: 'hum', offset: HUMANFRAME * 1, action: HA.stand },
  { label: `mon appr ${MON_APPR} stand`, lib: monsterLibrary(MON_APPR), offset: 0, action: MA10.stand },
  { label: `mon appr ${MON_APPR} walk`, lib: monsterLibrary(MON_APPR), offset: 0, action: MA10.walk },
];

const origin = (row: number, dir: number): { x: number; y: number } => ({ x: 110 + dir * 88, y: 100 + row * 110 });

export async function showActorView(app: Application, loader: LibraryLoader): Promise<void> {
  const cells: { sprite: Sprite; row: Row; r: number; dir: number }[] = [];
  const marks = new Graphics();
  ROWS.forEach((row, r) => {
    const label = new Text({ text: row.label, style: { fill: 0xffffff, fontSize: 11, fontFamily: 'monospace' } });
    label.x = 4;
    label.y = origin(r, 0).y + 6;
    app.stage.addChild(label);
    for (let dir = 0; dir < 8; dir++) {
      const sprite = new Sprite();
      app.stage.addChild(sprite);
      cells.push({ sprite, row, r, dir });
      const o = origin(r, dir);
      marks.moveTo(o.x - 3, o.y).lineTo(o.x + 3, o.y).moveTo(o.x, o.y - 3).lineTo(o.x, o.y + 3);
    }
  });
  app.stage.addChild(marks.stroke({ color: 0xff00ff, width: 1 }));

  let elapsed = 0;
  const update = (): Promise<void[]> =>
    Promise.all(cells.map(async ({ sprite, row, r, dir }) => {
      const ft = await loader.frame(row.lib, frameIndex(row.offset, row.action, dir, animationFrame(row.action, elapsed)));
      if (!ft) {
        sprite.visible = false;
        return;
      }
      const o = origin(r, dir);
      sprite.texture = ft.texture;
      sprite.x = o.x + ft.offX;
      sprite.y = o.y + ft.offY;
      sprite.visible = true;
    }));

  await update();
  app.ticker.add((ticker) => {
    elapsed += ticker.deltaMS;
    void update();
  });
}
```

- [ ] **Step 6: Typecheck and look at the actors**

Run: `npm run typecheck`, then open `http://localhost:5273/?view=actor`.
Expected: 5 rows × 8 directions. Humans breathe (stand) and walk in place, facing the 8 directions in order (0 = up, then clockwise). The monster row shows a `mon3` creature. Feet are near the magenta crosses, not far away. No console errors.

- [ ] **Step 7: Commit**

```bash
git add packages/client/src/actor packages/client/src/viewer/actorView.ts
git commit -m "client: add actor frame tables and actor view (hum, mon3)"
```

---

### Task 18: Playwright smoke test

**Files:**
- Create: `playwright.config.ts`, `e2e/m0.spec.ts`

Playwright uses the installed Google Chrome (`channel: 'chrome'`), so no browser download is needed. Screenshots contain copyrighted art: they go to `/tmp/mir2-m0-shots/`, never into git.

- [ ] **Step 1: Write the config**

`playwright.config.ts`:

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
  webServer: {
    command: 'npm run dev',
    url: 'http://localhost:5273',
    reuseExistingServer: true,
    timeout: 60_000,
  },
});
```

- [ ] **Step 2: Write the smoke test**

`e2e/m0.spec.ts`:

```ts
import { mkdirSync, writeFileSync } from 'node:fs';
import { expect, test } from '@playwright/test';
import { PNG } from 'pngjs';

const SHOTS = '/tmp/mir2-m0-shots';

const PAGES: [name: string, url: string][] = [
  ['map-bichon', '/?view=map'],
  ['map-objects4', '/?view=map&x=327&y=272'],
  ['actors', '/?view=actor'],
  ['ui-login-bg-chrsel-22', '/?view=lib&lib=chrsel&frame=22&anchor=tl'],
  ['ui-select-bg-prguse-65', '/?view=lib&lib=prguse&frame=65&anchor=tl'],
  ['ui-bottom-bar-prguse-1', '/?view=lib&lib=prguse&frame=1&anchor=tl'],
];

for (const [name, url] of PAGES) {
  test(name, async ({ page }) => {
    const errors: string[] = [];
    page.on('pageerror', (e) => errors.push(e.message));
    page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });

    await page.goto(url);
    await page.waitForFunction(() => (window as unknown as { __m0Ready?: boolean }).__m0Ready === true);
    await page.waitForTimeout(500); // let the animation run a few ticks

    const shot = await page.locator('#stage canvas').screenshot();
    mkdirSync(SHOTS, { recursive: true });
    writeFileSync(`${SHOTS}/${name}.png`, shot);

    const png = PNG.sync.read(shot);
    const colours = new Set<number>();
    for (let i = 0; i < png.data.length; i += 4) colours.add(png.data.readUInt32BE(i));
    expect(colours.size, 'canvas should show real art, not a flat colour').toBeGreaterThan(50);
    expect(errors).toEqual([]);
  });
}
```

- [ ] **Step 3: Run it**

Run: `npm run e2e`
Expected: `6 passed`. Files in `/tmp/mir2-m0-shots/`: `map-bichon.png`, `map-objects4.png`, `actors.png`, `ui-login-bg-chrsel-22.png`, `ui-select-bg-prguse-65.png`, `ui-bottom-bar-prguse-1.png`.

- [ ] **Step 4: Run all checks once more**

Run:

```bash
npm run typecheck
npm test
```

Expected: typecheck exit 0; all Vitest files PASS.

- [ ] **Step 5: Commit**

```bash
git add playwright.config.ts e2e
git commit -m "Add Playwright smoke test for M0 views (screenshots to /tmp)"
```

---

### Task 19: UI check (risk R1) and handover update

This task needs the user. The user decides if the Shanda UI art matches 1.76.

**Files:**
- Create: `docs/notes/m0-ui-check.md`
- Modify: `docs/HANDOVER.md` (section 2 status table)

- [ ] **Step 1: Show the screenshots to the user**

Send `/tmp/mir2-m0-shots/*.png` to the user. Ask them to compare with 1.76 screenshots they know (or that they supply):

| Screenshot | Delphi source | What to compare |
|---|---|---|
| `ui-login-bg-chrsel-22.png` | `IntroScn.pas:886` `ChrSel[102-80]` | Login screen background |
| `ui-select-bg-prguse-65.png` | `IntroScn.pas:1471` `Prguse[65]` | Character select background |
| `ui-bottom-bar-prguse-1.png` | `FState.pas:13` `BOTTOMBOARD800 = 1` | In-game bottom bar (HP/MP orbs, belt, buttons) |
| `map-bichon.png`, `map-objects4.png` | `PlayScn.pas` | Ground and buildings look right |
| `actors.png` | `Actor.pas` | Body and monster frames, directions |

Ask: "Does the Shanda UI art match 1.76 well enough (A), or do we take the UI libraries from the WeMade 1.4/1.9 client (B)?"

- [ ] **Step 2: Write `docs/notes/m0-ui-check.md` with the result**

Use this structure; fill each field with what was seen and decided (no art files in the repo):

```markdown
# M0 UI check (risk R1)

Date: <date of the check>
Screenshots: /tmp/mir2-m0-shots/ (not in git; art is Wemade/Actoz/Shanda)

## Results

| Item | Frame | Matches 1.76? | Notes |
|---|---|---|---|
| Login background | chrsel 22 | yes / no | ... |
| Character select background | prguse 65 | yes / no | ... |
| Bottom bar 800×600 | prguse 1 | yes / no | ... |
| Map 0 Bichon | tiles, smtiles, objects | yes / no | ... |
| Map 0 (327,272) | objects4 | yes / no | ... |
| Actors | hum, mon3 | yes / no | ... |

## Conversion report

<paste the output of `npm run assets:check`, including warnings>

## Decision on R1

A: keep Shanda UI libraries.  /  B: use WeMade 1.4/1.9 Prguse*.wil (adds a .wil decoder task to M1).
Chosen: <A or B>, because <reason from the user>.

## Notes for M1

- Map draw offsets that looked wrong (risk R4): <list or "none seen">.
```

- [ ] **Step 3: Update `docs/HANDOVER.md` section 2**

Change the rows: `Implementation plan for M0` → `Done (docs/superpowers/plans/2026-11-13-m0-asset-check.md)`; `Code` → `M0 done: asset pipeline + test page`; `Shanda archive download` → `Done (packages/assets/source/, git-ignored)`. Add a row `Risk R1` → the decision from Step 2.

- [ ] **Step 4: Commit**

```bash
git add docs/notes/m0-ui-check.md docs/HANDOVER.md
git commit -m "M0: record UI check and R1 decision"
```

---

## Done when (M0, spec section 10)

- [ ] `npm test`, `npm run typecheck`, `npm run e2e` all pass.
- [ ] `npm run assets:check`: 10 libraries `OK`, 0 decode errors.
- [ ] Map view, actor view and UI frames look right to the user.
- [ ] R1 decision recorded in `docs/notes/m0-ui-check.md`.
- [ ] No art in git: `git ls-files | grep -iE '\.(png|wzl|wzx|rar)$'` prints nothing.

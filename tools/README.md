# tools/

## gen-assets.mjs — procedural pixel-art generator

Pure Node.js (>= 20, tested on Node 24), **zero external dependencies**. Writes the
whole art pack required by `docs/DATA-CONTRACT.md` §2:

| Output | Count | Details |
| --- | ---: | --- |
| `public/assets/tiles/<terrainId>.png` | 14 | 32×32 RGBA top-down terrain |
| `public/assets/units/<faction>-<family>/<dir>.png` | 252 | 32×48 RGBA chibi soldiers |
| `public/assets/units/contact-sheet.png` | 1 | 1046×2326 review grid, 2× sprites + labels |
| `public/assets/ASSETS.md` | 1 | generated key list + integration notes |

### Usage

```bash
node tools/gen-assets.mjs          # generate / overwrite everything
node tools/gen-assets.mjs --check  # verify existing files are up to date (CI-friendly)
npm run assets                     # npm wrapper for the default generation
```

The script is safe to re-run: it always writes the same bytes for the same source.
`--check` regenerates in memory and compares against disk, exiting `1` if anything is
missing, stale, or hand-edited.

### How it works

1. A tiny raster `Canvas` class (RGBA, set/rect/line/ellipse/polygon/outline/mirror/scale).
2. A hand-written PNG encoder: RGBA8 colour type 6, filter 0 rows, `node:zlib`
   `deflateSync`, CRC32 over each chunk (`IHDR`, `IDAT`, `IEND`).
3. A deterministic `mulberry32` PRNG seeded with FNV-1a hashes of stable strings, so
   terrain speckle, canopy highlights and boulder facets are reproducible forever.
4. A 24-colour terrain palette shared by all 14 tiles; unit sprites add skin, metal,
   leather, wood, horse and clay tones on top of the faction armour palette.
5. Unit pipeline: mount/cape/body/limbs → head + family headgear → family weapon or
   prop → 1px dark outline dilation → (for `left`) exact horizontal mirror.
6. The contact sheet composes the generated sprites at 2× with a 3×5 bitmap font for
   labels; it uses the same in-memory sprites, so it can never drift from the PNGs.

### Adding or changing content

- **Terrain**: add a builder to `TILE_BUILDERS` in `gen-assets.mjs`; re-run. The tile id
  must match the `terrainId` used by `src/data/terrain.ts`.
- **Family**: append to `FAMILIES`; add headgear in `drawHeadgear`, a body branch in
  `drawArmourTorso`/`drawRobeTorso` and a weapon/prop in `drawHeldItem` (or a custom
  body like `drawBeast`). 3 factions × 4 directions are generated automatically;
  update `FAMILY_INFO` for the docs.
- **Palette**: faction colours live in `TEAM`; shared unit tones in `UC`; terrain tones
  in `TL`. Keep `TL` at 24 colours or fewer to stay inside the contract budget.
- Generated files are committed artifacts: never hand-edit them. Change the script and
  regenerate, then run `--check` to confirm the tree is current.

### Review workflow

Open `public/assets/units/contact-sheet.png` (all 252 sprites at 2×, labelled).
Individual tiles and sprites are plain RGBA PNGs, so they can be inspected in any
image viewer or dropped straight onto the map. At 2× zoom the 1px dark outline and
the family weapon silhouettes remain readable.


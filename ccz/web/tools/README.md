# tools/

## gen-assets.mjs — procedural pixel-art generator (Art 2.1)

Pure Node.js (>= 20, tested on Node 24), **zero external dependencies**. Generates
the full art pack for the 64px renderer:

| Output | Count | Details |
| --- | ---: | --- |
| `public/assets/tiles/<key>.png` | 32 | 64×64 RGBA; 14 base + 10 land variants + 8 water frames |
| `public/assets/units/<faction>-<family>/<key>.png` | 504 | 64×80 RGBA; 252 base + 252 idle frames |
| `public/assets/units/contact-sheet.png` | 1 | 1811×2036 labelled review grid |
| `public/assets/preview-battlefield.png` | 1 | 1312×1160 10×8 battlefield mock at 2× |
| `public/assets/ASSETS.md` | 1 | generated key list + integration + art direction |

### Usage

```bash
node tools/gen-assets.mjs          # generate / overwrite everything
node tools/gen-assets.mjs --check  # verify existing files are current (CI-friendly)
npm run assets                     # npm wrapper for default generation
```

The script is safe to re-run: identical source ⇒ byte-identical output. `--check`
regenerates in memory, compares against disk, and exits `1` on missing/stale/hand-
edited files.

### How it works

1. Raster `Canvas`: RGBA set/rect/line/ellipse/polygon/blend/shadeEllipse/outline/
   rimLight/mirrorX/scale/blit — the whole generator is built on this primitive.
2. Hand-written PNG encoder: RGBA8 (colour type 6), filter-0 rows, `node:zlib`
   `deflateSync`, CRC32 per chunk (IHDR/IDAT/IEND).
3. Deterministic `mulberry32` PRNG seeded from FNV-1a hashes of stable keys
   (`tile|<id>|<variant|frame>`, `unit|<faction>|<family>|<facing>|<frame>`),
   plus an order-independent 2D hash for dither. No `Math.random`, no timestamps.
4. Tiles: plain is a flat earth dither + subtle large-scale tone + a handful of tiny
   per-variant stones/blades; grass is uniform 1–4px blade texture with tiny rare
   specks. No large bush/cluster motifs. Land variants keep the same composition and
   apply a ±3–6% multiplicative tone shift plus tiny per-variant detail placement.
   Forest canopies and mountain cliff masses use wrap-aware primitives so footprints
   feather across tile edges. Water frames share one static base and animate only a
   periodic phase; there are no discrete rocks/sand/foam rings. Everything is
   quantized with a deterministic median-cut to at most 36 colours.
5. Units: layered mount/cape/legs/torso/arms/head/headgear/weapon pipeline. Frame B
   reuses the same geometry with a 1px upper-body bob and 1px weapon sway. Then a rim
   light pass and a 2px outline dilation; `left` is the exact mirror of `right`.
6. Composites (contact sheet + battlefield preview) are composed from the same
   in-memory canvases as the PNG exports, so they can never drift from the assets.
7. `--check` regenerates into memory and byte-compares all 540 generated files.

### Extending

- **Tile**: add a builder to `TILE_BUILDERS`; add the id to `TILE_IDS` and (if it
  needs variants/frames) to `LAND_VARIANTS` / `WATER_IDS`. Keep everything inside
  the 24–40 colour budget (quantizer max is 36).
- **Unit family**: append to `FAMILIES`, add headgear in `drawHeadgear`, body/robe
  branches and a weapon/prop in `drawWeapon` (or a custom body like `drawBeast`).
  504 PNGs + contact sheet + preview are generated automatically.
- **Palette**: faction ramps live in `TEAM`; shared unit tones in `UT`; terrain tones
  in `TC`. Keep `TC` ramps coherent; the tile quantizer enforces the colour cap.
- Generated PNGs are committed artifacts: change the script, regenerate, run
  `--check`, and never hand-edit output files.

### Review workflow

1. Open `public/assets/units/contact-sheet.png` for all 504 frames.
2. Open `public/assets/preview-battlefield.png` for in-context readability.
3. Spot-check individual tiles/sprites in any image viewer; all are plain RGBA PNGs.


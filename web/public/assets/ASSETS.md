# Asset pack — caocao-legend (Art 2.1)

**Generated file — do not hand-edit.** Regenerate with `node tools/gen-assets.mjs`
(or `npm run assets`). Fully deterministic: the same source always produces
byte-identical PNGs.

Art 2.0 upgraded the pack to 64px tiles, 64×80 units, land variants, a 4-frame
water loop, a second idle frame for every unit, a labelled contact sheet and a
battlefield preview. Art 2.1 is a targeted tiling-artifact pass: calmer plain/grass
field edges, subtle (±3–6% brightness) variants sharing one layout, seamless water
wave phases, and wrap-feathered forest canopies / mountain cliff bases. Units are
unchanged from 2.0.

## Summary

| Kind | Count | Dimensions | Location | Bytes |
| --- | ---: | --- | --- | ---: |
| Terrain tiles (base + variants + water frames) | 32 | 64×64 RGBA | `public/assets/tiles/<key>.png` | 62,638 |
| Unit sprites (base + idle) | 504 | 64×80 RGBA | `public/assets/units/<faction>-<family>/<key>.png` | 620,047 |
| Contact sheet | 1 | 1811×2036 RGBA | `public/assets/units/contact-sheet.png` | 234,605 |
| Battlefield preview | 1 | 1312×1160 RGBA | `public/assets/preview-battlefield.png` | 177,183 |

Total generated PNG files: **538** (1,094,473 bytes).

## Terrain tiles — `public/assets/tiles/`

All tiles are 64×64 RGBA, opaque and edge-to-edge with no baked grid lines.
Directional light and ambient occlusion are applied to objects (cliff facets, roofs,
tents, chests) rather than as a per-tile gradient, so large fields do not show a
checkerboard. `plain` is mostly uniform earth (fine 1px dither + a whisper of
large-scale tone + a handful of tiny stones/blades scattered with per-variant RNG);
`grass` is mostly uniform 1–4px blade texture with no large motifs. There are no
large bush/cluster motifs to stamp a one-tile pattern into a big field. Each tile is
quantized to **24–36 unique colours** (24–40 budget).

| Key | Name | Look |
| --- | --- | --- |
| `plain` | 平原 | uniform dirt dither, subtle tonal noise, tiny scattered stones/blades |
| `grass` | 草原 | uniform blade texture, subtle tone, no large motifs |
| `forest` | 树林 | continuous wrapped canopy, gaps, undergrowth |
| `mountain` | 山地 | wrapped cliff masses, strata, feathered scree/moss |
| `wasteland` | 荒地 | cracked plates (seamless Voronoi), dry scrub |
| `shallow` | 浅滩 | seamless animated caustics/tints, no discrete objects |
| `river` | 大河 | seamless animated wave crests, no rocks or foam rings |
| `bridge` | 桥梁 | plank deck, rails, posts, iron nails |
| `city` | 城内 | large stone paving slabs, cracks, moss |
| `house` | 民居 | tiled roof, plaster wall, beams, door, chimney |
| `camp` | 兵营 | tents, banner, campfire, crates, barrel |
| `tower` | 关隘 | crenellated gatehouse, arch, doors, torches |
| `treasure` | 宝物库 | stone chamber, pillars, chest, gold, gems |
| `wall` | 城墙 | crenellated parapet, stone blocks, arrow slit |

### Land variants (subtle per-cell variation)

`plain`, `grass`, `forest`, `wasteland`, `mountain` also provide `-v1` and `-v2`
variants. They keep the same **composition** (uniform earth / blade texture /
forest canopy / cliff terrain) and do not introduce a different large motif. They
differ by a subtle whole-tile brightness/temperature shift (measured ~+3.1% to
+5.6% / −3.1% to −4.4%) plus tiny detail shifts: plain/grass scatter their handful
of 1–2px stones/blades with a per-variant seed; forest/mountain/wasteland share
their feature layout with only tiny accents toggled.

Pick variants from **coherent low-frequency noise regions**, not per-tile hashing,
e.g. sample smooth value-noise at the cell and map to {0,1,2}. This makes tonal
variation form soft areas instead of salt-and-pepper tiles. A per-cell hash is only
appropriate for feature variety if you disable variant tone differences.

| Base | v1 | v2 |
| --- | --- | --- |
| `plain.png` | `plain-v1.png` | `plain-v2.png` |
| `grass.png` | `grass-v1.png` | `grass-v2.png` |
| `forest.png` | `forest-v1.png` | `forest-v2.png` |
| `wasteland.png` | `wasteland-v1.png` | `wasteland-v2.png` |
| `mountain.png` | `mountain-v1.png` | `mountain-v2.png` |

### Animated water (4-frame loop)

`shallow` and `river` provide `-f0.png` … `-f3.png`. **The base file is byte-identical
to `-f0.png`**. All frames share one static base texture (so tile edges line up) and
animate only a periodic wave phase shifted by an integer number of pixels per frame;
4 frames complete a 64px period and loop. There are **no discrete rocks, sand bars
or foam rings** in the water tiles at all — only continuous caustic/crest bands — so
a multi-tile river cannot show a per-tile motif. Playback: keep **one frame index for
all water tiles** so a river never shows a frame seam, e.g.
`f = floor(timeMs / 160) % 4`; 6–8 fps reads well.

| Terrain | Frames |
| --- | --- |
| `shallow` | `shallow.png` (= f0), `shallow-f1.png`, `shallow-f2.png`, `shallow-f3.png` |
| `river` | `river.png` (= f0), `river-f1.png`, `river-f2.png`, `river-f3.png` |

## Unit sprites — `public/assets/units/`

Path pattern: `public/assets/units/<faction>-<family>/<frame>.png` — e.g.
`public/assets/units/cao-cavalry/down.png` and its idle partner
`public/assets/units/cao-cavalry/down-b.png`.

| Frame key | Meaning |
| --- | --- |
| `down`, `up`, `left`, `right` | base frame for each direction |
| `down-b`, `up-b`, `left-b`, `right-b` | idle/breathing frame (upper body bobs 1 px, weapon sways 1 px) |

All 504 files are 64×80 RGBA with transparent background, a 2px dark outline
(`#191320`), a warm rim light on top-left silhouette edges and **exact left =
mirror(right)**. Sprites are bottom-anchored: feet/hooves/wheels occupy the bottom
rows (~76–78) and the outline reaches row 79. The renderer can alternate
`<dir>.png` ↔ `<dir>-b.png` at ~2–3 fps while a unit idles.

### Factions and team colours

| faction | Deep | Dark | Base | Main | Light | Lighter | Trim |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `cao` | `#121f36` | `#1e3150` | `#2b4770` | `#3e6298` | `#5e86bb` | `#8fb2dc` | `#d3e3f6` |
| `enemy` | `#3a2909` | `#5d4415` | `#856326` | `#b28d32` | `#d6b555` | `#f0d98e` | `#f6e8b8` |
| `ally` | `#142a15` | `#244224` | `#345c34` | `#4a764a` | `#6c9c6d` | `#9bc597` | `#d6e9cd` |

### Families (silhouette identity)

| family | Signature |
| --- | --- |
| `lord` | gold-trimmed plate + cape + plume + sword |
| `infantry` | metal helmet + tower shield + sword |
| `cavalry` | plate rider + horse anatomy + spear |
| `archer` | leather cap + bow + back quiver |
| `horseArcher` | mounted archer + bow + quiver |
| `siege` | wooden catapult cart, wheels, rope, banner |
| `martial` | bare arms, headband, long staff |
| `bandit` | face scarf, ragged tunic, curved dao |
| `strategist` | scholar cap, robes, feather fan |
| `taoist` | hood cap, white talisman, short sword |
| `fengshui` | scholar cap, trigram disc, short sword |
| `horseStrategist` | mounted caster, feather fan |
| `dancer` | hair bun, flowing ribbons, slit skirt |
| `xiliang` | fur-trimmed heavy cavalry, plume, spear |
| `navy` | bandana, bare arms, trident |
| `beast` | bear-like beast, fur texture, fangs, harness |
| `puppet` | clay figure, visible ball joints, team emblem |
| `supply` | cart, sacks, barrel, wheat, banner |
| `civilian` | straw hat, plain robe, team sash |
| `emperor` | mian-guan crown, gold-trimmed robe, emblem |
| `wizard` | pointed hat, long beard, starred robe, staff |

## Contact sheet

`public/assets/units/contact-sheet.png` (1811×2036) shows all
504 frames at 1× (native 64×80), grouped by faction → direction → base/idle (A/B),
with family labels. Review artifact only; the game does not load it.

## Battlefield preview

`public/assets/preview-battlefield.png` (1312×1160) composites a
10×8 tile area at 2× with six units (with a soft contact shadow, as the renderer
will draw) to check readability in context. Land variants are auto-picked from a
smooth low-frequency sine field, matching the region-based renderer approach; water
uses `river-f1` and `shallow-f2` with one frame index across connected water. The
map also exercises `bridge`, `city`, `wall`, `tower`, `house`, `camp` and `treasure`
so tiling artifacts are easy to spot at a glance.

Picks and justification:

- **Cao lord on the bridge** — checks bridge deck/rail contrast plus the faction
  steel-blue armour against warm wood.
- **Cao cavalry in profile next to the river** — mounted silhouette over a busy
  animated water background.
- **Cao archer (idle B) on grass** — checks the second idle frame and ranged
  silhouette over the busiest green terrain.
- **Enemy bandit in the forest** — ochre against dark canopy (faction readability).
- **Enemy beast on the mountain** — large non-humanoid silhouette against grey rock.
- **Ally strategist near the camp** — green caster against tents/canvas; covers the
  third faction and a robed class.

## Renderer integration checklist

- Tile size is now **64×64**; unit sprites are **64×80** with feet at row 77.
  Draw sprites bottom-anchored on the tile (the 64×80 art can overhang the tile top).
- `spriteKey` is unchanged (`<faction>-<family>`); load base frames as before and
  add `<dir>-b.png` for idle. Alternate base/idle every ~350–500 ms while idle.
- Tile keys keep the 14 base ids; resolve `-v1`/`-v2` for plain/grass/forest/
  wasteland/mountain and `-f0..-f3` for shallow/river. `<id>.png` for water equals
  `-f0.png`; animate all connected water tiles with the same frame index.
- Sprites already have a 2px outline + rim light and a transparent background; draw a
  soft contact shadow (e.g. an ellipse under the feet, ~40–50 px wide at 1×) and the
  optional screen vignette in the renderer, not in the PNGs.
- Pick land variants from low-frequency value noise at (x, y) mapped to {0,1,2} so
  subtle tone shifts form regions; keep water frame indices in sync across the map.

## Regeneration and verification

```bash
node tools/gen-assets.mjs          # write all assets + docs (deterministic)
node tools/gen-assets.mjs --check  # verify files on disk match the generator (exit 1 on drift)
npm run assets                     # package.json wrapper for the first command
```

The script uses only Node.js built-ins (`node:zlib`, `node:fs`, `node:path`) and
prints file counts, byte totals, colour-budget checks, and re-reads every PNG
header to verify signature and dimensions.

## Art direction and compromises

- **Lighting:** soft top-left key light: highlights on top/left faces, shadows and
  AO on bottom/right, cast shadows for trees/buildings/tents/chests.
- **Tiles:** 64px, hand-authored ramps, 24–36 colours per tile, no black grid lines.
  Plain is a flat earth dither with a whisper of large-scale tone and a handful of
  tiny per-variant stones/blades; grass is uniform blade texture with tiny rare
  stones/specks. No large bush/cluster/flower stamps. Variants keep the same
  composition and only shift tone ±3–6% plus tiny detail placement.
- **Water:** static base shared by all frames and tiles; only continuous periodic
  caustic/crest bands animate. No rocks, sand bars or foam rings anywhere, so
  multi-tile rivers/shallows have no grid seams. All connected water must use the
  same frame.
- **Forest / mountain:** canopies and cliff masses are drawn with wrap-aware
  primitives (leaf clusters, outcrops, scree) so their footprints feather across tile
  borders and forest/mountain fields connect instead of showing square stamps.
- **Units:** stylised top-down / three-quarter chibi, 2px outline + rim light, layered
  armour plates, cloth folds, faces, per-family weapons/props. Mounted down/up frames
  turn the horse head sideways / show rump+braided tail because a head-on horse face
  reads as a second character at this size.
- **Wall tiling:** the `wall` tile carries its own crenellated parapet. Stacked
  vertically it repeats the battlement band; for a cleaner skyline the renderer can
  draw the parapet only on the top wall row.
- **Frames:** 4-frame water loop and 2-frame idle only; no walk/attack animations.
- **Left/right:** left is the exact mirror of right (per contract).


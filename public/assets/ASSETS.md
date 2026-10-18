# Asset pack — caocao-legend

**Generated file — do not hand-edit.** Regenerate with `node tools/gen-assets.mjs`
(or `npm run assets`). The generator is fully deterministic, so the same source
always produces byte-identical PNGs.

Spec: `docs/DATA-CONTRACT.md` §2. Generator: [`tools/gen-assets.mjs`](../../tools/gen-assets.mjs).

## Summary

| Kind | Count | Dimensions | Location | Bytes |
| --- | ---: | --- | --- | ---: |
| Terrain tiles | 14 | 32×32 RGBA | `public/assets/tiles/<terrainId>.png` | 4,589 |
| Unit sprites | 252 | 32×48 RGBA | `public/assets/units/<faction>-<family>/<dir>.png` | 121,828 |
| Contact sheet | 1 | 1046×2326 RGBA | `public/assets/units/contact-sheet.png` | 100,351 |

Total generated PNG bytes: **226,768**.

## Terrain tiles (32×32, `public/assets/tiles/`)

All tiles are drawn with a shared 24-colour palette (within the 16–24 colour
budget in the data contract) and are deterministic.

| terrainId | Name | Look |
| --- | --- | --- |
| `plain` | 平原 | soil with sparse grass tufts and pebbles |
| `grass` | 草原 | denser grass, blades and patches |
| `forest` | 树林 | dark canopy clusters with highlights |
| `mountain` | 山地 | grey faceted boulders and scree |
| `wasteland` | 荒地 | cracked dry earth, sparse scrub |
| `shallow` | 浅滩 | pale blue water, ripples and stones |
| `river` | 大河 | dark blue water with flowing waves |
| `bridge` | 桥梁 | wooden plank deck with side rails |
| `city` | 城内 | grey stone paving blocks |
| `house` | 民居 | tiled roof over plaster wall and door |
| `camp` | 兵营 | tented camp with banner and campfire |
| `tower` | 关隘 | stone gatehouse with crenellations and arch |
| `treasure` | 宝物库 | treasure chest with gold and sparkles |
| `wall` | 城墙 | crenellated stone wall with arrow slit |

## Unit sprites (32×48, `public/assets/units/`)

Path pattern: `public/assets/units/<faction>-<family>/<direction>.png` — e.g.
`public/assets/units/cao-cavalry/down.png`. The renderer resolves a unit via its
`spriteKey` (`${faction}-${family}`, matching `Unit.spriteKey` in `src/core/types.ts`)
plus the current facing direction (`down` / `up` / `left` / `right`).

### Factions and team colours

| faction | Armour main | Light | Dark | Meaning |
| --- | --- | --- | --- | --- |
| `cao` | `#4a6fa5` | `#7d9fd0` | `#2b4468` | Cao Cao / player |
| `enemy` | `#c8a13a` | `#e8cd72` | `#87651b` | enemy forces (Yellow Turbans etc.) |
| `ally` | `#4f7a4f` | `#7fab7f` | `#315030` | allied NPCs |

### Families (scene identity)

Each of the 21 families is generated for every faction in all
4 directions (252 PNGs total).

| family | Silhouette / prop |
| --- | --- |
| `lord` | sword + plume helmet + cape |
| `infantry` | sword + round shield |
| `cavalry` | horse + spear |
| `archer` | bow + quiver + feathered cap |
| `horseArcher` | horse + bow + quiver |
| `siege` | wooden catapult cart |
| `martial` | long staff + headband tails |
| `bandit` | curved blade + face scarf |
| `strategist` | feather fan + scholar cap |
| `taoist` | short sword + talisman + hood cap |
| `fengshui` | short sword + trigram disc |
| `horseStrategist` | horse + feather fan |
| `dancer` | flowing ribbons + skirt slit |
| `xiliang` | horse + spear + fur trim + plume |
| `navy` | trident + bandana + bare arms |
| `beast` | bear-like beast with team harness |
| `puppet` | clay figure with visible joints |
| `supply` | sack cart with wheat and barrel |
| `civilian` | plain robe + straw hat + team sash |
| `emperor` | wide imperial crown + gold-trimmed robe |
| `wizard` | pointed hat, beard, starred robe |

### Directions

| direction | pose |
| --- | --- |
| `down` | facing the camera: face, chest, front of legs |
| `up` | back view: hair/back, cape, quiver |
| `right` | right-facing profile |
| `left` | exact horizontal mirror of `right` |

Sprites are chibi-proportioned with feet anchored at the bottom centre (row 45 of
48, plus the 1px outline), and every opaque region is enclosed by a 1px dark
outline (`#1a1420`). Transparent background; do not add a ground shadow here —
the renderer draws it per tile.

## Contact sheet

`1046×2326` — `public/assets/units/contact-sheet.png` shows all 252 sprites at 2×, grouped by
faction and direction, with family labels. It is a review artifact only; the game
does not load it. Regenerate it with the rest of the pack.

## Regeneration and verification

```bash
node tools/gen-assets.mjs          # write all assets + docs (deterministic)
node tools/gen-assets.mjs --check  # verify files on disk match the generator (exit 1 on drift)
npm run assets                     # package.json wrapper for the first command
```

The script needs only Node.js built-ins (`node:zlib`, `node:fs`,
`node:path`); there are no image libraries and no network access. It prints file
counts and byte totals, then re-reads every PNG to verify signature and dimensions.

### Implementation notes

- PNG encoder: hand-written; RGBA8, filter type 0, `zlib.deflateSync`, CRC32 + chunk framing.
- Randomness: `mulberry32` seeded from FNV-1a hashes of stable keys (`tile|<id>`,
  `unit|<faction>|<family>|<facing>`). No `Math.random`, no timestamps.
- Outline: silhouette dilation (8-neighbour) into transparent pixels, so every prop
  and limb gets the same 1px dark edge.
- Left sprites are generated by mirroring the right sprite pixel-for-pixel.

## Art-direction notes and compromises

- Unit sprites use a stylised top-down / three-quarter chibi view rather than a strict
  90-degree overhead view; this keeps faces, weapons and team colours readable at 32×48.
- Mounted `down`/`up` frames turn the horse head to the side / show the rump and braided
  tail. A literal head-on horse face reads as a second character at this size, so the
  three-quarter mount is a deliberate readability compromise.
- The `wall` tile carries its own crenellated parapet, so stacking wall tiles vertically
  repeats the battlement band. This is a single-tile art limitation; the renderer can
  draw wall rows with the parapet only on the top row if a cleaner skyline is wanted.
- Tiles are opaque and edge-to-edge; props are clipped at tile borders (e.g. bridge rails,
  house eaves). No tile-level outline is baked in, so the map does not get a grid.
- No idle/animation frames are included (the contract marks them optional).
- Sprites have transparent backgrounds; the renderer owns ground shadows/highlights.


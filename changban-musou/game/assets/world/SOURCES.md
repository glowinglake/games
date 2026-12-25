# assets/world sources and licenses

All third-party files come from Poly Haven (https://polyhaven.com), license CC0 (public domain). No account was needed.
Source files are in `~/changban-musou/assets-src/polyhaven` (see `fetch_ph.py` there).

| Path here | Source (Poly Haven asset) | Processing |
|---|---|---|
| `hdri/plains.hdr` | HDRI `belfast_sunset_puresky` 2k | copied as is, renamed from `belfast_sunset_puresky_2k.hdr` |
| `tex/ground_mud_a.png`, `ground_mud_n.png` | texture `brown_mud_03` 2k | packed: diffuse+height, normal-GL xy+roughness+AO (`bake/pack_tex.py`) |
| `tex/ground_dry_a.png`, `ground_dry_n.png` | texture `withered_grass` 2k | packed (`bake/pack_tex.py`) |
| `tex/ground_leaf_a.png`, `ground_leaf_n.png` | texture `brown_mud_leaves_01` 2k | packed, green leaves recoloured to dead brown (`bake/pack_tex.py`) |
| `tex/props/planks_*`, `linen_*`, `jacquard_*`, `leather_*`, `rust_*` | textures `wood_planks_dirt`, `rough_linen`, `quatrefoil_jacquard_fabric`, `brown_leather`, `rusty_metal_02` | resized to 1k JPG |
| `tex/props/bark_*` | texture set of model `dead_tree_trunk_02` (1k) | copied |
| `models/*.glb` | models `namaqualand_boulder_02`, `namaqualand_boulder_05`, `rock_moss_set_01`, `dead_tree_trunk_02`, `dead_quiver_trunk`, `tree_stump_01`, `dry_branches_medium_01`, `kite_shield`, `barrel_03`, `shrub_03` (1k) | geometry decimated in Blender (`bake/decimate.py`), exported as GLB. `kite_shield` and `shrub_03` are imported but not used yet |

Files made by scripts in this project (original work, no third-party content):

- `tex/ground_ctrl.png`, `ground_zone.png`, `ground_cpu.png`, `layout.json`: baked by `bake/bake_ground.py` (paths, ruts, puddles, grass density, fire positions).
- `tex/card_grass.png`, `card_tall.png`: grass cards drawn by `bake/bake_cards.py`.
- `tex/smoke_puff.png`: smoke sprite from `bake/bake_smoke.py`.
- `tex/glyph_cao.png`, `glyph_wei.png`: the characters 曹 and 魏 rendered once with a macOS system CJK font (Songti SC) by `tests/make_glyphs.gd`. Only the two glyph images are shipped, never the font file.

After adding textures: `python3 -I tools/world/make_import.py <folder> [--match GLOB]` writes the missing `.import` files (VRAM compressed, mipmaps) in the same format Godot writes, so the game imports them on its next start.
Nobody has to run Godot for this. The old `fix_imports.py` is no longer needed.

## Added by the assets agent (2026-12-22), all CC0, details of each file in `../CREDITS.md`
Scripts: `tools/world/fetch_world.py` (download), `tools/world/pack_hdri.py` + `hdri_tools.py` (HDRI copy/grade + analysis json), `bake/pack_tex.py` (ground layers), `tools/world/pack_trims.py` (trims), `tools/world/make_import.py` (.import files).

| Path here | Source | Processing |
|---|---|---|
| `hdri/<theme>.hdr` + `<theme>.json` (10 themes) | Poly Haven `*_puresky` 2k HDRIs (list in CREDITS.md) | copy as is; `fortress`, `forest_fire`, `canyon` tinted in numpy (smoke, dust, warm haze). json = sun_dir (HDRI frame, Godot equirect u = atan2(x,-z)/2pi+0.5), sun_color, sun_irradiance (L*cos over a cone of 20 deg half angle), ambient_color, has_sun, plus ambient_luminance, peak, elevation, azimuth |
| `tex/ground_<id>_a.png`, `_n.png` for grass gravel rock snow loess cobble needles ash sand marsh | ambientCG Grass004 Gravel033 Ground087 PavingStones046 Snow004; Poly Haven gray_rocks forest_leaves_04 burned_ground_01 dense_sand mud_forest | packed like the old layers (`bake/pack_tex.py`), 1024 px, recoloured where noted in the script. Tile size: Poly Haven rock 1 m, needles 1 m, ash 1 m, sand 1 m, marsh 2 m; ambientCG sets give no size (grass about 1 m, gravel 1 m, loess 2 m, cobble 1.5 m, snow 2 m: estimates) |
| `trim/<id>_d.jpg`, `_n.jpg`, `_m.jpg` (27 ids) | see CREDITS.md | cropped to 1 m, seamless, 1 UV unit = 1 m, `_m` = ORM (`tools/world/pack_trims.py`) |

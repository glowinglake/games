# Flora report (agent: flora)
Plants and rocks of the world: `WorldFlora` (grass chunks, scenery), `KitFlora` (16 prop types, batches), `WorldFloraGen` (pure mesh generators). Parameters of every type: MAP_KIT.md section 11.
Files: `scripts/world/world_flora.gd kit_flora.gd world_flora_gen.gd`, shaders `world_grass world_grass_card world_tree world_tree_bark world_tree_rock` (+ `world_tree.gdshaderinc`), 12 new cards `assets/world/tex/card_*.png` (+ .import), `tools/world/bake_cards.py gdrun.py flora_view.py flora_blender.py flora_verify.py`, previews `docs/reports/world_previews/flora/`.

## How it works
- `WorldFlora.build_steps(ctx)` returns `_step_init` + N `_pump` steps (each 2400 candidate points, about 10 ms). Chunks are 16 m over `ctx.half` + 12 m; every chunk and kind has its own seed, so results do not depend on step order. Empty chunks (6 x 6 map samples) are skipped. `build_scenery(ctx)` returns place / warm / build steps per theme entry. `set_density_scale`, `snow`, `hero` as specified. Old `build()` kept (plains, old 160 m area).
- Same look as before: the meshes, candidate counts (1400 / 520 / 500 / 420 / 160), probabilities, fade distances and hero push are unchanged; the theme only multiplies density (`density`, `tall`, `reeds`) and picks the palette (`straw green dry_gold snow_dead none`) and tint. Wind and gust direction come from `wind_field` (3 m/s = the old strength), snow whitens tips.
- Trees: 8 shapes per type x 3 levels of detail from `WorldFloraGen` (leaf cards with a luminance texture, coloured by 3 light colours picked per tree from its position; tiers, crown plates, willow curtains, bamboo canes with plumes, branching dead and burnt trees; far conifers are 4 cones). Rocks: the Poly Haven GLBs (tinted copy of the GLB material, or `world_tree_rock` with snow) plus procedural faceted spires on the trim `stone`.
- Batches: `KitFlora.build_batch` = MultiMeshes per 32 m cell (64 m for scenery), one `FloraBatch` node switches the level of detail every 0.2 s by camera distance (50 / 125 m trees). Placements are never merged across cells.

## Verified by tool
- `gdcheck` is clean for my 3 scripts; `shadercheck` is clean for my 5 shaders (incl. the parameter names my scripts set).
- The REAL GDScript generators run outside Godot through `tools/world/gdrun.py` (project transpiler + gdrt, exact PCG32): `flora_verify.py` = ALL OK: indices, finite numbers, unit normals, colours 0..1, clockwise outward front faces (bark, stone), leaf cards face up, deterministic, triangle budgets, pure footprints (16 types x scale x yaw).
- Grass density: old and new `_chunk_buffer` run on the same `ground_cpu.png` over 100 chunks: instances per kind new/old = 0.998 / 1.002 / 1.002 / 1.001 / 0.991 (cards, tall cards, blades, tall blades, reeds).
- `bake_cards.py` re-creates `card_grass.png` and `card_tall.png` bit for bit. I LOOKED at the cards and at Blender renders (Eevee) of the generated meshes: conifers, broadleaf, maple (3 colours), willow, bamboo, dead, burnt, bush, spires, 3 levels of detail, crop tiles.
- Triangles per tree (lod 0 / 1 / 2): pine 681 / 223 / 116, broadleaf 341 / 199 / 83, bamboo 1067 / 420 / 280, spire 627 / 264 / 88 (full table in MAP_KIT.md). Scenery worst case near the camera is under 20k triangles, far below the 200k cap.

- Height caps (world lead request): reeds and tall blades max 1.2 m, tall cards max 0.9 m inside `ctx.half` + 6 m, up to 2 m beyond (shader `cap_height`; on paper a 3.1 m reed ends at 1.1996 m); tall plants shrink to 35 % at the camera and hero within 6 m (`near_min`); `params.hscale` scales reed beds. Reed bed batches use 30 / 12 triangle clumps, 2 LODs, at most 140 clumps per bed. dry_gold / snow_dead tint warmed. Not run in the engine.

- Grass look fix (world lead): the new baked maps are 256 px over 272 m (1.06 m per pixel, the old one 0.375): nearest sampling showed as 1 m squares. Now maps coarser than 0.45 m per pixel are bilinear-smoothed at load, short grass has a density floor of 0.25 (not in puddles or on paving) and candidates sit on a jittered 0.4 m grid. Measured with the real GDScript on the changban map: 94.5k short cards (old approved look 94.0k), empty 1 m cells 7.3 % (old 10.8 %), cells under 3 cards 25.8 % (old 33.4 %). Tint warm keeps the brightness of the theme tint (autumn_plateau stays golden).

## Only read (not run)
- All engine API use: ArrayMesh, MultiMesh, SurfaceTool.append_from, GLB instancing, FloraBatch, ShaderMaterial parameters, `Image.get_data`, the `snow` property setter, `ctx.get("cpu_map")`. Wrapped in null and `ResourceLoader.exists` checks. `ctx.fx.fire_at` is called by name only if `fx.has_method("fire_at")`.
- Blender previews approximate the shaders (no back light, no wind, no fog).

## Not verified
- Anything in the engine: look of the shaders (leaf colours, back light at low sun, wind amplitude), GPU cost (estimate: grass as before, trees about 700 triangles x tens within 50 m plus shadows; target 1.5 ms is unmeasured), step times (about 4 us per candidate is a guess), bamboo node bands, ember glow, crop patch under wind, `.import` files (written in the make_import format, never imported).
- Needs from the lead: `WorldCtx.cpu_map`, `cpu_rect` (read with `ctx.get`, fallback to `ground_cpu.png`), `WorldFx.fire_at`; register `KitFlora` in `world_registry.gd`; call `build_steps` and `build_scenery`; set `flora.hero`.

## Known limits
- Trunks use a trim albedo only (no normal map). Boulders near the camera cost 4-5k triangles each (GLB). Scenery has no collision (outside the rectangle by design). Maple leaves look spiky up close.

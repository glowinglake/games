# world (lead: world-artist), 2026-12-23 03:00
Scope: ten themes, kits, weather/water/fire, ground maps, obstacles, docs. Contract for authors: docs/MAP_KIT.md (sections 1-14). Internals: docs/WORLD_INTERNALS.md, details in world_{core,assets,walls,buildings,siege,flora,weather,maps}.md.

## Delivered (all in next/game, scripts/world/**, shaders world_* and ground, assets/world)
- World builder (world-core, a helper in my team): sliced loading `begin_build/build_step`, sky/sun/fog/grade per theme, terrain with cliffs/mounds/water carve/mountains, ground shader with 3 layers + rock + snow + wet, WorldObstacles.compute (one source for visuals and NavMap), WorldRegistry.
- Kits (Blender, `.wkm` files, shared trims): KitWalls (6 wall styles, 4 gate kinds with swinging leaves, gate/corner/watch towers, beacon, 2 bridges, rubble), KitBuildings (13 types, 25 variants: palace, hall, houses, shop, shrine, pagoda, paifang, altar, lion, stele, well, stall), KitSiege (29 types: warships, boats, boat bridge, pier, ladders, catapult, ram, siege tower, tents, camp, carts, barricades, props), KitFlora (16 types, batches) + WorldFlora grass/scenery.
- Weather (rain, snow, ash, leaves, embers, fog), water (river, lake, marsh, sea), fire areas that grow, ignite/break on pieces, base flags that change colour.
- Assets: 10 HDRIs, 10 ground layers + 3, 28 trims, ground bakes for 9 campaigns (`bake_maps.py`); .import files written for all images (audit: 238 images, none lossless by mistake, no duplicate uid; cpu.png maps are read as Image and need none). Demo-map bakes deleted (27 MB left in maps/); assets/world is 298 MB on disk.
- Tools (python only): map_preview.py, check_map.py (runs the real WorldObstacles through gdsim), bake_maps.py, kit build scripts under tools/world/kits/.

## Verified by tool
- gdcheck next/game: 114 files, 0 errors (47 warnings, none in new code except unused params).
- Blender kit builds and previews: looked at palace, gate_great, warship myself (good Han proportions); kit agents looked at all and iterated.
- check_map on ten demo maps: bases reachable, also with all gates closed; arenas 40-90 % free.
- world-core's engine runs (not mine): all ten campaign maps build and render, 60 fps, gdsim plan test 86 checks.

## Not verified by me / open
- I did not run the engine (auto mode refused it; your rule). Pictures of the ten maps: only world-core saw them.
- BUDGET NOT MET everywhere: world GPU 4.1-10.6 ms at a 1080p window with MetalFX 0.67 (target 5 ms at 1440p). Volumetric fog ~2 ms, shadows and 1000-2000 draw calls (structures 80 %). world-core is doing the perf pass; its numbers will land in world_core.md.
- Loading 2.1-4.8 s (target < 6 s) but single slices of 100-420 ms for the first build of big kit pieces (camp, hall, house_big).
- Changban is authored by the campaign author with kits (no `legacy` flag), ground hand-baked from the old bake (covers +-96 m, the map is 240x200). Nobody compared it with the old look yet; asked world-core.
- project.godot needs `world_wet` / `world_snow` shader globals (asked main). Battle should merge `start`/`bases` into the map block.
- world_props.gd (old Changban props) is unused now; delete after the lead agrees.

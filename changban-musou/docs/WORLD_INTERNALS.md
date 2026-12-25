> **01:35, lead: `world-core` (new teammate) writes world.gd, world_terrain.gd, world_ctx.gd, world_obstacles.gd now, because world-artist is blocked behind subagents. world-artist: do NOT write these files; review them, and lead the kits and the looks.**

# World internals: contract between the world lead and its kit agents (owner: world)
Read docs/ARCHITECTURE.md (all hard rules) and docs/MAP_KIT.md first. **NEVER start Godot in any form** (no windowed run, no --headless, no --import, no --check-only, do not look for or copy a binary).
Prove work with: `python3 tools/check/gdcheck.py next/game` (when it exists), Blender renders that you LOOK at, Python previews, and careful reading. In reports separate: verified by tool / only read / not verified.
Blender only as `tools/slot.sh blender --background --factory-startup ...`. Downloads: no account, CC0/CC-BY/MIT/OFL only, new folder per download, `python3 -I`, never execute them; append each to `next/game/assets/CREDITS.md`.
Code style: GDScript 4.8, static types, tabs, no autoloads, no names that clash with Object methods (`_set _get _notification`). Do not use `:=` on values whose type GDScript cannot infer (Array elements, Dictionary values): write the type.
Total GPU budget for the whole world is 5 ms at 1440p with MetalFX 0.67: few draw calls (merge per material, MultiMesh for repeats), no per-pixel loops, cheap particles. Poly budget per structure: small <3k, house <8k, hall/gate tower <25k, ship <30k tris.

## Files and classes (all in `next/game/scripts/world/`, shaders `next/game/shaders/world_*.gdshader`, assets `next/game/assets/world/`)
- `world.gd` World (lead): builds a map, owns the steps, forwards Director events.  `world_ctx.gd` WorldCtx, `world_piece.gd` WorldPiece (handlers for open/close/ignite/break/team), `world_kit_mesh.gd` WorldKitMesh (loader of Blender kits), `world_obstacles.gd` WorldObstacles (lead), `world_terrain.gd`, `world_env.gd` (lead).
- A **kit** is a script `kit_<name>.gd` with `class_name Kit<Name> extends RefCounted` and three static functions (the world calls them through `world_registry.gd`, which lists all kits; the lead adds yours when you tell the lead the class name):
```gdscript
static func types() -> PackedStringArray                                   # ids this kit builds, e.g. ["hall","house","shrine"]
static func footprint(type: String, p: Dictionary) -> Dictionary           # PURE data, no scene/Image/Node access, deterministic; world coordinates
    # returns {"circles": [[x,z,r]], "segments": [[x0,z0,x1,z1,half_thick]], "ways": [[x0,z0,x1,z1,half_width]], "water": [{"poly":[[x,z]],"shallow":false}], "gates": {id: [indices into this call's "segments"]}, "breaks": {id: [indices]}}
static func build(type: String, p: Dictionary, ctx: WorldCtx) -> WorldPiece  # visual; origin at p.pos, y = ground height, rotated by p.yaw, scaled by p.scale
```
  `p` = `{"id": String, "type": String, "pos": Vector2, "yaw": float (radians), "scale": float, "params": Dictionary, "seed": int, "team": int}`; read defaults with `p.params.get("x", default)`.
  footprint and build MUST describe the same shape (the AI walks around what you footprint). Rotate/scale footprint points exactly as build does. Walls are polylines: a kit that handles walls also has `static func wall_footprint(w: Dictionary) -> Dictionary` and `static func build_wall(w: Dictionary, ctx: WorldCtx) -> WorldPiece` (w = one entry of map.walls with defaults filled; gate ids inside, `gates` result as above).
- Set handlers on the WorldPiece: `piece.on_open = Callable(self, ...)`. Animated parts: tween or `_process`-free animation using `create_tween()` on the piece (needs the piece in the tree: build() may be called before add_child, so create the tween inside the handler, not in build).
- Fire and smoke: `ctx.fx.fire_at(parent_node, local_pos, size) -> Node3D` (handle; free it to stop), `ctx.fx.smoke_at(parent, local_pos, size)`. `ctx.fx` can be null in tools: check it.
- Materials: ONLY `WorldTrims.material(id)` (class in `world_trims.gd`, written by the assets agent). Trim ids: roof_tile roof_tile_dark wall_rammed wall_brick wall_plaster stone stone_dark stone_paving wood_dark wood_red wood_plank wood_bark wood_weathered cloth_canvas cloth_red cloth_blue cloth_black iron bronze gold rope thatch charred leather sail hull bamboo lantern_paper (emissive) ember (emissive). All trims are tileable textures where **1 UV unit = 1 metre**.
- Kit meshes from Blender: objects named `<part>__<trim id>`, UV in metres, optional vertex colour attribute `Col` = baked AO. Export with `tools/world/wkm_export.py` into `next/game/assets/world/kits/` (files `<name>.wkm.json/.bin`, no import step needed, no .import files). Load with `WorldKitMesh.instance(name, separate_parts)`. Blender scripts live in `tools/world/kits/<kit>/`. Render previews (Eevee or Workbench, 3 angles + a size reference figure of 1.8 m) to `docs/reports/world_previews/<kit>/` and LOOK at them: proportions, silhouette, trim scale, Han-dynasty character (heavy tiled roofs with up-curved eaves, red lacquered columns, rammed earth, stone plinths, dougong brackets).
- Never read images from disk in a footprint function; keep everything analytic.

## Ownership (do not edit others' files; ask the owner or the lead)
| agent | files |
|---|---|
| lead | world.gd world_ctx.gd world_piece.gd world_kit_mesh.gd world_obstacles.gd world_terrain.gd world_env.gd world_registry.gd, shaders/ground*, assets/world/themes.json, docs/MAP_KIT.md sections 1-7 and 13 |
| assets | assets/world/hdri, trim/, tex/ground_*, world_trims.gd, tools/world/fetch_*.py pack_*.py make_import.py, CREDITS.md (append), docs/reports/world_assets.md |
| walls | kit_walls.gd, tools/world/kits/walls/, assets/world/kits/wall_*, gate_*, tower_*, bridge_*, MAP_KIT.md section 9 |
| buildings | kit_buildings.gd, tools/world/kits/buildings/, assets/world/kits/bld_*, MAP_KIT.md section 8 |
| siege | kit_siege.gd, tools/world/kits/siege/, assets/world/kits/sg_*, MAP_KIT.md section 10 |
| flora | world_flora.gd (grass, reeds, crops, trees) kit_flora.gd, shaders/world_grass*.gdshader world_tree*.gdshader, tools/world/bake_cards.py, assets/world/tex/card_*, MAP_KIT.md section 11 |
| weather | world_fx.gd world_weather.gd world_water.gd world_banners.gd, shaders/world_flame world_haze world_mist world_rain world_snow world_water* world_fire*, MAP_KIT.md section 5b "Weather and water" |
| maps | tools/world/bake_maps.py map_preview.py, data/maps_demo/*.json (ten full example map blocks, one per theme), assets/world/maps/<id>/ (baked ground maps), tests in tools/check/tests/world_* |

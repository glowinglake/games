# Buildings kit report (agent: buildings)
Class `KitBuildings` (`next/game/scripts/world/kit_buildings.gd`), 13 types, 25 Blender kit files `assets/world/kits/bld_*.wkm.*` (about 16 MB). Params: MAP_KIT.md section 8.

## How it works
- `tools/world/kits/buildings/` (Blender, `lib.py arch.py t_town.py t_hall.py t_civic.py preview.py build_all.py`): parametric bmesh models, parts `<group>_<trim>__<trim>` (b base, s superstructure, i intact roof, r ruined roof, k rubble), metre UVs, baked ray-cast AO in `Col`.
- `build_all.py` also writes the DIMS table (wall capsules, circles, fire/smoke/dust points) into `kit_buildings.gd` from the same numbers as the models, so `footprint()` and `build()` cannot disagree. Run: `tools/slot.sh blender --background --factory-startup --python tools/world/kits/buildings/build_all.py -- [--only key,key] [--no-preview]`.
- Variants are baked (hall bays 5/7 x depth 3/4, house/shop/stall a-c, pagoda 3-5 tiers, lion pair). Damage: `ruined` swaps the roof parts, `burning`/`ignite` lights flames and smoke in sequence and swaps trims to `charred` in 2 stages, `break` sinks the body, grows rubble and puffs dust.

## Verified by tool
- Blender: all 25 kits build (run time 1-2 s each) and export; 25 preview sheets in `docs/reports/world_previews/buildings/` (2x3 panels: front 3/4, front elevation, rear 3/4 / plan with red footprint overlay, ruined roof, rubble; blue 1.8 m figure). I looked at them and iterated 3 times (roof curve toned down for a Han look, finial size by roof size, awnings plain instead of striped, pagoda budget, paifang drums).
- `python3 tools/world/kits/buildings/check_kit.py`: DIMS block parses, files read back, no NaN, indices valid, `Col` in 0..1, all triangles clockwise to the normals (Godot front faces), footprint and fire/smoke points inside the model box (checks the Blender -> Godot axis swap), triangle budgets: house 2.1-2.3k, hall 7.5-9.9k, palace 17.2k, all others <= 7.6k (limits 8k / 25k). 25 kits, 0 failures.
## Only read (not run)
- `kit_buildings.gd` was read line by line against WorldPiece, WorldCtx and WorldKitMesh; `python3 tools/check/gdcheck.py next/game` did not exist when I finished; `tools/check/tests/world_buildings.gd` is written for gdsim (13 types, NaN, >= 4 segments for houses, yaw/scale/translation invariance, variants, breaks) but gdsim did not exist, so it never ran.
## Not verified
- Anything in the engine: material look with real trims (assets/world/trim was still empty after waiting about 10 min, previews use flat colours that match the trim names; the texture branch of preview.py is untested), the tween/fx handlers, `ctx.fx.fire_at` / `smoke_at` (not in world_fx.gd yet; I assume both return `Node3D`), draw-call counts (each piece = up to 3 groups x about 8 materials), frame time.
## Known limits / follow-ups
- Roofs are flat colour until the trim textures exist; re-run `build_all.py` after `assets/world/trim/*.jpg` appears (preview.py picks the images up by name).
- `ruined` does nothing for stone_lion and stele; the palace stays blocked by its platform after `break`.
- The hall/palace/pagoda `break` keeps the platform rim as an obstacle on purpose.

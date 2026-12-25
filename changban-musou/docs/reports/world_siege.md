# Siege kit report (agent: siege)
Class `KitSiege` (`next/game/scripts/world/kit_siege.gd`), 31 types (`types()`), shader `shaders/world_sail.gdshader`, 13 Blender kit files `assets/world/kits/sg_*.wkm.*`. Parameters of every type, `set_state`, batches: MAP_KIT.md section 10.

## How it works
- `tools/world/kits/siege/` (Blender): `common.py` (bmesh builder in Godot axes, metric UVs, ray-cast AO in `Col`), `ships.py engines.py camp.py props.py decks.py` (models), `preview.py`, `build_all.py` (all kits + previews), `verify.py` (reads exported files without Blender), `dump_piece.gd` + `render_dump.py` (dump the REAL `KitSiege.build` geometry through gdsim and render it with the trim textures).
  Rebuild: `tools/slot.sh blender --background --factory-startup --python tools/world/kits/siege/build_all.py -- [kit ...] [--nopreview]`.
- `sg_props`, `sg_camp`, `sg_deck` hold many items as parts `<item>-<trim>`; the script merges placements into one mesh per trim. Ships sit in a `float` node (waterline at `params.level`, bob, list, sink).
- `deck` and `link` (chained Red Cliffs fleet): planks, edge boards, beams, ropes, chains are generated for any rectangle (`Mb` builder), hulls/stumps/cleats/winch come from `sg_deck`. Plank top = level + 0.40 = world y 0.05. `DeckPiece` / `LinkPiece` (subclasses of WorldPiece) have `set_state`.
- `banner_pole`: generated pole (height 7 m, max 9), flag = `WorldBanners.flag` at the top, colours from params or team, swapped on `set_team`.
- `has_batch` / `build_batch`: `barrel crate cart haystack stump log arrows spears shields` as MultiMeshes per 48 / 64 m cell and kit part. Items come from the same functions as `build` (`_small_items`, `_scatter_items`, a `Recorder` in place of the `Merger`), so both draw the same.

## Verified by tool
- Blender: all kits build and export; `verify.py`: 0 problems (NaN, unit normals, clockwise winding, AABB). Deck 12 x 24 m about 5.9k tris, link 28 m with winch 4.8k, banner pole 96 + flag 352.
- `python3 tools/check/gdcheck.py next/game`: `kit_siege.gd` has no error or warning (the one error is in `tests/crowd_battle.gd`, not mine). `shadercheck.py next/game`: `world_sail.gdshader` clean.
- `python3 tools/check/gdsim.py tools/check/tests/world_siege.gd`: 3781 checks, 0 failed (footprints pure and finite, yaw and scale invariance, all 31 types build and run their handlers, generated triangles face their normals, batch = same triangles and same world bounds as `build` for each of 9 types, banner_pole height / colour / team).
- `python3 tools/check/gdsim.py tools/check/tests/sim/world_siege_run.py`: 18 checks, 0 failed, in a stepped scene tree with a real `WorldCtx` and `WorldFx`: plank vertices at world y 0.05 exactly (deck and link), burning / burnt / sunk (3.5 m, 3 deg), flames made and freed, heating / cut / mend.
- I LOOKED at the previews in `docs/reports/world_previews/siege/` (3 angles + figure per kit; `sg_deckpiece_*`, `sg_deckburnt_*`, `sg_linkpiece_*`, `sg_linkheat_*`, `sg_linkcut_*`, `sg_bannerpole_*` are the real built geometry with trim textures).
## Only read (not run)
- Real Godot behaviour of tweens, `Bob._process` height maths on a moving parent, `MultiMeshInstance3D` visibility range, flutter in `world_banner.gdshader`, `queue_free` timing. gdsim records rendering calls as no-ops.
## Not verified
- Anything in the engine: material look under the game light, flame look, draw call count and frame time of batches (2 to 15 MultiMeshes per cell and type by design), the real `World.deck_state / link_state` wiring (world-core).
## Known limits / follow-ups
- A batch is static: no id, ignite, break or team colour. Build placements that must burn with `build`.
- Burning swaps all wood trims to `charred`; fire sizes are guesses for `fire_at`. `camp_layout` banners still use the old `world_sail` flags (only the `banner_pole` type uses `WorldBanners.flag`).
- The default camp is about 13k tris, 20k with the palisade: use `size` 24 or fewer `tents` on small maps.

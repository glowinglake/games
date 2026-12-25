# World walls kit report (agent: walls), 2026-12-23
Class `KitWalls` (`next/game/scripts/world/kit_walls.gd`). Landmark types: watchtower corner_tower gate_tower beacon bridge_stone bridge_wood. Walls: `wall_footprint(w)`, `build_wall(w, ctx)`, `wall_plan(w)` (pure). Parameter docs: `docs/MAP_KIT.md` section 9.

## Files
- Blender scripts `tools/world/kits/walls/`: `common.py` (Part/Kit helpers, metric UV, BVH-baked AO "Col", Eevee previews with a 1.8 m figure), `roofs.py` (curved hip roofs, chiwei, eave discs), `arch.py` (columns, dougong, storeys, studded arched door leaves), `rubble.py`, `wall_modules.py`, `build_walls.py` `build_gates.py` `build_towers.py` `build_bridges.py` (bridges written by a sub-agent from my brief).
- Kits `next/game/assets/world/kits/`: `wall_{rammed,brick,stone,palisade,fence,ruin}` (modules seg_a/b/c, pier, end, endbk, endbkl, stairs, breach), `gate_{great,town,small,postern}` (leaf_l*/leaf_r* parts with hinge pivots), `tower_{corner,watch,beacon}`, `bridge_{stone,wood}` (span + abut), `rubble_{tower,gate}`, `wall_ladder`.
- Tris: great gate 18.1k, town 9.7k, small 6.6k, postern 2.9k, corner tower 7.0k, watchtower 2.1k, beacon 1.5k, bridge span 0.8k / 0.4k, one 4 m wall module 400-700. All inside the budgets of WORLD_INTERNALS.md.
- Previews: `docs/reports/world_previews/walls/*.png` (3 angles per kit, extras for breach/stairs, open-gate poses). Test: `tools/check/tests/world_walls.gd`.

## Design points
- Walls are assembled from modules in GDScript, merged per material (about 6 draw calls per wall, one mesh per material); height and thickness are stretched from the nearest of 3 module variants; footprint and build read the same `wall_plan`.
- Gates: mass cut out of the wall, 4 kinds, real leaves (pivot nodes, 100 degrees, 2.2 s tween), niches in the tunnel so the open leaves fit; closed leaves are footprint capsules in `gates[id]`, open gates list none.
- Breaks: `breakable` sections / wall id / gate id / tower id; rubble kits swap in with dust (ctx.fx smoke_at). Fires through ctx.fx fire_at (looked up with has_method, so a missing fx never crashes).

## Verified by tool
- Blender builds of all kits run clean; every preview image was LOOKED at (roof form, gate, towers, bridges, walls, ruin, palisade; fixes after the first renders: ruin shape, module AO seams, broken ends, camera framing).
- Wall plan and footprint logic: a throw-away Python port gave the numbers asserted in `world_walls.gd` (27 segments / 2 circles / leaves [9, 10]; 22 segments / open gate has no leaves / 4 corner towers), no NaN.

## Verified later by tool (gdcheck and gdsim appeared after the first version)
- `gdcheck.py next/game`: no error in `kit_walls.gd` (only unused-param style warnings fixed). `gdsim.py tools/check/tests/world_walls.gd`: 33 checks, 0 failed (footprints, gate leaves, breaks, `raise` key).

## Only read
- Tween, lambda and fx behaviour of `build_wall`/`raise()` (scene code, not run); `start: "down"` and `WallPiece.raise(secs)` (added 12-23).
- Winding and normals of the exported kits (previews use back-face culling and show no holes; the Godot side was not seen).

## Not verified
- Anything in the engine (Godot was never started). The trims appeared late (`assets/world/trim/<id>_d.jpg`): the final previews were re-rendered with them (albedo only, no normal maps) and roof tile rows, stone blocks, brick and wood grain looked right at 1 m per tile; wood_*/cloth trims that were still missing render as flat colours.
- Needs from others: `WorldTrims.material(id)`, `ctx.fx.fire_at/smoke_at(parent, pos, size) -> Node3D`, registry entry for `KitWalls` and `map.walls` calls (sent to world-artist).
- Known limits: the deck of the bridges is at ground level (+0.05 m, flat walkable plane), so stone arches are below the default water level (-0.35; use `level` -1.2); `watch` towers on tall rammed walls rise above the wall top by raising the platform only with `towers.height`.

# world_maps (agent: maps), 2026-12-23. Godot was never started.
## Delivered (all `python3 -I`; usage in docs/MAP_KIT.md section 12)
- `tools/world/bake_maps.py [--all | id ...]`: ground maps `next/game/assets/world/maps/<id>/{ctrl,zone,cpu}.png + rect.json` for the 10 campaigns (changban included; `--all` = campaigns, demos only with `--demos`, their folders were removed). 1-9 s per map, ctrl 1.3-3.2 MB, deterministic from map.seed, `.import` for ctrl and zone via make_import.py (VRAM, mipmaps).
- `tools/world/map_preview.py`, `tools/world/check_map.py` (reachability, arenas, run times, overlaps), `tools/world/mapgeo.py` (shared geometry), `tools/world/gen_demo_maps.py` (draws the demos).
- `next/game/data/maps_demo/<theme>.json` x10 ({map, bases, start}); previews with legend and run times in `docs/reports/world_previews/maps/*.png`.
- `tools/check/tests/world_maps_selftest.py` (8 tests, about 90 s) and `tools/check/tests/world_maps_dump.gd` (gdsim helper that prints the real `WorldObstacles.compute` result).
## Demo maps (size, what is special; bases / start; all reachable)
| theme | size | idea |
|---|---|---|
| plains | 220x180 | Changban dusk, `legacy: changban`: crossing cart roads, walled camp ring, palisade lines with breaches, burnt hamlet, wagon ring, stream with bridge, 11 fires |
| fortress | 240x260 | pass between two cliffs closed by a stone wall with a great gate and corner towers, east breach, inner brick wall with a town gate, keep hall, siege camp with 4 catapults, rams, towers |
| river_night | 240x220 | 62 m wide river, 7 warships in two fleets, 2 burning branders, boat bridge, 2 fords, piers, 19 braziers, 2 palisaded camps |
| forest_fire | 220x220 | about 1100 trees, clearings from the `center` rule, ridge road, 9 burning fires in the east, pond, shrine, burning camp |
| mountain | 220x200 | 3 stone terraces, zig-zag road (57 s), plateau wall with ladders and a small gate, walled pass camp, beacon |
| snow | 220x190 | palisaded winter camp (3 gates, towers), outpost, frozen shallow lake, snow pines, hamlet |
| castle_town | 260x220 | brick wall 200x160 with a gate in each side, paved main streets, plaza with paifang and wells, market stalls, shops, 2 compounds, 22 houses, 10 shops, 16 stalls, hall, 2 shrines, pagoda, keep with palace, river and stone bridge |
| marsh | 240x200 | 18 shallow pools around islands, moat river with stone bridge, walled castle with a 5-tier donjon on a mound, huts, boats |
| canyon | 260x170 | cliffs inset 32 m on both sides, two rock chokes with barricades, small rammed fort, shallow stream, beacon tower, east camp |
| autumn_plateau | 240x200 | 6 maple groves, ridge watch line (palisade, 8 towers, gate, 2 breaches), siege camp with 4 catapults, 2 rams, 2 siege towers, pond |
## Verified by tool
- `check_map.py` on all ten, engine-exact mode: every base and the start reachable, 0 free pockets, 0 overlap warnings, all bases also reachable with every gate closed (breaches or open gates). Run times start to the far base 16-57 s.
- Engine cross-check: `WorldObstacles.compute` through gdsim gives the same footprints as my Python ports of KitBuildings, KitWalls and KitSiege on all 19 maps (10 demos, 9 campaigns): 0 differing structures except campaign `boulder` and `rock_spire` singles (rock radii are seeded in kit_flora, not ported). River ribbons differ from WorldWater by at most 0.41 m.
- The port also reproduces the hand-derived numbers of world_walls.gd (27 and 22 segments). `world_maps_selftest.py`: 8 tests OK (determinism of the bake, changban skipped, 10 demos, files and .import present).
- `validate_data.py` map checks on each demo (inside a fixture campaign): no schema error; only `legacy` (plains) is an unknown key and the fixture hdri list lacks the skies. `gdcheck.py next/game`: 0 errors.
- I LOOKED at the ten plans and at ctrl / puddle / zone / cpu panels of several bakes (guandu, yellow_turban, marsh); iterated: starts inside tents, ships on the bridge line, ways missing the bank, pockets behind the map edge, props in walls.
## Only read / not verified
- Nothing in the engine: how World uses rect.json and the maps (not in world.gd yet), how the ground shader reads zone B, whether the VRAM .import files are accepted, how the ground looks. The baked look (puddles, ruts, reeds, town zone) was judged from the data panels only.
- decks/links: the form `{id, rect: [x0, z0, x1, z1]}` is taken from CAMPAIGNS.md; red_cliffs has none yet. Preview, check and baker handle them (tested on a copy of red_cliffs with 3 decks, 2 links).
- cpu.png has no .import on purpose; Godot's editor scan will still create one on first import, and an exported build needs the png in the export filter.
- Design numbers (arena shares, 25-60 s) are from the plan, not from play.
## Notes for others
- checker: `GATE_WIDTH` in validate_data uses passage widths (small 4 m) but the kit cuts the wall by mass width minus batter (great 24.2, town 13.8, small 8.4, postern 4.5): a small gate in a 2.6 m wall looks closed to the validator. `legacy` is a new map key.
- lead: WorldObstacles `center` needs map.bases / map.start (demo files keep them beside the map block). Paved roads are R = 1, B = 0 in ctrl; the shader decides what layer that shows.

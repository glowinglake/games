# Weather, water, fire and bases (agent: weather, 2026-12-23, round 2)
Files: `scripts/world/world_fx.gd` (WorldFx), `world_weather.gd` (WorldWeather), `world_water.gd` (WorldWater), `world_banners.gd` (WorldBanners);
shaders `world_flame haze mist banner` (improved), `world_rain snow leaf water fire_scorch fire_glow base_ring base_beam`;
textures `tex/fx_water_nor_gl.png`, `tex/fx_mark_ally.png` (`tools/world/bake_fx.py`), `tex/glyph_*.png` (20 glyphs, `tools/world/bake_glyphs.py`, font not shipped);
tests `tools/world/weather_tests/`; contract in `docs/MAP_KIT.md` section 5b.

## Round 2 (requests of the world lead)
- Crash fix: WorldWeather had no `fog_c` before `setup()` (a frame ran first). `_base` has defaults now and `_apply_env` waits for an environment.
- Wet spot on wuzhang: the scorch is now a MULTIPLY shader (no light, no emission, ash blend, far fade), so wet ground cannot make it white. I could not find a fire at that spot (fires at start: (+-8,-66), torches (36,4/16)): the patch looks like the low sun (elev 9) mirrored by a puddle; `ground.gdshader` already clamps puddle roughness to 0.18, try 0.3 below 15 degrees of sun. `WFX_OFF=fire` switches map fires off to check.
- `start_fire(pos, radius, opts := {id, ash, time, kind})`, `stop_fire_id(id)`: ash after `time` s stays; beyond 12 areas (or kind "field") fires are cells in ONE MultiMesh (flames) + ONE (scorch), no light, up to 160 cells and ash patches. World.start_fire needs the third parameter (world-core).
- Night: fire lights x1.5 energy, x1.3 range, redder, volumetric fog energy 2.6; water shows the 4 nearest fires as reflection streaks (`fire_pos`).
- Smoke columns: 6 tall thin plumes at most (camp 32 m, burn 60-120 m, areas, burning pieces through `smoke_at` size >= 2.4). Flames: orange-yellow with a small core, 30 percent bigger tongues, lower intensity.
- WorldWater: own point-in-polygon, closest point and ear-clipping triangulation (no Geometry2D, no error on straight or collinear outlines); no runtime read of globals (`WorldWeather.wet_now`).
- `WorldBanners.flag(color, glyph, size, seed)` for banner poles.

## Verified by tool
- `gdcheck.py` on the 4 scripts: 0 errors, 0 warnings. `shadercheck.py next/game`: 0 errors (99 files).
- `gdsim.py tools/world/weather_tests/run_sim.py`: 67 checks, 0 fails (real scripts in the Python GDScript simulator, engine stubs): light cap 16 of 33 fires, 12 areas + cells, ash patches, ids, plumes <= 6, weather before setup, cross-fades, straight river and collinear lake, `polygons`, flags.
- numpy previews looked at: water normal map, emblem, 20 glyph PNGs, flame colours before/after, scorch on a blown-out ground, base ring, flakes, splash, streak.
## Only read
- All colours and sizes in the engine, particle randomness (`INSTANCE_ID`, `COLOR`), MultiMesh custom data in the flame and scorch shaders, `blend_mul` with alpha, `hint_depth_texture`, draw order of water and flames, cost (estimate: weather 0.3 ms, water 0.3 ms, cells 0.1 ms).
## Not verified
- Shader compile in the real compiler, the look at night, import of the new PNGs (.import files written).

## Notes
- `fx` (FxState) also has a `weather` effect: use WorldWeather for the map weather only.
- Kit owners: `smoke_at(parent, pos, size, "dust")` for collapses; `handle.stop()` fades a fire or smoke out.

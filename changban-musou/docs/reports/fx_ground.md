# fx_ground: ground and sky effects (FxGround), 2026-12-22/23

Author: fx team, family GROUND AND SKY. Catalog section: `docs/FX_CATALOG.md` 2.2 (updated, see "Catalog changes").
Godot was never started. Nothing here was run in the engine.

## Files
| file | what |
|---|---|
| `next/game/scripts/fx/fx_ground.gd` | class `FxGround`: handlers, presets, pools, meshes (about 1250 lines) |
| `shaders/fx_pillar.gdshaderinc`, `fx_pillar.gdshader` (add), `fx_pillar_mix.gdshader` (alpha) | columns, 10 modes, tube mesh |
| `shaders/fx_tornado.gdshaderinc`, `fx_tornado.gdshader` (add), `fx_tornado_mix.gdshader` (alpha) | funnels, 7 modes, tube mesh made into a leaning funnel in the vertex stage |
| `shaders/fx_wall.gdshader` | upright tongues of flame, beams of light, wisps of wind, jets of water; each quad turns to the camera (also used for the flames of `patch_fire`) |
| `shaders/fx_spike.gdshader` | all spikes: ice, earth, crystal, thorn, lightning. The cone is built in the vertex stage from a baked mesh |
| `shaders/fx_wavecrest.gdshader` | crest mesh with vertex displacement, foam: water, lava, sand, ice |
| `shaders/fx_patch.gdshader` | persistent ground patch: fire, frost, poison, holy, dark, water |
| `shaders/fx_quake.gdshader` | crack decals: radial (quake) and a fissure that runs and branches (crack_line, quake_line) |
| `shaders/fx_strike.gdshader` | marks of a strike on the ground: lightning scorch, fire crater, light glow and ring, frost star |
| `shaders/fx_ground.gdshader`, `shaders/fx_ground_dome.gdshader` | shock ring, pulse rings, flare disc; energy dome |

## What each type draws
- `shockwave` modes: **ring** (colored ring + dust ring + sparks), **dome** (half sphere shell + ring + flash), **double** (two rings 0.14 s apart), **dust** (broad brown ring + two dust rings + rocks), **pulse** (three thin rings that run out + flare).
- `quake`: radial cracks that spread (Voronoi seams, glow cools), ring, dust ring, 26 rolling rocks, sparks, light. With `dir` or `mode: line`: a fissure along `dir` and 5 rubble bursts along it.
- `crack_line`: thin glowing fissure with side branches, embers that rise along it.
- `pillar` (8 additive slots, 6 alpha slots): fire tongues, light rays, five lightning forks (change 16 times a second), water geyser, spiralling wind lines, hex ice spire with facets, black smoke with red veins, green bubbles, rising dust with rocks, gold glitter. Each has its own radius profile in the vertex stage, a ground flare, and particles of its element.
- `tornado` (3 add, 4 alpha slots): leaning funnel that turns; debris (a burst every 0.45 s with `swirl` and `pull`, pulled along with the funnel by `slot_move`) per element. `drift` moves it, `follow` keeps it on the anchor (the finishers use `follow`).
- `wall`: fire, light, wind, water = a row of 22 upright quads that face the camera, grow from the middle outward and shrink at the end. ice and thorn = spikes in a line.
- `spikes`: four baked patterns (line 30 spikes, ring 26, field 34, cone 31) in one mesh each; `count` shows the first n of a random order; spikes grow with overshoot, start with a delay (line and cone rush forward), sink at the end.
- `strike`: lightning (jagged bolt of 16 points + a branch, flash, sparks, scorch), fire (a flame ribbon falls, burst, crater), light (beam ribbon + flare + motes), ice (lance falls, shards, frost star).
- `wave`: crest mesh (slow rise, crest, steep face with a lip) moves `reach` m along `dir`; spray every 0.07 s along the crest.
- `patch`: 6 ground patterns; extras: fire has tongues of flame (shared `fx_wall`), frost has small crystals (`fx_spike`), others have rising particles.
- `dust`: plume (column), wave (ring that rolls out), burst.

## Parameters and choices that differ from the catalog text (catalog updated)
- Colors: without `color` the natural colors of the element (fire orange ...). With `color` / `color2` the effect is recolored. `shockwave quake crack_line dust` use the hero palette.
- New optional keys: quake `mode` (`line`) and `width`; spikes `height_scale`; `dust_color` (ground effects); `follow` for pillar, tornado, patch.
- `spikes_*` presets: ice = cone, earth = line, crystal = field, ring = thorn ring, line = lightning line. Each of the 5 modes and 4 patterns appears in a preset.
- The finishers (`fx_finish.gd`) call: quake, shock_*, crack_line (`ring` expansion is theirs), dust_*, spikes (ring), tornado_* with `follow`, wall_wind, strike_*, patch_*, pillar_* with `ring`. All of these keys are covered.

## Pools (all names start with `g_`)
Props: g_pillar_a 8, g_pillar_m 6, g_tor_a 3, g_tor_m 4, g_wall 2, g_flames 3, g_spk_line/ring/field/cone 3 each, g_spk_wall 2, g_spk_frost 3, g_wave 2, g_patch 3, g_flat 16, g_dome 2, g_quake 8, g_scorch 16. Ribbons: g_bolt 16.
Bursts: g_spark 8 (long lived, 48), g_streak 12 (short sparks), g_flash 8, g_chunk 12, g_puff 12 (smoke and dust, 40 each).
I never emit into core pools (spark, flash, chunk ...): my tints cannot reach `Fx.hit()`. `_emit()` sets all 23 burst uniforms of `fx_burst` each time (`seed` is set by the core).
Pillar pools are larger than the 3 of the brief because the finishers place rings of 4 to 8 pillars. Hidden nodes cost nothing.
Costs for `fx.admit`: shockwave 5, quake 7, crack_line 4, pillar 8, tornado 12, wall 8, spikes 8, strike 6 + count, wave 8, patch 5, dust 3. Below 0.15 and prio < 2: skipped. Counts scale with the returned value.

## Verified by tool
- `python3 tools/check/shadercheck.py next/game` (port of the real shader compiler): 0 errors for all my shaders (it found two real errors earlier: `UV`, `NORMAL`, `VIEW` cannot be used in helper functions; fixed by passing them as arguments).
- `fxprev.py` (through a faster front end that compiles once, `/tmp/fx_prev/ground/fxp.py`, same GLSL conversion): every shader and every mode rendered with at least 3 frames of time and looked at. Images in `docs/reports/fx_ground_previews/` (copies of `/tmp/fx_prev/ground/*.png`).
  The preview cannot run the vertex stage geometry (tube profile, funnel lean, tongue billboards, spike cones, wave crest). It does run the vertex code per pixel, so the crack and wave normals are right, but the 3D shapes were not seen.
- Spike geometry: a Python port of the mesh generator and of the vertex stage of `fx_spike` with a small z-buffer rasterizer (`/tmp/fx_prev/ground/spikes_sim.py`, images `spikes_*.png`): shapes, density, delay, sink, and the empty ground discs before the start (fixed: `live`) were checked there.
- Tornado debris physics (swirl, pull, drag) simulated in Python; values tuned so the debris turns at about 4 rad/s at 1.5 m radius for a tornado of 2.2 m.
- Own static checks of `fx_ground.gd`: brackets, argument counts of all own calls and all `.bind()`s, undefined function names, duplicate locals, every uniform name that a handler sets exists in its shader (script that compares both), every `fx.*` method exists in `fx.gd`, the engine API names with `gdapi` (Color.srgb_to_linear, ArrayMesh.custom_aabb ...).

## Only read (not machine checked)
- `fx_ground.gd` was read three times as a compiler would. `tools/check/gdcheck.py` did not exist when I finished: **run it** (`python3 tools/check/gdcheck.py next/game`) and fix what it reports for `fx_ground.gd`.
- Vertex stages: positions of `fx_wall`, `fx_spike`, `fx_wavecrest`, `fx_pillar`, `fx_tornado` (written in the style of `fx_spark` and `fx_aura`, which ran in the engine).
- `POSITION` written in the vertex stage of `fx_wall` (same as `fx_spark`). Back-face normal flipping and `dFdx(VERTEX)` flat shading in `fx_spike` crystal and `fx_wavecrest`.
- Any look in the real scene: HDR levels, bloom, fog, the dusk light. The preview uses an ACES guess.
- The timing of all handlers with `fx.after()`, the pool wrap behavior under load, particle counts and sizes in the real camera.

## Known problems and risks
1. Not seen in the engine. The first run should look at: pillar water/ice (alpha tubes with `cull_disabled`: front and back faces blend in index order, so a bright back face can show through), tornado funnel lean, wave crest lip, spike sink at the end.
2. `fx_wall` has a `pv` uniform that only exists for the preview (remaps UV for the tube preview). Leave it at the default.
3. The earth and ice spikes are opaque and lit by a fake sun (`sun_dir` from `Fx._find_sun`). If the scene has no shadowed sun, the default direction is used.
4. Quake and crack decals are at y = 0.03, patches 0.035, flat rings from 0.05: flat ground only (as the architecture says).
5. `strike` with `count` above 16 is cut to 16. At 14 strikes in 0.7 s the 16 bolt ribbons are all in use; the oldest wrap.
6. Spikes use 12 sides: at distance the earth spike looks like a stack of rings (intended).
7. Lights: `Fx.light` has only 4 lights, round robin. Ring effects of the finishers overwrite them quickly; harmless.

## Requests to the lead
- Run `gdcheck.py` when it exists; run the warm up once in the engine (01:00 to 07:30) and look at the first frames of pillar_water, pillar_ice, wave_water, spikes_crystal.
- Core `Fx._emit` keeps uniforms of the last use in a slot. The core's own `hurt()` does not set `tint`; `launch()` sets a blue tint; so a `hurt` after a `launch` is tinted. Not my code, but easy to fix: set `"tint": Vector3(1, 1, 1)` in `hurt`.
- No core file change is needed for my family.

## Catalog changes (section 2.2 only)
Added: place defaults, color rule, quake `mode`/`width`, spikes `height_scale`, `dust_color`, `follow`, `dust` keys, the preset mode/pattern pairs of `spikes_*`, strike `count` limit.

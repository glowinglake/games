# fx_proj: projectiles and element hits (FxProj), 2026-12-23

Owner: fx team, family 2.6. Nobody started Godot. Everything below was written from code and checked with the engine free tools.

## Files
| file | what |
|---|---|
| `next/game/scripts/fx/fx_proj.gd` | class FxProj (module): `projectile(p, f) -> int`, `move(id, at, d)`, `end(id, hit)`, the types `proj_<kind>` and `hit_<element>` |
| `shaders/fx_proj_head.gdshaderinc` | shared vertex stage of the heads (quad placement: camera facing, along the flight, upright column, tilted plane), helpers |
| `shaders/fx_proj_add.gdshader` | additive heads: wave, fireball, bolt, orb, talisman, blade, ice, petals, spear, boomerang (one uniform `kind`, one pipeline) |
| `shaders/fx_proj_mix.gdshader` | alpha blend heads: tornado, water, meteor |
| `shaders/fx_proj_arrow.gdshader` | arrow and dart: no texture, no loop, thin shaft that never gets thinner than 1.5 pixels, bright tip, short streak |
| `shaders/fx_proj_trail.gdshader`, `fx_proj_trailmix.gdshader` | ribbon trail (additive) and smoke trail (alpha). They include `fx_ribbon.gdshaderinc` (the lead's modes), point 0 is the head |
| `shaders/fx_impact_bit.gdshader` | particle draw shader for shaped pieces: shard, petal, leaf, drop, bubble, flame tongue, paper scrap (`shape` uniform; colour comes from the burst `tint`) |
| `shaders/fx_impact_ring.gdshader` | impact ring through FxProps: shock, splash (droplets), rays (light), frost (spikes); can lie flat (`tilt`) |
| `docs/FX_CATALOG.md` section 2.6 | rewritten: new keys of `proj_*`, default radius/colour/speed/time per kind, limits |

## How it works
- 24 slots (`MAX_LIVE`). A slot = a head `MeshInstance3D` (one QuadMesh, three ready materials: arrow, add, mix; the right one is set at spawn), a trail `MeshInstance3D` (the ribbon grid of FxRibbons, own material), and up to 3 shared `OmniLight3D`s for fighter projectiles of big kinds (fireball, meteor, orb, bolt, ice, wave, talisman, petals).
- id = (serial << 5) | slot, so a late `move`/`end` with an old id never touches a new projectile. `-1` is always ignored.
- Full pool: oldest dying slot, then the oldest live slot of the lowest priority (soldier arrow 0, projectile without fighter 1, fighter projectile 2). A new soldier arrow that finds only better slots is dropped (returns -1). This is a small change of "reuse the oldest" on purpose, so a volley of 30 arrows cannot kill a hero fireball.
- The head shows at the first `move` (or at `p.pos`). The node basis x axis is the flight, so the shader knows the direction without a uniform. Only `age` is set per frame for the animated heads; arrows set nothing per frame (only the transform).
- Trail: a history of 12 points with equal spacing (tested in Python), uploaded once per frame in `tick`. Arrows get a trail only when they belong to a fighter and fewer than 11 arrows live. `end(id, false)`: the trail closes up to the head and fades in 0.26 s (the head fades in 0.07 s). `end(id, true)`: head off, impact, trail fades the same way.
- Drips: fireball and meteor (embers), talisman (gold), petals (pink), tornado (dust at the feet) emit a small burst every 0.085 s (0.2 s dust); at most 3 projectiles do it at the same time and only when `fx.quality > 0.35`.
- Impacts (`_impact_at`), one recipe per kind, each calls `fx.admit(cost)` first (`ic` in the spec table; arrow 0.6 ... meteor 12): sparks, shards, drops, petals, paper, flame tongues, ember rain, smoke, flash, ring (FxProps), lightning arcs (FxRibbons mode 1), `fx.light`. The meteor uses `fx.slam` (cracks and chunks of the lead) plus own fire and smoke. The tornado ends with `fx.land` and swirling streaks.
- `proj_<kind>` types: start `projectile` + own tick that moves it along `dir` for `time` at `speed` (or `reach / time`), fan of up to 7 (`count`, `spread`), ends with `end(id, impact)`. Warm up: the entry draws the head and the impact in the same frame (so every pool and pipeline is drawn once) and ends 0.03 s later.
- `hit_<element>` types: registered as real types (not presets) because `Fx.hit_fx` tests `_types.has("hit_" + element)`. Cost 3 each. Per frame: the first 5 hits are full, hits 6 to 10 only make the first emit with half the count, more than 10 are dropped (not for prio 2). Fire: embers + 3 flame tongues. Ice: 9 shards + flash. Lightning: 1-2 arcs (ribbons) + flash + sparks. Wind: leaves + curved streaks (`swirl`). Water: drops + ring. Poison: green puff + bubbles. Light: rayed flare + sparks. Dark: purple smoke + dark red sparks.
- Own pools (all built in `setup`): 12+8+6+10 spark pools (spark, ember, streak, trail spark), flash 8 and flare 4, bits shard 6 / petal 4 / leaf 4 / drop 6 / bubble 3 / lick 6 / paper 3, smoke dark/green/ash/mist 4+4+3+4, props ring 10, ribbons arc 12. About 100 GPUParticles3D that are hidden when idle. Nothing is created after `setup`.

## Verified by tool
- `tools/check/shadercheck.py next/game` (a port of the Godot 4.8 shader compiler): all 8 shader files and the include are clean. The run still reports 1 error in `fx_slash_core.gdshaderinc` (not mine). Its script check says that every `set_shader_parameter` name in `fx_proj.gd` is a uniform of some shader.
- A Python cross check (own script) of every `set_shader_parameter` name per function against the uniforms of the right shader, of the dictionary keys given to `fx.sm`, `props.add` (`u`) and of every `fx_burst` uniform used in the burst recipes: no unknown name.
- A Python port of the trail history: equal spacing 0.309 m at 20 m/s with 60 FPS, length matches the setting.
- `tools/fxpreview/fxprev.py` renders, in `/tmp/fx_prev/proj/` (looked at all of them, improved the heads until they read): `f_*.png` (wave, fireball, bolt, orb, talisman, blade, ice, petals, spear, boomerang, tornado, water, meteor: 4 time frames each, with the default colours and glow of the code), `arrow.png` (arrow, far arrow, dart, fire arrow), `trail.png` and `trail2.png` (flame, energy, water, ice beam with glints, light, wind, poison, petal trail; 3 times), `trailmix.png` (smoke, 3 times), `bit.png` and `bit2.png` (7 shapes, flame/shard/petal at 3 ages), `ring.png` and `ring2.png` (4 styles at 3 times). m*.png and g*.png are contact sheets.

## Only read (not verified by a tool)
- All of `fx_proj.gd`. `gdcheck.py` does not exist yet. I read the file twice as a compiler (argument counts against `fx.gd`, `fx_props.gd`, `fx_ribbons.gd`; typed `:=`; ternaries; lambdas in `register`; packed array copies are written back).
- Everything that moves in the engine: GPU bursts (the compute shader `fx_burst` cannot be previewed), the shape and width of the trail ribbons, the lights, the rings through FxProps, the eviction policy, the warm up path.
- The look of the draw shaders in the real renderer. The preview uses a different tone mapper (ACES prescale 0.62) than the game (AgX, exposure 0.9, white 6). Glow values (`int` in the spec table) may need a pass in the engine.
- `PackedVector4Array` into `uniform vec4 pts[24]` (the lead's FxRibbons does the same).
- Reversed `smoothstep(edge0 > edge1)` is used a lot, like in the lead's `fx_smoke` and `fx_spark` (they ran on Metal).

## Known problems and limits
- The trail ribbons use the lead's `fx_ribbon.gdshaderinc`, so a change of its modes changes my trails. The poison mode looks blotchy in the preview because the preview noise is not the game noise.
- The boomerang flies the path that the engine gives; the picture does not know a return trip (it only needs `move`).
- The talisman, bolt and spear are drawn along the flight, so they are thin when the camera looks along the flight. This is correct but less readable at that angle.
- More than 24 live projectiles: the oldest soldier arrows go first. A big volley (more than about 20 arrows plus other projectiles) will show fewer arrows. One constant: `MAX_LIVE` (and 5 bits in the id, so 32 is the maximum).
- An arrow that hits the ground gets only a small spark burst (and only when fewer than 12 arrows live).

## Requests to the lead and the engine
1. Engine: call `Fx.projectile_end(id, hit)` for every id, call `Fx.projectile_move` at least once after `Fx.projectile` (or give `pos` and `dir` in `p`), pass `color` (may be ""), `element`, `radius`, `team`. For `visual("arrow", ...)` pass `f = null`.
2. Lead: keep `hit_<element>` in `_types` (they are not presets), and keep the `Fx.hit_fx` call `play({"type": "hit_" + element, "pos": ..., "dir": ..., "heavy": ...}, null)`.
3. Lead: `Fx._clear_all` runs 2 frames after the last warm up batch. The `proj_*` and `hit_*` handlers draw everything in one frame when `warm` is true, so this is enough.
4. Lead (optional): a persistent light API (`fx.light` fades over 0.3 s, so it cannot follow a projectile). I used 3 own `OmniLight3D` nodes under Fx instead. Tell me if you want them to go through your light ring.
5. Checker: when `gdcheck.py` exists, run it on `next/game/scripts/fx/fx_proj.gd` again.

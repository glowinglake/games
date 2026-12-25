# fx_spirit: phantoms and spirit beasts (FxSpirit), 2026-12-23

Owner: fx family author "spirit". Godot was never started. Everything here was made and checked with `fxprev.py`, `shadercheck.py`, `gdapi.py`, and small Python ports of my own math.

## Files
| file | what |
|---|---|
| `next/game/scripts/fx/fx_spirit.gd` | class `FxSpirit`: all handlers, pools, mesh builders, beast logic (about 1100 lines) |
| `next/game/shaders/fx_phantom.gdshader` | phantom weapons: one MultiMesh shader, motion computed in `vertex()` |
| `next/game/shaders/fx_ghost.gdshader` | afterimage shell: rim light, noise dissolve, style parameters |
| `next/game/shaders/fx_beast.gdshader` | SDF sprites, `kind` uniform: 0 dragon head, 1 tiger head, 2 phoenix head, 3 wolf, 4 crane, 5 serpent head, 6 phoenix wing, 7 moon, 8 claws, 9 ring, 10 orb |
| `next/game/shaders/fx_spirit_ribbon.gdshader` | ribbon for beast bodies: includes `fx_ribbon.gdshaderinc`; `xmode` 0 = the standard modes, 20 tiger, 21 serpent, 22 crane, 23 wolf fur, 24 dragon |
| `docs/FX_CATALOG.md` section 2.4 | rewritten (parameters, patterns per beast, one extra preset `afterimage_ice`) |

## Types and presets (all registered in `register()`, all have handlers)
- `phantom_weapons`: phantom_swords, phantom_spears, phantom_halberds, phantom_rain, phantom_fan.
- `afterimage`: afterimage, afterimage_gold, afterimage_dark, afterimage_fire, afterimage_ice (extra).
- `spirit`: spirit_dragon, spirit_tiger, spirit_phoenix, spirit_wolf, spirit_crane, spirit_serpent.

## How it works
**phantom_weapons.** One `ArrayMesh` holds six weapon kinds (sword spear halberd arrow fan dagger, built from lofted diamond sections, tables in `WEAPONS`), a 12 step trail strip, an impact star quad, and a glow quad. `UV2.x` tags the part, `COLOR.r` is the material brightness.
Two `MultiMeshInstance3D` sets of 16 instances; `INSTANCE_CUSTOM` = (index, 3 randoms). The CPU sets about 20 uniforms at the start and `t` every frame; `visible_instance_count` = count. The vertex shader computes: hover slot (ring, arc, rain, fan), appear (scale and dissolve),
bob, pull back, flight (ease in, small arc) to a point near `target`, plant, trail (the strip follows the same analytic path backwards), flash star at the strike, dissolve at the end. Parts of other kinds, and instances at or above `count`, are moved out of the clip volume.
The blade flat faces the camera side (thickness axis near the fighter forward). Kind `auto` reads `f.weapon["type"]` (word lists in `KIND_WORDS`), then `f.data.stance`. Target = `f.lock_target` when it is ahead and near, else `reach` ahead. Cost 12. Up to 4 spark bursts and 2 lights per effect.
**afterimage.** Own pool of 10 `MeshInstance3D` (not FxProps: the mesh must be swappable for `f.fx_ghost_mesh()`). Without it: a procedural humanoid (tapered capsules, robe, topknot, weapon bar, stride pose, scaled by `data.height`, 5.7 degree lean). `count` ghosts by `fx.after(k * gap, ...)`, each placed where the fighter is then
(a `WeakRef` guards a freed fighter). Earlier ghosts start dimmer. Cost 5.
**spirit.** Max 2 beasts (a third ends the oldest). Every beast = ribbons (pool `sp_rib`, 12) + SDF sprites (props pool `sp_sprite`, 10) + a few bursts and one light. Body ribbons follow the head path with a lag (the path is extended in a straight line before 0 and after 1, so a body can pour out of the sky) plus a travelling wave, 24 points.
Profile sprites turn toward the way they travel on screen (`face` and `tilt` from the camera basis). Cost 14.
dragon: dive/circle/rise/fly, 3 ribbons + head with horns, whiskers, mane. tiger: ground arc pounce, striped streak, roaring face, claws, ring, dust. phoenix: rise/circle/dive/fly, 2 flapping wing sprites, head, glow core, 3 flame tails, falling embers. wolf: howl (moon, wolf silhouette, 2 sound rings) then leap with fur ribbons; or pounce only. crane: flap animated side silhouette + 3 trails. serpent: slither, rear, strike, scale ribbon.

## Verified by tool
- `tools/check/shadercheck.py` on all four shaders: 0 errors, 0 warnings (it found a real bug: I had redefined the built-ins `PI` and `TAU`; fixed). The project-wide run also checks the `set_shader_parameter` names of `fx_spirit.gd`: no complaints.
- `tools/check/gdapi.py` (class reference 4.8): every engine class, member and global function I use was looked up and exists (it showed that `step()` is not a GDScript function; removed).
- `fxprev.py` (GLSL compile and fragment look), images in `/tmp/fx_prev/spirit/`, all looked at:
  `beast_*.png` (all 11 kinds, 3 states each: dragon open 0/0.6/1, tiger open, phoenix, wolf pose 0/0.5/1 and howl, crane flap -1/0/1, serpent open, wing, moon, claws reveal 0.3/0.7/1, ring 0.15/0.5/0.9, orb), `ph_weapon.png` (t 0.1 0.3 0.55 0.85), `ph_trail.png`, `ph_flash.png`, `ph_glow.png` (3 times each),
  `ghost.png` (5 styles x 3 times), `rib.png` (5 ribbon modes, tiger at 2 times). I changed the art several times after looking (dragon head, phoenix head, wing, crane wings, serpent, claws mask bug, ribbon patterns).
- Python ports of my own code (read by me, they are copies of the logic, not the real code): `meshprev.py` builds the weapon lofts and the humanoid from the real `WEAPONS` table (parsed from the .gd file) and renders them: `weapons.png`, `weapons2.png`, `humanoid.png`.
  `phsim.py` ports the vertex logic of `fx_phantom` and plots weapon origin and direction over time: `phsim_*.png` (ring/swords, arc/spears, rain/arrows, fan/daggers): halo, pull back, flight, planting are as designed. `pathprev.py` plots the beast paths and body lag: `paths.png`, `paths_a.png`.
- Code read twice by me as a compiler (names, argument counts, `:=` with Variants, scopes, packed arrays by reference, Callable.bind targets, uniform names against the shaders).

## Only read, not verified (no engine run)
- All GDScript has not been parsed by any tool (`tools/check/gdcheck.py` does not exist yet). Please run it when it is ready.
- The vertex stage of `fx_phantom` (POSITION override, `UV2`, `COLOR`, `INSTANCE_CUSTOM` of a MultiMesh with `use_custom_data`) and the vertex stage of `fx_beast` (billboard, rotation, mirror) are checked by the shader checker and by my port, not by a render. fxprev cannot draw real meshes.
- The look of whole beasts (sprites + ribbons together), timing, sizes (dragon head 3.8 m, phoenix wing span 7 m, crane 6.5 m, tiger face 3.8 m), colors and brightness (ribbon intensity x1.8, sprite x1.4) are guesses to tune in the engine.
- The sprite position lags the ribbon by one frame (props apply `pos` in their own tick). At 20 m/s that is 0.3 m against a 3.8 m head. Not fixed.

## Known problems and limits
- Phoenix wing is a swept fan of feathers; flapping is a rotation of the sprite, so it reads as a wing from behind or front, less from the side.
- Wolf, dragon and phoenix details are small at 20 m; the silhouettes are readable, the inner details (teeth, whiskers) only up close.
- `fx_ghost_mesh()` meshes with another vertex format (skinned, tangents) compile one extra pipeline at first use (a small hitch). The ghost shader uses `cull_back`; a mesh with flipped winding shows its inside.
- The warm up plays only one `spirit_*` preset (the warm up dedupes presets by `style/mode/kind`), which is enough because all beasts use the same shaders and pipelines.
- Presets carry beast colors; a hero author who wants the palette must write `"color": "fx"`.

## Requests to the lead
1. Run `gdcheck` on `fx_spirit.gd` when it exists. 2. Other owners' shader errors found by `shadercheck` (not mine): `fx_circle.gdshader:17` redefines `TAU` (a built-in); `fx_slash_core.gdshaderinc:68` uses `UV` in a helper function. 3. `fxprev.py` does not define `PI` and `TAU`, so shaders that use the built-ins fail in the preview unless a prelude is added (I patch a temporary copy).
4. Optional for the fighter: `fx_ghost_mesh() -> Mesh` (pose snapshot, feet at the origin, facing +Z, with normals), `lock_target` is read when present, `weapon["type"]` and `data.stance` pick the phantom kind. 5. Engine: call `Fx.tick` with game time, as already planned; hit-stop slows phantoms, ghosts and beasts too.

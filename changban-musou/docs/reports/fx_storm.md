# fx_storm: storms, symbols and sound (FxStorm), 2026-12-23

Owner: fx team, family STORMS, SYMBOLS AND SOUND. Catalog: `docs/FX_CATALOG.md` section 2.3 (updated, see "Catalog changes").
Godot was never started. Everything below says how it was checked.

## Files
- `next/game/scripts/fx/fx_storm.gd` (class `FxStorm`, about 560 lines): module, pools, handlers, presets.
- Shaders in `next/game/shaders/`:
  - `fx_petal.gdshader`: draw shader of all storm pieces (one material per kind, `kind` uniform 0..10: petal feather leaf snow ember spark ash paper ink bubble rune).
  - `fx_arrow.gdshader`: one arrow (styles plain, fire, ice, light), drawn in metres along the velocity.
  - `fx_sound.gdshader`: a ring of sound on a plane (styles drum roar bell qi, `rev` = contracting ring).
  - `fx_circle.gdshader` (+ `fx_circle.gdshaderinc`, shared 2D helpers and the rune generator): the 8 ground symbols.
  - `fx_banner.gdshader`: a flying war banner (particle draw). `fx_banner_ring.gdshader`: rising rings on an open tube (mode 0) and the flame ring on the ground (mode 1).
  - `fx_charge.gdshader` (particle process shader, analytic spiral to a point) and `fx_charge_draw.gdshader` (streak that brightens on the way in).
- `docs/FX_CATALOG.md` section 2.3 only.

## Types and presets (all registered in `register()`, all handlers defined)
| type | presets | cost | what it makes |
|---|---|---|---|
| `storm` | storm_petal feather leaf snow ember spark ash paper ink bubble | 8 | GPU burst pool per kind (3 slots, 100 pieces), `fx_burst` with `swirl` and `pull`, `stagger` spreads starts over `time`, `follow` moves the slot with `fx.slot_move` each tick |
| `sound_wave` | sound_drum roar bell qi | 6 | props rings (`st_sound`, 14 slots), `count` rings delayed with `fx.after`; drum = ground ring + dust + light, roar = rings that fly forward, bell = thin sparkling rings, qi = soft rings that rise |
| `arrow_rain` | arrow_rain, _fire, _ice, (+ _light) | 10 | `fx_burst` pool with `stick`, one pool per style, dust burst at the landing time, fire/ice/light add embers, snow glints or sparks and a light flash |
| `circle` | circle_talisman bagua magic seal lotus sun moon star | 8 | prop `st_circle` (plane, `fx_circle`), rotates, fades in fast, rises 0.3 m, fades out, + a few accent pieces |
| `banner_aura` | banner_aura, banner_aura_gold | 10 | ground flame ring + looping rising rings (props) + pennants and embers (bursts in 2.5 s parts, they follow the fighter) |
| `charge` | charge, charge_fire, charge_light | 5 | `fx_charge` pieces spiral in, a ring shrinks to the point, flash + light at the end |
| `power_up` | power_up, power_up_gold | 5 | 3 rings rise on a tube, ground ring, rising sparks |
| `rune_burst` | rune_burst | 5 | glyphs fly out in a sphere, flash, ring |
Extra beyond the catalog: preset `arrow_rain_light`, storm kind `rune`.

## Catalog changes (section 2.3 only)
Defaults and limits written out (time at most 5, count caps), `at` defaults, `follow` defaults (banner_aura, charge: true), new preset `arrow_rain_light`, new storm kind `rune`. No parameter was renamed.

## Verified by a tool
- **shadercheck** (`tools/check/shadercheck.py`, a port of the Godot 4.8 shader compiler and preprocessor): 0 errors on all 8 shaders and the include. It found one real error that the WebGL preview cannot see (`TAU` is built in, my own constant was a redefinition); fixed (renamed `FXTAU`).
- **fxprev.py** (WebGL), every shader rendered and looked at, 3 or more time frames for the animated ones. Images in `/tmp/fx_prev/storm/`:
  - `pieces_sheet.png` (all 11 kinds), `petal_<kind>.png` (6 random/age variants each)
  - `arrow_<style>.png`, `arrow_combo.png` (flying and stuck, 5 frames)
  - `sound_combo.png` (4 styles x 4 frames)
  - `circle_sheet.png` (8 modes, 2 frames each), `circle_<mode>.png` (4 frames)
  - `misc_combo.png`: pennant, rising rings (power_up and banner), ground flame ring, charge streak
  - `view_storms.png`: top view check of sizes and density (scatter of the Python simulation, not a render of the shader)
  The preview cannot show: 3D flipping of pieces (vertex stage), perspective, bloom, MetalFX, the particle shaders.
- **gdapi** (`tools/check/gdapi.py`, 4.8 class reference): `Color.srgb_to_linear`, `Vector3.cross`, `Array.find`, `PackedInt32Array.append_array`, `Callable.bind`, `PlaneMesh.size`, `ArrayMesh.add_surface_from_arrays`, `Basis(x, y, z)` exist with the signatures I use.
- **Python checks of my own** (`/tmp/fx_work`): uniform names in the script against the uniforms of every shader (all match; `seed` is set by `Fx.emit`); every `KIND` entry has all 18 keys; tabs only; brackets balance.
- **Python copy of the `fx_burst` process step** (`/tmp/fx_work/sim2.py`), used to tune the storms. With swirl = v*d and pull = v*v/R (v = 2 PI turns R), a piece settles on a circle of radius R. Median radius over the life, in shares of R: petal 0.72, leaf 0.75, paper 0.71, ember 0.58, snow 0.9; 90th percentile 0.88 to 1.26. Median height in shares of `height`: rising kinds 0.3 to 0.45 (90th 0.6 to 0.85), falling kinds 0.8 (they come down during the life).
- **Python copy of an arrow flight** (`sim_arrow.py`): fall time 0.48 to 0.58 s from 16 m, landing center within 0.6 m of the target before the drift factor 0.84 was added.

## Only read (not run anywhere)
- All GDScript. Read twice line by line as a compiler: types, argument counts of every call (`fx.emit`, `fx.props.add`, `fx.after(...bind...)`, `_sound_ring` 9 arguments, `_arrow_land` 8), `:=` only with typed right sides, no Dictionary key that clashes with a Dictionary method, pool names exist before use (`st_<kind>`, `st_arrow_0..3`, `st_adust`, `st_charge`, core `puff flash flash_c`), preset types are registered types.
- `tools/check/gdcheck.py` does not exist yet: not run. Please run it on `fx_storm.gd`.
- Behaviour in the engine: the particle shaders (`fx_charge`, the `fx_burst` swirl and stick paths with my numbers), the 3D flip of pieces, the look under MetalFX and bloom, the real cost. Not measured.

## Design notes
- Draw material uniforms of a burst pool are shared by its slots. Per-use colors travel in the particle tint: `tint` and `tint2` (linear values, converted with `srgb_to_linear` in script), each piece gets a random mix.
- A dead or never started particle may keep a zero matrix. My draw shaders hide a piece when `age < 0`, `life <= 0` or `age > life`, and every shape also fades to zero alpha at the end of life.
- Every `emit` sets all 23 `fx_burst` uniforms (`_burst_params`), so a slot never keeps a value of an earlier use.
- Pool hide time is the pool life (storms 5.3 s). Storm `time` is clamped to 5 s, banner_aura repeats its pieces in 2.5 s parts.
- Circles are upright for a camera behind the fighter (yaw = fighter yaw + PI).

## Known problems
- Not seen in the engine. Sizes (petal 0.28 m, feather 0.52 m, leaf 0.3 m, snow 0.12 m, paper 0.4 m) come from a projected scatter test, not from a render.
- A `follow` storm: pieces that wait for their `stagger` start where the storm began, so on a fast mover they stream in from behind. This is how `fx_burst` works.
- `fx_burst` swirl needs `EMISSION_TRANSFORM[3]` to follow the node every frame (`slot_move`). I believe `GPUParticles3D` does that, but it is untested.
- The `roar` ring is a vertical ring: when its radius is larger than the head height the lower part is hidden by the ground, so it reads as an arch.
- The `drum` and `qi` rings are big planes (up to 16 m wide) with additive blend: fill rate is moderate for a short time.
- Arrow landing dust uses its own random positions (core `Fx._emit` overwrites `seed`), so dust does not sit exactly under an arrow.

## Requests to the lead
1. Run `gdcheck` on `fx_storm.gd` when it exists.
2. If `fx_spark`, `fx_flash`, `fx_smoke` are ever seen drawing at the world origin, add the same guard (`INSTANCE_CUSTOM.y <= 0.0`) as in my vertex stages.
3. Optional: let `Fx.emit` take a `seed` from the caller, and an optional hide time (storm slots stay "visible" for 5.4 s after each use).

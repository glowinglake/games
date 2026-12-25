# fx_blade: FxBlade family report (2026-12-23)

Section 2.1 of `docs/FX_CATALOG.md`: `trail`, `crescent`, `thrust`, `slash`. Godot was never started.

## Files
| file | what |
|---|---|
| `next/game/scripts/fx/sword_trail.gd` | SwordTrail: 15 styles, new API |
| `next/game/shaders/fx_trail.gdshader` | ribbon shader, `mode` uniform 0..14. Modes 0 to 2 are the old code |
| `next/game/scripts/fx/fx_blade.gd` | FxBlade: handlers, presets, pools, warm up swing |
| `next/game/shaders/fx_slash_style.gdshaderinc` | 9 stroke looks (energy flame ice lightning wind ink dark light petals) |
| `next/game/shaders/fx_slash_core.gdshaderinc` | geometry: kind 0 crescent, 1 arc/ring band, 2 cut lines (1, X, 3 claws) |
| `next/game/shaders/fx_slash_wave.gdshader` | additive shell (crescent, arc, cuts) |
| `next/game/shaders/fx_slash_wave_mix.gdshader` | alpha blend shell for `ink` and `dark` |
| `next/game/shaders/fx_thrust.gdshader` | layer 0 streak, 1 speed lines, 2 tip ring; 6 styles |
| `docs/FX_CATALOG.md` | only section 2.1: color default of `trail`, `hold`, `tilt` |

## SwordTrail API
- `push(base, tip, dt, active, style: Variant = 0)`: style is an int (0 blade, 1 heavy, 2 musou, up to 14) or a name. Old calls work unchanged.
- `set_style(name, color)`, `apply_entry(e, palette)`, `set_colors(core, mid, tail)`, `clear_style()`.
- Added: `hold(secs) -> int` (forces the ribbon on, for the Fx `trail` type), `clear_style(gen)` (does nothing if a newer entry started), `style_name()`.
- `apply_entry` reads `style color color2 width life glow`. `color` omitted (or `""`) keeps the style colors (as the shipped blade look); name, `#rrggbb`, palette key, element, or `[r,g,b]` are resolved here.
  Colors are made HDR like the shipped ones: body mid = 3 c^2, tail = 1.2 c^3, core = 4 x (c2, or c mixed 60% to white).
- A style set by `set_style`/`apply_entry` wins over the style of `push` until `clear_style()`. It is applied when the next swing starts, or at once while the ribbon is on.
- `width` moves the hilt side of the ribbon (the tip edge stays), `life` scales the tail (0.06 to 0.55 s), `glow` scales brightness.

## Types and presets (all registered in `FxBlade.register`)
- `trail` + 15 presets `trail_<style>`: uses `f.fx_trails()` (`hand` r l both), `apply_entry` + `hold(time)`, then `clear_style` after `time` via `fx.after`. Without `fx_trails()` it does nothing.
  In the warm up it draws one test swing on its own SwordTrail (child of Fx), so the trail shader is compiled during the black fade.
- `crescent` (modes flat up diag_l diag_r x; 9 styles; ink and dark use the alpha pool), a plane that grows and flies `reach` m, motion streaks in the shader, 3 spark bursts behind it, a light for flame, lightning and light.
  Presets: crescent_flat up diag x flame ice lightning wind ink dark light (diag = diag_r).
- `thrust`: streak (axis billboard) + speed lines + ring at the tip (after 18% of the life) + flash + sparks + light. `count` > 1 = barrage with random spread over `time`. Presets thrust_spear flame ice light wind barrage.
- `slash`: arc (sweeping head, tilt 18), ring (360), cross (X), claw (3 scratches), flurry (up to 16 short cuts, staggered). Presets slash_arc cross flurry claw ring.
- Pools (props): bl_cres 6, bl_cres_m 3, bl_arc 5, bl_arc_m 3, bl_cut 20, bl_cut_m 6, bl_streak 8, bl_lines 6, bl_ring 8. Costs: trail 2, crescent 4, thrust 3 per thrust (max 4 counted), arc/cross/claw 3, flurry 6. Every handler skips below q 0.15 (not prio 2).

## Verified by tool
- `python3 tools/check/shadercheck.py next/game` (port of the Godot 4.8 shader compiler, also checks `set_shader_parameter` names): 0 errors. It found one real error (UV used in a helper function); fixed.
- `tools/fxpreview/fxprev.py` (official, no GLSL error) on: all 5 trail sheets (15 styles), crescent additive and mix sheets, arc, ring, cuts (3 sheets), thrust layers 0, 1, 2. Images in `/tmp/fx_prev/blade/`: `trail_all.png` (15 styles x 3 ages), `slash_wave_add.png`, `slash_wave_mix.png`,
  `slash_arc.png`, `slash_ring.png`, `slash_cuts.png`, `slash_cuts2.png`, `slash_cuts_mix.png`, `thrust_a.png`, `thrust_b.png`, `thrust_c.png`, `thrust_d.png`. I looked at every image and changed the shaders until the styles differ.
  (The sheet `trail_poison_light_spirit` hit the 120 s limit once because the machine load was 70 to 190; a second run passed.)
- Pixel test: blade, heavy and musou of the new `fx_trail.gdshader` against the old one (`game/shaders/fx_trail.gdshader`), 9 panels (3 ages each): maximum difference 0. The shipped look is unchanged.
- Cross check of uniform names between scripts and shaders was done by reading and by shadercheck.

## Only read (not run)
- All GDScript (`sword_trail.gd`, `fx_blade.gd`) was read twice as a compiler. `tools/check/gdcheck.py` does not exist yet, so no static GDScript check ran.
- Props, pools, `fx.emit` parameters, timers, `fx.after` with `bind`, the warm up swing, and the engine side of `apply_entry`/`hold` are not run.
- Colors on screen: the preview tonemap is not the engine tonemap and has no bloom. The old shipped shaders also blow out to white in it. I lowered the glow of the new crescent, slash and thrust shaders so the patterns show; the real brightness is unknown.

## Known problems
- Trail `ink` and `dark` darken the screen with the screen texture (the ribbon already read it before). Crescent, arc and cuts of ink and dark use alpha blend: they darken by alpha, not by multiplying the screen.
- The preview shows the trail as a straight strip. The real arc ribbon (Catmull-Rom, face factor `thin`) is not previewed. Pattern sizes (noise tiles per metre) may need a small tuning in the engine.
- Noise-based patterns use the engine noise texture (simplex) while the preview uses a value-noise stand-in. Hash-based patterns (lanes, scales, facets, bubbles) were preferred where possible.
- Plane meshes of props have a flat AABB; camera-facing quads can be culled a little early at the screen edge.
- `thrust` with `style: lightning` has no preset (not in the catalog).

## Requests to the lead
1. Fighter (engine/factory): `fx_trails()` and `fx_anchor()` (see `docs/reports/requests.md`). For `trail` entries handled by the body: call `trail.apply_entry(e, palette)` when the entry starts, keep calling `push(..., active)` for `dur`, and call `clear_style()` when it ends.
   Pass the style name as `style` to `push` (the parameter is a Variant now) or via `apply_entry`.
2. Run `python3 tools/check/gdcheck.py next/game` when it exists and send me the lines for `fx_blade.gd` and `sword_trail.gd`.
3. After 01:00 (engine allowed): one run that plays every `trail_*`, `crescent_*`, `thrust_*`, `slash_*` preset on a hero; check the brightness and the noise scale of the 12 new trail styles.

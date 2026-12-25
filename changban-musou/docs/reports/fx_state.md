# fx_state: status, warning and world effects (FxState), 2026-12-23

Owner: fx team, family STATE, WARNING AND WORLD. Catalog section 2.5 is updated (new text: limits, shapes, `color`, `follow`, preset values, `progress`).
Godot was never started. Nothing here ran in the engine.

## Files
- `next/game/scripts/fx/fx_state.gd` (class FxState, 1250 lines): all code, all pools, all handlers.
- Shaders (`next/game/shaders/`):
  - status: `fx_status_swarm.gdshaderinc` (shared code), `fx_status_swarm.gdshader` (additive), `fx_status_swarm_mix.gdshader` (alpha), `fx_status_shell.gdshader`, `fx_status_shield.gdshader`, `fx_status_ring.gdshader`, `fx_status_column.gdshader`
  - warn: `fx_warn_ring.gdshader`, `fx_warn_glyph.gdshader`
  - `fx_telegraph.gdshader`, `fx_base.gdshader`
  - weather: `fx_weather.gdshaderinc` (shared code), `fx_weather.gdshader`
  - screen: `fx_screen2.gdshaderinc` (shared code), `fx_screen2.gdshader` (canvas_item)

## Types and presets (all registered in `register()`)
`status` + 13 presets, `warn` + 4, `telegraph` + 6, `base_capture` + 2 (`base_captured`, `base_lost`), `weather` + 7, `screen` + 6.
Engine methods: `status status_off status_clear warn telegraph telegraph_set telegraph_end base_mark base_clear weather screen` (signatures as the stub).

## How it is built (and why it differs from the brief)
The brief suggested GPU particle emitters from `cont_new` and `FxProps` follow props. I used two other tools, for three reasons:
1. `FxProps` and `FxRibbons` hand out slots in a ring. A status that lives 10 s would be overwritten by the 10th later effect, and its `stop(id)` would kill someone else's prop. So status, telegraph and base use their own pools with a free list.
2. A sprite swarm needs no particle compute, is deterministic, follows the fighter exactly (no trail behind a running fighter), and can be previewed with the same math.
3. Weather in a world fixed repeating box needs no respawn logic, so the density is the same everywhere and nothing is left behind when the camera moves.

- **Sprite swarm** (`fx_status_swarm*`): one mesh of 24 camera facing quads (UV2 and COLOR hold per quad randoms and the index). The vertex shader computes the position, size, roll and alpha of each quad from `style`, the index and TIME (loops of random places, so no repeat feel). The fragment shader draws the glyph: 5 point star (stun), Z (sleep), cross and sparkle (regen), streak and chevron (atk_up), down arrow (weak), eye and wisps (fear), drop (slow), bubble and mist (poison), flame tongue and ember (burn), 4 point flash (shock), cold mist (freeze), gold shard (guard_break). One draw call per status.
- **Bodies**: freeze = a unit sphere cut into 26 crystal facets by a spherical Voronoi (facet edges, rim, spec, frost at the feet) plus 13 flat shaded ice crystals (CPU mesh); armor = gold hex shield (hex cells shimmer, glint sweeps, rim); rings (slow swirl, weak cracked halo, guard break cracked ring, stun halo); columns (atk_up red rising rings, regen green waves).
- **shock** also draws 6 point lightning ribbons (`FxRibbons` mode 1, 0.15 s life, they follow the fighter through the `update` callable), about 7 per second per fighter, through `admit(0.4, 0)`.
- **Pools**: each of the 13 kinds has 10 slots (= the cap of 10 fighters, one status of a kind per fighter). Hard cap 10 fighters (a record for the world counts as one). Statuses are admitted with `admit(3, 1)` when they start; below 0.15 they get nothing, below 1 they get fewer sprites. Remove at `time` (game time), `status_off`, `status_clear`, fighter freed, or `alive()` false. Fade in 0.25 s, fade out 0.35 s. Scale from `data.height`.
- **warn**: ring on the ground that tightens (light, heavy, unblockable) or grows (musou) with inward ticks or rune rings, a star flare that follows `hand_r` and grows to the strike, a red pulsing "!" over the head (unblockable), a small light (heavy and up). `FxProps` pools, all short lived. `admit(3, 2)`.
- **telegraph**: one plane per slot (pool 8), one shader, 6 shapes in metres, outline from the start, hatch before the fill, fill from the origin outward, bright fill front, edge pulse that speeds up, white flash near 1. Ids carry a generation number, so an old id never touches a new warning. `admit(2, 2)`.
- **base**: pool 12, one mesh (ground plane + unit light column), owner ring, ticked inner ring, filling capture arc (smoothed), burst ring and column flash on owner change, plus the `spark`/`spark_c` burst and a team colored light. `base_mark` is safe to call every frame.
- **weather**: 3 meshes (1800 quads, 16 puffs, 160 splash quads) shared by 9 layers; each layer has its own material (kind, box, wind, colors). Rain (slanted streaks + ground splash rings), snow (soft flakes with sway), ash (grey flecks, some glow, rising), leaves (tumbling 3D leaves, 4 autumn colors), embers (glowing dots, rising), fog (14 big faint puffs near the ground, `opacity` 0.3), sand (fast horizontal streaks + haze puffs). `intensity` scales the number of quads (`density`) and the alpha. Fades in and out in 1.6 s. The nodes follow the active camera only for culling; the position math uses `CAMERA_POSITION_WORLD`.
- **screen**: 3 ColorRects on one CanvasLayer (layer 0), one material each, no screen texture. Same mode again restarts that slot.

## Verified, only read, not verified
Verified by a tool:
- Every shader pattern was rendered with `fxprev.py` in 3 to 4 frames and looked at (images in `/tmp/fx_prev/state/`): swarm 12 styles (`swarm_*.png`), `shell`, `shield`, `ring_*` (4 modes), `col_*` (2 modes), `tele_*` (6 shapes x 4 fills), `base_*`, `wring_*` (4 kinds), `wglyph_*` (flare in 3 colors, exclamation), `wx_*` (rain snow ash leaves embers sand fog haze splash), `sc_*` (6 screen modes). Swarm, weather and screen shaders cannot be run by the preview as they are (mesh attributes, canvas_item), so I wrote spatial test copies in `/tmp/fx_prev/state/` (`swarm_test_add.gdshader`, `weather_test.gdshader`, `screen2_test.gdshader`) that include the same `.gdshaderinc` files and run the same pose and glyph functions per pixel. The real `vertex()` and `fragment()` of the wrappers were compiled by `fxprev` to GLSL as well.
- `python3 tools/check/shadercheck.py next/game`: 86 files, 0 errors, 0 warnings (this is a port of the Godot compiler: built-ins per stage, types, includes).
- Uniform names set from GDScript (recipes, weather layers, telegraph, base, screen, warn) were checked against the uniforms of each shader with a script.
- The crystal mesh winding and normals were checked with numpy (200 random crystals, 0 wrong faces).
Only read (twice, as a compiler): all of `fx_state.gd`. `tools/check/gdcheck.py` did not exist when I finished, so it was not run. Engine API names used were checked with `gdapi.py` (Mesh.ARRAY_TEX_UV2, Color.lightened, Basis.from_scale, SphereMesh.rings, Control.set_anchors_and_offsets_preset, Viewport.get_camera_3d, and others).
Not verified: anything in the real engine. GPU cost (design estimate: weather under 0.5 ms, all statuses of 10 fighters under 0.3 ms, unmeasured), the look in the dusk lighting with bloom and MetalFX, vertex attributes UV2 and COLOR of `ArrayMesh` in the real renderer (standard use, but I never saw it run), whether canvas_item `COLOR` output with `blend_premul_alpha` looks like the preview (same mode as the core `fx_screen`).

## Known problems and choices
- `clear()` stops everything, but Fx calls it at the end of its warm up. I keep the base markers and the weather that the game asked for in the first 4 s of `tick` time (rule `_age < 4.0`), and only drop the warm up pieces. The weather restarts and fades in again. A later `stop_all()` stops all.
- Weather is world fixed in a box from y = 0 to 22 m (rain), so on hills the drops fall through the ground below the terrain (unseen, but wasted).
- Fog and sand haze are camera facing quads and fade near the camera, but they have no depth test softness (no depth texture read, as the rules say). A puff can cut through a wall or a hill with a soft edge.
- `weak` uses grey arrows in alpha blend and a grey halo: it is the least colorful state by design.
- `telegraph_set` position changes the plane position only; `follow` is a plain position follow (no yaw follow).
- Status time uses game time (hit-stop slows it), the animation uses real time (TIME).
- Preview colors come from a tone mapper in a browser, not from the engine tone mapper; every color is given as HDR gain through `intensity`.

## Requests to the lead
1. `FxProps.add` after `stop()` on the same slot in the same frame appends the id to `_live` twice (the prop then ages at double speed). Not a problem for FxState (I do not use `stop`), but other families may hit it. Fix: `if not _live.has(id): _live.append(id)` or clear the old entry in `stop()`.
2. Engine: call `Fx.status(f, id, secs)` on `status {on:true}` events (and `status_off` on `on:false`), `Fx.warn(f, kind, time)` on `telegraph` events, `Fx.base_mark(...)` every frame or on change for each base, `Fx.weather(kind, 1.0)` once at the start of a battle (and on `weather` director events).
3. A fighter that gives `fx_anchor("hand_r")` makes the warn flare land on the weapon hand; without it the flare uses a guess.
4. If someone adds new base or weather calls that run before the warm up has finished, the rule in `clear()` above keeps them. If the game wants a hard stop in the first 4 s, call `Fx.weather("none", 0)` and `Fx.base_clear(id)` itself.

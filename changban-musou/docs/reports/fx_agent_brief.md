# Brief for effect family authors (fx team), 2026-12-22

You build one family of effects for a Three Kingdoms musou game in Godot 4.8 (GDScript, Forward+, Metal, MetalFX at 0.67 scale, glow/bloom on, dusk lighting).
Nobody can start the engine. You work from code, from the real engine API, and from images made outside the engine. That makes care the main skill:
read your code as a compiler would, line by line, before you report.

## 0. Hard rules
1. **NEVER start Godot.** Not windowed, not `--headless`, not `--import`, not `--check-only`. Do not search for, copy, or download a Godot binary, and do not run `run.sh` or `tools/godot.sh`. The user forbade it three times. If you start a subagent, put this rule in its prompt.
2. Work only in `~/changban-musou/next/`. Never edit `~/changban-musou/game/`, `player/`, `backups/`, or `work/`.
3. Edit only the files you own (listed in your task). If you need a change in a core file (`fx.gd`, `fx_module.gd`, `fx_props.gd`, `fx_ribbons.gd`, `fx_burst.gdshader`, `fx_ribbon*.gd*`, any other family's file), do NOT edit it. Work around it inside your files, and write the request in your final report.
4. No accounts, no installs, no uploads, no downloads needed. Original work only (no copying from other games).
5. Never write "works" or "tested" for something that was only read. In the report separate: verified by tool X / only read / not verified.

## 1. Read first (in this order)
1. `docs/ARCHITECTURE.md` (whole), `docs/FX_CATALOG.md` (sections 1, 5, and your family in 2), `docs/INTERFACES.md` sections that mention `Fx` or `fx`.
2. `next/game/scripts/fx/fx.gd` (the existing effects work in the real engine: study `_pool`, `_emit`, `hit`, `slam`, `musou_start`, `_build_musou`, and the data driven section at the end),
   `fx_module.gd`, `fx_props.gd`, `fx_ribbons.gd`, `sword_trail.gd`.
3. The shaders that already ran in the engine: `fx_burst` + `fx_swirl` (particle compute), `fx_spark` `fx_flash` `fx_smoke` `fx_chunk` (draw), `fx_aura` `fx_rune` `fx_crack` `fx_crescent` `fx_shock` `fx_trail` `fx_ribbon.gdshaderinc` (mesh). Copy their patterns; they compiled and rendered correctly.

## 2. What exists (core, owned by the fx lead; do not edit)
- `Fx` (`class_name Fx`, node) with: `play(e, f)`, `admit(cost, prio) -> float`, `after(delay, callable)`, `col(e, key, f, def)`, `place(e, f, anchor)`, `dir_of(e, f)`, `anchor(f, name)`, `to_world(f, v)`, `fwd(f)`, `yaw_of(f)`, `origin`, `origin_yaw`, `quality`,
  `light(pos, color, energy, range, time)`, `emit(pool, pos, params) -> slot id`, `pool_new(name, slots, amount, life, mesh, defaults, proc_shader)`, `slot_move(id, pos, secs)`, `cont_new(amount, life, mesh, proc, defaults, local) -> GPUParticles3D`,
  `sm(shader, params) -> ShaderMaterial`, `quad_mesh(mat, size)`, `smoke_material(lit, dark, opacity, grow)`, `sun_dir()`, `props` (FxProps), `ribbons` (FxRibbons), and the old effects (`hit block slam launch sweep land dodge_dust step hurt ring musou_*`).
- `FxModule` (base class of your module): helpers `col pos dir size dur gain cnt hdr`, field `fx`.
- `FxProps` (`fx.props`): pool of timed meshes with a shader. `pool(name, n, mesh, shader, base_uniforms)`, `add(name, dict) -> id`, `stop(id)`, `update(id, dict)`, `is_live(id)`. Dictionary keys are documented at the top of `fx_props.gd`. The shader gets `t` (0..1) and `age`.
- `FxRibbons` (`fx.ribbons`): pool of camera facing ribbons, `pool(name, n)`, `add(name, dict) -> id`, `set_points(id, PackedVector4Array)`, `stop(id)`; modes 0..10 in `fx_ribbon.gdshaderinc` (beam, lightning, dragon, flame, wind, water, ink, light, energy, poison, spirit).
  A ribbon can have `"update": Callable(id, age, k) -> PackedVector4Array` that gives new points each frame (xyz position, w width scale 0..1, at most 24 points). `ribbons.pool(name, n, "fx_ribbon_mix")` gives the alpha blend variant (dark ink, smoke, dark auras); the default is additive.
- GPU burst pools: one shot, explosive. Parameters are uniforms of `fx_burst.gdshader`: `dir cone cone_pow speed(vec2) gravity drag life(vec2) psize(vec2) count seed stagger offset ring_r disc_r radial bounce tumble turb grow tint tint2 stick swirl pull`.
  `stagger` delays the start of each piece by a random time up to that value: use it to make a burst last several seconds (a storm), with `life` per piece and the pool `life` (hide time) = stagger + life max + 0.1.
  Draw shaders read: `INSTANCE_CUSTOM` x = age, y = life, z = random 0..1, w = size; `COLOR.rgb` = tint; `MODEL_MATRIX[3].xyz` = position; `MODEL_MATRIX[1].xyz` = velocity (or the basis when `tumble` > 0).
- Existing burst pools you may `fx.emit(name, pos, params)` into (set every uniform you rely on; see `Fx._build_pools` for their defaults): `spark` (orange streaks), `spark_c` (cold streaks), `flash` / `flash_c` (star flash, `count` 2, `psize` = size),
  `dust` (dust puffs), `puff` (small soft puffs), `wave` (big dust ring, `ring_r` + `radial`), `scrap` (cloth scraps), `chunk` (dirt chunks). Also `fx.slam(pos, radius)`, `fx.hit(pos, dir, heavy)`, `fx.launch(pos)`, `fx.ring(pos, r)`, `fx.light(...)`.
- Mesh helpers: none shared. Build meshes with `ArrayMesh` / `SurfaceTool` in your own file (see `FxRibbons.grid()` and `Fx._tube()` for the pattern). Cache them in `static var`.

## 3. Conventions
- A handler: `func _name(e: Dictionary, f: Node3D) -> void`. `f` may be null (world effect, or the warm up at start): use `fx.origin` and `fx.origin_yaw` through `fx.place(...)`, `fx.dir_of(...)`; they already do that. The warm up calls every registered type once at start with `{"type": name, "warm": true, "time": 0.3}`, under a black fade, to compile all shaders. So every handler must work with only these keys, and must not fail when `f == null`. Use `dur(e, default)` (it shortens for warm).
- All pools are built in `setup()`. No `Node.new()` / `Mesh.new()` / `ShaderMaterial.new()` in a handler (a few allocations of Dictionaries and arrays are fine). No `load()` in a handler.
- Budget: call `var q := fx.admit(cost, int(e.get("prio", 1)))` first; `if q < 0.15 and prio < 2: return`; scale counts by `q`. Hard cap on the number of live pool slots (pools wrap: the oldest slot is reused).
  Total design budget for ALL effects: 2.5 ms GPU at 1440p in the worst moment. Keep overdraw low: big transparent quads near the camera are the main cost. Fade near the camera (see `cam_fade` in `fx_smoke.gdshader`) and near the ground (`wy` fade).
- Colors in uniforms: `uniform vec3 col : source_color`. The engine converts sRGB to linear, so `Color(1, 0.5, 0.2)` becomes darker in the middle tones and brighter above 1. Give colors in 0..1 and put the glow in an `intensity` uniform (HDR 1..6; bloom starts near 1).
- Colors from data: `col(e, "color", f, "fx")` is the body color, `col(e, "color2", f, "fx2")` the hot core. Both are 0..1. `e.get("intensity", 1.0)` scales the glow.
- Ground effects: plane meshes at y = 0.03 (above the flat ground at y = 0). Camera facing pieces: billboard code of `fx_spark.gdshader`/`fx_smoke.gdshader` in the vertex stage (`POSITION = PROJECTION_MATRIX * VIEW_MATRIX * vec4(wp, 1.0)`).
- Particle (compute) shaders: no `return` in `start()`/`process()`. Draw shaders for particles must treat `INSTANCE_CUSTOM.x < 0` (not started) by moving the vertex off screen (`POSITION = vec4(2.0, 2.0, 2.0, 1.0)`).
- GDScript: static types, tabs, 4.8 API only, no names that clash with Node/Object methods (`_set`, `_get`, `_notification`, `name`, `owner`...). Avoid `var name`. Typed arrays `Array[Type]` only when all elements are that type. `:=` needs a typed right side (not a Variant from a Dictionary: write `var x: float = d.get(...)` or `float(d.get(...))`).
- Dictionaries from JSON hold floats for all numbers: use `int(e.get("count", 8))`.
- No gore, no blood. Dust, sparks, light, cloth, and elemental effects only.
- Hit-stop: `tick(dt, real)` gets the slowed game dt. Particles run on real time unless you set `speed_scale` (the core does that for burst pools).
- Names: shader files `shaders/fx_<yourprefix>*.gdshader`, one class per file, one file per class.

## 4. Proof without the engine
- **Shader preview** (headless Chrome + WebGL; no Godot): `python3 -I tools/fxpreview/fxprev.py spec.json` writes a PNG with several frames. Read the top of `tools/fxpreview/fxprev.py` for the spec. Example: `/tmp/fx_prev/rib.json`, `/tmp/fx_prev/aura.json`.
  It converts a `.gdshader` (with `#include`) to GLSL ES 3, runs `vertex()` and `fragment()` per pixel on a fake quad / tube / sphere, supports `source_color` conversion, the noise texture, and `hint_screen_texture` (a dusk background). It does not run particle (compute) shaders, and it does not
  know your CPU code. Give every uniform a sensible value in the spec (colors as "#rrggbb", vectors as arrays, uniform arrays as lists of lists). Look at each image (Read tool), then improve the shader until it looks good: **render at least 3 frames of time for every animated shader**.
  Write specs and images to `/tmp/fx_prev/<your family>/`. It prints GLSL compile errors: Godot's shading language is the same language with few differences (Godot also forbids `return` in some stages, and has `render_mode`).
  Things the preview cannot catch: Godot-only built-in misuse. Check each built-in you use against `docs.godotengine.org/en/stable/tutorials/shaders/shader_reference/spatial_shader.html` knowledge: in `vertex()`: `VERTEX UV NORMAL COLOR INSTANCE_CUSTOM MODEL_MATRIX VIEW_MATRIX PROJECTION_MATRIX CAMERA_POSITION_WORLD TIME POSITION`; in `fragment()`: `UV SCREEN_UV TIME NORMAL VIEW ALBEDO ALPHA EMISSION COLOR FRONT_FACING VERTEX FRAGCOORD`.
- **Static check**: `python3 tools/check/gdcheck.py next/game` if `tools/check/gdcheck.py` exists (the checker agent is building it). Run it, fix everything it reports for your files, run again.
- **Logic**: for pure math (paths, spline points), you may write a small Python equivalent and print numbers.
- Read your GDScript twice. Look for: wrong argument counts, `Variant` inference errors with `:=`, missing `super` calls, typos in uniform names (the shader and the script must use the same names), pool names that do not match, a handler registered but not defined, a preset whose `type` is not registered, integer division, `null` fields.

## 5. Deliverables and finish line
- Every type and preset listed for your family in `docs/FX_CATALOG.md` is registered in your module's `register()` and has a handler that draws something good. Presets are dictionaries with a `"type"` key; their other keys are parameters. If you must change a parameter name or add one, update the family section of `docs/FX_CATALOG.md` (only your section) and tell it in the report.
- Each new shader previewed with `fxprev.py` and looked at. Each family type looks clearly different from the others (the game has 30 heroes whose strikes must all look different), is readable at 20 m, and has a clear start and end.
- Code read twice, `gdcheck` clean if available.
- Report: file `docs/reports/fx_<family>.md` (details) and a final message of at most 30 lines: files, types done, what you verified and how, what is only read, known problems, requests to the lead.

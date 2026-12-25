# gdrt object model and engine stubs: status (fork S2)

Contract with the transpiler/sim (S1): `gdrt/OBJ_CONVENTIONS.md`.
State on 2026-12-23: all modules below are READY. Nothing here starts Godot.

## Files
| File | Content |
|---|---|
| `gdrt/obj.py` | Object model: `GDObject`, `RefCounted`, `Resource`, `Callable`, `Signal`, coroutines, `GDEnum`, `is_`, `cast`, `new`, `pyname` |
| `gdrt/engine.py` | `cls(name)` factory for every class in `gdapi` (849 instantiable), `register()`, generic props/methods/signals, `new_tree()`, `reset()` |
| `gdrt/engine_node.py` | Node, SceneTree, Timer, SceneTreeTimer, Viewport/SubViewport/Window/CanvasLayer, Tween + tweeners |
| `gdrt/engine_3d.py` | CanvasItem, Node2D, Control, Node3D, Camera3D, VisualInstance3D, GeometryInstance3D, MeshInstance3D |
| `gdrt/engine_res.py` | Mesh/ArrayMesh/primitive meshes, SurfaceTool, MultiMesh, Shader/ShaderMaterial, Image, textures, Gradient, Curve, audio streams/players, PackedScene, FastNoiseLite, Skeleton3D, Mutex/Semaphore/Thread/WorkerThreadPool |
| `gdrt/singletons.py` | Input, InputMap, InputEvent, OS, Engine, ProjectSettings, ResourceLoader/Saver, Performance, DisplayServer, AudioServer, RenderingServer, ClassDB (Time and Marshalls are in `gdrt/misc.py`) |
| `gdrt/loader.py` | `load()` / `preload()`: scripts (through `obj.loader.script_loader`), shaders, `.tscn` (as PackedScene), textures, wav, json, best-effort `.tres` |
| `tests/test_gdrt_obj.py`, `tests/test_gdrt_engine.py` | 54 + 150 unit tests |
| `tests/gdrt_engine_walk.py` | XML walker: builds every instantiable class, reads all properties, calls every method with default-typed arguments |

## Exports
- `obj`: `GDObject RefCounted Resource Callable Signal RID Coroutine GDEnum GDAttributeError`, `new`, `is_`, `cast`, `pyname`, `gdname`, `co`, `start_coroutine`, `await_`, `is_instance_valid`, `instance_from_id`, `flush_deferred`, `call_deferred`, `deferred`, `loader` (hooks: `script_loader`, `errors`), `loader_module()`, `CONNECT_*`.
- `engine`: `cls(name)`, `register(name, pycls)`, `singleton(name)`, `new_tree()`, `reset()`, `tree`, `warnings`, `record_calls`, `is_class`, `default_for`, `ApiProp`. A module-level `E.Node`, `E.Input` ... also works (module `__getattr__`).
- `singletons`: `get(name)`, `reset()`, `err()`, `window_size()`, `tick_hooks`, test helpers on Input: `sim_key`, `sim_mouse_button`, `sim_mouse_motion`, `sim_joy_axis`, `sim_joy_button`, `sim_reset`.
- `loader`: `load(path)`, `load_image(path)`, `instantiate_tscn(path)`.

## Object model (obj.py)
- `Cls(*args)` and `Cls.new(*args)` are the same: `_gd_construct()`, `_gd_init_members()` (parent first), `_init(*args)`. A generator `_init` starts as a coroutine.
- A script class (own `_gd_path`) has unchecked attribute assignment. An engine stub class accepts only known property names ("Invalid assignment of property or key ...").
- Reading an unknown attribute raises `GDAttributeError` (a `GDError` and an `AttributeError`).
- Script class objects act as `GDScript` resources (metaclass `GDMeta`): `load("x.gd") as GDScript`, `can_instantiate()`, `get_global_name()`, `get_base_script()`.
- Signals are lazy (`_gd_signals`). Flags: CONNECT_DEFERRED, ONE_SHOT, REFERENCE_COUNTED. Arity of a target is checked on the callee side with the Godot text.
- `free()` swaps `__class__` to `_FreedObject`: every access raises "previously freed". `is_instance_valid` is False.
- Callable: object+name, python callable, `bind` (newest first), `unbind`, `callv`. Coroutines: `yield await_(x)`, `co(result)`.

## Engine (engine*.py)
- Generic layer: every API property is an `ApiProp` (type check/coercion, XML default); accessor pairs map to the property; indexed accessors (`set_param(i, v)`) keep values in `_gd_idx`; other methods check arity and return the default of the return type; signals come from the XML.
- `SceneTree.step(dt)`: physics ticks (accumulator, `Engine.physics_ticks_per_second`), process, timers, tweens, `_draw`, deferred calls, `queue_free` flush, `config.sim_time`. `tree.advance(seconds, dt)` calls it in a loop. Process order: priority, then tree order. `process_mode` and `paused` work.
- Node: naming (`@Class@N`, readable `Name2`), child order, enter/ready/exit order, groups, `get_node` (`..`, `%Unique`, `/root/...`), `duplicate`, `queue_free`.
- Node3D: lazy basis/euler/scale with a global-transform cache and dirty propagation; `look_at`, `to_local`, `to_global`, `rotate_*`. Camera3D: current-camera registry, `project_position`, `unproject_position`, `is_position_behind`.
- Strict mode (`config.strict`): errors that Godot prints and continues (ERR_FAIL_*) raise `GDError` through `singletons.err`.

## Tests and checks
```
python3 -m unittest discover -s tools/check/tests -p 'test_gdrt_*.py'      # 597 tests OK (all gdrt tests)
python3 tools/check/tests/gdrt_engine_walk.py                             # walker: 0 problems, 10,967 class calls + 2,111 singleton calls
```
Through S1's sim these scripts pass on the stubs: `engine_moveset.gd` (582/0), `engine_fighter.gd` (225/0), `engine_battle.gd` (55/0), `world_buildings` (442/0), `world_siege` (3496/0), `crowd_sim_test` (55/0). Hot paths are fast enough for the sims (position get 0.1 us, signal emit 0.7 us, `tree.step` with 3 nodes 3 us).

## Boot smoke of `next/game/scripts/**` (every Node script: add to tree, 3 frames)
32 scripts ok, 2 fail, none because of the stubs:
- `battle/battle.gd` (and so App): `code as Key` is not resolved by the transpiler. See `REQUESTS_S2.md`.
- `world/world_weather.gd`: Dictionary key `fog_c` missing (world code in progress).
(`world/world.gd` failed earlier on a missing HDRI file. The world code was fixed during this run.)

## Not done (deliberately)
- Container layout (VBox/HBox/Grid/Margin sizing) and Label/Button minimum size (`get_minimum_size` returns zero).
- Real font metrics. `Font` is a model (`engine_res.Font`): width per character class, ascent 0.92 em, descent 0.28 em, word wrap in `get_multiline_string_size`. `has_char` for CJK follows `engine_res.font_config["cjk"]` (default True).
- Physics: bodies, areas, ray casts, `move_and_slide` do nothing real. Collision calls return empty results.
- Rendering output: `_draw` commands are validated but not recorded. Viewport textures are blank images.
- Multiplayer, RPC, networking, GDExtension, XR, navigation servers: generic stubs only.
- Binary resources and `.tres` with sub-resources: best effort.
- `FastNoiseLite` is deterministic value noise, not Godot's exact values. `Curve` tangent modes are linear only.

## Deviations from Godot
1. A call to a missing method reads the attribute first, so the error text is the property-access text.
2. `Thread` runs the callable synchronously in `start()`. `Mutex`/`Semaphore` do not block.
3. `load()` of a missing file raises `GDError("Cannot open file '...'.")` in strict mode. Godot prints an error and returns null.
4. Signal arity is checked on the callee side only (Godot checks on connect for some cases).
5. Unique-name paths (`%Name`) need an owner, as in Godot. `add_child` does not set `owner` (as in Godot). `set_owner` or `PackedScene.instantiate` sets it.
6. `Input` with an unknown action raises in strict mode (Godot prints an error and returns false).
7. Script classes have unchecked `__setattr__` (a typo in a member name creates a new attribute). The transpiler checks names statically.
8. GDScript `str(Callable)` format is not exact. `ClassDB` answers come from `gdapi`, not from the engine.
9. Tween easing for elastic/back/bounce uses the Penner formulas, which I read from documentation. No run against Godot.

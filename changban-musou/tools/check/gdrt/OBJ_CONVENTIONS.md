# gdrt object model and transpiled code protocol (contract between gdtranspile.py and gdrt/obj.py, gdrt/engine.py)

Values (Vector2, Array...) are specified in CONVENTIONS.md. This file covers objects, classes, signals, callables, the node tree,
coroutines and `load`/`preload`. The transpiler (`gdtranspile.py`) emits Python that uses ONLY what is defined here.

## Python classes for script classes
For `scripts/battle/fighter.gd` (`class_name Fighter extends Node3D`) the transpiler writes a Python class
```python
class Fighter(engine.Node3D):                       # base: engine.cls("Node3D"), or the Python class of the script base
    _gd_path = "res://scripts/battle/fighter.gd"    # res path of the script; inner classes: "res://x.gd::Inner"
    _gd_name = "Fighter"                            # class_name (or inner class name); "" if none
    _gd_signals = ("defeated", "took_hit")          # signals declared by THIS class (parents declare theirs)
    _gd_statics = {...}                             # static vars live as class attributes
    def _gd_init_members(self): ...                 # initializes member vars (calls super()._gd_init_members() first)
    def _gd_onready(self): ...                      # @onready initializers (called by Node before _ready)
    def _init(self, a=None, b=None): ...            # GDScript _init
    def _ready(self): ...                           # virtuals and normal methods keep their GDScript names
```
- GDScript identifiers that are Python keywords or builtins that the generated code needs get a trailing underscore
  (`from` -> `from_`, `lambda` -> `lambda_`, `global`, `del`, `with`, `try`, `except`, `raise`, `finally`, `import`, `nonlocal`, `None`, `True`,
  `False`, `assert`...). `obj.py` provides `pyname(name)`, and the generic `call("from", ...)` / `get("from")` / `set()` apply it.
- Instance creation: `obj.new(cls, *args)` (also `cls.new(*args)` classmethod exposed by `obj.GDObject`): `o = cls.__new__(cls)`; `o._gd_construct()`
  (engine side state: signals of every class in the MRO, node fields...); `o._gd_init_members()` (parent first); then `_init(*args)` of the most derived
  class that defines it. Arguments missing/too many raise `GDError` like Godot. Scripts without `_init` inherit the parent's.
- Static functions are `@staticmethod`s; static vars are class attributes of the declaring class (writes go to the declaring class: `Cls.x = v`).
- Constants and enums are class attributes. An enum is an instance of `obj.GDEnum` (`Dictionary` subclass with attribute access: `Fighter.Phase.IDLE == 0`,
  `Fighter.Phase.keys()`; typed enum values are plain ints).
- Inner classes are Python classes nested as class attributes of the outer class (`Outer.Inner`).
- Member property access with setters/getters (`var x: int: set(v): ...`) uses a Python `property` created by the transpiler; inside the class body the
  accessor code writes to the backing attribute `_gd_b_x`, outside code uses the property (as in GDScript, the setter is not called from inside the class
  itself when writing the variable by its bare name, but is called for `self.x = v`).
- `is`: `obj.is_(value, cls_or_type)`; `as`: `obj.cast(value, cls_or_type)` (null when the cast fails for objects, error for builtin conversions as in Godot);
  `x is Foo` for script classes uses `isinstance`; for engine classes `engine.is_class(value, "Node3D")` (Python MRO of the stub classes).

## Object base (gdrt/obj.py)
`GDObject` (Godot `Object`), `RefCounted(GDObject)`, `Resource(RefCounted)`, `Callable`, `Signal`, `is_instance_valid(x)`, `weakref`-free (objects are never freed except by
`free()`/`queue_free()`, which mark them invalid: `_gd_freed = True`; any method call or property access on a freed object raises `GDError`
"Invalid call. Nonexistent function 'x' in base 'previously freed'." / "Invalid access to property or key 'x' on a base object of type 'previously freed'").
- Property and method access of a Python object that is not defined raises `GDError("Invalid access to property or key 'foo' on a base object of type 'Node3D'.")`
  (`__getattr__` fallbacks; `GDObject.get(name)`, `.set(name, v)` and dotted `a.b` use the same rule). Methods called on `null`: `GDError("Invalid call. Nonexistent function 'foo' in base 'Nil'.")`:
  the transpiler emits method calls on possibly-null values as normal Python attribute calls; a Python `AttributeError: 'NoneType' ...` is converted by the sim's top-level handler into the Godot message.
- `Object` methods: `get set call callv call_deferred set_deferred has_method has_signal get_method_list? connect disconnect is_connected emit_signal get_signal_list
  get_property_list get_class is_class to_string get_instance_id set_meta get_meta has_meta remove_meta get_meta_list notification free queue_free? (Node only)
  get_script set_script(ignored) can_translate_messages... tr()`.
- `Callable(obj, "method")`, `Callable.create`? (not needed). Class `Callable`: fields `fn` (Python callable), `obj`, `name`, `bound` (tuple), `unbound` (int). Methods: `call(*args)`, `callv(arr)`, `bind(*args)`, `bindv(arr)`, `unbind(n)`,
  `is_valid()`, `is_null()`, `is_custom()`, `is_standard()`, `get_object()`, `get_object_id()`, `get_method()`, `get_argument_count()`, `get_bound_arguments()`, `hash()`, `rpc()` (unsupported),
  `__call__(*args)` (so containers can call it directly), `__eq__/__hash__` (same object + method + bound). The transpiler wraps lambdas and bare method references (`foo` used as a value, `self.foo`, `obj.foo`)
  in `Callable`. `Callable.call()` of a freed object's method raises like Godot.
- Signals: instance attribute `sig = o.defeated` is a `Signal` (class `Signal`, fields `obj`, `name`, `connections`): `connect(callable, flags=0)` (error if already connected unless CONNECT_REFERENCE_COUNTED),
  `disconnect`, `is_connected`, `emit(*args)` (arity check against the declared parameters: raises `GDError("Error calling from signal 'defeated' to callable: 'Fighter::on_x': Method expected 2 arguments, but called with 1.")`-style messages;
  emit order = connection order; `CONNECT_ONE_SHOT`, `CONNECT_DEFERRED`), `get_connections()`, `has_connections? (Object.has_user_signal)`, `get_name()`, `get_object()`, `is_null()`. `emit_signal("name", ...)` on Object. Signals declared in script
  with typed parameters know their parameter count (`_gd_signal_params = {"defeated": 1, ...}`); engine signals get their parameter count from the API (gdapi).
  `await sig` support: see Coroutines.
- Engine singletons are module attributes of `gdrt.singletons` (`Input`, `OS`, `Engine`, `InputMap`, `ProjectSettings`, `Time`, `RenderingServer`, `AudioServer`, `DisplayServer`, `ResourceLoader`...) and are resolved by the transpiler through `gdrt.engine.singleton(name)`.

## Engine stubs (gdrt/engine.py)
`engine.cls(name)` returns (and caches) a Python class for every engine class of the API (gdapi), built lazily with the right MRO (Node3D -> Node -> Object), so `isinstance` works. Behaviour:
- A generic **API-driven** layer: properties exist exactly as listed in the XML (get/set with the XML default value parsed to a Python/gdrt value, setter/getter semantics when the XML names them:
  e.g. `Node3D.position` / `global_position` / `rotation` / `transform` stay consistent), methods exist exactly as in the XML (a method with no implementation returns the default value of its return type and records the call in
  `obj._gd_calls` when `engine.record_calls` is on), signals exist as `Signal` objects with the API's parameter counts, constants/enums as class attributes. Anything not in the API raises `GDError` like Godot.
  Setting a property to a wrong type raises `GDError("Invalid assignment of property or key 'x' with value of type 'String' on a base object of type 'Node3D'.")`. Methods check argument count.
- Hand-written real behaviour (a small set): `Object`, `RefCounted`, `Resource` (incl. `duplicate()`), `Node` (tree, names, children, groups, `get_node` paths incl. `%Unique`, `..`, `owner`, `add_child(node, force_readable_name)`, `queue_free`, `process_mode`,
  `set_process/..`, notifications `_enter_tree _ready _process _physics_process _exit_tree _input? _unhandled_input?`, `call_deferred`), `SceneTree` (`create_timer`, `process_frame`/`physics_frame` signals, `get_nodes_in_group`,
  `call_group`, `set_group`, `quit`, `paused`, `root`, `current_scene`, `get_frame`, `create_tween`), `Timer`, `Tween` (property/method/interval/callback tweeners driven by the sim clock), `Node3D`/`Node2D`/`CanvasItem`/`Control`
  (transform math with gdrt value types; global transform from the parent chain; `look_at`, `rotate_*`, `translate`, `to_local/to_global`, `visible`, `top_level`), `Camera3D`, `Window/Viewport` minimal, `MeshInstance3D/Mesh/ArrayMesh
  (add_surface_from_arrays records arrays; get_surface_count)`, `Material/ShaderMaterial` (`set_shader_parameter` stores values; if the shader file resolves, names are validated against the real uniforms through `shadercheck.uniform_table`
  and `GDError` raised for unknown names? no: Godot only prints an error; record in `engine.warnings` and do not raise), `Image`/`Texture2D`/`ImageTexture` (size, get/set pixel on a numpy array), `AudioStreamPlayer*` (dummy playing state),
  `GPUParticles3D/CPUParticles3D/MultiMesh(Instance3D)` (buffers kept as PackedFloat32Array so tests can inspect), `PackedScene` (`instantiate()` builds a generic Node tree only for scenes described by a .tscn that we can parse minimally; otherwise a bare Node),
  `FileAccess/DirAccess/JSON/Time/RandomNumberGenerator` are in gdrt.misc/rand (already written).
- `Input`: scriptable (`Input.press_action("x")`, `Input.set_axis`, `Input.set_mouse_pos`...) plus `is_action_pressed/just_pressed/just_released`, `get_action_strength`, `get_axis`, `get_vector`, `is_key_pressed`, `get_connected_joypads` (empty), `mouse_mode`. `InputMap.add_action/action_add_event/has_action/get_actions`, `InputEvent*` classes with their fields.
- The scene tree driver: `engine.SceneTree.step(dt)` runs one frame: process callbacks in tree order (priority honoured), then `physics_process` ticks (fixed `Engine.physics_ticks_per_second` = 60 sub-steps of dt), timers, tweens, deferred calls, `queue_free` flush. `engine.new_tree()` makes a fresh tree and sets it as `engine.tree`.
- `load(path)` / `preload(path)` go through `obj.loader`: `.gd` -> the transpiled script class (Python class, a `GDScriptClass` meta object so `.new()` works) via a hook installed by gdsim (`obj.loader.script_loader = fn(path) -> class`); `.json/.txt` -> `Resource` stub with text; `.tscn/.tres/.png/.wav/.ogg/.gdshader/...`
  -> a generic resource of the right engine class when the file exists (raise `GDError("Cannot open file 'res://x'.")` / for `load` of a missing file return null and print the error exactly like Godot) with `resource_path` set.

## Coroutines
A GDScript function containing `await` is transpiled to a Python **generator** function (`yield`), marked `fn._gd_coroutine = True`. Calling it normally (without await) starts it immediately via `obj.start_coroutine(gen)`, which runs it to its first
suspension point and returns a `Coroutine` object (`.completed` signal; `.result`). `await expr` compiles to `(yield obj.await_(expr))` where `await_` accepts a `Signal` (resume on emit; the emitted args are the result: one arg -> the value, none -> null,
several -> Array), a `Coroutine` (resume when it completes, result = its return value) or any other value (resumes immediately with that value, like Godot). The generator driver lives in `obj.py`; the scene-tree stub fires signals when time advances.
A non-coroutine call to a coroutine inside another coroutine with `await` works naturally. `await get_tree().create_timer(0.5).timeout` works through the sim clock (`engine.tree.step`/`engine.tree.advance(seconds)`).

## Errors
Python exceptions escaping a transpiled function are NOT swallowed (Godot would print the error and return null; the sim fails the test). The sim top level converts `AttributeError/TypeError/IndexError/KeyError/ZeroDivisionError/RecursionError` raised
inside transpiled code into `GDError` with the closest Godot message and the GDScript file:line (the transpiler emits a `# line N` map: `gdtranspile.line_for(code_object, lineno)`).

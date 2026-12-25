# gdrt: not implemented / deviating behaviour

## containers/misc

Owner: containers/misc fork (`gdrt/containers.py`, `gdrt/misc.py`). Everything of the XML for Array, Dictionary, the ten
Packed*Array classes, JSON, FileAccess, DirAccess, Time, RegEx, RegExMatch, Marshalls, HashingContext and ConfigFile exists.
These behave differently from the engine or are not implemented:

| Item | Status |
|---|---|
| `Array.sort()`, `sort_custom()` | Stable (Python sort). Godot's introsort is unstable, so elements that compare equal can end in another order. |
| `Array.hash()`, `Dictionary.hash()` | Delegate to `core.gd_hash` (structural, not the engine value). |
| Dictionary keys `1`, `1.0`, `true` | Collide (Python hashing). Godot keeps them apart. Costs nothing on the hot path; wrapping the keys would. |
| `a[i]` out of range | Raises Python `IndexError` (hot path stays C speed); `Array.get/set` and the Packed `get/set` raise `GDError`. |
| `packed[i] = v` | Stored without coercion unless `containers.set_checked(True)`; every method (`set`, `push_back`, `append`, `fill`, `insert`, `resize`, constructors) coerces. |
| PackedFloat32Array / Vector2/3/4 / Color components | Kept as Python doubles unless `config.float32` is on (Godot stores float32). |
| `Array.duplicate_deep`, `Dictionary.duplicate_deep` | Same as `duplicate(true)`: sub-resources are never duplicated (no Resource layer yet). |
| Typed containers of Objects | Class check walks the Python MRO (`is_class(name)` when the object has it); script check is `isinstance(v, script)`. Needs `gdrt.obj` to give script classes proper names. |
| `PackedByteArray.compress/decompress` | DEFLATE (zlib), GZIP and ZSTD (`compression.zstd`) only; FASTLZ and BROTLI raise an engine error. |
| `FileAccess.get_extended_attribute`, `get_extended_attribute_string`, `get_extended_attributes_list`, `set_extended_attribute`, `set_extended_attribute_string`, `remove_extended_attribute`, `open_compressed`, `open_encrypted`, `open_encrypted_with_pass` | Raise `GDError` (no xattr API on macOS Python, no AES in the standard library, Godot's compressed block format not ported). |
| `FileAccess.set_hidden_attribute`, `set_read_only_attribute` | Return `ERR_UNAVAILABLE`. |
| `FileAccess` writes to `res://` | Fail with `ERR_FILE_CANT_OPEN` (read only, like an exported game). Same for `DirAccess` on `res://`. |
| `ConfigFile.load_encrypted`, `load_encrypted_pass`, `save_encrypted`, `save_encrypted_pass` | Raise `GDError`. |
| `JSON.from_native`, `JSON.to_native` | Raise `GDError` (need the Object layer). |
| `encode_variant` / `decode_variant` of Objects | Raise `GDError` (need the Object layer). Math types use 32 bit reals like a normal engine build. |
| `RegEx` | Python `re`: PCRE2 specific syntax (possessive quantifiers, `\h`, `(?|...)`...) is not translated; named groups `(?<n>...)` are. `sub()` supports `$1` and `${name}` references. |
| `Time` system clock | `config.sim_time` (seconds) replaces it when set; the unix time then starts at 2026-01-01T00:00:00Z. |
| Engine errors (`ERR_FAIL_*`) | `containers.fail()`: raises `GDError` when `config.strict`, else prints `ERROR: ...` to stderr, appends to `containers.errors_log` and the method returns Godot's default value. |

## core/string/rand/globals

Owner: core/string/rand/globals fork (`gdrt/core.py`, `gdrt/string.py`, `gdrt/rand.py`, `gdrt/globals.py`). Every method of
String, StringName and NodePath and every function of @GlobalScope/@GDScript exists, except the items marked "missing".

| Item | Status |
|---|---|
| `var_to_bytes`, `var_to_bytes_with_objects`, `bytes_to_var`, `bytes_to_var_with_objects` | missing: binary Variant encoding (`encode_variant`) is not ported; they raise `GDError`. The text format `var_to_str`/`str_to_var` is implemented. |
| `instance_from_id`, `is_instance_id_valid` | missing: needs the object registry of the scene-stub module (`gdrt.obj`). Raise `GDError`. |
| `inst_to_dict`, `dict_to_inst` | missing: deprecated, need script reflection. Raise `GDError`. |
| `load`, `preload` | Hook: set `gdrt.globals.resource_loader = fn(path)`; without it they raise `GDError`. gdsim installs the loader. |
| `weakref` | `WeakRef` keeps a strong Python reference and returns null once `_gd_is_valid()` of the object says it was freed. |
| `get_stack`, `print_stack` | Empty stack (no GDScript frames exist in the Python run). |
| `print_verbose` | Never prints (verbose mode is off). `print_rich` strips BBCode tags and prints plain text. |
| `hash(x)` | Exact for null, bool, int, float, String, StringName, Vector2i, Vector3i. Other types use a stable structural hash that is not the engine's. |
| `==`, `!=` | Follow `variant_op.cpp`: unrelated Variant types raise `Invalid operands ...` (this differs from CONVENTIONS.md, which says "false"); `core.eq_strict` is `Variant::operator==` (different types are unequal) and is what Array.has/find use. |
| `str(float)` | Godot 4.8 prints 14 significant decimals (`str(1.0/3.0)` is `0.33333333333333`); vector/color components use the float32 rule (`0.333333`), and `str(Vector2(1, 2))` is `(1.0, 2.0)` (vector2.cpp: `num_real(x, true)`; CONVENTIONS.md says `(1, 2)`). |
| `int ** int` | The engine computes `int64_t(pow(double, double))`: `2 ** -1` is `0`, huge results saturate. |
| Shifts | `a << b` masks `b` with 63 like arm64; negative operands raise (debug builds). |
| `String.to_ascii_buffer` | Non-ASCII characters become spaces and raise an engine error in strict mode (the engine prints an error). |
| `String.is_valid_ip_address` | Uses Python `ipaddress` (stricter than Godot for leading zeros). |
| `String.to_upper/to_lower` | Per-character simple case mapping like the engine (`ß` stays `ß`), not full Unicode case conversion. |
| RandomNumberGenerator, global RNG | Exact PCG32 and float construction as in 4.8. The first `randomize()` is time based unless `gdrt.rand.DETERMINISTIC` is true. The global generator starts from `RandomPCG::DEFAULT_SEED` (the engine randomizes at start-up), so unseeded tests are repeatable. |
| float32 | Math is done in doubles; only the RNG, `similarity()` and `%`-free float32 formatters round to float32. `config.float32` is honoured by the value-type modules, not by the global math functions (which are doubles in the engine too). |

## math types

Owner: math fork (`gdrt/vec.py`, `gdrt/xform.py`, `gdrt/color.py`). Every constructor overload, member, constant, method and
operator of the 4.8 XML for Vector2/2i/3/3i/4/4i, Rect2/2i, AABB, Plane, Quaternion, Basis, Transform2D, Transform3D, Projection and
Color exists (`tests/gdrt_xmlwalk.py` calls each one and checks the documented return type: 1009 checks, 0 failures).
Differences from the engine, or not implemented:

| Item | Status |
|---|---|
| float precision | Components are Python doubles. `config.float32 = True` (or `vec.enable_float32()` before values exist) rounds every constructor / method result to float32 like the engine's `real_t`, but intermediates inside one method stay double, and it is about 7x slower. |
| `Vector2i`/`Vector3i`/`Vector4i`/`Rect2i` int32 range | Constructors wrap to int32; operators (`+ - * /`) do not re-wrap, so an int32 overflow gives a big Python int instead of wrapping. `Vector2i(INT32_MIN, 0) / -1` returns `+2^31` (the engine's `division_no_overflow` gives `INT32_MIN`). |
| `==` between different value types | Returns `false`; `<`, `+`... raise `GDError("Invalid operands ...")` (engine: invalid operator error). |
| Engine errors in MATH_CHECKS builds (debug editor): `ERR_FAIL_*`, `ERR_PRINT` | Raise `GDError` (the engine prints the error and returns a default). Covered: non-normalized normal / axis / quaternion, negative Rect2/AABB size, `Basis.inverse()` of a singular matrix, `looking_at` with zero/equal vectors, bad `Plane`/`Projection` frustum arguments, `Quaternion(Basis)` of a non-rotation. `WARN_PRINT` cases (normalizing a non-finite vector, colinear `Basis.looking_at`) just continue like the engine. Message texts follow the C++ source but have no `file:line` prefix. |
| C++-only API (not reachable from GDScript, not in the XML) | Not implemented: `is_same`, `Basis.diagonalize/rotate_sh/get_scale_global/get_euler_normalized/scaled_orthogonal`, `Quaternion.get_nearest_log`, `Rect2.intersects_segment/intersects_ray/distance_to/from_points`, `Projection.get_endpoints/get_projection_planes/create_combined_projection`, `Transform3D.set_look_at`, `Color.set_ok_hsv/from_ok_hsv/to_rgbe9995`, `hash()` of the value types (murmur3). `Vector3.get_any_perpendicular` exists (used by `Basis.looking_at`, `Quaternion` arc constructor) but is internal. |
| `Color` OKHSL | Port of `thirdparty/misc/ok_color.h` in doubles (the engine uses floats): results differ by about 1e-6. |
| `Color.hex64`, `to_*64` | `to_*64()` returns the signed int64 view (what GDScript sees), `hex64()` masks to 64 bit. |
| `Quaternion(arc_from, arc_to)` | Uses the float32 build constant `ALMOST_ONE = 0.99999975`. |
| Packed array operators (`Transform2D * PackedVector2Array`, `Transform3D * PackedVector3Array`) | Implemented through `gdrt.containers` (imported lazily; the packed class of the operand is reused for the result). |
| `Variant` iteration of vectors | `for x in Vector2/2i/3/3i` follows `Variant::iter_init` (range `x`..`y`, `Vector3` has a step in `z`); Vector4/Rect2/... are not iterable. |

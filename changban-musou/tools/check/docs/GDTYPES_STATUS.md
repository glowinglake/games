# gdtypes.py status (worker "T")

Everything in `tools/check/gdtypes.py` is implemented (first version 2026-12-23). Port of the type logic of Godot 4.8's
`gdscript_analyzer.cpp` (is_type_compatible, check_type_compatibility, get_operation_type, reduce_binary_op/unary_op,
reduce_subscript, reduce_call's builtin/utility/constructor parts, resolve_assignable, validate_call_arg, resolve_for,
update_const_expression_builtin_type, update_array_literal_element_type). Source of truth for operators: the registrations of
`Variant::_register_variant_operators` (embedded as `_REGISTERED_OPS`, regenerate with `python3 tools/check/gdtypes.py --regen-ops`),
return types from the XML. Engine data comes from `gdapi.load()`; the module imports in about 0.07 s; every lookup is cached.

## Model
`T.hard` = Godot's `is_hard_type()`: declared/annotated/inferred-with-`:=`/literal/engine types are hard; the type of an untyped
`var x = 5` is known but WEAK (`T(int, hard=False)`), an untyped parameter or unknown result is `WEAK` (variant, not hard).
`VARIANT` (hard Variant) is what the engine reports for results that are `Variant`: `clamp`, `lerp`, `min`, `max`, `abs`, `Object.get`,
`Array.pop_back`, `Array.front`... `var x := lerp(a, b, t)` is therefore the INFERENCE_ON_VARIANT error (default level ERROR) in Godot.
`T.is_const` / `T.const`: constant expression value (`NOCONST` = not constant; `OPAQUE` = constant whose value is not materialised;
`None` = the null literal). Types print like Godot (`type_name`).

## API (all in gdtypes.py)
| function | meaning |
|---|---|
| `from_api_type(typestr, enum=None)` | XML type string -> T (`Node[]`, `Array[Node]`, enums, C++ pointer types -> WEAK) |
| `native_member(class, name)` | `(kind, obj, owner)`: method (Sig), property (T), signal (Sig), constant (T with const), enum (meta T), theme_item |
| `native_property_info(class, name)` | gdapi.Member (readonly flag, setter, getter, default) |
| `property_type(base, name)` | property only, builtin value or native/script instance |
| `signal_sig`, `static_native_method`, `native_virtuals`, `native_is_subclass` | engine class helpers |
| `native_new_check(class)` | None or Godot's error text for `Foo.new()` (singleton / abstract) |
| `constructor_for_native(class)` | Sig `new() -> Foo` |
| `singleton_type(name)`, `global_constant(name)` | `Input` -> native T; `PI`, `KEY_ESCAPE` -> T with const; global enum -> meta enum T |
| `utility_function(name)` | Sig (GDScript utilities first, then Variant utilities). min/max need 2 args, range needs 1 (vararg Sigs with `min_args`; the max of 3 for `range` is the caller's rule) |
| `utility_function_is_constant(name)` | folded at compile time when all args are constant |
| `builtin_method(base, name)` | Sig of a builtin type method (also static ones on a meta type) |
| `constructor_sigs(t)` | constructors of a builtin type (copy constructor included) |
| `builtin_constant(base_meta, name)` | `Vector2.ZERO`, `Vector3.AXIS_X`, `Color.RED` |
| `member_type(base, name)` | attribute access typing (see docstring); None = `Cannot find member "x" in base "Y".` |
| `index_type(base, index)` | `(T, error_message_or_None)` |
| `iterate_type(t)` | loop variable type, None = not iterable (special case `range(...)` -> int is the caller's) |
| `is_compatible(target, source, implicit=True)` | exact port of `check_type_compatibility` |
| `is_compatible_strict_collections(t, s)` | for constant contexts |
| `check_assign(target, source, source_const=NOCONST, *, allow_downcast=True, call_arg=False)` | verdict + detail, see docstring |
| `check_cast(operand, cast_type)` | `ok` / `unsafe` / `invalid` |
| `check_type_test(operand, test)` | `ok` / `impossible` |
| `ternary_type(a, b)` | `(T, incompatible)` |
| `binary_op(op, a, b)`, `unary_op(op, a)` | result T or None (invalid operands) |
| `array_literal_type(hint, elem_types, elem_consts=None)`, `dict_literal_type(...)` | `(T, [(index, message)])` |
| `type_from_value(py_value)` | T for literal constants |
| `callable_type(sig)`, `signal_type(sig)`, `callable_sig(t)`, `callable_return_type(t)` | Callable/Signal types that remember their Sig (`T.info`) |
| `can_convert_strict(a, b)`, `can_convert(a, b)` | Variant conversion tables (Variant type names, `Nil`, `Object`) |
| `infer_decl(init, infer=False, is_const=False)` | `(T, problem)` for `var x := init` / `var x = init` / const: problem `unset`, `null`, `variant` (INFERENCE_ON_VARIANT) |
| `meta_type_of_name(name)`, `class_exists`, `is_builtin_name` | identifier -> meta T of a builtin type / engine class / `Variant` |
| `resource_type_for_path(path)`, `resource_class_for_path` | T of `preload("x.png")` etc. by extension (CompressedTexture2D, PackedScene, AudioStreamWAV, ...) |
| `native_member_conflict(class, name)`, `native_method_override_owner(class, name)` | declaration checks: `Member "x" redefined (original in native class ...)`, NATIVE_METHOD_OVERRIDE |
| `override_check(parent_sig, cur_param_types, cur_ret, cur_default_count, cur_static, cur_vararg)` | `(ok, parent_signature_text)` exact port of the override check; `signature_text(sig)` -> `_process(float) -> void` |
| `elem_type(t, i)`, `has_elem`, `packed_element_type(t)`, `is_narrowing` | helpers |

Call sites: initializer/assignment -> `check_assign(declared, value_type, value_const)`; `return x` -> `check_assign(ret, value_type, value_const)`
(a bare `return` in a typed function is `check_assign(ret, NULL)` = "downcast", accepted; `return null` is the constant path = mismatch);
argument -> `check_assign(param_type, arg_type, arg_const, call_arg=True)`; constants -> `allow_downcast=False`; loops with a declared
variable type -> `check_assign(declared, iterate_type(...), allow_downcast=True)`; compound assignment `a += b` -> `binary_op("+", a, b)` then
`check_assign(a, result)`; `is`/`as` -> `check_type_test` / `check_cast`; `a if c else b` -> `ternary_type`.

`check_assign` verdicts: `ok`, `narrowing`, `int-as-enum` (detail `no-match`), `downcast`, `unsafe`, `unsafe-array`, `mismatch`
(detail `(source_name, target_name, "const"|"generic")`). A weak target (`var x = 5`) and a Variant target always give `ok`.

## Deliberate choices (documented deviations, all on the lenient side or run-time accurate)
- `Array.duplicate/duplicate_deep/slice/filter` and `Dictionary.duplicate/duplicate_deep/merged` return the receiver's typed
  container type (the engine returns plain `Array` statically but the value is typed at run time).
- Objects: `iterate_type` returns WEAK for native/script objects (script `_iter_get` is not looked up).
- `member_type` for a script instance only looks at the native part of the class: callers must try `ClassInfo.find` first.
- Dictionary types with `Variant` key/value are treated as "not typed" at that position.
- `unsafe-array` is run-time knowledge, not an analyzer error: the engine's `ASSIGN_TYPED_ARRAY` opcode raises
  `Trying to assign an array of type "Array" to a variable of type "Array[int]"` when the value's run-time type differs.

## Verified
`tests/test_gdtypes.py` (68 tests, about 570 assertions, 0.2 s): both Variant conversion tables are re-parsed from `variant.cpp` and compared
for all 40x40 type pairs; every operator row of the class reference and every registration of `variant_op.cpp` gives a non-invalid result;
every class, method, property, signal, constant and enum of the API goes through `from_api_type` / `native_member` / `sig_from_method`
without error and enum arguments resolve; a crash matrix runs every function on a 60-type zoo.

## Not done / for the callers
- Constant folding of values (the analyzer evaluates with Variant::evaluate); gdtypes only types and checks.
- Script (user class) members, `@export`/`@onready` typing, lambdas, `get_node` typing: gdanalyze / gdclass.
- For `for i in range(...)` the loop variable is `INT` (analyzer special case on the call node).

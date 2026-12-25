# gddecl status (fork D)

Files: `gddecl.py` (class-level checks, suppression, shadow helper), `gddecl_tables.py` (annotation registry, warning names),
`gddecl_proj.py` (project-level checks), `gdcheck.py` (driver, CLI), `tests/test_gddecl.py` (14 tests, 100+ cases).

## Reported by gddecl (Godot 4.8 wording, ported from gdscript_analyzer.cpp / gdscript_parser.cpp)
| tag | severity | what |
|---|---|---|
| class-name-clash | error | class_name (and inner class names) hiding a built-in type, native class, other global class, autoload singleton |
| unknown-type | error | every TypeRef of declarations and bodies (var/const/param/return/signal/for/cast/is); `Cannot inherit native class ... engine singleton` |
| cyclic-inheritance | error | between inner classes, on the first class of the cycle |
| member-redefined | error | member hides a native signal/property/constant/class/builtin type, or a member of a script base class |
| override-sig | error | override of a script or native function with an incompatible signature (static flag, return covariance, argument count, parameter contravariance) |
| native-clash | error | NATIVE_METHOD_OVERRIDE: user function with the name of a non-virtual native method (`queue_free`, `to_string`, `free`...) |
| annotation-misuse | error | unknown annotation, wrong place or target, once-only rules, argument count and literal argument types, invalid warning names, region pairing |
| export-type | error | @export* variable types (simple @export: built-in/resource/node/enum), @export_range/_enum/_multiline/_file... type rules, @export_node_path classes |
| onready-with-export | error (warning level ERROR) | `@export @onready` |
| get-node-default-without-onready | error (warning level ERROR) | member initializer `$X`, `%X`, `get_node(...)` without `@onready` |
| property-accessor | error | `set = f` / `get = f` functions missing or with a wrong signature |
| syntax | error | abstract function with body / function without body and without @abstract, abstract class rules, rest-parameter type, `_init` / `_static_init` rules |
| dup-decl | error | duplicate enum key inside an enum (Godot wording); parser messages are re-tagged (duplicate parameter, second class_name) |
| shadow | warning | function parameters and anonymous enum members shadowing members, native members, global functions/classes/types (`shadow_diag`) |
| unused-signal | warning | signal never referenced in its script or by name anywhere else in the project (Godot counts only same-session typed references) |
| unused-private-class-variable | warning | `_name` member never referenced |
| enum-variable-without-default | warning | member of enum type without initializer when the enum has no 0 value |
| redundant-static-unload | warning | `@static_unload` without static data |
| missing-tool | warning | base script is @tool but this one is not |
| empty-file | warning | script with no code |
| unknown-action | warning | project-level: input action string literal that nothing defines (project.godot [input], `InputMap.add_action`, tables fed to add_action) |
| bad-path | error / warning | project.godot main scene / autoload / icon missing; `ext_resource` of .tscn/.tres missing; literal res:// path of FileAccess/DirAccess/ResourceLoader/Image loaders missing (warning) |

`suppress()` (called from gdcheck.finalize): `@warning_ignore("name")` with Godot's exact line spans (variable: up to the initializer; if/while/for/match:
condition only; function: header only; other statements: whole statement; class: header), `@warning_ignore_start/_restore` regions, and the
project warning levels `debug/gdscript/warnings/*` of project.godot (0 ignore, 1 warn, 2 error, also for the four warnings that are errors by default).

## CLI additions (gdcheck.py)
`--only CODE[,CODE]`, `--files-from FILE|-`, `--color`, timing in the summary line, exit code 1 iff there is at least one error,
`GDCHECK_DISABLE=gdanalyze,gddecl` environment variable switches a pipeline stage off (used by the tests to isolate one stage).

## Not done / limits
- Types of annotated variables are known from declarations and trivially typed initializers only (literals, builtin constructors); the export checks
  skip the cases that need real expression typing (no false errors, some misses).
- `unused-signal` is deliberately conservative (see table).
- `abstract` instantiation (`Foo.new()` of an abstract class) and everything inside function bodies belong to gdanalyze.
- No MISSING_TOOL for scripts extending a global class defined through an autoload scene.

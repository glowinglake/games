# tools/check: engine-free proof for the Changban game

Python 3.14 + numpy only. **Never starts Godot** (the user forbade it). `tools/check/all.sh` runs every tool and prints one summary.
Engine API data: Godot **4.8-stable** (commit 6b1d9928daae3867beddb1110a99468b4b09cf34), class reference XML of `doc/classes` and `modules/*/doc_classes`
in `data/xml_src/` (1105 files) compiled by `gdapi.py` into `data/api.json` (1065 classes, 38 builtin types). Reference C++ sources (plain text, read only)
that the checkers were ported from are in `data/src_ref/`; every download is listed in `data/SOURCES.md`.

## Quick start (from the repository root)
```
tools/check/all.sh --quick --partial     # all tools, one summary (about 2 min). Drop --quick to add ~1000 unit tests of the tools (about 3 min).
python3 tools/check/gdcheck.py next/game                 # GDScript: every script of the project
python3 tools/check/gdcheck.py next/game/scripts/battle/fighter.gd   # only some files (class tables still come from the whole project)
python3 tools/check/contract.py                          # classes/functions/signals of ARCHITECTURE.md section 7 exist with the contract signatures
python3 tools/check/shadercheck.py next/game             # shaders + set_shader_parameter names
python3 tools/check/validate_data.py --partial           # JSON content (drop --partial when all 30 heroes and 10 campaigns exist)
python3 tools/check/gdsim.py tools/check/tests/sim/battle_smoke.py   # the whole Battle in the simulator (see below)
```
Exit code 1 = at least one error. `all.sh` flags: `--quick` (skip the unit tests of the tools), `--partial` (data authors still writing).

## gdcheck: static checker for GDScript 4
`gdcheck.py` = pipeline: `gdparse.py` (tokenizer + parser of the full GDScript 4 grammar, modelled on Godot's parser: indentation, lambdas incl. multi-line in call arguments,
`match` patterns, typed arrays/dictionaries, setget blocks, annotations, `$`/`%` paths, `await`, `is not`, `not in`, ...; errors are reported at the previous token like Godot)
-> `gdclass.py` (project index: `class_name` registry, autoloads from project.godot, class tables, inheritance, type references)
-> `gddecl.py` (declaration level: class_name clashes, unknown types, overrides, native method clashes, annotations, export types, onready, property accessors, signals,
`@warning_ignore` handling, input actions, .tscn references) -> `gdanalyze*.py` (function bodies and initializers: names, types via `gdtypes.py`, calls and argument
counts/types, operators, assignments, `:=` inference, returns and missing returns, static rules, signal arity, constants, loops, match, lambdas, await, warnings).
The type logic (`gdtypes.py`) is a port of Godot's `is_type_compatible`, `check_type_compatibility`, Variant operator tables and `can_convert_strict`.

* **error** = Godot refuses to load the script, or the code certainly raises at run time. **warning** = Godot's default-on warnings (unused variable/parameter, shadowing,
  integer division, narrowing, unreachable code, ...) plus a few advisories. Suppress with `@warning_ignore("integer_division")` exactly like in Godot.
* Philosophy: zero false errors. Types are weak by default: an untyped variable, an untyped function result or a `Variant` silences every check. Only declared types, `:=`,
  literals, constructors and engine API return types produce errors. **Write static types** and the checker finds much more.
* Beyond what Godot reports at load time (it raises when the line runs): unknown method or property on a typed engine/script variable (`n.set_position2()`), wrong signal arity
  (`sig.emit(1)` for `signal s(a, b)`, `connect(callable)` with a wrong parameter count), unknown `emit_signal` names, `load("res://missing")`, unknown input actions, missing .tscn references.
* Options: `--errors-only`, `--no-warn unused-var,shadow`, `--only CODE,...`, `--json`, `--stats` (count per code), `-q`, `--files-from FILE`.
  Env: `GDCHECK_DISABLE=gdanalyze,gddecl` switches a stage off (debugging).
* Library: `import gdcheck; diags = gdcheck.check_source(text, "res://x.gd", project_root)`; `check_file(path)`; `check_project(root)` -> `{res_path: [Diag]}`.
  `Diag` has `.line .col .severity .code .msg .path`. The simulator can read the type annotations `expr.t` / `expr.cv` that `gdanalyze` stores on the AST.
* Codes (tags) and Godot's messages: `corpus/TAGS.md`. Status and known gaps: `docs/GDANALYZE_STATUS.md`, `docs/GDDECL_STATUS.md`, `docs/GDTYPES_STATUS.md`.
* **Validation**: `python3 tools/check/tests/run_corpus.py` runs the corpus: `corpus/broken` (176 scripts, one known Godot error or default warning each, marked `# EXPECT: error <tag>`),
  `corpus/ok` (72 valid scripts that look suspicious: false-positive traps) and `corpus/runtime` (9 scripts Godot loads but that fail when run). Result today: 0 failures.
  All scripts of `game/` (the user's playable copy) and `backups/*` (they ran in the real engine) give 0 errors.
* Not covered (by design, they would need the engine): rendering, physics, scene (.tscn) contents beyond script/resource references, node paths of `$X` against scenes, shader uniform types
  across scripts when the shader cannot be resolved, anything that depends on assets the checker cannot decode.

## contract: the interface contract of ARCHITECTURE.md section 7
`contract.py` parses the code block of section 7 ("Keep these signatures exact") and compares every class, static/instance function, signal and variable with the real scripts:
existence, `static`, parameter count/types (a script may add parameters with defaults, accept a base type, return a subclass), return types, signal parameters, `extends`.
Parameter names that differ are only printed with `-v` (they do not matter to callers).

## shadercheck: Godot shader compiler rules
`shadercheck.py next/game` checks every `.gdshader` and `.gdshaderinc`: preprocessor (`#include` resolved against res://, `#define`, `#if/#ifdef`), types, built-ins per shader type and stage
(spatial, canvas_item, sky, particles, fog), render modes, helper functions (they get no stage built-ins such as `UV`), int/float mixing, hints, varyings, samplers, `global uniform`s against
`[shader_globals]` of project.godot. It stops at the first error per shader like the engine (`--all-errors` keeps going). It also compares `set_shader_parameter("name")` and friends in scripts
with the real uniforms (resolves the shader when `x.shader = load(...)` is visible). Tables are extracted from `servers/rendering/shader_types.cpp` and `shader_language.cpp`
(`gen_shader_api.py` -> `data/shader_api.json`). Corpus: `corpus_shader/broken` (117) + `ok` (46). Details: `docs/SHADERCHECK.md`.

## validate_data: JSON content
`validate_data.py [--partial] [--hero ID ...] [--campaign ID ...] [--no-warn] [-v] [--strict-assets] [--json]` validates `data/index.json`, heroes, weapons and campaigns against
ARCHITECTURE.md sections 4-6: schemas and ranges, cross references, move chains (reachability, dead ends), pose joints, uniqueness between heroes (`-v` prints the most similar pairs),
balance outliers, campaign reachability (positions inside map bounds and outside obstacles, objectives, events, lose conditions), asset references. Closed lists (fx types, sfx keys,
music ids ...) come from docs/FX_CATALOG.md, docs/SOUND_KEYS.md and `data/closed_lists.json`. Fixtures: `tests/data_fixtures/` (1 good mini game, 227 broken variants).

## gdsim: run GDScript logic outside the engine

```
python3 tools/check/gdsim.py tools/check/tests/engine_moveset.gd     run a test script (prints its output, exit code 0 = pass)
python3 tools/check/gdsim.py my_test.py                              run a Python test with `sim` predefined
python3 tools/check/gdsim.py --all                                   every test in tools/check/tests/sim (called by all.sh)
python3 tools/check/gdsim.py --typecheck-all [--project game]        transpile + compile every script
python3 tools/check/gdsim.py --load-all [--project game]             also execute class bodies and static inits
python3 tools/check/gdsim.py --transpile path/to/x.gd                print the generated Python
python3 tools/check/gdsim.py script.gd -- arg1 arg2                  arguments after `--` are OS.get_cmdline_user_args()
options: --project DIR (res:// root, default next/game)   --seed N
python3 tools/check/tests/sim/bench_crowd.py 300 60                  CrowdSim benchmark (soldiers, simulated seconds)
python3 tools/check/tests/test_gdsim_lang.py                         the 170 language tests
```

### Writing a test in GDScript (the format the agents already use)
A `.gd` test is any script. If it `extends SceneTree`, `_init()` is the main script and `quit(code)` sets the exit code. Otherwise gdsim
creates an instance (`_init()` runs) and then calls `run()` (or `main()`); an int result is the number of failures (non-zero = fail).
```gdscript
extends RefCounted
var fails := 0
func ck(name: String, ok: bool) -> void:
	if not ok:
		fails += 1
		print("FAIL ", name)
func run() -> int:
	var m := MoveSet.new()            # global classes (class_name) of the project are visible
	ck("busy after start", ...)
	print("%d failed" % fails)
	return fails
```
Mock objects can be inner classes (`class MockFighter extends RefCounted:`) or Python objects. Use `Array`/`Dictionary` from `gdrt` when you pass
collections from Python (`gdrt.Array([1, 2])`).

### Writing a test in Python
```python
from gdsim import Sim
from gdrt import Vector2, Array
sim = Sim("next/game")                     # res:// root; creates a fresh SceneTree (sim.tree)
Fighter = sim.load("Fighter")              # class_name or res:// path -> Python class
f = sim.new("Fighter"); f.setup("zhao_yun", 0, 0, 1.0)
sim.tree.root.add_child(f)                 # Nodes enter the tree (calls _ready, _process ...)
sim.run(5.0, 1 / 60)                       # step the tree for 5 simulated seconds
sim.call_static("GameData", "hero", "zhao_yun")
sim.guard(f.take_hit, h, Vector2.ZERO, None)   # convert any Python error into GDScriptError with the GDScript stack (file:line)
sim.autoload["Name"]                       # autoload instance (project.godot [autoload])
```
`GDScriptError.gd_stack` is a list of `(res path, GDScript line, function)`, innermost first. Printing the exception shows it.
Python objects given to GDScript must behave like Godot values (`gdrt.Vector2`, `gdrt.Array`, `gdrt.Dictionary`, ...), see `gdrt/CONVENTIONS.md`.

### What is simulated
`gdrt` provides values, strings, containers, random (exact PCG), JSON/FileAccess, the object model (signals, callables, coroutines), and `gdrt.engine`
the engine classes (Node tree, SceneTree with `step(dt)`, timers, tweens, Node3D transforms, meshes, Input ...). Everything outside the real renderer and
physics works; rendering calls are recorded no-ops. Known differences from Godot: docs/GDSIM_STATUS.md. Request log for the object model: docs/REQUESTS_S1.md.


## Unit tests of the tools
`python3 -m unittest discover -s tools/check/tests -p 'test_*.py'` (about 1000 tests, 3 min): gdapi, gdtypes, gdanalyze, gddecl, corpus, shadercheck, validate_data, gdrt (values, strings, containers,
random, objects, engine stubs), gdsim language tests. Expected values come from Godot's documentation and source, never from the code under test.

## Layout
`gdast.py gdparse.py` parser | `gdapi.py data/` API database | `gdtypes.py gdclass.py gddecl*.py gdanalyze*.py gdcheck.py` checker | `shadercheck.py gen_shader_api.py corpus_shader/` shaders |
`validate_data.py` data | `gdrt/` runtime library of the simulator | `gdtranspile.py gdsim.py gdsim_rt.py` simulator | `corpus/ tests/ docs/` corpora, tests, status notes.

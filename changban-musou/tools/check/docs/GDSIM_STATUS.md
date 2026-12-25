# gdsim status (fork S1): supported, unsupported, known deviations

Files: `gdtranspile.py` (GDScript -> Python), `gdsim_rt.py` (runtime helpers `_r_*`), `gdsim.py` (Sim, loader, CLI), tests in
`tests/test_gdsim_lang.py` and `tests/sim/`. Protocol with the object/engine stubs: `gdrt/OBJ_CONVENTIONS.md`; decisions: `REQUESTS_S1.md`.
Godot is never started; everything below runs on Python 3.14 (+ gdrt, gdapi).

## Verified (tests run, 2026-12-23)
- `python3 tools/check/gdsim.py --typecheck-all --project next/game` : every script transpiles and compiles; `--load-all` also executes class bodies and static inits.
- `game/tests/run_tests.gd` (87 checks that passed in the real engine): `python3 tools/check/gdsim.py game/tests/run_tests.gd --project game` -> `87 checks, 0 failed`.
- 193 language tests (`tests/test_gdsim_lang.py`), expected values from GDScript semantics.
- The other agents' gdsim tests run unchanged: engine_moveset (582 checks), engine_fighter (225), engine_battle (55), ai_director (115), world_buildings (442),
  world_siege (3496), ai_sim_smoke; ai_officer.gd runs 16 of 24 officer scenarios, then stops on a test-mock error (see REQUESTS_S1.md).
- Differential test: the optimizing code generator and `GDSIM_NOOPT=1` give identical CrowdSim state (`tests/sim/differential_opt.py`).
- Speed (this Mac, shared with other jobs): next/game CrowdSim, 300 soldiers requested (399 slots), 60 simulated seconds = 3600 frames in about 14-16 s
  (about 4 ms per frame); `python3 tools/check/tests/sim/bench_crowd.py 300 60`.

## Supported language features
Everything the 108 scripts of next/game use: classes, inner classes, `class_name`, `extends` of engine classes / script classes / paths / inner classes, static funcs and vars,
consts and enums (folded at transpile time when possible), setget (inline blocks and `get = f, set = g`), signals, `await` (signals, coroutines, timers), lambdas (capture by value),
match (all pattern kinds, guards), typed arrays and dictionaries (checked by gdrt), value-type semantics (`v.x = 1`, `t.origin.x += 1`, `arr[i].y = 2`), by-reference Array/Dictionary/Packed arrays,
`@onready`, `@export` (plain members), `$Path`, `%Unique`, `preload`/`load`, autoloads from project.godot, int/float arithmetic rules, typed coercions (int -> float, float -> int),
default arguments evaluated per call, rest parameters, `super`, `is`/`as`, string formatting, `for` over int/range/Array/Packed/Dictionary/String/Vector2i/objects with `_iter_*`.

## Not supported / known deviations from Godot
- Integer overflow does not wrap at 64 bit in `+ - * <<` (Python ints are unbounded). Division/modulo/pow follow Godot.
- Vector and Color components are 64 bit floats (gdrt option `config.float32` exists but is off).
- `GDScript.new()` + `source_code` + `reload()` (runtime script compilation) is not supported.
- `Callable`s of engine methods are `Callable(obj, name)`; the call goes through the engine stub, not through a C++ method table.
- Dictionary keys `1`, `1.0` and `true` collide (Python hashing; documented in gdrt/UNIMPLEMENTED.md).
- Run-time errors are exceptions (Godot prints the error and continues with null); a script error ends the test. `push_error` raises in strict mode (default).
- `Time.get_ticks_*` use the simulated clock (0 until the scene tree steps), so timing printouts of scripts show 0.
- An untyped function parameter that is a `float` is not coerced (only `float`-typed ones are).
- `await` of a call that is not a coroutine continues at once (as in Godot); a coroutine called without `await` runs until its first suspension (as in Godot).
- Property access on values of unknown static type goes through `_r_ga` (Dictionary key first, then attribute): a Dictionary key named like a Dictionary method is read as a key, as in GDScript.
- `match` literal patterns compare with `==` semantics (int/float equal by value); GDScript's exact rule for mixed types was not verified in the engine.

## How the generated code looks (for debugging)
`python3 tools/check/gdsim.py --transpile next/game/scripts/battle/crowd_sim.gd`. Names: `_r_*` runtime helpers, `_u_*` utility functions, `_e_*` engine classes, `_s_*` singletons,
`_g_*` global script classes, `_C<n>` class aliases, `_t<n>` temporaries, `_lam<n>` hoisted lambdas. A Python traceback refers to `<gd:res://path>` with Python line numbers;
`gdsim.convert_exception(e).gd_stack` / `Sim.guard(fn)` give GDScript file:line.

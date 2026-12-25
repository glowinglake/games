# gdanalyze status (worker "X": body analyzer)

Files: `gdanalyze.py` (driver, class level, member types, hooks), `gdanalyze_base.py` (Local/Scope/FnCtx, UNSURE, safe gdtypes wrappers),
`gdanalyze_expr.py` (names, attributes, subscripts, operators, casts, literals, lambdas, await, preload), `gdanalyze_call.py`
(constructors, utility functions, self/method/static/super calls, argument validation, signals), `gdanalyze_stmt.py` (blocks, locals,
if/for/while/match/return, assignments, shadowing and unused warnings). Tests: `tests/test_gdanalyze.py` (52 table driven tests).
Entry point `gdanalyze.analyze_script(project, script, diags)` is called by `gdcheck.check_script`; it is cached per script and installs
`project.hooks` (so that `gdclass.Member.type` of `:=` and untyped members works).

## Philosophy
Zero false errors. Godot's own rule is kept: only HARD types (declared, `:=`, literals, constructors, typed returns, engine API) produce errors;
untyped variables, untyped function results and Variants are WEAK and silence every check. `gdanalyze_base.UNSURE` is "our analysis gave up":
like WEAK, but `infer-variant` is not reported for it (our typing may be less exact than Godot's). Weak-but-typed values (`var x = 5` keeps
`int` with `hard=False`) are only used for the integer-division warning.

## Annotation contract (for the simulator)
Every analyzed `gdast.Expr` has `e.t` (gdtypes.T) and `e.cv` (constant value; `gdanalyze_base.CONST_UNKNOWN` = constant expression whose value is
not tracked; `gdtypes.NOCONST` = not constant). Const arrays have a python list as `cv`. `Name.ref`: `gdanalyze_base.Local` (locals, params, for/match
bindings; `.type`, `.used`) or `gdclass.Member`, or `("native", kind, owner, obj)` for engine members (kind: property/method/signal/constant/enum;
obj: T or Sig). `Attr.ref` likewise. `Call.ref`: the `gdtypes.Sig` of the resolved callee (user function, engine method, builtin method, utility,
super); a coroutine call has `ref.is_coroutine`. `Func.has_return` is set, `Var.sym`/`VarS.sym`/`Param.sym`/`For.sym` hold the `Local`.

## Tags implemented (see corpus/TAGS.md for messages)
Errors: undefined-identifier, unknown-function, unknown-member (builtin types and metatypes, `self`, and hard typed engine/script receivers),
unknown-type (member and local type annotations), arg-count, arg-type (user functions, engine and builtin methods, constructors, utility
functions), assign-type, return-type, void-return-value, void-value-use, missing-return, infer-variant, const-expr, const-assign, readonly-prop,
static-instance (instance variable/function/signal/self/`$` in static code), operator, subscript, cast, type-test, iterate, not-callable,
builtin-as-value, enum-misuse, dup-decl (locals, params, for variables, match binds), dup-key, typed-array, typed-dict, match-pattern,
self-free, abstract-new (engine singletons and abstract classes), await-misuse, get-node-misuse, super-misuse, bad-path (`preload` and
`load("res://...")` with a literal path), signal-arity (`emit`, `connect` with callable arity incl. `bind`/`unbind`, `emit_signal`),
unknown-signal (`emit_signal`/`connect` with a literal name).
Warnings (Godot's default-on set): unused-var, unused-param, unused-local-constant, shadow (global identifiers, class members, base class members),
integer-division, narrowing, int-as-enum-without-cast, enum-variable-without-default, unreachable, unreachable-pattern, standalone-expression,
standalone-ternary, incompatible-ternary, assert-always-true/false, unassigned-variable-op-assign, redundant-await, static-called-on-instance,
and our own advisory `typed-array` (an untyped `Array` stored in a typed array variable; works only when the value is typed at run time).
Not mine (fork D, `gddecl.py`): override-sig, native-clash, annotations, export types, onready, class_name clashes, property accessors, unused-signal,
empty-file, warning_ignore filtering.

## Additions beyond Godot's analyzer (all documented as "Godot raises when this runs")
- Missing member on a hard-typed engine or script receiver (`obj.foo()` / `obj.foo`): error `unknown-member`. Silent when the class (or a script base)
  defines `_get`/`_set`/`_get_property_list`, when the name is a member of any engine descendant class of the static type, when a getter/setter
  method `get_foo`/`set_foo`/`is_foo`/`has_foo` exists (engine properties that the XML omits, for example `KinematicCollision2D.collider`), or when ANY
  script of the project declares a `func/var/const/signal/enum/class` with that name (duck typing across scripts; `$Node.member`, physics body
  callbacks). Only a name that exists nowhere is reported.
- String names: `Callable(obj, "m")`, `call/call_deferred/callv("m")`, `tween_property(obj, "p")` with a literal that names nothing (same rules);
  silent when the script contains `has_method("m")` (defensive coupling).
- `Array[T].append/push_back/push_front/insert/fill` with a hard value that is incompatible with T: error `typed-array`.
- `emit_signal`/`connect` literal signal names checked against the signals of script chain, native chain, descendants and project declarations.

## Heuristics and accepted risks
- Engine API data is the XML: undocumented engine properties are only recognised through getters (above).
- `$Path` and `get_node()` are `Node` (hard) like Godot; member access on them is only reported when nothing in the project or engine has that name.
- Constant folding is limited to scalars, strings, bools, const arrays; everything else that Godot folds is `CONST_UNKNOWN` (generous: `const-expr`
  is only reported for certain non-constants: calls of user/engine methods, variables, `self`, `$`, constructors of shared types such as
  `PackedStringArray(...)` which Godot does not fold either).
- `for x in <array literal>` gives a Variant loop variable like Godot, so `var y := x * 2.0` inside such a loop is `infer-variant` (real Godot error).
- Methods of other scripts are analyzed lazily; diagnostics of a script are stored per script path and reported when that script is checked.
- A crash of the analyzer on one declaration is reported as warning `internal` (with the Python error) and does not stop the rest of the file.

## Results (2026-12-23)
corpus: all 176 broken scripts hit with the right tag/line, 72 ok scripts clean (run_corpus.py: 0 failures; body analyzer alone covers every body level tag).
game/, backups/good-user-ok, backups/good-2229: 0 errors (game/ now shows 30 real default warnings: shadow, unused-param, integer-division, unused-var). godot-demo-projects (462 scripts, outside oracle; outdated or duck typed code
only): no false errors remain. Speed: next/game (112 files, 40k lines) 3-5 s (whole gdcheck).

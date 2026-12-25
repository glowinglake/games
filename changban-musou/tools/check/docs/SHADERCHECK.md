# shadercheck: Godot 4.8 shader checker (no engine)

`python3 tools/check/shadercheck.py next/game` checks every `.gdshader` and `.gdshaderinc` of a project, then the shader
parameter names that scripts set. Exit code 1 when there is an error. Python 3.14, standard library only.

## What it is
A port of the real compiler. Tables and rules come from the Godot 4.8-stable sources in `data/src_ref/`
(`shader_types.cpp`, `shader_language.cpp`, `shader_preprocessor.cpp`); `gen_shader_api.py` turns the tables into
`data/shader_api.json` (751 built-in function overloads, 317 built-in variables of 6 shader types, render modes,
stencil modes, keywords). The parser is written like the engine's (one pass that parses and types), so it reports the
**same first error on the same line** with the engine's wording. Like the engine it stops at the first error of a shader.
`--all-errors` skips the broken function and goes on (later errors may be consequences).

## Usage
```
python3 tools/check/shadercheck.py <project dir | file.gdshader> [--no-scripts] [--all-errors] [--json] [-q]
```
Python: `shadercheck.check_file(path, project_root=None, all_errors=False)`, `check_project(root, scripts=True)`,
`check_scripts(root)`, `analyze(path, root)` (shader tree and uniforms), `uniform_table(root)` (for the gdcheck AST pass).
`Diag`: `path line severity code msg`. The project root is the folder with `project.godot` (`res://`); it also gives the
renderer and the `[shader_globals]`.

## Checked (all verified by the corpus)
Preprocessor: `#define` (also function-like, `##`), `#undef`, `#if/#ifdef/#ifndef/#elif/#else/#endif` with `defined()`,
`#include` (relative or `res://`, once only, cycles), `#error`, `#pragma disable_preprocessor`, built-in defines
(`CURRENT_RENDERER`, `RENDERER_*`). Lexer: numbers with suffixes and the engine's numeric errors. Types and operators exactly as in
`_validate_operator` (no implicit int/float conversion; integer constants convert only as call arguments, in constructors
and in uniform defaults). Built-in function overloads, constructors, `out` arguments, const arguments. Built-in variables
per stage with read/write access (`UV` is read-only in `fragment()`, writable in `vertex()`), helper functions see only
`TIME PI TAU E`. Swizzles (mixed sets, duplicates on assignment), arrays (sizes, constant index range, `.length()`), structs,
switch/case, loops, `discard` rules, `return` rules (not in `vertex()/fragment()/light()`, missing return), recursion, call
before definition, overloads, sampler arguments (filter/repeat/hint must agree for every call), frag-only functions
(`dFdx`...) in `vertex()` (also through helper functions), varyings (stage rules, `flat` for integers), uniforms (all hints,
instance and global uniforms, arrays, defaults must be constants), render modes and stencil modes, `shader_type`,
redefinition of built-ins (`const float PI` is an error), global uniforms against `[shader_globals]` (name and type).
Scripts: `set_shader_parameter / get_shader_parameter / set_instance_shader_parameter("name", value)`, `"shader_parameter/name"`
strings and `RenderingServer.global_shader_parameter_*` names against the real uniforms; the shader of a receiver is
found from `x.shader = load/preload("res://....gdshader")` in the same function (or the shaders named in the script),
literal values are type checked (a `Color` for a `float` uniform is an error).

## Tags (`Diag.code`)
`syntax condition undefined-identifier wrong-stage type-mismatch operator-types function-args constructor member redefinition
render-mode hint assign-uniform assign-readonly varying return discard loop-control recursion stage-restricted division-by-zero
const-expr array struct precision shader-type main-function global-uniform preprocessor internal` and for scripts
`unknown-uniform uniform-in-other-shader instance-uniform uniform-type global-uniform`.
`wrong-stage` = the name is a built-in of another stage (or of the processor functions only); the message adds a note.

## Proof
`python3 tools/check/tests/test_shadercheck.py` (about 1 s): 109 broken shaders in `corpus_shader/broken` (each: exactly one
error, at the line of its `// EXPECT: error <tag>` marker, with that tag), 45 valid shaders in `corpus_shader/ok`
(zero diagnostics), all shaders that ran in the real engine (`game/shaders`, `backups/*/shaders`) with zero errors, an error
inserted into every function of every real shader is found at that line, 400 random token mutations never crash it,
plus tests of the preprocessor, the tables, the tokenizer and the script check. Regenerate the corpus with
`python3 -I tools/check/corpus_shader/gen_broken.py` / `gen_ok.py`.

## Not done / differences
- Engine warnings (unused uniform, float comparison...) are off by default in Godot and not implemented.
- `#pragma disable_preprocessor` only skips the directive. Preprocessor conditions are evaluated by Python on a checked token
  set, not by the engine's expression class. Macro arguments must fit on one line.
- Not checked: number of varyings, uniform buffer size, XR multiview texture rules, `gl_compatibility` limits (only the
  `high_end` function list is applied for that renderer).
- Script cross-check is a regex scan (swap `scan_calls()` for the AST of gdparse later). The shader of a receiver that is created
  elsewhere is unknown: then the name only has to exist in some shader.
- A standalone `.gdshaderinc` (included by no shader) is checked with every stage's built-ins allowed and none read-only.

# tools/ui: look at UI screens and test UI logic without the engine

`gdlite` translates our GDScript to Python (the real `.gd` files run, nothing is ported by hand) and renders the recorded
`draw_*` calls to PNG with the real macOS fonts. It never starts Godot. Python 3.14 + numpy + Pillow only, no installs.

```
python3 tools/ui/preview.py tools/ui/scenarios/kit_demo.json [--out /tmp/ui_preview] [--only name] [--scale 0.5] [--size 1280x720] [--ss 3] [--bg '#202020'|transparent] [-v]
python3 tools/ui/run_tests.py [file.gd|dir ...] [-v] [-k text]      # default: tools/ui/tests
```
Exit code 1 when a shot raised or a test failed. Errors name the `.gd` file and line (traceback is limited to `.gd` frames).

## Scenario (JSON list of shots)
`name`, `script` (`res://scripts/ui/screens/x.gd`, or a path relative to the scenario / tools/ui), `size` [w,h] (window size, the
PNG is size x `--scale`; the project stretch is canvas_items + expand on 1920x1080, so 1280x720 is the same layout scaled, 2580x1080
and 1920x1440 give the screen a bigger virtual `size`), `t` seconds (`_process(1/30)` steps, so entrance animations are at that stage), `ctx` (dict for
`open`), `focus` (item id), `profile` (overrides: `gold`, `unlocked_heroes`, `settings`: {...}, `heroes`: {id: {level, xp, owned,
equipped}}, any other Profile key), `pad_mode`, `pre_calls` (after `open`, before time), `calls` (after time, before drawing):
`[["move_focus",[1,0]], ["show_modal",["quit","Quit?","Body","Yes","No"]]]` (the list is the argument list; `[1,0]` for
`move_focus` is one `Vector2i`); a nested array of 2 numbers becomes `Vector2i` for `move_focus`, else `Vector2`. Per shot it prints: png, draw calls, items, `UiStyle.fit_log` entries (log_fit is on), item ids whose
rect leaves 1920x1080, strings whose box leaves the window. Scripts without `open` (a Hud) work too: use `pre_calls`/`calls`.

## Fixtures (`tools/ui/fixtures/`)
36 heroes, 36 weapons, 10 campaigns in the ARCHITECTURE schema, with deliberate worst-case texts (38 character title, 380 character
bios, 32 character campaign title, 36 character weapon names). `res://data/<kind>/<id>.json` resolves to the real file in
`next/game/data/` when it exists, else to the fixture: per id, never per field. `fixtures/_build.py` regenerates them.
`GameData` and `Profile` read through this, so the real `game_data.gd` runs unchanged.

## Supported GDScript subset
Classes (`class_name`, `extends` of a script or engine stub, `static var`, `const`, `enum`, `signal`, `var` with a per-instance copy
of arrays and dicts, `static func`, default arguments (fresh each call), `_init`, `super`), types (hints are read, `float` hints
convert ints), if/elif/else, for (array, dict, range, int, string, packed), while, match (values, `a, b`, `_`, `var x`, `when`),
break/continue/pass/return, ternary, and/or/not/`&&`/`||`/`!`, `in`, `is`, `as`, single-expression lambdas, `await` (no-op), `assert`,
`&"name"`, `@onready/@export`, `%` string format, int `/` truncation, `str()` in Godot format, value types with copy semantics
(Vector2/2i/3, Color, Rect2/2i, Transform2D), String / Array / Dictionary / Packed*Array methods, JSON, FileAccess, DirAccess.
**Not supported** (clear error with file:line): inner classes, `@tool`, get/set properties, `$Node` / `%Node`, multi-line lambdas
and nested funcs, `extends "res://x.gd"`, array/dict match patterns, `Dictionary.key` access (write `d["key"]`), static members in
funcs, rendering of 3D, shaders, `Label`/`ColorRect` child nodes are only drawn if they have a `_draw` (ColorRect/TextureRect do).
Engine stubs: `tools/ui/gdlite/engine.py` (Node, CanvasItem, Control, Viewport, Font, Input, InputEvent*, JSON, FileAccess ...).
Python stand-ins when no `.gd` defines them: `AudioBus`, `GameData`; `Controls` is always the stand-in (default prompts J K L Space
Shift ' P Tab Esc) unless you pass `--real Controls`. `user://` is `/tmp/ui_preview/user/`, `res://` is `next/game/`.
Unknown ALL_CAPS members of a stub return a dummy int (listed as a warning at the end of every run).

## Tests
`tests/test_*.gd`: `extends RefCounted`, `func test_*()`, call `check(cond, message)` (all checks run) or `assert`. Every test gets
fresh statics and an empty `user://`. `test_bug_*` marks a known bug in the game code: it must fail, the run stays green, and it
turns red when the bug is fixed (then rename it). Helpers in `tests/support/` (`RecScreen`, `Probe`). Test API that does not exist
in Godot: `Input.test_set_key/test_set_action/test_set_joy/test_clear`, `CanvasItem.test_text_rects/test_texts/test_call_count/
test_clear_calls`, `Camera3D.test_set_projection(center, scale)` / `test_set_behind(bool)`.

## How to add a stub
Add a class to `engine.py` (`class Foo(Node)`), list its properties in `_g_props` and its signals in `_g_signals` (that is how the
translator resolves bare names in subclasses), internal helpers start with `_g_`. It is registered by name automatically.
Run `python3 tools/ui/run_tests.py` after a change: translated code is cached in `/tmp/ui_preview/cache` (keyed by the sources
of gdlite too).

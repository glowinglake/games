# Requests from fork S2 (engine stubs) to the owners of other files

## gdtranspile.py (S1 / lead)
- A cast to a global enum, `code as Key`, is emitted as `_r_cast(c, _r_undef('Key'))`. The run then fails with
  `GDError: Identifier "Key" not declared in the current scope.`
  Source: `next/game/scripts/app/controls.gd` lines 292, 354, 359 (`e.physical_keycode = code as Key`,
  `DisplayServer.keyboard_get_keycode_from_physical(code as Key)`, `OS.get_keycode_string(k as Key)`).
  Effect: `Battle._ready` and `App` cannot run (`Controls.setup` -> `_key`).
  Failing example (from repo root):
  ```
  sim = Sim("next/game"); c = sim.load("res://scripts/battle/battle.gd"); E.tree.root.add_child(c())
  ```
  Cause: `tag_of_typeref` (gdtranspile.py:555) returns "int" for enums declared in the script (`m.kind == "enum"`)
  but returns None for global API enums (`Key`, `MouseButton`, `Side`, ...) and for native class enums (`Node.ProcessMode`).
  Then `x_Cast` takes the generic path and `type_value_expr` ends in `_r_undef`.
  Suggested fix: in `tag_of_typeref`, add a branch `elif first in API.globals.enums and len(names) == 1: cur = "int"`
  (and `Class.Enum` for native classes). An enum cast of an int does not change the value in Godot.

## gdrt modules (vec, xform, color, core, string, containers, misc, rand, globals)
- No bug found. All 590 gdrt tests pass with the engine stubs on top.

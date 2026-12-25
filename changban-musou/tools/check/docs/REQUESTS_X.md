# Requests from fork X (body analyzer) to the owners of other files

## gdparse.py (lead) - both still open on 2026-12-23, both produce FALSE syntax errors on valid Godot 4 code
1. `pass` is a valid member of a class body (Godot's parse_class_body has `case PASS`). The parser reports `Unexpected "pass" in class body.`:
   ```
   class Child extends Node:
   	pass
   ```
2. A multi-line lambda in call arguments whose closing `)` sits on its own line with the SAME indentation as the lambda body is valid
   (godot-demo-projects audio/rhythm_game/game_state/note_manager.gd:27-29):
   ```
   	_play_stats.changed.connect(
   		func() -> void:
   			play_stats_updated.emit(_play_stats)
   			)
   ```
   The block parser treats `)` as a statement start ("Expected statement, found )"). While parsing a lambda block (self.lambda_inline > 0 or the
   lambda started inside brackets), a token `)` `]` `}` or `,` at the start of a line must end the block.
(`$%Name` is fixed.)

## gdclass.py (lead)
- `resolve_typeref` does not know global enums (`Key`), native enums (`Node.ProcessMode`, or `ProcessMode` inside a script that extends Node)
  nor autoload names used as types (`Log`, `Log.LogType`); gdanalyze.resolve_type works around it (resolve_enum_typeref). Script classes
  returned by it need `ensure_bases()` before `.native_base` is valid (gdanalyze.ensure_t_bases does that).

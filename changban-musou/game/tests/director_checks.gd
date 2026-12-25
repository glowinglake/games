extends SceneTree
## Runs the Director checks (tools/check/tests/ai_director.gd) with the real GDScript engine.
## Run: tools/godot.sh next/game --headless --script res://tests/director_checks.gd
## Godot exits with 0 even on script errors: read the output. The last line must be "checks: N  failed: 0".

const TEST_PATH := "../../tools/check/tests/ai_director.gd"


func _init() -> void:
	var path: String = ProjectSettings.globalize_path("res://").path_join(TEST_PATH).simplify_path()
	var src: String = FileAccess.get_file_as_string(path)
	if src == "":
		print("director_checks: cannot read ", path)
		quit(2)
		return
	var gs := GDScript.new()
	gs.source_code = src
	var err: int = gs.reload()
	if err != OK:
		print("director_checks: the test script does not compile, error ", err)
		quit(3)
		return
	var t: Object = gs.new()
	var failed: int = int(t.call("run"))
	quit(1 if failed > 0 else 0)

extends SceneTree
## Runs tools/check/tests/camp5_flow.gd inside the real engine, headless (the real Director and a mock crowd). Author: camp-5.
## tools/godot.sh next/game --headless --quit-after 200000 --script <abs path>/camp5_run.gd 2>&1 | head -c 20000000 > out.txt      (about 1 minute; ALWAYS cap the output: a failing run once wrote 8 GB)
func _init() -> void:
	var path: String = ProjectSettings.globalize_path("res://").path_join("../../tools/check/tests/camp5_flow.gd").simplify_path()
	var g := GDScript.new()
	g.source_code = FileAccess.get_file_as_string(path)
	var err: int = g.reload()
	if err != OK:
		print("FAIL: camp5_flow.gd does not compile (error %d)" % err)
		quit(2)
		return
	var t: Object = g.new()
	var args: PackedStringArray = OS.get_cmdline_user_args()
	if args.size() > 0:
		t.set("only", args[0])
	var fails: int = int(t.call("run"))
	quit(1 if fails > 0 else 0)

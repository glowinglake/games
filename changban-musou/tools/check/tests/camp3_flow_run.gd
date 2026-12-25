extends SceneTree
## Engine runner for camp3_flow.gd (campaign author camp-3): real Director, mock crowd, headless. Needs the engine, so only through tools/godot.sh.
## tools/godot.sh next/game --headless --quit-after 5 --script ~/changban-musou/tools/check/tests/camp3_flow_run.gd -- all
## Arguments after "--": all | victory <id> | idle <id> | dead <id> | burn | duel | build   (ids: red_cliffs, tong_gate). Exit code = failed checks.

func _init() -> void:
	var args := OS.get_cmdline_user_args()
	var which: String = args[0] if args.size() > 0 else "all"
	var path := ProjectSettings.globalize_path("res://").path_join("../../tools/check/tests/camp3_flow.gd").simplify_path()
	var T: GDScript = load(path)
	var t = T.new()
	var t0 := Time.get_ticks_msec()
	match which:
		"victory":
			t.t_victory(args[1], 1500.0, ["e_chain_cut", "e_raft_sunk", "e_rescue1", "e_rescue2", "e_cai_mao_dead"] if args[1] == "red_cliffs" else [], 3.0, 30.0)
		"idle":
			t.t_idle(args[1], 1500.0)
		"dead":
			t.t_player_dead(args[1])
		"burn":
			t.t_burn_rescue()
		"duel":
			t.t_duel()
		"build":
			t.t_build()
		_:
			t.run()
	print("elapsed %.1f s, failed checks: %d" % [float(Time.get_ticks_msec() - t0) / 1000.0, t.fails])
	quit(t.fails)

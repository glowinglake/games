extends SceneTree
## Walks through the real game: every screen, loading, battle. Saves pictures.
## tools/godot.sh next/game --script res://tests/tour.gd -- --shots=/tmp/tour --campaign=changban --hero=zhao_yun --battle=20 [--skip-ui]
var a := {"shots": "/tmp/tour", "campaign": "changban", "hero": "zhao_yun", "battle": "15", "difficulty": "normal", "every": "3"}
var app: Node

func _initialize() -> void:
	for s in OS.get_cmdline_user_args():
		var p := s.trim_prefix("--").split("=")
		a[p[0]] = p[1] if p.size() > 1 else "1"
	DirAccess.make_dir_recursive_absolute(String(a["shots"]))
	_run()

func _wait(t: float) -> void:
	await create_timer(t, true, false, true).timeout

func _shot(n: String) -> void:
	if DisplayServer.get_name() == "headless":
		return
	await RenderingServer.frame_post_draw
	var im := root.get_texture().get_image()
	im.save_jpg("%s/%s.jpg" % [a["shots"], n], 0.88)

func _go(target: String, data := {}) -> void:
	print("TOUR ", app.flow.state, " -> ", target, " ", data)
	var was: String = app.flow.state
	for i in 20:
		app._on_screen_go(target, data, app._shown)
		await _wait(0.3)
		if app.flow.state != was:
			break
	while app.is_fading():
		await _wait(0.1)
	await _wait(0.6)

func _run() -> void:
	await process_frame
	change_scene_to_file("res://main.tscn")
	await _wait(1.0)
	(load("res://scripts/app/profile.gd") as GDScript).call("set_setting", "unlock_all", true)
	app = current_scene
	if not a.has("skip-ui"):
		await _shot("01_title")
	await _go("menu")
	if not a.has("skip-ui"):
		await _shot("02_menu")
		for t in ["free", "gallery", "armory", "settings", "credits"]:
			await _go(t); await _wait(0.6); await _shot("03_" + t); app._on_screen_back(app._shown); await _wait(1.0)
	await _go("campaign"); await _shot("04_campaign")
	await _go("hero", {"campaign": a["campaign"], "difficulty": a["difficulty"]}); await _shot("05_hero")
	await _go("weapon", {"hero": a["hero"]}); await _shot("06_weapon")
	await _go("briefing", {"weapon": 0}); await _shot("07_briefing")
	await _go("loading"); await _shot("08_loading")
	var t0 := Time.get_ticks_msec()
	while app.flow.state == "loading" and Time.get_ticks_msec() - t0 < 90000:
		await _wait(0.1)
	print("TOUR state ", app.flow.state, " after load ms ", Time.get_ticks_msec() - t0, " ", app.flow.error_info)
	while app.is_fading():
		await _wait(0.2)
	print("TOUR battle visible after ms ", Time.get_ticks_msec() - t0)
	var end := Time.get_ticks_msec() + int(float(a["battle"]) * 1000.0)
	var i := 0
	while Time.get_ticks_msec() < end and app.flow.state == "battle":
		await _shot("10_battle_%02d" % i)
		RenderingServer.viewport_set_measure_render_time(root.get_viewport_rid(), true)
		FighterBody.timing.clear()
		var n0 := Engine.get_process_frames()
		var worst := 0.0
		var sum := 0.0
		for q in 60:
			await process_frame
			var ms := Performance.get_monitor(Performance.TIME_PROCESS) * 1000.0
			worst = maxf(worst, ms); sum += ms
		var nf := float(Engine.get_process_frames() - n0)
		var tm := {}
		for k in FighterBody.timing:
			tm[k] = snappedf(float(FighterBody.timing[k]) / nf / 1000.0, 0.01)
		print("TOUR perf fps ", Engine.get_frames_per_second(), " script ms avg ", snappedf(sum / 60.0, 0.1), " worst ", snappedf(worst, 0.1), " gpu ms ", snappedf(RenderingServer.viewport_get_measured_render_time_gpu(root.get_viewport_rid()), 0.1), " draws ", Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME), " bodies ms/frame ", tm)
		i += 1
		await _wait(float(a["every"]))
	if a.has("ui-end") and app.flow.state == "battle":
		app._on_pause_requested(); await _wait(1.0); await _shot("11_pause")
		app._resume(); await _wait(0.6)
		var b: Node = app.battle_node()
		print("TOUR force victory: ", b != null)
		b.emit_signal("finished", {"victory": true, "kos": 412, "time": 640.0, "damage_taken": 180.0, "max_chain": 96, "officers": 5, "bonus": 1})
		await _wait(5.0); await _shot("12_results_a"); await _wait(5.0); await _shot("12_results_b")
	print("TOUR end state ", app.flow.state, " ", app.flow.error_info)
	quit()

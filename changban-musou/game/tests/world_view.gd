extends SceneTree
## Builds the battlefield of a campaign WITHOUT a battle and saves 4 screenshots (start view, overview, horizon toward the sun, ground close-up).
##   tools/godot.sh next/game --script res://tests/world_view.gd -- --map=guandu --shots=/tmp/wv           (windowed: pictures need a window)
##   tools/godot.sh next/game --script res://tests/world_view.gd -- --all --shots=/tmp/wv [--fast] [--res=2560x1440]
##   --headless works too (no pictures, the build log and timings only; add --nopics)
## Prints one WV line per map: build time, longest slice, and per shot the fps, draw calls, triangles and GPU time at the window size (default 2560x1440).
## Options: --map=<campaign id> --all --shots=<dir> --fast (no frame between build slices) --res=WxH --frames=<n frames before a shot, default 40>
##          --breakdown (draw calls and GPU time with each world group hidden in turn) --merge=1 (static batching of small pieces) --events (Director events after the shots) --only=<shot name list, comma separated> --cam=x,y,z,tx,ty,tz (extra shot named "cam") --nopics

var _opts := {}

func _initialize() -> void:
	for a in OS.get_cmdline_user_args():
		var s := String(a)
		if s.begins_with("--"):
			var kv := s.substr(2).split("=", true, 1)
			_opts[kv[0]] = kv[1] if kv.size() > 1 else "1"
	_run()

func _run() -> void:
	var ids: Array[String] = []
	if _opts.has("all"):
		ids = GameData.campaign_ids()
	else:
		ids.append(String(_opts.get("map", "changban")))
	if _opts.has("merge"):
		World.merge_static = String(_opts["merge"]) != "0"
	var res := String(_opts.get("res", "2560x1440")).split("x")
	if res.size() == 2:
		get_root().size = Vector2i(int(res[0]), int(res[1]))
	var dir := String(_opts.get("shots", "/tmp/world_view"))
	DirAccess.make_dir_recursive_absolute(dir)
	RenderingServer.viewport_set_measure_render_time(get_root().get_viewport_rid(), true)
	for id in ids:
		await _one(id, dir)
	print("WV done")
	quit()

func _one(id: String, dir: String) -> void:
	var camp := GameData.campaign(id)
	if camp.is_empty():
		print("WV ", id, " no such campaign")
		return
	var map: Dictionary = camp.get("map", {})
	var t0 := Time.get_ticks_usec()
	var nav := NavMap.new()
	nav.build(map)
	var t_nav := float(Time.get_ticks_usec() - t0) / 1000.0
	var w := World.new()
	var t1 := Time.get_ticks_usec()
	w.begin_build(map, id)
	var worst := 0
	var steps := 0
	var fast := _opts.has("fast")
	while true:
		var ts := Time.get_ticks_usec()
		var p := w.build_step()
		worst = maxi(worst, Time.get_ticks_usec() - ts)
		steps += 1
		if p >= 1.0:
			break
		if not fast:
			await process_frame
	var t_build := float(Time.get_ticks_usec() - t1) / 1000000.0
	get_root().add_child(w)
	w.set_bases(camp.get("bases", []))
	var half := Vector2(float((map["size"] as Array)[0]) * 0.5, float((map["size"] as Array)[1]) * 0.5)
	print("WV %s theme=%s size=%s build=%.1fs steps=%d worst_step=%.1fms nav=%.0fms circles=%d segments=%d scatter=%d pieces=%d" % [id, str(map.get("theme", "")), str(map.get("size", [])),
		t_build, steps, float(worst) / 1000.0, t_nav, (nav.circ.size()), (nav.sa.size()), ((w.ctx.plan.get("scatter", []) as Array).size()), w.ctx.pieces.size()])
	# terrain sanity: no NaN, flat inside the walkable rectangle except where water, mounds and cliffs are
	var bad := 0
	for i in 400:
		var x := randf_range(-half.x, half.x)
		var z := randf_range(-half.y, half.y)
		var h := w.height_at(x, z)
		if is_nan(h) or absf(h) > 80.0:
			bad += 1
	print("WV %s height samples bad=%d  h(0,0)=%.2f h(edge)=%.2f h(edge+100)=%.2f" % [id, bad, w.height_at(0, 0), w.height_at(half.x + 1.0, 0.0), w.height_at(half.x + 100.0, 0.0)])
	if _opts.has("nopics"):
		w.queue_free()
		await process_frame
		return
	# a figure of 1.8 m at the start for scale
	var st: Dictionary = camp.get("start", {"pos": [0, 0], "yaw": 0})
	var sp: Array = st.get("pos", [0, 0])
	var sx := float(sp[0])
	var sz := float(sp[1])
	var yaw := deg_to_rad(float(st.get("yaw", 0.0)))
	var fwd := Vector3(sin(yaw), 0.0, cos(yaw))
	var sy := w.height_at(sx, sz)
	var fig := MeshInstance3D.new()
	var cap := CapsuleMesh.new()
	cap.radius = 0.3
	cap.height = 1.8
	fig.mesh = cap
	fig.position = Vector3(sx, sy + 0.9, sz)
	get_root().add_child(fig)
	var cam := Camera3D.new()
	cam.fov = 60.0
	cam.far = 3000.0
	cam.current = true
	get_root().add_child(cam)
	var sun_az := deg_to_rad(float((w.ctx.theme.get("sun", {}) as Dictionary).get("azim", 0.0)))
	var to_sun := Vector3(sin(sun_az), 0.0, cos(sun_az))
	var shots := {
		"1start": [Vector3(sx, sy + 3.4, sz) - fwd * 7.0, Vector3(sx, sy + 1.3, sz) + fwd * 9.0],
		"2over": [Vector3(sx, sy + 34.0, sz) - fwd * 38.0, Vector3(sx, sy, sz) + fwd * 30.0],
		"5wide": [Vector3(0.0, 85.0, half.y * 0.45) - Vector3(fwd.x, 0.0, fwd.z) * 20.0, Vector3(0.0, 0.0, -half.y * 0.1)],
		"3horizon": [Vector3(sx, sy + 2.2, sz), Vector3(sx, sy + 12.0, sz) + to_sun * 100.0],
		"4ground": [Vector3(sx, sy + 1.3, sz) - fwd * 3.0, Vector3(sx, sy, sz) + fwd * 4.0],
	}
	if _opts.has("cam"):
		var c := String(_opts["cam"]).split(",")
		if c.size() == 6:
			shots["5cam"] = [Vector3(float(c[0]), float(c[1]), float(c[2])), Vector3(float(c[3]), float(c[4]), float(c[5]))]
	var only := String(_opts.get("only", "")).split(",", false)
	var frames := int(_opts.get("frames", 40))
	for key in shots:
		if not only.is_empty() and not only.has(String(key).substr(1)) and not only.has(String(key)):
			continue
		var s: Array = shots[key]
		cam.global_position = s[0]
		cam.look_at(s[1], Vector3.UP)
		for i in 5:
			await process_frame
		var t_f := Time.get_ticks_usec()
		for i in frames:
			await process_frame
		var secs := float(Time.get_ticks_usec() - t_f) / 1000000.0
		var calls := RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME)
		var prims := RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME)
		var gpu := RenderingServer.viewport_get_measured_render_time_gpu(get_root().get_viewport_rid())
		var cpu := RenderingServer.viewport_get_measured_render_time_cpu(get_root().get_viewport_rid())
		print("WV %s %s frame=%.1fms (%.0f fps) gpu=%.1fms cpu=%.1fms draw_calls=%d tris=%.2fM" % [id, key, secs / float(frames) * 1000.0, float(frames) / secs, gpu, cpu, calls, float(prims) / 1.0e6])
		var img := get_root().get_texture().get_image()
		img.save_png("%s/%s_%s.png" % [dir, id, key])
		if _opts.has("breakdown"):
			# draw calls and GPU time of the shot with one group of the world hidden at a time
			for ch in w.get_children():
				var n3 := ch as Node3D
				if n3 == null or not n3.visible:
					continue
				n3.visible = false
				for i in 4:
					await process_frame
				var c2 := RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME)
				var t2 := RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME)
				var g2 := RenderingServer.viewport_get_measured_render_time_gpu(get_root().get_viewport_rid())
				print("WV   without %-14s draw_calls=%d (-%d) tris=%.2fM gpu=%.1fms" % [str(ch.name), c2, calls - c2, float(t2) / 1.0e6, g2])
				n3.visible = true
			for i in 3:
				await process_frame
	if _opts.has("events"):
		await _events(w, cam, Vector3(sx, sy, sz), fwd, dir, id)
	w.queue_free()
	fig.queue_free()
	cam.queue_free()
	await process_frame
	await process_frame

## Director events on the built world: gate open/close, fire, weather, look change, ignite, break. Look in the output for errors.
func _events(w: World, cam: Camera3D, at: Vector3, fwd: Vector3, dir: String, id: String) -> void:
	var gate := ""
	var burn := ""
	var brk := ""
	for k in w.ctx.pieces:
		var p := w.ctx.pieces[k] as WorldPiece
		if p == null:
			continue
		if gate == "" and p.piece_type.begins_with("gate"):
			gate = str(k)
		if burn == "" and p.piece_type in ["tent", "tent_big", "house", "hall", "warship_small", "haystack", "watchtower"]:
			burn = str(k)
		if brk == "" and p.piece_type in ["house", "watchtower", "corner_tower", "gate_tower"]:
			brk = str(k)
	print("WV %s events: gate=%s burn=%s break=%s" % [id, gate, burn, brk])
	if gate != "":
		w.open_gate(gate)
		w.close_gate(gate)
		w.open_gate(gate)
	if burn != "":
		w.ignite(burn)
	w.start_fire(Vector2(at.x + 9.0, at.z + 9.0), 6.0)
	w.set_weather("rain")
	w.set_look({"time": "night", "ramp": 1.5, "wind": Vector2(0.5, 0.5), "fog": {"density": 0.004}})
	if brk != "":
		w.break_wall(brk)
	w.break_wall(Vector2(at.x + 3.0, at.z + 3.0))
	w.set_base_owner("none", 1)
	cam.global_position = at - fwd * 9.0 + Vector3(0, 4.0, 0)
	cam.look_at(at + fwd * 12.0 + Vector3(0, 1.0, 0), Vector3.UP)
	for i in 200:
		await process_frame
	get_root().get_texture().get_image().save_png("%s/%s_6events.png" % [dir, id])
	w.stop_fire(Vector2(at.x + 9.0, at.z + 9.0), 8.0)
	w.set_weather("clear")
	w.set_look({"time": "dawn", "ramp": 0.5})
	for i in 40:
		await process_frame

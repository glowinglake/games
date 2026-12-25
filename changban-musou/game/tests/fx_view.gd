extends SceneTree
## Effect viewer (owner fx). Plays effect types on a flat ground, in a grid, and saves pictures. Nothing here touches the real game.
##   tools/godot.sh next/game --script res://tests/fx_view.gd -- --shots=/tmp/fxview [options]
## Options (all optional):
##   --mode=grid     all effect types, one group of cols*rows for each picture set (default)
##   --mode=moves    the fx entries of the moves of the heroes in --heroes=a,b (default zhao_yun), one move for each cell, on the real timing
##   --mode=gpu      GPU cost: idle, a normal fight (4 fighters play real moves), and every finisher alone; use --res=2560x1440 --world=changban --cam=hero
##   --world=id      build the real World of that campaign (its ground, sky, light, tone mapper) instead of the flat test ground
##   --res=WxH       window size (default 1920x1080)
##   --cam=hero      camera behind the first fighter like the battle camera (default: grid overview)
##   --mode=json     entries from --json=file.json (see _mode_json), one cell each
##   --mode=load     stress: three finishers, hits, status, and a projectile volley at once; prints frame and GPU times
##   --only=text     only types whose name contains one of these words (comma separated), e.g. --only=pillar,tornado
##   --skip=text     leave out types whose name contains one of these words
##   --cols=4 --rows=3 --spacing=8 --times=0.3,0.9 (seconds after the start of a group when a picture is taken)
##   --yaw=70 (degrees; the fighters face this way, 0 = toward the camera, 90 = to the right)
##   --hero=rot      palette: rot = rotate over 8 heroes, or a hero id
##   --limit=500     stop after this many cells
##   --headless      works too: nothing is drawn, but every entry is played, so script errors and unknown types show
## Lines starting with FXV are the result lines. The picture names are <group number>_<first type>_t<time>.jpg.

const PAL_HEROES := ["zhao_yun", "guan_yu", "zhang_fei", "zhuge_liang", "cao_cao", "zhou_yu", "xiao_qiao", "sima_yi"]
## Left out of the default grid: they cover the whole screen or are bigger than a cell. Ask for them with --only=.
const NO_GRID := ["screen", "weather", "musou_burst", "finish", "fin_", "storm_snow"]

var a := {"shots": "/tmp/fxview", "mode": "grid", "only": "", "skip": "", "cols": "4", "rows": "3", "spacing": "8", "times": "0.3,0.9",
	"hero": "rot", "limit": "500", "heroes": "zhao_yun", "dist": "0", "yaw": "70", "json": "", "world": "", "res": "1920x1080", "cam": "grid", "secs": "6", "from": "0", "to": "9999", "win": "1.4"}
var fx: Fx
var world: World
var cam: Camera3D
var ground: MeshInstance3D
var cells: Array[Dummy] = []
var labels: Array[Label3D] = []
var pals: Array[Dictionary] = []
var _clock := 0.0
var _frames := 0
var _headless := false
var _unknown := 0
var _shots_n := 0
var _gpu_worst := 0.0
var _sampling := false
var _gs: Array[float] = []
var _cs: Array[float] = []
var _ds: Array[float] = []
var _fs: Array[float] = []
var _cpu_worst := 0.0

## A stand-in fighter: a capsule with a sword, the anchors and the sword trail of the contract in docs/FX_CATALOG.md section 3.
class Dummy extends Node3D:
	var yaw := 0.0
	var data := {}
	var weapon := {}
	var lock_target: Variant = null
	var trail: SwordTrail
	var _t := 0.0
	var _base := Vector3.ZERO
	var _tip := Vector3.ZERO
	var _body: MeshInstance3D

	func setup(pal: Dictionary, height: float) -> void:
		data = {"palette": pal, "height": height}
		var m := StandardMaterial3D.new()
		m.albedo_color = Color(String(pal.get("main", "#808080")))
		m.roughness = 0.8
		var cap := CapsuleMesh.new()
		cap.radius = 0.28
		cap.height = 1.5 * height
		_body = MeshInstance3D.new()
		_body.mesh = cap
		_body.material_override = m
		_body.position = Vector3(0.0, 0.75 * height, 0.0)
		add_child(_body)
		var head := MeshInstance3D.new()
		var sp := SphereMesh.new()
		sp.radius = 0.16
		sp.height = 0.32
		head.mesh = sp
		head.material_override = m
		head.position = Vector3(0.0, 1.62 * height, 0.0)
		add_child(head)
		var nose := MeshInstance3D.new()
		var bx := BoxMesh.new()
		bx.size = Vector3(0.14, 0.14, 0.3)
		nose.mesh = bx
		nose.material_override = m
		nose.position = Vector3(0.0, 1.45 * height, 0.2)
		add_child(nose)
		trail = SwordTrail.new()
		add_child(trail)

	func _f() -> Vector3:
		return Vector3(sin(yaw), 0.0, cos(yaw))

	func _l(v: Vector3) -> Vector3:
		return global_position + Basis(Vector3.UP, yaw) * v

	## Moves the sword in a flat sweep, again and again (0.6 s swing, 0.4 s rest), so that a trail entry has something to draw.
	func tick(dt: float) -> void:
		_t += dt
		var ph := fposmod(_t, 1.0)
		var h: float = float(data.get("height", 1.0))
		var ang := lerpf(1.4, -1.4, clampf(ph / 0.6, 0.0, 1.0))
		_base = _l(Vector3(-0.35, 1.05 * h, 0.3))
		var d := Basis(Vector3.UP, yaw + ang) * Vector3(0.0, 0.1, 1.0)
		_tip = _base + d.normalized() * 1.7
		if trail != null and trail.is_inside_tree():
			trail.push(_base, _tip, dt, false)

	func fx_anchor(aname: String) -> Vector3:
		var h: float = float(data.get("height", 1.0))
		match aname:
			"feet":
				return Vector3(global_position.x, 0.0, global_position.z)
			"chest":
				return global_position + Vector3(0.0, 1.25 * h, 0.0)
			"head":
				return global_position + Vector3(0.0, 1.7 * h, 0.0)
			"hand_r":
				return _l(Vector3(-0.35, 1.05 * h, 0.35))
			"hand_l":
				return _l(Vector3(0.35, 1.05 * h, 0.35))
			"tip":
				return _tip
			"base":
				return _base
			"target":
				return global_position + _f() * 4.0
		return global_position

	func fx_trails() -> Array:
		return [trail]

	func alive() -> bool:
		return true

func _initialize() -> void:
	for s in OS.get_cmdline_user_args():
		var p := s.trim_prefix("--").split("=")
		a[p[0]] = p[1] if p.size() > 1 else "1"
	_headless = DisplayServer.get_name() == "headless"
	DirAccess.make_dir_recursive_absolute(String(a["shots"]))
	_run()

func _process(delta: float) -> bool:
	_clock += delta
	_frames += 1
	if _sampling and not _headless:
		var rid := root.get_viewport_rid()
		_gs.append(RenderingServer.viewport_get_measured_render_time_gpu(rid))
		_cs.append(RenderingServer.viewport_get_measured_render_time_cpu(rid))
		_ds.append(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME))
		_fs.append(delta * 1000.0)
	if fx != null:
		fx.tick(delta)
	for c in cells:
		if c.visible:
			c.tick(delta)
	return false

func _wait_until(t: float) -> void:
	while _clock < t:
		await process_frame

func _frames_wait(n: int) -> void:
	for i in n:
		await process_frame

# ------------------------------------------------------------------ scene

func _hero_json(id: String) -> Dictionary:
	var f := FileAccess.open("res://data/heroes/%s.json" % id, FileAccess.READ)
	if f == null:
		return {}
	var d: Variant = JSON.parse_string(f.get_as_text())
	return d if d is Dictionary else {}

func _build_scene() -> void:
	var rs := String(a["res"]).split("x")
	var wsize := Vector2i(int(rs[0]), int(rs[1]))
	root.size = wsize
	if not _headless:
		DisplayServer.window_set_size(wsize)
	cam = Camera3D.new()
	cam.fov = 34.0
	cam.near = 0.1
	cam.far = 800.0
	root.add_child(cam)
	cam.make_current()
	for id in PAL_HEROES:
		var d := _hero_json(id)
		var pal: Dictionary = d.get("palette", {})
		pals.append(pal if not pal.is_empty() else {"main": "#808080", "fx": "#ffd080", "fx2": "#ffffff", "trim": "#c8923a"})
	if String(a["world"]) != "":
		return      # the real World brings the ground, the sky, the sun and the environment
	var env := Environment.new()
	var sky := Sky.new()
	var sm := ProceduralSkyMaterial.new()
	sm.sky_top_color = Color(0.25, 0.32, 0.5)
	sm.sky_horizon_color = Color(0.75, 0.58, 0.48)
	sm.ground_horizon_color = Color(0.45, 0.38, 0.34)
	sm.ground_bottom_color = Color(0.16, 0.14, 0.13)
	sm.sun_angle_max = 25.0
	sky.sky_material = sm
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_energy = 0.9
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.tonemap_exposure = 0.9
	env.tonemap_white = 6.0
	env.glow_enabled = true
	env.glow_intensity = 0.7
	env.glow_strength = 1.0
	env.glow_bloom = 0.0
	env.glow_hdr_threshold = 1.1
	env.glow_hdr_scale = 2.0
	var we := WorldEnvironment.new()
	we.environment = env
	root.add_child(we)
	var sun := DirectionalLight3D.new()
	sun.light_color = Color(1.0, 0.76, 0.55)
	sun.light_energy = 2.4
	sun.shadow_enabled = true
	sun.rotation_degrees = Vector3(-24.0, 150.0, 0.0)
	root.add_child(sun)
	# A flat, dusty ground with a faint 2 m check, so that sizes can be read.
	var img := Image.create(2, 2, false, Image.FORMAT_RGB8)
	img.set_pixel(0, 0, Color(0.30, 0.27, 0.22))
	img.set_pixel(1, 1, Color(0.30, 0.27, 0.22))
	img.set_pixel(1, 0, Color(0.26, 0.23, 0.19))
	img.set_pixel(0, 1, Color(0.26, 0.23, 0.19))
	var tex := ImageTexture.create_from_image(img)
	var gm := StandardMaterial3D.new()
	gm.albedo_texture = tex
	gm.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	gm.uv1_scale = Vector3(100.0, 100.0, 1.0)
	gm.roughness = 1.0
	var pm := PlaneMesh.new()
	pm.size = Vector2(400.0, 400.0)
	ground = MeshInstance3D.new()
	ground.mesh = pm
	ground.material_override = gm
	root.add_child(ground)

## The real World of a campaign, built like Battle does (begin_build, build_step, add_child).
func _build_world(cid: String) -> void:
	var f := FileAccess.open("res://data/campaigns/%s.json" % cid, FileAccess.READ)
	if f == null:
		print("FXV no campaign ", cid)
		return
	var camp: Dictionary = JSON.parse_string(f.get_as_text())
	var w := World.new()
	w.begin_build(camp.get("map", {}), cid)
	var n := 0
	while w.build_step() < 1.0:
		n += 1
		await process_frame
	root.add_child(w)
	world = w
	w.set_focus(Vector3.ZERO)
	print("FXV world ", cid, " built in ", n, " steps; ground y at (0,0) ", snappedf(w.height_at(0.0, 0.0), 0.01), "  (10,10) ", snappedf(w.height_at(10.0, 10.0), 0.01), "  (-20,-10) ", snappedf(w.height_at(-20.0, -10.0), 0.01))
	await _frames_wait(60)

func _place_cells(n: int, cols: int, rows: int, spacing: float) -> void:
	while cells.size() < n:
		var d := Dummy.new()
		root.add_child(d)
		d.setup(pals[cells.size() % pals.size()], 1.0)
		cells.append(d)
		var l := Label3D.new()
		l.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		l.no_depth_test = true
		l.pixel_size = 0.012
		l.font_size = 32
		l.outline_size = 14
		root.add_child(l)
		labels.append(l)
	for i in cells.size():
		var on := i < n
		cells[i].visible = on
		labels[i].visible = on
		if not on:
			continue
		var c := i % cols
		var r := floori(float(i) / float(cols))
		var p := Vector3((float(c) - float(cols - 1) * 0.5) * spacing, 0.0, (float(r) - float(rows - 1) * 0.5) * spacing)
		cells[i].position = p
		cells[i].yaw = deg_to_rad(float(a["yaw"]))
		cells[i].rotation.y = cells[i].yaw
		labels[i].position = p + Vector3(0.0, 0.25, 2.2)
	var w := float(cols) * spacing
	var dp := float(rows) * spacing
	var dist := float(a["dist"])
	if dist <= 0.0:
		dist = w * 0.55 + dp * 0.4 + 6.0
	cam.position = Vector3(0.0, dist * 0.55, dist * 0.85)
	cam.look_at(Vector3(0.0, 1.5, -dp * 0.08), Vector3.UP)
	if String(a["cam"]) == "hero":
		cells[0].position = Vector3.ZERO
		cells[0].yaw = 0.0
		cells[0].rotation.y = 0.0
		labels[0].position = Vector3(0.0, 0.3, -1.6)
		_hero_cam()

func _shot(n: String) -> void:
	if _headless:
		return
	await RenderingServer.frame_post_draw
	var im := root.get_texture().get_image()
	im.save_jpg("%s/%s.jpg" % [a["shots"], n], 0.9)
	_shots_n += 1

func _meas() -> void:
	if _headless:
		return
	var rid := root.get_viewport_rid()
	var g := RenderingServer.viewport_get_measured_render_time_gpu(rid)
	var c := RenderingServer.viewport_get_measured_render_time_cpu(rid)
	_gpu_worst = maxf(_gpu_worst, g)
	print("FXV frame gpu ", snappedf(g, 0.01), " cpu ", snappedf(c, 0.01), " t=", snappedf(_clock, 0.01))
	_cpu_worst = maxf(_cpu_worst, c)

# ------------------------------------------------------------------ names

func _words(s: String) -> Array:
	var out: Array = []
	for w in s.split(","):
		if w.strip_edges() != "":
			out.append(w.strip_edges())
	return out

func _match(s: String, words: Array) -> bool:
	for w in words:
		if s.contains(String(w)):
			return true
	return false

func _grid_names() -> Array:
	var only := _words(String(a["only"]))
	var skip := _words(String(a["skip"]))
	var out: Array = []
	for n in fx.type_names():
		var s := String(n)
		if out.has(s):
			continue
		if (only.is_empty() and _match(s, NO_GRID)) or (not only.is_empty() and not _match(s, only)) or _match(s, skip):
			continue
		out.append(s)
	return out

# ------------------------------------------------------------------ modes

func _run() -> void:
	await process_frame
	_build_scene()
	if not _headless:
		RenderingServer.viewport_set_measure_render_time(root.get_viewport_rid(), true)
	if String(a["world"]) != "":
		await _build_world(String(a["world"]))
	fx = Fx.new()
	root.add_child(fx)
	cam.global_position = Vector3(0.0, 8.0, 16.0)
	cam.look_at(Vector3(0.0, 1.0, 0.0), Vector3.UP)
	var t0 := Time.get_ticks_msec()
	var f0 := _frames
	while not fx.warm_ready():
		await process_frame
		if _frames - f0 > 4000:
			break
	print("FXV warm-up: ", _frames - f0, " frames, ", Time.get_ticks_msec() - t0, " ms, types ", fx.type_names().size())
	await _frames_wait(10)
	match String(a["mode"]):
		"gpu":
			await _mode_gpu()
		"typecost":
			await _mode_typecost()
		"moves":
			await _mode_moves()
		"load":
			await _mode_load()
		"json":
			await _mode_json()
		_:
			await _mode_grid()
	print("FXV done: pictures ", _shots_n, "  worst GPU ", snappedf(_gpu_worst, 0.01), " ms  worst CPU ", snappedf(_cpu_worst, 0.01), " ms")
	quit(0)

func _group(names: Array, tag: String, entries: Array, times: Array) -> void:
	var cols := int(a["cols"])
	var rows := int(a["rows"])
	_place_cells(names.size(), cols, rows, float(a["spacing"]))
	for i in names.size():
		labels[i].text = String(names[i])
	var start := _clock
	for i in entries.size():
		var list: Array = entries[i]
		for e in list:
			var ent: Dictionary = e
			var at := float(ent.get("__t", 0.0))
			var ent2 := ent.duplicate()
			ent2.erase("__t")
			var who := cells[i]
			var runner := func() -> void: _play_one(ent2, who, i)
			if at <= 0.0:
				runner.call()
			else:
				fx.after(at, runner)
	for tt in times:
		await _wait_until(start + float(tt))
		_meas()
		await _shot("%s_t%02d" % [tag, int(round(float(tt) * 10.0))])
	fx.stop_all()
	await _frames_wait(3)

## Entries with a type that starts with "__" are test commands: __move (by: [x,y,z], moves the fighter), __base (a base marker:
## radius, team, progress), __base_team (change the team of that marker), __weather / __screen (kind).
func _play_one(ent: Dictionary, who: Dummy, idx: int) -> void:
	var t := String(ent.get("type", ""))
	if not t.begins_with("__"):
		fx.play(ent, who)
		return
	match t:
		"__move":
			var b: Array = ent.get("by", [0, 0, 0])
			who.position += Vector3(float(b[0]), float(b[1]), float(b[2]))
		"__base":
			fx.base_mark("view%d" % idx, Vector3(who.position.x, 0.0, who.position.z), float(ent.get("radius", 9.0)), int(ent.get("team", 0)), float(ent.get("progress", 0.0)))
		"__weather":
			fx.weather(String(ent.get("kind", "rain")), float(ent.get("intensity", 1.0)))
		"__screen":
			fx.screen(String(ent.get("kind", "pulse")), ent)

## --mode=json --json=/path/file.json : [{"name": "text", "entries": [entry, ...]}, ...]. Each item is one cell. Entry key "t" = seconds after the start.
func _mode_json() -> void:
	var fa := FileAccess.open(String(a["json"]), FileAccess.READ)
	var data: Variant = JSON.parse_string(fa.get_as_text()) if fa != null else null
	if not (data is Array):
		print("FXV json: cannot read ", a["json"])
		return
	var times: Array = []
	for s in String(a["times"]).split(","):
		times.append(float(s))
	var per := int(a["cols"]) * int(a["rows"])
	var items: Array = data
	var g := 0
	var i := 0
	while i < items.size():
		var chunk: Array = items.slice(i, mini(i + per, items.size()))
		var names: Array = []
		var entries: Array = []
		for it in chunk:
			var d: Dictionary = it
			names.append(String(d.get("name", "")))
			var list: Array = []
			for e in d.get("entries", []):
				var ent: Dictionary = (e as Dictionary).duplicate()
				ent["__t"] = float(ent.get("t", 0.0))
				ent.erase("t")
				list.append(ent)
			entries.append(list)
		await _group(names, "json%02d" % g, entries, times)
		g += 1
		i += per

# ------------------------------------------------------------------ GPU cost

func _mean(v: Array[float]) -> float:
	if v.is_empty():
		return 0.0
	var t := 0.0
	for x in v:
		t += x
	return t / float(v.size())

## Statistics of the frames drawn in the next `secs` seconds: mean, 95th percentile, best 5 frame average (peak), draw calls, frame time.
func _measure(secs: float) -> Dictionary:
	_gs.clear()
	_cs.clear()
	_ds.clear()
	_fs.clear()
	_sampling = true
	await _wait_until(_clock + secs)
	_sampling = false
	var sorted: Array[float] = _gs.duplicate()
	sorted.sort()
	var p95 := 0.0 if sorted.is_empty() else sorted[mini(int(float(sorted.size()) * 0.95), sorted.size() - 1)]
	var peak := 0.0
	for i in range(0, _gs.size() - 4):
		var t := 0.0
		for k in 5:
			t += _gs[i + k]
		peak = maxf(peak, t / 5.0)
	var fmax := 0.0
	for x in _fs:
		fmax = maxf(fmax, x)
	return {"mean": _mean(_gs), "p95": p95, "peak": peak, "cpu": _mean(_cs), "calls": _mean(_ds), "frame": _mean(_fs), "n": _gs.size(), "fmax": fmax}

func _fmt(d: Dictionary) -> String:
	return "gpu mean %.2f  p95 %.2f  peak5 %.2f ms | cpu %.2f ms | draw calls %.0f | frame %.2f ms | %d frames" % [d["mean"], d["p95"], d["peak"], d["cpu"], d["calls"], d["frame"], d["n"]]

func _hero_cam() -> void:
	var p := cells[0].position
	cam.position = p + Vector3(0.0, 3.6, -7.5)
	cam.look_at(p + Vector3(0.0, 1.3, 5.0), Vector3.UP)

var _heroes: Array[Dictionary] = []

func _load_heroes(ids: Array) -> void:
	for id in ids:
		var h := _hero_json(String(id))
		if not h.is_empty():
			_heroes.append(h)

## One move of a hero on a dummy: its fx entries and its hit effects, at their times (like Battle does).
func _play_move(d: Dummy, hero: Dictionary) -> float:
	var mv: Dictionary = hero["moves"]
	var ids: Array = []
	for k in mv.keys():
		var ks := String(k)
		if ks.begins_with("L") or ks.begins_with("H") or ks == "JL" or ks == "JH":
			ids.append(ks)
	var mid: String = ids[randi() % ids.size()]
	var m: Dictionary = mv[mid]
	d.data = {"palette": hero.get("palette", {}), "height": float(hero.get("height", 1.0))}
	for fe in m.get("fx", []):
		var ent: Dictionary = (fe as Dictionary).duplicate()
		var t := float(ent.get("t", 0.0))
		ent.erase("t")
		fx.after(maxf(t, 0.001), func() -> void: fx.play(ent, d))
	var el := String(hero.get("element", "none"))
	var heavy := mid.begins_with("H")
	for h in m.get("hits", []):
		var t := float((h as Dictionary).get("t", 0.0))
		fx.after(maxf(t, 0.001), func() -> void:
			var fwd := Vector3(sin(d.yaw), 0.0, cos(d.yaw))
			fx.hit_fx(d.global_position + fwd * 2.0 + Vector3(0.0, 1.0, 0.0), fwd, heavy, el, 0.0))
	return float(m.get("dur", 0.6))

func _fight_loop(d: Dummy, hero: Dictionary, until: float) -> void:
	while _clock < until:
		var dur := _play_move(d, hero)
		await _wait_until(_clock + dur + 0.05)

func _mode_gpu() -> void:
	_place_cells(4, 4, 1, 3.0)
	for i in 4:
		cells[i].position = Vector3(float(i - 1) * 3.0 - 1.5, 0.0, float(i % 2) * 2.5)
		cells[i].yaw = 0.0
		cells[i].rotation.y = 0.0
		labels[i].visible = false
	_hero_cam()
	_load_heroes(["zhao_yun", "guan_yu", "cao_cao", "zhou_yu", "zhang_fei", "xiao_qiao", "lu_bu", "zhuge_liang"])
	await _frames_wait(30)
	print("FXV gpu config: res ", a["res"], " world '", a["world"], "' scaling ", root.scaling_3d_scale, " mode ", root.scaling_3d_mode)
	var idle := await _measure(2.0)
	print("FXV gpu idle:    ", _fmt(idle))
	# A normal fight: 4 fighters attack all the time with the real moves of 8 heroes (more than a real battle shows at once).
	var secs := float(a["secs"])
	for i in 4:
		_fight_loop(cells[i], _heroes[i * 2 % _heroes.size()], _clock + secs + 0.5)
	await _wait_until(_clock + 1.0)
	var fight := await _measure(secs)
	print("FXV gpu fight:   ", _fmt(fight), "   => fx cost mean ", snappedf(float(fight["mean"]) - float(idle["mean"]), 0.01), " ms, p95 ", snappedf(float(fight["p95"]) - float(idle["p95"]), 0.01), " ms")
	await _wait_until(_clock + 1.5)
	fx.stop_all()
	await _frames_wait(20)
	# Every finisher alone, behind the hero (a finisher plays on the first fighter).
	var fins: Array = []
	for n in fx.type_names():
		var sn := String(n)
		if sn.begins_with("finish_") and not fins.has(sn):
			fins.append(sn)
	var only := _words(String(a["only"]))
	var rows: Array = []
	for fnm in fins:
		if not only.is_empty() and not _match(String(fnm), only):
			continue
		cells[0].data = {"palette": pals[0], "height": 1.0}
		var base := await _measure(0.8)
		fx.play({"type": String(fnm)}, cells[0])
		var r := await _measure(2.6)
		fx.stop_all()
		await _wait_until(_clock + 0.5)
		rows.append([String(fnm), float(r["mean"]) - float(base["mean"]), float(r["peak"]) - float(base["mean"]), float(r["calls"]) - float(base["calls"]), float(r["cpu"])])
		print("FXV gpu finisher %-24s base %.2f | mean +%.2f  peak5 +%.2f ms | draw calls +%.0f | cpu %.2f" % [fnm, float(base["mean"]), rows[-1][1], rows[-1][2], rows[-1][3], rows[-1][4]])
		if _shots_n < 40 and not _headless:
			pass
	rows.sort_custom(func(x: Array, y: Array) -> bool: return float(x[2]) > float(y[2]))
	print("FXV gpu finishers by peak (ms over idle):")
	for r in rows:
		print("FXV   %-24s peak +%.2f  mean +%.2f" % [r[0], r[2], r[1]])

func _play_item(nm: String, jitems: Array, idx: int) -> void:
	if jitems.is_empty():
		fx.play({"type": nm}, cells[0])
		return
	for e in (jitems[idx] as Dictionary).get("entries", []):
		fx.play(e as Dictionary, cells[0])

## Cost of effect types alone (the first fighter, battle camera). Every type is played twice (the first play absorbs first-use costs, the second
## is measured), baseline windows are measured between them. --names=a,b,c or --only=word,word or --from/--to on the sorted list.
func _mode_typecost() -> void:
	_place_cells(1, 1, 1, 8.0)
	cells[0].position = Vector3.ZERO
	cells[0].yaw = 0.0
	cells[0].rotation.y = 0.0
	labels[0].visible = false
	_hero_cam()
	await _frames_wait(30)
	var names: Array = []
	var only := _words(String(a["only"]))
	var wanted := _words(String(a.get("names", "")))
	var all: Array = fx.type_names()
	for n in all:
		var sn := String(n)
		if names.has(sn):
			continue
		if not wanted.is_empty() and not wanted.has(sn):
			continue
		if wanted.is_empty() and not only.is_empty() and not _match(sn, only):
			continue
		names.append(sn)
	if wanted.is_empty() and only.is_empty():
		names = names.slice(int(a.get("from", "0")), mini(int(a.get("to", "9999")), names.size()))
	var jitems: Array = []
	if String(a["json"]) != "":
		var jf := FileAccess.open(String(a["json"]), FileAccess.READ)
		var jd: Variant = JSON.parse_string(jf.get_as_text()) if jf != null else null
		if jd is Array:
			jitems = jd
			names.clear()
			for it in jitems:
				names.append(String((it as Dictionary).get("name", "?")))
	var win := float(a.get("win", "1.6"))
	var bases: Array[float] = []
	var rows: Array = []
	var hitches: Array = []
	var k := 0
	for nm in names:
		if k % 5 == 0:
			var b := await _measure(0.7)
			bases.append(float(b["mean"]))
		k += 1
		cells[0].data = {"palette": pals[k % pals.size()], "height": 1.0}
		_play_item(String(nm), jitems, k - 1)
		var r1 := await _measure(win)
		hitches.append([String(nm), float(r1["fmax"])])
		fx.stop_all()
		await _wait_until(_clock + 0.4)
		if a.has("first"):
			continue
		_play_item(String(nm), jitems, k - 1)
		var r := await _measure(win)
		fx.stop_all()
		await _wait_until(_clock + 0.4)
		rows.append([String(nm), float(r["mean"]), float(r["peak"]), float(r["calls"]), float(r["frame"])])
	hitches.sort_custom(func(x: Array, y: Array) -> bool: return float(x[1]) > float(y[1]))
	print("FXV first play, worst frame time (ms); a hitch is above 25:")
	for h in hitches:
		if float(h[1]) > 22.0:
			print("FXV   hitch %-26s %.1f ms" % [h[0], h[1]])
	var bs := bases.duplicate()
	bs.sort()
	var bmed: float = bs[bs.size() / 2] if not bs.is_empty() else 0.0
	print("FXV typecost baseline gpu median %.2f (min %.2f max %.2f over %d windows)" % [bmed, bs[0] if not bs.is_empty() else 0.0, bs[-1] if not bs.is_empty() else 0.0, bs.size()])
	rows.sort_custom(func(x: Array, y: Array) -> bool: return float(x[1]) > float(y[1]))
	for r in rows:
		print("FXV   %-26s mean +%.2f  peak5 +%.2f ms  frame %.1f ms" % [r[0], float(r[1]) - bmed, float(r[2]) - bmed, r[4]])

func _mode_grid() -> void:
	var names := _grid_names()
	var per := int(a["cols"]) * int(a["rows"])
	var limit := int(a["limit"])
	var times: Array = []
	for s in String(a["times"]).split(","):
		times.append(float(s))
	var g := 0
	var i := 0
	var played := 0
	while i < names.size() and played < limit:
		var chunk: Array = names.slice(i, mini(i + per, names.size()))
		var entries: Array = []
		for n in chunk:
			entries.append([{"type": String(n)}])
		var before := _frames
		await _group(chunk, "%02d_%s" % [g, String(chunk[0])], entries, times)
		print("FXV group ", g, ": ", chunk, "  frames ", _frames - before)
		played += chunk.size()
		i += per
		g += 1

func _mode_moves() -> void:
	var times: Array = []
	for s in String(a["times"]).split(","):
		times.append(float(s))
	var per := int(a["cols"]) * int(a["rows"])
	var types := fx.type_names()
	for hid in _words(String(a["heroes"])):
		var h := _hero_json(String(hid))
		var mv: Dictionary = h.get("moves", {})
		var pal: Dictionary = h.get("palette", {})
		var ids: Array = mv.keys()
		var k := 0
		var g := 0
		while k < ids.size():
			var chunk: Array = ids.slice(k, mini(k + per, ids.size()))
			var names: Array = []
			var entries: Array = []
			for mid in chunk:
				var m: Dictionary = mv[mid]
				names.append("%s %s" % [mid, String(m.get("name", ""))])
				var list: Array = []
				for fe in m.get("fx", []):
					var fd: Dictionary = fe
					var tname := String(fd.get("type", ""))
					if not types.has(tname) and not ["trail", "sweep", "slam", "musou_burst"].has(tname):
						_unknown += 1
						print("FXV UNKNOWN type '", tname, "' in ", hid, " ", mid)
						continue
					var ent: Dictionary = fd.duplicate()
					ent["__t"] = float(fd.get("t", 0.0))
					ent.erase("t")
					list.append(ent)
				entries.append(list)
			_place_cells(names.size(), int(a["cols"]), int(a["rows"]), float(a["spacing"]))
			for i in names.size():
				cells[i].data = {"palette": pal, "height": float(h.get("height", 1.0))}
			await _group(names, "%s_%d" % [hid, g], entries, times)
			print("FXV moves ", hid, " ", chunk)
			k += per
			g += 1
	print("FXV unknown types: ", _unknown)

func _mode_load() -> void:
	var fins: Array = []
	for n in fx.type_names():
		if String(n).begins_with("finish_"):
			fins.append(String(n))
	_place_cells(9, 3, 3, 9.0)
	var plan: Array = []
	var names: Array = []
	for i in 9:
		var list: Array = []
		if i % 3 == 2:
			list.append({"type": "hit_fire"})
			list.append({"type": "pillar_fire"})
			list.append({"type": "status_burn"})
			names.append("hit+pillar+burn")
		else:
			var fn: String = fins[(floori(float(i) / 3.0) * 2 + i % 3) % fins.size()]
			list.append({"type": fn})
			names.append(fn)
		plan.append(list)
	await _group(names, "load", plan, [0.25, 0.6, 1.0, 1.6])
	print("FXV load frames: ", _frames)

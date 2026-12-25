extends SceneTree
## FighterBody check (factory). Run: tools/godot.sh next/game --headless --script res://tools/body_test.gd --quit-after 3000 -- [hero ids]
## Ticks bodies through every mode and prints the cost per tick. With --shots <folder> (window run) it saves pictures.

const MODES := ["free", "run", "move", "guard", "react", "dodge", "air", "launch", "down", "getup", "stun", "dead", "win", "intro"]
const FRAMES_PER_MODE := 45

var _bodies: Array = []
var _states: Array = []
var _frame := 0
var _cost := {}
var _count := {}
var _shots := ""
var _cam: Camera3D
var _ids: Array = []

func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	_ids = []
	var i := 0
	while i < args.size():
		if args[i] == "--shots":
			_shots = args[i + 1]
			i += 2
			continue
		_ids.append(args[i])
		i += 1
	if _ids.is_empty():
		_ids = ["zhao_yun", "zhang_fei", "huang_zhong", "liu_bei"]
	var world := Node3D.new()
	root.add_child(world)
	_cam = Camera3D.new()
	world.add_child(_cam)
	_cam.position = Vector3(0, 1.5, 6.5 + 1.0 * _ids.size())
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-40, 30, 0)
	world.add_child(sun)
	var env := WorldEnvironment.new()
	var e := Environment.new()
	e.background_mode = Environment.BG_COLOR
	e.background_color = Color(0.35, 0.4, 0.5)
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	e.ambient_light_color = Color(0.6, 0.6, 0.65)
	env.environment = e
	world.add_child(env)
	var ground := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(60, 60)
	ground.mesh = pm
	world.add_child(ground)
	var t0 := Time.get_ticks_usec()
	for k in _ids.size():
		var hid: String = _ids[k]
		var hd := GameData.hero(hid)
		var wd := GameData.weapon(String(hd.get("weapon", hid)))
		var holder := Node3D.new()
		holder.position = Vector3((k - (_ids.size() - 1) * 0.5) * 2.2, 0, 0)
		world.add_child(holder)
		var b := FighterBody.new()
		b.setup(hd, wd, 3)
		holder.add_child(b)
		_bodies.append(b)
		_states.append(_new_state())
	print("BODY_TEST built %d bodies in %d ms" % [_ids.size(), (Time.get_ticks_usec() - t0) / 1000])
	_cam.look_at(Vector3(0, 1.1, 0))

func _new_state() -> Dictionary:
	return {"mode": "free", "t": 0.0, "dur": 0.0, "speed": 0.0, "run_speed": 6.6, "phase": 0.0, "vy": 0.0, "grounded": true, "move_id": "", "move_t": 0.0,
		"react": Vector2(0, 1), "react_side": 1.0, "block_t": 0.0, "dodge_dir": Vector3(0, 0, 1), "trail": {"on": false, "style": "blade", "color": "", "entry": {}},
		"flash": 0.0, "statuses": {}, "armor_glow": 0.0, "tele": 0.0, "fade": 1.0, "win": false}

func _process(delta: float) -> bool:
	var mode_i := (_frame / FRAMES_PER_MODE) % MODES.size()
	var local := float(_frame % FRAMES_PER_MODE) / 60.0
	var m: String = MODES[mode_i]
	for k in _bodies.size():
		var s: Dictionary = _states[k]
		var hd: Dictionary = (_bodies[k] as FighterBody).hero
		_fill(s, m, local, hd, k)
		var t0 := Time.get_ticks_usec()
		(_bodies[k] as FighterBody).tick(1.0 / 60.0, s)
		var us := Time.get_ticks_usec() - t0
		_cost[m] = float(_cost.get(m, 0.0)) + us
		_count[m] = int(_count.get(m, 0)) + 1
	if _shots != "" and _frame % FRAMES_PER_MODE == FRAMES_PER_MODE - 2:
		var img := root.get_viewport().get_texture().get_image()
		DirAccess.make_dir_recursive_absolute(_shots)
		img.save_png("%s/%02d_%s.png" % [_shots, mode_i, m])
	_frame += 1
	if _frame >= FRAMES_PER_MODE * MODES.size():
		for k in MODES:
			print("BODY_TEST mode %-6s avg tick %.0f us (%d ticks)" % [k, float(_cost.get(k, 0.0)) / maxf(float(_count.get(k, 1)), 1.0), int(_count.get(k, 0))])
		print("BODY_TEST done")
		return true
	return false

func _fill(s: Dictionary, m: String, t: float, hd: Dictionary, k: int) -> void:
	s["mode"] = m
	s["t"] = t
	s["dur"] = 0.0
	s["speed"] = 0.0
	s["flash"] = 0.0
	s["trail"]["on"] = false
	match m:
		"run":
			s["mode"] = "free"
			s["speed"] = 6.6
			s["phase"] = fmod(float(s["phase"]) + 0.2, TAU)
		"free":
			s["phase"] = fmod(float(s["phase"]) + 0.04, TAU)
		"move":
			var ids: Array = hd.get("moves", {}).keys()
			var pick := ["L1", "H1", "L3", "MU", "JH"]
			var mid: String = pick[(_frame / FRAMES_PER_MODE + k) % pick.size()]
			if not ids.has(mid):
				mid = ids[0]
			s["move_id"] = mid
			s["move_t"] = t * 1.4
			s["trail"]["on"] = true
		"guard":
			s["block_t"] = maxf(0.0, 1.0 - t * 4.0)
		"react":
			s["react"] = Vector2(0.3, 0.9)
			s["dur"] = 0.4
			s["flash"] = 0.5
		"dodge":
			s["dur"] = 0.42
		"air":
			s["vy"] = 4.0 - t * 12.0
			s["grounded"] = false
		"launch":
			s["grounded"] = false
		"getup":
			s["dur"] = 0.75
		"dead":
			s["fade"] = clampf(1.0 - t * 0.5, 0.0, 1.0)
	if m != "air" and m != "launch":
		s["grounded"] = true

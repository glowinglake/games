extends SceneTree
## Army meshes in the real engine (owner: soldiers). Run only through tools/godot.sh (01:00-07:30), window mode (it takes screenshots):
##   tools/godot.sh next/game --quit-after 900 --script res://tests/armies_row.gd -- row [out dir]      shots of the 5 looks x 4 kinds (near, mid, far)
##   tools/godot.sh next/game --quit-after 900 --script res://tests/armies_row.gd -- cost [count] [out dir]   draw cost of N soldiers (default 700)
## Uses the real CrowdView (loader, LODs, crowd shaders, wind, bone texture) with a CrowdSim whose arrays are filled by hand.

const LOOK_NAMES := ["shu", "wei", "wu", "other", "yellow"]     # CrowdView.LOOKS order
const KIND_NAMES := ["spear", "sword", "archer", "captain"]
var out_dir := "/tmp/soldiers/shots"
var mode := "row"
var sim := CrowdSim.new()
var view := CrowdView.new()
var cam := Camera3D.new()
var sun := DirectionalLight3D.new()
var frame := 0
var t := 0.0
var info: Array = []           # per soldier: [look, kind, row]
var shots: Array = []          # {"name", "look" (-1 all), "rows" (0 idle, 1 action, 2 both), "cam", "target", "fov"}
var shot_i := 0
var shot_frame := 0
var count := 700
var cost_samples: Array = []
var sync_us := 0.0
var sync_n := 0
var phase_name := ""
var cost_phase := 0
var cost_log: Array = []

func _initialize() -> void:
	var a := OS.get_cmdline_user_args()
	mode = a[0] if a.size() > 0 else "row"
	if mode == "cost":
		count = int(a[1]) if a.size() > 1 else 700
		if a.size() > 2:
			out_dir = a[2]
	elif a.size() > 1:
		out_dir = a[1]
	DirAccess.make_dir_recursive_absolute(out_dir)
	_environment()
	RenderingServer.viewport_set_measure_render_time(root.get_viewport_rid(), true)
	root.add_child(cam)
	cam.current = true
	if mode == "row":
		_build_row()
	else:
		_build_cost()
	root.add_child(view)
	view.setup(sim)
	print("armies_row: mode ", mode, ", soldiers ", sim.n, ", groups ", sim.groups.size())

func _environment() -> void:
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0.55, 0.62, 0.72)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.62, 0.66, 0.74)
	env.ambient_light_energy = 0.7
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	var we := WorldEnvironment.new()
	we.environment = env
	root.add_child(we)
	sun.rotation_degrees = Vector3(-48, 35, 0)
	sun.light_energy = 2.4
	sun.light_color = Color(1.0, 0.93, 0.82)
	sun.shadow_enabled = true
	root.add_child(sun)
	var ground := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(300, 300)
	ground.mesh = pm
	var gm := StandardMaterial3D.new()
	gm.albedo_color = Color(0.30, 0.32, 0.20)
	gm.roughness = 1.0
	ground.material_override = gm
	root.add_child(ground)

func _alloc(n: int) -> void:
	sim.n = n
	sim.active.resize(n)
	sim.team.resize(n)
	sim.kind.resize(n)
	sim.look.resize(n)
	sim.state.resize(n)
	sim.act.resize(n)
	sim.px.resize(n)
	sim.pz.resize(n)
	sim.vx.resize(n)
	sim.vz.resize(n)
	sim.y.resize(n)
	sim.vy.resize(n)
	sim.yaw.resize(n)
	sim.flash.resize(n)
	sim.seed_v.resize(n)
	sim.timer.resize(n)
	sim.dur.resize(n)

# ----------------------------------------------------------------------------------------------------- row mode
func _build_row() -> void:
	var gl: Array[Dictionary] = []
	var n := 0
	for row in 2:
		for look in 5:
			for kind in 4:
				gl.append({"team": row, "look": look, "kind": kind, "slots": PackedInt32Array([n])})
				info.append([look, kind, row])
				n += 1
	_alloc(n)
	sim.groups.assign(gl)
	var rng := RandomNumberGenerator.new()
	rng.seed = 5
	for i in n:
		sim.team[i] = info[i][2]
		sim.kind[i] = info[i][1]
		sim.look[i] = info[i][0]
		sim.seed_v[i] = rng.randf()
		sim.active[i] = 1
	for look in 5:
		shots.append({"name": "look_%s" % LOOK_NAMES[look], "look": look, "rows": 2, "cam": Vector3(0, 1.55, 6.3), "target": Vector3(0, 1.05, -1.0), "fov": 42.0})
	for look in 5:
		shots.append({"name": "back_%s" % LOOK_NAMES[look], "look": look, "rows": 2, "cam": Vector3(0, 1.8, -6.3), "target": Vector3(0, 1.1, 0.0), "fov": 42.0, "flip": true, "focus": Vector3(0, 300, 500)})
	shots.append({"name": "mid_all", "look": -1, "rows": 0, "cam": Vector3(0, 2.6, 15.5), "target": Vector3(0, 1.0, -3.0), "fov": 40.0})
	shots.append({"name": "far_all", "look": -1, "rows": 0, "cam": Vector3(0, 3.2, 36.0), "target": Vector3(0, 1.0, -3.0), "fov": 20.0})
	shots.append({"name": "far_teams", "look": -1, "rows": 2, "cam": Vector3(0, 3.2, 36.0), "target": Vector3(0, 1.0, -3.0), "fov": 20.0})

func _arrange(shot: Dictionary) -> void:
	var look: int = shot["look"]
	var rows: int = shot["rows"]
	var flip: bool = shot.get("flip", false)
	for i in sim.n:
		var li: int = info[i][0]
		var kd: int = info[i][1]
		var row: int = info[i][2]
		var show: bool = (look < 0 or li == look) and (rows == 2 or rows == row)
		sim.active[i] = 1 if show else 0
		if not show:
			continue
		sim.vx[i] = 0.0
		sim.vz[i] = 0.0
		sim.y[i] = 0.0
		if look >= 0:
			sim.px[i] = (kd - 1.5) * 1.75 + (0.0 if row == 0 else 0.0)
			sim.pz[i] = 0.0 if row == 0 else -1.9
			if flip:
				sim.pz[i] = 0.0 if row == 0 else 1.9
			sim.yaw[i] = (0.45 if row == 0 else -0.35) + (0.3 if flip else 0.0)
		else:
			sim.px[i] = (li - 2) * 3.4 + (0.9 if row == 1 else 0.0)
			sim.pz[i] = -float(kd) * 2.6 - (1.3 if row == 1 else 0.0)
			sim.yaw[i] = 0.3
		if row == 0:
			sim.state[i] = CrowdSim.S.IDLE
			sim.timer[i] = 0.0
			sim.dur[i] = 0.0
		else:
			match kd:
				0, 3:
					sim.state[i] = CrowdSim.S.STRIKE
					sim.timer[i] = 0.1
					sim.dur[i] = 0.3
				1:
					sim.state[i] = CrowdSim.S.BLOCK
					sim.timer[i] = 0.9
					sim.dur[i] = 2.0
				_:
					sim.state[i] = CrowdSim.S.DRAW
					sim.timer[i] = 1.4
					sim.dur[i] = 3.0
	var s: Dictionary = shot
	cam.fov = float(s["fov"])
	cam.global_position = s["cam"]
	cam.look_at(s["target"], Vector3.UP)

# ----------------------------------------------------------------------------------------------------- cost mode
func _build_cost() -> void:
	var mix := [0.5, 0.27, 0.13, 0.10]
	var gl: Array[Dictionary] = []
	var n := 0
	var per := int(count * 0.5)
	var counts: Array = []
	for team in 2:
		for k in 4:
			var c := int(round(per * mix[k]))
			counts.append(c)
			var slots := PackedInt32Array()
			for j in c:
				slots.append(n)
				info.append([team, k, 0])
				n += 1
			gl.append({"team": team, "look": team, "kind": k, "slots": slots})
	_alloc(n)
	sim.groups.assign(gl)
	var rng := RandomNumberGenerator.new()
	rng.seed = 9
	for i in n:
		sim.team[i] = info[i][0]
		sim.kind[i] = info[i][1]
		sim.look[i] = info[i][0]
		sim.seed_v[i] = rng.randf()
		sim.active[i] = 1
		# two blocks that face each other, 60 m wide
		var team: int = info[i][0]
		sim.px[i] = rng.randf_range(-30.0, 30.0)
		sim.pz[i] = rng.randf_range(2.0, 22.0) * (1.0 if team == 0 else -1.0) - (0.0 if team == 0 else 0.0)
		sim.yaw[i] = 0.0 if team == 1 else PI
		var r := rng.randf()
		if r < 0.45:
			sim.state[i] = CrowdSim.S.MOVE
			var sp := 3.2 + rng.randf() * 0.6
			sim.vz[i] = sp if team == 1 else -sp
			sim.vx[i] = 0.0
			sim.yaw[i] = 0.0 if team == 0 else PI
			sim.yaw[i] = 0.0 if sim.vz[i] > 0.0 else PI
		elif r < 0.7:
			sim.state[i] = CrowdSim.S.ENGAGE
			sim.timer[i] = rng.randf()
		else:
			sim.state[i] = CrowdSim.S.STRIKE if info[i][1] != 2 else CrowdSim.S.DRAW
			sim.timer[i] = 0.1 + rng.randf() * 0.15 if info[i][1] != 2 else 1.4
			sim.dur[i] = 0.3 if info[i][1] != 2 else 3.0
	# phases: wide (the camera 28 m behind the first block), inside (camera in the middle, most soldiers near or mid)
	shots.append({"name": "cost_wide", "cam": Vector3(0, 7.0, 34.0), "target": Vector3(0, 1.0, 0.0), "fov": 55.0, "frames": 150})
	shots.append({"name": "cost_hero", "cam": Vector3(0, 3.2, 8.0), "target": Vector3(0, 1.2, -4.0), "fov": 60.0, "frames": 150})
	shots.append({"name": "cost_inside", "cam": Vector3(0, 2.2, 0.0), "target": Vector3(0, 1.2, -10.0), "fov": 75.0, "frames": 150})

# ----------------------------------------------------------------------------------------------------- loop
func _process(delta: float) -> bool:
	t += delta
	frame += 1
	RenderingServer.global_shader_parameter_set("wind_field", Vector4(4.0, 0.0, 1.5, t))
	var sh: Dictionary = shots[shot_i]
	if shot_frame == 0:
		if mode == "row":
			_arrange(sh)
		else:
			cam.fov = float(sh["fov"])
			cam.global_position = sh["cam"]
			cam.look_at(sh["target"], Vector3.UP)
			cost_samples.clear()
			sync_us = 0.0
			sync_n = 0
	if mode == "cost":
		for i in sim.n:
			sim.px[i] += sim.vx[i] * delta
			sim.pz[i] += sim.vz[i] * delta
			if sim.state[i] == CrowdSim.S.MOVE:
				if sim.pz[i] > 24.0:
					sim.pz[i] -= 46.0
				elif sim.pz[i] < -24.0:
					sim.pz[i] += 46.0
	var t0 := Time.get_ticks_usec()
	view.sync(sim, sh.get("focus", Vector3(0, 300, -500)), delta)
	var us := float(Time.get_ticks_usec() - t0)
	shot_frame += 1
	if mode == "row":
		if shot_frame == 18:
			var img := root.get_texture().get_image()
			img.save_png("%s/%s.png" % [out_dir, sh["name"]])
			print("armies_row: saved ", sh["name"], " ", img.get_width(), "x", img.get_height())
			shot_i += 1
			shot_frame = 0
			if shot_i >= shots.size():
				return true
	else:
		if shot_frame > 40:
			sync_us += us
			sync_n += 1
			cost_samples.append([Performance.get_monitor(Performance.TIME_FPS), Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME),
				Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME), delta * 1000.0, Performance.get_monitor(Performance.RENDER_TOTAL_OBJECTS_IN_FRAME),
				RenderingServer.viewport_get_measured_render_time_cpu(root.get_viewport_rid()), RenderingServer.viewport_get_measured_render_time_gpu(root.get_viewport_rid())])
		if shot_frame >= int(sh["frames"]):
			var fps := 0.0
			var dc := 0.0
			var prim := 0.0
			var ft := 0.0
			var obj := 0.0
			var rcpu := 0.0
			var rgpu := 0.0
			for s in cost_samples:
				fps += float(s[0])
				dc += float(s[1])
				prim += float(s[2])
				ft += float(s[3])
				obj += float(s[4])
				rcpu += float(s[5])
				rgpu += float(s[6])
			var k := float(maxi(cost_samples.size(), 1))
			print("armies_cost: %s soldiers %d | draw calls %.0f | objects %.0f | primitives %.0f | frame %.2f ms | fps(monitor) %.0f | view.sync %.2f ms | render cpu %.2f ms gpu %.2f ms" % [sh["name"], sim.n, dc / k, obj / k, prim / k, ft / k, fps / k, sync_us / maxf(float(sync_n), 1.0) / 1000.0, rcpu / k, rgpu / k])
			var img2 := root.get_texture().get_image()
			img2.save_png("%s/%s.png" % [out_dir, sh["name"]])
			shot_i += 1
			shot_frame = 0
			if shot_i >= shots.size():
				return true
	return false

class_name Battle
extends Node3D
## The view of one battle (docs/INTERFACES.md 8, docs/UI_CONTRACT.md 1). It builds World, CrowdView, Fx, Sfx, Hud,
## CameraRig and the fighter bodies, feeds the input into BattleCore and turns the events of the core into effects.
## All rules live in BattleCore, so gdsim can run a full battle without this node.

signal finished(result: Dictionary)
signal pause_requested()
signal warmed()                # the first frames are drawn: App may fade the loading screen out (see warm_done)

const STEPS := 9
const STEP_W := [0.0, 0.06, 0.16, 0.22, 0.72, 0.76, 0.80, 0.90, 0.96, 1.0]
const WARM_FRAMES := 10        # frames drawn before the battle starts: shaders compile and textures upload while the screen is still covered
const Bot := preload("res://scripts/battle/battle_bot.gd")     # preload: a new class_name is not in the class cache until the next import

var cfg: Dictionary = {}
var core := BattleCore.new()
var world: World = null
var view := CrowdView.new()
var fx := Fx.new()
var sfx := Sfx.new()
var music: Music = null
var hud := Hud.new()
var rig := CameraRig.new()

# Members that the Hud, the AI and the Director read (UI_CONTRACT section 4)
var player: Fighter:
	get:
		return core.player
var fighters: Array[Fighter]:
	get:
		return core.fighters
var kos: int:
	get:
		return core.kos
var chain: int:
	get:
		return core.chain
var chain_t: float:
	get:
		return core.chain_t
var best_chain: int:
	get:
		return core.best_chain
var officer_kos: int:
	get:
		return core.officer_kos
var damage_taken: float:
	get:
		return core.damage_taken
var elapsed: float:
	get:
		return core.time
var lock_target: Fighter:
	get:
		return core.lock_target
var director: Director:
	get:
		return core.director
var campaign: Dictionary:
	get:
		return core.campaign
var nav: NavMap:
	get:
		return core.nav
var sim: CrowdSim:
	get:
		return core.sim
var difficulty: String:
	get:
		return core.difficulty

var _layer := CanvasLayer.new()
var _step := 0
var _sub := 0
var _world_p := 0.0
var _built := false
var _loaded := false
var _finished := false
var _tele: Array = []          # ground warnings of arrow volleys: {id, left, total, pos}
var _lock_cool := 0.0
var _flavor := "blade"
var hands_off := false          # a harness gives the input to core.player_input itself (tests/autoplay.gd --moves)
var _bot: Bot = null            # cfg "bot": true plays the battle by itself (tests, harness)
var _world_mode := 0            # 1 = sliced build in prepare_step, 2 = World.setup in _ready (needs the tree)
var _world_built := false
var warm_done := false          # true after WARM_FRAMES: until then the world and the crowd are drawn but nothing runs (no AI, no timers)
var _warm_n := 0
var _event_bodies: Array = []
var _pre_i := 0
var _t_run := 0.0
var _slow_fps_t := 0.0
var _res0 := 1.0
var _lod_acc := 0.0
var _bot_cam_t := 0.0
var _base_acc := 0.0
var _base_team := {}           # base id -> team shown on the map (0, 1, -1)
var _base_changed := {}        # base id -> _t_run of the last owner change
var _obj_state := {}           # objective id -> [done, active] seen last time (sounds)
var _warm_wait := 0
var _warm_nodes: Array = []      # tiny meshes of the world materials (World.warm_list) while the warm-up runs
var _warm_bodies: Array = []     # prebuilt event officer bodies shown to the camera while the warm-up runs
const RING_ALPHA := 0.18        # the player ring is a thin soft line, not a neon circle
const RING_CROWD := 6           # it shows only with more soldiers than this within 5 m
var _ring_acc := 0.0
var _ring_a := 0.0
var _ring_crowd := false
var _ring: MeshInstance3D = null    # faint ring under the player: finds the hero in a crowd
var phase_us := {}             # microseconds of each part of the last frame (profile): core, present, crowd_view, fx, camera_hud

## cfg: campaign, hero, weapon (tier), difficulty, mode, level (1-30), seed. See UI_CONTRACT section 1.
func setup(c: Dictionary) -> void:
	cfg = c.duplicate()
	if not cfg.has("level_scale"):
		cfg["level_scale"] = Profile.level_scale(int(cfg.get("level", 1)))
	if not cfg.has("difficulty"):
		cfg["difficulty"] = str(Profile.setting("difficulty"))
	if not cfg.has("seed"):
		cfg["seed"] = int(Time.get_ticks_usec() & 0x7fffffff)

# ---- loading -------------------------------------------------------------------------------------

## About 10 ms of work per call. Returns the progress 0..1. App calls it each frame before add_child.
func prepare_step() -> float:
	if _built:
		return 1.0
	match _step:
		0:
			core.begin(cfg)
			core.hitstop_scale = float(Profile.setting("hitstop"))
			_step = 1
		1:
			if core.build_step():           # nav, player, crowd, director, one officer per call
				_step = 2
		2:
			var ids: Array = core.warm_ids()
			FighterBody.prewarm(ids[0], ids[1])      # worker threads read the meshes and textures of every body that can appear (no waiting)
			world = World.new()
			if world.has_method("begin_build") and world.has_method("build_step"):
				world.callv("begin_build", [core.campaign.get("map", {}), str(core.campaign.get("id", ""))])
				_world_mode = 1
				_step = 3
			else:
				_world_mode = 2          # World.setup needs the tree: it runs in _ready
				_step = 4
		3:
			_world_p = clampf(float(world.call("build_step")), 0.0, 1.0)
			if _world_p < 1.0:
				return _progress()
			add_child(world)
			_world_bases()
			_world_built = true
			_step = 4
		4:
			view.setup(core.sim)
			add_child(view)
			_step = 5
		5:
			add_child(fx)
			add_child(sfx)
			_step = 6
		6:
			if _sub < core.fighters.size():
				_attach(core.fighters[_sub])
				_sub += 1
			if _sub >= core.fighters.size():
				if core.player_horse != null and core.player_horse.get_parent() == null:
					core.player_horse.build_body()
					add_child(core.player_horse)
				_step = 7
		7:
			if _pre_i == 0:
				_event_bodies = core.event_bodies()      # officers that arrive by event: their bodies are built now, one per call
			if _pre_i < _event_bodies.size():
				Fighter.prebuild_body(str(_event_bodies[_pre_i][0]), int(_event_bodies[_pre_i][1]), str(_event_bodies[_pre_i][2]))
				_pre_i += 1
			if _pre_i >= _event_bodies.size():
				_step = 8
		8:
			add_child(rig)
			rig.setup(core.nav)
			add_child(_layer)
			_layer.add_child(hud)
			_step = 9
		_:
			_built = true
	return _progress()

func _progress() -> float:
	if _built or _step >= STEPS:
		return 1.0
	var lo := float(STEP_W[_step])
	var hi := float(STEP_W[_step + 1])
	var frac := 0.0
	if _step == 3:
		frac = _world_p
	elif _step == 6 and core.fighters.size() > 0:
		frac = float(_sub) / float(core.fighters.size())
	elif _step == 7 and _event_bodies.size() > 0:
		frac = float(_pre_i) / float(_event_bodies.size())
	return clampf(lerpf(lo, hi, clampf(frac, 0.0, 1.0)), 0.0, 1.0)

func _attach(f: Fighter) -> void:
	if f.get_parent() != null:
		return
	f.build_body()
	add_child(f)

## Calls a World method when it exists (the World is built by another agent; its API may grow).
func _w(method: String, a: Array = []) -> void:
	if world != null and world.has_method(method):
		world.callv(method, a)

func _on_world_built() -> void:
	_world_built = true

func _world_bases() -> void:
	if world != null and world.has_method("set_bases"):
		_w("set_bases", [core.campaign.get("bases", [])])

func _ready() -> void:
	Controls.setup()
	while not _built:
		prepare_step()
	if _world_mode == 2:
		add_child(world)
		if world.call("has_signal", "ready_built") and world.has_method("setup"):
			world.call("connect", "ready_built", _on_world_built)
			world.call("setup", core.campaign.get("map", {}))
			while not _world_built:
				await get_tree().process_frame
		elif world.has_method("setup"):
			world.call("setup", core.campaign.get("map", {}))
		_world_bases()
	_res0 = get_viewport().scaling_3d_scale
	if bool(cfg.get("bot", false)):
		_bot = Bot.new()
		_bot.setup(core, int(cfg.get("seed", 1)))
		_bot.immortal = bool(cfg.get("immortal", false))
	music = Music.shared(get_tree())
	_flavor = str(core.player.data.get("musou_flavor", core.player.data.get("element", "blade")))
	if _flavor == "none" or _flavor == "":
		_flavor = "blade"
	_apply_settings()
	hud.setup(self)
	if hud.has_signal("milestone"):
		hud.connect("milestone", _on_milestone)
	rig.yaw = core.player.yaw + PI
	rig.snap()
	_layer.visible = false              # hidden while the first frames are drawn
	_loaded = true

## One frame of the warm-up: the world, the crowd and the effects are drawn from the player camera, the rules do not run.
func _warm(dt: float) -> void:
	var p := core.player
	view.sync(core.sim, p.position, 0.001)
	fx.tick(0.001)
	_update_ring(p)
	rig.update(dt, p.position, {"musou": false, "lock": null, "player": p, "stopped": false})
	_w("set_focus", [p.position])
	if fx.has_method("warm_ready") and not bool(fx.call("warm_ready")) and _warm_wait < 300:
		_warm_wait += 1               # Fx still draws every effect once behind the cover: the frames do not count yet (at most 5 s)
		return
	if _warm_n == 0:
		_warm_start()
	_warm_n += 1
	if _warm_n == 3:
		_warm_stop()
	if _warm_n >= WARM_FRAMES:
		warm_done = true
		_layer.visible = true
		var map: Dictionary = core.campaign.get("map", {})
		if str(map.get("music", "")) != "":
			music.play_track(str(map["music"]))
		if str(map.get("ambience", "")) != "":
			sfx.ambience(str(map["ambience"]), 2.0)
		sfx.weather(str(map.get("weather", "clear")), 3.0)
		if _bot == null:
			Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
		sfx.play("battle_start", 0.0, 0.0)
		warmed.emit()

## Frame 1 of the warm-up: one tiny mesh per material of the world (World.warm_list) and the prebuilt bodies of event officers stand in front of
## the camera, so that their shaders compile under the loading cover. They are taken away again at frame 3.
func _warm_start() -> void:
	var cam: Camera3D = rig.cam
	if world != null and world.has_method("warm_list"):
		var list: Variant = world.call("warm_list")
		if list is Array:
			for ent in list:
				if not (ent is Dictionary) or ent.get("mesh", null) == null:
					continue
				var mi := MeshInstance3D.new()
				mi.mesh = ent["mesh"]
				if ent.get("material", null) != null:
					mi.material_override = ent["material"]
				mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
				mi.scale = Vector3.ONE * 0.02
				mi.position = Vector3(0.0, 0.0, -3.0)
				cam.add_child(mi)
				_warm_nodes.append(mi)
	_warm_bodies = Fighter.show_pool(cam, Vector3(0.0, -0.9, -4.5))

func _warm_stop() -> void:
	for n in _warm_nodes:
		if is_instance_valid(n):
			(n as Node).queue_free()
	_warm_nodes.clear()
	Fighter.hide_pool(_warm_bodies)
	_warm_bodies.clear()

func drain_prewarm() -> void:
	MeshBin.drain_prewarm(true)

func _exit_tree() -> void:
	if _loaded and get_viewport() != null:
		get_viewport().scaling_3d_scale = _res0
	sfx.musou_loop_stop(0.0)
	fx.stop_all()
	core.projectiles.clear()
	_tele.clear()
	Fighter.clear_body_pool()
	core.cleanup()
	MeshBin.drain_prewarm(true)

func on_pause(p: bool) -> void:
	if p:
		sfx.duck_music(-8.0, 0.3, 0.6)
	else:
		_apply_settings()

func _on_milestone(n: int) -> void:
	sfx.play("ko_milestone_huge" if n >= 500 else ("ko_milestone_big" if n >= 100 else "ko_milestone"), 0.0, 0.0)

func _apply_settings() -> void:
	var keys := ["cam_sens_x", "cam_sens_y", "invert_x", "invert_y", "shake"]
	var s := {}
	for k in keys:
		s[k] = Profile.setting(k)
	rig.apply_settings(s)
	core.hitstop_scale = float(Profile.setting("hitstop"))
	if world != null and world.has_method("apply_color_settings"):
		world.call("apply_color_settings")

# ---- input ---------------------------------------------------------------------------------------

func _unhandled_input(e: InputEvent) -> void:
	if not _loaded or not warm_done or core.done or _bot != null:
		return
	Controls.note_event(e)
	if e is InputEventMouseButton and e.pressed:
		var mb := e as InputEventMouseButton
		if mb.button_index == MOUSE_BUTTON_WHEEL_UP:
			rig.zoom(-1.0)
			return
		elif mb.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			rig.zoom(1.0)
			return
		elif Input.mouse_mode != Input.MOUSE_MODE_CAPTURED:
			Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
			return
	if e is InputEventMouseMotion:
		if Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
			rig.look(e.relative.x, e.relative.y)
		return
	var p := core.player
	if e is InputEventKey and e.pressed and not e.echo and (e as InputEventKey).keycode == KEY_M:
		if hud != null:
			hud.toggle_full_map()
		if get_viewport() != null:
			get_viewport().set_input_as_handled()
		return
	if e.is_action_pressed("pause"):
		if hud != null and hud.full_map:
			hud.close_full_map()
			if get_viewport() != null:
				get_viewport().set_input_as_handled()
			return
		pause_requested.emit()
	elif e.is_action_pressed("light"):
		p.press("light")
	elif e.is_action_pressed("heavy"):
		p.press("heavy")
	elif e.is_action_pressed("jump"):
		p.press("jump")
	elif e.is_action_pressed("dodge"):
		p.press("dodge")
	elif e.is_action_pressed("musou"):
		p.press("musou")
	elif e.is_action_pressed("face"):
		rig.recenter(p.yaw + PI)
	elif e.is_action_pressed("lock"):
		core.lock_toggle(rig.forward2())
	elif e.is_action_pressed("mount"):
		p.mount_toggle()

func _update_input(dt: float) -> void:
	if hands_off:
		return
	if _bot != null:
		_bot.think(dt)
		_bot_cam_t -= dt
		if _bot_cam_t <= 0.0:                # the camera follows where the bot looks, so that screenshots show the fight
			_bot_cam_t = 1.2
			rig.recenter(core.player.yaw + PI)
		return
	var rig_yaw := rig.yaw
	var mv := Controls.move_vector()
	var f := Vector3(-sin(rig_yaw), 0.0, -cos(rig_yaw))
	var move := f * mv.y + Vector3(-f.z, 0.0, f.x) * mv.x
	core.player_input(move, Controls.held("guard"), Controls.held("musou"))
	core.player.heavy_held = Controls.held("heavy")
	var look := Controls.look_vector()
	rig.stick(look, dt)
	# A flick of the right stick switches the lock-on target.
	_lock_cool = maxf(0.0, _lock_cool - dt)
	var rx := Input.get_joy_axis(0, JOY_AXIS_RIGHT_X)
	if core.lock_target != null and _lock_cool <= 0.0 and absf(rx) > 0.85:
		core.lock_cycle(1 if rx > 0.0 else -1, rig.forward2())
		_lock_cool = 0.4

# ---- frame ---------------------------------------------------------------------------------------

func _process(real_dt: float) -> void:
	if not _loaded:
		return
	var dt := minf(real_dt, 0.05)
	if not warm_done:
		_warm(dt)
		return
	_t_run += dt
	var u0 := Time.get_ticks_usec()
	_keep_speed(dt)
	_update_lod(dt)
	if not core.done:
		_update_input(dt)
		core.set_view(rig.position2(), rig.forward2())
		core.tick(real_dt)
	var u1 := Time.get_ticks_usec()
	_present(core.take_events())
	var p := core.player
	var u2 := Time.get_ticks_usec()
	World.update_wind(dt * (0.12 if core.stopped() else 1.0))
	view.sync(core.sim, p.position, core.g)
	var u3 := Time.get_ticks_usec()
	fx.tick(core.g)
	_view_projectiles()
	_view_telegraphs(core.g)
	_sync_bases(dt)
	_update_ring(p)
	var u4 := Time.get_ticks_usec()
	rig.update(dt, p.position, {"musou": p.in_musou(), "lock": core.lock_target, "player": p, "stopped": core.stopped()})
	if world != null and world.has_method("set_focus"):
		_w("set_focus", [p.position])
	music.set_intensity(core.intensity)
	hud.feed(self, dt)
	var u5 := Time.get_ticks_usec()
	phase_us = {"core": u1 - u0, "present": u2 - u1, "crowd_view": u3 - u2, "fx": u4 - u3, "camera_hud": u5 - u4}
	if core.done and not _finished:
		_finished = true
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
		sfx.musou_loop_stop(0.0)
		finished.emit(core.result)

## Faint ring on the ground under the player (a torus), so that the hero is easy to find when the crowd stands around.
func _update_ring(p: Fighter) -> void:
	if _ring == null:
		var tm := TorusMesh.new()
		tm.inner_radius = 0.86
		tm.outer_radius = 0.92
		tm.rings = 28
		tm.ring_segments = 6
		var mat := StandardMaterial3D.new()
		mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		mat.albedo_color = Color(Profile.team_color(0), 0.0)
		_ring = MeshInstance3D.new()
		_ring.mesh = tm
		_ring.material_override = mat
		_ring.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(_ring)
	# thin soft ring, only when the hero stands in a crowd (more than 6 soldiers within 5 m, counted 4 times a second)
	_ring_acc += get_process_delta_time()
	if _ring_acc >= 0.25:
		_ring_acc = 0.0
		var c := p.pos2()
		_ring_crowd = core.sim.count_in_circle(0, c, 5.0) + core.sim.count_in_circle(1, c, 5.0) > RING_CROWD
	var goal := RING_ALPHA if (_ring_crowd and p.alive() and p.position.y < 0.5) else 0.0
	_ring_a = lerpf(_ring_a, goal * (0.5 if p.in_musou() else 1.0), 1.0 - exp(-6.0 * get_process_delta_time()))
	_ring.visible = _ring_a > 0.004
	_ring.position = Vector3(p.position.x, 0.06, p.position.z)
	var rm := _ring.material_override as StandardMaterial3D
	rm.albedo_color.a = _ring_a

## Lowers the internal resolution when the game stays below 55 FPS (as the old main.gd did); the setting is restored on exit.
func _keep_speed(dt: float) -> void:
	if _bot != null or _t_run < 6.0:
		return
	_slow_fps_t = maxf(0.0, _slow_fps_t + (dt if Engine.get_frames_per_second() < 55 else -dt * 2.0))
	var vp := get_viewport()
	if _slow_fps_t > 3.0 and vp.scaling_3d_scale > 0.5:
		vp.scaling_3d_scale = maxf(0.5, vp.scaling_3d_scale - 0.085)
		_slow_fps_t = -2.0

## Body level of detail by the distance to the camera, 4 times a second (0 full, 1 cheaper, 2 minimal).
func _update_lod(dt: float) -> void:
	_lod_acc += dt
	if _lod_acc < 0.25:
		return
	_lod_acc = 0.0
	var cp := rig.cam.global_position if rig.cam != null and rig.cam.is_inside_tree() else core.player.position
	for f in core.fighters:
		if f.body == null:
			continue
		var d := f.position.distance_to(cp)
		var lvl := 0 if d < 12.0 else (1 if d < 30.0 else 2)
		if lvl != f.lod_level:
			f.lod_level = lvl
			if f.body.has_method("set_lod"):
				f.body.callv("set_lod", [lvl])

func _view_projectiles() -> void:
	for it in core.projectiles.items:
		var vid := int(it["vid"])
		if vid >= 0:
			fx.projectile_move(vid, it["pos"], it["dir3"])

## Base flags and map rings follow the owner of the bases of the Director, 4 times a second.
func _sync_bases(dt: float) -> void:
	_base_acc += dt
	if _base_acc < 0.25 or core.director == null:
		return
	_base_acc = 0.0
	for b in core.director.bases:
		var id := str(b["id"])
		var owner_name := str(b["owner"])
		var team := 0 if owner_name == "player" else (1 if owner_name == "enemy" else -1)
		var pos: Vector2 = b["pos"]
		if int(_base_team.get(id, -2)) != team:
			var before := int(_base_team.get(id, -2))
			_base_team[id] = team
			_base_changed[id] = _t_run
			_w("set_base_owner", [id, team])
			if before != -2 and team == 0:
				sfx.play("base_captured", 0.0, 0.0)
				music.stinger("stinger_base")
			elif before == 0 and team == 1:
				sfx.play("base_lost", 0.0, 0.0)
		# the beam of a base that the player side owns would stand over the hero: it shows for the first 8 seconds only
		var recent := _t_run - float(_base_changed.get(id, -99.0)) < 8.0
		if team != 0 or float(b["progress"]) > 0.0 or recent:
			fx.base_mark(id, Vector3(pos.x, 0.0, pos.y), float(b["radius"]), team, float(b["progress"]))
		else:
			fx.base_clear(id)
	for o in core.director.objectives:
		var oid := str(o["id"])
		var done := bool(o["done"])
		var active := bool(o["active"])
		if _obj_state.has(oid):
			var prev: Array = _obj_state[oid]
			if done and not bool(prev[0]):
				sfx.play("objective_done", -2.0, 0.0)
			elif active and not bool(prev[1]) and not done:
				sfx.play("objective_new", -4.0, 0.0)
		_obj_state[oid] = [done, active]

func _view_telegraphs(dt: float) -> void:
	var i := _tele.size() - 1
	while i >= 0:
		var t: Dictionary = _tele[i]
		t["left"] = float(t["left"]) - dt
		if float(t["left"]) <= 0.0:
			fx.telegraph_end(int(t["id"]))
			_tele.remove_at(i)
		else:
			fx.telegraph_set(int(t["id"]), t["pos"], Vector3.FORWARD, 1.0 - float(t["left"]) / float(t["total"]))
		i -= 1

# ---- events of the core --------------------------------------------------------------------------

func _present(evs: Array) -> void:
	for e in evs:
		match str(e["type"]):
			"fighter_added":
				_attach(e["f"])
			"horse_added":
				var hr: Horse = e["h"]
				if hr != null and hr.get_parent() == null:
					hr.build_body()
					add_child(hr)
			"fighter_removed":
				var f: Fighter = e["f"]
				fx.status_clear(f)
				f.queue_free()
			"hit_fx":
				fx.hit_fx(e["pos"], e["dir"], bool(e["heavy"]), str(e["element"]), float(e["launch"]))
				if float(e["launch"]) >= 5.0:
					fx.launch(e["pos"])
			"block":
				fx.block(e["pos"], e["dir"])
			"hurt":
				fx.hurt(e["pos"], e["dir"])
			"armor":
				fx.spark(e["pos"])
			"sweep":
				fx.sweep(e["pos"], e["dir"], float(e["range"]))
			"slam":
				fx.slam(e["pos"], float(e["range"]))
			"burst":
				fx.musou_burst(e["pos"])
			"launch":
				fx.launch(e["pos"])
			"land":
				fx.land(e["pos"], float(e["power"]))
			"dodge":
				fx.dodge_dust(e["pos"], e["dir"])
			"step":
				fx.step(e["pos"], float(e["speed"]))
			"shake":
				rig.shake(float(e["amount"]))
			"punch":
				rig.punch(float(e["deg"]))
			"sfx":
				_sfx(e)
			"fx":
				fx.play(e["e"], e["f"] if is_instance_valid(e["f"]) else null)
			"projectile":
				_projectile_event(e)
			"musou_start":
				var f2: Fighter = e["f"]
				if f2 == core.player:      # the screen effect has one slot: only the player's musou uses it
					fx.musou_start(f2)
					sfx.musou_loop_start(_flavor)
			"musou_stop":
				if e["f"] == core.player:
					fx.musou_stop()
					sfx.musou_loop_stop(0.12)
			"finisher":
				if e["f"] == core.player:
					sfx.musou_loop_stop(0.12)
					rig.finisher(e["f"], 1.1)
			"telegraph":
				fx.warn(e["f"], str(e["kind"]), float(e["time"]))
			"status":
				if bool(e["on"]):
					fx.status(e["f"], str(e["id"]), 0.0)
				else:
					fx.status_off(e["f"], str(e["id"]))
			"defeat":
				var d: Fighter = e["f"]
				if d != core.player:
					fx.hit_fx(d.position + Vector3(0.0, 1.2, 0.0), Vector3.UP, true, "none", 0.0)
					fx.ring(d.position, 3.0)
				fx.status_clear(d)
			"ko":
				sfx.play("ko_tick", -8.0, 0.0)
			"officer_down":
				var of: Fighter = e["f"]
				var sty := str(e.get("style", ""))
				var down_sub := "withdraws" if sty == "withdraw" else ("defeated" if of.team == 1 else "has fallen")
				var down_cn := "撤退" if sty == "withdraw" else ("擊破" if of.team == 1 else "陣亡")
				var nm_cn := str(of.data.get("name_cn", ""))
				hud.banner(of.display_name, down_sub, "good" if of.team == 1 else "bad", nm_cn, down_cn)
			"boss_phase":
				var bf: Fighter = e["f"]
				if bf.team == 1 and bf.position.distance_to(core.player.position) < 60.0:
					var bcn := str(bf.data.get("name_cn", bf.display_name))
					var msg_en := "%s grows fierce" % bf.display_name if int(e["index"]) == 1 else "%s is desperate" % bf.display_name
					var msg_cn := "%s 氣勢大盛！" % bcn if int(e["index"]) == 1 else "%s 背水一戰！" % bcn
					hud.message(msg_en, "warn", msg_cn)
			"message":
				hud.message(str(e["text"]), str(e["kind"]), str(e.get("text_cn", "")))
			"banner":
				hud.banner(str(e["title"]), str(e["sub"]), str(e["kind"]), str(e.get("title_cn", "")), str(e.get("sub_cn", "")))
			"say":
				hud.say(e["speaker"], str(e["text"]), float(e["time"]), str(e.get("text_cn", "")))
			"hurt_from":
				hud.hurt_from(e["pos"])
			"warn":
				if hud.has_method("warn_from"):
					hud.callv("warn_from", [Vector3(e["pos"].x, 1.0, e["pos"].y)])
			"weather":
				if world != null:
					if world.has_method("set_look"):
						_w("set_look", [e])
					elif e.has("weather"):
						_w("set_weather", [str(e["weather"])])
				if e.has("weather"):
					fx.weather(str(e["weather"]), float(e.get("intensity", 0.6)))
					sfx.weather(str(e["weather"]), 3.0)
			"fire_node":
				if world != null:
					if world.has_method("fire_node"):
						_w("fire_node", [e])                 # every state: burning burnt sunk cut intact heating
					elif str(e.get("state", "")) == "burning" and world.has_method("ignite"):
						_w("ignite", [str(e.get("id", ""))])
			"link":
				if world != null and world.has_method("link_state"):
					_w("link_state", [str(e.get("id", "")), str(e.get("state", ""))])
			"deck":
				if world != null and world.has_method("deck_state"):
					_w("deck_state", [str(e.get("id", "")), str(e.get("state", ""))])
			"raise_wall":
				if world != null and world.has_method("raise_wall"):
					_w("raise_wall", [str(e.get("id", "")), float(e.get("time", 2.5))])
			"duel", "stealth":
				if hud.has_method("on_command"):
					hud.callv("on_command", [e])
			"music":
				if str(e["track"]) != "":
					music.play_track(str(e["track"]))
			"open_gate":
				if world != null:
					if bool(e.get("open", true)):
						_w("open_gate", [str(e["id"])])
					elif world.has_method("close_gate"):
						_w("close_gate", [str(e["id"])])
			"fire":
				if world != null:
					if bool(e["on"]):
						_w("start_fire", [e["pos"], float(e["radius"]), {"id": str(e.get("id", "")), "ash": bool(e.get("ash", false)), "time": float(e.get("time", 0.0))}])
						fx.play({"type": "patch_fire", "pos": Vector3(e["pos"].x, 0.0, e["pos"].y), "radius": float(e["radius"]), "time": 10.0}, null)
					else:
						_w("stop_fire", [e["pos"], float(e["radius"])])
			"intro":
				rig.intro(e["f"], float(e["secs"]))
				music.stinger("stinger_officer")
			"camera":
				_camera_cut(e)
			"volley":
				_volley(e)
			"ending":
				_ending(bool(e["victory"]))

func _sfx(e: Dictionary) -> void:
	var key := str(e["key"])
	if key == "":
		return
	var db := float(e["db"])
	var pitch := float(e.get("pitch", 0.0))
	if e.has("pos"):
		sfx.play_at(key, e["pos"], db, 0.1, pitch)
	else:
		sfx.play(key, db, 0.1, pitch)

func _projectile_event(e: Dictionary) -> void:
	var it: Dictionary = e["item"]
	if str(e["op"]) == "spawn":
		var src: Fighter = it["src"] if is_instance_valid(it["src"]) else null
		var p := {"kind": it["kind"], "radius": it["radius"], "color": it["color"], "team": it["team"], "element": it["element"],
			"speed": it["speed"], "life": it["life"]}
		it["vid"] = fx.projectile(p, src)
	elif int(it["vid"]) >= 0:
		fx.projectile_end(int(it["vid"]), bool(e["hit"]))
		it["vid"] = -1

func _volley(e: Dictionary) -> void:
	var pos: Vector2 = e["pos"]
	var p3 := Vector3(pos.x, 0.03, pos.y)
	if str(e["phase"]) == "warn":
		var id := fx.telegraph({"shape": "circle", "radius": float(e["radius"]), "time": float(e["delay"])}, null)
		_tele.append({"id": id, "left": float(e["delay"]), "total": maxf(float(e["delay"]), 0.05), "pos": p3})
	else:
		fx.play({"type": "arrow_rain", "pos": p3, "radius": float(e["radius"]), "time": 1.0}, null)

func _camera_cut(e: Dictionary) -> void:
	var secs := float(e.get("time", 3.0))
	var target: Fighter = core.fighter_by_id(str(e.get("focus", ""))) if e.has("focus") else null
	if target != null:
		rig.intro(target, secs)
	elif e.has("pos"):
		var p: Vector2 = e["pos"]
		rig.cut(Vector3(p.x, float(world.callv("height_at", [p.x, p.y])) if (world != null and world.has_method("height_at")) else 0.0, p.y), secs)

func _ending(victory: bool) -> void:
	sfx.musou_loop_stop(0.2)
	if victory:
		hud.banner("Victory", "", "good")
		sfx.play("crowd_cheer", -4.0, 0.0)
	else:
		hud.banner("Defeat", "", "bad")

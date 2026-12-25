extends SceneTree
## Copy of tests/autoplay.gd by camp-1 with the battle mode as an option (--mode=story|free, default story): tests/autoplay.gd runs the FREE battle (mode free), which has no campaign objectives.
## Autoplay harness (owner: engine). A bot plays one battle through the same Battle class that App builds, and the run prints
## script errors, frame times, GPU time, the ms of sim / AI / script, objectives, result, node and orphan counts.
##
##   tools/godot.sh next/game --headless --quit-after 4000 --script res://tests/autoplay.gd -- --campaign=changban --hero=zhao_yun --seconds=60
##
## Options (after the `--`):
##   --campaign=<id>   default changban           --hero=<id>       default zhao_yun
##   --seconds=N       real seconds of play after loading, default 30
##   --speed=N         Engine.time_scale, default 1 (the battle step stays <= 0.05 s per frame)
##   --difficulty=     easy|normal|hard|nightmare, default normal       --weapon=N   weapon tier 0..3
##   --seed=N          default 1       --immortal   the bot never dies   --scale=F   viewport 3D scale
##   --shots=<dir>     save a screenshot about every 5 s (windowed runs only; headless has no picture)
##   --moves           the hero plays every move of its moveset on a small crowd, one screenshot at the main hit
##   --defeat          the player stands still and takes 8x damage: the battle must end in a defeat (result screen path)
##   --dmg=F           (camp-1) damage multiplier for the player, 0.3 = flow test with a bot that cannot dodge
##   --idle            the player stands still with the normal damage of the difficulty (how long does a hero last?)
## Exit code: 0 clean, 1 when errors were logged or the battle did not start.

const WARM := 2.0           # seconds of play before the frame statistics start

var _a := {}
var _battle: Battle = null
var _cfg := {}
var _logger := ErrLogger.new()
var _phase := "load"        # load, run, moves, done
var _load_t0 := 0
var _load_s := 0.0
var _t := 0.0
var _last_us := 0
var _frames := PackedFloat32Array()
var _gpu := 0.0
var _gpu_n := 0
var _cpu := 0.0
var _proc_ms := 0.0
var _shot_i := 0
var _shot_dir := ""
var _result := {}
var _finished := false
var _seconds := 30.0
var _moves_mode := false
var _vp_rid := RID()
var _perf_sum := {"tick": 0.0, "think": 0.0, "fighters": 0.0, "sim": 0.0, "rest": 0.0}
var _perf_n := 0
var _pose_prev := 0
var _pose_sum_us := 0
var _fb_script: GDScript = null
var _fb_prev := {}
var _fb_sum := {}
var _phase_sum := {}
var _hitches: Array = []
# moves mode
var _mv_ids: Array = []
var _mv_i := -1
var _mv_t := 0.0
var _mv_state := "idle"
var _mv_base := {}
var _mv_lines: Array = []
var _mv_shot_done := false

## Counts the errors and keeps the first ones. Logger callbacks may come from other threads.
class ErrLogger extends Logger:
	var mutex := Mutex.new()
	var count := 0
	var first: Array[String] = []

	func _log_error(function: String, file: String, line: int, code: String, rationale: String, _editor_notify: bool, error_type: int, _bt: Array[ScriptBacktrace]) -> void:
		if error_type == Logger.ERROR_TYPE_WARNING:
			return
		mutex.lock()
		count += 1
		if first.size() < 8:
			first.append("%s:%d %s %s" % [file.get_file(), line, rationale if rationale != "" else code, function])
		mutex.unlock()

func _initialize() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--"):
			var kv := arg.substr(2).split("=", true, 1)
			_a[kv[0]] = kv[1] if kv.size() > 1 else "true"
	OS.add_logger(_logger)
	_seconds = float(_a.get("seconds", "30"))
	_moves_mode = _a.has("moves")
	_shot_dir = str(_a.get("shots", ""))
	if _shot_dir != "":
		DirAccess.make_dir_recursive_absolute(_shot_dir)
	Engine.time_scale = float(_a.get("speed", "1"))
	_cfg = {"campaign": str(_a.get("campaign", "changban")), "hero": str(_a.get("hero", "zhao_yun")), "weapon": int(_a.get("weapon", "0")),
		"difficulty": str(_a.get("difficulty", "normal")), "mode": str(_a.get("mode", "story")), "seed": int(_a.get("seed", "1")),
		"bot": not _moves_mode and not _a.has("defeat") and not _a.has("idle"), "immortal": _a.has("immortal") or _moves_mode, "no_intro": _moves_mode}
	_battle = Battle.new()
	_battle.process_mode = Node.PROCESS_MODE_PAUSABLE
	_battle.setup(_cfg)
	_load_t0 = Time.get_ticks_usec()
	if _a.has("scale"):
		root.scaling_3d_scale = float(_a["scale"])
	print("AUTOPLAY start campaign=%s hero=%s difficulty=%s seed=%d seconds=%.0f speed=%.1f moves=%s display=%s" % [
		_cfg["campaign"], _cfg["hero"], _cfg["difficulty"], int(_cfg["seed"]), _seconds, Engine.time_scale, str(_moves_mode), DisplayServer.get_name()])

func _process(delta: float) -> bool:
	if _phase == "load":
		_load_step()
		return false
	var now := Time.get_ticks_usec()
	var real_ms := float(now - _last_us) * 0.001
	_last_us = now
	_t += delta
	if _phase == "run":
		_run_frame(real_ms)
	elif _phase == "moves":
		_moves_frame(delta, real_ms)
	if _phase == "done":
		_report()
		return true
	return false

func _load_step() -> void:
	var guard := 0
	var p := 0.0
	while guard < 4 and p < 1.0:                # a few slices per frame keeps the load quick, each one about 10 ms
		p = _battle.prepare_step()
		guard += 1
	if p < 1.0:
		return
	_load_s = float(Time.get_ticks_usec() - _load_t0) * 0.000001
	_battle.finished.connect(_on_finished)
	root.add_child(_battle)
	_last_us = Time.get_ticks_usec()
	_vp_rid = root.get_viewport_rid()
	RenderingServer.viewport_set_measure_render_time(_vp_rid, true)
	_t = 0.0
	if _a.has("defeat") or _a.has("idle"):
		_battle.hands_off = true
	if _a.has("defeat"):
		_battle.core.player.dmg_in = 8.0
	if _a.has("dmg"):
		_battle.core.player.dmg_in = float(_a["dmg"])    # camp-1: --dmg=0.3 = the player takes 30 % damage (flow test, like campaign_autoplay `win`)
	if _moves_mode:
		_battle.hands_off = true
		_phase = "moves"
		_mv_ids = _move_ids()
		_mv_i = -1
		_mv_state = "wait"
		_mv_t = 0.0
	else:
		_phase = "run"
	print("AUTOPLAY loaded in %.2f s (%d fighters, %d soldiers)" % [_load_s, _battle.core.fighters.size(), _battle.core.sim.n])

func _on_finished(res: Dictionary) -> void:
	_finished = true
	_result = res

# ---------------------------------------------------------------- bot run

func _run_frame(real_ms: float) -> void:
	if not is_instance_valid(_battle.core.player):
		_phase = "done"
		return
	if _t > WARM:
		_frames.append(real_ms)
		var gpu := RenderingServer.viewport_get_measured_render_time_gpu(_vp_rid)
		if gpu > 0.0:
			_gpu += gpu
			_gpu_n += 1
		_cpu += RenderingServer.viewport_get_measured_render_time_cpu(_vp_rid)
		_proc_ms += Performance.get_monitor(Performance.TIME_PROCESS) * 1000.0
		for k in _perf_sum:
			_perf_sum[k] += float(_battle.core.perf[k])
		_perf_n += 1
		_profile_frame(real_ms)
	if _shot_dir != "" and _t > 1.5 + float(_shot_i) * 5.0:
		_shot("run_%02d" % _shot_i)
		_shot_i += 1
	if _finished or _t > _seconds + WARM:
		_phase = "done"

## Part timings: FighterBody.pose inside Fighter.tick (Fighter.pose_us), the optional FighterBody.timing dictionary
## (static var, microseconds per part: runtime fills it), and the phases of Battle._process. Frames over 40 ms are listed.
func _profile_frame(real_ms: float) -> void:
	_pose_sum_us += Fighter.pose_us - _pose_prev
	var pose_ms := float(Fighter.pose_us - _pose_prev) * 0.001
	_pose_prev = Fighter.pose_us
	if _fb_script == null:
		_fb_script = load("res://scripts/battle/fighter_body.gd") as GDScript
	var fbt: Variant = _fb_script.get("timing") if _fb_script != null else null
	if fbt is Dictionary:
		for k in fbt:
			_fb_sum[k] = float(_fb_sum.get(k, 0.0)) + float(fbt[k]) - float(_fb_prev.get(k, 0.0))
			_fb_prev[k] = float(fbt[k])
	var ph: Dictionary = _battle.phase_us
	for k in ph:
		_phase_sum[k] = float(_phase_sum.get(k, 0.0)) + float(ph[k])
	if real_ms > 40.0 and _hitches.size() < 12:
		var line := "t=%.1f frame=%.0f ms pose=%.1f ms phases(ms):" % [_t, real_ms, pose_ms]
		for k in ph:
			line += " %s=%.1f" % [k, float(ph[k]) * 0.001]
		line += " think=%.1f fighters=%.1f sim=%.1f" % [float(_battle.core.perf["think"]), float(_battle.core.perf["fighters"]), float(_battle.core.perf["sim"])]
		line += " nodes=%d" % int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT))
		_hitches.append(line)

func _shot(name_: String) -> String:
	if _shot_dir == "" or DisplayServer.get_name() == "headless":
		return ""
	var img := root.get_texture().get_image()
	var path := "%s/%s.png" % [_shot_dir, name_]
	img.save_png(path)
	return path

# ---------------------------------------------------------------- moves mode

## Every move of the hero in a fixed order: lights, heavies, air, dash cut, musou (the finisher follows the release).
func _move_ids() -> Array:
	var out: Array = []
	var have: Dictionary = _battle.core.player.moves.moves
	for id in ["L1", "L2", "L3", "L4", "L5", "H1", "H2", "H3", "H4", "H5", "JL", "JH", "DA", "MU"]:
		if have.has(id):
			out.append(id)
	for id in have:
		if not out.has(str(id)) and str(id) != "MF":
			out.append(str(id))
	return out

func _moves_frame(delta: float, _real_ms: float) -> void:
	var core := _battle.core
	var p := core.player
	_mv_t += delta
	match _mv_state:
		"wait":                                  # let the opening of the battle settle, then prepare the next move
			if _mv_t > 1.0:
				_mv_i += 1
				if _mv_i >= _mv_ids.size():
					_phase = "done"
					return
				_prepare_move()
		"play":
			var id: String = _mv_ids[_mv_i]
			if id == "MU":
				core.player_input(Vector3.ZERO, false, _mv_t < 2.6)
			else:
				core.player_input(Vector3.ZERO, false, false)
			var mi := p.moves.info(id)
			var hit_at := float(mi.get("first_hit", 0.3)) / maxf(p.moves.time_scale, 0.05)
			if not _mv_shot_done and _mv_t >= hit_at + 0.02 and _shot_dir != "":
				_mv_shot_done = true
				_mv_lines.append("   shot " + _shot("move_%s" % id))
			if (p.moves.cur == "" and _mv_t > 0.2) or _mv_t > 6.0:
				_finish_move(id)

func _prepare_move() -> void:
	var core := _battle.core
	var p := core.player
	var id: String = _mv_ids[_mv_i]
	p.hp = p.hp_max
	p.position.y = 0.0
	p.vy = 0.0
	p.state = Fighter.St.FREE
	core.sim.spawn_wave(1, p.pos2() + p.forward2() * 2.2, 16, {"spread": 1.8, "order": "hold"})
	_mv_base = core.stats.duplicate()
	_mv_t = 0.0
	_mv_shot_done = false
	if not p.play_move(id):
		_mv_lines.append("MOVE %-3s NOT STARTED" % id)
		_mv_state = "wait"
		return
	_mv_state = "play"

func _finish_move(id: String) -> void:
	var core := _battle.core
	var mi := core.player.moves.info(id)
	_mv_lines.append("MOVE %-3s dur=%.2f first_hit=%.2f hits_data=%d strikes=%d soldiers_hit=%d fighters_hit=%d" % [id, float(mi.get("dur", 0.0)),
		float(mi.get("first_hit", 0.0)), int(mi.get("hits", 0)), int(core.stats["strikes"]) - int(_mv_base["strikes"]),
		int(core.stats["soldiers_hit"]) - int(_mv_base["soldiers_hit"]), int(core.stats["fighters_hit"]) - int(_mv_base["fighters_hit"])])
	core.player.position.y = 0.0
	core.player.vy = 0.0
	_mv_t = 0.0
	_mv_state = "wait"

# ---------------------------------------------------------------- report

func _percentile(sorted: PackedFloat32Array, q: float) -> float:
	if sorted.is_empty():
		return 0.0
	return sorted[clampi(int(float(sorted.size()) * q), 0, sorted.size() - 1)]

func _report() -> void:
	var core := _battle.core if is_instance_valid(_battle) else null
	var n := _frames.size()
	if n > 0:
		var sorted := _frames.duplicate()
		sorted.sort()
		var sum := 0.0
		for f in _frames:
			sum += f
		var avg := sum / float(n)
		var worst := 0.0
		var cut := int(float(n) * 0.99)
		var worst_n := 0
		for i in range(cut, n):
			worst += sorted[i]
			worst_n += 1
		var low := 1000.0 / (worst / float(maxi(worst_n, 1)))
		print("AUTOPLAY frames=%d fps avg=%.1f low1%%=%.1f frame ms avg=%.2f p95=%.2f p99=%.2f max=%.2f" % [n, 1000.0 / avg, low, avg, _percentile(sorted, 0.95), _percentile(sorted, 0.99), sorted[n - 1]])
		print("AUTOPLAY gpu ms=%.2f render_cpu ms=%.2f process ms=%.2f scale=%.2f" % [_gpu / float(maxi(_gpu_n, 1)), _cpu / float(n), _proc_ms / float(n), root.scaling_3d_scale])
	if core != null and _perf_n > 0:
		print("AUTOPLAY script ms: tick=%.2f (ai think=%.2f fighters+projectiles=%.2f crowd sim=%.2f rest=%.2f)" % [float(_perf_sum["tick"]) / float(_perf_n),
			float(_perf_sum["think"]) / float(_perf_n), float(_perf_sum["fighters"]) / float(_perf_n), float(_perf_sum["sim"]) / float(_perf_n),
			float(_perf_sum["rest"]) / float(_perf_n)])
	if _perf_n > 0:
		var ph_line := "AUTOPLAY battle._process ms:"
		for k in _phase_sum:
			ph_line += " %s=%.2f" % [k, float(_phase_sum[k]) * 0.001 / float(_perf_n)]
		print(ph_line)
		print("AUTOPLAY FighterBody.pose ms per frame (all fighters) = %.2f" % [float(_pose_sum_us) * 0.001 / float(_perf_n)])
		if not _fb_sum.is_empty():
			var fb_line := "AUTOPLAY FighterBody parts ms per frame:"
			for k in _fb_sum:
				fb_line += " %s=%.2f" % [k, float(_fb_sum[k]) * 0.001 / float(_perf_n)]
			print(fb_line)
	for h in _hitches:
		print("AUTOPLAY hitch " + h)
	for l in _mv_lines:
		print(l)
	if core != null:
		var obj_line := ""
		if core.director != null:
			for o in core.director.objectives:
				obj_line += "%s=%s " % [str(o.get("id", "?")), str(o.get("done", false))]
		print("AUTOPLAY battle time=%.1f kos=%d best_chain=%d officers=%d damage_taken=%.0f player_alive=%s objectives: %s" % [core.time, core.kos, core.best_chain,
			core.officer_kos, core.damage_taken, str(core.player.alive()), obj_line])
		print("AUTOPLAY result=%s" % (str(_result) if _finished else "not finished"))
		if core.director != null:
			print("AUTOPLAY fallbacks_used=%s director_warnings=%s" % [str(core.director.fallbacks_used), str(core.director.warnings)])
	print("AUTOPLAY nodes=%d orphans=%d objects=%d" % [int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT)), int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)), int(Performance.get_monitor(Performance.OBJECT_COUNT))])
	_logger.mutex.lock()
	var errs := _logger.count
	var first := _logger.first.duplicate()
	_logger.mutex.unlock()
	print("AUTOPLAY errors=%d" % errs)
	for e in first:
		print("   ERR " + str(e))
	var bad := errs > 0 or core == null
	print("AUTOPLAY %s" % ("FAIL" if bad else "OK"))
	if is_instance_valid(_battle):
		_battle.queue_free()
	quit(1 if bad else 0)

extends SceneTree
## Copy of tests/campaign_autoplay.gd (engine) by camp-1 with: seeds=N seed0=S (several seeds in one launch), trace=T0-T1[:base id] (prints the bases, soldiers and officers every 2 s in that window), objective times per run.
## tools/godot.sh next/game --headless --quit-after 400000 --script $PWD/tools/check/tests/camp1_autoplay_seeds.gd -- yellow_turban win cao_cao 1500 0.05 100 seeds=8
## Plays one campaign headless with the REAL BattleCore (real CrowdSim, NavMap, Director, officers) and a bot player.
## Run (only through tools/godot.sh, 01:00-07:30, one run at a time for the whole team):
##   tools/godot.sh next/game --headless --quit-after 400000 --script res://tests/campaign_autoplay.gd -- <campaign|a,b|all> <mode|win,idle,dead> [hero] [max_s] [dt] [max_wall_s]
## mode  win   = the bot follows the objectives and fights; the player takes 30% damage (tests the flow, not the combat)
##       hard  = same bot with normal damage
##       idle  = the player stands still (the campaign must end in a defeat or a timer, or keep going without errors)
##       dead  = the player dies at t = 20 s (defeat player_dead)
## Output: a time line of objectives and Director state, then "RESULT ..." and the checks. Godot exits 0 on script errors: read the output.
## Needs: the user args after "--".

var core: BattleCore
var mode := "win"
var cid := ""
var max_s := 1500.0
var dt := 0.05
var max_wall := 240.0
var t := 0.0
var seen_done := {}
var seen_active := {}
var last_status := -100.0
var press_t := -1.0
var goal_cache: Variant = null
var goal_t := -100.0
var stuck_t := 0.0
var wait_fire := 0.0
var heals := 0
var hp_log: Array = []
var last_pos := Vector2.ZERO
var detour: Vector2 = Vector2.ZERO
var detour_t := 0.0
var kinds := {}
var says := 0
var msgs: Array = []
var wall0 := 0
var max_tick_ms := 0.0
var sum_tick_ms := 0.0
var n_ticks := 0
var peak_soldiers := 0


var seeds := 1
var seed0 := 7
var cur_seed := 7
var tr0 := -1.0
var tr1 := -1.0
var trace_base := ""
var objlog: Array = []
var summary: Array = []
var fails := 0


func _init() -> void:
	var a0 := OS.get_cmdline_user_args()
	var a: Array = []
	for x in a0:
		if str(x).begins_with("seed0="):
			seed0 = int(str(x).substr(6))
		elif str(x).begins_with("seeds="):
			seeds = int(str(x).substr(6))
		elif str(x).begins_with("trace="):
			var pr: PackedStringArray = str(x).substr(6).split(":")
			var rg: PackedStringArray = pr[0].split("-")
			tr0 = float(rg[0])
			tr1 = float(rg[1])
			trace_base = pr[1] if pr.size() > 1 else ""
		else:
			a.append(str(x))
	var ids: Array = []
	var want: String = a[0] if a.size() > 0 else "yellow_turban"
	if want == "all":
		for id in GameData.campaign_ids():
			ids.append(id)
	else:
		ids = want.split(",")
	var modes: PackedStringArray = (a[1] if a.size() > 1 else "win").split(",")
	var hero: String = a[2] if a.size() > 2 else ""
	max_s = float(a[3]) if a.size() > 3 else 1500.0
	dt = float(a[4]) if a.size() > 4 else 0.05
	max_wall = float(a[5]) if a.size() > 5 else 240.0
	for id in ids:
		for m in modes:
			for sd in range(seeds):
				cur_seed = seed0 + sd * 13
				run_one(str(id), m, hero)
	print("")
	print("== SUMMARY (campaign, mode, state/reason, game s, wall s, kos, heals, not done, not fired)")
	for r in summary:
		print(r)
	print("== ", fails, " failed of ", summary.size())
	quit(1 if fails > 0 else 0)


func reset_state() -> void:
	t = 0.0
	seen_done = {}
	seen_active = {}
	last_status = -100.0
	press_t = -1.0
	goal_cache = null
	goal_t = -100.0
	stuck_t = 0.0
	wait_fire = 0.0
	heals = 0
	hp_log = []
	detour = Vector2.ZERO
	detour_t = 0.0
	kinds = {}
	says = 0
	msgs = []
	max_tick_ms = 0.0
	sum_tick_ms = 0.0
	n_ticks = 0
	peak_soldiers = 0


func run_one(id: String, m: String, hero_arg: String) -> void:
	reset_state()
	cid = id
	mode = m
	var camp: Dictionary = GameData.campaign(cid)
	if camp.is_empty():
		print("autoplay: no campaign ", cid)
		fails += 1
		summary.append("%s %s  NO CAMPAIGN" % [cid, mode])
		return
	var hero := hero_arg
	if hero == "":
		var dh: Array = camp.get("default_heroes", ["zhao_yun"])
		hero = str(dh[0])
	core = BattleCore.new()
	wall0 = Time.get_ticks_msec()
	core.setup({"campaign": cid, "hero": hero, "weapon": 0, "difficulty": "normal", "seed": cur_seed, "no_intro": true})
	print("")
	print("== autoplay ", cid, " mode=", mode, " hero=", hero, " dt=", dt, " setup ", (Time.get_ticks_msec() - wall0), " ms; warnings: ", core.director.warnings)
	if mode == "win":
		core.player.dmg_in = 0.3
	last_pos = core.player.pos2()
	while not core.done and t < max_s:
		step()
		if n_ticks % 200 == 0 and Time.get_ticks_msec() - wall0 > int(max_wall * 1000.0):
			print("WALL LIMIT ", max_wall, " s reached at game time ", snappedf(t, 0.1))
			break
	finish()


func step() -> void:
	var p: Vector2 = core.player.pos2()
	if mode == "dead":
		if t >= 20.0 and core.player.alive():
			core.player.take_hit({"dmg": 99999.0, "stun": 0.5, "launch": 0.0, "knock": 3.0, "break": 0.0}, Vector2(0.0, 40.0), null)
	elif mode == "win" or mode == "hard":
		bot(p)
		if mode == "win" and core.player.alive() and core.player.hp < 0.35 * core.player.hp_max:
			core.player.hp = core.player.hp_max      # the flow test must not depend on the bot's combat skill
			heals += 1
	if int(t) % 10 == 0 and (hp_log.is_empty() or int(hp_log[-1][0]) != int(t)):
		hp_log.append([int(t), snappedf(100.0 * core.player.hp / core.player.hp_max, 1.0), core.hazards.size(), fire_at(p, 0.0) != Vector2.ZERO])
	core.set_view(p, core.player.forward2())
	var t0 := Time.get_ticks_usec()
	core.tick(dt)
	var ms := float(Time.get_ticks_usec() - t0) * 0.001
	if ms > 15.0:
		print("%7.1f  SLOW TICK %.1f ms  (think %.1f fighters %.1f sim %.1f rest %.1f smoothed)  hazards %d" % [t, ms, core.perf["think"], core.perf["fighters"], core.perf["sim"], core.perf["rest"], core.hazards.size()])
	max_tick_ms = maxf(max_tick_ms, ms)
	sum_tick_ms += ms
	n_ticks += 1
	if tr0 >= 0.0 and t >= tr0 and t <= tr1 and n_ticks % 40 == 0:
		trace()
	for e in core.take_events():
		var ty: String = str(e.get("type", ""))
		kinds[ty] = int(kinds.get(ty, 0)) + 1
		if ty == "say":
			says += 1
		elif ty == "message":
			msgs.append("%.0f %s" % [t, str(e.get("text", ""))])
	t += dt
	report()


func report() -> void:
	var d: Director = core.director
	for o in d.objectives:
		var id: String = str(o["id"])
		if bool(o["active"]) and not seen_active.has(id):
			seen_active[id] = t
			if seeds == 1:
				print("%7.1f  objective active: %s  %s" % [t, id, str(o["text"])])
		if bool(o["done"]) and not seen_done.has(id):
			seen_done[id] = t
			if seeds == 1:
				print("%7.1f  OBJECTIVE DONE:   %s" % [t, id])
			else:
				objlog.append("%s@%.0f" % [id, t])
	if t - last_status >= 60.0:
		last_status = t
		var alive_e: int = core.sim.count(1)
		var alive_a: int = core.sim.count(0)
		peak_soldiers = maxi(peak_soldiers, alive_e + alive_a)
		var pp: Vector2 = core.player.pos2()
		var gl: Variant = pick_goal()
		print("%7.1f  status: hp %.0f%% kos %d enemy %d ally %d morale %.2f/%.2f phase %s tick %.1f ms (max %.1f)  at (%.0f,%.0f) goal %s" % [t, 100.0 * core.player.hp / core.player.hp_max, core.kos,
			alive_e, alive_a, core.sim.morale[0], core.sim.morale[1], d.pace_phase, sum_tick_ms / maxf(1.0, float(n_ticks)), max_tick_ms, pp.x, pp.y,
			"none" if gl == null else "(%.0f,%.0f) d=%.0f" % [(gl as Vector2).x, (gl as Vector2).y, pp.distance_to(gl)]])


# ---- the bot -------------------------------------------------------------------------------

func nearest_foe(p: Vector2) -> Array:
	# [position, distance, is_officer]
	var best: Array = [Vector2.ZERO, 1.0e9, false]
	for f in core.fighters:
		if f.team == 1 and f.alive() and f != core.player:
			var d := f.pos2().distance_to(p)
			if d < float(best[1]):
				best = [f.pos2(), d, true]
	var i: int = core.sim.nearest_soldier(1, p, 60.0)
	if i >= 0:
		var sp: Vector2 = core.sim.pos_of(i)
		var sd := sp.distance_to(p)
		if sd < float(best[1]):
			best = [sp, sd, false]
	return best


## Centre of a hazard (fire) that covers p with a margin, else Vector2.ZERO.
func fire_at(p: Vector2, margin: float) -> Vector2:
	for h in core.hazards:
		var c: Vector2 = h["pos"]
		if c.distance_to(p) < float(h["radius"]) + margin:
			return c
	return Vector2.ZERO


func pick_goal() -> Variant:
	if t - goal_t < 0.5 and goal_cache != null:
		return goal_cache
	goal_t = t
	var st: Dictionary = core.director.hud_state()
	var goal: Variant = null
	for o in st["objectives"]:
		if bool(o["done"]) or bool(o["failed"]) or o["pos"] == null:
			continue
		goal = o["pos"]
		if bool(o["main"]):
			break
	goal_cache = goal
	return goal


func bot(p: Vector2) -> void:
	var foe: Array = nearest_foe(p)
	var move := Vector3.ZERO
	var foe_pos: Vector2 = foe[0]
	var foe_d: float = foe[1]
	var goal: Variant = pick_goal()
	var want := Vector2.ZERO
	var at_goal: bool = goal == null or p.distance_to(goal) <= 3.0
	if goal != null and not at_goal:
		want = core.nav.dir_to(p, goal)       # keep walking to the objective; strike what is in reach on the way
		if want.length() < 0.1:
			want = (goal - p).normalized()
	elif foe_d < 3.3:
		want = (foe_pos - p).normalized() * 0.25
	elif foe_d < 60.0 and (goal == null or foe_pos.distance_to(goal) < 14.0):
		want = (foe_pos - p).normalized()
	# fire: leave a burning zone, never walk into one (wait up to 25 s for it to burn out)
	var in_fire := fire_at(p, 0.0)
	if in_fire != Vector2.ZERO:
		want = (p - in_fire).normalized()
		wait_fire = 0.0
	elif want.length() > 0.1 and fire_at(p + want.normalized() * 4.0, 2.0) != Vector2.ZERO and foe_d >= 3.3:
		wait_fire += dt
		if wait_fire < 25.0:
			want = Vector2.ZERO
	else:
		wait_fire = 0.0
	# unstick: after 3 s without moving, walk sideways for 1.5 s
	if p.distance_to(last_pos) < 0.05 * dt * 20.0 and want.length() > 0.5:
		stuck_t += dt
	else:
		stuck_t = 0.0
	last_pos = p
	if stuck_t > 3.0 and detour_t <= 0.0:
		detour = Vector2(-want.y, want.x) * (1.0 if int(t) % 2 == 0 else -1.0)
		detour_t = 1.5
		stuck_t = 0.0
	if detour_t > 0.0:
		detour_t -= dt
		want = detour
	move = Vector3(want.x, 0.0, want.y)
	var musou: bool = core.player.gauge >= 100.0 and foe_d < 5.0 and core.sim.count_in_circle(1, p, 6.0) >= 6
	core.player_input(move, false, musou)
	if foe_d < 3.3 and t - press_t > 0.22:
		core.player.press("light" if int(t * 3.0) % 5 != 4 else "heavy")
		press_t = t
	if musou:
		core.player.press("musou")


# ---- result ---------------------------------------------------------------------------------

func finish() -> void:
	var d: Director = core.director
	var wall := float(Time.get_ticks_msec() - wall0) / 1000.0
	var not_done: Array = []
	for o in d.objectives:
		if not bool(o["done"]):
			not_done.append(str(o["id"]) + ("*" if bool(o["main"]) else ""))
	var not_fired: Array = []
	for e in d._ev:
		if not bool(e["fired"]) and int(e["count"]) == 0:
			not_fired.append(str(e["id"]))
	print("")
	print("RESULT ", cid, " mode=", mode, " game_time=", snappedf(t, 0.1), " s  wall=", snappedf(wall, 0.1), " s  ticks=", n_ticks, "  tick avg ", snappedf(sum_tick_ms / maxf(1.0, float(n_ticks)), 0.01), " ms max ", snappedf(max_tick_ms, 0.1), " ms")
	print("  state=", d.state, " reason=", d.reason, " core.done=", core.done, " victory=", core.result.get("victory", null), " rank=", core.result.get("rank", ""))
	print("  kos=", core.kos, " waves=", d.waves_spawned, " peak soldiers=", peak_soldiers, " says=", says, " event kinds=", kinds)
	print("  heals (win mode refills hp below 35%): ", heals)
	print("  hp log [t, hp%, hazards, in fire]: ", hp_log)
	print("  objectives not done: ", not_done)
	print("  events not fired (", not_fired.size(), "/", d._ev.size(), "): ", not_fired)
	print("  director warnings: ", d.warnings)
	print("  objective times: ", objlog)
	objlog = []
	print("  messages: ", msgs.slice(0, 12))
	var ok := false
	match mode:
		"win", "hard":
			ok = d.state == "victory"
		"dead":
			ok = d.state == "defeat" and d.reason == "player_dead"
		"idle":
			ok = core.done or t >= max_s
	print("CHECK ", cid, " ", mode, ": ", "PASS" if ok else "FAIL")
	if not ok:
		fails += 1
	summary.append("seed %3d " % cur_seed + "%-14s %-5s %s %-9s/%-14s game %6.1f s wall %5.1f s kos %4d heals %d  not done %s  not fired %s" % [cid, mode, "PASS" if ok else "FAIL", d.state, d.reason, t, wall, core.kos, heals, str(not_done), str(not_fired)])
	core = null


func trace() -> void:
	var d: Director = core.director
	var parts: Array = []
	for b in d.bases:
		if trace_base == "" or str(b["id"]) == trace_base:
			var bp: Vector2 = b["pos"]
			var r: float = float(b["radius"])
			parts.append("%s[%s prog %.2f es %d ps %d%s]" % [str(b["id"]), str(b["owner"]), float(b["progress"]), core.sim.count_in_circle(1, bp, r), core.sim.count_in_circle(0, bp, r), " CONTESTED" if bool(b["contested"]) else ""])
	var pp: Vector2 = core.player.pos2()
	var offs: Array = []
	for f in core.fighters:
		if f != core.player and f.alive() and str(f.officer_id) != "":
			offs.append("%s@(%.0f,%.0f) hp%.0f%%" % [str(f.officer_id), f.pos2().x, f.pos2().y, 100.0 * f.hp / f.hp_max])
	print("%7.1f  TRACE player (%.0f,%.0f) hp %.0f%%  enemy %d ally %d  %s  %s" % [t, pp.x, pp.y, 100.0 * core.player.hp / core.player.hp_max, core.sim.count(1), core.sim.count(0), " ".join(parts), " ".join(offs)])

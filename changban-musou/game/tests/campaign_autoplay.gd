extends SceneTree
## Plays campaigns headless with the REAL BattleCore (real CrowdSim, NavMap, Director, officers) and a bot player, no scene, no world.
## Fast (about 4 s of wall time per 250 s of game time), so it is the tool for finding flow problems. The engine harness tests/autoplay.gd
## runs the full Battle (scene, errors, frame times).
## Run (only through tools/godot.sh, 01:00-07:30, one run at a time for the whole team):
##   tools/godot.sh next/game --headless --script res://tests/campaign_autoplay.gd -- <campaign|a,b|all> <modes> [hero] [max_s] [dt] [max_wall_s] [status_every_s]
## modes (comma list)
##   immortal  the bot follows the objectives and fights; the player takes 30% damage and is refilled below 50% hp (tests the flow, not the combat)
##   plain     the same bot with normal damage, no help
##   idle      the player stands still (the campaign must end in a defeat or a timer, or keep going without errors)
##   dead      the player dies at t = 20 s (defeat player_dead)
##   free      Free Battle (cfg.mode "free") with the immortal bot: officers, then commander, then victory
## Output: a time line of objectives and Director state, "RESULT ...", "CHECK ... PASS|FAIL", then a SUMMARY table. Godot exits 0 on
## script errors: read the output. User args come after "--".

var core: BattleCore
var mode := "immortal"
var cid := ""
var max_s := 1500.0
var dt := 0.05
var max_wall := 240.0
var status_every := 60.0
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
var skip_goal := {}      # "x,z" of a goal that the bot could not approach -> game time until which it is skipped
var prog_goal := ""
var prog_best := 1.0e9
var prog_t := 0.0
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


var summary: Array = []
var fails := 0


func _init() -> void:
	var a: Array = Array(OS.get_cmdline_user_args())
	if a.has("noflora"):        # gdsim cannot call a static function of a loaded kit script: plants are plain obstacles then
		a.erase("noflora")
		WorldRegistry.use_flora_kit = false
		WorldRegistry.reset()
	var ids: Array = []
	var want: String = str(a[0]) if a.size() > 0 else "yellow_turban"
	if want == "all":
		for id in GameData.campaign_ids():
			ids.append(id)
	else:
		ids = want.split(",")
	var modes: PackedStringArray = (str(a[1]) if a.size() > 1 else "immortal").split(",")
	var hero: String = str(a[2]) if a.size() > 2 else ""
	if hero == "-":
		hero = ""
	max_s = float(a[3]) if a.size() > 3 else 1500.0
	dt = float(a[4]) if a.size() > 4 else 0.05
	max_wall = float(a[5]) if a.size() > 5 else 240.0
	status_every = float(a[6]) if a.size() > 6 else 60.0
	for id in ids:
		for m in modes:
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
	skip_goal = {}
	prog_goal = ""
	prog_best = 1.0e9
	prog_t = 0.0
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
	var cfg := {"campaign": cid, "hero": hero, "weapon": 0, "difficulty": "normal", "seed": 7, "no_intro": true}
	if mode == "free":
		cfg["mode"] = "free"      # Free Battle: the Director makes its own objectives from the officers
	core.begin(cfg)
	var guard := 0
	while not core.build_step() and guard < 400:      # BattleCore.setup() would loop forever on a script that does not compile
		guard += 1
		if guard == 3 and (core.nav == null or core.player == null or core.sim == null):
			break
	if core.director == null or core.player == null or core.sim == null or core.nav == null:
		print("BROKEN BUILD: nav/player/sim/director missing after ", guard, " steps (a script does not compile?). Stopping.")
		fails += 1
		summary.append("%-14s %-9s BROKEN BUILD" % [cid, mode])
		print("== ", fails, " failed of ", summary.size())
		quit(3)
		return
	print("")
	print("== autoplay ", cid, " mode=", mode, " hero=", hero, " dt=", dt, " setup ", (Time.get_ticks_msec() - wall0), " ms; warnings: ", core.director.warnings)
	if mode == "immortal" or mode == "free":
		core.player.dmg_in = 0.3
		core.player.hp_floor = 0.25      # a burst can never kill the player in this mode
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
	elif mode == "immortal" or mode == "plain" or mode == "free":
		bot(p)
		if mode != "plain" and core.player.alive() and core.player.hp < 0.5 * core.player.hp_max:
			core.player.hp = core.player.hp_max      # the flow test must not depend on the bot's combat skill
			heals += 1
	if int(t) % 10 == 0 and (hp_log.is_empty() or int(hp_log[-1][0]) != int(t)):
		hp_log.append([int(t), snappedf(100.0 * core.player.hp / core.player.hp_max, 1.0), core.hazards.size(), fire_at(p, 0.0) != Vector2.ZERO])
	core.set_view(p, core.player.forward2())
	var t0 := Time.get_ticks_usec()
	core.tick(dt)
	var ms := float(Time.get_ticks_usec() - t0) * 0.001
	if ms > 15.0:
		print("%7.1f  SLOW TICK %.1f ms  director %.1f ms  (smoothed: think %.1f fighters %.1f sim %.1f)  hazards %d" % [t, ms, float(core.director.tick_last_us) * 0.001, core.perf["think"], core.perf["fighters"], core.perf["sim"], core.hazards.size()])
	max_tick_ms = maxf(max_tick_ms, ms)
	sum_tick_ms += ms
	n_ticks += 1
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
			print("%7.1f  objective active: %s  %s" % [t, id, str(o["text"])])
		if bool(o["done"]) and not seen_done.has(id):
			seen_done[id] = t
			print("%7.1f  OBJECTIVE DONE:   %s" % [t, id])
	if t - last_status >= status_every:
		last_status = t
		var alive_e: int = core.sim.count(1)
		var alive_a: int = core.sim.count(0)
		peak_soldiers = maxi(peak_soldiers, alive_e + alive_a)
		var pp: Vector2 = core.player.pos2()
		var gl: Variant = pick_goal()
		print("%7.1f  status: hp %.0f%% kos %d enemy %d ally %d morale %.2f/%.2f phase %s tick %.1f ms (max %.1f)  at (%.0f,%.0f) goal %s" % [t, 100.0 * core.player.hp / core.player.hp_max, core.kos,
			alive_e, alive_a, core.sim.morale[0], core.sim.morale[1], d.pace_phase, sum_tick_ms / maxf(1.0, float(n_ticks)), max_tick_ms, pp.x, pp.y,
			"none" if gl == null else "(%.0f,%.0f) d=%.0f" % [(gl as Vector2).x, (gl as Vector2).y, pp.distance_to(gl)]])
		if status_every < 45.0:
			print("          bases: ", base_line(), "  officers: ", officer_line())


# ---- the bot -------------------------------------------------------------------------------

func nearest_foe(p: Vector2) -> Array:
	# [position, distance, is_officer]
	var best: Array = [Vector2.ZERO, 1.0e9, false]
	for f in core.fighters:
		if f.team == 1 and f.alive() and f != core.player:
			var d := f.pos2().distance_to(p)
			if d < float(best[1]):
				best = [f.pos2(), d, true]
	if float(best[1]) < 4.5:
		return best        # an officer in reach is the target (a person aims at the officer, not at the soldiers around)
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


## "id:hp%@distance" of the officers (team 1 first), at most 6, for the fights that do not end.
func officer_line() -> String:
	var out: Array = []
	var pp: Vector2 = core.player.pos2()
	for f in core.fighters:
		if f != core.player and f.officer_id != "" and f.alive() and out.size() < 6:
			out.append("%s%s:%.0f%%@%.0f" % ["E" if f.team == 1 else "a", f.officer_id, 100.0 * f.hp / f.hp_max, f.pos2().distance_to(pp)])
	return " ".join(out)


## "id:owner:allies/enemies inside" of every base, for the lose conditions base_lost and defend.
func base_line() -> String:
	var out: Array = []
	for b in core.director.bases:
		var c: Vector2 = b["pos"]
		var r: float = float(b["radius"])
		out.append("%s:%s:%d/%d" % [b["id"], str(b["owner"]).left(1), core.sim.count_in_circle(0, c, r), core.sim.count_in_circle(1, c, r)])
	return " ".join(out)


func obj_done(id: String) -> bool:
	for o in core.director.objectives:
		if str(o["id"]) == id:
			return bool(o["done"])
	return false


## The player's base that a lose condition watches and that enemies are taking now (the bot runs there first), or null.
func defend_goal() -> Variant:
	var best: Variant = null
	var best_d := 1.0e9
	for l in core.campaign.get("lose", []):
		if str(l.get("type", "")) != "base_lost":
			continue
		if l.has("from") and not obj_done(str(l["from"])):
			continue
		if l.has("until") and obj_done(str(l["until"])):
			continue
		for b in core.director.bases:
			if str(b["id"]) != str(l.get("target", "")) or str(b["owner"]) != "player":
				continue
			var c: Vector2 = b["pos"]
			var r: float = float(b["radius"]) + 8.0
			var en: int = core.sim.count_in_circle(1, c, r)
			var al: int = core.sim.count_in_circle(0, c, r)
			if en >= 3 and en > al:
				var d: float = c.distance_to(core.player.pos2())
				if d < best_d:
					best_d = d
					best = c
	return best


## Gives up a goal (for 150 s) when the distance to it did not shrink by 3 m in 40 s while the player stands away from it.
func watch_progress(p: Vector2) -> void:
	if goal_cache == null:
		return
	var gk: String = goal_key(goal_cache)
	var d: float = p.distance_to(goal_cache)
	if gk != prog_goal:
		prog_goal = gk
		prog_best = d
		prog_t = t
		return
	if d < prog_best - 3.0:
		prog_best = d
		prog_t = t
	elif t - prog_t > 40.0 and d > 8.0:
		skip_goal[gk] = t + 150.0
		prog_goal = ""
		goal_t = -100.0


func pick_goal() -> Variant:
	if t - goal_t < 0.5 and goal_cache != null:
		return goal_cache
	goal_t = t
	var st: Dictionary = core.director.hud_state()
	var goal: Variant = defend_goal()
	if goal != null:
		goal_cache = goal
		return goal
	for o in st["objectives"]:
		if bool(o["done"]) or bool(o["failed"]):
			continue
		var opos: Variant = o["pos"]
		if opos == null:
			opos = survive_area_pos(str(o["id"]))      # a survive objective with `area` counts time only while the player stands in the area
		if opos == null:
			continue
		goal = escort_goal(str(o["id"]), capture_pick(str(o["id"]), opos))
		if bool(o["main"]):
			break
	goal_cache = goal
	return goal


func goal_key(p: Vector2) -> String:
	return "%d,%d" % [int(p.x), int(p.y)]


## A capture objective with several bases (any two of four): the nearest base that is not skipped (the bot skips a goal it cannot approach).
func capture_pick(oid: String, dflt: Vector2) -> Vector2:
	if float(skip_goal.get(goal_key(dflt), -1.0)) <= t:
		return dflt      # the marker of the HUD (the Director's choice) first, like a person
	var best: Vector2 = dflt
	var best_d := 1.0e9
	for o in core.director._obj:
		if str(o["id"]) != oid or str(o["type"]) != "capture":
			continue
		for tid in core.director._ids((o["data"] as Dictionary).get("target", [])):
			for b in core.director.bases:
				if str(b["id"]) != str(tid) or str(b["owner"]) == "player":
					continue
				var bp: Vector2 = b["pos"]
				if float(skip_goal.get(goal_key(bp), -1.0)) > t:
					continue
				var d: float = bp.distance_to(core.player.pos2())
				if d < best_d:
					best_d = d
					best = bp
		if best_d < 1.0e8:
			return best
	return dflt


func survive_area_pos(oid: String) -> Variant:
	for o in core.director._obj:
		if str(o["id"]) == oid and str(o["type"]) == "survive" and (o["data"] as Dictionary).has("area"):
			var ar: Dictionary = core.director._area((o["data"] as Dictionary)["area"])
			if bool(ar["ok"]):
				return ar["pos"]
	return null


## An escort waits for the player (wait_player), so the bot walks with the ally: it leads from 8 m ahead of the ally, toward the destination.
func escort_goal(oid: String, dest: Vector2) -> Vector2:
	for o in core.director._obj:
		if str(o["id"]) != oid or str(o["type"]) != "escort":
			continue
		var aid: String = str(o["ally_cur"]) if str(o["ally_cur"]) != "" else str((o["data"] as Dictionary).get("ally", (o["data"] as Dictionary).get("target", "")))
		var f: Fighter = core.fighter_by_id(aid)
		if f != null and f.alive():
			var ap: Vector2 = f.pos2()
			var to := dest - ap
			if to.length() > 10.0:
				return ap + to.normalized() * 8.0
	return dest


func bot(p: Vector2) -> void:
	var foe: Array = nearest_foe(p)
	var move := Vector3.ZERO
	watch_progress(p)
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

func _ms(dict: Dictionary) -> String:
	var out: Array = []
	for k in dict.keys():
		out.append("%s %.1f" % [k, float(dict[k]) * 0.001])
	return ", ".join(out)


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
	print("  director tick: avg ", snappedf(float(d.tick_total_us) * 0.001 / maxf(1.0, float(d.tick_n)), 0.001), " ms, max ", snappedf(float(d.tick_max_us) * 0.001, 0.1), " ms; slowest sim.spawn_wave ", snappedf(float(d.spawn_max_us) * 0.001, 0.1), " ms for ", d.spawn_max_n, " soldiers; slowest parts (ms): ", _ms(d.part_max_us))
	print("  state=", d.state, " reason=", d.reason, " core.done=", core.done, " victory=", core.result.get("victory", null), " rank=", core.result.get("rank", ""))
	print("  kos=", core.kos, " waves=", d.waves_spawned, " peak soldiers=", peak_soldiers, " says=", says, " event kinds=", kinds)
	print("  heals (immortal mode refills hp below 50%): ", heals)
	print("  hp log [t, hp%, hazards, in fire]: ", hp_log)
	print("  objectives not done: ", not_done)
	print("  events not fired (", not_fired.size(), "/", d._ev.size(), "): ", not_fired)
	print("  director warnings: ", d.warnings)
	print("  messages: ", msgs.slice(0, 12))
	var ok := false
	match mode:
		"immortal", "plain", "free":
			ok = d.state == "victory"
		"dead":
			ok = d.state == "defeat" and d.reason == "player_dead"
		"idle":
			ok = core.done or t >= max_s
	print("CHECK ", cid, " ", mode, ": ", "PASS" if ok else "FAIL")
	if not ok:
		fails += 1
	summary.append("%-14s %-5s %s %-9s/%-14s game %6.1f s wall %5.1f s kos %4d heals %d  not done %s  not fired %s" % [cid, mode, "PASS" if ok else "FAIL", d.state, d.reason, t, wall, core.kos, heals, str(not_done), str(not_fired)])
	core = null

extends SceneTree
## (camp-2 copy of camp4_autoplay.gd: the bot also waits for the ally of an active escort objective, so that it plays the escort like a person)
## (camp-4 copy of tests/campaign_autoplay.gd: in mode win the player takes 5% damage and is healed under 40%)
## Plays one campaign headless with the REAL BattleCore (real CrowdSim, NavMap, Director, officers) and a bot player.
## Run (only through tools/godot.sh, 01:00-07:30, one run at a time for the whole team):
##   tools/godot.sh next/game --headless --quit-after 400000 --script res://tests/campaign_autoplay.gd -- <campaign> <mode> [hero] [max_s] [dt] [max_wall_s]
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
var last_pos := Vector2.ZERO
var obj_type := {}
var trace_s := 0.0
var last_trace := -100.0
var home := Vector2.ZERO      # camp-4: with no goal the bot stays near its start (the hold phase)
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


func _init() -> void:
	var a := OS.get_cmdline_user_args()
	cid = a[0] if a.size() > 0 else "yellow_turban"
	mode = a[1] if a.size() > 1 else "win"
	var hero: String = a[2] if a.size() > 2 else ""
	max_s = float(a[3]) if a.size() > 3 else 1500.0
	dt = float(a[4]) if a.size() > 4 else 0.05
	max_wall = float(a[5]) if a.size() > 5 else 240.0
	trace_s = float(a[6]) if a.size() > 6 else 0.0
	var camp: Dictionary = GameData.campaign(cid)
	if camp.is_empty():
		print("autoplay: no campaign ", cid)
		quit(2)
		return
	if hero == "":
		var dh: Array = camp.get("default_heroes", ["zhao_yun"])
		hero = str(dh[0])
	core = BattleCore.new()
	wall0 = Time.get_ticks_msec()
	core.setup({"campaign": cid, "hero": hero, "weapon": 0, "difficulty": "normal", "seed": 7, "no_intro": true})
	print("== autoplay ", cid, " mode=", mode, " hero=", hero, " dt=", dt, " setup ", (Time.get_ticks_msec() - wall0), " ms; warnings: ", core.director.warnings)
	if mode == "win" or mode == "cheat":
		core.player.dmg_in = 0.05
		core.player.dmg_out = 3.0                         # camp-4: flow test, the bot finishes bosses
	for od in camp.get("objectives", []):
		obj_type[str(od["id"])] = str(od["type"])
	last_pos = core.player.pos2()
	home = last_pos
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
	elif mode == "win" or mode == "hard" or mode == "cheat":
		if mode == "cheat":
			# the bot is a poor fighter against bosses: keep every enemy boss officer at 30 % hp (the flow is under test, not the combat)
			for f in core.fighters:
				if f.team == 1 and f.boss and f.alive() and f.hp > 0.3 * f.hp_max:
					f.hp = 0.3 * f.hp_max
		if (mode == "win" or mode == "cheat") and core.player.hp < 0.4 * core.player.hp_max:
			core.player.hp = 0.8 * core.player.hp_max      # camp-4: the flow bot is not a combat test
		bot(p)
	core.set_view(p, core.player.forward2())
	var t0 := Time.get_ticks_usec()
	core.tick(dt)
	var ms := float(Time.get_ticks_usec() - t0) * 0.001
	max_tick_ms = maxf(max_tick_ms, ms)
	sum_tick_ms += ms
	n_ticks += 1
	for e in core.take_events():
		var ty: String = str(e.get("type", ""))
		kinds[ty] = int(kinds.get(ty, 0)) + 1
		if ty == "defeat" or ty == "officer_down":
			var ff: Variant = e.get("f", null)
			print("%7.1f  %s: %s" % [t, ty, str(ff.officer_id) if ff != null and is_instance_valid(ff) else "?"])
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
	if trace_s > 0.0 and t - last_trace >= trace_s:
		last_trace = t
		var line := "    trace t=%d player=(%d,%d) hp=%d%%" % [int(t), int(core.player.pos2().x), int(core.player.pos2().y), int(100.0 * core.player.hp / core.player.hp_max)]
		for f in core.fighters:
			if f != core.player and f.officer_id != "" and f.alive():
				line += "  %s(%d,%d %d%% %s)" % [f.officer_id, int(f.pos2().x), int(f.pos2().y), int(100.0 * f.hp / f.hp_max), str(f.phase)]
		print(line)
	if int(t * 20.0) % 600 == 0 and int(t * 20.0) != last_dbg:
		last_dbg = int(t * 20.0)
		var offs: Array = []
		for f in core.fighters:
			if f != core.player and f.alive() and f.officer_id != "":
				offs.append("%s(t%d hp%d%% %s)" % [f.officer_id, f.team, int(100.0 * f.hp / f.hp_max), str(f.pos2().snapped(Vector2(1, 1)))])
		var gp: Variant = pick_goal()
		if gp != null:
			var pp: Vector2 = core.player.pos2()
			var fk: int = core.nav.field_for(gp as Vector2)
			print("%7.1f  NAV line_clear %s field %d ready %s dir %s free %s" % [t, str(core.nav.line_clear(pp, gp as Vector2)), fk, str(core.nav.field_ready(fk)), str(core.nav.field_dir(fk, pp)), str(core.nav.is_free(pp, 0.45))])
		print("%7.1f  DBG player %s hp %d%% goal %s phase %s; officers %s" % [t, str(core.player.pos2().snapped(Vector2(1, 1))), int(100.0 * core.player.hp / core.player.hp_max), str(gp), str(core.player.phase), str(offs)])
	if t - last_status >= 20.0 and core.fighter_by_id("lady_mi") != null:
		last_status = t
		var lm: Fighter = core.fighter_by_id("lady_mi")
		print("%7.1f  lady_mi hp %d/%d at %s; player at %s; carry %s" % [t, int(lm.hp), int(lm.hp_max), str(lm.pos2()), str(core.player.pos2()), str(core.director.hud_state().get("carry", null))])
	if t - last_status >= 60.0:
		last_status = t
		var alive_e: int = core.sim.count(1)
		var alive_a: int = core.sim.count(0)
		peak_soldiers = maxi(peak_soldiers, alive_e + alive_a)
		print("%7.1f  status: hp %.0f%% kos %d enemy %d ally %d morale %.2f/%.2f phase %s tick %.1f ms (max %.1f)" % [t, 100.0 * core.player.hp / core.player.hp_max, core.kos,
			alive_e, alive_a, core.sim.morale[0], core.sim.morale[1], d.pace_phase, sum_tick_ms / maxf(1.0, float(n_ticks)), max_tick_ms])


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


func pick_goal() -> Variant:
	# camp-2: the nearest open main objective with a marker (a person picks the granary next to him), kept for 20 s
	if t - goal_t < 0.5 and goal_cache != null:
		return goal_cache
	goal_t = t
	var st: Dictionary = core.director.hud_state()
	var p: Vector2 = core.player.pos2()
	var best: Variant = null
	var best_d := 1.0e9
	var any_main := false
	for o in st["objectives"]:
		if bool(o["done"]) or bool(o["failed"]) or o["pos"] == null:
			continue
		var op: Vector2 = o["pos"]
		var d: float = op.distance_to(p)
		if bool(o["main"]):
			any_main = true
			if sticky_pos != null and (sticky_pos as Vector2).distance_to(op) < 1.0 and t - sticky_t < 20.0:
				d -= 1000.0
			if d < best_d:
				best_d = d
				best = op
		elif not any_main and best == null:
			best = op
	if best != null and (sticky_pos == null or (sticky_pos as Vector2).distance_to(best as Vector2) > 1.0):
		sticky_pos = best
		sticky_t = t
	goal_cache = best
	return best


var sticky_pos: Variant = null
var sticky_t := 0.0


var escort_pos := Vector2.ZERO
var last_dbg := -1
var escort_of := {}


func escort_wait(p: Vector2) -> bool:
	# an active escort objective: when the escorted ally is more than 9 m behind, go back to it
	if escort_of.is_empty():
		for od in core.campaign.get("objectives", []):
			if str(od.get("type", "")) == "escort":
				escort_of[str(od["id"])] = str(od.get("ally", od.get("target", "")))
		escort_of["_"] = ""
	for o in core.director.objectives:
		var ally: String = str(escort_of.get(str(o["id"]), ""))
		if ally != "" and bool(o["active"]) and not bool(o["done"]):
			var f: Fighter = core.fighter_by_id(ally)
			if f != null and f.alive():
				escort_pos = f.pos2()
				return escort_pos.distance_to(p) > 9.0
	return false


func bot(p: Vector2) -> void:
	var foe: Array = nearest_foe(p)
	var move := Vector3.ZERO
	var foe_pos: Vector2 = foe[0]
	var foe_d: float = foe[1]
	var goal: Variant = pick_goal()
	var want := Vector2.ZERO
	if foe_d < 3.3:
		want = (foe_pos - p).normalized() * 0.25
	elif escort_wait(p):
		want = (escort_pos - p).normalized() * 0.9
	elif goal != null and p.distance_to(goal) > 2.5:
		# camp-2: a person finds the way at once; the lazily built flow field (starved by the crowd) would stall the bot, so build it now
		if not core.nav.line_clear(p, goal):
			var fk: int = core.nav.field_for(goal)
			var guard := 0
			while not core.nav.field_ready(fk) and guard < 300:
				core.nav.pump(2000)
				guard += 1
		want = core.nav.dir_to(p, goal)
		if want.length() < 0.1:
			want = (goal - p).normalized()
	elif foe_d < 60.0 and p.distance_to(home) < 30.0:
		want = (foe_pos - p).normalized()
	elif foe_d < 60.0 and foe_pos.distance_to(home) < 30.0:
		want = (foe_pos - p).normalized()
	elif p.distance_to(home) > 6.0:
		want = (home - p).normalized() * 0.8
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
	print("  objectives not done: ", not_done)
	print("  events not fired (", not_fired.size(), "/", d._ev.size(), "): ", not_fired)
	print("  director warnings: ", d.warnings)
	print("  messages: ", msgs.slice(0, 12))
	var ok := false
	match mode:
		"win", "hard", "cheat":
			ok = d.state == "victory"
		"dead":
			ok = d.state == "defeat" and d.reason == "player_dead"
		"idle":
			ok = core.done or t >= max_s
	print("CHECK ", cid, " ", mode, ": ", "PASS" if ok else "FAIL")
	quit(0 if ok else 1)

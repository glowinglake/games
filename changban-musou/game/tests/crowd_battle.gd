extends SceneTree
## Measures the REAL BattleCore (real CrowdSim, NavMap, Director, OfficerAI, Fighter) headless. Owner: crowd.
## Run only through tools/godot.sh (01:00-07:30):
##   tools/godot.sh next/game --headless --quit-after 400000 --script res://tests/crowd_battle.gd -- activity <campaign> [difficulty] [secs] [hero]
##   ... -- idle <campaign> [difficulty] [hero] [max_secs] [seed]  time to death of a player who does nothing
##   ... -- hero <hero_id> [secs] [campaign] [difficulty]        a bot plays every move of one hero (task 4)
##   ... -- ttk <campaign> <hero level> [hero] [inv|real]         time to kill of every enemy officer of a campaign, alone in an arena (normal)
## activity: a fighting bot (walks to the nearest enemy, light/light/light/heavy) whose hp is refilled; measures the enemy.

var DT := 1.0 / 60.0
var seed_v := 11                 # battle seed (idle mode: 6th argument)

var core: BattleCore
var t := 0.0
var blows := 0
var blow_dmg := 0.0
var first_close := -1.0
var first_hit := -1.0
var hits_log: Array[float] = []
var hits_dmg: Array[float] = []
var press_i := 0
var press_t := 0.0
var strike_log := {}
var move_hits := {}
var move_kos := {}
var move_started := {}
var cur_move := ""
var last_chain := 0
var last_kos := 0
var lock_t := 0.0
var lock_key := ""
var lock_events: Array = []
var bot_mode := "fight"
var script_t := 0.0
var script_step := 0

func _init() -> void:
	var a := OS.get_cmdline_user_args()
	var mode: String = a[0] if a.size() > 0 else "activity"
	if mode == "activity":
		activity(a[1] if a.size() > 1 else "hefei", a[2] if a.size() > 2 else "normal", float(a[3]) if a.size() > 3 else 120.0, a[4] if a.size() > 4 else "zhao_yun")
	elif mode == "idle":
		if a.size() > 5:
			seed_v = int(a[5])
		idle(a[1] if a.size() > 1 else "hefei", a[2] if a.size() > 2 else "normal", a[3] if a.size() > 3 else "zhao_yun", float(a[4]) if a.size() > 4 else 150.0)
	elif mode == "hero":
		hero_run(a[1] if a.size() > 1 else "zhao_yun", float(a[2]) if a.size() > 2 else 60.0, a[3] if a.size() > 3 else "yellow_turban", a[4] if a.size() > 4 else "normal")
	elif mode == "ttk":
		ttk(a[1] if a.size() > 1 else "changban", int(a[2]) if a.size() > 2 else 1, a[3] if a.size() > 3 else "zhao_yun", a[4] if a.size() > 4 else "inv")
	quit(0)

## Arena for the hero test: the player at (0, 30), enemy soldiers in front, two officers, nobody else. Never ends except by the death of the player.
func arena(n_soldiers: int) -> Dictionary:
	return {"id": "arena", "order": 1, "title": "Arena", "year": 200, "place": "Nowhere", "kingdom": "shu", "default_heroes": ["zhao_yun"],
		"map": {"theme": "plains", "size": [160, 120], "seed": 3, "time": "dusk"}, "start": {"pos": [0, 30], "yaw": 180},
		"soldiers": {"enemy": n_soldiers, "ally": 0, "reserve": 80, "mix": {"spear": 0.55, "sword": 0.25, "archer": 0.1, "captain": 0.1}},
		"bases": [],
		"officers": [
			{"id": "en1", "hero": null, "generic": {"name": "Test Officer", "look": "a", "weapon": "sword"}, "team": "enemy", "pos": [-6, 12], "level": 1.0, "ai": "duelist", "boss": false, "arrive": "start", "lines": {}},
			{"id": "en2", "hero": null, "generic": {"name": "Test Officer 2", "look": "a", "weapon": "spear"}, "team": "enemy", "pos": [8, 8], "level": 1.0, "ai": "charger", "boss": false, "arrive": "start", "lines": {}}],
		"objectives": [{"id": "o1", "text": "Never ends", "type": "kos", "count": 100000, "main": true}],
		"lose": [{"type": "player_dead"}], "events": [], "rewards": {"gold": 1, "xp": 1}, "par": {"time": 300, "kos": 40}}

func make(cid: String, hero: String, diff: String, level := 1, override := {}) -> void:
	core = BattleCore.new()
	core.setup({"campaign": cid, "hero": hero, "weapon": 0, "difficulty": diff, "seed": seed_v, "no_intro": true, "mode": "campaign", "level": level}, override)
	core.player.took_hit.connect(_on_hit)
	core.player.strike_started.connect(_on_strike)

var dbg_o: Fighter = null        # the officer of a ttk run (for `debug` prints)
var max_hit := 0.0               # biggest single hit on the hero in a ttk run
var burst_hit := 0.0             # most damage within 1.5 s in a ttk run
func _on_hit(_f: Fighter, amount: float, _res: String) -> void:
	if amount > 0.0:
		max_hit = maxf(max_hit, amount)
		var sum := amount
		for i in range(hits_log.size() - 1, -1, -1):
			if t - hits_log[i] > 1.5:
				break
			sum += hits_dmg[i]
		burst_hit = maxf(burst_hit, sum)
		hits_dmg.append(amount)
	if amount > 0.0 and dbg_o != null and "debug" in OS.get_cmdline_user_args():
		print("  HIT on hero %.1f (hp now %.0f/%.0f) at t=%.1f res %s; officer move '%s' phase %s" % [amount, _f.hp, _f.hp_max, t, _res, dbg_o.moves.cur, dbg_o.phase])
	if amount > 0.0:
		blows += 1
		blow_dmg += amount
		hits_log.append(t)
		if first_hit < 0.0:
			first_hit = t

func _on_strike(_f: Fighter, move_id: String) -> void:
	cur_move = move_id
	move_started[move_id] = int(move_started.get(move_id, 0)) + 1

# ---------------------------------------------------------------- the fighting bot

func nearest_enemy(pp: Vector2, officers_first := true) -> Array:
	var best_d := 1.0e9
	var best_p := Vector2.ZERO
	var best_f: Fighter = null
	for f in core.fighters:
		if f.team != core.player.team and f.alive():
			var d := f.pos2().distance_to(pp) - (4.0 if officers_first else 0.0)
			if d < best_d:
				best_d = d
				best_p = f.pos2()
				best_f = f
	var i := core.sim.nearest_soldier(1, pp, 140.0)
	if i >= 0:
		var q := core.sim.pos_of(i)
		var d2 := q.distance_to(pp)
		if d2 < best_d:
			best_d = d2
			best_p = q
			best_f = null
	return [best_d, best_p, best_f]

## Average-skill offence: runs at the nearest enemy, light x3, heavy, dodge now and then. Returns the distance to the target.
func fight_bot() -> float:
	var p := core.player
	var pp := p.pos2()
	var tg := nearest_enemy(pp)
	var d: float = tg[0]
	var tp: Vector2 = tg[1]
	if d > 1.0e8:
		core.player_input(Vector3.ZERO, false, false)
		return d
	var dir := (tp - pp)
	var reach := 2.4
	var move := Vector3.ZERO
	if dir.length() > reach:
		var dn := dir.normalized()
		move = Vector3(dn.x, 0.0, dn.y)
	core.player_input(move, false, false)
	if d <= reach + 1.2 and p.can_act():
		if not p.moves.busy():
			p.face_toward(tp)
		press_t -= DT
		if press_t <= 0.0:
			press_t = 0.2
			press_i += 1
			p.press("heavy" if press_i % 4 == 0 else "light")
			if press_i % 11 == 0:
				p.press("dodge")
	return d

# ---------------------------------------------------------------- activity

func activity(cid: String, diff: String, secs: float, hero: String) -> void:
	make(cid, hero, diff)
	var p := core.player
	var frames := int(secs / DT)
	var near_n := 0
	var cat := {"moving": 0, "fighting": 0, "reacting": 0, "idle": 0, "panic_cheer": 0}
	var samples := 0
	var ally_cat := {"moving": 0, "fighting": 0, "reacting": 0, "idle": 0, "panic_cheer": 0}
	var idle_run := {}
	var idle_max := {}
	var off_cat := {}
	var off_samples := {}
	var off_idle_run := {}
	var off_idle_max := {}
	var tick_us := 0
	var tick_worst := 0
	var hitch_log: Array[String] = []
	var kos0 := 0
	for f in frames:
		t += DT
		fight_bot()
		p.hp = p.hp_max
		var t0 := Time.get_ticks_usec()
		core.tick(DT)
		var us := Time.get_ticks_usec() - t0
		tick_us += us
		tick_worst = maxi(tick_worst, us)
		if us > 30000 and hitch_log.size() < 10:
			# a spike: is the machine slow right now? time a fixed loop (about 2 ms on an idle core)
			var c0 := Time.get_ticks_usec()
			var acc := 0
			for q in 100000:
				acc += q
			hitch_log.append("t=%.1fs %.0f ms (calibration loop %.1f ms, idle core about 2-3 ms; tick avg so far %.1f ms)" % [t, float(us) / 1000.0, float(Time.get_ticks_usec() - c0) / 1000.0, float(tick_us) / maxf(t / DT, 1.0) / 1000.0])
		core.take_events()
		if core.done:
			print("  (the battle ended at %.0f s: %s)" % [t, core.director.reason])
			break
		var pp := p.pos2()
		if first_close < 0.0 and f % 6 == 0:
			var d := 1.0e9
			var q: Array = nearest_enemy(pp, false)
			d = q[0]
			if d < 6.0:
				first_close = t
		if f % 6 == 0:
			var sim := core.sim
			for i in sim.n:
				if sim.active[i] == 0 or sim.hp[i] <= 0.0:
					continue
				var pi := sim.pos_of(i)
				if pi.distance_squared_to(pp) > 625.0:
					continue
				var st: int = sim.state[i]
				var spd := sim.vel_of(i).length()
				var c := "idle"
				if st >= CrowdSim.S.WINDUP and st <= CrowdSim.S.RECOVER or st == CrowdSim.S.DRAW or st == CrowdSim.S.SHOOT or st == CrowdSim.S.BLOCK:
					c = "fighting"
				elif st >= CrowdSim.S.HIT and st <= CrowdSim.S.DEAD:
					c = "reacting"
				elif st == CrowdSim.S.PANIC or st == CrowdSim.S.CHEER:
					c = "panic_cheer"
				elif spd >= 0.6:
					c = "moving"
				if sim.team[i] == 1:
					cat[c] += 1
					if first_hit >= 0.0 or first_close >= 0.0:
						if c == "idle":
							idle_run[i] = float(idle_run.get(i, 0.0)) + 0.1
							idle_max[i] = maxf(float(idle_max.get(i, 0.0)), float(idle_run[i]))
						else:
							idle_run[i] = 0.0
				else:
					ally_cat[c] += 1
			samples += 1
			for of in core.fighters:
				if of == p or not of.alive() or of.officer_id == "" or of.pos2().distance_squared_to(pp) > 3600.0 or of.scripted != "":
					continue
				var key := "%s(t%d)" % [of.officer_id, of.team]
				var idle_now := of.phase == "idle" and of.vel2().length() < 0.4
				off_samples[key] = int(off_samples.get(key, 0)) + 1
				if idle_now:
					off_cat[key] = int(off_cat.get(key, 0)) + 1
					off_idle_run[key] = float(off_idle_run.get(key, 0.0)) + 0.1
					off_idle_max[key] = maxf(float(off_idle_max.get(key, 0.0)), float(off_idle_run[key]))
				else:
					off_idle_run[key] = 0.0
	var tot := 0
	var atot := 0
	for k in cat:
		tot += int(cat[k])
		atot += int(ally_cat[k])
	var maxes: Array[float] = []
	for i in idle_max:
		maxes.append(float(idle_max[i]))
	maxes.sort()
	var span := maxf(t - maxf(first_hit, 0.0), 1.0)
	print("== activity %s %s hero %s, %.0f s simulated, sim.n %d ==" % [cid, diff, p.hero_id, t, core.sim.n])
	print("time to first enemy within 6 m: %s; to the first damage on the player: %s" % ["%.1f s" % first_close if first_close >= 0.0 else "never", "%.1f s" % first_hit if first_hit >= 0.0 else "never"])
	if tot > 0:
		print("enemy soldiers within 25 m (mean %.1f per sample): moving %.0f%%, fighting %.0f%%, reacting %.0f%%, panic/cheer %.0f%%, IDLE %.0f%%" % [float(tot) / samples, 100.0 * cat["moving"] / tot, 100.0 * cat["fighting"] / tot, 100.0 * cat["reacting"] / tot, 100.0 * cat["panic_cheer"] / tot, 100.0 * cat["idle"] / tot])
		print("   longest idle streak per soldier after first contact: p95 %.1f s, max %.1f s" % [maxes[int(maxes.size() * 0.95)] if maxes.size() > 0 else 0.0, maxes[maxes.size() - 1] if maxes.size() > 0 else 0.0])
	else:
		print("no enemy soldier within 25 m of the player in this run")
	if atot > 0:
		print("allied soldiers within 25 m (mean %.1f): moving %.0f%%, fighting %.0f%%, reacting %.0f%%, idle %.0f%%" % [float(atot) / samples, 100.0 * ally_cat["moving"] / atot, 100.0 * ally_cat["fighting"] / atot, 100.0 * ally_cat["reacting"] / atot, 100.0 * ally_cat["idle"] / atot])
	print("blows that landed on the player: %d in %.0f s after the first = %.1f per minute (damage with dmg_in %.2f: %.0f, so %.0f per minute)" % [blows, span, float(blows) * 60.0 / span, p.dmg_in, blow_dmg, blow_dmg * 60.0 / span])
	for k in off_samples:
		var n_s: int = off_samples[k]
		print("officer %s: within 60 m of the player for %.0f s, idle %.0f%% of it, longest idle streak %.1f s" % [k, n_s * 0.1, 100.0 * float(off_cat.get(k, 0)) / n_s, float(off_idle_max.get(k, 0.0))])
	if not hitch_log.is_empty():
		print("hitches over 30 ms: %s" % [hitch_log])
	print("player kos %d, officers down %d; BattleCore.tick avg %.2f ms, worst %.2f ms; enemy soldiers left %d, allies %d" % [core.kos, core.officer_kos, float(tick_us) / maxf(t / DT, 1.0) / 1000.0, float(tick_worst) / 1000.0, core.sim.count(1), core.sim.count(0)])

# ---------------------------------------------------------------- idle player

func idle(cid: String, diff: String, hero: String, max_s: float) -> void:
	make(cid, hero, diff)
	var p := core.player
	var frames := int(max_s / DT)
	var death := -1.0
	for f in frames:
		t += DT
		core.player_input(Vector3.ZERO, false, false)
		core.tick(DT)
		core.take_events()
		if not p.alive() and death < 0.0:
			death = t
			break
		if core.done:
			break
	print("== idle %s %s hero %s level 1 (hp_max %.0f, dmg_in %.2f) ==" % [cid, diff, p.hero_id, p.hp_max, p.dmg_in])
	print("first damage at %s, player dead at %s, blows landed %d (damage %.0f), battle %s at %.1f s (%s), enemy left %d, allies left %d, hp %.0f/%.0f" % ["%.1f s" % first_hit if first_hit >= 0.0 else "never", "%.1f s" % death if death >= 0.0 else "not within %.0f s" % max_s, blows, blow_dmg, "ended" if core.done else "still running", t, str(core.director.reason), core.sim.count(1), core.sim.count(0), p.hp, p.hp_max])
	if death >= 0.0 and first_hit >= 0.0:
		print("time from first damage to death: %.1f s; blows that landed per minute in that time: %.0f" % [death - first_hit, float(blows) * 60.0 / maxf(death - first_hit, 1.0)])
	elif first_hit >= 0.0:
		print("blows that landed per minute from the first damage to the end: %.0f" % (float(blows) * 60.0 / maxf(t - first_hit, 1.0)))

# ---------------------------------------------------------------- hero bot (task 4)

## Plans of keys. The bot plays them in turn and waits for each effect (a chained move, a jump, a dodge, the musou) before the next key.
const PLANS := [
	["heavy"], ["light", "heavy"], ["light", "light", "heavy"], ["light", "light", "light", "heavy"], ["light", "light", "light", "light", "heavy"],
	["light", "light", "light", "light", "light"], ["light", "light", "light", "light", "light", "light"], ["jump", "air_light"], ["jump", "air_heavy"], ["dodge", "light"], ["dodge", "heavy"],
	["sprint"], ["charge"], ["musou"]]

var plan_i := 0
var plan_k := 0
var pk_state := 0              # 0 press the key, 1 wait for its effect, 2 settle until free
var pk_wait := 0.0
var pk_starts := 0
var settle_t := 0.0
var musou_t := 0.0
var plan_log := {}             # plan name -> [times played, times a key had no effect]
var plan_skip := {}
var charge_hold := false
var charge_n := 0
var charge_goal := 1.0
var charge_t := 0.0
var sprint_made := [0, 0]      # [heavy while sprinting started DA, started something else]

func expected_move(plan: Array) -> String:
	var n_l := 0
	for k in plan:
		if k == "light":
			n_l += 1
	var last: String = plan[plan.size() - 1]
	if plan[0] == "sprint":
		return "DA"
	if plan[0] == "charge":
		return "H1"
	if last == "heavy" and plan[0] != "dodge":
		return "H%d" % (n_l + 1)
	if last == "light":
		return "L%d" % n_l if plan[0] == "light" else "DA"
	if last == "air_light":
		return "JL"
	if last == "air_heavy":
		return "JH"
	if plan[0] == "dodge" or plan[0] == "sprint":
		return "DA"
	if plan[0] == "charge":
		return "H1"
	return "MU"

func plan_name(plan: Array) -> String:
	return "+".join(plan)

func hero_run(hero: String, secs: float, cid: String, diff: String) -> void:
	DT = 1.0 / 30.0
	make("arena", hero, diff, 1, arena(80))
	var p := core.player
	p.dmg_in = 0.15
	var frames := int(secs / DT)
	var states := {}
	var worst_lock := 0.0
	var last_key := ""
	var key_t := 0.0
	var inv := "inv" in OS.get_cmdline_user_args()
	for f in frames:
		t += DT
		hero_bot_step(p)
		if inv:
			p.grant_invulnerable(0.5)      # pass B: nothing interrupts the moves, so that every move is played and measured
		if "debug" in OS.get_cmdline_user_args() and f % 60 == 0:
			var q: Array = nearest_enemy(p.pos2())
			print("  t=%.0f plan %d key %d pk_state %d wait %.1f | state %d phase %s move '%s' t %.2f airborne %s hp %.0f | nearest enemy %.1f m, enemies %d" % [t, plan_i, plan_k, pk_state, pk_wait, p.state, p.phase, p.moves.cur, p.moves.t, p.airborne(), p.hp, float(q[0]), core.sim.count(1)])
		var chain0 := core.chain
		var kos0 := core.kos
		p.hp = maxf(p.hp, p.hp_max * 0.5)
		core.tick(DT)
		core.take_events()
		var m := cur_move
		if core.chain > chain0:
			move_hits[m] = int(move_hits.get(m, 0)) + (core.chain - chain0)
		if core.kos > kos0:
			move_kos[m] = int(move_kos.get(m, 0)) + (core.kos - kos0)
		states[p.phase] = float(states.get(p.phase, 0.0)) + DT
		# locked: the same phase, move and move time for more than 3 s while the world runs
		var key := "%s|%s|%.3f|%d" % [p.phase, p.move_id, p.move_t, int(core.stopped())]
		if key == last_key and not core.stopped() and p.phase != "idle" and p.phase != "run" and p.phase != "guard":
			key_t += DT
			if key_t > 2.5 and key_t < 2.5 + DT * 1.5:
				lock_events.append("t=%.1f phase %s move %s t=%.2f state %d" % [t, p.phase, p.move_id, p.move_t, p.state])
			worst_lock = maxf(worst_lock, key_t)
		else:
			key_t = 0.0
			last_key = key
		if core.done:
			break
	var mins := maxf(t / 60.0, 0.01)
	print("== hero %s in the arena (80 soldiers, 2 officers), %.0f s, dt %.3f%s ==" % [hero, t, DT, ", invulnerable (pass B)" if inv else ""])
	var ids := (p.data.get("moves", {}) as Dictionary).keys()
	ids.sort()
	var never := []
	var line := ""
	for id in ids:
		var st := int(move_started.get(id, 0))
		var hits := int(move_hits.get(id, 0))
		var kos := int(move_kos.get(id, 0))
		line += "%s %d/%d/%d  " % [id, st, hits, kos]
		if st == 0:
			never.append(str(id) + " (never started)")
		elif hits == 0:
			never.append(str(id) + " (started %dx, no hit)" % st)
	print("moves  started/things-hit/kos:  %s" % line)
	print("never used or never hit: %s" % [never])
	var plans := ""
	for k in plan_log:
		plans += "%s x%d (key without effect %d)  " % [k, int(plan_log[k][0]), int(plan_log[k][1])]
	print("plans played: %s; skipped (hero has no such move): %s" % [plans, plan_skip.keys()])
	print("heavy while sprinting (da_run %s): started DA %d times, started another move %d times" % [p.data.get("da_run", false), sprint_made[0], sprint_made[1]])
	print("kos %d = %.1f per minute, officers down %d, best chain %d, damage taken %.0f, hp now %.0f, phases (s) %s" % [core.kos, float(core.kos) / mins, core.officer_kos, core.best_chain, core.damage_taken, p.hp, states])
	print("locked: longest unchanged state %.1f s, events %s" % [worst_lock, lock_events])

func hero_bot_step(p: Fighter) -> void:
	var pp := p.pos2()
	var tg := nearest_enemy(pp)
	var d: float = tg[0]
	var tp: Vector2 = tg[1]
	var move := Vector3.ZERO
	var musou_held := false
	var plan: Array = PLANS[plan_i % PLANS.size()]
	var pname := plan_name(plan)
	var exp_id := expected_move(plan)
	if (not p.moves.has(exp_id) or (plan[0] == "sprint" and not bool(p.data.get("da_run", false))) or (plan[0] == "charge" and (p.moves.move("H1").get("charge", {}) as Dictionary).is_empty())) and pk_state == 0 and plan_k == 0:
		plan_skip[pname + " -> " + exp_id] = true
		plan_i += 1
		core.player_input(Vector3.ZERO, false, false)
		return
	if pk_state == 0:
		var key: String = plan[plan_k]
		var ready := false
		if plan_k == 0 and key == "sprint":
			# run away from the enemies for a second so that the real sprint timer of the fighter fills
			if d < 1.0e8:
				var away: Vector2 = (pp - tp).normalized()
				move = Vector3(away.x, 0.0, away.y)
			ready = p.state == Fighter.St.FREE and not p.moves.busy() and not p.airborne() and p._sprint_t >= 0.7
		elif plan_k == 0:
			if d < 1.0e8 and d > 2.2:
				var dn: Vector2 = (tp - pp).normalized()
				move = Vector3(dn.x, 0.0, dn.y)
			elif p.state == Fighter.St.FREE and not p.moves.busy() and not p.airborne():
				ready = true
				if d < 1.0e8:
					p.face_toward(tp)
			if key == "musou":
				p.gauge = 100.0
			if key == "sprint":
				ready = ready and p._sprint_t >= 0.7
		elif key == "light" or key == "heavy":
			ready = (p.state == Fighter.St.MOVE and p.moves.t >= 0.08) or (p.state == Fighter.St.DODGE and p.st_t >= 0.11)
		elif key == "air_light" or key == "air_heavy":
			ready = p.airborne() and p.position.y > 0.4
		if plan_k > 0:
			# the chain is gone (a hit cancelled it, the move ended): give up after a short while
			if p.state != Fighter.St.MOVE and p.state != Fighter.St.DODGE and not ready:
				pk_wait += DT
				if pk_wait > 0.6 or (key == "air_light" or key == "air_heavy") and pk_wait > 2.0:
					var rec2: Array = plan_log.get(pname, [0, 0])
					plan_log[pname] = [int(rec2[0]) + 1, int(rec2[1]) + 1]
					pk_state = 2
					settle_t = 0.0
					pk_wait = 0.0
			else:
				pk_wait = 0.0
		if ready:
			match key:
				"light", "air_light":
					p.press("light")
				"heavy", "air_heavy", "sprint":
					p.press("heavy")
				"charge":
					p.press("heavy")
					charge_hold = true
					charge_t = 0.0
					var st_list: Array = (p.moves.move("H1").get("charge", {}) as Dictionary).get("stages", [])
					charge_goal = float(st_list[charge_n % st_list.size()]) + 0.15 if st_list.size() > 0 else 1.0     # release at stage 1, 2, 3, 1, ...
					charge_n += 1
				"jump":
					p.press("jump")
				"dodge":
					p.press("dodge")
				"musou":
					p.press("musou")
			pk_state = 1
			pk_wait = 0.0
			pk_starts = p.moves.starts
	elif pk_state == 1:
		var key2: String = plan[plan_k]
		pk_wait += DT
		var seen := false
		match key2:
			"light", "heavy", "air_light", "air_heavy", "sprint", "charge":
				seen = p.moves.starts > pk_starts
				if seen and key2 == "sprint":
					sprint_made[0 if p.moves.cur == "DA" else 1] += 1
			"jump":
				seen = p.airborne()
			"dodge":
				seen = p.state == Fighter.St.DODGE
			"musou":
				seen = p.in_musou()
		if seen:
			plan_k += 1
			if plan_k >= plan.size():
				pk_state = 2
				settle_t = 0.0
				plan_log[pname] = [int(plan_log.get(pname, [0, 0])[0]) + 1, int(plan_log.get(pname, [0, 0])[1])]
			else:
				pk_state = 0
		elif pk_wait > 2.5 or (plan_k >= 2 and not p.moves.busy() and p.state == Fighter.St.FREE and pk_wait > 0.5):
			var rec: Array = plan_log.get(pname, [0, 0])
			plan_log[pname] = [int(rec[0]) + 1, int(rec[1]) + (1 if pk_wait > 2.5 else 0)]
			pk_state = 2
			settle_t = 0.0
	else:
		settle_t += DT
		if (not p.moves.busy() and p.state == Fighter.St.FREE and not p.airborne() and settle_t > 0.2) or settle_t > 4.0:
			plan_i += 1
			plan_k = 0
			pk_state = 0
	if charge_hold:
		charge_t += DT
		if charge_t > charge_goal or charge_t > 3.5:
			charge_hold = false
	p.heavy_held = charge_hold
	if p.in_musou() and p.moves.cur == "MU":
		musou_t += DT
		musou_held = musou_t < 1.6
	elif not p.in_musou():
		musou_t = 0.0
	core.player_input(move, false, musou_held)

# ---------------------------------------------------------------- time to kill of officers (task 5)

## Every enemy officer of the campaign alone in the arena, 20 m from the hero. The bot is the fighting bot of `activity`.
## inv: the hero is invulnerable (pure offence, nothing interrupts the bot); real: the hero takes the hits (hp refilled to stay alive).
## Prints one TTK line per officer: time until hp <= hp_floor ("floor", same as death if the officer has no floor) and until death.
func ttk(cid: String, level: int, hero: String, kind: String) -> void:
	DT = 1.0 / 30.0
	var camp := GameData.campaign(cid)
	for def in camp.get("officers", []):
		var team := str(def.get("team", "enemy"))
		if team != "enemy" and team != "1":
			continue
		var d: Dictionary = (def as Dictionary).duplicate(true)
		for k in ["shield", "elevation", "goal", "captain_of", "defeat_style", "min_hp_pct"]:
			d.erase(k)
		d["pos"] = [0.0, 10.0]
		d["arrive"] = "start"
		d["team"] = "enemy"
		var ov := arena(0)
		ov["officers"] = [d]
		blows = 0
		blow_dmg = 0.0
		first_hit = -1.0
		max_hit = 0.0
		burst_hit = 0.0
		hits_log.clear()
		hits_dmg.clear()
		t = 0.0
		make("arena", hero, "normal", level, ov)
		var p := core.player
		var o: Fighter = null
		for f in core.fighters:
			if f.officer_id == str(d["id"]):
				o = f
		if o == null:
			print("TTK|%s|%s|ERROR no officer" % [cid, d["id"]])
			continue
		dbg_o = o
		var floor_hp: float = o.hp_max * float(d.get("hp_floor", 0.0)) + 0.5
		var t_floor := -1.0
		var t_dead := -1.0
		var t_cap := 240.0
		var dealt_t := 0.0
		var hp_prev := o.hp
		while t < t_cap and core.player.alive():
			t += DT
			fight_bot()
			if kind == "inv":
				p.grant_invulnerable(0.5)
			p.hp = maxf(p.hp, p.hp_max * 0.5)
			core.tick(DT)
			core.take_events()
			if "debug" in OS.get_cmdline_user_args() and int(t * 30.0 + 0.5) % 150 == 0:
				print("  t=%.0f dist %.1f | hero state %d phase %s move '%s' hp %.0f dmg_taken %.0f blows %d | officer state %d phase %s move '%s' hp %.0f%% pos (%.0f,%.0f)" % [t, p.pos2().distance_to(o.pos2()), p.state, p.phase, p.moves.cur, p.hp, core.damage_taken, blows, o.state, o.phase, o.moves.cur, 100.0 * o.hp / o.hp_max, o.pos2().x, o.pos2().y])
			if o.hp < hp_prev - 0.01:
				dealt_t = t
			hp_prev = o.hp
			if t_floor < 0.0 and o.hp <= floor_hp:
				t_floor = t
			if not o.alive():
				t_dead = t
				break
			if t_floor >= 0.0 and float(d.get("hp_floor", 0.0)) > 0.0 and t > t_floor + 5.0:
				break       # the officer cannot die: stop 5 s after the floor
		print("TTK|%s|%s|%s|%s|%d|%s|%.1f|%.1f|%.1f|%.1f|%.2f|%d|%.0f|%.0f|%.0f" % [cid, d["id"], "boss" if bool(d.get("boss", false)) else "off", str(d.get("ai", "?")), level, kind, o.hp_max, t_floor, t_dead, o.hp / o.hp_max, float(d.get("level", 1.0)), blows, max_hit, burst_hit, p.hp_max])

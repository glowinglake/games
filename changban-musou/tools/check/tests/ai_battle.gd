extends RefCounted
## ai lead: full battles on BattleCore (real Fighter, Director, OfficerAI, CrowdSim, NavMap) with a scripted player of a given skill.
##   python3 tools/check/gdsim.py tools/check/tests/ai_battle.gd
## Prints, per difficulty and skill: survival, hp, K.O. per minute, attacks and hits per minute, time without a threat, idle and stuck soldiers,
## Director phases. The bot plays like a person: it sees a soldier's wind-up after its reaction time and dodges or guards with some chance.

const DT := 1.0 / 60.0
const SECS := 240.0

class SkillBot extends RefCounted:
	var core: BattleCore = null
	var rng := RandomNumberGenerator.new()
	var react := 0.38
	var p_def := 0.5
	var p_dodge := 0.6
	var t := 0.0
	var next_attack := 1.0
	var step := 0
	var dodge_cd := 0.0
	var guard_until := 0.0
	var musou_until := 0.0
	var seen := {}              # soldier -> windup start (time)
	var plan := []              # [{"at": time, "kind": "dodge"|"guard", "dir": Vector2}]
	var dodges := 0
	var guards := 0
	var presses := 0
	var late := 0
	var evade_until := 0.0
	var evade_from := Vector2.ZERO
	var volleys_seen := 0
	var volleys_left := 0
	const PLAN := ["light", "light", "light", "light", "heavy", "light", "light", "heavy", "light", "light", "light", "heavy"]

	func volley(c: Vector2, r: float, delay: float) -> void:
		volleys_seen += 1
		var me := core.player.pos2()
		if me.distance_to(c) < r + 1.2 and rng.randf() < minf(p_def + 0.35, 0.95):
			evade_until = t + minf(delay + 0.1, 1.6)
			evade_from = c
			volleys_left += 1

	func think(dt: float) -> void:
		var p := core.player
		if p == null or not p.alive():
			return
		t += dt
		dodge_cd = maxf(0.0, dodge_cd - dt)
		var sim := core.sim
		var me := p.pos2()
		var pidx := core.fighters.find(p)
		# 1. look at the soldiers that wind up against the player
		var near_att := Vector2.ZERO
		for i in sim.n:
			if sim.active[i] == 0:
				continue
			var st: int = sim.state[i]
			if (st == CrowdSim.S.WINDUP or st == CrowdSim.S.DRAW) and sim.team[i] == 1 and sim.tgt[i] == pidx:
				var start := t - sim.timer[i]
				if sim.timer[i] > 0.2 or (seen.has(i) and absf(float(seen[i]) - start) < 0.1):
					pass
				if seen.has(i) and absf(float(seen[i]) - start) < 0.12:
					continue
				seen[i] = start
				var d := Vector2(sim.px[i], sim.pz[i]) - me
				if d.length() > 9.0 or st == CrowdSim.S.DRAW and sim.act[i] == 1:
					continue
				var left := sim.dur[i] - sim.timer[i] + 0.07
				var delay := react * rng.randf_range(0.8, 1.25)
				if rng.randf() < p_def:
					var at := t + maxf(delay - sim.timer[i], 0.0)
					if at + 0.12 < t + left:
						var kind := "dodge" if rng.randf() < p_dodge else "guard"
						plan.append({"at": maxf(at, t + left - (0.16 if kind == "dodge" else 0.32)), "kind": kind, "dir": d.normalized()})
					else:
						late += 1
		# 2. act on the plan
		var guard := t < guard_until
		var k := 0
		while k < plan.size():
			var pl: Dictionary = plan[k]
			if t >= float(pl["at"]):
				plan.remove_at(k)
				if pl["kind"] == "dodge" and dodge_cd <= 0.0 and not p.in_musou():
					var away: Vector2 = -(pl["dir"] as Vector2).orthogonal() if rng.randf() < 0.5 else (pl["dir"] as Vector2).orthogonal()
					core.player_input(Vector3(away.x, 0.0, away.y), false, false)
					p.press("dodge")
					dodge_cd = 0.8
					dodges += 1
				elif pl["kind"] == "guard":
					guard_until = t + 0.55
					guard = true
					guards += 1
			else:
				k += 1
		# 3. offence
		var si := sim.nearest_soldier(1, me, 70.0)
		var move := Vector3.ZERO
		var to := Vector2.ZERO
		var has_target := false
		var foe := nearest_officer(me, 18.0)
		if foe != null:
			to = foe.pos2() - me
			has_target = true
		elif si >= 0:
			to = sim.pos_of(si) - me
			has_target = true
		var close := 2.4 if foe != null else 1.9
		if has_target and to.length() > close:
			move = Vector3(to.x, 0.0, to.y).normalized()
		elif not has_target:
			var goal := Vector2.ZERO - me
			if goal.length() > 4.0:
				move = Vector3(goal.x, 0.0, goal.y).normalized()
		if guard:
			move *= 0.4
		if t < evade_until:
			var away := me - evade_from
			away = away.normalized() if away.length() > 0.1 else Vector2(1.0, 0.0)
			move = Vector3(away.x, 0.0, away.y)
		var musou_held := t < musou_until
		if p.gauge >= 100.0 and not p.in_musou() and (sim.count_in_circle(1, me, 8.0) >= 5 or (foe != null and to.length() < 6.0)):
			p.press("musou")
			musou_until = t + 2.3
			musou_held = true
		if has_target and to.length() < close + 1.2 and t >= next_attack and not guard and not p.in_musou() and p.can_act():
			p.press(str(PLAN[step % PLAN.size()]))
			step += 1
			presses += 1
			next_attack = t + (0.26 + rng.randf() * 0.1 if step % PLAN.size() != 0 else 0.8)
		core.player_input(move, guard, musou_held)

	func nearest_officer(me: Vector2, r: float) -> Fighter:
		var best: Fighter = null
		var bd := r
		for f in core.fighters:
			if f.team == core.player.team or not f.alive():
				continue
			var d := f.pos2().distance_to(me)
			if d < bd:
				bd = d
				best = f
		return best

func campaign() -> Dictionary:
	return {"id": "test", "order": 1, "title": "Test", "year": 200, "place": "Nowhere", "kingdom": "shu", "default_heroes": ["zhao_yun"],
		"map": {"theme": "plains", "size": [240, 200], "seed": 3, "time": "dusk",
			"nav": {"bounds": [-120.0, -100.0, 120.0, 100.0], "circles": [[30.0, -20.0, 2.5], [-40.0, 10.0, 3.0], [10.0, 40.0, 2.0], [-70.0, -50.0, 3.0]], "segments": [[-60.0, -35.0, -20.0, -35.0, 1.0]]}},
		"start": {"pos": [0, 40], "yaw": 180},
		"soldiers": {"enemy": 220, "ally": 50, "reserve": 150, "mix": {"spear": 0.5, "sword": 0.27, "archer": 0.13, "captain": 0.1}},
		"bases": [], "officers": [],
		"objectives": [{"id": "o1", "text": "Fight on", "type": "kos", "count": 100000, "main": true}],
		"lose": [{"type": "player_dead"}], "events": [],
		"rewards": {"gold": 300, "xp": 200}, "par": {"time": 300, "kos": 40}}

var rows: Array = []

const SEEDS := [5, 6, 7]
var results: Array = []

func run() -> int:
	for cfg in [["normal", "average"], ["normal", "careless"], ["nightmare", "average"], ["nightmare", "careless"]]:
		for sd in SEEDS:
			run_one(str(cfg[0]), str(cfg[1]), int(sd))
	print("")
	print("MEANS over %d seeds (survived = share of runs alive at the end; time = mean seconds survived)" % SEEDS.size())
	print("%-22s %9s %8s %7s %7s %7s %7s %7s %8s %9s %8s" % ["case", "survived", "time", "KO/min", "atk/min", "hit/min", "dmg/min", "nothr%", "nothr.mx", "crowdgap%", "cgap.mx"])
	var keys := []
	for r in results:
		if not keys.has(r["label"]):
			keys.append(r["label"])
	for k in keys:
		var n := 0.0
		var acc := {"alive": 0.0, "time": 0.0, "ko": 0.0, "atk": 0.0, "hit": 0.0, "dmg": 0.0, "nothr": 0.0, "mx": 0.0, "cgap": 0.0, "cfrac": 0.0}
		for r in results:
			if r["label"] == k:
				n += 1.0
				for key in acc:
					acc[key] += float(r[key])
		print("%-22s %8.0f%% %7.0fs %7.1f %7.1f %7.1f %7.1f %7.0f %8.1f %9.1f %8.1f" % [k, 100.0 * acc["alive"] / n, acc["time"] / n, acc["ko"] / n, acc["atk"] / n, acc["hit"] / n, acc["dmg"] / n, acc["nothr"] / n, acc["mx"] / n, acc["cfrac"] / n, acc["cgap"] / n])
	print("")
	print("%-22s %9s %7s %7s %7s %7s %7s %7s %8s %8s %7s %7s" % ["case", "survived", "hp end", "KO/min", "atk/min", "hit/min", "dmg/min", "nothr%", "nothr.mx", "move%", "stuck", "idle>2"])
	for r in rows:
		print(r)
	return 0

func run_one(difficulty: String, skill: String, seed_v: int) -> void:
	var core := BattleCore.new()
	core.setup({"campaign": "test", "hero": "zhao_yun", "weapon": 0, "difficulty": difficulty, "seed": seed_v, "no_intro": true, "mode": "free"}, campaign())
	var bot := SkillBot.new()
	bot.core = core
	bot.rng.seed = 17 + seed_v
	if skill == "careless":
		bot.react = 0.5
		bot.p_def = 0.1
	elif skill == "good":
		bot.react = 0.25
		bot.p_def = 0.85
	var sim := core.sim
	var t := 0.0
	var hits := 0
	var dmg := 0.0
	var kos_min := PackedInt32Array()
	var last_kos := 0
	var phases := {}
	var winds := 0
	var prev_state := PackedByteArray()
	prev_state.resize(sim.n)
	var idle_run := {}
	var idle_bad := {}
	var ref_pos := {}
	var ref_t := {}
	var stuck_n := 0
	var stuck_bad := 0
	var hp_samples := []
	var frames := int(SECS / DT)
	var pidx := core.fighters.find(core.player)
	var step_us := 0
	sim.stats_reset()
	for f in frames:
		if core.done or not core.player.alive():
			break
		t += DT
		var t0 := Time.get_ticks_usec()
		var fwd := core.player.forward2()
		core.set_view(core.player.pos2() - fwd * 7.0, fwd)
		bot.think(DT)
		core.tick(DT)
		step_us += Time.get_ticks_usec() - t0
		for e in core.take_events():
			var ty := str(e["type"])
			if ty == "volley" and str(e.get("phase", "")) == "warn":
				bot.volley(e["pos"], float(e["radius"]), float(e["delay"]))
			if ty == "hurt":
				hits += 1
				dmg += float(e.get("amount", 0.0))
		# windup starts against the player
		if f % 2 == 0:
			for i in sim.n:
				var st: int = sim.state[i]
				if sim.active[i] == 1 and sim.team[i] == 1 and (st == CrowdSim.S.WINDUP or st == CrowdSim.S.DRAW) and prev_state[i] != st and sim.tgt[i] == pidx:
					winds += 1
				prev_state[i] = st
		if f % 60 == 0:
			hp_samples.append(core.player.hp)
			var me := core.player.pos2()
			var cur := {}
			for i in sim.n:
				if sim.active[i] == 0 or sim.team[i] != 1 or sim.hp[i] <= 0.0:
					continue
				var dx := sim.px[i] - me.x
				var dz := sim.pz[i] - me.y
				if dx * dx + dz * dz > 256.0:
					continue
				var key := str(i)
				cur[key] = true
				var st2: int = sim.state[i]
				var ok := st2 == CrowdSim.S.IDLE or st2 == CrowdSim.S.MOVE or st2 == CrowdSim.S.ENGAGE
				var sp := sim.speed_of(i)
				if ok and sp < 0.4:
					idle_run[key] = float(idle_run.get(key, 0.0)) + 1.0
					if float(idle_run[key]) > 2.0:
						idle_bad[key] = true
				else:
					idle_run[key] = 0.0
				if ok and sp > 1.0:
					if not ref_pos.has(key):
						ref_pos[key] = Vector2(sim.px[i], sim.pz[i])
						ref_t[key] = t
					elif t - float(ref_t[key]) >= 2.0:
						stuck_n += 1
						if Vector2(sim.px[i], sim.pz[i]).distance_to(ref_pos[key]) < 0.4:
							stuck_bad += 1
						ref_pos[key] = Vector2(sim.px[i], sim.pz[i])
						ref_t[key] = t
				else:
					ref_pos.erase(key)
			for k2 in idle_run.keys():
				if not cur.has(k2):
					idle_run.erase(k2)
		if f % 3600 == 3599:
			kos_min.append(core.kos - last_kos)
			last_kos = core.kos
	var mins := maxf(t, 1.0) / 60.0
	var st := sim.stats()
	var thr_total := float(st.get("samples", 1))
	var nothr := 100.0 * float(st.get("no_threat_time", 0.0)) / maxf(t, 1.0)
	var moving := 100.0 * float(st.get("near_moving", 0)) / maxf(float(st.get("near_samples", 1)), 1.0)
	var dead := not core.player.alive()
	var label := "%s %s" % [difficulty, skill]
	var row := "%-22s %8.0fs %7.0f %7.1f %7.1f %7.1f %7.1f %7.0f %8.1f %8.0f %6.1f%% %7d" % [label, t, maxf(core.player.hp, 0.0), float(core.kos) / mins, float(winds) / mins,
		float(hits) / mins, core.damage_taken / mins, nothr, float(st.get("no_threat_max", 0.0)), moving, 100.0 * float(stuck_bad) / maxf(stuck_n, 1), idle_bad.size()]
	results.append({"label": label, "alive": 0.0 if dead else 1.0, "time": t, "ko": float(core.kos) / mins, "atk": float(winds) / mins, "hit": float(hits) / mins,
		"dmg": core.damage_taken / mins, "nothr": nothr, "mx": float(st.get("no_threat_max", 0.0)), "cgap": float(st.get("crowd_gap_max", 0.0)),
		"cfrac": 100.0 * float(st.get("crowd_gap_time", 0.0)) / maxf(float(st.get("crowd_time", 0.0)), 1.0)})
	rows.append(row + (" DEAD" if dead else ""))
	print(rows[rows.size() - 1])
	print("   kos/min series %s  hp series %s" % [kos_min, hp_samples.slice(0, hp_samples.size(), 20)])
	print("   bot: dodges %d guards %d too late %d presses %d volleys %d/%d left; director: %s; sim alive %d/%d; crowd gap max %.1f s, total %.0f s of %.0f s with a crowd" % [bot.dodges, bot.guards, bot.late, bot.presses,
		bot.volleys_seen, bot.volleys_left, director_line(core), sim.count(0), sim.count(1), float(st.get("crowd_gap_max", 0.0)), float(st.get("crowd_gap_time", 0.0)), float(st.get("crowd_time", 0.0))])

func director_line(core: BattleCore) -> String:
	var d := core.director
	var s := "waves %d soldiers %d" % [d.waves_spawned, d.wave_soldiers]
	return s

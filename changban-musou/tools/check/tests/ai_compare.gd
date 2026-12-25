extends RefCounted
## ai lead: old CrowdSim against the new one, same scripted player, same numbers.
##   python3 tools/check/gdsim.py tools/check/tests/ai_compare.gd            (all four difficulties, 150 s each, about 4 min)
## The player is a script: it runs at the nearest soldier, chains light and heavy blows, uses musou, and reacts to wind-ups
## (reaction time, chance to dodge or guard). Damage rules follow Fighter: a hit starts a reaction of 0.42 s and 0.45 s of grace.
## Both sims get the same player, so the table compares the soldiers, not the player.

const DT := 1.0 / 60.0
const SECS := 150.0
const SKIP := 20.0                 # seconds of the first contact that are not measured

class World extends RefCounted:
	## adapter: the common view of one sim
	var kind := "new"
	var sim: CrowdSim = null
	var old: OldCrowdSim = null
	var nav: NavMap = null
	var pl: Bot = null
	var pending: Array = []        # threats: {"t": absolute time the blow lands, "dmg": float, "vol": Vector3 (x, z, r) or null}
	var landed: Array = []         # {"dmg"}
	var windups := 0
	var shots := 0
	var n_melee := 0
	var n_warn := 0
	var n_draw := 0
	var n_strike := 0
	var old_state := PackedInt32Array()
	var now := 0.0
	var next_id := 0

	func setup_new(difficulty: String, seed_v: int) -> void:
		kind = "new"
		nav = NavMap.new()
		nav.build({"size": [240.0, 200.0]}, {"bounds": [-120.0, -100.0, 120.0, 100.0], "circles": [[30.0, -20.0, 2.5], [-40.0, 10.0, 3.0], [10.0, 40.0, 2.0]],
			"segments": [[-60.0, -35.0, -20.0, -35.0, 1.0]]})
		sim = CrowdSim.new()
		var camp := {"start": {"pos": [0.0, 40.0]}, "map": {"size": [240.0, 200.0]},
			"soldiers": {"enemy": 260, "ally": 40, "reserve": 80, "mix": {"spear": 0.5, "sword": 0.27, "archer": 0.13, "captain": 0.1}}, "bases": []}
		sim.setup({"campaign": camp, "difficulty": difficulty, "reserve": 80, "looks": {"0": 0, "1": 1}}, nav, seed_v)

	func setup_old(seed_v: int) -> void:
		kind = "old"
		old = OldCrowdSim.new(300, seed_v)
		old_state.resize(300)

	func step(dt: float, bot: Bot) -> void:
		now += dt
		landed.clear()
		if kind == "new":
			sim.set_view(bot.pos + Vector2(0.0, 7.0), Vector2(0.0, -1.0))
			var evs := sim.step(dt, [bot])
			for e in evs:
				var ty := str(e["type"])
				if ty == "windup" and e["target"] == bot:
					if str(e["kind"]) == "archer":
						n_draw += 1
					else:
						n_melee += 1
					pending.append({"id": next_id, "t": now + float(e["dur"]) + 0.07, "dmg": 2.6, "vol": null})
					next_id += 1
					windups += 1
				elif ty == "warn":
					n_warn += 1
					pending.append({"id": next_id, "t": now + 0.8, "dmg": 2.6, "vol": null})
					next_id += 1
					windups += 1
				elif ty == "shot" and e["target"] == bot:
					pending.append({"id": next_id, "t": now + float(e["flight"]), "dmg": float(e["dmg"]), "vol": null})
					next_id += 1
					shots += 1
				elif ty == "volley" and str(e["phase"]) == "warn":
					var c: Vector2 = e["pos"]
					pending.append({"id": next_id, "t": now + float(e["delay"]), "dmg": 3.2, "vol": Vector3(c.x, c.y, float(e["radius"]))})
					next_id += 1
				elif ty == "strike" and e["target"] == bot:
					n_strike += 1
					landed.append({"dmg": float(e["dmg"]), "kind": str(e["kind"]), "pos": e["pos"]})
		else:
			var prev := old_state.duplicate()
			var lp := old.step(dt, bot.pos, bot.alive())
			for i in old.n:
				var st: int = old.state[i]
				if st == OldCrowdSim.S.WINDUP and prev[i] != OldCrowdSim.S.WINDUP:
					pending.append({"id": next_id, "t": now + 0.6, "dmg": 2.6, "vol": null})
					next_id += 1
					windups += 1
				old_state[i] = st
			for p in lp:
				landed.append({"dmg": 2.6, "kind": "spear", "pos": p})

	func nearest(p: Vector2, r: float) -> Vector2:
		var best := Vector2(1.0e9, 1.0e9)
		var bd := r * r
		if kind == "new":
			for i in sim.n:
				if sim.active[i] == 1 and sim.team[i] == 1 and sim.hp[i] > 0.0 and sim.state[i] < CrowdSim.S.AIR:
					var dx := sim.px[i] - p.x
					var dz := sim.pz[i] - p.y
					var d := dx * dx + dz * dz
					if d < bd:
						bd = d
						best = Vector2(sim.px[i], sim.pz[i])
		else:
			for i in old.n:
				if old.hp[i] > 0.0 and old.state[i] < OldCrowdSim.S.AIR:
					var d2 := old.pos[i].distance_squared_to(p)
					if d2 < bd:
						bd = d2
						best = old.pos[i]
		return best

	func count_near(p: Vector2, r: float) -> int:
		var c := 0
		var r2 := r * r
		if kind == "new":
			for i in sim.n:
				if sim.active[i] == 1 and sim.team[i] == 1 and sim.hp[i] > 0.0:
					var dx := sim.px[i] - p.x
					var dz := sim.pz[i] - p.y
					if dx * dx + dz * dz < r2:
						c += 1
		else:
			for i in old.n:
				if old.hp[i] > 0.0 and old.pos[i].distance_squared_to(p) < r2:
					c += 1
		return c

	func hit(origin: Vector2, fwd: Vector2, h: Dictionary) -> int:
		if kind == "new":
			return sim.apply_hit(0, origin, fwd, h).size()
		return old.apply_hit(origin, fwd, h).size()

	func kos() -> int:
		return sim.kos if kind == "new" else old.kos

	func musou(p: Vector2) -> void:
		if kind == "new":
			sim.notify("musou", {"team": 0, "pos": p, "radius": 14.0})

class Bot extends RefCounted:
	var position := Vector3.ZERO
	var pos := Vector2(0.0, 40.0)
	var team := 0
	var radius := 0.45
	var player := true
	var officer_id := ""
	var phase := "idle"
	var yaw := PI
	var hp := 100.0
	var vel := Vector2.ZERO
	var gauge := 0.0
	var t := 0.0
	var react := 0.38
	var p_def := 0.5
	var dmg_in := 1.0
	var rng := RandomNumberGenerator.new()
	var dead_at := -1.0
	var hits := 0
	var damage := 0.0
	var blocked := 0
	var dodged := 0
	var avoided := 0
	var attacks := 0
	var react_until := 0.0
	var grace_until := 0.0
	var invuln_until := 0.0
	var guard_until := 0.0
	var dodge_cd := 0.0
	var next_press := 0.5
	var press_n := 0
	var pend_hit_t := -1.0
	var pend_h := {}
	var musou_until := 0.0
	var musou_next := 0.0
	var musou_fin := -1.0
	var dodge_dir := Vector2.ZERO
	var dodge_left := 0.0
	var noticed := {}
	var world: World = null

	func alive() -> bool:
		return hp > 0.0

	func vel2() -> Vector2:
		return vel

	func pos2() -> Vector2:
		return pos

	func forward2() -> Vector2:
		return Vector2(sin(yaw), cos(yaw))

	func damage_now(w: World, dmg: float, kind: String, from: Vector2) -> void:
		if hp <= 0.0:
			return
		if t < invuln_until or t < grace_until:
			avoided += 1
			return
		var to := (from - pos).normalized()
		if t < guard_until and forward2().dot(to) > -0.1 and kind != "volley":
			blocked += 1
			dmg *= 0.2
		hp -= dmg * dmg_in
		damage += dmg * dmg_in
		hits += 1
		if t >= react_until:
			react_until = t + 0.42
			grace_until = react_until + 0.45
			pend_hit_t = -1.0
		if hp <= 0.0:
			dead_at = t

	func tick(dt: float, w: World) -> void:
		t += dt
		position = Vector3(pos.x, 0.0, pos.y)
		dodge_cd = maxf(0.0, dodge_cd - dt)
		# incoming blows
		var k := 0
		while k < w.pending.size():
			var th: Dictionary = w.pending[k]
			var left := float(th["t"]) - w.now
			if left <= -0.2:
				w.pending.remove_at(k)
				continue
			if not noticed.has(th["id"]) and left < 0.6 and left > 0.05:
				# a blow can be seen when it is at most `react` seconds old: the wind-up is 0.55 s, so this is the reaction delay
				if (float(th["t"]) - w.now) < 0.65 - react:
					noticed[th["id"]] = true
					if rng.randf() < p_def and t >= react_until and phase != "musou":
						if rng.randf() < 0.6 and dodge_cd <= 0.0:
							# press the dodge so that the blow lands inside the 0.34 s of invulnerability
							dodge_cd = 0.9
							invuln_until = w.now + maxf(left - 0.1, 0.0) + 0.34
							dodge_left = 0.3
							dodge_dir = Vector2(rng.randf_range(-1.0, 1.0), rng.randf_range(-1.0, 1.0)).normalized()
							dodged += 1
						else:
							guard_until = w.now + left + 0.3
			k += 1
		# volleys: leave the circle when it is seen
		for th2 in w.pending:
			var vol: Variant = th2["vol"]
			if vol != null and not noticed.has(th2["id"]):
				noticed[th2["id"]] = true
				var c := Vector2((vol as Vector3).x, (vol as Vector3).y)
				if pos.distance_to(c) < (vol as Vector3).z + 1.0 and rng.randf() < p_def + 0.2:
					dodge_dir = (pos - c).normalized() if pos.distance_to(c) > 0.1 else Vector2(1.0, 0.0)
					dodge_left = 0.5
		# landed blows
		for lb in w.landed:
			damage_now(w, float(lb["dmg"]), str(lb["kind"]), lb["pos"])
		for th3 in w.pending:
			if float(th3["t"]) <= w.now and th3["vol"] != null:
				var v: Vector3 = th3["vol"]
				if pos.distance_to(Vector2(v.x, v.y)) < v.z:
					damage_now(w, float(th3["dmg"]), "volley", Vector2(v.x, v.y))
				th3["t"] = w.now - 1.0
		if hp <= 0.0:
			return
		if t < react_until:
			phase = "hit"
			vel = Vector2.ZERO
			return
		# movement and offence
		var move := Vector2.ZERO
		if dodge_left > 0.0:
			dodge_left -= dt
			move = dodge_dir * 10.0
		else:
			var tg := w.nearest(pos, 20.0)
			if tg.x < 1.0e8:
				var to := tg - pos
				yaw = atan2(to.x, to.y)
				if to.length() > 1.9:
					move = to.normalized() * 6.6
				elif t >= next_press and t >= guard_until and t >= musou_until:
					attack(w)
			else:
				# nobody near: walk toward the middle of the field
				var home := Vector2(0.0, -10.0) - pos
				move = home.normalized() * 6.6 if home.length() > 3.0 else Vector2.ZERO
		if t < guard_until:
			move *= 0.3
		vel = move
		pos += move * dt
		pos = pos.clamp(Vector2(-110.0, -90.0), Vector2(110.0, 90.0))
		# delayed blow of the last press
		if pend_hit_t > 0.0 and t >= pend_hit_t:
			pend_hit_t = -1.0
			var n_hit := w.hit(pos, forward2(), pend_h)
			gauge += 1.6 * float(n_hit)
		# musou
		if t < musou_until:
			phase = "musou"
			if t >= musou_next:
				musou_next = t + 0.2
				gauge = 0.0
				w.hit(pos, Vector2(0.0, 1.0), {"shape": "arc", "range": 4.6, "arc": 180.0, "dmg": 18.0, "knock": 3.0, "launch": 4.0, "stun": 0.5, "ground": true, "musou": true, "heavy": true})
		elif musou_fin > 0.0 and t >= musou_fin:
			musou_fin = -1.0
			w.hit(pos, Vector2(0.0, 1.0), {"shape": "arc", "range": 6.0, "arc": 180.0, "dmg": 60.0, "knock": 8.0, "launch": 8.0, "stun": 0.8, "ground": true, "musou": true, "heavy": true})
			phase = "idle"
		else:
			if phase == "musou":
				phase = "idle"
		if gauge >= 100.0 and t >= musou_until and w.count_near(pos, 8.0) >= 5:
			musou_until = t + 2.2
			musou_fin = t + 2.2
			invuln_until = t + 2.6
			musou_next = t
			w.musou(pos)

	func attack(w: World) -> void:
		press_n += 1
		attacks += 1
		phase = "attack"
		var heavy := press_n % 5 == 0
		var spin := press_n % 4 == 0
		if heavy:
			pend_h = {"shape": "arc", "range": 3.8, "arc": 28.0, "dmg": 30.0, "knock": 11.0, "launch": 2.5, "stun": 0.6, "heavy": true, "break": 20.0, "ground": false}
			next_press = t + 0.75
			pend_hit_t = t + 0.26
		elif spin:
			pend_h = {"shape": "arc", "range": 3.0, "arc": 180.0, "dmg": 14.0, "knock": 6.0, "launch": 3.5, "stun": 0.5, "heavy": false}
			next_press = t + 0.62
			pend_hit_t = t + 0.18
		else:
			pend_h = {"shape": "arc", "range": 2.7, "arc": 80.0, "dmg": 12.0, "knock": 3.0, "launch": 0.0, "stun": 0.4, "heavy": false}
			next_press = t + 0.3 + rng.randf() * 0.12
			pend_hit_t = t + 0.16

# ---------------------------------------------------------------- run

var rows: Array = []

func run() -> int:
	run_one("old", "easy", "average")
	for d in ["easy", "normal", "hard", "nightmare"]:
		run_one("new", d, "average")
	run_one("new", "normal", "careless")
	run_one("new", "nightmare", "careless")
	run_one("new", "normal", "good")
	print("")
	print("%-18s %7s %7s %7s %7s %7s %7s %7s %7s %7s %7s %7s %7s" % ["case", "atk/min", "hit/min", "dmg/min", "att.crowd", "move%", "gap%crowd", "gap.max", "overlap", "stuck", "idle>2s", "KO/min", "hp end"])
	for r in rows:
		print(r)
	return 0

func run_one(which: String, difficulty: String, skill: String) -> void:
	var w := World.new()
	if which == "old":
		w.setup_old(11)
	else:
		w.setup_new(difficulty, 11)
	var bot := Bot.new()
	bot.rng.seed = 99
	bot.world = w
	if skill == "average":
		bot.react = 0.38
		bot.p_def = 0.5
	elif skill == "careless":
		bot.react = 0.5
		bot.p_def = 0.1
	else:
		bot.react = 0.25
		bot.p_def = 0.85
	bot.dmg_in = {"easy": 0.6, "normal": 1.0, "hard": 1.35, "nightmare": 1.8}[difficulty]
	bot.pos = Vector2(0.0, 40.0)
	var frames := int(SECS / DT)
	# metrics
	var near_s := 0
	var near_move := 0
	var thr_samples := 0
	var thr_none := 0
	var thr_run := 0.0
	var thr_max := 0.0
	var att_sum := 0
	var att_n := 0
	var cr_n := 0
	var cr_none := 0
	var cr_run := 0.0
	var cr_max := 0.0
	var cr_att := 0
	var overlap_pairs := 0
	var overlap_n := 0
	var stuck_samples := 0
	var stuck_n := 0
	var idle_run: Dictionary = {}
	var idle_bad := {}
	var ref_pos: Dictionary = {}
	var ref_t: Dictionary = {}
	var kos0 := 0
	var hits0 := 0
	var dmg0 := 0.0
	var wind0 := 0
	var shot0 := 0
	var t := 0.0
	var measured := 0.0
	var hp_min := 100.0
	var step_us := 0
	for f in frames:
		t += DT
		var t0 := Time.get_ticks_usec()
		w.step(DT, bot)
		step_us += Time.get_ticks_usec() - t0
		bot.tick(DT, w)
		if t < SKIP:
			kos0 = w.kos()
			hits0 = bot.hits
			dmg0 = bot.damage
			wind0 = w.windups
			shot0 = w.shots
			continue
		if bot.hp <= 0.0:
			break
		measured += DT
		hp_min = minf(hp_min, bot.hp)
		if f % 15 == 0:
			var s := sample(w, bot)
			near_s += int(s["near"])
			near_move += int(s["moving"])
			thr_samples += 1
			if int(s["threat"]) == 0:
				thr_none += 1
				thr_run += 0.25
				thr_max = maxf(thr_max, thr_run)
			else:
				thr_run = 0.0
			att_sum += int(s["attackers"])
			att_n += 1
			if int(s["close"]) >= 5:
				cr_n += 1
				cr_att += int(s["attackers"])
				if int(s["threat"]) == 0:
					cr_none += 1
					cr_run += 0.25
					cr_max = maxf(cr_max, cr_run)
				else:
					cr_run = 0.0
			else:
				cr_run = 0.0
		if f % 60 == 0:
			var ov := overlaps(w, bot.pos)
			overlap_pairs += ov
			overlap_n += 1
			# stuck and idle bookkeeping once per second
			var ids := soldiers_near(w, bot.pos, 16.0)
			var cur := {}
			for i in ids:
				var info := soldier_info(w, i)
				var key := str(i)
				cur[key] = true
				if info["state_ok"] and float(info["speed"]) < 0.4:
					idle_run[key] = float(idle_run.get(key, 0.0)) + 1.0
					if float(idle_run[key]) > 2.0:
						idle_bad[key] = true
				else:
					idle_run[key] = 0.0
				if info["state_ok"] and float(info["speed"]) > 1.0:
					if not ref_pos.has(key):
						ref_pos[key] = info["pos"]
						ref_t[key] = t
					elif t - float(ref_t[key]) >= 2.0:
						stuck_n += 1
						if (info["pos"] as Vector2).distance_to(ref_pos[key]) < 0.4:
							stuck_samples += 1
						ref_pos[key] = info["pos"]
						ref_t[key] = t
				else:
					ref_pos.erase(key)
			for key2 in idle_run.keys():
				if not cur.has(key2):
					idle_run.erase(key2)
	var mins := maxf(measured, 1.0) / 60.0
	var atk := float(w.windups - wind0 + w.shots - shot0) / mins
	var hits := float(bot.hits - hits0) / mins
	var dmg := (bot.damage - dmg0) / mins
	var label := "%s %s %s" % [which, difficulty if which == "new" else "(cap 3)", skill]
	var row := "%-18s %7.1f %7.1f %7.1f %7.1f %7.0f %7.0f %7.1f %7.2f %7.1f %7d %7.1f %7.0f%s" % [label, atk, hits, dmg, float(cr_att) / maxf(cr_n, 1),
		100.0 * float(near_move) / maxf(near_s, 1), 100.0 * float(cr_none) / maxf(cr_n, 1), cr_max, float(overlap_pairs) / maxf(overlap_n, 1),
		100.0 * float(stuck_samples) / maxf(stuck_n, 1), idle_bad.size(), float(w.kos() - kos0) / mins, maxf(bot.hp, 0.0), " (dead at %.0f s)" % bot.dead_at if bot.dead_at > 0.0 else ""]
	rows.append(row)
	print(row)
	print("   measured %.0f s: melee windups %d, off-screen warns %d, archer draws %d, arrows %d, strikes %d; bot: dodge %d, avoided %d, blocked %d, attacks %d" % [measured, w.n_melee, w.n_warn, w.n_draw, w.shots, w.n_strike, bot.dodged, bot.avoided, bot.blocked, bot.attacks])

# ---------------------------------------------------------------- measurement helpers

func soldiers_near(w: World, p: Vector2, r: float) -> Array:
	var out := []
	var r2 := r * r
	if w.kind == "new":
		for i in w.sim.n:
			if w.sim.active[i] == 1 and w.sim.team[i] == 1 and w.sim.hp[i] > 0.0:
				var dx := w.sim.px[i] - p.x
				var dz := w.sim.pz[i] - p.y
				if dx * dx + dz * dz < r2:
					out.append(i)
	else:
		for i in w.old.n:
			if w.old.hp[i] > 0.0 and w.old.pos[i].distance_squared_to(p) < r2:
				out.append(i)
	return out

## state_ok: a state in which standing still is "idle" (not a wind-up, recovery, reaction, fall)
func soldier_info(w: World, i: int) -> Dictionary:
	if w.kind == "new":
		var st: int = w.sim.state[i]
		var ok := st == CrowdSim.S.IDLE or st == CrowdSim.S.MOVE or st == CrowdSim.S.ENGAGE
		return {"pos": Vector2(w.sim.px[i], w.sim.pz[i]), "speed": w.sim.speed_of(i), "state_ok": ok}
	var so: int = w.old.state[i]
	var ok2 := so == OldCrowdSim.S.ADVANCE or so == OldCrowdSim.S.CIRCLE or so == OldCrowdSim.S.CHARGE
	return {"pos": w.old.pos[i], "speed": w.old.vel[i].length(), "state_ok": ok2}

func sample(w: World, bot: Bot) -> Dictionary:
	var near := 0
	var moving := 0
	var threat := 0
	var att := 0
	var close := 0
	if w.kind == "new":
		var s := w.sim
		for i in s.n:
			if s.active[i] == 0 or s.team[i] != 1 or s.hp[i] <= 0.0:
				continue
			var dx := s.px[i] - bot.pos.x
			var dz := s.pz[i] - bot.pos.y
			if dx * dx + dz * dz > 225.0:
				continue
			var st: int = s.state[i]
			if st >= CrowdSim.S.HIT and st != CrowdSim.S.PANIC:
				continue
			near += 1
			if dx * dx + dz * dz < 144.0:
				close += 1
			if s.speed_of(i) > 0.5 or (st >= CrowdSim.S.WINDUP and st <= CrowdSim.S.SHOOT):
				moving += 1
			if st == CrowdSim.S.WINDUP or st == CrowdSim.S.STRIKE or st == CrowdSim.S.DRAW or s.commit[i] == 1:
				threat += 1
				att += 1
	else:
		var o := w.old
		for i in o.n:
			if o.hp[i] <= 0.0:
				continue
			if o.pos[i].distance_squared_to(bot.pos) > 225.0:
				continue
			var so: int = o.state[i]
			if so >= OldCrowdSim.S.HIT:
				continue
			near += 1
			if o.pos[i].distance_squared_to(bot.pos) < 144.0:
				close += 1
			if o.vel[i].length() > 0.5 or (so >= OldCrowdSim.S.WINDUP and so <= OldCrowdSim.S.RECOVER):
				moving += 1
			if so >= OldCrowdSim.S.CHARGE and so <= OldCrowdSim.S.STRIKE:
				threat += 1
				att += 1
	return {"near": near, "moving": moving, "threat": threat, "attackers": att, "close": close}

## pairs of living grounded soldiers (both teams) closer than 0.45 m, within 25 m of the player
func overlaps(w: World, p: Vector2) -> int:
	var pts: Array = []
	if w.kind == "new":
		for i in w.sim.n:
			if w.sim.active[i] == 1 and w.sim.hp[i] > 0.0 and w.sim.state[i] < CrowdSim.S.AIR:
				var q := Vector2(w.sim.px[i], w.sim.pz[i])
				if q.distance_squared_to(p) < 625.0:
					pts.append(q)
	else:
		for i in w.old.n:
			if w.old.hp[i] > 0.0 and w.old.state[i] < OldCrowdSim.S.AIR and w.old.pos[i].distance_squared_to(p) < 625.0:
				pts.append(w.old.pos[i])
	var cells := {}
	for q2 in pts:
		var key := Vector2i(int(floorf(q2.x)), int(floorf(q2.y)))
		if not cells.has(key):
			cells[key] = []
		cells[key].append(q2)
	var c := 0
	for key2 in cells:
		var list: Array = cells[key2]
		for a in list.size():
			for dz in range(-1, 2):
				for dx in range(-1, 2):
					var k2 := Vector2i(key2.x + dx, key2.y + dz)
					if not cells.has(k2):
						continue
					for b in (cells[k2] as Array):
						if b != list[a] and (b as Vector2).distance_squared_to(list[a]) < 0.2025:
							c += 1
	return c / 2

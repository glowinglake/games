extends SceneTree
## Headless contract test of CrowdSim + NavMap (owner: crowd). Calls only the public contract of docs/reports/ai.md (sections 2, 3, 7).
## Run: tools/godot.sh <scratch project> --headless --quit-after 30000 --script res://tests/crowd_sim_test.gd [-- perf|long]
## The scratch project needs scripts/battle/{crowd_sim,nav_map,hit_shape}.gd (symlinks are fine). Fighters are mocks.

const DT := 1.0 / 60.0

class MockFighter extends RefCounted:
	var position := Vector3.ZERO
	var team := 0
	var radius := 0.45
	var player := false
	var officer_id := ""
	var phase := "idle"
	var hp := 100.0
	var vel := Vector2.ZERO
	var yaw := 0.0
	var guarding := false
	var taken := 0.0
	var hits := 0
	func alive() -> bool:
		return hp > 0.0
	func can_act() -> bool:
		return true
	func invulnerable() -> bool:
		return false
	func vel2() -> Vector2:
		return vel
	func pos2() -> Vector2:
		return Vector2(position.x, position.z)
	func forward2() -> Vector2:
		return Vector2(sin(yaw), cos(yaw))

var fails := 0
var total := 0

func ck(name: String, ok: bool, info := "") -> void:
	total += 1
	if not ok:
		fails += 1
		print("FAIL  %s  %s" % [name, info])

func P(sim: CrowdSim, i: int) -> Vector2:
	return sim.pos_of(i) if sim.has_method("pos_of") else sim.pos[i]

func obstacles() -> Dictionary:
	return {"bounds": [-100.0, -80.0, 100.0, 80.0],
		"circles": [[0.0, -30.0, 3.0], [40.0, 20.0, 1.0], [-40.0, 20.0, 1.0]],
		"segments": [[-30.0, 0.0, 30.0, 0.0, 1.0], [30.0, 0.0, 40.0, 0.0, 1.0]],
		"water": [{"poly": [[-100.0, 40.0], [100.0, 40.0], [100.0, 55.0], [-100.0, 55.0]], "shallow": false, "ways": [[0.0, 38.0, 0.0, 57.0, 3.0]]}],
		"gates": {"g": {"segments": [1]}}}

func campaign(n_en: int, n_al: int) -> Dictionary:
	return {"id": "t", "start": {"pos": [0.0, 30.0], "yaw": 180.0},
		"map": {"size": [200.0, 160.0]},
		"soldiers": {"enemy": n_en, "ally": n_al, "reserve": 60, "mix": {"spear": 0.55, "sword": 0.25, "archer": 0.12, "captain": 0.08}},
		"bases": [{"id": "b1", "pos": [60.0, -50.0], "radius": 9.0, "owner": "enemy", "captain": true}]}

func make(n_en: int, n_al: int, difficulty := "normal", seed_v := 7, camp := {}) -> Array:
	var nav := NavMap.new()
	nav.build({"size": [200.0, 160.0]}, obstacles())
	var sim := CrowdSim.new()
	sim.setup({"campaign": camp if not camp.is_empty() else campaign(n_en, n_al), "difficulty": difficulty, "reserve": 60, "looks": {"0": 0, "1": 1}}, nav, seed_v)
	return [sim, nav]

func V(sim: CrowdSim, i: int) -> Vector2:
	return sim.vel_of(i) if sim.has_method("vel_of") else sim.vel[i]

func new_player(x := 0.0, z := 30.0) -> MockFighter:
	var pl := MockFighter.new()
	pl.player = true
	pl.position = Vector3(x, 0.0, z)
	return pl

func _init() -> void:
	var args := OS.get_cmdline_user_args()
	if "perf" in args:
		perf()
	elif "hits" in args:
		test_hits()
	elif "activity" in args:
		activity(90.0, false)
		activity(60.0, true)
	elif "director" in args:
		test_director()
	elif "long" in args:
		battle(120.0, "normal")
	else:
		test_nav()
		test_setup()
		test_hits()
		test_orders()
		test_director()
		activity(90.0, false)
		activity(60.0, true)
		battle(40.0, "normal")
		battle(25.0, "nightmare")
		perf()
	print("crowd_sim_test: %d checks, %d failed" % [total, fails])
	quit(1 if fails > 0 else 0)

# ---------------------------------------------------------------- NavMap

func test_nav() -> void:
	var nav := NavMap.new()
	nav.build({"size": [200.0, 160.0]}, obstacles())
	ck("nav bounds", is_equal_approx(nav.min_x, -100.0) and is_equal_approx(nav.max_z, 80.0))
	var q := nav.clamp_pos(Vector2(0.0, 0.2), 0.4)
	ck("clamp pushes out of the wall", absf(q.y) >= 1.4 - 0.02, str(q))
	ck("is_free on the wall is false", not nav.is_free(Vector2(10.0, 0.0), 0.4))
	ck("is_free in the open", nav.is_free(Vector2(10.0, 10.0), 0.4))
	ck("is_free in the river is false", not nav.is_free(Vector2(30.0, 47.0), 0.4))
	ck("bridge way is free", nav.is_free(Vector2(0.0, 47.0), 0.4))
	ck("line across the wall is blocked", not nav.line_clear(Vector2(0.0, 5.0), Vector2(0.0, -5.0)))
	ck("line beside the wall is clear", nav.line_clear(Vector2(50.0, 5.0), Vector2(50.0, -5.0)))
	ck("closed gate blocks", not nav.line_clear(Vector2(35.0, 5.0), Vector2(35.0, -5.0)))
	nav.set_gate("g", true)
	ck("open gate passes", nav.line_clear(Vector2(35.0, 5.0), Vector2(35.0, -5.0)))
	nav.set_gate("g", false)
	var p := Vector2(0.0, 10.0)
	var goal := Vector2(0.0, -10.0)
	var steps := 0
	while p.distance_to(goal) > 1.5 and steps < 3000:
		nav.pump(400)
		var d := nav.dir_to(p, goal)
		p = nav.clamp_pos(p + d * 6.0 * DT, 0.4)
		steps += 1
	ck("flow field leads around the wall", p.distance_to(goal) <= 1.5, "p=%s steps=%d" % [p, steps])
	ck("the way round takes less than 25 s", steps < 60 * 25, str(steps))
	nav.set_gate("g", true)
	p = Vector2(35.0, 10.0)
	goal = Vector2(35.0, -10.0)
	steps = 0
	while p.distance_to(goal) > 1.5 and steps < 600:
		var d2 := nav.dir_to(p, goal)
		p = nav.clamp_pos(p + d2 * 6.0 * DT, 0.4)
		steps += 1
	ck("an open gate is a direct way", steps < 60 * 5, str(steps))
	# slide along a wall without jitter: push a body into the wall for 120 frames, it must stay on its side
	p = Vector2(0.0, 3.0)
	var ymin := 99.0
	for k in 120:
		p = nav.clamp_pos(p + Vector2(0.03, -0.1), 0.4)
		ymin = minf(ymin, p.y)
	ck("a body pushed into a wall does not pass through it", ymin > 0.9, str(ymin))
	var w := nav.clamp_pos(Vector2(30.0, 41.5), 0.4)
	ck("a body at the river bank is moved out", nav.is_free(w, 0.3) or not nav.is_water(w), str(w))
	var w2 := nav.clamp_pos(Vector2(30.0, 47.5), 0.4)
	ck("a body in the middle of the river (7 m from a bank) is moved out", not nav.is_water(w2), str(w2))

# ---------------------------------------------------------------- setup and groups

func test_setup() -> void:
	var m := make(200, 60)
	var sim: CrowdSim = m[0]
	ck("slots allocated", sim.n > 260 and sim.n < 420, str(sim.n))
	var slot_sum := 0
	var okk := true
	for g in sim.groups:
		var sl: PackedInt32Array = g["slots"]
		slot_sum += sl.size()
		for i in sl:
			if sim.team[i] != g["team"] or sim.kind[i] != g["kind"]:
				okk = false
	ck("every slot keeps team and kind of its group", okk)
	ck("groups cover every slot", slot_sum == sim.n, "%d %d" % [slot_sum, sim.n])
	ck("count team 1 close to the campaign", absi(sim.count(1) - 200) <= 6, str(sim.count(1)))
	ck("count team 0 close to the campaign", absi(sim.count(0) - 60) <= 6, str(sim.count(0)))
	ck("a captain at the enemy base", sim.count_in_circle(1, Vector2(60.0, -50.0), 25.0, CrowdSim.K.CAPTAIN) >= 1)
	var bad := 0
	for i in sim.n:
		if sim.active[i] != 0 and not P(sim, i).is_finite():
			bad += 1
	ck("positions finite", bad == 0)
	var n0 := sim.count(1)
	var made := sim.spawn_wave(1, Vector2(0.0, -60.0), 30, {"mix": {"spear": 0.5, "sword": 0.5}, "order": "hunt"})
	ck("spawn_wave makes soldiers", made > 20, str(made))
	ck("count grows with the wave", sim.count(1) == n0 + made, "%d %d %d" % [sim.count(1), n0, made])
	var archers := sim.spawn_wave(1, Vector2(10.0, -60.0), 4, {"kind": "archer"})
	ck("kind override", archers >= 3 and sim.count(1, CrowdSim.K.ARCHER) >= 3, str(archers))
	var j := sim.nearest_soldier(1, Vector2(0.0, -60.0), 15.0)
	ck("nearest_soldier finds the wave", j >= 0 and sim.team[j] == 1)

# ---------------------------------------------------------------- hits

func test_hits() -> void:
	var m := make(0, 0)
	var sim: CrowdSim = m[0]
	var pl := MockFighter.new()
	pl.player = true
	pl.position = Vector3(0.0, 0.0, 75.0)
	sim.step(DT, [pl])
	var made := sim.spawn_wave(1, Vector2(0.0, 20.0), 30, {"order": "hold", "spread": 4.0})
	ck("test crowd made", made >= 25, str(made))
	var ids: Array[int] = []
	for i in sim.n:
		if sim.active[i] != 0 and sim.team[i] == 1 and sim.hp[i] > 0.0:
			ids.append(i)
	# shape parity with HitShape on the real positions (soldier radius about 0.3 to 0.45)
	var shapes := [{"shape": "arc", "range": 4.0, "arc": 50.0}, {"shape": "circle", "range": 3.0, "offset": 2.0}, {"shape": "line", "range": 6.0, "width": 2.0},
		{"shape": "ring", "range": 6.0, "inner": 3.0}, {"shape": "cone_far", "range": 9.0, "from": 4.0, "arc": 40.0}, {"shape": "arc", "range": 5.0, "arc": 180.0}]
	var mism := 0
	var checked := 0
	for sh in shapes:
		var sm := make(0, 0)
		var s2: CrowdSim = sm[0]
		s2.step(DT, [pl])
		s2.spawn_wave(1, Vector2(0.0, 20.0), 30, {"order": "hold", "spread": 4.0})
		var hh: Dictionary = (sh as Dictionary).duplicate()
		hh["dmg"] = 1.0
		hh["src"] = pl
		var origin := Vector2(0.0, 17.0)
		var fwd := Vector2(0.0, 1.0)
		var want := 0
		for i in s2.n:
			if s2.active[i] != 0 and s2.hp[i] > 0.0 and HitShape.hits(hh, origin, fwd, P(s2, i), 0.38):
				want += 1
		var got := s2.apply_hit(0, origin, fwd, hh).size()
		checked += 1
		if absi(got - want) > 2:
			mism += 1
			print("  shape %s: apply_hit %d, HitShape %d" % [sh["shape"], got, want])
	ck("apply_hit agrees with HitShape (all six shapes, +-2 soldiers)", mism == 0, "%d of %d shapes" % [mism, checked])
	# a launch, a juggle, a kill
	var kos0 := sim.kos
	var h := {"shape": "arc", "range": 8.0, "arc": 180.0, "dmg": 5.0, "knock": 4.0, "launch": 6.0, "stun": 0.4, "src": pl, "heavy": false}
	var pts := sim.apply_hit(0, Vector2(0.0, 18.0), Vector2(0.0, 1.0), h)
	ck("a wide hit strikes many", pts.size() >= 15, str(pts.size()))
	var air := 0
	for i in ids:
		if sim.state[i] == CrowdSim.S.AIR:
			air += 1
	ck("launch puts soldiers in the air", air >= pts.size() / 2, "%d of %d" % [air, pts.size()])
	for k in 8:
		sim.step(DT, [pl])
	var ymax := 0.0
	for i in ids:
		ymax = maxf(ymax, sim.y[i])
	ck("they fly (launch 6 gives about 0.9 m)", ymax > 0.5, str(ymax))
	for k in 120:
		sim.step(DT, [pl])
	var air2 := 0
	for i in ids:
		if sim.active[i] != 0 and sim.state[i] == CrowdSim.S.AIR:
			air2 += 1
	ck("everyone landed after 2 s", air2 == 0, str(air2))
	for k in 240:
		sim.step(DT, [pl])
	h["dmg"] = 200.0
	h["launch"] = 0.0
	var hist := {}
	var far := 0
	for i in ids:
		if sim.active[i] != 0 and sim.hp[i] > 0.0:
			hist[sim.state[i]] = int(hist.get(sim.state[i], 0)) + 1
			if P(sim, i).distance_to(Vector2(0.0, 18.0)) > 8.3:
				far += 1
	print("  before the kill hit: states %s, %d of them farther than 8.3 m from the hit" % [hist, far])
	var kill_evs := 0
	sim.apply_hit(0, Vector2(0.0, 18.0), Vector2(0.0, 1.0), h)
	var kinds_seen := {}
	for e in sim.step(DT, [pl]):
		kinds_seen[e["type"]] = int(kinds_seen.get(e["type"], 0)) + 1
		if e["type"] == "death":
			kill_evs += 1
	print("  events of the frame after the kill hit: %s" % [kinds_seen])
	ck("kills counted in sim.kos", sim.kos - kos0 >= 15, str(sim.kos - kos0))
	ck("one death event per kill", kill_evs >= 12, str(kill_evs))
	var alive := 0
	for i in ids:
		if sim.hp[i] > 0.0:
			alive += 1
	ck("the dead are dead", alive <= 10, str(alive))
	var kos1 := sim.kos
	sim.apply_hit(0, Vector2(0.0, 18.0), Vector2(0.0, 1.0), h)
	ck("no double kill of the same body", sim.kos == kos1, "%d %d" % [sim.kos, kos1])
	ck("count drops with the kills", sim.count(1) <= 12, str(sim.count(1)))
	# negative knock pulls
	var sm2 := make(0, 0)
	var s3: CrowdSim = sm2[0]
	s3.step(DT, [pl])
	s3.spawn_wave(1, Vector2(0.0, 12.0), 1, {"order": "hold", "spread": 0.1})
	var j := -1
	for i in s3.n:
		if s3.active[i] != 0:
			j = i
	var y0 := P(s3, j).y
	s3.apply_hit(0, Vector2(0.0, 20.0), Vector2(0.0, 1.0), {"shape": "ring", "range": 12.0, "inner": 1.0, "dmg": 1.0, "knock": -20.0, "launch": 0.0, "stun": 0.3, "src": pl})
	for k in 40:
		s3.step(DT, [pl])
	ck("negative knock pulls toward the origin", P(s3, j).y > y0 + 2.0, "%s -> %s" % [y0, P(s3, j)])

# ---------------------------------------------------------------- orders

func test_orders() -> void:
	var m := make(0, 0)
	var sim: CrowdSim = m[0]
	var pl := MockFighter.new()
	pl.player = true
	pl.position = Vector3(0.0, 0.0, 70.0)
	sim.spawn_wave(1, Vector2(-60.0, -60.0), 20, {"order": "advance", "pos": Vector2(60.0, -60.0)})
	for k in 60 * 25:
		sim.step(DT, [pl])
	var cx := 0.0
	var c := 0
	for i in sim.n:
		if sim.active[i] != 0 and sim.hp[i] > 0.0:
			cx += P(sim, i).x
			c += 1
	ck("an advance order moves the squad", c > 0 and cx / float(c) > -20.0, "mean x %s of %d" % [cx / maxf(c, 1), c])
	sim.order_team(1, "retreat", {})
	for k in 60 * 40:
		sim.step(DT, [pl])
	ck("retreating soldiers leave", sim.count(1) < 8, str(sim.count(1)))

# ---------------------------------------------------------------- full fights

func battle(secs: float, difficulty: String) -> void:
	var m := make(220, 70, difficulty)
	var sim: CrowdSim = m[0]
	var nav: NavMap = m[1]
	var pl := MockFighter.new()
	pl.player = true
	pl.position = Vector3(0.0, 0.0, 30.0)
	var off := MockFighter.new()
	off.team = 0
	off.officer_id = "ally_1"
	off.position = Vector3(10.0, 0.0, 28.0)
	off.hp = 300.0
	var en := MockFighter.new()
	en.team = 1
	en.officer_id = "enemy_1"
	en.position = Vector3(-12.0, 0.0, 10.0)
	en.hp = 300.0
	var fighters := [pl, off, en]
	var ev_count := {}
	var wind_t := {}
	var winding := {}
	var min_wind := 9.0
	var max_att := 0
	var att_sum := 0.0
	var att_n := 0
	var strikes_on_player := 0
	var dmg_taken := 0.0
	var in_wall := 0
	var oob := 0
	var nan := 0
	var step_us := 0
	var worst := 0
	var t := 0.0
	var frames := int(secs * 60.0)
	var first_strike := -1.0
	for f in frames:
		t += DT
		pl.position = Vector3(8.0 * sin(t * 0.3), 0.0, 25.0 + 8.0 * cos(t * 0.3))
		pl.vel = Vector2(8.0 * 0.3 * cos(t * 0.3), -8.0 * 0.3 * sin(t * 0.3))
		sim.set_view(pl.pos2() + Vector2(0.0, 8.0), Vector2(0.0, -1.0))
		var evs := sim.step(DT, fighters)
		step_us += sim.last_us if "last_us" in sim else 0
		for e in evs:
			var ty := str(e["type"])
			ev_count[ty] = int(ev_count.get(ty, 0)) + 1
			if ty == "windup" and e.get("target") == pl:
				wind_t[e["i"]] = t
				winding[e["i"]] = true
			elif ty == "strike":
				var tg: MockFighter = e["target"]
				tg.taken += float(e["dmg"])
				tg.hits += 1
				tg.hp = maxf(tg.hp, 50.0)
				if tg == pl:
					strikes_on_player += 1
					dmg_taken += float(e["dmg"])
					if first_strike < 0.0:
						first_strike = t
				var i := int(e.get("i", -1))
				if wind_t.has(i) and str(e["kind"]) in ["spear", "sword", "captain"]:
					min_wind = minf(min_wind, t - float(wind_t[i]))
					winding.erase(i)
		if f % 10 == 0:
			# attackers on the player: a wind-up event seen and no strike yet, younger than 2 s
			var a := 0
			for i in winding.keys():
				if t - float(wind_t[i]) < 1.5:
					a += 1
			max_att = maxi(max_att, a)
			att_sum += a
			att_n += 1
		if f % 60 == 59:
			for i in sim.n:
				if sim.active[i] == 0:
					continue
				var p := P(sim, i)
				if not p.is_finite() or not is_finite(sim.yaw[i]) or not is_finite(sim.y[i]):
					nan += 1
					continue
				if p.x < nav.min_x or p.x > nav.max_x or p.y < nav.min_z or p.y > nav.max_z:
					oob += 1
				var deep := nav.is_water(p) and nav.is_water(p + Vector2(0.4, 0.0)) and nav.is_water(p - Vector2(0.4, 0.0)) and nav.is_water(p + Vector2(0.0, 0.4)) and nav.is_water(p - Vector2(0.0, 0.4))
				if sim.hp[i] > 0.0 and sim.state[i] != CrowdSim.S.AIR and sim.y[i] == 0.0 and (deep or not nav.is_free(p, 0.05) and not nav.is_water(p)):
					in_wall += 1
					if in_wall <= 6:
						print("  inside obstacle: t=%.0f slot %d kind %d state %d at %s" % [t, i, sim.kind[i], sim.state[i], p])
	var label := "%s %.0fs" % [difficulty, secs]
	var st := sim.stats()
	print("[%s] alive %s/%s  events %s" % [label, st.get("alive0", st.get("a0", "?")), st.get("alive1", st.get("a1", "?")), ev_count])
	print("[%s] stats %s" % [label, st])
	print("[%s] windups on the player overlapping: max %d (mean %.1f), blows on the player %d (first at %.1f s), damage %.0f, min windup before a blow %.2f s, step avg %.2f ms" % [label, max_att, att_sum / maxf(att_n, 1), strikes_on_player, first_strike, dmg_taken, min_wind, float(step_us) / float(frames) / 1000.0])
	ck("[%s] no NaN" % label, nan == 0, str(nan))
	ck("[%s] nobody out of bounds" % label, oob == 0, str(oob))
	ck("[%s] nobody stands inside an obstacle (samples)" % label, in_wall <= 8, str(in_wall))
	ck("[%s] windup of at least 0.45 s before every blow" % label, min_wind >= 0.44, str(min_wind))
	ck("[%s] soldiers hit the player" % label, strikes_on_player > 3, str(strikes_on_player))
	ck("[%s] soldiers fought each other" % label, int(ev_count.get("death", 0)) > 5, str(ev_count.get("death", 0)))
	ck("[%s] arrows were shot" % label, int(ev_count.get("shot", 0)) + int(ev_count.get("volley", 0)) > 0)

func perf() -> void:
	var m := make(520, 170)
	var sim: CrowdSim = m[0]
	var pl := MockFighter.new()
	pl.player = true
	pl.position = Vector3(0.0, 0.0, 30.0)
	var fighters := [pl]
	var live := sim.count(0) + sim.count(1)
	var sum := 0
	var worst := 0
	var all_us: Array[int] = []
	var frames := 60 * 30
	var sum_fight := 0
	var n_fight := 0
	var worst_fight := 0
	var hitches: Array[String] = []
	for f in frames:
		sim.set_view(Vector2(0.0, 40.0), Vector2(0.0, -1.0))
		var t0 := Time.get_ticks_usec()
		sim.step(DT, fighters)
		var us := Time.get_ticks_usec() - t0
		if us > 12000 and hitches.size() < 12:
			hitches.append("f%d %.1fms" % [f, float(us) / 1000.0])
		sum += us
		all_us.append(us)
		if f > 60 * 10:
			sum_fight += us
			n_fight += 1
			worst_fight = maxi(worst_fight, us)
		worst = maxi(worst, us)
	print("[perf] %d soldiers, %d slots: step avg %.2f ms over 30 s, avg after 10 s %.2f ms, worst %.2f ms (worst after 10 s %.2f ms)" % [live, sim.n, float(sum) / frames / 1000.0, float(sum_fight) / maxf(n_fight, 1) / 1000.0, float(worst) / 1000.0, float(worst_fight) / 1000.0])
	all_us.sort()
	print("[perf] frame time percentiles: p50 %.2f ms, p90 %.2f ms, p99 %.2f ms, max %.2f ms" % [all_us[frames / 2] / 1000.0, all_us[frames * 9 / 10] / 1000.0, all_us[frames * 99 / 100] / 1000.0, all_us[frames - 1] / 1000.0])
	print("[perf] frames over 12 ms: %s" % [hitches])
	var hit_us := 0
	var hits := 0
	for f in 60 * 5:
		var t1 := Time.get_ticks_usec()
		sim.apply_hit(0, Vector2(0.0, 30.0), Vector2(0.0, -1.0), {"shape": "arc", "range": 5.0, "arc": 180.0, "dmg": 1.0, "knock": 2.0, "launch": 0.0, "src": pl})
		hit_us += Time.get_ticks_usec() - t1
		hits += 1
		sim.step(DT, fighters)
	print("[perf] apply_hit avg %.3f ms (%d alive)" % [float(hit_us) / hits / 1000.0, sim.count(0) + sim.count(1)])

# ---------------------------------------------------------------- activity: do the soldiers move and fight?

## The player walks a circle (moving) or stands (still). Measured over soldiers of team 1 that are alive and within 25 m of the player, after the first contact.
func activity(secs: float, still: bool) -> void:
	var m := make(220, 70, "normal")
	var sim: CrowdSim = m[0]
	var pl := new_player(0.0, 30.0)
	var ally := MockFighter.new()
	ally.team = 0
	ally.officer_id = "ally_1"
	ally.position = Vector3(12.0, 0.0, 30.0)
	ally.hp = 400.0
	var fighters := [pl, ally]
	var frames := int(secs * 60.0)
	var idle_run := {}
	var idle_max := {}
	var samples := 0
	var counts := {"moving": 0, "fighting": 0, "reacting": 0, "idle": 0, "panic_cheer": 0}
	var near_sum := 0
	var strikes := 0
	var windups := 0
	var t := 0.0
	var contact_t := -1.0
	var near_hist: Array[int] = []
	for f in frames:
		t += DT
		if not still:
			pl.position = Vector3(8.0 * sin(t * 0.3), 0.0, 25.0 + 8.0 * cos(t * 0.3))
			pl.vel = Vector2(8.0 * 0.3 * cos(t * 0.3), -8.0 * 0.3 * sin(t * 0.3))
		sim.set_view(pl.pos2() + Vector2(0.0, 8.0), Vector2(0.0, -1.0))
		var evs := sim.step(DT, fighters)
		for e in evs:
			var ty := str(e["type"])
			if ty == "strike" and e["target"] == pl:
				strikes += 1 if contact_t >= 0.0 else 0
				if contact_t < 0.0:
					contact_t = t
			elif ty == "windup" and e.get("target") == pl and contact_t >= 0.0:
				windups += 1
			elif ty == "strike" and e["target"] != pl:
				(e["target"] as MockFighter).hp = 400.0
		pl.hp = 100.0
		if contact_t >= 0.0 and f % 6 == 0:
			var pp := pl.pos2()
			var near := 0
			for i in sim.n:
				if sim.active[i] == 0 or sim.team[i] != 1 or sim.hp[i] <= 0.0:
					continue
				if P(sim, i).distance_squared_to(pp) > 625.0:
					continue
				near += 1
				var st: int = sim.state[i]
				var spd := V(sim, i).length()
				var cat := "idle"
				if st >= CrowdSim.S.WINDUP and st <= CrowdSim.S.RECOVER or st == CrowdSim.S.DRAW or st == CrowdSim.S.SHOOT or st == CrowdSim.S.BLOCK:
					cat = "fighting"
				elif st >= CrowdSim.S.HIT and st <= CrowdSim.S.DEAD:
					cat = "reacting"
				elif st == CrowdSim.S.PANIC or st == CrowdSim.S.CHEER:
					cat = "panic_cheer"
				elif spd >= 0.6:
					cat = "moving"
				counts[cat] += 1
				if cat == "idle":
					idle_run[i] = float(idle_run.get(i, 0.0)) + 0.1
					idle_max[i] = maxf(float(idle_max.get(i, 0.0)), float(idle_run[i]))
				else:
					idle_run[i] = 0.0
			near_sum += near
			near_hist.append(near)
			samples += 1
	var tot := 0
	for k in counts:
		tot += int(counts[k])
	var maxes: Array[float] = []
	for i in idle_max:
		maxes.append(float(idle_max[i]))
	maxes.sort()
	var p95 := maxes[int(maxes.size() * 0.95)] if maxes.size() > 0 else 0.0
	var span := secs - contact_t
	var label := "activity %s %.0fs" % ["player still" if still else "player walking", secs]
	if samples == 0 or tot == 0:
		ck("[%s] contact happened" % label, false, "no soldier within 25 m after contact")
		return
	print("[%s] contact at %.1f s; soldiers of team 1 within 25 m: mean %.1f" % [label, contact_t, float(near_sum) / samples])
	print("[%s] share moving %.0f%%, fighting %.0f%%, reacting to hits %.0f%%, panic or cheer %.0f%%, IDLE %.0f%%" % [label, 100.0 * counts["moving"] / tot, 100.0 * counts["fighting"] / tot, 100.0 * counts["reacting"] / tot, 100.0 * counts["panic_cheer"] / tot, 100.0 * counts["idle"] / tot])
	print("[%s] longest idle streak per soldier: p95 %.1f s, max %.1f s; blows on the player %.1f per minute, wind-ups on the player %.1f per minute" % [label, p95, maxes[maxes.size() - 1] if maxes.size() > 0 else 0.0, strikes * 60.0 / maxf(span, 1.0), windups * 60.0 / maxf(span, 1.0)])
	ck("[%s] at most 20%% of the soldiers near the player are idle" % label, float(counts["idle"]) / tot <= 0.20, "%.0f%%" % [100.0 * counts["idle"] / tot])
	ck("[%s] the player is attacked at least 12 times a minute" % label, strikes * 60.0 / maxf(span, 1.0) >= 12.0, "%.1f" % [strikes * 60.0 / maxf(span, 1.0)])
	ck("[%s] no soldier near the player idles for more than 8 s" % label, (maxes[maxes.size() - 1] if maxes.size() > 0 else 0.0) <= 8.0)

# ---------------------------------------------------------------- what the Director calls

func squad_state_share(sim: CrowdSim, team_: int, centre: Vector2, r: float, st: int) -> float:
	var tot := 0
	var hit := 0
	for i in sim.n:
		if sim.active[i] != 0 and sim.team[i] == team_ and sim.hp[i] > 0.0 and P(sim, i).distance_to(centre) < r:
			tot += 1
			if sim.state[i] == st:
				hit += 1
	return float(hit) / maxf(tot, 1)

func test_director() -> void:
	var DIRS := ["line", "wedge", "column", "ring"]
	var m := make(0, 0)
	var sim: CrowdSim = m[0]
	var pl := new_player(0.0, 70.0)
	sim.step(DT, [pl])
	# every opts key of the Director, one wave each
	var made_all := 0
	var k := 0
	for form in DIRS:
		var opts := {"mix": {"spear": 0.5, "sword": 0.3, "archer": 0.2}, "order": "hunt", "spread": 5.0, "look": 1, "formation": form, "squad": "sq_" + form,
			"speed": 1.2, "avoid_fire": true, "tag": "tag_" + form, "torch": true, "retreat_at": 20.0, "follow": "player"}
		made_all += sim.spawn_wave(1, Vector2(-80.0 + 40.0 * k, -70.0), 12, opts)
		k += 1
	ck("spawn_wave with every Director key (4 formations)", made_all >= 40, str(made_all))
	for kind_name in ["cavalry", "rider", "archer", "captain", "spear", "sword"]:
		var c := sim.spawn_wave(1, Vector2(0.0, -75.0), 3, {"kind": kind_name, "order": "hold"})
		ck("spawn_wave kind %s" % kind_name, c >= 1, str(c))
	# goal "player": the wave walks to the player
	var m2 := make(0, 0)
	var s2: CrowdSim = m2[0]
	var pl2 := new_player(60.0, 60.0)
	s2.step(DT, [pl2])
	var n_goal := s2.spawn_wave(1, Vector2(-60.0, 60.0), 16, {"goal": "player", "order": "hunt"})
	for f in 60 * 30:
		s2.step(DT, [pl2])
	var dsum := 0.0
	var dn := 0
	for i in s2.n:
		if s2.active[i] != 0 and s2.hp[i] > 0.0:
			dsum += P(s2, i).distance_to(pl2.pos2())
			dn += 1
	ck("goal \"player\" walks the wave to the player (started 120 m away)", dn > 0 and dsum / dn < 60.0, "mean distance %.0f of %d" % [dsum / maxf(dn, 1), dn])
	# squad morale in 0..1 units
	for delta in [-0.05, -0.5, -1.0]:
		var m3 := make(0, 0)
		var s3: CrowdSim = m3[0]
		var pl3 := new_player(0.0, 75.0)
		s3.step(DT, [pl3])
		s3.spawn_wave(1, Vector2(0.0, -40.0), 40, {"squad": "wsq", "order": "hold", "spread": 8.0})
		for f in 30:
			s3.step(DT, [pl3])
		var n0 := s3.count(1)
		s3.order_squad("wsq", "morale", {"delta": delta})
		var max_share := 0.0
		for f in 90:
			s3.step(DT, [pl3])
			max_share = maxf(max_share, squad_state_share(s3, 1, Vector2(0.0, -40.0), 60.0, CrowdSim.S.PANIC))
		print("  order_squad morale %.2f: up to %.0f%% of the squad panic" % [delta, 100.0 * max_share])
		if delta == -0.05:
			ck("morale -0.05 unnerves some (3-40%%) but not all", max_share >= 0.03 and max_share <= 0.40, "%.0f%%" % [100.0 * max_share])
		elif delta == -1.0:
			ck("morale -1.0 breaks most of the squad", max_share >= 0.6, "%.0f%%" % [100.0 * max_share])
		else:
			ck("morale -0.5 is stronger than -0.05", max_share >= 0.25, "%.0f%%" % [100.0 * max_share])
	var m4 := make(0, 0)
	var s4: CrowdSim = m4[0]
	var pl4 := new_player(0.0, 75.0)
	s4.step(DT, [pl4])
	s4.spawn_wave(1, Vector2(0.0, -20.0), 30, {"squad": "wall", "order": "hold", "spread": 6.0})
	for f in 30:
		s4.step(DT, [pl4])
	s4.order_squad("wall", "abandon", {})
	var p0 := Vector2.ZERO
	var cnt := 0
	for i in s4.n:
		if s4.active[i] != 0:
			p0 += P(s4, i)
			cnt += 1
	for f in 60 * 40:
		s4.step(DT, [pl4])
	ck("abandon: the squad runs away and leaves (fewer than 8 of 30 left after 40 s)", s4.count(1) < 8, str(s4.count(1)))
	# fire cells: 200 notifies, timing and damage
	var m5 := make(520, 170)
	var s5: CrowdSim = m5[0]
	var pl5 := new_player(0.0, 30.0)
	for f in 60 * 8:
		s5.set_view(Vector2(0.0, 40.0), Vector2(0.0, -1.0))
		s5.step(DT, [pl5])
	var t_before := 0
	for f in 120:
		s5.set_view(Vector2(0.0, 40.0), Vector2(0.0, -1.0))
		s5.step(DT, [pl5])
		t_before += s5.last_us if "last_us" in s5 else 0
	var cells := 0
	for gx in 20:
		for gz in 10:
			s5.notify("fire", {"pos": Vector2(-40.0 + gx * 4.0, 10.0 + gz * 4.0), "radius": 3.0, "time": 30.0})
			cells += 1
	var us_fire := 0
	var us_frames := 0
	var hp_sum0 := 0.0
	var in_fire0 := 0
	for i in s5.n:
		if s5.active[i] != 0 and s5.hp[i] > 0.0 and P(s5, i).x > -42.0 and P(s5, i).x < 40.0 and P(s5, i).y > 8.0 and P(s5, i).y < 50.0:
			in_fire0 += 1
			hp_sum0 += s5.hp[i]
	var worst_fire := 0
	for f in 60 * 10:
		s5.set_view(Vector2(0.0, 40.0), Vector2(0.0, -1.0))
		var t0 := Time.get_ticks_usec()
		s5.step(DT, [pl5])
		var us := Time.get_ticks_usec() - t0
		us_fire += us
		worst_fire = maxi(worst_fire, us)
		us_frames += 1
	print("  fire: %d cells, step avg %.2f ms (worst %.2f ms) with 690 soldiers; %d soldiers were in the area, their hp sum %.0f" % [cells, float(us_fire) / us_frames / 1000.0, float(worst_fire) / 1000.0, in_fire0, hp_sum0])
	ck("fire with 200 cells keeps the step under 6 ms on average", float(us_fire) / us_frames / 1000.0 < 6.0, "%.2f" % [float(us_fire) / us_frames / 1000.0])
	var hp_sum1 := 0.0
	var dead_or_gone := 0
	for i in s5.n:
		if s5.active[i] != 0 and s5.hp[i] > 0.0 and P(s5, i).x > -42.0 and P(s5, i).x < 40.0 and P(s5, i).y > 8.0 and P(s5, i).y < 50.0:
			hp_sum1 += s5.hp[i]
	var inside_after := 0
	for i in s5.n:
		if s5.active[i] != 0 and s5.hp[i] > 0.0 and P(s5, i).x > -42.0 and P(s5, i).x < 40.0 and P(s5, i).y > 8.0 and P(s5, i).y < 50.0:
			inside_after += 1
	print("  fire after 10 s: soldiers still in the burning area %d (was %d), their hp sum %.0f (was %.0f)" % [inside_after, in_fire0, hp_sum1, hp_sum0])
	for f in 60 * 40:
		s5.step(DT, [pl5])
	# one fire cell on a group: they take damage and run out of it
	var m8 := make(0, 0)
	var s8: CrowdSim = m8[0]
	var pl8 := new_player(0.0, 75.0)
	s8.step(DT, [pl8])
	s8.spawn_wave(1, Vector2(30.0, -40.0), 12, {"order": "hold", "spread": 2.0})
	for f in 60:
		s8.step(DT, [pl8])
	var c8 := Vector2.ZERO
	var n8 := 0
	for i in s8.n:
		if s8.active[i] != 0:
			c8 += P(s8, i)
			n8 += 1
	c8 /= maxf(n8, 1)
	var hp8 := 0.0
	for i in s8.n:
		if s8.active[i] != 0:
			hp8 += s8.hp[i]
	s8.notify("fire", {"pos": c8, "radius": 6.0, "time": 20.0})
	for f in 60 * 6:
		s8.step(DT, [pl8])
	var hp8b := 0.0
	var inside8 := 0
	var alive8 := 0
	for i in s8.n:
		if s8.active[i] != 0 and s8.hp[i] > 0.0:
			hp8b += s8.hp[i]
			alive8 += 1
			if P(s8, i).distance_to(c8) < 6.0:
				inside8 += 1
	print("  one fire cell (r 6, 20 s) on 12 soldiers: after 6 s hp %.0f -> %.0f, %d alive, %d still inside the circle" % [hp8, hp8b, alive8, inside8])
	# the damage of a fire comes from BattleCore hazards (apply_hit each 0.5 s), not from the sim: the sim only has to make them run out
	ck("soldiers run out of a fire cell within 6 s (at most 2 of 12 inside)", inside8 <= 2, str(inside8))
	# stealth: disguised, alert 0 -> soldiers 12 m away do not attack; alert 80 -> they do
	for alert in [0.0, 80.0]:
		var m6 := make(0, 0)
		var s6: CrowdSim = m6[0]
		var pl6 := new_player(0.0, 60.0)
		s6.step(DT, [pl6])
		s6.spawn_wave(1, Vector2(0.0, 48.0), 12, {"order": "hold", "spread": 3.0})
		s6.notify("stealth", {"on": true, "disguised": true, "alert": alert, "stage": 0 if alert < 1.0 else 2})
		var wind := 0
		for f in 60 * 10:
			for e in s6.step(DT, [pl6]):
				if e["type"] == "windup" and e.get("target") == pl6:
					wind += 1
				elif e["type"] == "strike" and e["target"] == pl6:
					pl6.hp = 100.0
		print("  stealth alert %.0f: %d wind-ups on the player in 10 s" % [alert, wind])
		if alert == 0.0:
			ck("stealth, disguised, alert 0: soldiers 12 m away do not attack", wind == 0, str(wind))
		else:
			ck("stealth, alert 80: soldiers attack", wind > 0, str(wind))
	# garrisons are part of the totals
	var camp := campaign(80, 20)
	(camp["soldiers"] as Dictionary)["garrisons"] = [{"squad": "gate_g", "team": 1, "pos": [-60.0, -60.0], "count": 20, "mix": {"spear": 1.0}, "order": "hold", "spread": 5.0}]
	var m7 := make(0, 0, "normal", 7, camp)
	var s7: CrowdSim = m7[0]
	ck("garrison placed at its point (>= 18 of 20)", s7.count_in_circle(1, Vector2(-60.0, -60.0), 14.0) >= 18, str(s7.count_in_circle(1, Vector2(-60.0, -60.0), 14.0)))
	ck("garrison counts inside soldiers.enemy (80 +- 5)", absi(s7.count(1) - 80) <= 5, str(s7.count(1)))

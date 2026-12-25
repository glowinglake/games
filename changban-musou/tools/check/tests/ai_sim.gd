extends RefCounted
## ai lead: unit tests of NavMap and CrowdSim (no Godot): python3 tools/check/gdsim.py tools/check/tests/ai_sim.gd
## Mock fighters follow ai.md section 2. Prints one line per failed check and a summary; the return value is the number of failures.

const DT := 1.0 / 60.0

class MockFighter extends RefCounted:
	var position := Vector3.ZERO
	var team := 0
	var radius := 0.45
	var player := false
	var officer_id := ""
	var phase := "idle"
	var yaw := 0.0
	var hp := 100.0
	var vel := Vector2.ZERO
	var taken := 0.0
	func alive() -> bool:
		return hp > 0.0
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

func obstacles() -> Dictionary:
	return {"bounds": [-100.0, -80.0, 100.0, 80.0],
		"circles": [[0.0, -30.0, 3.0], [40.0, 20.0, 1.0], [-40.0, 20.0, 1.0]],
		"segments": [[-30.0, 0.0, 30.0, 0.0, 1.0], [30.0, 0.0, 40.0, 0.0, 1.0]],
		"water": [{"poly": [[-100.0, 40.0], [100.0, 40.0], [100.0, 55.0], [-100.0, 55.0]], "shallow": false, "ways": [[0.0, 38.0, 0.0, 57.0, 3.0]]}],
		"gates": {"g": {"segments": [1]}}}

func campaign(n_en: int, n_al: int) -> Dictionary:
	return {"id": "t", "start": {"pos": [0.0, 30.0], "yaw": 180.0}, "map": {"size": [200.0, 160.0]},
		"soldiers": {"enemy": n_en, "ally": n_al, "reserve": 60, "mix": {"spear": 0.55, "sword": 0.25, "archer": 0.12, "captain": 0.08}},
		"bases": [{"id": "b1", "pos": [60.0, -50.0], "radius": 9.0, "owner": "enemy", "captain": true}]}

func make(n_en: int, n_al: int, difficulty := "normal", seed_v := 7) -> Array:
	var nav := NavMap.new()
	nav.build({"size": [200.0, 160.0]}, obstacles())
	var sim := CrowdSim.new()
	sim.setup({"campaign": campaign(n_en, n_al), "difficulty": difficulty, "reserve": 60, "looks": {"0": 0, "1": 1}}, nav, seed_v)
	return [sim, nav]

func player_at(x: float, z: float) -> MockFighter:
	var pl := MockFighter.new()
	pl.player = true
	pl.position = Vector3(x, 0.0, z)
	return pl

func run() -> int:
	test_nav()
	test_setup()
	test_hits()
	test_shield()
	test_orders()
	test_rules("easy", 3)
	test_rules("normal", 6)
	test_rules("hard", 9)
	test_rules("nightmare", 12)
	test_events()
	print("ai_sim: %d checks, %d failed" % [total, fails])
	return fails

# ---------------------------------------------------------------- NavMap

func test_nav() -> void:
	var nav := NavMap.new()
	nav.build({"size": [200.0, 160.0]}, obstacles())
	ck("nav bounds", is_equal_approx(nav.min_x, -100.0) and is_equal_approx(nav.max_z, 80.0))
	var q := nav.clamp_pos(Vector2(0.0, 0.2), 0.4)
	ck("clamp pushes out of the wall", absf(q.y) >= 1.4 - 0.01, str(q))
	ck("is_free on the wall is false", not nav.is_free(Vector2(10.0, 0.0), 0.4))
	ck("is_free in the open", nav.is_free(Vector2(10.0, 10.0), 0.4))
	ck("is_free in the river is false", not nav.is_free(Vector2(30.0, 47.0), 0.4))
	ck("bridge way is free", nav.is_free(Vector2(0.0, 47.0), 0.4))
	ck("outside the map is not free", not nav.is_free(Vector2(101.0, 0.0), 0.4))
	ck("line across the wall is blocked", not nav.line_clear(Vector2(0.0, 5.0), Vector2(0.0, -5.0)))
	ck("line beside the wall is clear", nav.line_clear(Vector2(50.0, 5.0), Vector2(50.0, -5.0)))
	ck("line across the river is blocked", not nav.line_clear(Vector2(30.0, 35.0), Vector2(30.0, 60.0)))
	ck("line over the bridge is clear", nav.line_clear(Vector2(0.0, 35.0), Vector2(0.0, 60.0)))
	ck("closed gate blocks", not nav.line_clear(Vector2(35.0, 5.0), Vector2(35.0, -5.0)))
	nav.set_gate("g", true)
	ck("open gate passes", nav.line_clear(Vector2(35.0, 5.0), Vector2(35.0, -5.0)))
	nav.set_gate("g", false)
	ck("closed again", not nav.line_clear(Vector2(35.0, 5.0), Vector2(35.0, -5.0)))
	# flow field around the wall: walk from (0, 10) to (0, -10) following dir_to
	var p := Vector2(0.0, 10.0)
	var goal := Vector2(0.0, -10.0)
	var steps := 0
	while p.distance_to(goal) > 1.5 and steps < 60 * 40:
		nav.pump(300)
		var d := nav.dir_to(p, goal)
		p = nav.clamp_pos(p + d * 6.0 * DT, 0.4)
		steps += 1
	ck("flow field leads around the wall", p.distance_to(goal) <= 1.5, "p=%s steps=%d" % [p, steps])
	ck("the way round took a reasonable time", steps < 60 * 25, str(steps))
	nav.set_gate("g", true)
	p = Vector2(35.0, 10.0)
	goal = Vector2(35.0, -10.0)
	steps = 0
	while p.distance_to(goal) > 1.5 and steps < 600:
		var d2 := nav.dir_to(p, goal)
		p = nav.clamp_pos(p + d2 * 6.0 * DT, 0.4)
		steps += 1
	ck("an open gate is a direct way", steps < 60 * 5, str(steps))
	var w := nav.clamp_pos(Vector2(30.0, 47.0), 0.4)
	ck("a body in the river is moved out", not nav.is_water(w), str(w))
	# a goal across the river: the bridge is the way
	var nav2 := NavMap.new()
	nav2.build({"size": [200.0, 160.0]}, obstacles())
	p = Vector2(30.0, 30.0)
	goal = Vector2(30.0, 65.0)
	steps = 0
	while p.distance_to(goal) > 2.0 and steps < 60 * 30:
		nav2.pump(300)
		var d3 := nav2.dir_to(p, goal)
		p = nav2.clamp_pos(p + d3 * 6.0 * DT, 0.4)
		steps += 1
	ck("the flow field finds the bridge", p.distance_to(goal) <= 2.0, "p=%s steps=%d" % [p, steps])
	var reg := nav2.register_goal("camp", Vector2(-60.0, 20.0))
	for k in 120:
		nav2.pump(300)
	ck("registered goal becomes ready", nav2.field_ready(reg))
	ck("field direction points toward the goal", nav2.field_dir(reg, Vector2(-30.0, 20.0)).x < -0.5)

# ---------------------------------------------------------------- setup and groups

func test_setup() -> void:
	var m := make(200, 60)
	var sim: CrowdSim = m[0]
	ck("slots allocated", sim.n > 260 and sim.n < 400, str(sim.n))
	ck("eight groups", sim.groups.size() == 8, str(sim.groups.size()))
	var slot_sum := 0
	for g in sim.groups:
		slot_sum += (g["slots"] as PackedInt32Array).size()
		for i in g["slots"]:
			if sim.team[i] != g["team"] or sim.kind[i] != g["kind"]:
				ck("slot keeps team and kind", false, str(i))
				break
	ck("groups cover every slot", slot_sum == sim.n)
	ck("count team 1 close to the campaign", absi(sim.count(1) - 200) <= 3, str(sim.count(1)))
	ck("count team 0 close to the campaign", absi(sim.count(0) - 60) <= 3, str(sim.count(0)))
	var bad := 0
	var wall := 0
	for i in sim.n:
		if sim.active[i] != 0:
			var p := sim.pos_of(i)
			if not is_finite(p.x) or not is_finite(p.y):
				bad += 1
			if not (m[1] as NavMap).is_free(p, 0.1):
				wall += 1
	ck("positions finite", bad == 0)
	ck("nobody starts inside an obstacle", wall == 0, str(wall))
	var n0 := sim.count(1)
	var made := sim.spawn_wave(1, Vector2(0.0, -60.0), 30, {"mix": {"spear": 0.5, "sword": 0.5}, "order": "hunt"})
	ck("spawn_wave makes soldiers", made > 20, str(made))
	ck("count grows with the wave", sim.count(1) == n0 + made, "%d %d %d" % [sim.count(1), n0, made])
	var archers := sim.spawn_wave(1, Vector2(10.0, -60.0), 4, {"kind": "archer"})
	ck("kind override", archers == 4 and sim.count(1, CrowdSim.K.ARCHER) >= 4, str(archers))
	var gs := sim.spawn_wave(0, Vector2(0.0, 50.0), 12, {"order": "hold", "squad": "gate_guard", "tag": "guards"})
	ck("squad name and tag", gs > 0 and sim.tag_of(sim.last_spawn[0]) == "guards")

# ---------------------------------------------------------------- hits

func test_hits() -> void:
	var m := make(0, 0)
	var sim: CrowdSim = m[0]
	var pl := player_at(0.0, 30.0)
	sim.step(DT, [pl])
	var centre := Vector2(0.0, 20.0)
	var spots := [Vector2(0.0, 22.0), Vector2(1.0, 22.0), Vector2(-1.0, 23.0), Vector2(0.0, 26.0), Vector2(8.0, 20.0)]
	var ids: Array[int] = []
	for s in spots:
		sim.spawn_wave(1, s, 1, {"kind": "spear", "order": "hold", "spread": 0.1})
		ids.append(sim.last_spawn[0])
	var h := {"shape": "arc", "range": 3.0, "arc": 60.0, "dmg": 10.0, "knock": 4.0, "launch": 0.0, "stun": 0.4, "heavy": false}
	var kos0 := sim.kos
	var pts := sim.apply_hit(0, centre, Vector2(0.0, 1.0), h)
	ck("arc hits the three in front", pts.size() == 3, str(pts.size()))
	ck("hit sets the HIT state", sim.state[ids[0]] == CrowdSim.S.HIT, str(sim.state[ids[0]]))
	ck("the soldier behind the range is untouched", sim.hp[ids[3]] == CrowdSim.K_HP[0])
	ck("hit lowers hp", is_equal_approx(sim.hp[ids[0]], CrowdSim.K_HP[0] - 10.0))
	ck("knock moves along the hit direction", sim.vz[ids[0]] > 2.0, str(sim.vz[ids[0]]))
	h["launch"] = 6.0
	h["dmg"] = 5.0
	sim.apply_hit(0, centre, Vector2(0.0, 1.0), h)
	ck("launch gives AIR", sim.state[ids[0]] == CrowdSim.S.AIR and sim.vy[ids[0]] > 3.0)
	for k in 60 * 4:
		sim.step(DT, [pl])
	ck("a launched soldier lands and gets up", sim.state[ids[0]] != CrowdSim.S.AIR and sim.y[ids[0]] == 0.0)
	# kill: put the first three back in front of the hero, standing
	for k in 3:
		var sid: int = ids[k]
		sim.px[sid] = (spots[k] as Vector2).x
		sim.pz[sid] = (spots[k] as Vector2).y
		sim.state[sid] = CrowdSim.S.IDLE
		sim.hp[sid] = 40.0
		sim.vx[sid] = 0.0
		sim.vz[sid] = 0.0
	h["dmg"] = 100.0
	h["launch"] = 0.0
	h["knock"] = 2.0
	sim.step(DT, [pl])
	sim.apply_hit(0, centre, Vector2(0.0, 1.0), h)
	var evs := sim.step(DT, [pl])
	var deaths := 0
	for e in evs:
		if e["type"] == "death":
			deaths += 1
			ck("death event has by_player", e["by_player"] == true)
	ck("kills counted", sim.kos - kos0 >= 3, str(sim.kos - kos0))
	ck("death events", deaths >= 3, str(deaths))
	var kos1 := sim.kos
	sim.apply_hit(0, centre, Vector2(0.0, 1.0), h)
	ck("no double kill", sim.kos == kos1)
	# the enemy side hits the player side: no K.O. for the player
	sim.spawn_wave(0, Vector2(30.0, 30.0), 1, {"kind": "spear", "order": "hold", "spread": 0.1})
	var al: int = sim.last_spawn[0]
	sim.apply_hit(1, Vector2(30.0, 28.5), Vector2(0.0, 1.0), {"shape": "arc", "range": 3.0, "arc": 90.0, "dmg": 100.0, "knock": 1.0})
	ck("an ally soldier dies but kos stays", sim.hp[al] <= 0.0 and sim.kos == kos1)
	# a pull (negative knock) does not carry past the origin
	sim.spawn_wave(1, Vector2(0.0, 12.0), 1, {"kind": "spear", "order": "hold", "spread": 0.1})
	var j: int = sim.last_spawn[0]
	var pull := {"shape": "ring", "range": 12.0, "inner": 1.0, "dmg": 1.0, "knock": -20.0, "launch": 0.0, "stun": 0.3}
	sim.apply_hit(0, Vector2(0.0, 20.0), Vector2(0.0, 1.0), pull)
	for k in 40:
		sim.step(DT, [pl])
	ck("negative knock pulls toward the origin", sim.pz[j] > 14.0 and sim.pz[j] < 20.5, str(sim.pos_of(j)))
	# shape parity with HitShape
	var mism := 0
	var shapes := [{"shape": "arc", "range": 4.0, "arc": 50.0}, {"shape": "circle", "range": 3.0, "offset": 2.0}, {"shape": "line", "range": 6.0, "width": 2.0},
		{"shape": "ring", "range": 6.0, "inner": 3.0}, {"shape": "cone_far", "range": 9.0, "from": 4.0, "arc": 40.0}]
	var rng := RandomNumberGenerator.new()
	rng.seed = 5
	for k in 100:
		var sm := make(0, 0)
		var s2: CrowdSim = sm[0]
		var pp := Vector2(rng.randf_range(-9.0, 9.0), rng.randf_range(-9.0, 9.0))
		s2.spawn_wave(1, Vector2(0.0, -40.0), 1, {"kind": "spear", "order": "hold", "spread": 0.1})
		var sid: int = s2.last_spawn[0]
		s2.px[sid] = pp.x
		s2.pz[sid] = pp.y
		var hh: Dictionary = (shapes[k % 5] as Dictionary).duplicate()
		hh["dmg"] = 1.0
		var got := s2.apply_hit(0, Vector2.ZERO, Vector2(0.0, 1.0), hh).size() == 1
		var want := HitShape.hits(hh, Vector2.ZERO, Vector2(0.0, 1.0), pp, 0.35)
		if got != want:
			mism += 1
		if k >= 40:
			break
	ck("shapes agree with HitShape", mism <= 1, str(mism))

# ---------------------------------------------------------------- shield

func test_shield() -> void:
	var m := make(0, 0)
	var sim: CrowdSim = m[0]
	var pl := player_at(0.0, 30.0)
	sim.spawn_wave(1, Vector2(30.0, 20.0), 1, {"kind": "sword", "order": "hold", "spread": 0.1})
	var sw: int = sim.last_spawn[0]
	sim.px[sw] = 30.0
	sim.pz[sw] = 20.0
	sim.yaw[sw] = PI
	sim.state[sw] = CrowdSim.S.BLOCK
	sim.timer[sw] = 0.0
	sim.dur[sw] = 5.0
	sim.shield[sw] = 1.0
	var hp0 := sim.hp[sw]
	var evs := []
	sim.apply_hit(0, Vector2(30.0, 18.5), Vector2(0.0, 1.0), {"shape": "arc", "range": 3.0, "arc": 90.0, "dmg": 8.0, "knock": 1.0, "launch": 0.0})
	ck("shield blocks a light front hit", sim.hp[sw] == hp0, "%s %s" % [sim.hp[sw], hp0])
	sim.state[sw] = CrowdSim.S.BLOCK
	sim.shield[sw] = 1.0
	sim.apply_hit(0, Vector2(30.0, 18.5), Vector2(0.0, 1.0), {"shape": "arc", "range": 3.0, "arc": 90.0, "dmg": 8.0, "knock": 1.0, "launch": 0.0, "break": 30.0})
	ck("a guard break hurts and staggers", sim.hp[sw] < hp0 and sim.state[sw] == CrowdSim.S.STAGGER, "%s st=%d" % [sim.hp[sw], sim.state[sw]])
	# from behind a shield does not help
	sim.state[sw] = CrowdSim.S.BLOCK
	sim.shield[sw] = 1.0
	var hp1 := sim.hp[sw]
	sim.apply_hit(0, Vector2(30.0, 21.5), Vector2(0.0, -1.0), {"shape": "arc", "range": 3.0, "arc": 90.0, "dmg": 8.0, "knock": 1.0, "launch": 0.0})
	ck("a hit from behind goes through the shield", sim.hp[sw] < hp1)

# ---------------------------------------------------------------- orders

func test_orders() -> void:
	var m := make(0, 0)
	var sim: CrowdSim = m[0]
	var nav: NavMap = m[1]
	var pl := player_at(0.0, 60.0)
	sim.spawn_wave(1, Vector2(-60.0, -60.0), 20, {"order": "advance", "pos": Vector2(60.0, -60.0)})
	for k in 60 * 30:
		sim.step(DT, [pl])
	var cx := 0.0
	var c := 0
	for i in sim.n:
		if sim.active[i] != 0 and sim.hp[i] > 0.0:
			cx += sim.px[i]
			c += 1
	ck("an advance order moves the squad", c > 0 and cx / float(c) > 20.0, "mean x %s of %d" % [cx / maxf(c, 1), c])
	var inside := 0
	for i in sim.n:
		if sim.active[i] != 0 and not nav.is_free(sim.pos_of(i), 0.05):
			inside += 1
	ck("nobody ends inside an obstacle", inside == 0, str(inside))
	sim.order_team(1, "retreat", {})
	for k in 60 * 40:
		sim.step(DT, [pl])
	ck("retreating soldiers leave the map", sim.count(1) < 5, str(sim.count(1)))
	# a hold order keeps a garrison at its place until the player comes near
	var m2 := make(0, 0)
	var s2: CrowdSim = m2[0]
	s2.spawn_wave(1, Vector2(60.0, -50.0), 10, {"order": "hold", "spread": 5.0})
	var pl2 := player_at(-60.0, 60.0)
	for k in 60 * 20:
		s2.step(DT, [pl2])
	var far := 0
	for i in s2.n:
		if s2.active[i] == 1 and s2.team[i] == 1 and s2.pos_of(i).distance_to(Vector2(60.0, -50.0)) > 12.0:
			far += 1
	ck("a hold squad stays", far == 0, str(far))
	pl2.position = Vector3(50.0, 0.0, -40.0)
	for k in 60 * 12:
		s2.step(DT, [pl2])
	var close := 0
	for i in s2.n:
		if s2.active[i] == 1 and s2.team[i] == 1 and s2.pos_of(i).distance_to(pl2.pos2()) < 12.0:
			close += 1
	ck("a hold squad engages an intruder", close >= 5, str(close))
	# soldiers walk around a wall to a hunted fighter
	var m3 := make(0, 0)
	var s3: CrowdSim = m3[0]
	s3.spawn_wave(1, Vector2(0.0, 12.0), 10, {"order": "hunt", "spread": 3.0})
	var pl3 := player_at(0.0, -12.0)
	for k in 60 * 40:
		s3.step(DT, [pl3])
	var got := 0
	for i in s3.n:
		if s3.active[i] == 1 and s3.team[i] == 1 and s3.hp[i] > 0.0 and s3.pos_of(i).distance_to(pl3.pos2()) < 10.0:
			got += 1
	ck("hunters walk around the wall to the player", got >= 6, str(got))

# ---------------------------------------------------------------- rules of fairness per difficulty

func test_rules(difficulty: String, cap: int) -> void:
	var m := make(150, 40, difficulty)
	var sim: CrowdSim = m[0]
	var pl := player_at(0.0, 25.0)
	var wind := {}
	var started := {}
	var warned := {}
	var min_wind := 9.0
	var max_att := 0
	var strikes := 0
	var off_strikes := 0
	var off_warned := 0
	var sectors := {}
	var t := 0.0
	for f in 60 * 70:
		t += DT
		pl.position = Vector3(10.0 * sin(t * 0.25), 0.0, 25.0 + 6.0 * cos(t * 0.25))
		pl.vel = Vector2(10.0 * 0.25 * cos(t * 0.25), -6.0 * 0.25 * sin(t * 0.25))
		var cam := pl.pos2() + Vector2(0.0, 8.0)
		sim.set_view(cam, Vector2(0.0, -1.0))
		var evs := sim.step(DT, [pl])
		for e in evs:
			var ty := str(e["type"])
			var i := int(e["i"])
			if ty == "windup" and e["target"] != null:
				wind[i] = t
			elif ty == "warn":
				warned[i] = t
			elif ty == "strike":
				var kd := str(e["kind"])
				if kd == "arrow" or kd == "volley":
					continue
				strikes += 1
				if wind.has(i):
					min_wind = minf(min_wind, t - float(wind[i]))
				elif warned.has(i):
					min_wind = minf(min_wind, t - float(warned[i]))
					off_warned += 1
				else:
					off_strikes += 1
		if f % 6 == 0:
			var a := 0
			for i in sim.n:
				if sim.active[i] == 1 and sim.commit[i] == 1 and sim.slot_f[i] == 0:
					a += 1
					if sim.state[i] == CrowdSim.S.WINDUP:
						var ang := atan2(sim.pz[i] - pl.position.z, sim.px[i] - pl.position.x)
						sectors[int(((ang + PI) / TAU) * 8.0) % 8] = true
			max_att = maxi(max_att, a)
	var label := "[%s]" % difficulty
	var st := sim.stats()
	print("%s attackers max %d (cap %d), strikes %d (%.1f/min), min windup %.2f s, strikes without any windup event %d, sectors seen %d, tick thinks %d updates %d" %
		[label, max_att, cap, strikes, float(strikes) * 60.0 / 70.0, min_wind, off_strikes, sectors.size(), sim.thinks, sim.updates])
	ck("%s attackers within the cap" % label, max_att <= cap, str(max_att))
	ck("%s attackers rise toward the cap when pressed" % label, max_att >= mini(cap, 2), str(max_att))
	ck("%s windup of at least 0.45 s before every blow" % label, min_wind >= 0.44, str(min_wind))
	ck("%s every blow had a windup or a warning" % label, off_strikes == 0, str(off_strikes))
	ck("%s soldiers attacked" % label, strikes >= 2, str(strikes))
	ck("%s attacks come from several directions" % label, sectors.size() >= 3, str(sectors.size()))

# ---------------------------------------------------------------- events

func test_events() -> void:
	var m := make(80, 20, "hard")
	var sim: CrowdSim = m[0]
	var pl := player_at(0.0, 25.0)
	var kinds := {}
	for f in 60 * 45:
		sim.set_view(pl.pos2() + Vector2(0.0, 8.0), Vector2(0.0, -1.0))
		for e in sim.step(DT, [pl]):
			kinds[str(e["type"])] = int(kinds.get(str(e["type"]), 0)) + 1
	print("[events hard 45 s] %s" % [kinds])
	ck("windups happen", kinds.has("windup"))
	ck("arrows are shot", kinds.has("shot"))
	# panic after musou and an officer's defeat
	var m2 := make(100, 0)
	var s2: CrowdSim = m2[0]
	var pl2 := player_at(0.0, 25.0)
	s2.spawn_wave(1, Vector2(0.0, 18.0), 20, {"order": "hunt", "spread": 4.0})
	for k in 60 * 3:
		s2.step(DT, [pl2])
	s2.notify("musou", {"team": 0, "pos": Vector2(0.0, 25.0), "radius": 14.0})
	var panic := 0
	for i in s2.n:
		if s2.active[i] == 1 and s2.state[i] == CrowdSim.S.PANIC:
			panic += 1
	ck("a musou makes enemies panic", panic >= 5, str(panic))
	var mo := s2.morale[1]
	s2.notify("officer_defeated", {"team": 1, "pos": Vector2(0.0, 18.0), "id": "x"})
	ck("an officer's defeat lowers morale", s2.morale[1] < mo)
	# rout at low morale
	s2.notify("morale", {"team": 1, "delta": -0.9})
	for k in 60 * 5:
		s2.step(DT, [pl2])
	var run_away := 0
	for i in s2.n:
		if s2.active[i] == 1 and s2.team[i] == 1 and s2.hp[i] > 0.0 and (s2.state[i] == CrowdSim.S.PANIC or s2.q_mode[maxi(s2.sq[i], 0)] == CrowdSim.M.RETREAT):
			run_away += 1
	ck("a routed side retreats", run_away >= 10, str(run_away))

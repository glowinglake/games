extends RefCounted
## gdsim test for scripts/battle/director.gd (class Director).
## Mock battle, mock sim (records every call), fabricated campaigns for every objective, event, do and lose type,
## then a 10 minute pacing run with a scripted player and a timing run with 300 soldiers.
## Run: python3 tools/check/gdsim.py tools/check/tests/ai_director.gd

# ---------------------------------------------------------------- mocks

class MockFighter extends RefCounted:
	var team := 0
	var player := false
	var hp := 100.0
	var hp_max := 100.0
	var officer_id := ""
	var boss := false
	var p := Vector2.ZERO
	var fwd := Vector2(0.0, 1.0)
	var dead := false
	var phase := "idle"
	var guarding := false
	var speed := 0.0
	var hero_id := ""
	var data := {"name": "Hero", "name_cn": ""}

	func pos2() -> Vector2:
		return p

	func forward2() -> Vector2:
		return fwd

	func alive() -> bool:
		return (not dead) and hp > 0.0


class MockNav extends RefCounted:
	var walls: Array = []

	func is_free(p: Vector2, r: float) -> bool:
		for w in walls:
			if (w as Rect2).grow(r).has_point(p):
				return false
		return true


class MockSim extends RefCounted:
	var kos := 0
	var morale := PackedFloat32Array([0.9, 0.9])
	var pressure := 0.0
	var px: Array = []
	var team_a: Array = []
	var kind_a: Array = []
	var mode_a: Array = []
	var goal_a: Array = []
	var live: Array = []
	var free_slots: Array = []
	var n_live := 0
	var calls: Array = []
	var morale_log: Array = []
	var waves: Array = []
	var pressure_calls := 0
	var q_calls := 0
	var bases_last: Array = []
	var probe = null
	var slot_cap := 100000

	func add(team: int, kind: int, p: Vector2, mode: int = 0, goal: Vector2 = Vector2.ZERO) -> int:
		var i: int = 0
		if free_slots.size() > 0:
			i = free_slots.pop_back()
			px[i] = p
			team_a[i] = team
			kind_a[i] = kind
			mode_a[i] = mode
			goal_a[i] = goal
			live[i] = true
		else:
			i = px.size()
			px.append(p)
			team_a.append(team)
			kind_a.append(kind)
			mode_a.append(mode)
			goal_a.append(goal)
			live.append(true)
		n_live += 1
		return i

	func kill_index(i: int) -> void:
		if live[i]:
			live[i] = false
			free_slots.append(i)
			n_live -= 1

	func count(team: int, kind: int = -1) -> int:
		q_calls += 1
		var cnt := 0
		for i in range(px.size()):
			if live[i] and team_a[i] == team and (kind < 0 or kind_a[i] == kind):
				cnt += 1
		return cnt

	func count_in_circle(team: int, c: Vector2, r: float, kind: int = -1) -> int:
		q_calls += 1
		var r2: float = r * r
		var cnt := 0
		for i in range(px.size()):
			if not live[i] or team_a[i] != team:
				continue
			if kind >= 0 and kind_a[i] != kind:
				continue
			if (px[i] as Vector2).distance_squared_to(c) <= r2:
				cnt += 1
		return cnt

	func set_pressure(p: float) -> void:
		pressure = p
		pressure_calls += 1

	func set_bases(arr: Array) -> void:
		bases_last = arr.duplicate(true)
		calls.append({"fn": "set_bases", "bases": bases_last})

	func order_team(team: int, order: String, params: Dictionary = {}) -> void:
		calls.append({"fn": "order_team", "team": team, "order": order, "params": params})

	func order_squad(squad: String, order: String, params: Dictionary = {}) -> void:
		calls.append({"fn": "order_squad", "squad": squad, "order": order, "params": params})

	func notify(event: String, info: Dictionary) -> void:
		calls.append({"fn": "notify", "event": event, "info": info})
		if event == "morale":
			var t: int = int(info["team"])
			morale[t] = clampf(morale[t] + float(info["delta"]), 0.0, 1.0)
			morale_log.append({"team": t, "delta": float(info["delta"])})

	func spawn_wave(team: int, pos: Vector2, count_: int, opts: Dictionary = {}) -> int:
		var n: int = mini(count_, slot_cap - n_live)
		var phase := ""
		if probe != null:
			phase = probe.pace_phase
		waves.append({"team": team, "pos": pos, "count": count_, "n": n, "opts": opts, "phase": phase})
		var mode := 0
		var goal := Vector2.ZERO
		var order: String = str(opts.get("order", "hunt"))
		if order == "hunt":
			mode = 1
		elif order == "advance":
			mode = 2
			goal = opts.get("pos", pos)
		for k in range(n):
			var a: float = float(k) * 2.399963
			add(team, 0, pos + Vector2(cos(a), sin(a)) * (1.5 + float(k) * 0.35), mode, goal)
		return n

	func step(dt: float, target: Vector2) -> void:
		for i in range(px.size()):
			if not live[i]:
				continue
			var m: int = mode_a[i]
			if m == 0:
				continue
			var tgt: Vector2 = target
			var stop: float = 1.5 + float(i % 5) * 0.7
			if m == 2:
				tgt = goal_a[i]
				stop = 2.0
			var d: Vector2 = tgt - (px[i] as Vector2)
			var dl: float = d.length()
			if dl > stop:
				px[i] = (px[i] as Vector2) + d / dl * minf(4.0 * dt, dl - stop)
			elif m == 2:
				mode_a[i] = 1

	func nearest_enemy(p: Vector2, maxd: float) -> int:
		var best := -1
		var bd: float = maxd * maxd
		for i in range(px.size()):
			if live[i] and team_a[i] == 1:
				var d2: float = (px[i] as Vector2).distance_squared_to(p)
				if d2 <= bd:
					bd = d2
					best = i
		return best


class MockBattle extends RefCounted:
	var player = null
	var fighters: Array = []
	var sim = null
	var nav = null
	var difficulty := "normal"
	var time := 0.0
	var kos := 0
	var damage_taken := 0.0
	var cfg := {}


class TestRig extends RefCounted:
	var battle := MockBattle.new()
	var sim := MockSim.new()
	var nav := MockNav.new()
	var player := MockFighter.new()
	var dr := Director.new()
	var cmds: Array = []
	var kill_acc := 0.0
	var tick_n := 0
	var kos_total := 0

	# JSON gives floats for every number: feed the Director the same
	func jsonify(v: Variant) -> Variant:
		if v is int:
			return float(v)
		if v is Dictionary:
			var d: Dictionary = {}
			for k in (v as Dictionary).keys():
				d[k] = jsonify((v as Dictionary)[k])
			return d
		if v is Array:
			var a: Array = []
			for x in (v as Array):
				a.append(jsonify(x))
			return a
		return v

	func start(camp: Dictionary, difficulty: String = "normal", cfg: Dictionary = {}) -> void:
		battle.cfg = cfg
		player.data = {"name": "Zhao Yun", "name_cn": "", "courtesy": "Zilong"}
		player.hero_id = "zhao_yun"
		player.player = true
		player.p = Vector2(0.0, 60.0)
		battle.player = player
		battle.fighters.append(player)
		battle.sim = sim
		battle.nav = nav
		battle.difficulty = difficulty
		sim.probe = dr
		dr.setup(jsonify(camp) as Dictionary, battle)

	func add_officer(id: String, team: int, pos: Vector2, boss: bool = false) -> MockFighter:
		var f := MockFighter.new()
		f.team = team
		f.officer_id = id
		f.p = pos
		f.boss = boss
		battle.fighters.append(f)
		return f

	func officer(id: String) -> MockFighter:
		for f in battle.fighters:
			if (f as MockFighter).officer_id == id:
				return f
		return null

	func kill_officer(id: String, with_notify: bool) -> void:
		var f: MockFighter = officer(id)
		f.dead = true
		if with_notify:
			dr.notify("officer_dead", {"id": id, "team": f.team})

	func run(seconds: float, dt: float = 0.1) -> void:
		var n: int = int(round(seconds / dt))
		for i in range(n):
			tick_once(dt, false)

	func tick_once(dt: float, bot: bool) -> void:
		battle.time += dt
		tick_n += 1
		if bot:
			if tick_n % 2 == 0:
				sim.step(dt * 2.0, player.p)
				bot_step(dt * 2.0)
		else:
			sim.step(dt, player.p)
		dr.tick(dt)
		for c in dr.drain():
			cmds.append(c)

	func kill_enemy(i: int) -> void:
		sim.kill_index(i)
		kos_total += 1
		battle.kos += 1
		dr.notify("kill", {"n": 1})

	func bot_step(dt: float) -> void:
		var pp: Vector2 = player.p
		var n5 := 0
		var near := -1
		var nd: float = 1.0e9
		for i in range(sim.px.size()):
			if sim.live[i] and sim.team_a[i] == 1:
				var d: float = (sim.px[i] as Vector2).distance_to(pp)
				if d <= 5.0:
					n5 += 1
				if d < nd:
					nd = d
					near = i
		var rate: float = 1.4 if n5 >= 6 else 0.3
		if nd <= 8.0:
			kill_acc += rate * dt
			while kill_acc >= 1.0:
				kill_acc -= 1.0
				var t: int = sim.nearest_enemy(pp, 8.0)
				if t < 0:
					break
				kill_enemy(t)
		else:
			kill_acc = 0.0
		if n5 < 6 and near >= 0 and nd > 3.0:
			var dir: Vector2 = ((sim.px[near] as Vector2) - pp).normalized()
			var np: Vector2 = pp + dir * 6.5 * dt
			np.x = clampf(np.x, -95.0, 95.0)
			np.y = clampf(np.y, -75.0, 75.0)
			player.p = np
			player.fwd = dir

	func says() -> Array:
		var out: Array = []
		for c in cmds:
			if c["type"] == "say":
				out.append(c["text"])
		return out

	func of_type(t: String) -> Array:
		var out: Array = []
		for c in cmds:
			if c["type"] == t:
				out.append(c)
		return out

	func said_count(text: String) -> int:
		var n := 0
		for s in says():
			if s == text:
				n += 1
		return n

	func has_message(part: String, kind: String) -> bool:
		for c in cmds:
			if c["type"] == "message" and str(c["text"]).contains(part) and c["kind"] == kind:
				return true
		return false

	func obj(id: String) -> Dictionary:
		for o in dr.objectives:
			if o["id"] == id:
				return o
		return {}

	func scatter(count: int, seed_v: int, team: int = 1, min_dist: float = 50.0) -> void:
		var rng := RandomNumberGenerator.new()
		rng.seed = seed_v
		var made := 0
		while made < count:
			var p := Vector2(rng.randf_range(-95.0, 95.0), rng.randf_range(-75.0, 75.0))
			if p.distance_to(player.p) >= min_dist:
				sim.add(team, 0, p)
				made += 1


# ---------------------------------------------------------------- harness

var rows: Array = []
var fails := 0


func ck(group: String, name: String, cond: bool, detail: String = "") -> bool:
	rows.append([group, name, cond, detail])
	if not cond:
		fails += 1
		print("FAIL [", group, "] ", name, " ", detail)
	return cond


func table(group: String) -> void:
	print("")
	print("== ", group, " ==")
	for r in rows:
		if r[0] == group:
			print("  ", str(r[1]).rpad(44), "yes" if r[2] else "NO", "  ", r[3])


func camp(extra: Dictionary = {}) -> Dictionary:
	var c: Dictionary = {
		"id": "t",
		"map": {"size": [200, 160], "seed": 7, "areas": [{"id": "hill", "pos": [-40, 30], "radius": 8}]},
		"start": {"pos": [0, 60], "yaw": 180},
		"soldiers": {"enemy": 100, "ally": 30, "mix": {"spear": 0.6, "sword": 0.25, "archer": 0.1, "captain": 0.05}},
		"bases": [], "officers": [], "objectives": [], "lose": [{"type": "player_dead"}], "events": [],
		"rewards": {"gold": 500, "xp": 300}, "par": {"time": 480, "kos": 400}}
	for k in extra.keys():
		c[k] = extra[k]
	return c


func never() -> Dictionary:
	return {"id": "never", "type": "survive", "time": 99999, "text": "Endure"}


func mk(extra: Dictionary, difficulty: String = "normal") -> TestRig:
	var r := TestRig.new()
	r.start(camp(extra), difficulty)
	return r


func kills(r: TestRig, n: int) -> void:
	for i in range(n):
		r.kos_total += 1
		r.dr.notify("kill", {"n": 1})


# ---------------------------------------------------------------- objectives

func t_defeat() -> void:
	var g := "objective"
	var officers: Array = [
		{"id": "e1", "hero": "xiahou_en", "team": "enemy", "pos": [10, 10], "ai": "duelist", "arrive": "start",
			"lines": {"taunt": "t1", "low": "l1", "defeat": "d1"}},
		{"id": "e2", "team": "enemy", "pos": [20, 10], "arrive": "start", "generic": {"name": "Cao Ren"}},
		{"id": "e3", "hero": "zhang_liao", "team": "enemy", "pos": [30, 10], "arrive": "event", "boss": true, "ai": "charger"}]
	var objs: Array = [
		{"id": "o_single", "type": "defeat", "target": "e1", "text": "Defeat E1"},
		{"id": "o_list", "type": "defeat", "target": ["e1", "e2", "e3"], "count": 2, "text": "Two of three"},
		{"id": "o_all", "type": "defeat", "target": "all_officers", "text": "All officers"}]
	var evs: Array = [
		{"id": "arr", "when": {"type": "time", "t": 2}, "do": [{"type": "spawn_officer", "officer": "e3"}]},
		{"id": "arr2", "when": {"type": "time", "t": 3}, "do": [{"type": "spawn_officer",
			"officer": {"id": "e4", "hero": "lu_bu", "team": "enemy", "pos": [5, 5], "level": 1.3, "ai": "charger",
				"boss": false, "lines": {"taunt": "x"}}}]}]
	var r := mk({"officers": officers, "objectives": objs, "events": evs})
	r.add_officer("e1", 1, Vector2(10, 10))
	r.add_officer("e2", 1, Vector2(20, 10))
	r.run(1.0)
	var ok1: bool = (not r.obj("o_single")["done"]) and r.dr.state == "playing"
	r.kill_officer("e1", true)
	r.run(0.6)
	var ok2: bool = r.obj("o_single")["done"] and (not r.obj("o_list")["done"]) and r.obj("o_list")["have"] == 1
	var ok2b: bool = r.said_count("d1") == 1
	r.kill_officer("e2", false)
	r.run(0.6)
	var ok3: bool = r.obj("o_list")["done"] and (not r.obj("o_all")["done"]) and r.dr.state == "playing"
	r.run(3.0)
	var spawns: Array = r.of_type("spawn_officer")
	var ok4: bool = spawns.size() == 2
	var s0: Dictionary = spawns[0] if spawns.size() > 0 else {}
	var ok4b: bool = s0.get("id", "") == "e3" and s0.get("hero", "") == "zhang_liao" and s0.get("team", -1) == 1 \
		and s0.get("pos", Vector2.ZERO) == Vector2(30, 10) and s0.get("boss", false) == true
	var s1: Dictionary = spawns[1] if spawns.size() > 1 else {}
	var ok4c: bool = s1.get("id", "") == "e4" and s1.get("hero", "") == "lu_bu" and absf(float(s1.get("level", 0.0)) - 1.3) < 0.001 \
		and s1.get("ai", "") == "charger"
	r.add_officer("e3", 1, Vector2(30, 10), true)
	r.add_officer("e4", 1, Vector2(5, 5))
	r.kill_officer("e3", true)
	r.run(0.6)
	var ok5: bool = (not r.obj("o_all")["done"]) and r.dr.state == "playing"
	var bossm: bool = false
	for m in r.sim.morale_log:
		if m["team"] == 1 and absf(m["delta"] + 0.30) < 0.0001:
			bossm = true
	r.kill_officer("e4", true)
	r.run(0.6)
	var ok6: bool = r.obj("o_all")["done"] and r.dr.state == "victory"
	var res: Dictionary = r.dr.result({"kos": 10, "time": 60.0, "damage_taken": 0.0})
	var ok7: bool = res["victory"] and res["objectives"]["o_all"] and res["objectives"]["o_single"]
	ck(g, "defeat (id, list+count, all_officers, event officers)", ok1 and ok2 and ok2b and ok3 and ok4 and ok4b and ok4c and ok5 and ok6 and ok7,
		"%s" % [[ok1, ok2, ok2b, ok3, ok4, ok4b, ok4c, ok5, ok6, ok7]])
	ck("morale", "boss officer defeat is stronger (-0.30 vs -0.08)", bossm)


func t_capture() -> void:
	var g := "objective"
	var bases: Array = [{"id": "b1", "name": "West Gate", "pos": [0, 0], "radius": 9, "owner": "enemy", "captain": true}]
	var objs: Array = [{"id": "cap", "type": "capture", "target": "b1", "text": "Take the gate"}]
	var evs: Array = [{"id": "ev", "when": {"type": "base_captured", "id": "b1"},
		"do": [{"type": "say", "speaker": "x", "text": "captured!"}]}]
	var r := mk({"bases": bases, "objectives": objs, "events": evs})
	r.player.p = Vector2(0, 0)
	var cap_i: int = r.sim.add(1, 3, Vector2(1, 1))
	r.sim.add(1, 0, Vector2(3, 3))
	r.run(3.0)
	var ok1: bool = r.dr.bases[0]["owner"] == "enemy" and r.dr.bases[0]["progress"] == 0.0 and r.dr.bases[0]["captain_alive"]
	r.sim.kill_index(cap_i)
	r.run(3.5)
	var pr: float = float(r.dr.bases[0]["progress"])
	var ok2: bool = pr > 0.15 and pr < 0.95 and (not r.dr.bases[0]["captain_alive"]) and r.dr.state == "playing"
	var hs: Dictionary = r.dr.hud_state()
	var ok2b: bool = hs["bases"][0]["capture"] > 0.0 and hs["bases"][0]["owner"] == "enemy"
	r.run(3.5)
	var ok3: bool = r.dr.bases[0]["owner"] == "player" and r.sim.bases_last[0]["owner"] == 0 and r.dr.state == "victory"
	var ok3b: bool = false
	for c in r.sim.calls:
		if c["fn"] == "notify" and c["event"] == "base_captured" and c["info"]["id"] == "b1" and c["info"]["team"] == 0:
			ok3b = true
	var ok3c: bool = r.said_count("captured!") == 1
	var mor: bool = false
	for m in r.sim.morale_log:
		if m["team"] == 1 and absf(m["delta"] + 0.12) < 0.0001:
			mor = true
	ck(g, "capture (captain gate, 4 s fill, set_bases, event)", ok1 and ok2 and ok2b and ok3 and ok3b and ok3c,
		"%s prog=%s" % [[ok1, ok2, ok2b, ok3, ok3b, ok3c], pr])
	ck("morale", "base captured lowers enemy morale (-0.12)", mor)
	# rule checks without captain
	var b2: Array = [{"id": "b2", "pos": [0, 0], "radius": 9, "owner": "enemy", "captain": false}]
	var ra := mk({"bases": b2, "objectives": [never()]})
	ra.player.p = Vector2(0, 0)
	for i in range(5):
		ra.sim.add(1, 0, Vector2(2 + i, 2))
	ra.run(6.0)
	var a_ok: bool = ra.dr.bases[0]["owner"] == "enemy" and ra.dr.bases[0]["progress"] == 0.0 and ra.dr.bases[0]["contested"]
	var rb := mk({"bases": b2, "objectives": [never()]})
	rb.player.p = Vector2(0, 0)
	rb.sim.add(1, 0, Vector2(3, 3))
	rb.sim.add(1, 0, Vector2(-3, 3))
	rb.run(6.0)
	var b_ok: bool = rb.dr.bases[0]["owner"] == "player"
	var rc := mk({"bases": b2, "objectives": [never()]})
	rc.player.p = Vector2(0, 0) + Vector2(60, 0)
	for i in range(3):
		rc.sim.add(0, 0, Vector2(1 + i, 1))
	rc.run(6.0)
	var c_ok: bool = rc.dr.bases[0]["owner"] == "enemy" and rc.dr.bases[0]["progress"] == 0.0      # 3 allied soldiers alone do not capture
	var rc2 := mk({"bases": b2, "objectives": [never()]})
	rc2.player.p = Vector2(60, 0)
	for i in range(3):
		rc2.sim.add(0, 0, Vector2(1 + i, 1))
	var ao: MockFighter = rc2.add_officer("ally_off", 0, Vector2(1, 0))
	rc2.run(6.0)
	c_ok = c_ok and rc2.dr.bases[0]["owner"] == "player"            # with a live allied officer inside they do
	var rc3 := mk({"bases": [{"id": "b2", "pos": [0, 0], "radius": 9, "owner": "enemy", "captain": false, "capture_needs": "soldiers"}], "objectives": [never()]})
	rc3.player.p = Vector2(60, 0)
	for i in range(3):
		rc3.sim.add(0, 0, Vector2(1 + i, 1))
	rc3.run(6.0)
	c_ok = c_ok and rc3.dr.bases[0]["owner"] == "player" and ao != null      # capture_needs soldiers keeps the old rule
	var rd := mk({"bases": b2, "objectives": [never()]})
	rd.player.p = Vector2(0, 0)
	rd.run(2.0)
	var mid: float = float(rd.dr.bases[0]["progress"])
	for i in range(5):
		rd.sim.add(1, 0, Vector2(2 + i, 2))
	rd.run(3.0)
	var d_ok: bool = mid > 0.3 and mid < 0.7 and float(rd.dr.bases[0]["progress"]) == 0.0 and rd.dr.bases[0]["owner"] == "enemy"
	ck(g, "capture rules (>2 enemies block, <=2 ok, 3 allied soldiers need an officer or capture_needs soldiers, drain)", a_ok and b_ok and c_ok and d_ok,
		"%s mid=%s" % [[a_ok, b_ok, c_ok, d_ok], mid])


func t_reach() -> void:
	var g := "objective"
	var objs: Array = [
		{"id": "r1", "type": "reach", "target": [30, 30, 5], "text": "r1"},
		{"id": "r2", "type": "reach", "target": "hill", "text": "r2"},
		{"id": "r3", "type": "reach", "target": "gate_x", "text": "r3"}]
	var r := mk({"objectives": objs})
	r.run(1.0)
	var ok0: bool = (not r.obj("r1")["done"]) and r.obj("r1")["pos"] == Vector2(30, 30)
	r.player.p = Vector2(30, 32)
	r.run(0.6)
	var ok1: bool = r.obj("r1")["done"] and (not r.obj("r2")["done"])
	r.player.p = Vector2(-40, 30)
	r.run(0.6)
	var ok2: bool = r.obj("r2")["done"] and r.dr.state == "playing"
	r.dr.notify("enter", {"area": "gate_x"})
	r.run(0.6)
	var ok3: bool = r.obj("r3")["done"] and r.dr.state == "victory"
	var ok4: bool = false
	for w in r.dr.warnings:
		if str(w).contains("r3"):
			ok4 = true
	ck(g, "reach (area [x,z,r], area id, enter notify)", ok0 and ok1 and ok2 and ok3 and ok4, "%s" % [[ok0, ok1, ok2, ok3, ok4]])


func t_survive() -> void:
	var g := "objective"
	var r := mk({"objectives": [{"id": "s", "type": "survive", "time": 20, "text": "Hold"}]})
	r.run(19.0)
	var ok1: bool = r.dr.state == "playing" and r.dr.time_kind == "survive" and r.dr.time_left > 0.3 and r.dr.time_left < 1.8
	var ok1b: bool = r.obj("s")["progress"] > 0.9 and r.obj("s")["progress"] < 1.0
	r.run(2.0)
	var ok2: bool = r.dr.state == "victory"
	ck(g, "survive (time, time_left, victory)", ok1 and ok1b and ok2, "%s tl=%s" % [[ok1, ok1b, ok2], r.dr.time_left])


func t_protect() -> void:
	var g := "objective"
	var liu: Array = [{"id": "liu", "hero": "liu_bei", "team": "player", "pos": [0, 55], "arrive": "start"}]
	# (a) ally dies -> defeat
	var ra := mk({"officers": liu, "objectives": [{"id": "p", "type": "protect", "target": "liu", "text": "Protect Liu"},
		{"id": "k", "type": "kos", "count": 3, "text": "k"}]})
	ra.add_officer("liu", 0, Vector2(0, 55))
	ra.run(1.0)
	var a0: bool = ra.dr.state == "playing" and ra.obj("p")["active"]
	ra.kill_officer("liu", true)
	var a_ok: bool = a0 and ra.dr.state == "defeat" and ra.dr.reason == "ally_dead"
	# (b) time
	var rb := mk({"officers": liu, "objectives": [{"id": "p", "type": "protect", "target": "liu", "time": 15, "text": "p"},
		{"id": "k", "type": "kos", "count": 999, "text": "k"}]})
	rb.add_officer("liu", 0, Vector2(0, 55))
	rb.run(12.0)
	var b0: bool = not rb.obj("p")["done"]
	rb.run(4.0)
	var b_ok: bool = b0 and rb.obj("p")["done"] and rb.dr.state == "playing"
	# (c) after: done when the listed objectives are done
	var rc := mk({"officers": liu, "objectives": [{"id": "k1", "type": "kos", "count": 2, "text": "k1"},
		{"id": "p", "type": "protect", "target": "liu", "after": ["k1"], "text": "p"},
		{"id": "k2", "type": "kos", "count": 999, "text": "k2"}]})
	rc.add_officer("liu", 0, Vector2(0, 55))
	rc.run(1.0)
	var c0: bool = rc.obj("p")["active"] and (not rc.obj("p")["done"])
	kills(rc, 2)
	rc.run(1.0)
	var c_ok: bool = c0 and rc.obj("k1")["done"] and rc.obj("p")["done"] and rc.dr.state == "playing"
	# (d) constraint: victory when the others are done and the ally lives
	var rd := mk({"officers": liu, "objectives": [{"id": "p", "type": "protect", "target": "liu", "text": "p"},
		{"id": "k", "type": "kos", "count": 3, "text": "k"}]})
	rd.add_officer("liu", 0, Vector2(0, 55))
	rd.run(1.0)
	kills(rd, 3)
	rd.run(1.0)
	var d_ok: bool = rd.dr.state == "victory" and rd.dr.result({})["objectives"]["p"]
	ck(g, "protect (ally dies, time, after, constraint)", a_ok and b_ok and c_ok and d_ok, "%s" % [[a_ok, b_ok, c_ok, d_ok]])


func t_kos() -> void:
	var g := "objective"
	var r := mk({"objectives": [{"id": "k", "type": "kos", "count": 5, "text": "KO 5"}]})
	r.run(0.5)
	kills(r, 4)
	r.run(0.6)
	var ok1: bool = (not r.obj("k")["done"]) and r.obj("k")["have"] == 4 and r.obj("k")["label"] == "4/5"
	kills(r, 1)
	r.run(0.6)
	var ok2: bool = r.obj("k")["done"] and r.dr.state == "victory"
	var r2 := mk({"objectives": [{"id": "k", "type": "kos", "count": 5, "text": "KO 5"}]})
	r2.run(0.5)
	r2.dr.notify("ko_count", {"n": 5})
	r2.run(0.6)
	var ok3: bool = r2.dr.state == "victory" and r2.dr.kos == 5
	var r3 := mk({"objectives": [{"id": "k", "type": "kos", "count": 5, "text": "KO 5"}]})
	r3.battle.kos = 5
	r3.run(1.2)
	var ok4: bool = r3.dr.state == "victory"
	ck(g, "kos (kill, ko_count, battle.kos)", ok1 and ok2 and ok3 and ok4, "%s" % [[ok1, ok2, ok3, ok4]])


func t_escort() -> void:
	var g := "objective"
	var liu: Array = [{"id": "liu", "hero": "liu_bei", "team": "player", "pos": [0, 0], "arrive": "start"}]
	var r := mk({"officers": liu, "objectives": [{"id": "esc", "type": "escort", "ally": "liu", "target": [20, 0, 4], "text": "Escort"}]})
	var f: MockFighter = r.add_officer("liu", 0, Vector2(0, 0))
	r.run(1.0)
	var orders: Array = r.of_type("ally_order")
	var ok0: bool = orders.size() == 1 and orders[0]["id"] == "liu" and orders[0]["order"] == "follow" and orders[0]["pos"] == Vector2(20, 0)
	var ok1: bool = (not r.obj("esc")["done"]) and r.obj("esc")["progress"] < 0.05
	f.p = Vector2(10, 0)
	r.run(0.6)
	var pr: float = float(r.obj("esc")["progress"])
	var ok2: bool = pr > 0.4 and pr < 0.8
	f.p = Vector2(18, 1)
	r.run(0.6)
	var ok3: bool = r.obj("esc")["done"] and r.dr.state == "victory"
	# ally dies -> defeat
	var r2 := mk({"officers": liu, "objectives": [{"id": "esc", "type": "escort", "ally": "liu", "target": [20, 0, 4], "text": "Escort"}]})
	r2.add_officer("liu", 0, Vector2(0, 0))
	r2.run(0.6)
	r2.kill_officer("liu", true)
	var ok4: bool = r2.dr.state == "defeat" and r2.dr.reason == "ally_dead"
	# other key style: target = ally id, to = point, mode lead
	var r3 := mk({"officers": liu, "objectives": [{"id": "esc", "type": "escort", "target": "liu", "to": [20, 0, 4], "mode": "lead", "text": "Escort"}]})
	r3.add_officer("liu", 0, Vector2(0, 0))
	r3.run(0.6)
	var o3: Array = r3.of_type("ally_order")
	var ok5: bool = o3.size() == 1 and o3[0]["order"] == "goto" and o3[0]["id"] == "liu"
	ck(g, "escort (ally_order, progress, arrive, ally dies)", ok0 and ok1 and ok2 and ok3 and ok4 and ok5, "%s pr=%s" % [[ok0, ok1, ok2, ok3, ok4, ok5], pr])


func t_defend() -> void:
	var g := "objective"
	var bases: Array = [{"id": "camp", "name": "Camp", "pos": [0, 0], "radius": 9, "owner": "player"}]
	var r := mk({"bases": bases, "objectives": [{"id": "d", "type": "defend_base", "target": "camp", "time": 15, "text": "Hold the camp"}]})
	r.player.p = Vector2(0, 0)
	r.run(14.0)
	var ok1: bool = r.dr.state == "playing" and r.dr.time_kind == "defend" and r.dr.time_left < 2.0
	r.run(2.0)
	var ok2: bool = r.dr.state == "victory"
	# lost base resets the timer (no base_lost lose condition here): 6 enemies in the radius for 7 s
	var r2 := mk({"bases": bases, "objectives": [{"id": "d", "type": "defend_base", "target": "camp", "time": 15, "text": "Hold"}]})
	r2.run(8.0)
	var held: float = float(r2.obj("d")["progress"])
	for i in range(6):
		r2.sim.add(1, 0, Vector2(2 + i, 2))
	r2.run(8.0)
	var ok3: bool = held > 0.4 and r2.dr.bases[0]["owner"] == "enemy" and float(r2.obj("d")["progress"]) == 0.0
	ck(g, "defend_base (time, reset when lost)", ok1 and ok2 and ok3, "%s held=%s" % [[ok1, ok2, ok3], held])


func t_after_add() -> void:
	var g := "objective"
	var objs: Array = [{"id": "o1", "type": "kos", "count": 2, "text": "first"},
		{"id": "o2", "type": "kos", "count": 4, "after": ["o1"], "text": "second"}]
	var evs: Array = [{"id": "add", "when": {"type": "objective", "id": "o2"},
		"do": [{"type": "objective_add", "objective": {"id": "o3", "type": "kos", "count": 6, "text": "third", "main": true}}]}]
	var r := mk({"objectives": objs, "events": evs})
	r.run(0.6)
	var hs: Dictionary = r.dr.hud_state()
	var ok0: bool = hs["objectives"].size() == 1 and hs["objectives"][0]["id"] == "o1" and (not r.obj("o2")["active"])
	kills(r, 2)
	r.run(0.6)
	var ok1: bool = r.obj("o1")["done"] and r.obj("o2")["active"] and r.has_message("Objective: second", "info")
	kills(r, 2)
	r.run(0.6)
	var ok2: bool = r.obj("o2")["done"] and r.obj("o3")["active"] and r.dr.state == "playing"
	kills(r, 2)
	r.run(0.6)
	var ok3: bool = r.dr.state == "victory"
	var ok4: bool = false
	var hs2: Dictionary = r.dr.hud_state()
	for o in hs2["objectives"]:
		if o["id"] == "o1" and o["done"]:
			ok4 = true
	ck(g, "after gating and objective_add (no early victory)", ok0 and ok1 and ok2 and ok3 and ok4, "%s" % [[ok0, ok1, ok2, ok3, ok4]])


# ---------------------------------------------------------------- events

func t_events_when() -> void:
	var g := "event when"
	var officers: Array = [
		{"id": "e1", "team": "enemy", "pos": [10, 10], "arrive": "start"},
		{"id": "e2", "team": "enemy", "pos": [20, 10], "arrive": "start"}]
	var objs: Array = [{"id": "k2", "type": "kos", "count": 2, "main": false, "text": "k2"}, never()]
	var evs: Array = [
		{"id": "ev_start", "when": {"type": "start"}, "do": [{"type": "say", "speaker": "e1", "text": "start"}]},
		{"id": "ev_time", "when": {"type": "time", "t": 5}, "do": [{"type": "say", "speaker": "e1", "text": "time5"}]},
		{"id": "ev_rep", "when": {"type": "time", "t": 4}, "once": false, "do": [{"type": "say", "speaker": "e1", "text": "rep"}]},
		{"id": "ev_once", "when": {"type": "time", "t": 1}, "do": [{"type": "say", "speaker": "e1", "text": "once_default"}]},
		{"id": "ev_obj", "when": {"type": "objective", "id": "k2"}, "do": [{"type": "say", "speaker": "e1", "text": "obj"}]},
		{"id": "ev_off", "when": {"type": "officer_dead", "id": "e1"}, "do": [{"type": "say", "speaker": "e1", "text": "off"}]},
		{"id": "ev_e2", "when": {"type": "officer_dead", "id": "e2"}, "do": [{"type": "say", "speaker": "e1", "text": "e2dead"}]},
		{"id": "ev_any", "when": {"type": "officer_dead", "id": "*"}, "once": false, "do": [{"type": "say", "speaker": "e1", "text": "anyoff"}]},
		{"id": "ev_ep", "when": {"type": "enter", "pos": [40, 0], "radius": 5}, "do": [{"type": "say", "speaker": "e1", "text": "enter_pos"}]},
		{"id": "ev_ea", "when": {"type": "enter", "area": "hill"}, "do": [{"type": "say", "speaker": "e1", "text": "enter_area"}]},
		{"id": "ev_en", "when": {"type": "enter", "area": "gate_n"}, "do": [{"type": "say", "speaker": "e1", "text": "enter_notify"}]},
		{"id": "ev_kos", "when": {"type": "kos", "count": 3}, "do": [{"type": "say", "speaker": "e1", "text": "kos3"}]},
		{"id": "ev_kosr", "when": {"type": "kos", "count": 2}, "once": false, "do": [{"type": "say", "speaker": "e1", "text": "kos_rep"}]},
		{"id": "ev_hp", "when": {"type": "hp_below", "target": "player", "ratio": 0.5}, "do": [{"type": "say", "speaker": "e1", "text": "hp_player"}]},
		{"id": "ev_hp2", "when": {"type": "hp_below", "target": "e2", "ratio": 0.5}, "do": [{"type": "say", "speaker": "e1", "text": "hp_e2"}]}]
	var r := mk({"officers": officers, "objectives": objs, "events": evs})
	r.add_officer("e1", 1, Vector2(10, 10))
	var e2: MockFighter = r.add_officer("e2", 1, Vector2(20, 10))
	r.run(0.5)
	var w_start: bool = r.said_count("start") == 1 and r.said_count("time5") == 0 and r.said_count("once_default") == 0
	r.run(1.0)
	var d_once: bool = r.said_count("once_default") == 1
	r.run(4.0)
	var w_time: bool = r.said_count("time5") == 1 and r.said_count("rep") == 1
	kills(r, 2)
	r.run(0.6)
	var w_obj: bool = r.said_count("obj") == 1
	var w_kosr1: bool = r.said_count("kos_rep") == 1 and r.said_count("kos3") == 0
	kills(r, 1)
	r.run(0.6)
	var w_kos: bool = r.said_count("kos3") == 1
	kills(r, 1)
	r.run(0.6)
	var w_kosr: bool = w_kosr1 and r.said_count("kos_rep") == 2
	r.kill_officer("e1", true)
	r.run(0.6)
	var w_off: bool = r.said_count("off") == 1 and r.said_count("anyoff") == 1 and r.said_count("e2dead") == 0
	r.player.p = Vector2(40, 1)
	r.run(0.6)
	r.player.p = Vector2(0, 60)
	r.run(0.6)
	r.player.p = Vector2(41, 0)
	r.run(0.6)
	var w_enter_pos: bool = r.said_count("enter_pos") == 1
	r.player.p = Vector2(-40, 31)
	r.run(0.6)
	var w_enter_area: bool = r.said_count("enter_area") == 1
	r.dr.notify("enter", {"area": "gate_n"})
	var w_enter_n: bool = r.said_count("enter_notify") == 0
	r.run(0.3)
	r.dr.notify("enter", {"area": "gate_n"})
	r.run(0.3)
	w_enter_n = r.said_count("enter_notify") == 1
	r.player.hp = 60.0
	r.run(0.6)
	var hp0: bool = r.said_count("hp_player") == 0
	r.player.hp = 40.0
	r.run(0.6)
	var w_hp: bool = hp0 and r.said_count("hp_player") == 1
	e2.hp = 40.0
	r.run(0.6)
	var w_hp2: bool = r.said_count("hp_e2") == 1
	var t_end: float = r.battle.time
	var rep_n: int = r.said_count("rep")
	var w_rep: bool = absi(rep_n - int(floor(t_end / 4.0))) <= 1 and rep_n >= 3
	ck(g, "start", w_start)
	ck(g, "time (+ once default true)", w_time and d_once)
	ck(g, "time once=false repeats", w_rep, "n=%d at t=%.1f" % [rep_n, t_end])
	ck(g, "objective {id}", w_obj)
	ck(g, "officer_dead {id} (+ * wildcard, no false fire)", w_off)
	# base_captured: own rig so that reinforcement waves cannot block the capture
	var bases: Array = [{"id": "b1", "name": "B1", "pos": [0, -30], "radius": 9, "owner": "enemy"}]
	var rbc := mk({"bases": bases, "objectives": [never()], "events": [{"id": "ev_base", "when": {"type": "base_captured", "id": "b1"},
		"do": [{"type": "say", "speaker": "x", "text": "base"}]}]})
	rbc.player.p = Vector2(0, -30)
	rbc.run(5.9)
	var w_base: bool = rbc.said_count("base") == 1 and rbc.dr.bases[0]["owner"] == "player"
	ck(g, "base_captured {id}", w_base)
	ck(g, "enter {pos, radius} (once)", w_enter_pos)
	ck(g, "enter {area} (polled)", w_enter_area)
	ck(g, "enter {area} (notify)", w_enter_n)
	ck(g, "kos {count} (+ once=false every N)", w_kos and w_kosr)
	ck(g, "hp_below {player}", w_hp)
	ck(g, "hp_below {officer id}", w_hp2)


func t_events_do() -> void:
	var g := "event do"
	var officers: Array = [
		{"id": "e1", "hero": "xiahou_en", "team": "enemy", "pos": [10, 10], "arrive": "start", "generic": {"name": "Xiahou En"}},
		{"id": "e3", "hero": "zhang_liao", "team": "enemy", "pos": [30, 10], "arrive": "event", "boss": true, "ai": "charger", "level": 1.2,
			"lines": {"taunt": "tt"}}]
	var acts: Array = [
		{"type": "say", "speaker": "e1", "text": "hello", "time": 3.5},
		{"type": "say", "speaker": {"name": "Zhao Yun", "hero": "zhao_yun", "team": 0}, "text": "dict speaker"},
		{"type": "spawn_officer", "officer": "e3"},
		{"type": "spawn_officer", "officer": {"id": "inl1", "hero": "lu_bu", "team": "enemy", "pos": [5, 5], "level": 1.3, "ai": "duelist", "boss": true}},
		{"type": "spawn_wave", "team": 1, "pos": [30, -20], "count": 12, "mix": {"spear": 1.0}, "order": "advance", "to": [1, 2], "base": "b9"},
		{"type": "open_gate", "id": "gate_w"},
		{"type": "weather", "weather": "rain"},
		{"type": "music", "track": "battle_02"},
		{"type": "objective_add", "objective": {"id": "extra", "type": "kos", "count": 1, "text": "extra"}},
		{"type": "fire_attack", "pos": [1, 2], "radius": 7, "time": 9},
		{"type": "morale", "team": 1, "delta": -0.2},
		{"type": "camera", "pos": [3, 4], "time": 2},
		{"type": "camera", "focus": "e1", "time": 1.5},
		{"type": "retreat", "team": 1},
		{"type": "retreat", "team": 1, "ids": ["e1"]},
		{"type": "order", "team": 0, "order": "advance", "pos": [7, 8]},
		{"type": "ally_order", "id": "liu", "order": "hold", "pos": [1, 1]},
		{"type": "message", "text": "msg", "kind": "warn"}]
	var evs: Array = [{"id": "all", "when": {"type": "start"}, "do": acts},
		{"id": "tm", "when": {"type": "time", "t": 10}, "do": [{"type": "timer", "time": 5}]}]
	var r := mk({"officers": officers, "objectives": [never()], "events": evs})
	r.run(1.0)
	var say1: Dictionary = {}
	var say2: Dictionary = {}
	for c in r.of_type("say"):
		if c["text"] == "hello":
			say1 = c
		if c["text"] == "dict speaker":
			say2 = c
	var d_say: bool = not say1.is_empty() and say1["speaker"]["id"] == "e1" and say1["speaker"]["name"] == "Xiahou En" \
		and say1["speaker"]["hero"] == "xiahou_en" and say1["speaker"]["team"] == 1 and absf(float(say1["time"]) - 3.5) < 0.001 \
		and not say2.is_empty() and say2["speaker"]["name"] == "Zhao Yun" and say2["speaker"]["hero"] == "zhao_yun" and say2["speaker"]["team"] == 0
	var so: Array = r.of_type("spawn_officer")
	var d_spawn: bool = so.size() == 2 and so[0]["id"] == "e3" and so[0]["boss"] == true and so[0]["team"] == 1 \
		and so[0]["pos"] == Vector2(30, 10) and so[1]["id"] == "inl1" and so[1]["hero"] == "lu_bu" and so[1]["pos"] == Vector2(5, 5) \
		and so[1]["ai"] == "duelist" and so[0]["lines"]["taunt"] == "tt" and absf(float(so[1]["level"]) - 1.3) < 0.001
	var wv: Dictionary = r.sim.waves[0] if r.sim.waves.size() > 0 else {}
	var d_wave: bool = not wv.is_empty() and wv["team"] == 1 and wv["pos"] == Vector2(30, -20) and wv["count"] == 12 \
		and wv["opts"]["order"] == "advance" and wv["opts"]["pos"] == Vector2(1, 2) and wv["opts"]["base"] == "b9" and wv["opts"]["mix"]["spear"] == 1.0 \
		and wv["n"] == 12
	var gate: Array = r.of_type("open_gate")
	var d_gate: bool = gate.size() == 1 and gate[0]["id"] == "gate_w"
	var wth: Array = r.of_type("weather")
	var d_weather: bool = wth.size() == 1 and wth[0]["weather"] == "rain"
	var mus: Array = r.of_type("music")
	var d_music: bool = mus.size() == 1 and mus[0]["track"] == "battle_02"
	var d_obj: bool = r.obj("extra").get("active", false) and r.has_message("Objective: extra", "info")
	var fa: Array = r.of_type("fire_attack")
	var d_fire: bool = fa.size() == 1 and fa[0]["pos"] == Vector2(1, 2) and fa[0]["radius"] == 7.0 and fa[0]["time"] == 9.0
	var d_morale: bool = false
	for m in r.sim.morale_log:
		if m["team"] == 1 and absf(m["delta"] + 0.2) < 0.0001:
			d_morale = true
	var cm: Array = r.of_type("camera")
	var d_cam: bool = cm.size() == 2 and cm[0]["pos"] == Vector2(3, 4) and (not cm[0].has("focus")) and cm[0]["time"] == 2.0 \
		and cm[1]["focus"] == "e1" and (not cm[1].has("pos")) and cm[1]["time"] == 1.5
	var rt: Array = r.of_type("retreat")
	var order_retreat: int = 0
	for c in r.sim.calls:
		if c["fn"] == "order_team" and c["order"] == "retreat" and c["team"] == 1:
			order_retreat += 1
	var d_retreat: bool = rt.size() == 2 and rt[0]["team"] == 1 and rt[0]["ids"].size() == 0 and rt[1]["ids"][0] == "e1" and order_retreat == 1
	var d_order: bool = false
	for c in r.sim.calls:
		if c["fn"] == "order_team" and c["order"] == "advance" and c["team"] == 0 and c["params"]["pos"] == Vector2(7, 8):
			d_order = true
	var ao: Array = r.of_type("ally_order")
	var d_ally: bool = ao.size() == 1 and ao[0]["id"] == "liu" and ao[0]["order"] == "hold" and ao[0]["pos"] == Vector2(1, 1)
	var d_msg: bool = r.has_message("msg", "warn")
	# timer: event at t=10 sets a 5 s lose countdown
	r.run(9.6)
	var t0: bool = r.dr.state == "playing"
	var tl: float = r.dr.time_left
	r.run(6.5)
	var d_timer: bool = t0 and r.dr.state == "defeat" and r.dr.reason == "timer" and tl > 3.0 and tl <= 5.0
	ck(g, "say (speaker id and dict, time)", d_say)
	ck(g, "spawn_officer (id and inline def)", d_spawn)
	ck(g, "spawn_wave (sim.spawn_wave args)", d_wave)
	ck(g, "open_gate", d_gate)
	ck(g, "weather", d_weather)
	ck(g, "music", d_music)
	ck(g, "objective_add", d_obj)
	ck(g, "fire_attack", d_fire)
	ck(g, "morale (sim.notify)", d_morale)
	ck(g, "camera (pos / focus)", d_cam)
	ck(g, "retreat (sim order + command)", d_retreat)
	ck(g, "timer (lose countdown)", d_timer, "left=%.1f" % tl)
	ck(g, "extra: order, ally_order, message", d_order and d_ally and d_msg)


# ---------------------------------------------------------------- lose

func t_lose() -> void:
	var g := "lose"
	var r := mk({"objectives": [never()]})
	r.run(1.0)
	r.player.hp = 0.0
	r.run(0.5)
	var l1: bool = r.dr.state == "defeat" and r.dr.reason == "player_dead"
	var r1b := mk({"objectives": [never()]})
	r1b.run(0.5)
	r1b.dr.notify("player_dead", {})
	l1 = l1 and r1b.dr.state == "defeat"
	var r2 := mk({"objectives": [never()], "lose": [{"type": "player_dead"}, {"type": "timer", "time": 12}]})
	r2.run(11.0)
	var l2a: bool = r2.dr.state == "playing" and r2.dr.time_kind == "lose" and r2.dr.time_left < 1.5
	r2.run(2.0)
	var l2: bool = l2a and r2.dr.state == "defeat" and r2.dr.reason == "timer"
	var liu: Array = [{"id": "liu", "team": "player", "pos": [0, 55], "arrive": "start"}]
	var r3 := mk({"officers": liu, "objectives": [never()], "lose": [{"type": "ally_dead", "target": "liu"}]})
	r3.add_officer("liu", 0, Vector2(0, 55))
	r3.run(0.5)
	r3.dr.notify("officer_dead", {"id": "liu", "team": 0})
	var l3: bool = r3.dr.state == "defeat" and r3.dr.reason == "ally_dead"
	var bases: Array = [{"id": "camp", "name": "Camp", "pos": [0, 0], "radius": 9, "owner": "player"}]
	var r4 := mk({"bases": bases, "objectives": [never()], "lose": [{"type": "base_lost", "target": "camp"}]})
	for i in range(6):
		r4.sim.add(1, 0, Vector2(2 + i, 2))
	r4.run(5.0)
	var l4a: bool = r4.dr.state == "playing" and r4.dr.bases[0]["contested"]
	r4.run(2.5)
	var l4: bool = l4a and r4.dr.state == "defeat" and r4.dr.reason == "base_lost" and r4.sim.bases_last[0]["owner"] == 1
	var r5 := mk({"bases": bases, "objectives": [never()], "lose": [{"type": "base_lost", "target": "camp"}]})
	for i in range(4):
		r5.sim.add(1, 0, Vector2(2 + i, 2))
		r5.sim.add(0, 0, Vector2(-2 - i, 2))
	r5.run(10.0)
	var l5: bool = r5.dr.state == "playing" and r5.dr.bases[0]["owner"] == "player"
	ck(g, "player_dead (hp 0 and notify)", l1)
	ck(g, "timer", l2)
	ck(g, "ally_dead {target}", l3)
	ck(g, "base_lost {target} (6 s majority) and no lose when not outnumbered", l4 and l5)
	# lose_time of a base: 15 s instead of 6 s
	var slow_bases: Array = [{"id": "camp", "name": "Camp", "pos": [0, 0], "radius": 9, "owner": "player", "lose_time": 15}]
	var r6 := mk({"bases": slow_bases, "objectives": [never()], "lose": [{"type": "base_lost", "target": "camp"}]})
	for i in range(6):
		r6.sim.add(1, 0, Vector2(2 + i, 2))
	r6.run(10.0)
	var l6a: bool = r6.dr.state == "playing"
	r6.run(6.5)
	ck(g, "base lose_time 15 s: still playing at 10 s, lost after 15 s", l6a and r6.dr.state == "defeat" and r6.dr.reason == "base_lost")
	# after the end every later event is ignored
	var rv := mk({"objectives": [{"id": "k", "type": "kos", "count": 1, "text": "k"}]})
	rv.run(0.5)
	kills(rv, 1)
	rv.run(0.6)
	var cmd_n: int = rv.cmds.size()
	var v0: bool = rv.dr.state == "victory"
	kills(rv, 5)
	rv.dr.notify("officer_dead", {"id": "x", "team": 1})
	rv.dr.notify("player_dead", {})
	rv.run(2.0)
	var calls_after: int = rv.sim.pressure_calls
	rv.run(1.0)
	var ig: bool = v0 and rv.dr.state == "victory" and rv.dr.kos == 1 and rv.cmds.size() == cmd_n and rv.sim.pressure_calls == calls_after
	var rd := mk({"objectives": [{"id": "k", "type": "kos", "count": 3, "text": "k"}]})
	rd.run(0.5)
	rd.dr.notify("player_dead", {})
	var d0: bool = rd.dr.state == "defeat"
	rd.run(0.2)
	var n0: int = rd.cmds.size()
	kills(rd, 5)
	rd.run(2.0)
	var ig2: bool = d0 and rd.dr.state == "defeat" and rd.dr.kos == 0 and rd.cmds.size() == n0 and rd.dr.drain().size() == 0
	ck(g, "ignore events after victory / defeat", ig and ig2, "%s" % [[v0, ig, d0, ig2]])


# ---------------------------------------------------------------- morale

func t_morale() -> void:
	var g := "morale"
	var officers: Array = [{"id": "e1", "team": "enemy", "pos": [10, 10], "arrive": "start"}]
	var r := mk({"officers": officers, "objectives": [never()]})
	r.add_officer("e1", 1, Vector2(10, 10))
	r.run(0.5)
	r.kill_officer("e1", true)
	var a: bool = false
	var b: bool = false
	for m in r.sim.morale_log:
		if m["team"] == 1 and absf(m["delta"] + 0.08) < 0.0001:
			a = true
		if m["team"] == 0 and absf(m["delta"] - 0.024) < 0.0001:
			b = true
	ck(g, "officer defeat: enemy -0.08, own side +0.024", a and b)
	# many deaths in 10 s
	var r2 := mk({"objectives": [never()]})
	r2.scatter(100, 3)
	r2.run(2.0)
	var m0: float = r2.sim.morale[1]
	var killed := 0
	for i in range(r2.sim.px.size()):
		if killed < 40 and r2.sim.live[i] and r2.sim.team_a[i] == 1:
			r2.sim.kill_index(i)
			killed += 1
	r2.run(12.0)
	var m1: float = r2.sim.morale[1]
	ck(g, "40 soldiers die in 10 s: morale falls", m1 < m0 - 0.15, "%.2f -> %.2f" % [m0, m1])
	# thresholds: rout message, rally after 18 s, no waves while routed, bold message
	var r3 := mk({"objectives": [never()]})
	r3.run(8.0)
	r3.sim.morale[1] = 0.2
	r3.run(0.5)
	var w0: int = r3.sim.waves.size()
	r3.run(1.5)
	var rout_msg: bool = r3.has_message("routed", "good")
	r3.run(10.0)
	var no_waves: bool = r3.sim.waves.size() == w0
	r3.run(10.0)
	var rally: bool = false
	for m in r3.sim.morale_log:
		if m["team"] == 1 and absf(m["delta"] - 0.35) < 0.0001:
			rally = true
	var rally_msg: bool = r3.has_message("regroups", "warn")
	ck(g, "rout threshold 0.25: message", rout_msg)
	ck(g, "no reinforcement waves while the enemy is routed", no_waves)
	ck(g, "rout ends: rally +0.35 after 18 s, message", rally and rally_msg)
	var r4 := mk({"objectives": [never()]})
	r4.run(1.0)
	r4.sim.morale[0] = 0.5
	r4.run(1.5)
	var no_early: bool = not r4.has_message("inspired", "good")
	r4.sim.morale[0] = 0.85
	r4.run(1.5)
	ck(g, "bold threshold 0.8: message", no_early and r4.has_message("inspired", "good"))


# ---------------------------------------------------------------- reinforcements and pacing

func t_reinforce() -> void:
	var g := "reinforce"
	var bases: Array = [{"id": "ebase", "pos": [-60, -40], "radius": 9, "owner": "enemy"}]
	var r := mk({"objectives": [never()], "bases": bases})
	r.nav.walls.append(Rect2(Vector2(15.0, -80.0), Vector2(85.0, 160.0)))
	r.run(60.0)
	var n_w: int = r.sim.waves.size()
	var good := true
	var min_d: float = 1.0e9
	var bad := ""
	for w in r.sim.waves:
		var p: Vector2 = w["pos"]
		var d: float = p.distance_to(r.player.p)
		min_d = minf(min_d, d)
		if d < 45.0 or absf(p.x) > 96.0 or absf(p.y) > 76.0 or (not r.nav.is_free(p, 1.5)) or w["team"] != 1 or w["n"] < 4:
			good = false
			bad = str(p)
		var o: String = str(w["opts"]["order"])
		if o != "hunt" and o != "advance":
			good = false
		if w["phase"] == "rest":
			good = false
			bad = "wave in rest"
	ck(g, "waves: >=45 m from player, inside map, nav free, size>=4, never in REST", good and n_w >= 3,
		"n=%d min_dist=%.1f %s" % [n_w, min_d, bad])
	# REST gating: enemy soldiers are parked far away every tick, so only the phase can stop a wave
	var rv := mk({"objectives": [never()]})
	var phases_seen: Dictionary = {}
	for i in range(1500):
		for k in range(rv.sim.px.size()):
			if rv.sim.live[k]:
				rv.sim.px[k] = Vector2(5000.0, 5000.0)
		rv.tick_once(0.1, false)
		phases_seen[rv.dr.pace_phase] = true
	var rest_waves := 0
	var other_waves := 0
	for w in rv.sim.waves:
		if w["phase"] == "rest":
			rest_waves += 1
		else:
			other_waves += 1
	ck(g, "no wave while REST even when no enemy is near (150 s)", rest_waves == 0 and other_waves >= 10 and phases_seen.has("rest"),
		"rest=%d other=%d" % [rest_waves, other_waves])
	# rations: a hurt player gets a heal command when a rest starts, at most every 35 s, none when healthy
	var rr := mk({"objectives": [never()]})
	rr.player.hp = rr.player.hp_max * 0.3
	var grants := 0
	var grant_t: Array = []
	for i in range(2400):
		for k in range(rr.sim.px.size()):
			if rr.sim.live[k]:
				rr.sim.px[k] = Vector2(5000.0, 5000.0)
		rr.player.hp = minf(rr.player.hp, rr.player.hp_max * 0.3) if i % 100 == 0 else rr.player.hp
		rr.cmds.clear()
		rr.tick_once(0.1, false)
		for c in rr.cmds:
			if str(c.get("type", "")) == "grant":
				grants += 1
				grant_t.append(float(i) * 0.1)
	var spaced := true
	for j in range(1, grant_t.size()):
		if float(grant_t[j]) - float(grant_t[j - 1]) < 35.0:
			spaced = false
	ck(g, "rations: grant commands come at rests for a hurt player, spaced >= 35 s", grants >= 1 and spaced, "grants=%d at %s" % [grants, grant_t])
	# difficulty: total soldiers spawned in the first 20 s
	var tot: Array = []
	for d in ["easy", "normal", "hard", "nightmare"]:
		var rr := mk({"objectives": [never()]}, d)
		rr.run(20.0)
		var s := 0
		for w in rr.sim.waves:
			s += int(w["n"])
		tot.append(s)
	ck(g, "wave size and rate grow with difficulty (easy<normal<hard<nightmare)", tot[0] < tot[1] and tot[1] < tot[2] and tot[2] < tot[3], "%s" % [tot])
	# soldier budget: 2.5 x campaign enemy soldiers (normal), unlimited in survive
	var small: Dictionary = {"enemy": 40, "ally": 10, "mix": {"spear": 1.0}}
	var cap_obj: Array = [{"id": "c", "type": "capture", "target": "far", "text": "c"}]
	var far: Array = [{"id": "far", "pos": [90, -70], "radius": 5, "owner": "enemy", "captain": true}]
	var rb := mk({"soldiers": small, "objectives": cap_obj, "bases": far})
	rb.scatter(40, 11)
	var spawned_cap := 0
	for i in range(4800):
		rb.tick_once(0.1, true)
	for w in rb.sim.waves:
		spawned_cap += int(w["n"])
	var rs := mk({"soldiers": small, "objectives": [never()]})
	rs.scatter(40, 11)
	for i in range(4800):
		rs.tick_once(0.1, true)
	var spawned_unl := 0
	for w in rs.sim.waves:
		spawned_unl += int(w["n"])
	ck(g, "budget: total enemy <= 2.5 x campaign (normal)", spawned_cap + 40 <= 100 and spawned_cap >= 50, "waves=%d (budget 60)" % spawned_cap)
	ck(g, "budget unlimited in survive", spawned_unl > 60, "waves=%d" % spawned_unl)


func pacing_run(minutes: float, hp_ratio: float, difficulty: String) -> Dictionary:
	var c: Dictionary = camp({"objectives": [never()], "soldiers": {"enemy": 120, "ally": 30, "mix": {"spear": 0.6, "sword": 0.25, "archer": 0.1, "captain": 0.05}}})
	var r := TestRig.new()
	r.start(c, difficulty)
	r.player.hp = r.player.hp_max * hp_ratio
	r.scatter(120, 5)
	var steps: int = int(minutes * 600.0)
	var phases: Array = [[0.0, r.dr.pace_phase]]
	var last: String = r.dr.pace_phase
	var last_press: Dictionary = {}
	var press_end: Array = []
	var minute_kos: Array = []
	var kos_mark := 0
	var rate_samples: Array = []
	var int_sum: Dictionary = {"ramp": 0.0, "peak": 0.0, "rest": 0.0}
	var int_n: Dictionary = {"ramp": 0, "peak": 0, "rest": 0}
	var int_min := 1.0
	var int_max := 0.0
	var max_peak_press := 0.0
	for s in range(steps):
		r.tick_once(0.1, true)
		var ph: String = r.dr.pace_phase
		if ph != last:
			press_end.append([last, last_press[last], ph])
			phases.append([r.battle.time, ph])
			last = ph
		last_press[ph] = r.dr.pressure
		if ph == "peak" and r.dr.pressure > max_peak_press:
			max_peak_press = r.dr.pressure
		int_sum[ph] = float(int_sum[ph]) + r.dr.intensity
		int_n[ph] = int(int_n[ph]) + 1
		int_min = minf(int_min, r.dr.intensity)
		int_max = maxf(int_max, r.dr.intensity)
		if (s + 1) % 600 == 0:
			minute_kos.append(r.kos_total - kos_mark)
			kos_mark = r.kos_total
		if (s + 1) % 300 == 0:
			rate_samples.append(r.dr.ko_rate)
	var wave_total := 0
	for w in r.sim.waves:
		wave_total += int(w["n"])
	return {"rig": r, "phases": phases, "press_end": press_end, "minute_kos": minute_kos, "rate_samples": rate_samples,
		"int_mean": {"ramp": float(int_sum["ramp"]) / maxf(1.0, float(int_n["ramp"])), "peak": float(int_sum["peak"]) / maxf(1.0, float(int_n["peak"])),
			"rest": float(int_sum["rest"]) / maxf(1.0, float(int_n["rest"]))},
		"int_range": [int_min, int_max], "waves": r.sim.waves.size(), "wave_total": wave_total, "max_peak_press": max_peak_press,
		"steps": steps}


func phase_stats(p: Dictionary, name: String) -> Array:
	# returns [count, mean, min, max] of the lengths of the finished phases called name
	var ph: Array = p["phases"]
	var n := 0
	var sum := 0.0
	var mn := 1.0e9
	var mx := 0.0
	for i in range(ph.size() - 1):
		if ph[i][1] == name:
			var len_: float = float(ph[i + 1][0]) - float(ph[i][0])
			n += 1
			sum += len_
			mn = minf(mn, len_)
			mx = maxf(mx, len_)
	return [n, sum / maxf(1.0, float(n)), mn, mx]


func t_pacing() -> void:
	var g := "pacing"
	var p: Dictionary = pacing_run(10.0, 1.0, "normal")
	var r: TestRig = p["rig"]
	print("")
	print("-- pacing run: 10 simulated minutes, normal, scripted player (1.4 KO/s with >=6 within 5 m, else 0.3) --")
	var ph: Array = p["phases"]
	var line := ""
	var shown := 0
	for e in ph:
		if shown < 16:
			line += "%s@%.0f " % [str(e[1]), float(e[0])]
			shown += 1
	print("phases (first 16): ", line)
	var ramp: Array = phase_stats(p, "ramp")
	var peak: Array = phase_stats(p, "peak")
	var rest: Array = phase_stats(p, "rest")
	print("ramp  n=%d mean=%.1f min=%.1f max=%.1f s" % ramp)
	print("peak  n=%d mean=%.1f min=%.1f max=%.1f s" % peak)
	print("rest  n=%d mean=%.1f min=%.1f max=%.1f s" % rest)
	print("pressure at end of each phase (smoothed): ", p["press_end"].slice(0, 9))
	print("KO per minute: ", p["minute_kos"])
	print("rolling 60 s KO rate sampled every 30 s: ", p["rate_samples"])
	print("waves=%d soldiers=%d  intensity mean ramp/peak/rest = %.2f/%.2f/%.2f  range %.2f..%.2f" % [p["waves"], p["wave_total"],
		p["int_mean"]["ramp"], p["int_mean"]["peak"], p["int_mean"]["rest"], p["int_range"][0], p["int_range"][1]])
	print("set_pressure calls=%d ticks=%d  player kos=%d" % [r.sim.pressure_calls, r.tick_n, r.kos_total])
	# phase lengths: ramp and peak 20..30 s when they end by themselves, rest 3.6..21.6 s (6..12 x scale 0.6..1.8)
	var ph_ok := true
	var forced := 0
	for i in range(ph.size() - 1):
		var nm: String = ph[i][1]
		var nx: String = ph[i + 1][1]
		var ln: float = float(ph[i + 1][0]) - float(ph[i][0])
		if nm == "ramp" and nx == "peak" and (ln < 19.9 or ln > 30.1):
			ph_ok = false
		if nm == "peak" and nx == "rest" and (ln < 19.9 or ln > 30.1):
			ph_ok = false
		if nm == "rest" and (ln < 3.5 or ln > 21.7):
			ph_ok = false
		if nx == "rest" and nm != "peak":
			forced += 1
	ck(g, "cycle ramp(20-30) -> peak(20-30) -> rest(6-12 x scale)", ph_ok and ramp[0] >= 3 and peak[0] >= 3 and rest[0] >= 3,
		"forced rests=%d" % forced)
	var pe_ok := true
	var pe: Array = p["press_end"]
	for e in pe:
		if e[0] == "ramp" and e[2] == "peak" and (e[1] < 0.75 or e[1] > 0.95):
			pe_ok = false
		if e[0] == "peak" and e[2] == "rest" and e[1] < 0.9:
			pe_ok = false
		if e[0] == "rest" and e[1] > 0.36:
			pe_ok = false
	var rest_waves := 0
	for w in r.sim.waves:
		if w["phase"] == "rest":
			rest_waves += 1
	ck(g, "no reinforcement wave starts during REST (10 min run)", rest_waves == 0 and r.sim.waves.size() >= 20, "waves=%d in rest=%d" % [r.sim.waves.size(), rest_waves])
	ck(g, "pressure: ramp -> 0.9, peak 1.0, rest 0.25 (smooth)", pe_ok and r.sim.pressure_calls >= r.tick_n - 2)
	ck(g, "intensity command in 0..1, peak louder than rest", p["int_range"][0] >= 0.0 and p["int_range"][1] <= 1.0 \
		and p["int_mean"]["peak"] > p["int_mean"]["rest"] + 0.15 and r.of_type("intensity").size() > 20)
	# minutes 1-2 are a warm-up (the player walks to the first enemies, the controller starts at adj 1.3)
	var mk_: Array = p["minute_kos"]
	var in_band := 0
	var tot := 0
	for i in range(2, mk_.size()):
		tot += int(mk_[i])
		if mk_[i] >= 60 and mk_[i] <= 120:
			in_band += 1
	var mean_rate: float = float(tot) / maxf(1.0, float(mk_.size() - 2))
	ck(g, "KO rate in 60..120 per minute (minutes 3-10: mean, >= 7 of 8 minutes in band)", in_band >= mk_.size() - 3 and mean_rate >= 60.0 and mean_rate <= 120.0,
		"mean=%.1f in band %d of %d, minute 1-2: %d %d" % [mean_rate, in_band, mk_.size() - 2, mk_[0], mk_[1]])
	# fairness: low hp -> longer rests, lower peaks, smaller waves
	var pn: Dictionary = pacing_run(4.0, 1.0, "normal")
	var ph2: Dictionary = pacing_run(4.0, 0.3, "normal")
	var rn: Array = phase_stats(pn, "rest")
	var rh: Array = phase_stats(ph2, "rest")
	var size_n: float = float(pn["wave_total"]) / maxf(1.0, float(pn["waves"]))
	var size_h: float = float(ph2["wave_total"]) / maxf(1.0, float(ph2["waves"]))
	print("fairness (4 min): rest mean %.1f s -> %.1f s, max peak pressure %.2f -> %.2f, mean wave %.1f -> %.1f at hp 100%% -> 30%%" % [rn[1], rh[1],
		pn["max_peak_press"], ph2["max_peak_press"], size_n, size_h])
	ck(g, "fair: hp < 40% lengthens rests, lowers peaks, smaller waves", rh[1] > rn[1] * 1.3 and ph2["max_peak_press"] < pn["max_peak_press"] - 0.12 and size_h < size_n)
	# KO rate above 120 adds a rest: 2.3 KO/s from the start, a control run without kills
	var hot := mk({"objectives": [never()]})
	var cold := mk({"objectives": [never()]})
	var acc := 0.0
	var hot_rest := false
	var cold_rest := false
	for i in range(260):
		acc += 0.23
		while acc >= 1.0:
			acc -= 1.0
			hot.battle.kos += 1
			hot.dr.notify("kill", {"n": 1})
		hot.tick_once(0.1, false)
		cold.tick_once(0.1, false)
		if hot.battle.time > 20.0 and hot.battle.time < 26.0 and hot.dr.pace_phase == "rest":
			hot_rest = true
		if cold.battle.time > 20.0 and cold.battle.time < 26.0 and cold.dr.pace_phase == "rest":
			cold_rest = true
	ck(g, "KO rate > 120 per minute forces a rest", hot_rest and (not cold_rest), "rate=%.0f" % hot.dr.ko_rate)


# ---------------------------------------------------------------- misc: hud_state, result, warnings, timing

func t_hud_result() -> void:
	var g := "misc"
	var bases: Array = [{"id": "b1", "name": "B1", "pos": [0, 0], "radius": 9, "owner": "enemy", "captain": false},
		{"id": "b2", "name": "B2", "pos": [50, 0], "radius": 9, "owner": "player"}]
	var objs: Array = [{"id": "c", "type": "capture", "target": "b1", "text": "Take B1"}, {"id": "k", "type": "kos", "count": 3, "text": "KO"}]
	var r := mk({"bases": bases, "objectives": objs})
	r.player.p = Vector2(0, 0)
	r.run(1.5)
	var hs: Dictionary = r.dr.hud_state()
	var keys_ok: bool = hs.has("objectives") and hs.has("bases") and hs.has("morale_ally") and hs.has("morale_enemy") and hs.has("time_left") and hs.has("chase")
	var chase_ok: bool = hs["chase"] != null and hs["chase"]["dist"] < 1.0
	var b_ok: bool = hs["bases"].size() == 2 and hs["bases"][1]["owner"] == "ally" and hs["bases"][0]["capture"] > 0.0
	var o_ok: bool = hs["objectives"].size() == 2 and hs["objectives"][0]["label"] == "" and hs["objectives"][1]["label"] == "0/3"
	r.run(4.0)
	kills(r, 3)
	r.run(0.6)
	var res: Dictionary = r.dr.result({"kos": 400, "time": 300.0, "damage_taken": 0.0, "officers": 2})
	var rank_ok: bool = res["victory"] and res["rank"] == "S" and res["xp"] > 300 and res["gold"] > 500 and res["objectives"]["c"] and res["objectives"]["k"]
	var res2: Dictionary = r.dr.result({"kos": 20, "time": 1500.0, "damage_taken": 900.0})
	var rank2: bool = res2["rank"] == "C" and res2["victory"]
	var rl := mk({"objectives": [never()]})
	rl.run(0.5)
	rl.dr.notify("player_dead", {})
	var res3: Dictionary = rl.dr.result({"kos": 10, "time": 30.0})
	var rank3: bool = (not res3["victory"]) and res3["rank"] == "C" and res3["xp"] == 75 and res3["reason"] == "player_dead"
	ck(g, "hud_state() keys, chase, bases owner ally, labels", keys_ok and chase_ok and b_ok and o_ok, "%s" % [[keys_ok, chase_ok, b_ok, o_ok]])
	ck(g, "result(): rank S/C, xp, gold, defeat reduced", rank_ok and rank2 and rank3, "%s S=%s C=%s xp=%d/%d" % [[rank_ok, rank2, rank3], res["rank"], res2["rank"], res["xp"], res["gold"]])
	# done objectives stay in hud_state for 3 s, then drop; inactive ones never show
	var rh := mk({"objectives": [{"id": "k1", "type": "kos", "count": 1, "main": false, "text": "k1"}, never()]})
	rh.run(0.5)
	kills(rh, 1)
	rh.run(1.0)
	var in_list: bool = false
	for o in rh.dr.hud_state()["objectives"]:
		if o["id"] == "k1" and o["done"]:
			in_list = true
	rh.run(4.0)
	var gone: bool = true
	for o in rh.dr.hud_state()["objectives"]:
		if o["id"] == "k1":
			gone = false
	ck(g, "hud_state keeps a done objective 3 s, then drops it", in_list and gone)
	var bad := mk({"objectives": [{"id": "x", "type": "capture", "target": "nowhere", "text": "x"}, {"id": "y", "type": "kos", "count": 1, "after": ["zz"], "text": "y"}],
		"events": [{"id": "e", "when": {"type": "start"}, "do": [{"type": "teleport"}]}]})
	bad.run(0.6)
	ck(g, "bad campaign data gives warnings, no crash", bad.dr.warnings.size() >= 3 and bad.dr.state == "playing", "%s" % [bad.dr.warnings])


func t_timing() -> void:
	var g := "timing"
	var bases: Array = [
		{"id": "b1", "name": "B1", "pos": [-60, 0], "radius": 9, "owner": "enemy", "captain": true},
		{"id": "b2", "name": "B2", "pos": [60, 0], "radius": 9, "owner": "enemy", "captain": true},
		{"id": "b3", "name": "B3", "pos": [0, 60], "radius": 9, "owner": "player"},
		{"id": "b4", "name": "B4", "pos": [0, -60], "radius": 9, "owner": "neutral"}]
	var officers: Array = []
	var objs: Array = [{"id": "o1", "type": "capture", "target": ["b1", "b2"], "text": "c"},
		{"id": "o2", "type": "defeat", "target": "all_officers", "text": "d"},
		{"id": "o3", "type": "kos", "count": 9999, "text": "k"},
		{"id": "o4", "type": "defend_base", "target": "b3", "time": 99999, "text": "def"},
		never()]
	var evs: Array = []
	for i in range(8):
		officers.append({"id": "e%d" % i, "team": "enemy", "pos": [float(i) * 10.0 - 40.0, 20], "arrive": "start", "lines": {"taunt": "x"}})
	for i in range(20):
		evs.append({"id": "ev%d" % i, "when": {"type": "time", "t": 1000 + i}, "do": [{"type": "say", "speaker": "e0", "text": "late"}]})
	evs.append({"id": "evk", "when": {"type": "kos", "count": 5000}, "do": []})
	evs.append({"id": "evh", "when": {"type": "hp_below", "target": "e1", "ratio": 0.2}, "do": []})
	evs.append({"id": "eve", "when": {"type": "enter", "pos": [90, -70], "radius": 4}, "do": []})
	var r := mk({"bases": bases, "officers": officers, "objectives": objs, "events": evs,
		"soldiers": {"enemy": 220, "ally": 60, "mix": {"spear": 0.6, "sword": 0.25, "archer": 0.1, "captain": 0.05}}})
	for i in range(8):
		r.add_officer("e%d" % i, 1, Vector2(float(i) * 10.0 - 40.0, 20.0))
	r.scatter(220, 21, 1, 30.0)
	r.scatter(60, 22, 0, 10.0)
	r.sim.add(1, 3, Vector2(-60, 1))
	r.sim.add(1, 3, Vector2(60, 1))
	var sim_n: int = r.sim.n_live
	# 10 simulated seconds at 60 Hz, sim not stepped (only the Director is measured)
	var ticks := 600
	var q0: int = r.sim.q_calls
	var ops0: int = ops_now()
	for i in range(ticks):
		r.battle.time += 1.0 / 60.0
		r.dr.tick(1.0 / 60.0)
		r.dr.drain()
	var ops1: int = ops_now()
	var q1: int = r.sim.q_calls
	var per_s: float = float(q1 - q0) / 10.0
	print("")
	print("-- timing run: %d soldiers, 8 officers, 4 bases, 5 objectives, 23 events; %d Director ticks at 60 Hz (10 s) --" % [sim_n, ticks])
	print("sim queries (count / count_in_circle) per second: %.1f" % per_s)
	print("Director ops: total=%d  per tick=%.1f  per second=%.0f  (mock sim loops excluded only if ops counter separates them)" % [ops1 - ops0,
		float(ops1 - ops0) / float(ticks), float(ops1 - ops0) / 10.0])
	ck(g, "300 soldiers: <= 60 sim queries per second", per_s <= 60.0, "%.1f/s" % per_s)


func ops_now() -> int:
	# hook for gdsim's op counter; 0 when gdsim offers none
	return 0


# ---------------------------------------------------------------- step 2: the final forms of docs/DIRECTOR.md

func sa(text: String, extra: Dictionary = {}) -> Dictionary:
	var d: Dictionary = {"type": "say", "speaker": "x", "text": text}
	for k in extra.keys():
		d[k] = extra[k]
	return d


func ev(id: String, when: Dictionary, acts: Array, once: bool = true) -> Dictionary:
	return {"id": id, "when": when, "do": acts, "once": once}


func t_delay() -> void:
	var g := "new: delay"
	var r := mk({"objectives": [never()], "events": [ev("e", {"type": "start"}, [sa("now"), sa("d3", {"delay": 3}), sa("d6", {"delay": 6})])]})
	r.run(2.0)
	var a_ok: bool = r.said_count("now") == 1 and r.said_count("d3") == 0
	r.run(2.0)
	var b_ok: bool = r.said_count("d3") == 1 and r.said_count("d6") == 0
	r.run(3.0)
	var c_ok: bool = r.said_count("d6") == 1 and r.said_count("d3") == 1
	# the victory waits for delayed actions, at most 40 s
	var e2: Array = [ev("e", {"type": "objective", "id": "k"}, [sa("epilogue", {"delay": 5})])]
	var r2 := mk({"objectives": [{"id": "k", "type": "kos", "count": 1, "text": "k"}], "events": e2})
	r2.run(0.5)
	kills(r2, 1)
	r2.run(2.0)
	var w_ok: bool = r2.dr.state == "playing" and r2.said_count("epilogue") == 0
	r2.run(4.0)
	var v_ok: bool = r2.dr.state == "victory" and r2.said_count("epilogue") == 1
	var e3: Array = [ev("e", {"type": "objective", "id": "k"}, [sa("never", {"delay": 100})])]
	var r3 := mk({"objectives": [{"id": "k", "type": "kos", "count": 1, "text": "k"}], "events": e3})
	r3.run(0.5)
	kills(r3, 1)
	r3.run(30.0)
	var m1: bool = r3.dr.state == "playing"
	r3.run(12.0)
	var m2: bool = r3.dr.state == "victory"
	# repeat {every, times}
	var wv: Dictionary = {"type": "spawn_wave", "team": 1, "pos": [60, 60], "count": 5, "tag": "rep", "repeat": {"every": 10, "times": 3}}
	var r4 := mk({"objectives": [never()], "events": [ev("e", {"type": "start"}, [wv])]})
	r4.run(5.0)
	var n1: int = tagged_waves(r4, "rep")
	r4.run(10.0)
	var n2: int = tagged_waves(r4, "rep")
	r4.run(10.0)
	var n3: int = tagged_waves(r4, "rep")
	r4.run(10.0)
	var n4: int = tagged_waves(r4, "rep")
	ck(g, "delay on actions (0, 3, 6 s)", a_ok and b_ok and c_ok, "%s" % [[a_ok, b_ok, c_ok]])
	ck(g, "victory waits for delayed actions, max 40 s", w_ok and v_ok and m1 and m2, "%s" % [[w_ok, v_ok, m1, m2]])
	ck(g, "spawn_wave repeat {every 10, times 3}", n1 == 1 and n2 == 2 and n3 == 3 and n4 == 3, "%s" % [[n1, n2, n3, n4]])


func tagged_waves(r: TestRig, tag: String) -> int:
	var n := 0
	for w in r.sim.waves:
		if w["opts"].get("tag", "") == tag:
			n += 1
	return n


func t_weather() -> void:
	var g := "new: weather"
	var acts: Array = [
		{"type": "weather", "weather": "rain", "intensity": 0.6, "wind": {"dir": [0, 2], "speed": 0.8}, "ramp": 8, "slick": 0.3,
			"time": "dusk", "sun": {"elev": 9}, "fog": {"density": 0.01}},
		{"type": "light", "sun": {"elev": -6}, "ramp": 5, "delay": 1}, {"type": "weather", "wind": [3, 4], "delay": 2}]
	var r := mk({"objectives": [never()], "events": [ev("e", {"type": "start"}, acts)]})
	r.run(0.5)
	var w1: Dictionary = {}
	var ws: Array = r.of_type("weather")
	if ws.size() > 0:
		w1 = ws[0]
	var ok1: bool = not w1.is_empty() and w1["weather"] == "rain" and absf(float(w1["intensity"]) - 0.6) < 0.001 and w1["wind"] == Vector2(0, 0.8) \
		and w1["ramp"] == 8.0 and absf(float(w1["slick"]) - 0.3) < 0.001 and w1["time"] == "dusk" and w1["sun"]["elev"] == 9 and w1["fog"]["density"] == 0.01
	r.run(3.0)
	ws = r.of_type("weather")
	var ok2: bool = ws.size() == 3 and (not ws[1].has("weather")) and (not ws[1].has("intensity")) and (not ws[1].has("wind")) and ws[1]["sun"]["elev"] == -6
	var ok3: bool = ws.size() == 3 and (not ws[2].has("weather")) and absf(ws[2]["wind"].x - 0.9) < 0.001 and absf(ws[2]["wind"].y - 1.2) < 0.001
	var ok4: bool = absf(r.dr.wind_vec().x - 0.9) < 0.001 and absf(r.dr.hud_state()["wind"].y - 1.2) < 0.001
	ck(g, "weather keys, wind, slick, ramp, sun, fog", ok1, "%s" % [w1])
	ck(g, "light = weather without weather key; only given keys are sent", ok2 and ok3, "%s" % [[ok2, ok3]])
	ck(g, "wind state (wind_vec, hud_state.wind)", ok4)


func t_events_new() -> void:
	var g := "new: events"
	var officers: Array = [{"id": "guard_1", "team": "enemy", "pos": [10, 10]}, {"id": "guard_2", "team": "enemy", "pos": [12, 10]},
		{"id": "other_1", "team": "enemy", "pos": [14, 10]}, {"id": "scout", "team": "enemy", "pos": [-80, 60]}]
	var objs: Array = [{"id": "o1", "type": "kos", "count": 1, "text": "o1"}, {"id": "k5", "type": "kos", "count": 5, "main": false, "text": "k5"}, never()]
	var evs: Array = [
		ev("c1", {"type": "time", "t": 1, "cond": "o1.done"}, [sa("cond_done")]),
		ev("c2", {"type": "time", "t": 1, "cond": ["!o1.done"]}, [sa("cond_not_done")]),
		ev("c3", {"type": "time", "t": 1, "cond": "k5.open"}, [sa("cond_open")]),
		ev("p1", {"type": "officer_dead", "id_prefix": "guard_"}, [sa("guard_dead")], false),
		ev("w1", {"type": "enter", "area": "hill", "who": "scout"}, [sa("scout_in")]),
		ev("pg", {"type": "objective", "id": "k5", "progress": 3}, [sa("progress3")])]
	var r := mk({"officers": officers, "objectives": objs, "events": evs})
	r.add_officer("guard_1", 1, Vector2(10, 10))
	r.add_officer("guard_2", 1, Vector2(12, 10))
	r.add_officer("other_1", 1, Vector2(14, 10))
	var sc: MockFighter = r.add_officer("scout", 1, Vector2(-80, 60))
	r.run(2.0)
	var a_ok: bool = r.said_count("cond_not_done") == 1 and r.said_count("cond_done") == 0 and r.said_count("cond_open") == 1
	kills(r, 1)
	r.run(1.0)
	var b_ok: bool = r.obj("o1")["done"] and r.said_count("cond_done") == 1 and r.said_count("cond_not_done") == 1
	r.kill_officer("guard_1", true)
	r.kill_officer("other_1", true)
	r.kill_officer("guard_2", true)
	r.run(0.6)
	var c_ok: bool = r.said_count("guard_dead") == 2
	r.run(0.6)
	var d_ok: bool = r.said_count("scout_in") == 0
	sc.p = Vector2(-40, 30)
	r.player.p = Vector2(100, 0)
	r.run(0.6)
	var e_ok: bool = r.said_count("scout_in") == 1
	kills(r, 1)
	r.run(0.6)
	var f_ok: bool = r.said_count("progress3") == 0
	kills(r, 1)
	r.run(0.6)
	var h_ok: bool = r.said_count("progress3") == 1
	r.run(2.0)
	var i_ok: bool = r.said_count("progress3") == 1
	ck(g, "when.cond (done, !done, open)", a_ok and b_ok, "%s" % [[a_ok, b_ok]])
	ck(g, "id_prefix on officer_dead", c_ok)
	ck(g, "enter.who (an officer enters an area)", d_ok and e_ok, "%s" % [[d_ok, e_ok]])
	ck(g, "objective progress event (fires once at 3)", f_ok and h_ok and i_ok, "%s" % [[f_ok, h_ok, i_ok]])


func t_lose_new() -> void:
	var g := "new: lose"
	var bases: Array = [{"id": "camp", "name": "Camp", "pos": [0, 0], "radius": 9, "owner": "player"}]
	var liu: Array = [{"id": "liu", "team": "player", "pos": [0, 55], "arrive": "start"}]
	var o1: Dictionary = {"id": "o1", "type": "kos", "count": 1, "text": "o1"}
	# until: base_lost is active only until o1 is done
	var ra := mk({"bases": bases, "objectives": [o1, never()], "lose": [{"type": "base_lost", "target": "camp", "until": "o1"}]})
	for i in range(6):
		ra.sim.add(1, 0, Vector2(2 + i, 2))
	ra.run(8.0)
	var a_ok: bool = ra.dr.state == "defeat" and ra.dr.reason == "base_lost"
	var rb := mk({"bases": bases, "objectives": [o1, never()], "lose": [{"type": "base_lost", "target": "camp", "until": "o1"}]})
	kills(rb, 1)
	rb.run(1.0)
	for i in range(6):
		rb.sim.add(1, 0, Vector2(2 + i, 2))
	rb.run(8.0)
	var b_ok: bool = rb.dr.state == "playing" and rb.dr.bases[0]["owner"] == "enemy"
	# from: ally_dead is active once o1 is done
	var rc := mk({"officers": liu, "objectives": [o1, never()], "lose": [{"type": "ally_dead", "target": "liu", "from": "o1"}]})
	rc.add_officer("liu", 0, Vector2(0, 55))
	rc.run(0.5)
	rc.kill_officer("liu", true)
	rc.run(0.5)
	var c_ok: bool = rc.dr.state == "playing"
	var rd := mk({"officers": liu, "objectives": [o1, never()], "lose": [{"type": "ally_dead", "target": "liu", "from": "o1"}]})
	rd.add_officer("liu", 0, Vector2(0, 55))
	kills(rd, 1)
	rd.run(1.0)
	rd.kill_officer("liu", true)
	rd.run(0.5)
	var d_ok: bool = rd.dr.state == "defeat" and rd.dr.reason == "ally_dead"
	# timer with from
	var re := mk({"objectives": [o1, never()], "lose": [{"type": "timer", "time": 6, "from": "o1"}]})
	re.run(8.0)
	var e_ok: bool = re.dr.state == "playing"
	kills(re, 1)
	re.run(1.0)
	var e2_ok: bool = re.dr.state == "defeat" and re.dr.reason == "timer"
	# objective_failed
	var rf := mk({"officers": liu, "objectives": [{"id": "p", "type": "protect", "target": "liu", "main": false, "text": "p"}, never()],
		"lose": [{"type": "objective_failed", "target": "p"}]})
	rf.add_officer("liu", 0, Vector2(0, 55))
	rf.run(0.5)
	rf.kill_officer("liu", true)
	rf.run(0.8)
	var f_ok: bool = rf.dr.state == "defeat" and rf.dr.reason == "objective_failed"
	ck(g, "lose until (active before o1, off after)", a_ok and b_ok, "%s" % [[a_ok, b_ok]])
	ck(g, "lose from (ally_dead, timer)", c_ok and d_ok and e_ok and e2_ok, "%s" % [[c_ok, d_ok, e_ok, e2_ok]])
	ck(g, "lose objective_failed", f_ok)


func t_timers_speaker() -> void:
	var g := "new: timer, speaker"
	var acts: Array = [{"type": "timer", "id": "t1", "time": 5, "text": "Dawn", "then": "e_x"},
		{"type": "timer", "id": "t2", "time": 5, "text": "Never", "then": "e_y"}, {"type": "timer", "id": "t2", "cancel": true, "delay": 2}]
	var evs: Array = [ev("e0", {"type": "start"}, acts), ev("e_x", {"type": "time", "t": 99999}, [sa("x_fired")]), ev("e_y", {"type": "time", "t": 99999}, [sa("y_fired")])]
	var r := mk({"objectives": [never()], "events": evs})
	r.run(1.0)
	var tl: Array = r.dr.hud_state()["timers"]
	var found := false
	for t in tl:
		if t["id"] == "t1" and t["text"] == "Dawn" and t["left"] > 3.0 and t["left"] <= 4.5:
			found = true
	r.run(6.0)
	var a_ok: bool = found and r.said_count("x_fired") == 1 and r.said_count("y_fired") == 0 and r.dr.state == "playing"
	ck(g, "timer id/text/then event, cancel by id, hud timers", a_ok, "%s" % [[found, r.said_count("x_fired"), r.said_count("y_fired")]])
	# speaker player / hud / skip_if_player
	var officers: Array = [{"id": "huang_npc", "hero": "huang_gai", "team": "player", "pos": [0, 0], "arrive": "event"},
		{"id": "zy_npc", "hero": "zhao_yun", "team": "player", "pos": [0, 0], "arrive": "event"}]
	var evs2: Array = [ev("e", {"type": "start"}, [
		{"type": "spawn_officer", "officer": "huang_npc", "skip_if_player": true}, {"type": "spawn_officer", "officer": "zy_npc", "skip_if_player": true},
		{"type": "say", "speaker": "player", "text": "p1"}, {"type": "say", "speaker": "huang_npc", "text": "p2"},
		{"type": "say", "speaker": "hud", "text": "toast"}, {"type": "say", "speaker": "zy_npc", "text": "p3"}])]
	var r2 := mk({"officers": officers, "objectives": [never()], "events": evs2})
	r2.player.hero_id = "huang_gai"
	r2.player.data = {"name": "Huang Gai", "name_cn": "黃蓋"}
	r2.run(0.8)
	var sp: Dictionary = {}
	var sp2: Dictionary = {}
	var sp3: Dictionary = {}
	for c in r2.of_type("say"):
		if c["text"] == "p1":
			sp = c["speaker"]
		if c["text"] == "p2":
			sp2 = c["speaker"]
		if c["text"] == "p3":
			sp3 = c["speaker"]
	var s_ok: bool = sp.get("hero", "") == "huang_gai" and sp.get("name", "") == "Huang Gai" and sp.get("team", 1) == 0 and sp.get("id", "") == "player"
	var s2_ok: bool = sp2.get("hero", "") == "huang_gai" and sp2.get("team", 1) == 0
	var sk: Array = r2.of_type("spawn_officer")
	var k_ok: bool = sk.size() == 1 and sk[0]["id"] == "zy_npc" and sp3.get("hero", "") == "zhao_yun"
	var h_ok: bool = r2.has_message("toast", "info") and r2.said_count("toast") == 0
	ck(g, "speaker player / hud / skip_if_player", s_ok and s2_ok and k_ok and h_ok, "%s" % [[s_ok, s2_ok, k_ok, h_ok]])


func t_objective_extras() -> void:
	var g := "new: objective keys"
	# reach who + hint_radius/reveal
	var objs: Array = [{"id": "r1", "type": "reach", "target": [60, 60, 5], "hint_radius": 40, "reveal": 25, "text": "find"},
		{"id": "r2", "type": "reach", "target": "hill", "who": "sima", "text": "lure", "main": false}, never()]
	var r := mk({"objectives": objs, "officers": [{"id": "sima", "team": "enemy", "pos": [-80, 60]}]})
	var sm: MockFighter = r.add_officer("sima", 1, Vector2(-80, 60))
	r.run(1.0)
	var o: Dictionary = r.obj("r1")
	var jit: float = (o["pos"] as Vector2).distance_to(Vector2(60, 60))
	var a_ok: bool = float(o["hint_radius"]) == 40.0 and jit <= 12.01
	r.player.p = Vector2(45, 55)
	r.run(0.6)
	o = r.obj("r1")
	var b_ok: bool = o["pos"] == Vector2(60, 60) and float(o["hint_radius"]) == 0.0 and not o["done"]
	r.player.p = Vector2(-40, 30)
	r.run(0.6)
	var c_ok: bool = not r.obj("r2")["done"]
	sm.p = Vector2(-40, 30)
	r.run(0.6)
	var d_ok: bool = r.obj("r2")["done"]
	ck(g, "reach hint_radius/reveal and who", a_ok and b_ok and c_ok and d_ok, "%s jit=%.1f" % [[a_ok, b_ok, c_ok, d_ok], jit])
	# survive.area: the timer runs only inside
	var rs := mk({"objectives": [{"id": "s", "type": "survive", "time": 10, "area": "hill", "text": "hold"}]})
	rs.run(8.0)
	var s1: bool = not rs.obj("s")["done"] and rs.obj("s")["progress"] == 0.0
	rs.player.p = Vector2(-40, 30)
	rs.run(6.0)
	var s2: bool = not rs.obj("s")["done"] and rs.obj("s")["progress"] > 0.4
	rs.run(6.0)
	ck(g, "survive.area counts only inside", s1 and s2 and rs.obj("s")["done"], "%s" % [[s1, s2, rs.obj("s")["done"]]])
	# a base that is the target of an objective stays inactive until it opens
	var bases: Array = [{"id": "far", "name": "Far", "pos": [0, 0], "radius": 9, "owner": "enemy"}]
	var ob: Array = [{"id": "a", "type": "kos", "count": 1, "text": "a"},
		{"id": "b", "type": "capture", "target": "far", "after": ["a"], "text": "b"}]
	var rb := mk({"bases": bases, "objectives": ob})
	rb.player.p = Vector2(0, 0)
	rb.run(6.0)
	var g1: bool = rb.dr.bases[0]["owner"] == "enemy" and not rb.dr.bases[0]["active"] and rb.dr.hud_state()["bases"].size() == 0
	kills(rb, 1)
	rb.run(6.0)
	var g2: bool = rb.dr.bases[0]["owner"] == "player" and rb.dr.state == "victory"
	ck(g, "base of a closed objective is inactive (hidden, not capturable)", g1 and g2, "%s" % [[g1, g2]])
	# escort dest key
	var re := mk({"officers": [{"id": "liu", "team": "player", "pos": [0, 0]}], "bases": bases,
		"objectives": [{"id": "e", "type": "escort", "ally": "liu", "dest": "far", "text": "e"}]})
	var lf: MockFighter = re.add_officer("liu", 0, Vector2(30, 0))
	re.run(0.6)
	lf.p = Vector2(3, 0)
	re.run(0.6)
	ck(g, "escort dest = base id", re.dr.state == "victory")


func t_wave_extras() -> void:
	var g := "new: spawn_wave keys"
	var acts: Array = [
		{"type": "spawn_wave", "team": 1, "at": [40, 40], "count": 10, "kind": "rider", "formation": "line", "squad": "s1", "ai": "charge", "goal": "b9", "speed": 1.2,
			"avoid_fire": true, "tag": "t1", "torch": true, "follow": "capt", "reserve": 5},
		{"type": "spawn_wave", "team": 1, "at": [41, 41], "count": 4, "order": "attack camp_x"},
		{"type": "spawn_wave", "team": 0, "at": [42, 42], "count": 4, "order": "follow liu"},
		{"type": "spawn_wave", "team": 1, "at": [43, 43], "count": 4, "order": "defend"},
		{"type": "spawn_wave", "team": 0, "at": [44, 44], "count": 4, "order": "advance", "goal": "gate_ram"},
		{"type": "spawn_wave", "team": 1, "at": [45, 45], "count": 4, "goal": "player"}]
	var r := mk({"bases": [{"id": "gate_ram", "pos": [-30, 12], "radius": 6, "owner": "enemy"}], "objectives": [never()], "events": [ev("e", {"type": "start"}, acts)]})
	r.run(1.0)
	var w: Array = r.sim.waves
	var o0: Dictionary = w[0]["opts"] if w.size() > 0 else {}
	var a_ok: bool = w.size() >= 4 and w[0]["pos"] == Vector2(40, 40) and o0.get("kind", "") == "rider" and o0.get("formation", "") == "line" \
		and o0.get("squad", "") == "s1" and o0.get("order", "") == "hunt" and o0.get("goal", "") == "b9" and o0.get("speed", 0.0) == 1.2 \
		and o0.get("avoid_fire", false) == true and o0.get("tag", "") == "t1" and o0.get("torch", false) == true and o0.get("follow", "") == "capt"
	var b_ok: bool = w.size() >= 4 and w[1]["opts"]["order"] == "base" and w[1]["opts"]["base"] == "camp_x"
	var c_ok: bool = w.size() >= 4 and w[2]["team"] == 0 and w[2]["opts"]["order"] == "follow" and w[2]["opts"]["follow"] == "liu"
	var d_ok: bool = w.size() >= 4 and w[3]["opts"]["order"] == "hold"
	var e_ok: bool = w.size() >= 6 and w[4]["opts"]["goal"] == Vector2(-30, 12) and w[4]["opts"]["goal_id"] == "gate_ram" and w[5]["opts"]["goal"] == "player" and not w[5]["opts"].has("goal_id")
	ck(g, "kind, formation, squad, ai alias, goal, tag, torch, follow, attack/defend/follow words", a_ok and b_ok and c_ok and d_ok and e_ok, "%s" % [[a_ok, b_ok, c_ok, d_ok, e_ok]])
	var rq := mk({"objectives": [never()], "events": [ev("e", {"type": "start"}, [{"type": "reserve", "add": 7}])]})
	rq.run(0.5)
	ck(g, "reserve add (action) turns the counter on", rq.dr.hud_state()["reserve"] != null and rq.dr.hud_state()["reserve"]["n"] == 7)
	# orders with squad
	var acts2: Array = [{"type": "order", "squad": "gate", "order": "hold", "pos": [1, 2]},
		{"type": "retreat", "squad": "gate", "to": [5, 5]}, {"type": "morale", "squad": "wall_w", "delta": -100},
		{"type": "morale", "group": "wall_e", "delta": -1.0}, {"type": "morale", "squad": "camp_half", "delta": -0.05}]
	var r2 := mk({"objectives": [never()], "events": [ev("e", {"type": "start"}, acts2)]})
	r2.run(0.5)
	var sq: Array = []
	for c in r2.sim.calls:
		if c["fn"] == "order_squad":
			sq.append(c)
	var s_ok: bool = sq.size() == 5 and sq[0]["squad"] == "gate" and sq[0]["order"] == "hold" and sq[1]["order"] == "retreat" and sq[1]["params"]["pos"] == Vector2(5, 5) \
		and sq[2]["squad"] == "wall_w" and sq[2]["order"] == "abandon" and sq[3]["squad"] == "wall_e" and sq[3]["order"] == "abandon" \
		and sq[4]["order"] == "morale" and sq[4]["params"]["delta"] == -0.05 and sq[2]["params"]["delta"] == -1.0
	ck(g, "order / retreat / morale with squad", s_ok, "%s" % [sq.size()])


func t_goal_fallback() -> void:
	var g := "new: officer goal, fallback"
	# goal of an officer = ally_order goto (until replaced): start officer, event officer, officer action, array goal, unknown goal
	var officers: Array = [{"id": "sima", "team": "enemy", "pos": [10, 10], "arrive": "start", "goal": "depot", "speed": 0.8},
		{"id": "late", "team": "enemy", "pos": [30, 10], "arrive": "event", "goal": [-20, 5]},
		{"id": "lost", "team": "enemy", "pos": [40, 10], "arrive": "event", "goal": "nowhere"}]
	var acts: Array = [{"type": "spawn_officer", "officer": "late"}, {"type": "spawn_officer", "officer": "lost"},
		{"type": "officer", "id": "sima", "set": {"goal": [7, 8]}}, {"type": "officer", "id": "sima", "set": {"speed": 1.2}}]
	var r := mk({"bases": [{"id": "depot", "pos": [50, 20], "radius": 8, "owner": "enemy"}], "officers": officers, "objectives": [never()],
		"events": [ev("e", {"type": "time", "t": 2}, acts)]})
	r.add_officer("sima", 1, Vector2(10, 10))
	r.run(1.0)
	var o1: Array = r.of_type("ally_order")
	var a_ok: bool = o1.size() == 1 and o1[0]["id"] == "sima" and o1[0]["order"] == "goto" and o1[0]["pos"] == Vector2(50, 20) and o1[0]["time"] == 0.0
	var st: Array = r.of_type("officer_set")
	var s_ok: bool = st.size() >= 1 and st[0]["set"]["speed"] == 0.8
	r.run(2.0)
	var o2: Array = r.of_type("ally_order")
	var b_ok: bool = o2.size() == 3 and o2[1]["id"] == "late" and o2[1]["pos"] == Vector2(-20, 5) and o2[2]["id"] == "sima" and o2[2]["pos"] == Vector2(7, 8)
	var w_ok: bool = false
	for w in r.dr.warnings:
		if str(w).contains("unknown goal"):
			w_ok = true
	var n_goal := 0
	for c in o2:
		if c["id"] == "lost":
			n_goal += 1
	ck(g, "officer goal = ally_order goto (start, event, officer action), unknown goal warns, speed in officer_set", a_ok and s_ok and b_ok and w_ok and n_goal == 0, "%s" % [[a_ok, s_ok, b_ok, w_ok, n_goal, o2.size()]])
	# timed fallback: explicit fallback_after, and the default of a reach that waits for an officer
	var objs: Array = [{"id": "f1", "type": "reach", "target": [90, 70, 4], "text": "walk there", "fallback_after": 12},
		{"id": "f2", "type": "reach", "target": [-90, -70, 4], "who": "sima", "text": "lure", "main": false}, never()]
	var r2 := mk({"officers": [{"id": "sima", "team": "enemy", "pos": [10, 10], "arrive": "start"}], "objectives": objs, "events": []})
	r2.add_officer("sima", 1, Vector2(10, 10))
	r2.run(10.0)
	var c_ok: bool = not r2.obj("f1")["done"] and r2.dr.fallbacks_used.size() == 0
	r2.run(3.0)
	var d_ok: bool = r2.obj("f1")["done"] and r2.dr.fallbacks_used == ["f1"] and not r2.obj("f2")["done"]
	r2.run(160.0)
	var e_ok: bool = not r2.obj("f2")["done"]
	r2.run(15.0)
	var f_ok: bool = r2.obj("f2")["done"] and r2.dr.fallbacks_used == ["f1", "f2"] and r2.dr.state == "playing"
	ck(g, "fallback_after completes an objective; reach with who completes after 180 s by itself", c_ok and d_ok and e_ok and f_ok, "%s" % [[c_ok, d_ok, e_ok, f_ok]])


func t_free_tokens_lose() -> void:
	var g := "new: free mode, tokens, base_lost"
	# tokens
	var acts: Array = [{"type": "say", "speaker": "", "text": "Well fought, {courtesy}! {player} leads."}, {"type": "message", "text": "{player} / {courtesy}"},
		{"type": "spawn_officer", "officer": {"id": "x", "hero": null, "generic": {"name": "X"}, "team": "enemy", "pos": [30, 30], "lines": {"taunt": "Come, {courtesy}!", "n": 3}}},
		{"type": "timer", "id": "t", "time": 50, "text": "{player} must hold"}]
	var r := mk({"objectives": [{"id": "o1", "type": "kos", "count": 9999, "text": "Lead on, {courtesy}"}], "events": [ev("e", {"type": "start"}, acts)]})
	r.run(0.6)
	var says: Array = r.says()
	var a_ok: bool = says.size() >= 1 and says[0] == "Well fought, Zilong! Zhao Yun leads." and r.has_message("Zhao Yun / Zilong", "info")
	var sp: Array = r.of_type("spawn_officer")
	var b_ok: bool = sp.size() == 1 and sp[0]["lines"]["taunt"] == "Come, Zilong!" and sp[0]["lines"]["n"] == 3
	var hs: Dictionary = r.dr.hud_state()
	var c_ok: bool = hs["objectives"][0]["text"] == "Lead on, Zilong" and hs["timers"][0]["text"] == "Zhao Yun must hold"
	var d_ok: bool = Director.fill_text("{player}|{courtesy}", {"name": "Lu Bu"}) == "Lu Bu|Lu Bu" and Director.fill_text("plain", {}) == "plain"
	ck(g, "tokens {player} and {courtesy} in say, message, objective, timer, officer lines; Director.fill_text", a_ok and b_ok and c_ok and d_ok, "%s" % [[a_ok, b_ok, c_ok, d_ok]])
	# free mode
	var offs: Array = [{"id": "e1", "hero": null, "generic": {"name": "E1"}, "team": "enemy", "pos": [20, 20], "arrive": "event", "hp_floor": 0.3, "shield": true, "goal": "b"},
		{"id": "boss", "hero": null, "generic": {"name": "Boss"}, "team": "enemy", "pos": [30, 30], "arrive": "start", "boss": true},
		{"id": "al_me", "hero": "zhao_yun", "team": "ally", "pos": [5, 5], "arrive": "start"},
		{"id": "al_late", "hero": null, "generic": {"name": "L"}, "team": "ally", "pos": [6, 6], "arrive": "event"}]
	var camp_extra: Dictionary = {"map": {"size": [200, 160], "walls": [{"id": "w1", "path": [[0, 0], [10, 0]], "gates": [{"id": "g_closed", "open": false}, {"id": "g_open", "open": true}]}]}, "officers": offs, "objectives": [{"id": "story", "type": "kos", "count": 5, "text": "story"}],
		"events": [ev("story_ev", {"type": "start"}, [sa("story line")])], "lose": [{"type": "base_lost"}, {"type": "timer", "time": 30}],
		"soldiers": {"enemy": 20, "ally": 10}}
	var rf := TestRig.new()
	rf.start(camp(camp_extra), "normal", {"mode": "free"})
	rf.add_officer("e1", 1, Vector2(20, 20))
	rf.add_officer("boss", 1, Vector2(30, 30), true)
	rf.run(1.0)
	var spf: Array = rf.of_type("spawn_officer")
	var ids: Array = []
	for c in spf:
		ids.append(c["id"])
	var clr: Array = []
	for c in rf.of_type("officer_set"):
		if c["id"] == "boss" and c["set"].get("hp_floor", 1.0) == 0.0 and c["set"].get("shield", true) == false:
			clr.append(c)
	var gates_open: Array = []
	for c in rf.of_type("open_gate"):
		gates_open.append(c["id"])
	var late_ok: bool = ids.has("e1") and clr.size() == 1 and gates_open == ["g_closed"]      # the officer that arrives by event is spawned on tick 1, the story flags of the others are cleared
	var e_ok: bool = late_ok and rf.dr.free_mode and rf.of_type("say").size() == 0 and rf.obj("story").is_empty() and not rf.obj("free_officers").is_empty() and not rf.obj("free_commander").is_empty()
	var f_ok: bool = not rf.obj("free_commander")["active"] and rf.obj("free_officers")["active"]
	rf.kill_officer("e1", true)
	rf.run(1.0)
	var g_ok: bool = rf.obj("free_officers")["done"] and rf.obj("free_commander")["active"] and rf.dr.state == "playing"
	rf.run(40.0)      # no 30 s timer of the story, no base_lost: still playing
	var h_ok: bool = rf.dr.state == "playing" and rf.dr.waves_spawned >= 1
	rf.kill_officer("boss", true)
	rf.run(1.0)
	var i_ok: bool = rf.dr.state == "victory"
	var rf2 := TestRig.new()
	rf2.start(camp(camp_extra), "normal", {"mode": "free"})
	rf2.add_officer("e1", 1, Vector2(20, 20))
	rf2.run(1.0)
	var spawned: Array = []
	for c in rf2.of_type("spawn_officer"):
		spawned.append(c["id"])
	var j_ok: bool = not spawned.has("al_me") and not spawned.has("al_late")
	ck(g, "free mode: officers become objectives (officers, then commander), no story, no budget, lose only by player death and time", e_ok and f_ok and g_ok and h_ok and i_ok and j_ok, "%s" % [[e_ok, f_ok, g_ok, h_ok, i_ok, j_ok]])
	# base_lost with warn, hold, grace
	var bases: Array = [{"id": "gate", "name": "Gate", "pos": [0, 0], "radius": 9, "owner": "player", "lose_time": 3}]
	var lose: Array = [{"type": "base_lost", "target": "gate", "hold": 20, "grace": 45}]
	var rb := mk({"bases": bases, "objectives": [never()], "lose": lose})
	for i in range(6):
		rb.sim.add(1, 0, Vector2(2 + i, 2))
	rb.run(1.5)
	var k_ok: bool = rb.has_message("under attack", "warn") and rb.dr.hud_state()["bases"][0]["attacked"] == true
	rb.run(4.0)       # lose_time 3 s: the gate has fallen, but hold 20 s and grace 45 s keep the game going
	var l_ok: bool = rb.dr.bases[0]["owner"] == "enemy" and rb.dr.state == "playing" and rb.dr.hud_state()["bases"][0]["lost_left"] > 30.0
	rb.run(25.0)      # 30 s: hold (20 s) is over, grace (45 s since the first warning) is not
	var m_ok: bool = rb.dr.state == "playing"
	rb.run(20.0)
	var n_ok: bool = rb.dr.state == "defeat" and rb.dr.reason == "base_lost"
	# retaking inside the hold time cancels the defeat
	var rr := mk({"bases": bases, "objectives": [never()], "lose": [{"type": "base_lost", "target": "gate", "hold": 20, "grace": 5}]})
	for i in range(6):
		rr.sim.add(1, 0, Vector2(2 + i, 2))
	rr.run(5.0)
	var fallen: bool = rr.dr.bases[0]["owner"] == "enemy" and rr.dr.state == "playing"
	rr.player.p = Vector2(0, 0)
	for k in range(rr.sim.px.size()):
		if rr.sim.live[k] and rr.sim.team_a[k] == 1:
			rr.sim.kill_index(k)
	rr.run(15.0)
	var o_ok: bool = fallen and rr.dr.bases[0]["owner"] == "player" and rr.dr.state == "playing"
	ck(g, "base_lost: warning message and attacked flag, hold and grace delay the defeat, retaking cancels it", k_ok and l_ok and m_ok and n_ok and o_ok, "%s" % [[k_ok, l_ok, m_ok, n_ok, o_ok]])


func t_officer_cmds() -> void:
	var g := "new: officer, grant, wall"
	var officers: Array = [{"id": "sima", "team": "enemy", "pos": [10, 10], "arrive": "start", "hp_floor": 0.35, "goal": "depot", "defeat_style": "withdraw"},
		{"id": "yu", "team": "enemy", "pos": [20, 10], "arrive": "start", "shield": {"until": "o1"}, "min_hp_pct": 0.5},
		{"id": "late", "team": "enemy", "pos": [30, 10], "arrive": "event", "hp_floor": 0.2, "shield": true}]
	var acts: Array = [{"type": "spawn_officer", "officer": "late"}, {"type": "officer", "id": "sima", "set": {"hp_floor": 0.2, "waver": 3}},
		{"type": "grant", "hp": 0.5, "gauge": 0.6}, {"type": "raise_wall", "id": "wall_w"}, {"type": "morale", "target": "yu", "waver": 4}]
	var r := mk({"officers": officers, "objectives": [{"id": "o1", "type": "kos", "count": 1, "text": "o1"}, never()],
		"events": [ev("e", {"type": "time", "t": 2}, acts)]})
	r.add_officer("sima", 1, Vector2(10, 10))
	r.add_officer("yu", 1, Vector2(20, 10))
	r.run(1.0)
	var sets: Array = r.of_type("officer_set")
	var by: Dictionary = {}
	for c in sets:
		by[c["id"]] = c["set"]
	var a_ok: bool = by.has("sima") and by["sima"]["hp_floor"] == 0.35 and by["sima"]["goal"] == "depot" and by["sima"]["defeat_style"] == "withdraw" \
		and by.has("yu") and by["yu"]["shield"] == true and by["yu"]["hp_floor"] == 0.5
	r.run(2.0)
	var spn: Array = r.of_type("spawn_officer")
	var b_ok: bool = spn.size() == 1 and spn[0]["hp_floor"] == 0.2 and spn[0]["shield"] == true
	var sets2: Array = r.of_type("officer_set")
	var c_ok := false
	var w_ok := false
	for c in sets2:
		if c["id"] == "sima" and c["set"].get("hp_floor", 0.0) == 0.2 and c["set"].get("waver", 0) == 3:
			c_ok = true
		if c["id"] == "yu" and c["set"].get("waver", 0.0) == 4.0:
			w_ok = true
	var gr: Array = r.of_type("grant")
	var d_ok: bool = gr.size() == 1 and gr[0]["hp"] == 0.5 and gr[0]["gauge"] == 0.6
	var rw: Array = r.of_type("raise_wall")
	var e_ok: bool = rw.size() == 1 and rw[0]["id"] == "wall_w" and rw[0]["time"] == 2.5
	kills(r, 1)
	r.run(1.0)
	var rel := false
	for c in r.of_type("officer_set"):
		if c["id"] == "yu" and c["set"].get("shield", true) == false:
			rel = true
	ck(g, "officer_set from defs (hp_floor, shield, goal, defeat_style), spawn command keys", a_ok and b_ok, "%s" % [[a_ok, b_ok]])
	ck(g, "officer action, waver, grant, raise_wall", c_ok and w_ok and d_ok and e_ok, "%s" % [[c_ok, w_ok, d_ok, e_ok]])
	ck(g, "shield {until} drops when the objective is done", rel)


func t_buff() -> void:
	var g := "new: buff"
	var acts: Array = [{"type": "buff", "name": "signal", "team": 0, "dur": 10, "zone": "slope", "speed": 1.35, "dmg": 1.4, "flag": true, "max": 14, "reach": 1.1, "who": "player", "fx": "awaken"},
		{"type": "buff", "name": "signal", "extend": 3, "delay": 4}, {"type": "buff", "name": "signal", "extend": 30, "delay": 5},
		{"type": "buff", "name": "other", "dur": 100, "delay": 1}, {"type": "buff", "name": "other", "stop": true, "delay": 2}]
	var evs: Array = [ev("e", {"type": "start"}, acts), ev("be", {"type": "buff_end", "name": "signal"}, [sa("signal_over")])]
	var r := mk({"objectives": [never()], "events": evs})
	r.run(0.5)
	var bf: Array = r.of_type("buff")
	var a_ok: bool = bf.size() >= 1 and bf[0]["on"] == true and bf[0]["name"] == "signal" and bf[0]["time"] == 10.0 and bf[0]["zone"] == "slope" and bf[0]["speed"] == 1.35 and bf[0]["dmg"] == 1.4 and bf[0]["reach"] == 1.1 and bf[0]["who"] == "player" and bf[0]["fx"] == "awaken"
	var hb: Array = r.dr.hud_state()["buffs"]
	var b_ok: bool = hb.size() == 1 and hb[0]["name"] == "signal" and hb[0]["flag"] == true and hb[0]["left"] > 8.0
	r.run(1.0)
	var ob: Array = r.dr.hud_state()["buffs"]
	var c_ok: bool = ob.size() == 2
	r.run(1.0)
	var d_ok: bool = r.dr.hud_state()["buffs"].size() == 1
	r.run(8.0)
	# 10 + 3 = 13, then +30 capped by max 14 -> ends at 14 s after start
	var still: bool = r.dr.hud_state()["buffs"].size() == 1 and r.said_count("signal_over") == 0
	r.run(4.0)
	var e_ok: bool = r.dr.hud_state()["buffs"].size() == 0 and r.said_count("signal_over") == 1
	var offs := 0
	for c in r.of_type("buff"):
		if c["on"] == false:
			offs += 1
	ck(g, "buff command, hud buffs, extend with max, stop, buff_end event", a_ok and b_ok and c_ok and d_ok and still and e_ok and offs == 2, "%s offs=%d" % [[a_ok, b_ok, c_ok, d_ok, still, e_ok], offs])


func t_duel() -> void:
	var g := "new: duel"
	var officers: Array = [{"id": "ma", "team": "enemy", "pos": [0, 6], "arrive": "start"}]
	var d1: Dictionary = {"type": "duel", "a": "player", "b": "ma", "center": [0, 6], "radius": 14, "end_hp": 0.4, "draw_hp": 0.25, "time": 20, "bare": true}
	var evs: Array = [ev("e", {"type": "start"}, [d1]), ev("de", {"type": "duel_end", "result": "win"}, [sa("won")]), ev("dd", {"type": "duel_end", "result": "draw"}, [sa("drawn")])]
	var objs: Array = [{"id": "o3", "type": "defeat", "target": "ma", "text": "beat ma"}, never()]
	var r := mk({"officers": officers, "objectives": objs, "events": evs})
	var ma: MockFighter = r.add_officer("ma", 1, Vector2(0, 6))
	r.run(1.0)
	var dc: Array = r.of_type("duel")
	var a_ok: bool = dc.size() == 1 and dc[0]["on"] == true and dc[0]["a"] == "player" and dc[0]["b"] == "ma" and dc[0]["center"] == Vector2(0, 6) and dc[0]["bare"] == true
	var h1: Variant = r.dr.hud_state()["duel"]
	var hud_ok: bool = h1 != null and h1["b"] == "ma" and h1["left"] > 15.0
	ma.hp = 35.0
	r.run(1.0)
	dc = r.of_type("duel")
	var b_ok: bool = dc.size() == 2 and dc[1]["on"] == false and dc[1]["result"] == "win" and r.obj("o3")["done"] and r.said_count("won") == 1
	var rt: Array = r.of_type("retreat")
	var c_ok: bool = rt.size() == 1 and rt[0]["ids"][0] == "ma" and rt[0]["counts_as_defeated"] == true and r.dr.hud_state()["duel"] == null
	# draw by time (draw_counts false: not defeated), draw by player hp
	var d2: Dictionary = {"type": "duel", "a": "player", "b": "ma", "center": [0, 6], "time": 5, "draw_counts": false}
	var r2 := mk({"officers": officers, "objectives": objs, "events": [ev("e", {"type": "start"}, [d2]), ev("dd", {"type": "duel_end", "result": "draw"}, [sa("drawn")])]})
	r2.add_officer("ma", 1, Vector2(0, 6))
	r2.run(6.5)
	var e_ok: bool = r2.said_count("drawn") == 1 and not r2.obj("o3")["done"] and r2.dr.state == "playing"
	var r3 := mk({"officers": officers, "objectives": objs, "events": [ev("e", {"type": "start"}, [d1]), ev("dd", {"type": "duel_end", "result": "draw"}, [sa("drawn")])]})
	r3.add_officer("ma", 1, Vector2(0, 6))
	r3.run(1.0)
	r3.player.hp = 20.0
	r3.run(1.0)
	var f_ok: bool = r3.said_count("drawn") == 1 and r3.obj("o3")["done"]
	ck(g, "duel start command, hud, win by hp (ma retreats, counts as defeated, event)", a_ok and hud_ok and b_ok and c_ok, "%s" % [[a_ok, hud_ok, b_ok, c_ok]])
	ck(g, "duel draw by time (draw_counts false) and by player hp", e_ok and f_ok, "%s" % [[e_ok, f_ok]])


func t_retreat() -> void:
	var g := "new: retreat"
	var officers: Array = [{"id": "lu", "team": "enemy", "pos": [0, 0]}, {"id": "ze", "team": "enemy", "pos": [10, 0]},
		{"id": "zf", "team": "player", "pos": [20, 0]}]
	var objs: Array = [{"id": "d1", "type": "defeat", "target": "lu", "text": "d1", "main": false}, {"id": "d2", "type": "defeat", "target": "ze", "text": "d2", "main": false}, never()]
	var acts: Array = [{"type": "retreat", "id": "lu", "team": 1, "to": [50, 0], "counts_as_defeated": true, "leap": true},
		{"type": "retreat", "ids": ["ze"], "team": 1, "to": [50, 0], "leave": true}, {"type": "retreat", "ids": ["zf"], "team": 0, "to": [-50, 0], "protect": true, "return_after": 5, "heal_to": 0.8}]
	var r := mk({"officers": officers, "objectives": objs, "events": [ev("e", {"type": "start"}, acts)]})
	r.add_officer("lu", 1, Vector2(0, 0))
	var ze: MockFighter = r.add_officer("ze", 1, Vector2(10, 0))
	r.add_officer("zf", 0, Vector2(20, 0))
	r.run(1.0)
	var rt: Array = r.of_type("retreat")
	var a_ok: bool = rt.size() == 3 and rt[0]["to"] == Vector2(50, 0) and rt[0]["leap"] == true and rt[0]["counts_as_defeated"] == true and r.obj("d1")["done"]
	var b_ok: bool = not r.obj("d2")["done"]
	ze.p = Vector2(48, 0)
	r.run(1.0)
	var c_ok: bool = r.obj("d2")["done"]
	r.run(5.0)
	var rets: Array = r.of_type("return")
	var d_ok: bool = rets.size() == 1 and rets[0]["id"] == "zf" and rets[0]["heal_to"] == 0.8
	ck(g, "retreat: counts_as_defeated, leave (counts on arrival), protect + return", a_ok and b_ok and c_ok and d_ok, "%s" % [[a_ok, b_ok, c_ok, d_ok]])
	# ally_rule: an ally under 25% hp retreats and returns
	var r2 := mk({"officers": [{"id": "zf", "team": "player", "pos": [20, 0]}], "objectives": [never()], "ally_rule": {"retreat_at": 0.25, "return_after": 6, "heal_to": 0.7}})
	var zf: MockFighter = r2.add_officer("zf", 0, Vector2(20, 0))
	r2.run(1.0)
	var n0: int = r2.of_type("retreat").size()
	zf.hp = 20.0
	r2.run(1.0)
	var rt2: Array = r2.of_type("retreat")
	var e_ok: bool = n0 == 0 and rt2.size() == 1 and rt2[0]["protect"] == true and rt2[0]["ids"][0] == "zf"
	r2.run(1.0)
	var once_ok: bool = r2.of_type("retreat").size() == 1
	r2.run(6.0)
	ck(g, "ally_rule retreat at 25% hp (once) and return", e_ok and once_ok and r2.of_type("return").size() == 1, "%s" % [[e_ok, once_ok]])


func t_carry() -> void:
	var g := "new: carry"
	var acts: Array = [{"type": "carry", "id": "a_dou", "name": "A-Dou", "hp": 60, "share": 0.25, "regen": 2, "regen_delay": 6}]
	var r := mk({"objectives": [never()], "events": [ev("e", {"type": "start"}, acts)], "lose": [{"type": "ally_dead", "target": "a_dou"}]})
	r.run(1.0)
	var c0: Variant = r.dr.hud_state()["carry"]
	var a_ok: bool = c0 != null and c0["id"] == "a_dou" and c0["hp"] == 60.0 and c0["name"] == "A-Dou"
	r.dr.notify("player_hit", {"amount": 40.0})
	var b_ok: bool = absf(float(r.dr.hud_state()["carry"]["hp"]) - 50.0) < 0.001
	r.player.phase = "musou"
	r.dr.notify("player_hit", {"amount": 100.0})
	var c_ok: bool = absf(float(r.dr.hud_state()["carry"]["hp"]) - 50.0) < 0.001
	r.player.phase = "idle"
	r.run(5.0)
	var no_regen: bool = float(r.dr.hud_state()["carry"]["hp"]) == 50.0
	r.run(4.0)
	var d_ok: bool = no_regen and float(r.dr.hud_state()["carry"]["hp"]) > 51.0
	r.dr.notify("player_hit", {"amount": 400.0})
	r.run(0.5)
	var e_ok: bool = r.dr.hud_state()["carry"] == null and r.dr.state == "defeat" and r.dr.reason == "ally_dead"
	ck(g, "carry: share of damage, musou immunity, regen after delay, death = ally_dead", a_ok and b_ok and c_ok and d_ok and e_ok, "%s" % [[a_ok, b_ok, c_ok, d_ok, e_ok]])
	var r2 := mk({"objectives": [never()], "events": [ev("e", {"type": "start"}, acts + [{"type": "carry", "id": "a_dou", "drop": true, "delay": 1}])]})
	r2.run(2.0)
	ck(g, "carry drop", r2.dr.hud_state()["carry"] == null)


func t_reserve() -> void:
	var g := "new: ally reserve"
	var bases: Array = [{"id": "b_a", "name": "A", "pos": [-50, 0], "radius": 9, "owner": "player"}, {"id": "b_b", "name": "B", "pos": [50, 0], "radius": 9, "owner": "enemy"}]
	var sol: Dictionary = {"enemy": 10, "ally": 0, "ally_reserve": 30, "reserve_field": 20, "reserve_batch": 8, "reserve_every": 3, "reserve_at": ["b_a", "b_b"]}
	var r := mk({"soldiers": sol, "bases": bases, "objectives": [never()], "lose": [{"type": "reserve_empty"}]})
	r.run(2.0)
	var n0: int = r.sim.waves.size()
	r.run(10.0)
	var wv: Array = []
	for w in r.sim.waves:
		if w["team"] == 0:
			wv.append(w)
	var a_ok: bool = n0 == 0 and wv.size() >= 3 and wv[0]["pos"] == Vector2(-50, 0) and wv[0]["n"] == 8 and wv[0]["opts"]["order"] == "hunt"
	var field: int = r.sim.count(0)
	var b_ok: bool = field == 20 and r.dr.hud_state()["reserve"]["n"] == 30 and r.dr.hud_state()["reserve"]["max"] == 30
	# 10 allied soldiers die: the reserve falls by 10 and the field is refilled
	var killed := 0
	for i in range(r.sim.px.size()):
		if killed < 10 and r.sim.live[i] and r.sim.team_a[i] == 0:
			r.sim.kill_index(i)
			killed += 1
	r.run(2.5)
	var c_ok: bool = r.dr.hud_state()["reserve"]["n"] == 20
	r.run(8.0)
	var d_ok: bool = r.sim.count(0) == 20 and r.dr.state == "playing"
	# all die: lose reserve_empty
	for i in range(r.sim.px.size()):
		if r.sim.live[i] and r.sim.team_a[i] == 0:
			r.sim.kill_index(i)
	r.run(2.0)
	var e_ok: bool = r.dr.hud_state()["reserve"]["n"] == 0 and r.dr.state == "defeat" and r.dr.reason == "reserve_empty"
	var res: Dictionary = r.dr.result({})
	var f_ok: bool = res["reserve_left"] == 0
	ck(g, "reserve: batches of 8 every 3 s at the last owned base, cap, counter, deaths, reserve_empty, reserve_left", a_ok and b_ok and c_ok and d_ok and e_ok and f_ok, "%s" % [[a_ok, b_ok, c_ok, d_ok, e_ok, f_ok]])


func never2() -> Dictionary:
	return {"id": "never", "type": "kos", "count": 99999, "text": "Endless"}


func t_build() -> void:
	var g := "new: build site"
	var nw: Dictionary = {"enemy": 0, "ally": 0}
	var bases: Array = [{"id": "ws_w", "name": "W", "pos": [0, 0], "radius": 10, "owner": "neutral",
		"build": {"wall": "wall_w", "time": 30, "workers": 6, "min_workers": 3, "player_bonus": 0.5}}]
	var evs: Array = [ev("e", {"type": "base_captured", "id": "ws_w"}, [sa("built")])]
	var r := mk({"bases": bases, "objectives": [never2()], "soldiers": nw, "events": evs})
	for i in range(6):
		r.sim.add(0, 0, Vector2(1 + i, 1))
	r.run(15.0)
	var half: float = float(r.dr.bases[0]["progress"])
	var a_ok: bool = half > 0.4 and half < 0.6
	r.run(16.0)
	var rw: Array = r.of_type("raise_wall")
	var b_ok: bool = r.dr.bases[0]["owner"] == "player" and rw.size() == 1 and rw[0]["id"] == "wall_w" and r.said_count("built") == 1
	# 3 workers = half speed, 2 workers = paused, the player adds 50%
	var r2 := mk({"bases": bases, "objectives": [never2()], "soldiers": nw})
	for i in range(3):
		r2.sim.add(0, 0, Vector2(1 + i, 1))
	r2.run(10.0)
	var p3: float = float(r2.dr.bases[0]["progress"])
	var r3 := mk({"bases": bases, "objectives": [never2()], "soldiers": nw})
	for i in range(2):
		r3.sim.add(0, 0, Vector2(1 + i, 1))
	r3.run(10.0)
	var p2: float = float(r3.dr.bases[0]["progress"])
	var r4 := mk({"bases": bases, "objectives": [never2()], "soldiers": nw})
	for i in range(6):
		r4.sim.add(0, 0, Vector2(1 + i, 1))
	r4.player.p = Vector2(0, 0)
	r4.run(10.0)
	var p6p: float = float(r4.dr.bases[0]["progress"])
	var c_ok: bool = p3 > 0.12 and p3 < 0.2 and p2 == 0.0 and p6p > 0.45 and p6p < 0.55
	# enemies outnumber -> paused; the player alone still builds slowly (never a soft lock)
	var r5 := mk({"bases": bases, "objectives": [never2()], "soldiers": nw})
	for i in range(6):
		r5.sim.add(0, 0, Vector2(1 + i, 1))
	for i in range(8):
		r5.sim.add(1, 0, Vector2(-1 - i, 2))
	r5.run(8.0)
	var pe: float = float(r5.dr.bases[0]["progress"])
	var r6 := mk({"bases": bases, "objectives": [never2()], "soldiers": nw})
	r6.player.p = Vector2(0, 0)
	r6.run(15.0)
	var solo: float = float(r6.dr.bases[0]["progress"])
	var d_ok: bool = pe == 0.0 and solo > 0.2 and solo < 0.26
	ck(g, "build site: rate by workers, half speed at 3, paused below, +50% player, raise_wall, base_captured", a_ok and b_ok and c_ok, "%s half=%.2f p3=%.2f p2=%.2f p6p=%.2f" % [[a_ok, b_ok, c_ok], half, p3, p2, p6p])
	ck(g, "build site: paused when outnumbered, player alone builds (no soft lock)", d_ok, "pe=%.2f solo=%.2f" % [pe, solo])


func fire_cmds(r: TestRig, kind: String = "") -> Array:
	var out: Array = []
	for c in r.of_type("fire_attack"):
		if kind == "" or c.get("kind", "") == kind:
			out.append(c)
	return out


func node_state(r: TestRig, id: String) -> String:
	for n in r.dr.hud_state()["fire_nodes"]:
		if n["id"] == id:
			return n["state"]
	return ""


func t_fire() -> void:
	var g := "new: fire"
	# plain circle keeps working and gets dps and kind
	var r0 := mk({"objectives": [never()], "events": [ev("e", {"type": "start"}, [{"type": "fire_attack", "pos": [1, 2], "radius": 7, "time": 9, "network": false}])]})
	r0.run(0.5)
	var fc: Array = fire_cmds(r0)
	var circ_ok: bool = fc.size() == 1 and fc[0]["pos"] == Vector2(1, 2) and fc[0]["radius"] == 7.0 and fc[0]["time"] == 9.0 and fc[0]["dps"] == 8.0 and fc[0]["kind"] == "circle"
	var fire_notify := false
	for c in r0.sim.calls:
		if c["fn"] == "notify" and c["event"] == "fire":
			fire_notify = true
	ck(g, "plain fire_attack: circle with dps and kind, sim.notify fire", circ_ok and fire_notify)
	# node network: wind classes and delays
	var nodes: Array = [{"id": "A", "group": "decks", "pos": [0, 0], "radius": 12, "burn": 100}, {"id": "B", "group": "decks", "pos": [30, 0], "radius": 12, "burn": 100},
		{"id": "C", "group": "decks", "pos": [60, 0], "radius": 12, "burn": 100}, {"id": "D", "group": "decks", "pos": [0, 40], "radius": 12, "burn": 100},
		{"id": "E", "group": "decks", "pos": [-30, 0], "radius": 12, "burn": 100}]
	var links: Array = [{"a": "A", "b": "B", "down": 10, "side": 20, "up": 40, "calm": 30}, {"a": "B", "b": "C", "down": 10, "side": 20, "up": 40},
		{"a": "A", "b": "D", "down": 10, "side": 20, "up": 40}, {"a": "A", "b": "E", "down": 10, "side": 20, "up": null}]
	var fire: Dictionary = {"nodes": nodes, "links": links}
	var acts: Array = [{"type": "weather", "wind": {"dir": [1, 0], "speed": 1.0}}, {"type": "fire_attack", "node": "A", "delay": 0.2}]
	var evs: Array = [ev("e", {"type": "start"}, acts), ev("fa", {"type": "fire", "id": "C"}, [sa("C_burns")]), ev("fe", {"type": "fire", "id": "E"}, [sa("E_burns")]),
		ev("fb", {"type": "fire", "id": "A", "state": "burnt"}, [sa("A_burnt")])]
	var r := mk({"fire": fire, "objectives": [{"id": "bn", "type": "burn", "target": "decks", "count": 4, "text": "burn", "main": false}, never()], "events": evs})
	r.run(1.0)
	var s1: bool = node_state(r, "A") == "burning" and node_state(r, "B") == "idle" and r.of_type("fire_node").size() == 1
	r.run(10.0)
	var s2: bool = node_state(r, "B") == "burning" and node_state(r, "C") == "idle" and node_state(r, "D") == "idle"
	r.run(10.0)
	var s3: bool = node_state(r, "C") == "burning" and node_state(r, "D") == "burning" and r.said_count("C_burns") == 1
	r.run(60.0)
	var s4: bool = node_state(r, "E") == "idle" and r.said_count("E_burns") == 0 and r.obj("bn")["done"]
	r.run(50.0)
	var s5: bool = node_state(r, "A") == "burnt" and r.said_count("A_burnt") == 1
	ck(g, "fire nodes: downwind 10 s, crosswind 20 s, upwind firebreak (null), events, burn objective", s1 and s2 and s3 and s4 and s5, "%s" % [[s1, s2, s3, s4, s5]])
	# calm: calm delay; no wind class
	var acts2: Array = [{"type": "fire_attack", "node": "A"}]
	var r2 := mk({"fire": fire, "objectives": [never()], "events": [ev("e", {"type": "start"}, acts2)]})
	r2.run(25.0)
	var calm1: bool = node_state(r2, "B") == "idle"
	r2.run(8.0)
	var calm2: bool = node_state(r2, "B") == "burning"
	ck(g, "fire nodes: no wind uses the calm delay", calm1 and calm2, "%s" % [[calm1, calm2]])
	# guard: winch cut or locked
	var nodes3: Array = [{"id": "A", "pos": [0, 0], "radius": 12, "burn": 100}, {"id": "B", "pos": [30, 0], "radius": 12, "burn": 100, "sink": 20}]
	var l3: Array = [{"id": "chain", "a": "A", "b": "B", "delay": 12, "guard": "winch", "cut_after": 6}]
	var wb: Array = [{"id": "winch", "name": "Winch", "pos": [80, 0], "radius": 6, "owner": "enemy"}]
	var r3 := mk({"fire": {"nodes": nodes3, "links": l3}, "bases": wb, "objectives": [never()], "events": [ev("e", {"type": "start"}, [{"type": "fire_attack", "deck": "A"}]),
		ev("cut", {"type": "fire", "id": "chain", "state": "cut"}, [sa("cut_event")])]})
	r3.run(20.0)
	var cut_ok: bool = node_state(r3, "B") == "idle" and r3.of_type("link").size() == 1 and r3.of_type("link")[0]["state"] == "cut" and r3.said_count("cut_event") == 1
	var wb2: Array = [{"id": "winch", "name": "Winch", "pos": [80, 0], "radius": 6, "owner": "player"}]
	var r4 := mk({"fire": {"nodes": nodes3, "links": l3}, "bases": wb2, "objectives": [never()], "events": [ev("e", {"type": "start"}, [{"type": "fire_attack", "deck": "A"}])]})
	r4.run(20.0)
	var lock_ok: bool = node_state(r4, "B") == "burning" and r4.of_type("link")[0]["state"] == "locked"
	r4.run(25.0)
	var sink_ok: bool = node_state(r4, "B") == "sunk"
	ck(g, "fire link guard: cut when the winch is enemy owned, locked when player owned, sink after N s", cut_ok and lock_ok and sink_ok, "%s" % [[cut_ok, lock_ok, sink_ok]])
	# base-linked camps (implicit node), burn_capture, firebreak after a wind shift
	var camps: Array = [{"id": "c1", "name": "C1", "pos": [0, 0], "radius": 8, "owner": "enemy"}, {"id": "c2", "name": "C2", "pos": [40, 0], "radius": 8, "owner": "enemy"}]
	var fn: Dictionary = {"nodes": [{"id": "c1", "pos": [0, 0], "radius": 10, "base": "c1", "burn_capture": true, "burn": 70}, {"id": "c2", "pos": [40, 0], "radius": 10, "base": "c2", "burn_capture": true, "burn": 70}],
		"links": [{"a": "c1", "b": "c2", "down": 20, "side": 90, "up": null}]}
	var evs5: Array = [ev("e", {"type": "start"}, [{"type": "weather", "wind": {"dir": [-1, 0], "speed": 1}}, {"type": "fire_attack", "base": "c1", "delay": 0.2}]),
		ev("bc", {"type": "base_captured", "id": "c1"}, [sa("c1_taken")])]
	var r5 := mk({"fire": fn, "bases": camps, "objectives": [{"id": "cap", "type": "capture", "target": ["c1", "c2"], "text": "burn them"}], "events": evs5})
	r5.run(30.0)
	var up_ok: bool = r5.dr.bases[0]["owner"] == "player" and r5.dr.bases[1]["owner"] == "enemy" and r5.said_count("c1_taken") == 1 and node_state(r5, "c2") == "idle"
	# wind turns east: a second attack on c1 is not possible (already burning), so ignite c2 by a plain fire_attack on its base
	var evs6: Array = [ev("e", {"type": "start"}, [{"type": "weather", "wind": {"dir": [1, 0], "speed": 1}}, {"type": "fire_attack", "base": "c1", "delay": 0.2}])]
	var r6 := mk({"fire": fn, "bases": camps, "objectives": [{"id": "cap", "type": "capture", "target": ["c1", "c2"], "text": "burn them"}], "events": evs6})
	r6.run(30.0)
	var dn_ok: bool = r6.dr.bases[1]["owner"] == "player" and r6.dr.state == "victory"
	# implicit node from a base without a fire block
	var r7 := mk({"bases": camps, "objectives": [never()], "events": [ev("e", {"type": "start"}, [{"type": "fire_attack", "base": "c2"}])]})
	r7.run(1.0)
	var imp_ok: bool = r7.dr.bases[1]["owner"] == "player" and fire_cmds(r7, "node").size() == 1 and fire_cmds(r7, "node")[0]["time"] == 70.0
	ck(g, "fire camps: burn_capture, wind decides the jump (up = firebreak), implicit node from a base", up_ok and dn_ok and imp_ok, "%s" % [[up_ok, dn_ok, imp_ok]])
	# fire stop (rain)
	var r8 := mk({"fire": fire, "objectives": [never()], "events": [ev("e", {"type": "start"}, [{"type": "fire_attack", "node": "A"}]), ev("rain", {"type": "time", "t": 5}, [{"type": "fire_attack", "stop": true}])]})
	r8.run(60.0)
	var stop_ok: bool = node_state(r8, "A") == "burnt" and node_state(r8, "B") == "idle" and r8.of_type("fire_stop").size() == 1
	ck(g, "fire stop puts everything out and cancels pending spread", stop_ok)


func t_fire_field() -> void:
	var g := "new: fire field"
	var fire: Dictionary = {"cell": 10, "burn": 35, "fields": [{"id": "reed", "poly": [[-50, -20], [50, -20], [50, 20], [-50, 20]]}]}
	var acts: Array = [{"type": "weather", "wind": {"dir": [1, 0], "speed": 1.0}}, {"type": "fire_attack", "field": "reed", "at": [-45, 0], "credit": "player", "delay": 0.2}]
	var r := mk({"fire": fire, "objectives": [never()], "events": [ev("e", {"type": "start"}, acts)]})
	r.run(10.0)
	var n10: int = fire_cmds(r, "field").size()
	r.run(15.0)
	var n25: int = fire_cmds(r, "field").size()
	r.run(80.0)
	var all: Array = fire_cmds(r, "field")
	var n_end: int = all.size()
	var first: Vector2 = all[0]["pos"] if n_end > 0 else Vector2.ZERO
	var last: Vector2 = all[n_end - 1]["pos"] if n_end > 0 else Vector2.ZERO
	var c0: Dictionary = all[0] if n_end > 0 else {}
	var inside := true
	for c in all:
		var p: Vector2 = c["pos"]
		if absf(p.x) > 50.0 or absf(p.y) > 20.0:
			inside = false
	var a_ok: bool = n10 > 0 and n25 > n10 and n_end == 10 * 4 and first.x < -30.0 and last.x > 35.0 and inside
	var b_ok: bool = n_end > 0 and c0["credit"] == "player" and c0["kind"] == "field" and c0["id"] == "reed" and c0["time"] == 35.0 and c0["radius"] == 7.5 and c0.get("ash", false) == true
	ck(g, "reed field: cells spread downwind over time, inside the polygon, fire_attack per cell", a_ok and b_ok, "%s n10=%d n25=%d n=%d" % [[a_ok, b_ok], n10, n25, n_end])
	# crosswind is slower than downwind: ignite at the centre, wind to +x: more cells east than west after 8 s
	var acts2: Array = [{"type": "weather", "wind": {"dir": [1, 0], "speed": 1.0}}, {"type": "fire_attack", "field": "reed", "at": [0, 0], "delay": 0.2}]
	var r2 := mk({"fire": fire, "objectives": [never()], "events": [ev("e", {"type": "start"}, acts2)]})
	r2.run(12.0)
	var east := 0
	var west := 0
	for c in fire_cmds(r2, "field"):
		if (c["pos"] as Vector2).x > 0.0:
			east += 1
		else:
			west += 1
	var wind_ok: bool = east > west + 3
	# fire stop
	var r3 := mk({"fire": fire, "objectives": [never()], "events": [ev("e", {"type": "start"}, acts2), ev("s", {"type": "time", "t": 6}, [{"type": "fire_attack", "stop": "reed"}])]})
	r3.run(10.0)
	var n_stop: int = fire_cmds(r3, "field").size()
	r3.run(60.0)
	var stop_ok: bool = fire_cmds(r3, "field").size() == n_stop and n_stop > 0 and n_stop < 40
	# no wind: all directions the same speed (east and west within 2 cells)
	var acts4: Array = [{"type": "fire_attack", "field": "reed", "at": [0, 0]}]
	var r4 := mk({"fire": fire, "objectives": [never()], "events": [ev("e", {"type": "start"}, acts4)]})
	r4.run(12.0)
	var e4 := 0
	var w4 := 0
	for c in fire_cmds(r4, "field"):
		if (c["pos"] as Vector2).x > 0.0:
			e4 += 1
		else:
			w4 += 1
	ck(g, "reed field: wind order (east >> west), fire stop, no wind symmetric", wind_ok and stop_ok and absi(e4 - w4) <= 2, "east=%d west=%d stop=%s e4=%d w4=%d" % [east, west, stop_ok, e4, w4])


func t_stealth() -> void:
	var g := "new: stealth"
	var cfg: Dictionary = {"start": false, "stages": [30, 60, 100], "decay": 3, "decay_delay": 4, "kill": 1, "kill_seen": 4, "officer": 6, "officer_seen": 18, "musou": 30,
		"seen_radius": 14, "checkpoints": [{"id": "picket", "pos": [40, 42], "radius": 9, "time": 2.5,
			"enter_line": {"speaker": "x", "text": "Halt!"}, "pass_line": {"speaker": "x", "text": "Pass."}}]}
	var evs: Array = [ev("e", {"type": "time", "t": 1}, [{"type": "stealth", "on": true, "disguised": true}]),
		ev("al", {"type": "alert_above", "value": 40}, [sa("alert40")])]
	var r := mk({"stealth": cfg, "objectives": [never()], "events": evs})
	kills(r, 1)
	r.dr.notify("kill", {"n": 5, "team": 1})
	r.run(0.5)
	var off_ok: bool = float(r.dr.hud_state()["alert"]["value"]) == 0.0
	r.run(1.0)
	var st: Array = r.of_type("stealth")
	var on_ok: bool = st.size() == 1 and st[0]["on"] == true and st[0]["disguised"] == true and st[0]["stage"] == 0
	# 3 soldiers near the player: kills are "seen" (+4 each)
	for i in range(3):
		r.sim.add(1, 0, Vector2(2 + i, 60))
	r.dr.notify("kill", {"n": 8, "team": 1})
	r.run(0.2)
	var al: float = float(r.dr.hud_state()["alert"]["value"])
	var stage_ok: bool = absf(al - 32.0) < 0.01 and r.dr.hud_state()["alert"]["stage"] == 1 and r.of_type("stealth").size() == 2 and r.of_type("stealth")[1]["stage"] == 1
	var sim_note := false
	for c in r.sim.calls:
		if c["fn"] == "notify" and c["event"] == "stealth":
			sim_note = true
	r.dr.notify("kill", {"n": 3, "team": 1})
	r.run(0.6)
	var ev_ok: bool = r.said_count("alert40") == 1
	# decay after 4 s without a source
	r.run(3.0)
	var no_decay: bool = float(r.dr.hud_state()["alert"]["value"]) > 43.0
	r.run(6.0)
	var dec: float = float(r.dr.hud_state()["alert"]["value"])
	var decay_ok: bool = no_decay and dec < 36.0 and dec > 20.0
	ck(g, "stealth: off until the action, stage 0 -> 1, kills seen +4, alert_above event, decay", off_ok and on_ok and stage_ok and sim_note and ev_ok and decay_ok, "%s dec=%.1f" % [[off_ok, on_ok, stage_ok, sim_note, ev_ok, decay_ok], dec])
	# alert action: add and set, floor per burnt fire node
	var acts3: Array = [{"type": "stealth", "on": true, "disguised": true}, {"type": "alert", "add": 20, "delay": 0.5}, {"type": "alert", "set": 10, "delay": 1.5}]
	var r3 := mk({"stealth": cfg, "objectives": [never()], "events": [ev("e", {"type": "start"}, acts3)]})
	r3.run(1.0)
	var a1: float = float(r3.dr.hud_state()["alert"]["value"])
	r3.run(1.0)
	var a2: float = float(r3.dr.hud_state()["alert"]["value"])
	var act_ok: bool = absf(a1 - 20.0) < 0.01 and absf(a2 - 10.0) < 0.01
	var cfg2: Dictionary = cfg.duplicate()
	cfg2["floor_per_burn"] = 8
	var fire2: Dictionary = {"nodes": [{"id": "g1", "pos": [0, 0], "radius": 5}, {"id": "g2", "pos": [30, 0], "radius": 5}]}
	var r4 := mk({"stealth": cfg2, "fire": fire2, "objectives": [never()], "events": [ev("e", {"type": "start"}, [{"type": "stealth", "on": true, "disguised": true},
		{"type": "fire_attack", "node": "g1", "delay": 1}, {"type": "fire_attack", "node": "g2", "delay": 2}])]})
	r4.run(30.0)
	var floor_ok: bool = absf(float(r4.dr.hud_state()["alert"]["value"]) - 16.0) < 0.01
	ck(g, "stealth: alert add/set actions, alert floor from burnt nodes", act_ok and floor_ok, "%s a1=%.1f a2=%.1f floor=%.1f" % [[act_ok, floor_ok], a1, a2, float(r4.dr.hud_state()["alert"]["value"])])
	# checkpoints: hold guard to pass; attacking fails (+35)
	var cfg3: Dictionary = cfg.duplicate()
	cfg3["start"] = true
	var r5 := mk({"stealth": cfg3, "objectives": [never()]})
	r5.player.p = Vector2(40, 42)
	r5.player.guarding = true
	r5.run(1.0)
	var enter_ok: bool = r5.said_count("Halt!") == 1 and r5.said_count("Pass.") == 0
	r5.run(2.5)
	var pass_ok: bool = r5.said_count("Pass.") == 1 and float(r5.dr.hud_state()["alert"]["value"]) == 0.0
	var r6 := mk({"stealth": cfg3, "objectives": [never()]})
	r6.player.p = Vector2(40, 42)
	r6.player.guarding = true
	r6.run(1.0)
	r6.player.phase = "attack"
	r6.run(0.6)
	var fail_ok: bool = absf(float(r6.dr.hud_state()["alert"]["value"]) - 35.0) < 0.01 and r6.dr.hud_state()["alert"]["stage"] == 1
	var r7 := mk({"stealth": cfg3, "objectives": [never()]})
	r7.player.p = Vector2(40, 42)
	r7.run(6.0)
	var idle_ok: bool = r7.said_count("Pass.") == 0 and float(r7.dr.hud_state()["alert"]["value"]) == 0.0
	ck(g, "stealth checkpoints: hold guard passes, attack fails (+35), standing without guard waits", enter_ok and pass_ok and fail_ok and idle_ok, "%s" % [[enter_ok, pass_ok, fail_ok, idle_ok]])


func t_escort_route() -> void:
	var g := "new: escort route"
	var liu: Array = [{"id": "torch_1", "team": "player", "pos": [0, 0]}, {"id": "torch_2", "team": "player", "pos": [0, 0], "arrive": "event"}]
	var esc: Dictionary = {"id": "e", "type": "escort", "ally": "torch_1", "route": [[10, 0], [20, 0], [30, 0]], "dest": [30, 0, 4], "plant": 2,
		"wait_player": 35, "stop_enemy": 7, "retry": {"officer": "torch_2", "after": 10, "times": 1, "morale": -0.2}, "text": "torch"}
	var r := mk({"officers": liu, "objectives": [esc], "lose": [{"type": "player_dead"}]})
	r.player.p = Vector2(0, 0)
	var t1: MockFighter = r.add_officer("torch_1", 0, Vector2(0, 0))
	r.run(0.6)
	var ao: Array = r.of_type("ally_order")
	var a_ok: bool = ao.size() >= 1 and ao[ao.size() - 1]["order"] == "goto" and ao[ao.size() - 1]["pos"] == Vector2(10, 0)
	t1.p = Vector2(10, 0)
	r.run(0.6)
	ao = r.of_type("ally_order")
	var b_ok: bool = ao[ao.size() - 1]["order"] == "goto" and ao[ao.size() - 1]["pos"] == Vector2(20, 0)
	# an enemy soldier near the ally: hold
	var ei: int = r.sim.add(1, 0, Vector2(13, 0))
	t1.p = Vector2(15, 0)
	r.run(0.6)
	ao = r.of_type("ally_order")
	var c_ok: bool = ao[ao.size() - 1]["order"] == "hold"
	r.sim.kill_index(ei)
	r.run(0.6)
	ao = r.of_type("ally_order")
	var d_ok: bool = ao[ao.size() - 1]["order"] == "goto" and ao[ao.size() - 1]["pos"] == Vector2(20, 0)
	# the player far away: hold
	r.player.p = Vector2(100, 0)
	r.run(0.6)
	ao = r.of_type("ally_order")
	var e_ok: bool = ao[ao.size() - 1]["order"] == "hold"
	r.player.p = Vector2(15, 0)
	t1.p = Vector2(20, 0)
	r.run(0.6)
	t1.p = Vector2(30, 0)
	r.run(1.0)
	var f_ok: bool = not r.obj("e")["done"]
	r.run(1.5)
	var g_ok: bool = r.obj("e")["done"] and r.dr.state == "victory"
	var t_ok := true      # every escort order lasts until replaced (time 0), or OfficerAI drops it after 20 s
	var n_ord := 0
	for oc in r.of_type("ally_order"):
		n_ord += 1
		if float(oc.get("time", -1.0)) != 0.0:
			t_ok = false
	t_ok = t_ok and n_ord > 0
	ck(g, "escort route: goto waypoints, hold for enemies and a far player, plant time", a_ok and b_ok and c_ok and d_ok and e_ok and f_ok and g_ok and t_ok, "%s" % [[a_ok, b_ok, c_ok, d_ok, e_ok, f_ok, g_ok, t_ok]])
	# retry: the ally dies, the second team spawns after 10 s; the second death loses
	var r2 := mk({"officers": liu, "objectives": [esc]})
	r2.player.p = Vector2(0, 0)
	r2.add_officer("torch_1", 0, Vector2(0, 0))
	r2.run(0.6)
	r2.kill_officer("torch_1", true)
	r2.run(1.0)
	var h_ok: bool = r2.dr.state == "playing" and r2.of_type("spawn_officer").size() == 0
	var m_own := 0
	var m_foe := 0
	for ml in r2.sim.morale_log:
		if absf(float(ml["delta"]) + 0.2) < 0.0001:
			if int(ml["team"]) == 0:
				m_own += 1
			else:
				m_foe += 1
	h_ok = h_ok and m_own == 1 and m_foe == 0      # retry.morale lowers the morale of the player side, not of the enemy
	r2.run(10.0)
	var sp: Array = r2.of_type("spawn_officer")
	var i_ok: bool = sp.size() == 1 and sp[0]["id"] == "torch_2" and r2.dr.state == "playing"
	r2.add_officer("torch_2", 0, Vector2(0, 0))
	r2.run(1.0)
	var j_ok: bool = r2.of_type("ally_order").size() >= 2
	r2.kill_officer("torch_2", true)
	r2.run(1.0)
	var k_ok: bool = r2.dr.state == "defeat" and r2.dr.reason == "ally_dead"
	ck(g, "escort retry: reserve team after 10 s, defeat after the retries are used", h_ok and i_ok and j_ok and k_ok, "%s" % [[h_ok, i_ok, j_ok, k_ok]])


func t_zones() -> void:
	var g := "new: zones"
	var zones: Array = [{"id": "slope", "poly": [[-86, -34], [86, -34], [86, 10], [-86, 10]], "downhill": [0, 1], "mods": {"def": 0.85}},
		{"id": "lower", "circle": [0, 2, 16]}]
	var map: Dictionary = {"size": [240, 200], "seed": 3, "zones": zones, "areas": [{"id": "hill", "pos": [-40, 30], "radius": 8}]}
	var evs: Array = [ev("e1", {"type": "enter", "area": "lower"}, [sa("early_charge")], false), ev("e2", {"type": "enter", "area": "slope"}, [sa("on_slope")])]
	var r := mk({"map": map, "objectives": [{"id": "rz", "type": "reach", "target": "lower", "main": false, "text": "z"}, never()], "events": evs})
	r.player.p = Vector2(0, 60)
	r.run(1.0)
	var a_ok: bool = r.said_count("on_slope") == 0 and r.dr.zone_at(Vector2(0, 60)) == "" and r.dr.zone_at(Vector2(-80, -30)) == "slope" and r.dr.zone_at(Vector2(0, 5)) == "slope"
	r.player.p = Vector2(-80, -30)
	r.run(0.6)
	var b_ok: bool = r.said_count("on_slope") == 1 and r.said_count("early_charge") == 0 and not r.obj("rz")["done"]
	r.player.p = Vector2(0, 3)
	r.run(0.6)
	var c_ok: bool = r.said_count("early_charge") == 1 and r.obj("rz")["done"]
	r.player.p = Vector2(0, 60)
	r.run(0.6)
	r.player.p = Vector2(0, 3)
	r.run(0.6)
	var d_ok: bool = r.said_count("early_charge") == 2
	ck(g, "zones: polygon and circle areas, enter events (repeat), zone_at, reach on a zone", a_ok and b_ok and c_ok and d_ok, "%s" % [[a_ok, b_ok, c_ok, d_ok]])


func t_hud_keys() -> void:
	var g := "new: hud_state"
	var r := mk({"objectives": [never()]})
	r.run(0.5)
	var h: Dictionary = r.dr.hud_state()
	var ok: bool = true
	for k in ["objectives", "bases", "morale_ally", "morale_enemy", "time_left", "chase", "timers", "carry", "reserve", "buffs", "alert", "wind", "fire_nodes", "duel"]:
		if not h.has(k):
			ok = false
	ck(g, "hud_state has every documented key", ok and h["carry"] == null and h["reserve"] == null and h["alert"] == null and h["duel"] == null and h["buffs"].size() == 0)


# ---------------------------------------------------------------- run

func run() -> int:
	t_defeat()
	t_capture()
	t_reach()
	t_survive()
	t_protect()
	t_kos()
	t_escort()
	t_defend()
	t_after_add()
	t_events_when()
	t_events_do()
	t_lose()
	t_morale()
	t_reinforce()
	t_hud_result()
	t_pacing()
	t_timing()
	t_delay()
	t_weather()
	t_events_new()
	t_lose_new()
	t_timers_speaker()
	t_objective_extras()
	t_wave_extras()
	t_officer_cmds()
	t_goal_fallback()
	t_free_tokens_lose()
	t_buff()
	t_duel()
	t_retreat()
	t_carry()
	t_reserve()
	t_build()
	t_fire()
	t_fire_field()
	t_stealth()
	t_escort_route()
	t_zones()
	t_hud_keys()
	for g in ["objective", "event when", "event do", "lose", "morale", "reinforce", "pacing", "misc", "timing", "new: delay", "new: weather", "new: events", "new: lose",
			"new: timer, speaker", "new: objective keys", "new: spawn_wave keys", "new: officer, grant, wall", "new: officer goal, fallback", "new: free mode, tokens, base_lost", "new: buff", "new: duel", "new: retreat", "new: carry",
			"new: ally reserve", "new: build site", "new: fire", "new: fire field", "new: stealth", "new: escort route", "new: zones", "new: hud_state"]:
		table(g)
	print("")
	print("checks: %d  failed: %d" % [rows.size(), fails])
	return fails


func _init() -> void:
	pass

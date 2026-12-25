extends SceneTree
## Real Director (scripts/battle/director.gd) driven by a scripted player through a whole campaign, with mock soldiers.
## Author camp-1. Run (only through tools/godot.sh): tools/godot.sh next/game --headless --quit-after 100000 --script $PWD/tools/check/tests/camp_run_all.gd -- yellow_turban,hulao_gate [v] [only run index]
## 9 runs per campaign: variant 0 normal order, 1 random order and loitering, 2 cheese (every enemy officer dies at t=20), 3 first captures every enemy captain base, 4 stands still for 100 s (the wine goes cold). Different heroes (skip_if_player rule).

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
	var hero := ""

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


var camp: Dictionary = {}
var dr = null
var battle = null
var sim = null
var nav = null
var player = null
var gates: Dictionary = {}
var t := 0.0
var hero := "zhao_yun"
var variant := 0
var rng := RandomNumberGenerator.new()
var cmd_counts: Dictionary = {}
var says: Array = []
var fired_seen: Dictionary = {}
var done_seen: Dictionary = {}
var kill_acc := 0.0
var fight_el := 0.0
var task_id := ""
var wait_until := 0.0
var spawned_log: Array = []
var otype: Dictionary = {}
var detours: Array = []
var quiet := false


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


func v2(a: Variant) -> Vector2:
	if a is Array and (a as Array).size() >= 2:
		return Vector2(float(a[0]), float(a[1]))
	return Vector2.ZERO


func pr(a = "", b = "", c = "", d = "", e = "", f = "") -> void:
	if not quiet:
		print(a, b, c, d, e, f)


func stamp() -> String:
	return "%7.1f" % t


func add_officer_from(od: Dictionary, pos_override: Variant = null) -> Variant:
	var f := MockFighter.new()
	var tm: Variant = od.get("team", "enemy")
	f.team = 0 if (str(tm) == "player" or str(tm) == "ally" or str(tm) == "0") else 1
	f.officer_id = str(od.get("id", ""))
	f.boss = bool(od.get("boss", false))
	f.hero = str(od.get("hero", "")) if od.get("hero", null) != null else ""
	f.p = v2(pos_override if pos_override != null else od.get("pos", [0, 0]))
	battle.fighters.append(f)
	return f


func find_officer(id: String) -> Variant:
	for f in battle.fighters:
		if str(f.officer_id) == id:
			return f
	return null


func handle(c: Dictionary) -> void:
	var ty: String = str(c.get("type", ""))
	cmd_counts[ty] = int(cmd_counts.get(ty, 0)) + 1
	if ty == "say":
		says.append(str(c.get("text", "")))
	elif ty == "spawn_officer":
		var id: String = str(c.get("id", ""))
		var tm: int = int(c.get("team", 1))
		if tm == 0 and str(c.get("hero", "")) == hero:
			pr(stamp(), "  spawn skipped (player is ", hero, "): ", id)
			return
		var old: Variant = find_officer(id)
		if old != null and old.alive():
			return
		var f := MockFighter.new()
		f.team = tm
		f.officer_id = id
		f.boss = bool(c.get("boss", false))
		f.hero = str(c.get("hero", ""))
		f.p = c.get("pos", Vector2.ZERO)
		battle.fighters.append(f)
		spawned_log.append(id)
		pr(stamp(), "  officer in: ", id, " at ", f.p)
	elif ty == "retreat":
		var ids: Array = c.get("ids", [])
		var gone: Array = []
		for f in battle.fighters:
			if f.player:
				continue
			if int(f.team) == int(c.get("team", 1)) and (ids.size() == 0 or ids.has(f.officer_id)) and str(f.officer_id) != "":
				gone.append(f)
		for f in gone:
			battle.fighters.erase(f)
			pr(stamp(), "  officer leaves the map: ", f.officer_id)
	elif ty == "open_gate":
		gates[str(c.get("id", ""))] = true
		pr(stamp(), "  gate open: ", c.get("id", ""))
	elif ty == "weather" or ty == "music" or ty == "camera" or ty == "fire_attack" or ty == "timer":
		pr(stamp(), "  ", ty, ": ", c)


func report_changes() -> void:
	for o in dr.objectives:
		var id: String = str(o["id"])
		if bool(o["done"]) and not done_seen.has(id):
			done_seen[id] = true
			pr(stamp(), "  OBJECTIVE DONE ", id, "  (", o["text"], ")")
		elif bool(o["active"]) and not done_seen.has("a:" + id):
			done_seen["a:" + id] = true
			pr(stamp(), "  objective active ", id)
	for e in dr._ev:
		var id2: String = str(e["id"])
		if bool(e["fired"]) and not fired_seen.has(id2):
			fired_seen[id2] = t
			pr(stamp(), "  event ", id2)


func enemy_near(p: Vector2, r: float) -> int:
	return int(sim.count_in_circle(1, p, r))


func bot(dt: float) -> void:
	# kills near the player
	var pp: Vector2 = player.p
	var n5: int = enemy_near(pp, 5.0)
	var nd := 1.0e9
	var near := -1
	for i in range(sim.px.size()):
		if sim.live[i] and sim.team_a[i] == 1:
			var d: float = (sim.px[i] as Vector2).distance_to(pp)
			if d < nd:
				nd = d
				near = i
	var rate: float = 1.4 if n5 >= 6 else 0.5
	if nd <= 8.0:
		kill_acc += rate * dt
		while kill_acc >= 1.0:
			kill_acc -= 1.0
			var tg: int = sim.nearest_enemy(pp, 8.0)
			if tg < 0:
				break
			sim.kill_index(tg)
			battle.kos += 1
			dr.notify("kill", {"n": 1})
	# allied officers wear down while an enemy boss lives
	var boss_alive := false
	for f in battle.fighters:
		if f.team == 1 and f.boss and f.alive():
			boss_alive = true
	if boss_alive:
		for f in battle.fighters:
			if f.team == 0 and not f.player and f.alive() and f.hp > 0.1 * f.hp_max:
				f.hp = maxf(0.1 * f.hp_max, f.hp - 1.2 * dt)
	# cheese variant: all enemy officers die at t = 20
	if variant == 2 and t > 20.0 and t < 20.2:
		for f in battle.fighters.duplicate():
			if f.team == 1 and str(f.officer_id) != "" and f.alive():
				f.dead = true
				dr.notify("officer_dead", {"id": f.officer_id, "team": 1})
	# variant 3: first capture every enemy captain base, one after the other
	if variant == 3 and detours.size() > 0 and int(t * 10.0) % 600 == 0:
		var bdbg: Dictionary = {}
		for b in dr.bases:
			if str(b["id"]) == str(detours[0]):
				bdbg = b
		pr(stamp() + "  DEBUG detour " + str(detours[0]) + " player=" + str(player.p) + " owner=" + str(bdbg.get("owner")) + " progress=" + str(bdbg.get("progress")) + " captain_alive=" + str(bdbg.get("captain_alive")) + " contested=" + str(bdbg.get("contested")) + " es=" + str(sim.count_in_circle(1, player.p, 9.0)) + " ps=" + str(sim.count_in_circle(0, player.p, 9.0)))
	if variant == 3 and detours.size() > 0:
		var bid: String = str(detours[0])
		var bpos: Vector2 = Vector2.ZERO
		var owned := false
		for b in dr.bases:
			if str(b["id"]) == bid:
				bpos = b["pos"]
				owned = str(b["owner"]) == "player"
		if owned:
			detours.pop_front()
			return
		var dd: float = player.p.distance_to(bpos)
		if dd > 1.5:
			var st: float = minf(6.8 * dt, dd - 1.5)
			player.p += (bpos - player.p).normalized() * st
		return
	# choose a task
	if t < wait_until:
		return
	var act: Array = []
	for o in dr.objectives:
		if bool(o["active"]) and not bool(o["done"]) and not bool(o["failed"]) and bool(o["main"]) and o["pos"] != null:
			act.append(o)
	if act.size() == 0:
		return
	var pick: Dictionary = act[0]
	if variant == 1:
		var found := false
		for o2 in act:
			if str(o2["id"]) == task_id:
				pick = o2
				found = true
		if not found:
			pick = act[rng.randi() % act.size()]
			task_id = str(pick["id"])
		if rng.randf() < 0.004:
			wait_until = t + rng.randf_range(3.0, 20.0)
	var tgt: Vector2 = pick["pos"]
	var ty: String = str(otype.get(str(pick["id"]), ""))
	var dist: float = player.p.distance_to(tgt)
	var stop_d: float = 1.5
	if ty == "defeat":
		stop_d = 2.5
	if dist > stop_d:
		var step: float = minf(6.8 * dt, dist - stop_d)
		player.p += (tgt - player.p).normalized() * step
		player.fwd = (tgt - player.p).normalized()
		fight_el = 0.0
		return
	if ty == "defeat":
		var ids: Array = []
		var tg: Variant = null
		for f in battle.fighters:
			if f.team == 1 and str(f.officer_id) != "" and f.alive() and f.p.distance_to(player.p) < 6.0:
				tg = f
				break
		if tg != null:
			fight_el += dt
			var dur: float = 60.0 if tg.boss else 26.0
			tg.hp = maxf(0.0, tg.hp_max * (1.0 - fight_el / dur))
			if tg.hp <= 0.0:
				tg.dead = true
				dr.notify("officer_dead", {"id": tg.officer_id, "team": tg.team, "boss": tg.boss})
				fight_el = 0.0


func finish() -> Dictionary:
	var not_fired: Array = []
	for e in dr._ev:
		if not bool(e["fired"]):
			not_fired.append(str(e["id"]))
	var not_done: Array = []
	for o in dr.objectives:
		if not bool(o["done"]):
			not_done.append(str(o["id"]) + ("(failed)" if bool(o["failed"]) else ""))
	print("RUN ", str(camp.get("id", "")), " seed=", rng.seed, " hero=", hero, " variant=", variant, " -> ", dr.state, " (", dr.reason, ") t=", snappedf(t, 0.1), " kos=", dr.kos, " says=", says.size(), " not_fired=", not_fired, " not_done=", not_done, " warnings=", dr.warnings)
	if not quiet:
		print("commands: ", cmd_counts)
	return {"state": dr.state, "t": t, "not_fired": not_fired}


func reset_state() -> void:
	gates = {}
	t = 0.0
	cmd_counts = {}
	says = []
	fired_seen = {}
	done_seen = {}
	kill_acc = 0.0
	fight_el = 0.0
	task_id = ""
	wait_until = 0.0
	spawned_log = []
	otype = {}
	detours = []


func run_one(cid: String, seed_v: int, hero_id: String, variant_v: int, verbose: bool) -> Dictionary:
	reset_state()
	rng.seed = seed_v
	hero = hero_id
	variant = variant_v
	quiet = not verbose
	if variant == 4:
		wait_until = 100.0
	camp = JSON.parse_string(FileAccess.get_file_as_string("res://data/campaigns/%s.json" % cid))
	sim = MockSim.new()
	nav = MockNav.new()
	battle = MockBattle.new()
	player = MockFighter.new()
	player.player = true
	player.p = v2((camp["start"] as Dictionary)["pos"])
	battle.player = player
	battle.fighters.append(player)
	battle.sim = sim
	battle.nav = nav
	battle.difficulty = "normal"
	dr = load("res://scripts/battle/director.gd").new()
	sim.probe = dr
	# officers that are on the map from the start
	for od in camp["officers"]:
		if str(od.get("arrive", "start")) == "start":
			var tm: String = str(od.get("team", "enemy"))
			if (tm == "player" or tm == "ally") and od.get("hero", null) != null and str(od["hero"]) == hero:
				continue
			add_officer_from(od)
	if variant == 3:
		# captain bases that no objective targets (a base that an objective waits for is inactive until the objective opens)
		var targeted: Dictionary = {}
		for od3 in camp["objectives"]:
			var tg3: Variant = od3.get("target", "")
			if tg3 is String:
				targeted[tg3] = true
			elif tg3 is Array:
				for x3 in tg3:
					targeted[str(x3)] = true
		for b3 in camp["bases"]:
			if str(b3.get("owner", "enemy")) == "enemy" and bool(b3.get("captain", false)) and not targeted.has(str(b3["id"])):
				detours.append(str(b3["id"]))
	for od2 in camp["objectives"]:
		otype[str(od2["id"])] = str(od2["type"])
	# soldiers: the garrisons of the campaign (squads), else a small garrison at every base
	var gars: Array = (camp["soldiers"] as Dictionary).get("garrisons", [])
	var base_pos: Dictionary = {}
	for b in camp["bases"]:
		base_pos[str(b["id"])] = v2(b["pos"])
	for g in gars:
		var gp: Vector2 = Vector2.ZERO
		if g.has("base"):
			gp = base_pos[str(g["base"])]
		else:
			gp = v2(g["pos"])
		var gt: int = int(g.get("team", 1))
		var cnt: int = int(g.get("count", 10))
		var sp: float = float(g.get("spread", 6.0))
		var cap_share: float = float((g.get("mix", {}) as Dictionary).get("captain", 0.0))
		for k in range(cnt):
			var a2: float = float(k) * 2.399963
			var rr: float = sp * sqrt((float(k) + 0.5) / float(cnt))
			var kind: int = 3 if (gt == 1 and cap_share > 0.0 and k < maxi(1, int(round(cap_share * float(cnt))))) else 0
			sim.add(gt, kind, gp + Vector2(cos(a2), sin(a2)) * rr, 0)
	if gars.size() == 0:
		for b in camp["bases"]:
			var own: String = str(b.get("owner", "enemy"))
			var team: int = 0 if (own == "player" or own == "ally") else 1
			var bp: Vector2 = v2(b["pos"])
			var n: int = 10 if team == 1 else 6
			for k in range(n):
				var a: float = float(k) * 2.399963
				sim.add(team, 0, bp + Vector2(cos(a), sin(a)) * (2.0 + float(k) * 0.6), 0)
			if team == 1 and bool(b.get("captain", false)):
				sim.add(1, 3, bp + Vector2(1.5, 1.0), 0)
	dr.setup(jsonify(camp) as Dictionary, battle)
	var dt := 0.1
	var guard := 0
	while dr.state == "playing" and t < 2400.0 and guard < 40000:
		guard += 1
		t += dt
		battle.time = t
		bot(dt)
		sim.step(dt, player.p)
		dr.tick(dt)
		for c in dr.drain():
			handle(c)
		report_changes()
	return finish()


func _init() -> void:
	var args: PackedStringArray = OS.get_cmdline_user_args()
	var cids: PackedStringArray = (args[0] if args.size() > 0 else "yellow_turban").split(",")
	var heroes: Array = ["zhao_yun", "cao_cao", "guan_yu", "zhang_fei", "lu_xun"]
	var only: int = int(args[2]) if args.size() > 2 else -1
	for cid in cids:
		for k in range(9):
			if only >= 0 and only != k:
				continue
			var hero_id: String = heroes[k % heroes.size()]
			var var_v: int = 0 if k < 2 else (1 if k < 4 else (2 if k == 4 else (3 if k < 8 else 4)))
			run_one(cid, 100 + k, hero_id, var_v, args.size() > 1 and args[1] == "v" and (only >= 0 or k == 0))
	quit()

extends RefCounted
## gdsim test (campaign author camp-3): whole-campaign flow of `red_cliffs` and `tong_gate` through the REAL Director with a mock crowd
## and a scripted player (copy of the camp-2/camp-4 harness: it walks to the active objective, kills what is near, hits officers; allied
## officers follow or hold on ally_order). It does not test combat: it tests that every event fires, every objective can be done in order,
## the fire network lights five decks even if the player takes no winch (rescue events), the build sites and the duel finish,
## victory and defeat are both reachable, and nothing soft-locks.
## Run: python3 tools/check/gdsim.py tools/check/tests/camp3_flow.gd   (or in the engine: tools/check/tests/camp3_flow_run.gd, see there)

# ---------------------------------------------------------------- mocks (same contract as tools/check/tests/ai_director.gd)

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
	var fled := false
	var flee_to := Vector2.ZERO
	var phase := "idle"
	var speed := 0.0
	var guarding := false
	var mode := ""           # allies: "follow" | "goto" | "hold" | ""
	var goto_p := Vector2.ZERO
	var hold_p := Vector2.ZERO

	func pos2() -> Vector2:
		return p

	func forward2() -> Vector2:
		return fwd

	func alive() -> bool:
		return (not dead) and hp > 0.0


class MockNav extends RefCounted:
	func is_free(_p: Vector2, _r: float) -> bool:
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
	var waves: Array = []
	var orders: Array = []
	var squad_a: Array = []

	func add(team: int, kind: int, p: Vector2, mode: int = 0, goal: Vector2 = Vector2.ZERO, squad: String = "") -> int:
		var i: int = 0
		if free_slots.size() > 0:
			i = free_slots.pop_back()
			px[i] = p
			team_a[i] = team
			kind_a[i] = kind
			mode_a[i] = mode
			goal_a[i] = goal
			squad_a[i] = squad
			live[i] = true
		else:
			i = px.size()
			px.append(p)
			team_a.append(team)
			kind_a.append(kind)
			mode_a.append(mode)
			goal_a.append(goal)
			squad_a.append(squad)
			live.append(true)
		n_live += 1
		return i

	func kill_index(i: int) -> void:
		if live[i]:
			live[i] = false
			free_slots.append(i)
			n_live -= 1

	func count(team: int, kind: int = -1) -> int:
		var cnt := 0
		for i in range(px.size()):
			if live[i] and team_a[i] == team and (kind < 0 or kind_a[i] == kind):
				cnt += 1
		return cnt

	func count_in_circle(team: int, c: Vector2, r: float, kind: int = -1) -> int:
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

	func set_bases(_arr: Array) -> void:
		pass

	func order_team(team: int, order: String, params: Dictionary = {}) -> void:
		orders.append({"team": team, "order": order, "params": params})

	func order_squad(squad: String, order: String, params: Dictionary = {}) -> void:
		orders.append({"squad": squad, "order": order, "params": params})
		var goal: Vector2 = params.get("pos", Vector2.ZERO)
		for i in range(px.size()):
			if live[i] and squad_a[i] == squad:
				if order == "advance":
					mode_a[i] = 2
					goal_a[i] = goal
				elif order == "hunt":
					mode_a[i] = 1
				elif order == "hold":
					mode_a[i] = 0

	func notify(event: String, info: Dictionary) -> void:
		if event == "morale":
			var t: int = int(info["team"])
			morale[t] = clampf(morale[t] + float(info["delta"]), 0.0, 1.0)

	func spawn_wave(team: int, pos: Vector2, count_: int, opts: Dictionary = {}) -> int:
		waves.append({"team": team, "pos": pos, "count": count_, "opts": opts})
		var mode := 0
		var goal := Vector2.ZERO
		var order: String = str(opts.get("order", "hunt"))
		if order == "hunt":
			mode = 1
		elif order == "advance":
			mode = 2
			goal = opts.get("pos", pos)
		var spread: float = float(opts.get("spread", 4.0))
		var sq: String = str(opts.get("squad", ""))
		for k in range(count_):
			var a: float = float(k) * 2.399963
			add(team, 0, pos + Vector2(cos(a), sin(a)) * (1.0 + spread * sqrt(float(k) / maxf(1.0, float(count_)))), mode, goal, sq)
		return count_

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
				px[i] = (px[i] as Vector2) + d / dl * minf(3.0 * dt, dl - stop)
			elif m == 2:
				mode_a[i] = 1

	func nearest(team: int, p: Vector2, maxd: float) -> int:
		var best := -1
		var bd: float = maxd * maxd
		for i in range(px.size()):
			if live[i] and team_a[i] == team:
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


# ---------------------------------------------------------------- one run of a campaign

class CampFlow extends RefCounted:
	var camp: Dictionary = {}
	var battle := MockBattle.new()
	var sim := MockSim.new()
	var nav := MockNav.new()
	var player := MockFighter.new()
	var dr = load("res://scripts/battle/director.gd").new()
	var obj_type: Dictionary = {}
	var obj_data: Dictionary = {}
	var cmds_all: Array = []
	var log_lines: Array = []
	var seen_ev: Dictionary = {}
	var seen_obj: Dictionary = {}
	var seen_base: Dictionary = {}
	var gates_open: Dictionary = {}
	var say_n := 0
	var kos_total := 0
	var acc := 0.0
	var bot_on := true
	var speed := 6.6
	var hold_spot := Vector2.ZERO
	var tick_n := 0
	var force_pos := Vector2.ZERO
	var forced := false
	var slow_walk := false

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
		return Vector2(float(a[0]), float(a[1]))

	func start(c: Dictionary, difficulty: String = "normal") -> void:
		camp = jsonify(c) as Dictionary
		var st: Dictionary = camp["start"]
		player.player = true
		player.p = v2(st["pos"])
		hold_spot = player.p
		battle.player = player
		battle.fighters.append(player)
		battle.sim = sim
		battle.nav = nav
		battle.difficulty = difficulty
		for o in camp["objectives"]:
			obj_type[o["id"]] = str(o["type"])
			obj_data[o["id"]] = o
		for e in camp["events"]:
			for a in e["do"]:
				if str(a.get("type", "")) == "objective_add":
					var ob: Variant = a.get("objective", a.get("objectives", null))
					if ob is Dictionary:
						obj_type[ob["id"]] = str(ob["type"])
		place_soldiers()
		dr.setup(camp, battle)
		for od in camp["officers"]:
			if str(od.get("arrive", "start")) != "event":
				make_officer(od)

	func place_soldiers() -> void:
		var sol: Dictionary = camp["soldiers"]
		var n_en: int = int(sol["enemy"])
		var n_al: int = int(sol["ally"])
		var base_pos: Dictionary = {}
		var ebases: Array = []
		for b in camp["bases"]:
			base_pos[str(b["id"])] = b
			var own: String = str(b["owner"]).to_lower()
			if own == "enemy" or own == "1":
				ebases.append(b)
		# garrisons (CrowdSim places them at setup; they are part of the totals)
		var used := [0, 0]
		for g in sol.get("garrisons", []):
			var c: Vector2 = Vector2.ZERO
			if g.has("base"):
				c = v2(base_pos[str(g["base"])]["pos"])
			else:
				c = v2(g["pos"])
			var tm: int = int(g["team"])
			var cnt: int = int(g["count"])
			var sp: float = float(g.get("spread", 6.0))
			for k in range(cnt):
				var a: float = float(k) * 2.399963
				sim.add(tm, 0, c + Vector2(cos(a), sin(a)) * (1.0 + sp * sqrt(float(k) / float(maxi(1, cnt)))), 0, Vector2.ZERO, str(g["squad"]))
			used[tm] = int(used[tm]) + cnt
		var rest: int = maxi(0, n_en - int(used[1]))
		var per: int = int(rest / maxi(1, ebases.size()))
		for b in ebases:
			var c2: Vector2 = v2(b["pos"])
			var r: float = float(b["radius"])
			if bool(b.get("captain", false)):
				sim.add(1, 3, c2 + Vector2(1.5, 1.0), 0)
			for k in range(per):
				var a2: float = float(k) * 2.399963
				sim.add(1, 0, c2 + Vector2(cos(a2), sin(a2)) * (2.0 + r * 1.6 * sqrt(float(k) / float(maxi(1, per)))), 0)
		var rest_al: int = maxi(0, n_al - int(used[0]))
		for k in range(rest_al):
			var a3: float = float(k) * 2.399963
			sim.add(0, 0, player.p + Vector2(cos(a3), sin(a3)) * (3.0 + 6.0 * sqrt(float(k) / float(maxi(1, rest_al)))), 1)

	func make_officer(od: Dictionary) -> MockFighter:
		var oid: String = str(od["id"])
		for f in battle.fighters:
			if (f as MockFighter).officer_id == oid and not (f as MockFighter).dead:
				return f
		var nf := MockFighter.new()
		var tm: Variant = od.get("team", "enemy")
		nf.team = 0 if (str(tm) == "ally" or str(tm) == "player" or str(tm) == "0") else 1
		nf.officer_id = oid
		nf.boss = bool(od.get("boss", false))
		nf.p = v2(od.get("pos", [0, 0]))
		battle.fighters.append(nf)
		return nf

	func officer(id: String) -> MockFighter:
		for f in battle.fighters:
			if (f as MockFighter).officer_id == id:
				return f
		return null

	func apply(cmds: Array) -> void:
		for c in cmds:
			cmds_all.append(c)
			var t: String = str(c["type"])
			if t == "spawn_officer":
				var od: Dictionary = {"id": c["id"], "team": c["team"], "boss": c["boss"], "pos": [c["pos"].x, c["pos"].y]}
				make_officer(od)
				note("%6.1f  officer arrives: %s" % [battle.time, c["id"]])
			elif t == "open_gate":
				gates_open[str(c["id"])] = true
				note("%6.1f  gate opens: %s" % [battle.time, c["id"]])
			elif t == "retreat":
				for id in c["ids"]:
					var f: MockFighter = officer(str(id))
					if f != null:
						f.fled = true
						f.flee_to = f.p + Vector2(40.0, 0.0)
				note("%6.1f  retreat: %s" % [battle.time, str(c["ids"])])
			elif t == "ally_order":
				var af: MockFighter = officer(str(c["id"]))
				if af != null:
					af.mode = str(c["order"])
					if c.has("pos"):
						af.goto_p = c["pos"]
						af.hold_p = c["pos"]
					else:
						af.hold_p = af.p
				note("%6.1f  ally_order %s %s" % [battle.time, c["id"], c["order"]])
			elif t == "stealth":
				note("%6.1f  stealth on=%s disguised=%s alert=%d stage=%d" % [battle.time, str(c["on"]), str(c["disguised"]), int(c["alert"]), int(c["stage"])])
			elif t == "say":
				say_n += 1
			elif t == "fire_attack":
				note("%6.1f  fire at %s r %s" % [battle.time, str(c["pos"]), str(c["radius"])])
			elif t == "camera":
				note("%6.1f  camera %s" % [battle.time, str(c.get("focus", c.get("pos", "")))])
			elif t == "music":
				note("%6.1f  music %s" % [battle.time, str(c["track"])])

	func note(s: String) -> void:
		log_lines.append(s)

	func track_changes() -> void:
		for e in dr._ev:
			var id: String = str(e["id"])
			if bool(e["fired"]) and not seen_ev.has(id):
				seen_ev[id] = battle.time
				note("%6.1f  EVENT %s" % [battle.time, id])
		for o in dr.objectives:
			var oid: String = str(o["id"])
			if bool(o["done"]) and not seen_obj.has(oid):
				seen_obj[oid] = battle.time
				note("%6.1f  OBJECTIVE DONE %s  (%s)" % [battle.time, oid, str(o["text"])])
		for b in dr.bases:
			var key: String = str(b["id"]) + ":" + str(b["owner"])
			if not seen_base.has(key):
				seen_base[key] = battle.time
				note("%6.1f  base %s -> %s" % [battle.time, str(b["id"]), str(b["owner"])])

	func kill_enemy(i: int) -> void:
		sim.kill_index(i)
		kos_total += 1
		battle.kos += 1
		dr.notify("kill", {"n": 1})

	func tick_once(dt: float) -> void:
		battle.time += dt
		tick_n += 1
		sim.step(dt, player.p)
		if bot_on:
			bot_step(dt)
		for f in battle.fighters:
			var mf: MockFighter = f
			if mf.fled and not mf.dead:
				var d: Vector2 = mf.flee_to - mf.p
				if d.length() > 0.5:
					mf.p += d.normalized() * 8.0 * dt
		for f in battle.fighters:
			var af: MockFighter = f
			if af.team != 0 or af.player or af.dead or af.officer_id == "":
				continue
			var dest: Vector2 = af.p
			var stop_d := 1.0
			if af.mode == "follow":
				dest = player.p
				stop_d = 6.0
			elif af.mode == "goto":
				dest = af.goto_p
			elif af.mode == "hold" and af.goto_p != Vector2.ZERO:
				dest = af.goto_p
			var dd2: Vector2 = dest - af.p
			if dd2.length() > stop_d:
				af.p += dd2.normalized() * minf(5.0 * dt, dd2.length() - stop_d)
		dr.tick(dt)
		apply(dr.drain())
		if tick_n % 5 == 0:
			track_changes()

	func area_pos(id: String) -> Variant:
		for b in camp["bases"]:
			if str(b["id"]) == id:
				return v2(b["pos"])
		for a in camp["map"].get("areas", []):
			if str(a["id"]) == id:
				return v2(a["pos"])
		for lm in camp["map"].get("landmarks", []):
			if str(lm.get("id", "")) == id:
				return v2(lm["pos"])
		return null

	func target_pos() -> Variant:
		# an escort in progress: stay with the ally (it waits when the player is more than wait_player metres away), then lead it on
		var pp: Vector2 = player.p
		for o0 in dr.objectives:
			if bool(o0["active"]) and not bool(o0["done"]) and str(obj_type.get(str(o0["id"]), "")) == "escort":
				var od: Dictionary = obj_data.get(str(o0["id"]), {})
				var af: MockFighter = officer(str(od.get("ally", "")))
				if af != null and not af.dead and o0["pos"] != null:
					if af.p.distance_to(pp) > 7.0:
						return af.p
					var dd0: Vector2 = (o0["pos"] as Vector2) - af.p
					return af.p + (dd0.normalized() * 8.0 if dd0.length() > 8.0 else dd0)
		# a survive objective with an area: the timer runs only while the player stands inside it
		for o1 in dr.objectives:
			if bool(o1["active"]) and not bool(o1["done"]) and str(obj_type.get(str(o1["id"]), "")) == "survive":
				var sd: Dictionary = obj_data.get(str(o1["id"]), {})
				if sd.has("area"):
					var ap: Variant = area_pos(str(sd["area"]))
					if ap != null:
						return ap
		# candidates: the main objectives with a position, bonus defeat objectives, enemy bases within 45 m
		var best: Variant = null
		var best_d := 1.0e9
		var main_pos: Variant = null
		for o in dr.objectives:
			if not bool(o["active"]) or bool(o["done"]) or bool(o["failed"]):
				continue
			var ty: String = str(obj_type.get(str(o["id"]), ""))
			if ty == "protect" or ty == "survive" or o["pos"] == null:
				continue
			var op: Vector2 = o["pos"]
			var d: float = op.distance_to(pp)
			if bool(o["main"]):
				if main_pos == null:
					main_pos = op
				if d < best_d:
					best_d = d
					best = op
			elif ty == "defeat" and d < best_d + 40.0:
				if d < best_d:
					best_d = d
					best = op
		if best == null:
			best = main_pos
		for b in dr.bases:
			if str(b["owner"]) == "player" or not bool(b.get("active", true)):
				continue
			var bp: Vector2 = b["pos"]
			var db: float = bp.distance_to(pp)
			if db <= 45.0 and (best == null or db < best_d - 5.0):
				best = bp
				best_d = db
		return best

	func bot_step(dt: float) -> void:
		var pp: Vector2 = player.p
		# fight: kill enemy soldiers near the player
		var n5 := 0
		var nd := 1.0e9
		for i in range(sim.px.size()):
			if sim.live[i] and sim.team_a[i] == 1:
				var d: float = (sim.px[i] as Vector2).distance_to(pp)
				if d <= 5.0:
					n5 += 1
				nd = minf(nd, d)
		var rate: float = 2.0 if n5 >= 6 else 0.9
		if nd <= 8.0:
			acc += rate * dt
			while acc >= 1.0:
				acc -= 1.0
				var t: int = sim.nearest(1, pp, 8.0)
				if t < 0:
					break
				kill_enemy(t)
		else:
			acc = 0.0
		# officers: hit the nearest enemy officer within 3.5 m
		for f in battle.fighters:
			var mf: MockFighter = f
			if mf.player or mf.team != 1 or mf.dead:
				continue
			if mf.p.distance_to(pp) <= 3.5:
				mf.hp -= (7.0 if mf.boss else 14.0) * dt
				if mf.hp <= 0.0:
					mf.dead = true
					dr.notify("officer_dead", {"id": mf.officer_id, "team": mf.team})
		# stealth checkpoints: walk slowly near an uncleared checkpoint, stand still inside it and hold Guard
		player.guarding = false
		player.phase = "idle"
		var in_cp := false
		var near_cp := false
		for cp in camp.get("stealth", {}).get("checkpoints", []):
			var cid: String = str(cp["id"])
			var cst: Dictionary = dr._cps.get(cid, {})
			if bool(cst.get("cleared", false)) or not dr._st_dis or not dr._st_on:
				continue
			var cdist: float = pp.distance_to(v2(cp["pos"]))
			if cdist <= float(cp["radius"]) - 1.0:
				in_cp = true
			elif cdist <= float(cp["radius"]) + 4.0:
				near_cp = true
		if in_cp:
			player.guarding = true
			player.speed = 0.0
			return
		slow_walk = near_cp
		# where to go
		var tp: Variant = target_pos()
		var dest: Vector2 = hold_spot
		if tp != null:
			dest = tp as Vector2
		else:
			var near: int = sim.nearest(1, pp, 60.0)
			if near >= 0:
				dest = sim.px[near] as Vector2
		var dd: Vector2 = dest - pp
		var dl: float = dd.length()
		var stop: float = 2.5
		if tp != null:
			stop = 1.0
		player.speed = 0.0
		if dl > stop:
			var sp: float = speed * (0.45 if n5 >= 8 else 1.0)
			if slow_walk:
				sp = minf(sp, 3.0)
			player.speed = sp
			player.p = pp + dd / dl * minf(sp * dt, dl - stop)
			player.fwd = dd / dl
		if forced:
			player.p = force_pos
			forced = false

	func run(seconds: float, dt: float = 0.1) -> void:
		var n: int = int(round(seconds / dt))
		for i in range(n):
			if dr.state != "playing":
				break
			tick_once(dt)
		track_changes()

	func unfired() -> Array:
		var out: Array = []
		for e in dr._ev:
			if not bool(e["fired"]):
				out.append(str(e["id"]))
		return out


# ---------------------------------------------------------------- harness

var rows: Array = []
var fails := 0


func ck(group: String, name: String, cond: bool, detail: String = "") -> bool:
	rows.append([group, name, cond, detail])
	print("  ", ("ok   " if cond else "FAIL "), group, ": ", name, "  ", detail)
	if not cond:
		fails += 1
	return cond


func load_camp(id: String) -> Dictionary:
	var text: String = FileAccess.get_file_as_string("res://data/campaigns/%s.json" % id)
	var v: Variant = JSON.parse_string(text)
	if not (v is Dictionary):
		print("FAIL cannot read campaign ", id)
		return {}
	return v as Dictionary


func report(f: CampFlow, title: String) -> void:
	print("")
	print("== ", title, " ==")
	for l in f.log_lines:
		print("  ", l)
	print("  state: ", f.dr.state, "  reason: ", f.dr.reason, "  time: ", int(f.battle.time), " s  kos: ", f.kos_total, "  says: ", f.say_n)
	print("  unfired events: ", f.unfired())
	if f.dr.warnings.size() > 0:
		print("  DIRECTOR WARNINGS: ", f.dr.warnings)


func t_victory(id: String, max_s: float, optional: Array = [], min_min: float = 6.0, max_min: float = 13.0) -> void:
	var c: Dictionary = load_camp(id)
	var f := CampFlow.new()
	f.start(c)
	f.run(max_s)
	report(f, id + ": scripted player, normal")
	ck(id, "scripted player wins", f.dr.state == "victory", "state %s reason %s at %d s" % [f.dr.state, f.dr.reason, int(f.battle.time)])
	var mains_done := true
	var missing: Array = []
	for o in f.dr.objectives:
		if bool(o["main"]) and not bool(o["done"]):
			mains_done = false
			missing.append(str(o["id"]))
	ck(id, "all main objectives done", mains_done, str(missing))
	var missed: Array = []
	for eid in f.unfired():
		if not optional.has(eid):
			missed.append(eid)
	ck(id, "every event fired (except the optional ones %s)" % str(optional), missed.size() == 0, str(missed))
	ck(id, "Director reports no data warnings", f.dr.warnings.size() == 0, str(f.dr.warnings))
	var minutes: float = f.battle.time / 60.0
	ck(id, "length %d-%d minutes (scripted player, no real combat)" % [int(min_min), int(max_min)], minutes >= min_min and minutes <= max_min, "%.1f min" % minutes)


func t_idle(id: String, max_s: float) -> void:
	var c: Dictionary = load_camp(id)
	var f := CampFlow.new()
	f.start(c)
	f.bot_on = false
	f.run(max_s)
	report(f, id + ": idle player")
	ck(id, "an idle player loses (no free victory)", f.dr.state == "defeat", "state %s reason %s at %d s" % [f.dr.state, f.dr.reason, int(f.battle.time)])


func t_player_dead(id: String) -> void:
	var c: Dictionary = load_camp(id)
	var f := CampFlow.new()
	f.start(c)
	f.run(30.0)
	f.dr.notify("player_dead", {})
	f.run(1.0)
	ck(id, "player death loses", f.dr.state == "defeat" and f.dr.reason == "player_dead", f.dr.reason)


func t_strange_order(id: String, spots: Array) -> void:
	# the player jumps to far places at odd times: nothing may crash or end the battle by mistake
	var c: Dictionary = load_camp(id)
	var f := CampFlow.new()
	f.start(c)
	var t := 5.0
	for s in spots:
		f.run(t)
		f.force_pos = Vector2(float(s[0]), float(s[1]))
		f.forced = true
		f.run(2.0)
		t = 15.0
	f.bot_on = true
	f.run(1400.0)
	report(f, id + ": strange order (teleports)")
	ck(id, "teleporting around does not crash and the bot still finishes", f.dr.state != "playing", "state %s reason %s" % [f.dr.state, f.dr.reason])


func t_burn_rescue() -> void:
	# red_cliffs: the bot wins Act 1 and the launch, then stands still. No winch is taken, the Wei crews cut the chains,
	# only C1, C2 and B2 burn by themselves; the rescue events must light the rest so that the objective o4 (5 decks) finishes
	var c: Dictionary = load_camp("red_cliffs")
	var f := CampFlow.new()
	f.start(c)
	var guard := 0
	while not f.seen_obj.has("o2") and f.dr.state == "playing" and guard < 4000:
		f.run(1.0)
		guard += 1
	ck("red_cliffs", "Act 1 and the spy hunt finish (launch)", f.seen_obj.has("o2"), "t=%d" % int(f.battle.time))
	f.bot_on = false
	f.run(900.0)
	var burning := 0
	for id in f.dr._fnodes.keys():
		if str((f.dr._fnodes[id] as Dictionary)["state"]) != "idle":
			burning += 1
	ck("red_cliffs", "o4 (5 decks) finishes without any winch taken", f.seen_obj.has("o4") or burning >= 5, "%d decks burning, t=%d" % [burning, int(f.battle.time)])
	var cut := 0
	for l in f.dr._flinks:
		if str(l["state"]) == "cut":
			cut += 1
	ck("red_cliffs", "the Wei crews cut at least one chain when nobody holds the winches", cut >= 1, "%d cut" % cut)


func t_duel() -> void:
	# tong_gate: the bot beats Ma Chao in the ring: the duel ends as a win at 40 percent, he retreats and counts as defeated (o3), the lane gate opens
	var c: Dictionary = load_camp("tong_gate")
	var f := CampFlow.new()
	f.start(c)
	var guard := 0
	while not f.seen_obj.has("o3") and f.dr.state == "playing" and guard < 3000:
		f.run(1.0)
		guard += 1
	ck("tong_gate", "o3 (Ma Chao) is done by the duel or by his defeat", f.seen_obj.has("o3"), "t=%d" % int(f.battle.time))
	f.run(3.0)
	ck("tong_gate", "the lane gate opens after the duel", f.gates_open.has("lane_gate"), str(f.gates_open.keys()))


func t_build() -> void:
	# tong_gate: the four sites finish by themselves with 6 engineers each (30-70 s build time) while nobody stands in them
	var c: Dictionary = load_camp("tong_gate")
	var f := CampFlow.new()
	f.start(c)
	f.bot_on = false
	f.run(120.0)
	var owned := 0
	for b in f.dr.bases:
		if str(b["id"]).begins_with("ws_") and str(b["owner"]) == "player":
			owned += 1
	ck("tong_gate", "engineers alone raise at least the two quick sites in 120 s", owned >= 2, "%d sites owned" % owned)
	var raise_n := 0
	for cm in f.cmds_all:
		if str(cm["type"]) == "raise_wall":
			raise_n += 1
	ck("tong_gate", "each finished site commands raise_wall", raise_n == owned, "%d raise_wall for %d sites" % [raise_n, owned])


func run() -> int:
	print("campaign flow with the real Director and a mock crowd: red_cliffs and tong_gate")
	t_victory("red_cliffs", 1500.0, ["e_chain_cut", "e_raft_sunk", "e_rescue1", "e_rescue2", "e_cai_mao_dead"], 5.0, 22.0)
	t_victory("tong_gate", 1300.0, [], 5.0, 20.0)
	t_idle("red_cliffs", 1500.0)
	t_idle("tong_gate", 1300.0)
	t_player_dead("red_cliffs")
	t_player_dead("tong_gate")
	t_strange_order("red_cliffs", [[-100, 56], [80, 17], [0, -31], [0, -70]])
	t_strange_order("tong_gate", [[-108, -70], [0, 40], [75, 66], [-45, -30]])
	t_burn_rescue()
	t_duel()
	t_build()
	print("")
	print("checks: %d  failed: %d" % [rows.size(), fails])
	return fails


func _init() -> void:
	pass

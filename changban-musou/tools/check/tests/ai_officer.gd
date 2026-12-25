extends RefCounted
## gdsim test for scripts/battle/officer_ai.gd (class OfficerAI): six personalities x four difficulties.
## MockFighter follows the rules of the real fighter.gd (states, telegraph hold of AI attacks, guard, dodge with i-frames, armor,
## flinch immunity, guard break, launch/down/getup) and uses the real MoveSet for move timing. The scripted player bot has
## average skill: reaction 0.45 s, guards 40 percent, dodges 15 percent, three-hit light combos with a heavy sometimes.
## Soldiers are inert (they only stand around) so that every number below is officer against bot.
## Run: python3 tools/check/gdsim.py tools/check/tests/ai_officer.gd
## Knobs: MINUTES (simulated minutes per run), DT (frame time), ONLY_KIND / ONLY_DIFF (empty = all).

const MINUTES := 20.0
const DT := 0.016666667
const ONLY_KIND := ""
const ONLY_DIFF := ""
const ALLY_MINUTES := 4.0
const ARENA := 70.0
const KINDS := ["duelist", "charger", "guardian", "ranger", "tactician", "coward"]
const DIFFS := ["easy", "normal", "hard", "nightmare"]

# Sword hero: the real move numbers of data/heroes/zhao_yun.json (L1-L4, H1-H5, MU, MF), reduced to what the AI and the mock read.
const SWORD := {"L1":{"dur":0.46,"cancel":0.27,"light":"L2","heavy":"H2","lunge":3.0,"armor":false,"hits":[{"t":0.16,"shape":"arc","range":2.7,"arc":80.0,"dmg":12.0,"knock":3.0,"launch":0.0,"stun":0.45,"stop":0.035,"break":0}]},"L2":{"dur":0.46,"cancel":0.27,"light":"L3","heavy":"H3","lunge":3.0,"armor":false,"hits":[{"t":0.15,"shape":"arc","range":2.7,"arc":80.0,"dmg":12.0,"knock":3.0,"launch":0.0,"stun":0.45,"stop":0.035,"break":0}]},"L3":{"dur":0.52,"cancel":0.32,"light":"L4","heavy":"H4","lunge":4.0,"armor":false,"hits":[{"t":0.2,"shape":"arc","range":2.9,"arc":60.0,"dmg":16.0,"knock":4.0,"launch":0.0,"stun":0.45,"stop":0.045,"break":0}]},"L4":{"dur":0.62,"cancel":0.46,"light":"L1","heavy":"H5","lunge":2.0,"armor":false,"hits":[{"t":0.18,"shape":"arc","range":3.0,"arc":180.0,"dmg":14.0,"knock":6.0,"launch":3.5,"stun":0.55,"stop":0.05,"break":0},{"t":0.34,"shape":"arc","range":3.0,"arc":180.0,"dmg":14.0,"knock":6.0,"launch":3.5,"stun":0.55,"stop":0.05,"break":0}]},"H1":{"dur":0.66,"cancel":0.5,"light":"L1","heavy":"","lunge":10.0,"armor":true,"hits":[{"t":0.26,"shape":"arc","range":3.8,"arc":28.0,"dmg":30.0,"knock":11.0,"launch":2.5,"stun":0.7,"stop":0.07,"break":0}]},"H2":{"dur":0.64,"cancel":0.44,"light":"L1","heavy":"","lunge":3.0,"armor":true,"hits":[{"t":0.24,"shape":"arc","range":3.0,"arc":75.0,"dmg":18.0,"knock":1.2,"launch":8.5,"stun":0.6,"stop":0.07,"break":0}]},"H3":{"dur":0.9,"cancel":0.78,"light":"L1","heavy":"","lunge":4.0,"armor":true,"hits":[{"t":0.16,"shape":"arc","range":3.1,"arc":180.0,"dmg":10.0,"knock":2.0,"launch":1.5,"stun":0.35,"stop":0.025,"break":0},{"t":0.34,"shape":"arc","range":3.1,"arc":180.0,"dmg":10.0,"knock":2.0,"launch":1.5,"stun":0.35,"stop":0.025,"break":0},{"t":0.52,"shape":"arc","range":3.1,"arc":180.0,"dmg":10.0,"knock":2.0,"launch":1.5,"stun":0.35,"stop":0.025,"break":0},{"t":0.7,"shape":"arc","range":3.1,"arc":180.0,"dmg":10.0,"knock":2.0,"launch":1.5,"stun":0.35,"stop":0.025,"break":0}]},"H4":{"dur":0.8,"cancel":0.62,"light":"L1","heavy":"","lunge":2.0,"armor":true,"hits":[{"t":0.34,"shape":"arc","range":5.2,"arc":70.0,"dmg":34.0,"knock":10.0,"launch":5.0,"stun":0.7,"stop":0.09,"break":0}]},"H5":{"dur":1.05,"cancel":0.86,"light":"L1","heavy":"","lunge":3.0,"armor":true,"hits":[{"t":0.52,"shape":"arc","range":5.6,"arc":180.0,"dmg":45.0,"knock":9.0,"launch":8.0,"stun":0.8,"stop":0.12,"ground":true,"break":0}]},"MU":{"dur":2.25,"cancel":99.0,"light":"","heavy":"","lunge":4.5,"armor":2,"loop":[0.8,2.25],"hits":[{"t":0.25,"shape":"arc","range":4.6,"arc":180.0,"dmg":18.0,"knock":3.0,"launch":4.0,"stun":0.35,"stop":0.02,"ground":true,"break":0},{"t":0.45,"shape":"arc","range":4.6,"arc":180.0,"dmg":18.0,"knock":3.0,"launch":4.0,"stun":0.35,"stop":0.02,"ground":true,"break":0},{"t":0.65,"shape":"arc","range":4.6,"arc":180.0,"dmg":18.0,"knock":3.0,"launch":4.0,"stun":0.35,"stop":0.02,"ground":true,"break":0},{"t":0.85,"shape":"arc","range":4.6,"arc":180.0,"dmg":18.0,"knock":3.0,"launch":4.0,"stun":0.35,"stop":0.02,"ground":true,"break":0},{"t":1.05,"shape":"arc","range":4.6,"arc":180.0,"dmg":18.0,"knock":3.0,"launch":4.0,"stun":0.35,"stop":0.02,"ground":true,"break":0},{"t":1.25,"shape":"arc","range":4.6,"arc":180.0,"dmg":18.0,"knock":3.0,"launch":4.0,"stun":0.35,"stop":0.02,"ground":true,"break":0},{"t":1.45,"shape":"arc","range":4.6,"arc":180.0,"dmg":18.0,"knock":3.0,"launch":4.0,"stun":0.35,"stop":0.02,"ground":true,"break":0},{"t":1.65,"shape":"arc","range":4.6,"arc":180.0,"dmg":18.0,"knock":3.0,"launch":4.0,"stun":0.35,"stop":0.02,"ground":true,"break":0},{"t":1.85,"shape":"arc","range":4.6,"arc":180.0,"dmg":18.0,"knock":3.0,"launch":4.0,"stun":0.35,"stop":0.02,"ground":true,"break":0},{"t":2.05,"shape":"arc","range":4.6,"arc":180.0,"dmg":18.0,"knock":3.0,"launch":4.0,"stun":0.35,"stop":0.02,"ground":true,"break":0},{"t":2.25,"shape":"arc","range":4.6,"arc":180.0,"dmg":18.0,"knock":3.0,"launch":4.0,"stun":0.35,"stop":0.02,"ground":true,"break":0}]},"MF":{"dur":1.05,"cancel":99.0,"light":"","heavy":"","lunge":0.0,"armor":2,"hits":[{"t":0.55,"shape":"arc","range":8.0,"arc":180,"dmg":60,"knock":12.0,"launch":10.0,"stun":1.0,"stop":0.14,"ground":true,"break":0}]}}


# ---------------------------------------------------------------- move sets

func deep(d: Dictionary) -> Dictionary:
	return d.duplicate(true)


## A heavy hero: slower, harder, longer reach, armor on all heavy moves, guard break on H4 and H5.
func moves_heavy() -> Dictionary:
	var m: Dictionary = deep(SWORD)
	for id in m:
		var mv: Dictionary = m[id]
		mv["dur"] = float(mv["dur"]) * 1.2
		if float(mv["cancel"]) < 50.0:
			mv["cancel"] = float(mv["cancel"]) * 1.2
		if str(id).begins_with("H"):
			mv["armor"] = 1
		var hs: Array = mv["hits"]
		for h in hs:
			h["t"] = float(h["t"]) * 1.2
			h["range"] = float(h["range"]) * 1.15
			h["dmg"] = float(h["dmg"]) * 1.35
			if str(id) == "H4" or str(id) == "H5":
				h["break"] = 1
	return m


## A quick hero: faster light chain, shorter reach.
func moves_quick() -> Dictionary:
	var m: Dictionary = deep(SWORD)
	for id in m:
		var mv: Dictionary = m[id]
		mv["dur"] = float(mv["dur"]) * 0.85
		if float(mv["cancel"]) < 50.0:
			mv["cancel"] = float(mv["cancel"]) * 0.85
		var hs: Array = mv["hits"]
		for h in hs:
			h["t"] = float(h["t"]) * 0.85
			h["range"] = float(h["range"]) * 0.92
	return m


func proj(t: float, speed: float, life: float, dmg: float, count: int, spread: float) -> Dictionary:
	return {"t": t, "kind": "arrow", "speed": speed, "life": life, "radius": 0.5, "count": count, "spread": spread,
		"pierce": false, "dmg": dmg, "knock": 3.0, "launch": 0.0, "homing": 0.0}


func melee_hit(t: float, rg: float, arc: float, dmg: float) -> Dictionary:
	return {"t": t, "shape": "arc", "range": rg, "arc": arc, "dmg": dmg, "knock": 3.0, "launch": 0.0, "stun": 0.45, "stop": 0.03, "break": 0}


## A bow hero: arrows on light and heavy, a short bash as the third light, a ring blast as musou finisher.
func moves_bow() -> Dictionary:
	var m: Dictionary = deep(SWORD)
	m["L1"] = {"dur": 0.5, "cancel": 0.3, "light": "L2", "heavy": "H2", "lunge": 0.0, "armor": false, "hits": [], "projectiles": [proj(0.22, 30.0, 0.9, 11.0, 1, 0.0)]}
	m["L2"] = {"dur": 0.5, "cancel": 0.3, "light": "L3", "heavy": "H3", "lunge": 0.0, "armor": false, "hits": [], "projectiles": [proj(0.22, 30.0, 0.9, 11.0, 2, 8.0)]}
	m["L3"] = {"dur": 0.46, "cancel": 0.3, "light": "L1", "heavy": "H4", "lunge": 1.5, "armor": false, "hits": [melee_hit(0.18, 2.2, 90.0, 14.0)]}
	m["L4"] = m["L3"]
	m["H1"] = {"dur": 0.8, "cancel": 0.6, "light": "L1", "heavy": "", "lunge": 0.0, "armor": 1, "hits": [], "projectiles": [proj(0.4, 38.0, 0.7, 28.0, 1, 0.0)]}
	m["H2"] = {"dur": 0.8, "cancel": 0.6, "light": "L1", "heavy": "", "lunge": 0.0, "armor": 1, "hits": [], "projectiles": [proj(0.4, 28.0, 0.8, 9.0, 5, 40.0)]}
	m["H3"] = m["H2"]
	m["H4"] = {"dur": 0.7, "cancel": 0.5, "light": "L1", "heavy": "", "lunge": 3.0, "armor": 1, "hits": [melee_hit(0.3, 3.0, 120.0, 26.0)]}
	m["H5"] = m["H4"]
	return m


## The bot is a low level hero: damage scaled so that the officer is not killed every minute.
func scaled(m: Dictionary, k: float) -> Dictionary:
	for id in m:
		var hs: Array = m[id]["hits"]
		for h in hs:
			h["dmg"] = float(h["dmg"]) * k
	return m


func moves_for(kind: String) -> Dictionary:
	if kind == "charger" or kind == "guardian":
		return moves_heavy()
	if kind == "ranger":
		return moves_bow()
	if kind == "coward":
		return moves_quick()
	return deep(SWORD)


func hero_data(id: String, moves: Dictionary, speed: float) -> Dictionary:
	return {"id": id, "stats": {"hp": 100, "speed": speed}, "moves": moves}


# ---------------------------------------------------------------- mocks

class MockFighter extends RefCounted:
	const S_FREE := 0
	const S_MOVE := 1
	const S_DODGE := 2
	const S_REACT := 3
	const S_STUN := 4
	const S_LAUNCH := 5
	const S_DOWN := 6
	const S_GETUP := 7
	const S_DEAD := 8
	var data: Dictionary = {}
	var team := 0
	var hp := 400.0
	var hp_max := 400.0
	var gauge := 0.0
	var yaw := 0.0
	var player := false
	var officer_id := ""
	var phase := "idle"
	var move_id := ""
	var move_t := 0.0
	var move_dur := 0.0
	var guarding := false
	var face_dir := Vector2.ZERO
	var radius := 0.45
	var run_speed := 6.6
	var tele_scale := 1.0
	var lock_target = null
	var opp = null
	var pos := Vector2.ZERO
	var state := 0
	var st_t := 0.0
	var st_dur := 0.0
	var moves := MoveSet.new()
	var cmd_move := Vector2.ZERO
	var cmd_guard := false
	var cmd_musou := false
	var inbox: Array = []
	var inbox_age: Array = []
	var vel := Vector2.ZERO
	var push := Vector2.ZERO
	var dodge_dir := Vector2.ZERO
	var grace_t := 0.0
	var flinch_t := 0.0
	var guard_hp := 100.0
	var guard_regen := 0.0
	var guard_t := 0.0
	var arena := 70.0
	var clock := 0.0
	var dead_t := 0.0
	var musou_active := false
	var pending: Array = []
	var rec_log: Array = []
	var hits_taken := 0
	var dmg_taken := 0.0
	var blocks := 0
	var dodge_saves := 0
	var dodge_n := 0
	var musou_n := 0
	var unreach_presses := 0
	var deaths := 0

	func setup(d: Dictionary, team_: int, is_player: bool, hp_: float, p: Vector2, arena_: float) -> void:
		data = d
		team = team_
		player = is_player
		hp = hp_
		hp_max = hp_
		pos = p
		arena = arena_
		moves.setup(d)
		var st: Dictionary = d.get("stats", {})
		run_speed = float(st.get("speed", 6.6))
		yaw = 0.0 if team_ == 0 else PI

	func pos2() -> Vector2:
		return pos

	func forward2() -> Vector2:
		return Vector2(sin(yaw), cos(yaw))

	func vel2() -> Vector2:
		return vel + push

	func alive() -> bool:
		return hp > 0.0 and state != S_DEAD

	func can_act() -> bool:
		return alive() and (state == S_FREE or state == S_MOVE)

	func in_musou() -> bool:
		return moves.cur == "MU" or moves.cur == "MF"

	func invulnerable() -> bool:
		if state == S_GETUP:
			return true
		if state == S_DODGE:
			return st_t < (0.34 if player else 0.26)
		return player and in_musou()

	func recover_left() -> float:
		if state == S_MOVE:
			return moves.time_left()
		if state == S_DODGE or state == S_REACT or state == S_STUN:
			return maxf(0.0, st_dur - st_t)
		if state == S_LAUNCH:
			return maxf(0.0, st_dur - st_t) + 0.6 + 0.5
		if state == S_DOWN:
			return maxf(0.0, st_dur - st_t) + 0.5
		if state == S_GETUP:
			return maxf(0.0, st_dur - st_t)
		if state == S_DEAD:
			return 99.0
		return 0.0

	func strike_window() -> Vector2:
		if state != S_MOVE or moves.cur == "":
			return Vector2(-1.0, -1.0)
		var m: Dictionary = moves.move(moves.cur)
		return Vector2(float(m["first_hit"]), float(m["last_hit"]))

	func command(move: Vector3, guard: bool, musou_held: bool) -> void:
		var v := Vector2(move.x, move.z)
		cmd_move = v.limit_length(1.0)
		cmd_guard = guard
		cmd_musou = musou_held

	func press(kind: String) -> void:
		rec_log.append([clock, "press", kind])
		if (kind == "light" or kind == "heavy") and opp != null:
			if (not opp.alive()) or opp.invulnerable():
				unreach_presses += 1
			elif state == S_FREE and (opp.phase == "down" or opp.phase == "air"):
				unreach_presses += 1
		if inbox.size() >= 6:
			inbox.remove_at(0)
			inbox_age.remove_at(0)
		inbox.append(kind)
		inbox_age.append(0.0)

	func add_gauge(x: float) -> void:
		if in_musou():
			return
		gauge = clampf(gauge + x, 0.0, 100.0)

	# ---- input
	func drain_inbox(dt: float) -> void:
		var i := 0
		while i < inbox.size():
			inbox_age[i] = float(inbox_age[i]) + dt
			if try_press(str(inbox[i])) or float(inbox_age[i]) > 0.3:
				inbox.remove_at(i)
				inbox_age.remove_at(i)
				if not alive():
					return
			else:
				i += 1

	func try_press(k: String) -> bool:
		if k == "light" or k == "heavy":
			return try_attack(k)
		if k == "dodge":
			return try_dodge()
		if k == "musou":
			return try_musou()
		return true

	func try_attack(k: String) -> bool:
		if state == S_MOVE:
			if in_musou():
				return true
			moves.press(k)
			return true
		if state != S_FREE:
			return false
		return begin_move(moves.press(k))

	func try_dodge() -> bool:
		if state == S_MOVE:
			if in_musou():
				return true
			end_move_silently()
		elif state == S_REACT:
			if st_t < 0.22:
				return false
		elif state == S_STUN or state == S_LAUNCH or state == S_DOWN or state == S_GETUP or state == S_DEAD:
			return false
		elif state == S_DODGE:
			return true
		guarding = false
		var dd := cmd_move
		if dd.length() < 0.1:
			dd = forward2()
		dodge_dir = dd.normalized()
		yaw = atan2(dodge_dir.x, dodge_dir.y)
		state = S_DODGE
		st_t = 0.0
		st_dur = 0.42
		dodge_n += 1
		rec_log.append([clock, "dodge", ""])
		return true

	func try_musou() -> bool:
		if not alive() or gauge < 100.0 or in_musou() or not moves.has("MU"):
			return true
		if state != S_FREE and state != S_MOVE:
			return false
		if state == S_MOVE:
			end_move_silently()
		guarding = false
		cmd_musou = true
		vel = Vector2.ZERO
		musou_active = true
		musou_n += 1
		rec_log.append([clock, "musou", ""])
		return begin_move(moves.musou_begin(moves.hold_for("MU", false)))

	func begin_move(ev: Array) -> bool:
		if ev.is_empty() and moves.cur == "":
			return false
		state = S_MOVE
		st_t = 0.0
		guarding = false
		face_for_move()
		rec_log.append([clock, "start", moves.cur])
		handle_events(ev)
		return true

	func end_move_silently() -> void:
		if moves.cur != "":
			rec_log.append([clock, "end", moves.cur])
			moves.stop()
		if musou_active:
			musou_active = false
		state = S_FREE
		st_t = 0.0

	func face_for_move() -> void:
		if player:
			if lock_target != null and lock_target.alive():
				var d: Vector2 = lock_target.pos - pos
				if d.length() > 0.1 and d.length() < 14.0:
					yaw = atan2(d.x, d.y)
					return
			if cmd_move.length() > 0.2:
				yaw = atan2(cmd_move.x, cmd_move.y)
		elif face_dir != Vector2.ZERO:
			yaw = atan2(face_dir.x, face_dir.y)

	func handle_events(ev: Array) -> void:
		for e in ev:
			var ty: String = str(e["type"])
			if ty == "hit" or ty == "proj":
				pending.append(e)
			elif ty == "chain":
				rec_log.append([clock, "end", str(e["from"])])
				rec_log.append([clock, "start", str(e["move"])])
				face_for_move()
			elif ty == "end":
				rec_log.append([clock, "end", str(e["move"])])

	# ---- hits taken
	func take_hit(h: Dictionary, from: Vector2, _src) -> String:
		if not alive():
			return ""
		if invulnerable():
			if state == S_DODGE and float(h.get("dmg", 0.0)) > 0.0:
				dodge_saves += 1
			return ""
		if player and grace_t > 0.0:
			return ""
		if state == S_DOWN and not bool(h.get("ground", false)):
			return ""
		var to: Vector2 = from - pos
		to = to.normalized() if to.length() > 0.001 else -forward2()
		var dmg: float = float(h.get("dmg", 0.0))
		var gb: float = float(h.get("break", 0.0))
		if guarding and state == S_FREE and to.dot(forward2()) > -0.1 and not bool(h.get("unblockable", false)):
			return do_block(dmg, to, gb)
		hp = maxf(0.0, hp - dmg)
		hits_taken += 1
		dmg_taken += dmg
		add_gauge(2.0)
		var launch: float = float(h.get("launch", 0.0))
		var stun: float = float(h.get("stun", 0.4))
		if hp <= 0.0:
			cancel_for_hit()
			state = S_DEAD
			dead_t = 0.0
			deaths += 1
			return "hit"
		return interrupt(h, to, launch, stun, gb)

	func armor_now(h: Dictionary) -> int:
		var a := 0
		if state == S_MOVE and moves.cur != "" and moves.hold_left <= 0.0:
			a = int(moves.move(moves.cur)["armor"])
			if in_musou():
				a = 2
		if (not player) and flinch_t > 0.0:
			a = maxi(a, 1)
		return a

	func interrupt(h: Dictionary, to: Vector2, launch: float, stun: float, gb: float) -> String:
		var a: int = armor_now(h)
		if state == S_LAUNCH:
			return "hit"
		if a >= 2 or (a == 1 and launch < 8.0 and stun < 1.0 and gb < 1.0):
			return "armor"
		if state == S_DOWN:
			return "hit"
		if launch >= 5.0:
			cancel_for_hit()
			state = S_LAUNCH
			st_t = 0.0
			st_dur = 0.7
			push = -to * float(h.get("knock", 3.0)) * 0.9
			return "launch"
		cancel_for_hit()
		state = S_REACT
		st_t = 0.0
		st_dur = clampf(stun, 0.2, 0.5 if player else 0.7)
		push = -to * clampf(float(h.get("knock", 3.0)) * 1.4, 3.0, 7.0)
		return "hit"

	func do_block(dmg: float, to: Vector2, gb: float) -> String:
		blocks += 1
		push = -to * 2.6
		var perfect: bool = guard_t < 0.15
		if gb >= 1.0:
			guard_hp = 0.0
		elif not perfect:
			guard_hp -= dmg * 1.5 + 4.0
		guard_regen = 1.0
		add_gauge(6.0 if perfect else 3.0)
		if guard_hp <= 0.0:
			guard_hp = 0.0
			cancel_for_hit()
			state = S_STUN
			st_t = 0.0
			st_dur = 0.9
			return "break"
		return "block"

	func cancel_for_hit() -> void:
		if moves.cur != "":
			rec_log.append([clock, "end", moves.cur])
			moves.stop()
		musou_active = false
		guarding = false

	# ---- tick
	func tick(dt: float) -> Array:
		clock += dt
		moves.tele_scale = 0.0 if player else tele_scale
		moves.time_scale = 1.0
		grace_t = maxf(0.0, grace_t - dt)
		flinch_t = maxf(0.0, flinch_t - dt)
		guard_regen = maxf(0.0, guard_regen - dt)
		if guard_regen <= 0.0 and not guarding and guard_hp < 100.0:
			guard_hp = minf(100.0, guard_hp + 18.0 * dt)
		push = push * exp(-9.0 * dt)
		st_t += dt
		if alive():
			drain_inbox(dt)
			if state == S_FREE:
				tick_free(dt)
			elif state == S_MOVE:
				tick_move(dt)
			elif state == S_DODGE:
				vel = dodge_dir * 11.0 * (1.0 - st_t / 0.42 * 0.6)
				if st_t >= 0.42:
					state = S_FREE
					st_t = 0.0
					vel = Vector2.ZERO
			elif state == S_REACT:
				vel = Vector2.ZERO
				if st_t >= 0.3 and cmd_guard and not player:
					finish_react()
				elif st_t >= st_dur:
					finish_react()
			elif state == S_STUN:
				vel = Vector2.ZERO
				if st_t >= st_dur:
					state = S_FREE
					st_t = 0.0
			elif state == S_LAUNCH:
				vel = push
				if st_t >= st_dur:
					state = S_DOWN
					st_t = 0.0
					st_dur = 0.6
			elif state == S_DOWN:
				vel = Vector2.ZERO
				if st_t >= st_dur:
					state = S_GETUP
					st_t = 0.0
					st_dur = 0.5
			elif state == S_GETUP:
				vel = Vector2.ZERO
				if st_t >= st_dur:
					state = S_FREE
					st_t = 0.0
		else:
			dead_t += dt
			vel = Vector2.ZERO
		pos += (vel + push) * dt
		pos = Vector2(clampf(pos.x, -arena, arena), clampf(pos.y, -arena, arena))
		update_phase()
		var out: Array = pending
		pending = []
		return out

	func finish_react() -> void:
		state = S_FREE
		st_t = 0.0
		if player:
			grace_t = 0.45
		else:
			flinch_t = 0.35

	func tick_free(dt: float) -> void:
		var m := cmd_move
		guarding = cmd_guard
		if guarding:
			guard_t += dt
		else:
			guard_t = 0.0
		var look := Vector2.ZERO
		if player and lock_target != null and lock_target.alive():
			look = lock_target.pos - pos
			if look.length() > 14.0:
				look = Vector2.ZERO
		if guarding:
			vel = m * 1.9
			if look != Vector2.ZERO:
				yaw = lerp_angle(yaw, atan2(look.x, look.y), 1.0 - exp(-10.0 * dt))
		elif m.length() > 0.1:
			vel = m * run_speed
			if face_dir != Vector2.ZERO:
				yaw = lerp_angle(yaw, atan2(face_dir.x, face_dir.y), 1.0 - exp(-12.0 * dt))
			elif look != Vector2.ZERO:
				yaw = lerp_angle(yaw, atan2(look.x, look.y), 1.0 - exp(-12.0 * dt))
			else:
				yaw = lerp_angle(yaw, atan2(m.x, m.y), 1.0 - exp(-14.0 * dt))
		else:
			vel = Vector2.ZERO
			if face_dir != Vector2.ZERO:
				yaw = lerp_angle(yaw, atan2(face_dir.x, face_dir.y), 1.0 - exp(-12.0 * dt))
			elif look != Vector2.ZERO:
				yaw = lerp_angle(yaw, atan2(look.x, look.y), 1.0 - exp(-12.0 * dt))

	func tick_move(dt: float) -> void:
		var id: String = moves.cur
		if id == "":
			state = S_FREE
			return
		var m: Dictionary = moves.move(id)
		var holding: bool = moves.hold_left > 0.0
		if id == "MU":
			moves.mu_hold = cmd_musou
			gauge = maxf(0.0, gauge - 20.0 * dt)
			if gauge <= 0.0:
				moves.mu_hold = false
		if cmd_guard and not in_musou() and moves.in_recovery():
			end_move_silently()
			return
		if holding:
			vel = Vector2.ZERO
			if face_dir != Vector2.ZERO:
				var want: float = atan2(face_dir.x, face_dir.y)
				yaw = rotate_toward(yaw, want, 4.0 * dt)
		else:
			var push_v: float = float(m["lunge"]) if moves.t < float(m["last_hit"]) else 0.0
			vel = Vector2(sin(yaw), cos(yaw)) * push_v
			if id == "MU":
				vel = cmd_move * float(m["lunge"])
		handle_events(moves.advance(dt))
		if moves.cur == "" and state == S_MOVE:
			rec_log.append([clock, "end", id])
			state = S_FREE
			st_t = 0.0
			if musou_active:
				musou_active = false

	func update_phase() -> void:
		move_id = moves.cur
		move_t = moves.t
		move_dur = float(moves.move(moves.cur)["dur"]) if moves.cur != "" else 0.0
		if state == S_MOVE:
			phase = "musou" if in_musou() else "attack"
		elif state == S_DODGE:
			phase = "dodge"
		elif state == S_REACT or state == S_STUN or state == S_LAUNCH:
			phase = "hit"
		elif state == S_DOWN:
			phase = "down"
		elif state == S_GETUP:
			phase = "getup"
		elif state == S_DEAD:
			phase = "dead"
		elif guarding:
			phase = "guard"
		elif vel.length() > 1.0:
			phase = "run"
		else:
			phase = "idle"


class MockNav extends RefCounted:
	var half := 70.0

	func clamp_pos(p: Vector2, r: float) -> Vector2:
		return Vector2(clampf(p.x, -half + r, half - r), clampf(p.y, -half + r, half - r))

	func dir_to(from: Vector2, goal: Vector2) -> Vector2:
		return (goal - from).normalized()

	func line_clear(_a: Vector2, _b: Vector2) -> bool:
		return true

	func is_free(_p: Vector2, _r: float) -> bool:
		return true


class MockSim extends RefCounted:
	var pos: Array = []
	var active: Array = []
	var team_a: Array = []
	var hp_a: Array = []
	var calls: Array = []
	var kos := 0

	func pos_of(i: int) -> Vector2:
		return pos[i]

	func add(team: int, p: Vector2) -> int:
		for i in range(pos.size()):
			if int(active[i]) == 0:
				pos[i] = p
				active[i] = 1
				team_a[i] = team
				hp_a[i] = 40.0
				return i
		pos.append(p)
		active.append(1)
		team_a.append(team)
		hp_a.append(40.0)
		return pos.size() - 1

	func nearest_soldier(team: int, p: Vector2, r: float) -> int:
		var best := -1
		var best_d := r
		for i in range(pos.size()):
			if int(active[i]) == 1 and int(team_a[i]) == team:
				var d: float = (pos[i] as Vector2).distance_to(p)
				if d <= best_d:
					best_d = d
					best = i
		return best

	func count_in_circle(team: int, c: Vector2, r: float, _kind: int = -1) -> int:
		var n := 0
		for i in range(pos.size()):
			if int(active[i]) == 1 and int(team_a[i]) == team:
				if (pos[i] as Vector2).distance_to(c) <= r:
					n += 1
		return n

	func notify(event: String, info: Dictionary) -> void:
		calls.append([event, info])
		if event == "call":
			var p: Vector2 = info["pos"]
			var n: int = mini(int(info["count"]), 12)
			for i in range(n):
				add(int(info["team"]), p + Vector2.from_angle(float(i) * 0.52) * 3.0)


class MockDirector extends RefCounted:
	var bases: Array = []


class MockBattle extends RefCounted:
	var player = null
	var fighters: Array = []
	var sim = null
	var nav = null
	var director = null
	var difficulty := "normal"
	var time := 0.0


## Player bot of average skill.
class PlayerBot extends RefCounted:
	var f = null
	var opponents: Array = []
	var rng := RandomNumberGenerator.new()
	var now := 0.0
	var next_burst := 1.5
	var in_burst := false
	var burst_kinds: Array = []
	var burst_i := 0
	var burst_t := 0.0
	var strafe_dir := 1.0
	var strafe_until := 0.0
	var guard_until := 0.0
	var seen_att := false
	var seen_mid := ""
	var react_at := -1.0
	var react_kind := 0
	var potions := 0
	var passive := false
	var stand := false
	var react_delay := 0.45
	var guard_p := 0.40
	var dodge_p := 0.15

	func nearest():
		var best = null
		var best_d := 1000000.0
		for o in opponents:
			if o.alive():
				var d: float = (o.pos as Vector2).distance_to(f.pos)
				if d < best_d:
					best_d = d
					best = o
		return best

	func think(dt: float) -> void:
		now += dt
		if f.hp < f.hp_max * 0.2 and f.alive():
			f.hp = f.hp_max
			potions += 1
		if not f.alive():
			f.command(Vector3.ZERO, false, false)
			return
		var tgt = nearest()
		f.lock_target = tgt
		if stand:
			f.command(Vector3.ZERO, false, false)
			return
		if passive or tgt == null:
			var a: float = now * 0.35
			f.command(Vector3(cos(a), 0.0, sin(a)) * 0.4, false, false)
			return
		var ph: String = f.phase
		if ph == "hit" or ph == "down" or ph == "getup" or ph == "dodge":
			f.command(Vector3.ZERO, false, false)
			in_burst = false
			return
		var off: Vector2 = tgt.pos - f.pos
		var d: float = off.length()
		var dir: Vector2 = off / maxf(d, 0.001)
		# reaction to the attack of the opponent, delayed by react_delay
		var att: bool = tgt.phase == "attack"
		if att and (not seen_att or tgt.move_id != seen_mid):
			react_at = now + react_delay + rng.randf_range(-0.08, 0.08)
			var r: float = rng.randf()
			if r < guard_p:
				react_kind = 1
			elif r < guard_p + dodge_p:
				react_kind = 2
			else:
				react_kind = 0
		seen_att = att
		seen_mid = tgt.move_id
		var press := ""
		var guard := false
		if react_at >= 0.0 and now >= react_at:
			react_at = -1.0
			if react_kind == 1 and d < 6.0:
				guard_until = now + 0.55
			elif react_kind == 2 and d < 5.0 and not in_burst:
				var dv: Vector2 = dir.orthogonal() * strafe_dir * 0.9 - dir * 0.3
				f.command(Vector3(dv.x, 0.0, dv.y), false, false)
				f.press("dodge")
				in_burst = false
				return
		# burst of light attacks
		if in_burst:
			if ph == "attack":
				var cur: Dictionary = f.moves.move(f.move_id)
				if burst_i < burst_kinds.size() and f.move_t >= float(cur["cancel"]) - 0.06 and f.move_t > 0.0:
					press = str(burst_kinds[burst_i])
					burst_i += 1
			elif now - burst_t > 0.3:
				in_burst = false
				next_burst = now + rng.randf_range(1.6, 3.2)
		elif now >= next_burst and d <= 2.9 and (ph == "idle" or ph == "run" or ph == "guard"):
			in_burst = true
			burst_kinds.clear()
			var n: int = rng.randi_range(2, 3)
			for i in range(n):
				burst_kinds.append("light")
			if rng.randf() < 0.25:
				burst_kinds[n - 1] = "heavy"
			burst_i = 1
			burst_t = now
			press = str(burst_kinds[0])
		guard = now < guard_until and not in_burst
		var mv := Vector2.ZERO
		if in_burst or ph == "attack":
			mv = dir * 0.2
		else:
			if now >= strafe_until:
				strafe_until = now + rng.randf_range(1.0, 2.2)
				strafe_dir = -strafe_dir
			if d > 2.5:
				mv = dir * 0.6
			else:
				mv = dir.orthogonal() * strafe_dir * 0.6 + dir * clampf((d - 2.3), -0.5, 0.5)
		if guard:
			mv *= 0.4
		f.command(Vector3(mv.x, 0.0, mv.y), guard, false)
		if press != "":
			f.press(press)


## One officer (with the OfficerAI under test) against the bot, plus inert soldiers.
class World extends RefCounted:
	var battle := MockBattle.new()
	var sim := MockSim.new()
	var nav := MockNav.new()
	var dirc := MockDirector.new()
	var off := MockFighter.new()
	var bot := MockFighter.new()
	var botctl := PlayerBot.new()
	var ai = null
	var kind := ""
	var diff := ""
	var t := 0.0
	var projs: Array = []
	var ally := false
	var ally_off = null
	var ally_ai = null
	var rng := RandomNumberGenerator.new()
	var extra_ai: Array = []
	# stats
	var d_sum := 0.0
	var d_sq := 0.0
	var tot := 0.0
	var hist: Array = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
	var edges: Array = [2.0, 4.0, 6.0, 8.0, 12.0, 20.0]
	var idle_t := 0.0
	var idle_run := 0.0
	var max_idle := 0.0
	var alive_t := 0.0
	var prev_guard := false
	var guard_onsets := 0
	var guard_ep_ok := 0
	var ep_blocked := false
	var blocks_at_ep := 0
	var off_atk := 0
	var off_atk_pending := false
	var run_len := 0
	var max_run := 0
	var last_end := -1.0
	var gaps: Array = []
	var log_i := 0
	var botlog_i := 0
	var bot_last_end := -10.0
	var bot_starts: Array = []
	var call_i := 0
	var call_ts: Array = []
	var move_cnt: Dictionary = {}
	var leash_out_t := 0.0
	var contact_t := -1.0
	var notice_i := 0
	var delays: Array = []
	var guard_delays: Array = []
	var choice_guard := 0
	var choice_dodge := 0
	var miss_react := 0
	var hits_on_off := 0
	var respawn_t := 0.0
	var heal_gain := 0.0
	var heal_time := 0.0
	var prev_hp := 0.0
	var mu_frames := 0
	var starts_mu := 0
	var kos_ally := 0
	var ally_atk := 0
	var ally_log_i := 0
	var ally_idle_run := 0.0
	var ally_max_idle := 0.0
	var ally_hist_soldier := 0

	func setup(kind_: String, diff_: String, moves_off: Dictionary, moves_bot: Dictionary, seed_v: int, ally_mode: bool) -> void:
		kind = kind_
		diff = diff_
		ally = ally_mode
		rng.seed = seed_v
		nav.half = 70.0
		battle.difficulty = diff_
		battle.sim = sim
		battle.nav = nav
		battle.director = dirc
		dirc.bases.append({"id": "home", "name": "Home", "pos": Vector2(0.0, 36.0), "radius": 7.0, "owner": "enemy"})
		dirc.bases.append({"id": "far", "name": "Far", "pos": Vector2(-35.0, 35.0), "radius": 6.0, "owner": "enemy"})
		dirc.bases.append({"id": "mine", "name": "Mine", "pos": Vector2(0.0, -38.0), "radius": 7.0, "owner": "player"})
		bot.setup({"id": "bot", "stats": {"speed": 6.6}, "moves": moves_bot}, 0, true, 320.0, Vector2(0.0, -12.0), 70.0)
		bot.officer_id = ""
		var sp: float = 6.6
		off.setup({"id": "off_" + kind_, "stats": {"speed": sp}, "moves": moves_off}, 1, false, 1000.0, Vector2(0.0, 28.0), 70.0)
		off.officer_id = "off_" + kind_
		battle.player = bot
		battle.fighters = [bot, off]
		off.opp = bot
		botctl.f = bot
		botctl.opponents = [off]
		botctl.rng.seed = seed_v + 11
		bot.lock_target = off
		bot.gauge = 0.0
		off.gauge = 30.0
		ai = OfficerAI.new()
		ai.log_on = true
		ai.setup(off, kind_, battle)
		# inert retinue
		for i in range(14):
			sim.add(1, off.pos + Vector2(rng.randf_range(-6.0, 6.0), rng.randf_range(2.0, 8.0)))
		prev_hp = off.hp
		if ally_mode:
			botctl.passive = true
			bot.pos = Vector2(0.0, -4.0)
			off.pos = Vector2(0.0, 30.0)
			# an allied duelist officer next to the player; the enemy officer is the one under test
			ally_off = MockFighter.new()
			ally_off.setup({"id": "ally", "stats": {"speed": 6.6}, "moves": moves_bot}, 0, false, 1000.0, Vector2(6.0, -4.0), 70.0)
			ally_off.officer_id = "ally_off"
			ally_off.opp = off
			battle.fighters.append(ally_off)
			ally_ai = OfficerAI.new()
			ally_ai.setup(ally_off, "duelist", battle)
			botctl.opponents = [off]
			for i in range(18):
				sim.add(1, Vector2(rng.randf_range(-20.0, 20.0), rng.randf_range(10.0, 22.0)))

	func in_arc(off_v: Vector2, dist: float, f: Vector2, h: Dictionary) -> bool:
		if dist < 0.01:
			return true
		var c: float = clampf(off_v.dot(f) / dist, -1.0, 1.0)
		return rad_to_deg(acos(c)) <= float(h.get("arc", 60.0))

	func in_shape(a: MockFighter, h: Dictionary, tp: Vector2, tr: float) -> bool:
		var shape: String = str(h.get("shape", "arc"))
		var rg: float = float(h.get("range", 2.5))
		var o: Vector2 = tp - a.pos
		var dist: float = o.length()
		var f: Vector2 = a.forward2()
		if shape == "circle":
			return tp.distance_to(a.pos + f * float(h.get("offset", 0.0))) <= rg + tr
		if shape == "line":
			var along: float = o.dot(f)
			var lat: float = absf(o.dot(f.orthogonal()))
			return along >= -tr and along <= rg + tr and lat <= float(h.get("width", 1.0)) * 0.5 + tr
		if shape == "ring":
			return dist <= rg + tr and dist >= float(h.get("inner", 0.0)) - tr
		if shape == "cone_far":
			if dist < float(h.get("from", 0.0)) - tr or dist > rg + tr:
				return false
			return in_arc(o, dist, f, h)
		if dist > rg + tr:
			return false
		return in_arc(o, dist, f, h)

	func resolve_hits(a: MockFighter, events: Array) -> void:
		for e in events:
			var ty: String = str(e["type"])
			if ty == "hit":
				var h: Dictionary = e["h"]
				for o in battle.fighters:
					if o.team != a.team and o.alive() and in_shape(a, h, o.pos, o.radius):
						var res: String = o.take_hit(h, a.pos, null)
						if res != "" and res != "block":
							a.add_gauge(4.0)
						if o == off and a == bot and (res == "hit" or res == "launch"):
							hits_on_off += 1
				for i in range(sim.pos.size()):
					if int(sim.active[i]) == 1 and int(sim.team_a[i]) != a.team:
						if in_shape(a, h, sim.pos[i], 0.4):
							sim.hp_a[i] = float(sim.hp_a[i]) - float(h.get("dmg", 0.0))
							if float(sim.hp_a[i]) <= 0.0:
								sim.active[i] = 0
								sim.kos += 1
			elif ty == "proj":
				var p: Dictionary = e["p"]
				var n: int = maxi(int(p.get("count", 1)), 1)
				var spread: float = float(p.get("spread", 0.0))
				var f: Vector2 = a.forward2()
				for i in range(n):
					var ang: float = 0.0
					if n > 1:
						ang = deg_to_rad(spread * (float(i) / float(n - 1) - 0.5))
					var dir: Vector2 = f.rotated(ang)
					projs.append({"pos": a.pos + f * 0.8, "dir": dir, "speed": float(p.get("speed", 20.0)), "life": float(p.get("life", 0.8)),
						"radius": float(p.get("radius", 0.5)), "dmg": float(p.get("dmg", 10.0)), "knock": float(p.get("knock", 3.0)),
						"launch": float(p.get("launch", 0.0)), "team": a.team, "src": a, "pierce": bool(p.get("pierce", false))})

	func step_projs(dt: float) -> void:
		var i := 0
		while i < projs.size():
			var p: Dictionary = projs[i]
			var np: Vector2 = (p["pos"] as Vector2) + (p["dir"] as Vector2) * float(p["speed"]) * dt
			p["pos"] = np
			p["life"] = float(p["life"]) - dt
			var dead := float(p["life"]) <= 0.0
			if not dead:
				for o in battle.fighters:
					if o.team != int(p["team"]) and o.alive() and o.pos.distance_to(np) <= float(p["radius"]) + o.radius:
						var h := {"dmg": p["dmg"], "knock": p["knock"], "launch": p["launch"], "stun": 0.4, "kind": "proj"}
						var res: String = o.take_hit(h, (p["src"] as MockFighter).pos, null)
						if res != "":
							(p["src"] as MockFighter).add_gauge(3.0)
						if not bool(p["pierce"]):
							dead = true
						break
			if dead:
				projs.remove_at(i)
			else:
				i += 1

	func step_soldiers(dt: float) -> void:
		var to_bot: Vector2 = (bot.pos - off.pos).normalized()
		for i in range(sim.pos.size()):
			if int(sim.active[i]) == 0:
				continue
			var p: Vector2 = sim.pos[i]
			if int(sim.team_a[i]) == 1 and not ally:
				var goal: Vector2 = off.pos + to_bot * (4.0 + float(i % 6)) + to_bot.orthogonal() * (float(i % 7) - 3.0) * 1.6
				var v: Vector2 = goal - p
				if v.length() > 0.5:
					p += v.normalized() * 2.5 * dt
			elif int(sim.team_a[i]) == 1 and ally:
				var v2: Vector2 = Vector2(0.0, -2.0) - p
				if v2.length() > 6.0:
					p += v2.normalized() * 1.6 * dt
			sim.pos[i] = Vector2(clampf(p.x, -69.0, 69.0), clampf(p.y, -69.0, 69.0))

	func process_logs() -> void:
		while call_i < sim.calls.size():
			var ce: Array = sim.calls[call_i]
			call_i += 1
			if str(ce[0]) == "call":
				call_ts.append(t)
		# officer attack bursts
		while log_i < off.rec_log.size():
			var e: Array = off.rec_log[log_i]
			log_i += 1
			var ty: String = str(e[1])
			var et: float = float(e[0])
			if ty == "start" and str(e[2]) != "MU" and str(e[2]) != "MF":
				off_atk += 1
				move_cnt[str(e[2])] = int(move_cnt.get(str(e[2]), 0)) + 1
				if last_end >= 0.0 and et - last_end < 0.2:
					run_len += 1
				else:
					if last_end >= 0.0:
						gaps.append(et - last_end)
					run_len = 1
				max_run = maxi(max_run, run_len)
			elif ty == "end" and str(e[2]) != "MU" and str(e[2]) != "MF":
				last_end = et
		# bot attacks: start of a burst opens a reaction test
		while botlog_i < bot.rec_log.size():
			var b: Array = bot.rec_log[botlog_i]
			botlog_i += 1
			var bt_: String = str(b[1])
			var btime: float = float(b[0])
			if bt_ == "end":
				bot_last_end = btime
			elif bt_ == "start":
				bot_starts.append(btime)
		# reaction delay: the AI logs each notice with the age of its picture; match it with the real start of the bot's attack
		while notice_i < ai.notice_log.size():
			var e2: Array = ai.notice_log[notice_i]
			notice_i += 1
			if int(e2[2]) == 1:
				choice_guard += 1
			elif int(e2[2]) == 2:
				choice_dodge += 1
			var seen_at: float = float(e2[0]) - float(e2[1]) + 0.03
			var t_start := -100.0
			var k := bot_starts.size() - 1
			while k >= 0:
				if float(bot_starts[k]) <= seen_at:
					t_start = float(bot_starts[k])
					break
				k -= 1
			if t_start > -50.0 and float(e2[0]) - t_start <= 1.0:
				delays.append(float(e2[0]) - t_start)
				if int(e2[2]) == 1:
					guard_delays.append(float(e2[3]) - t_start)
				elif int(e2[2]) == -1:
					miss_react += 1

	func step(dt: float) -> void:
		t += dt
		battle.time = t
		botctl.think(dt)
		ai.think(dt)
		if ally:
			if ally_off.alive():
				ally_ai.think(dt)
		for e in extra_ai:
			e.think(dt)
		var fl: Array = battle.fighters
		for i in range(fl.size()):
			var fo = fl[i]
			var ev: Array = fo.tick(dt)
			resolve_hits(fo, ev)
		step_projs(dt)
		step_soldiers(dt)
		if bot.hp <= 0.0 or bot.state == 8:
			bot.hp = bot.hp_max
			bot.state = 0
			bot.st_t = 0.0
			bot.moves.stop()
		if not off.alive():
			respawn_t += dt
			if respawn_t > 3.0:
				respawn_t = 0.0
				off.hp = off.hp_max
				off.state = 0
				off.st_t = 0.0
				off.pos = Vector2(0.0, 30.0)
				off.moves.stop()
				prev_hp = off.hp
		process_logs()
		collect(dt)

	func collect(dt: float) -> void:
		var d: float = off.pos.distance_to(bot.pos)
		tot += dt
		d_sum += d * dt
		d_sq += d * d * dt
		var bin := 6
		for k in range(6):
			if d < float(edges[k]):
				bin = k
				break
		hist[bin] = float(hist[bin]) + dt
		if contact_t < 0.0 and d < 6.0:
			contact_t = t
		if off.alive():
			alive_t += dt
			if kind == "guardian" and off.pos.distance_to(Vector2(0.0, 36.0)) > 18.5:
				leash_out_t += dt
			var ph: String = off.phase
			var free_ph: bool = ph == "idle" or ph == "run"
			if free_ph and (not off.guarding) and off.vel2().length() < 0.4:
				idle_t += dt
				idle_run += dt
				max_idle = maxf(max_idle, idle_run)
			else:
				idle_run = 0.0
			if off.guarding and not prev_guard:
				guard_onsets += 1
				blocks_at_ep = off.blocks
			if (not off.guarding) and prev_guard:
				if off.blocks > blocks_at_ep:
					guard_ep_ok += 1
			prev_guard = off.guarding
			if ai.mode == 6:
				var dh: float = off.hp - prev_hp
				if dh >= 0.0:
					heal_gain += dh
					heal_time += dt
			prev_hp = off.hp
		if ally:
			var ph2: String = ally_off.phase
			if (ph2 == "idle" or ph2 == "run") and (not ally_off.guarding) and ally_off.vel2().length() < 0.4:
				ally_idle_run += dt
				ally_max_idle = maxf(ally_max_idle, ally_idle_run)
			else:
				ally_idle_run = 0.0

	func report() -> Dictionary:
		var mean_d: float = d_sum / maxf(tot, 0.001)
		var sd: float = sqrt(maxf(0.0, d_sq / maxf(tot, 0.001) - mean_d * mean_d))
		var mins: float = tot / 60.0
		var dl_sum := 0.0
		var dl_min := 99.0
		var dl_max := 0.0
		for x in delays:
			dl_sum += float(x)
			dl_min = minf(dl_min, float(x))
			dl_max = maxf(dl_max, float(x))
		var gd_sum := 0.0
		for x in guard_delays:
			gd_sum += float(x)
		var min_gap := 99.0
		for g in gaps:
			min_gap = minf(min_gap, float(g))
		var shares: Array = []
		var mt: float = 0.0
		for x in ai.mode_time:
			mt += float(x)
		for x in ai.mode_time:
			shares.append(float(x) / maxf(mt, 0.001))
		var hist_pct: Array = []
		for x in hist:
			hist_pct.append(float(x) / maxf(tot, 0.001) * 100.0)
		return {"kind": kind, "diff": diff, "mins": mins, "atk_min": float(off_atk) / mins, "d_mean": mean_d, "d_sd": sd,
			"hist": hist_pct, "idle_pct": idle_t / maxf(alive_t, 0.001) * 100.0, "max_idle": max_idle,
			"guard_att": guard_onsets, "guard_ok": guard_ep_ok, "blocks": off.blocks,
			"dodge_att": off.dodge_n, "dodge_ok": off.dodge_saves, "react_n": delays.size(), "react_mean": dl_sum / maxf(float(delays.size()), 1.0),
			"react_min": dl_min, "react_max": dl_max, "react_miss": miss_react, "guard_delay": gd_sum / maxf(float(guard_delays.size()), 1.0), "guard_delay_n": guard_delays.size(),
			"bot_hits_min": float(bot.hits_taken) / mins, "bot_dmg_min": bot.dmg_taken / mins, "bot_hits": bot.hits_taken,
			"off_hits": off.hits_taken, "off_dmg": off.dmg_taken, "avoid": float(off.blocks + off.dodge_saves) / maxf(float(off.blocks + off.dodge_saves + off.hits_taken), 1.0), "retreats": ai.n_retreats, "musou": ai.n_musou, "musou_mock": off.musou_n,
			"calls": ai.n_calls, "shares": shares, "max_run": max_run, "min_gap": min_gap, "ai_max_consec": ai.max_consec,
			"unreach": off.unreach_presses, "deaths": off.deaths, "potions": botctl.potions, "bursts": ai.n_bursts,
			"heal_rate": heal_gain / maxf(heal_time, 0.001) / off.hp_max, "heal_time": heal_time, "ai_react_mean": ai.react_sum / maxf(float(ai.react_n), 1.0),
			"notice": ai.n_notice, "choice_guard": choice_guard, "choice_dodge": choice_dodge, "dodge_rate": float(off.dodge_n) / maxf(float(ai.n_notice), 1.0), "punish": ai.n_punish, "missed": ai.n_missed, "ai_guards": ai.n_guards, "ai_dodges": ai.n_dodges,
			"call_gap": min_call_gap(), "kos": sim.kos, "moves": move_cnt, "leash_out_pct": leash_out_t / maxf(alive_t, 0.001) * 100.0, "contact_t": contact_t, "decide_hz": float(ai.n_decide) / maxf(t, 0.001), "ally_max_idle": ally_max_idle, "ally_atk": ai_ally_atk(), "t": t}

	func min_call_gap() -> float:
		var g := 999.0
		for i in range(1, call_ts.size()):
			g = minf(g, float(call_ts[i]) - float(call_ts[i - 1]))
		return g

	func ai_ally_atk() -> int:
		if ally_ai != null:
			return ally_ai.n_attacks
		return 0


# ---------------------------------------------------------------- harness

var rows: Array = []
var fails := 0
var results: Array = []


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
			print("  ", str(r[1]).rpad(58), "yes" if r[2] else "NO", "  ", r[3])


func run_one(kind: String, diff: String, minutes: float, ally_mode: bool) -> Dictionary:
	var w := World.new()
	var seed_v: int = 1000 + KINDS.find(kind) * 17 + DIFFS.find(diff) * 101
	w.setup(kind, diff, hero_data("off_" + kind, moves_for(kind), 6.6)["moves"], scaled(deep(SWORD), 0.35), seed_v, ally_mode)
	var steps: int = int(minutes * 60.0 / DT)
	for i in range(steps):
		w.step(DT)
	return w.report()


func find(kind: String, diff: String) -> Dictionary:
	for r in results:
		if r["kind"] == kind and r["diff"] == diff:
			return r
	return {}


func f1(x: float) -> String:
	return "%.1f" % x


func f2(x: float) -> String:
	return "%.2f" % x


func print_main_table() -> void:
	print("")
	print("== per run: %.0f simulated minutes, dt=%.4f s ==" % [MINUTES, DT])
	print("kind       diff       atk/m  dist m (sd)   idle%  maxidle  guards ok/att  dodges ok/att  react s (n)    botHit/m botDmg/m retr mu call")
	for r in results:
		var line: String = str(r["kind"]).rpad(10) + " " + str(r["diff"]).rpad(9) + "  " + f1(r["atk_min"]).lpad(5) + "  " + (f1(r["d_mean"]) + " (" + f1(r["d_sd"]) + ")").rpad(12)
		line += "  " + f1(r["idle_pct"]).lpad(5) + "  " + f2(r["max_idle"]).lpad(6) + "   " + (str(r["guard_ok"]) + "/" + str(r["guard_att"])).rpad(12)
		line += "  " + (str(r["dodge_ok"]) + "/" + str(r["dodge_att"])).rpad(12) + "  " + (f2(r["react_mean"]) + " (" + str(r["react_n"]) + ")").rpad(12)
		line += "  " + f1(r["bot_hits_min"]).lpad(6) + "   " + f1(r["bot_dmg_min"]).lpad(6) + "  " + str(r["retreats"]).lpad(4) + " " + str(r["musou"]).lpad(3) + " " + str(r["calls"]).lpad(4)
		print(line)


func print_officer_table() -> void:
	print("")
	print("== officer side per run: hits taken per min, hp lost per min, deaths, share of incoming hits avoided by guard or dodge, bot potions, bursts per min, punish windows, missed reactions ==")
	for r in results:
		var line: String = str(r["kind"]).rpad(10) + " " + str(r["diff"]).rpad(9) + "  " + f1(float(r["off_hits"]) / float(r["mins"])).lpad(6) + "  " + f1(float(r["off_dmg"]) / float(r["mins"])).lpad(7)
		line += "  " + str(r["deaths"]).lpad(3) + "  " + f2(r["avoid"]).lpad(5) + "  " + str(r["potions"]).lpad(4) + "  " + f1(float(r["bursts"]) / float(r["mins"])).lpad(5) + "  " + str(r["punish"]).lpad(4) + "  " + str(r["missed"]).lpad(4)
		print(line)


func print_moves_table(diff: String) -> void:
	print("")
	print("== moves used at difficulty %s (starts per minute, top 6), first contact time ==" % diff)
	for k in KINDS:
		var r: Dictionary = find(k, diff)
		if r.is_empty():
			continue
		var mc: Dictionary = r["moves"]
		var ids: Array = []
		for id in mc:
			ids.append(str(id))
		var line: String = str(k).rpad(10)
		for n in range(mini(6, ids.size())):
			var bi := 0
			for j in range(ids.size()):
				if int(mc[ids[j]]) > int(mc[ids[bi]]):
					bi = j
			line += "  " + str(ids[bi]) + " " + f1(float(mc[ids[bi]]) / float(r["mins"]))
			ids.remove_at(bi)
		line += "     contact at " + f1(r["contact_t"]) + " s"
		print(line)


func print_hist_table(diff: String) -> void:
	print("")
	print("== distance histogram (percent of time) at difficulty %s: <2  2-4  4-6  6-8  8-12  12-20  >20 m ==" % diff)
	for k in KINDS:
		var r: Dictionary = find(k, diff)
		if r.is_empty():
			continue
		var line: String = str(k).rpad(10)
		for x in r["hist"]:
			line += f1(x).lpad(7)
		print(line)


func print_mode_table(diff: String) -> void:
	print("")
	print("== share of time in each mode (percent) at difficulty %s ==" % diff)
	var head: String = "".rpad(10)
	for n in OfficerAI.MODE_NAMES:
		head += str(n).substr(0, 6).lpad(7)
	print(head)
	for k in KINDS:
		var r: Dictionary = find(k, diff)
		if r.is_empty():
			continue
		var line: String = str(k).rpad(10)
		for x in r["shares"]:
			line += f1(float(x) * 100.0).lpad(7)
		print(line)


func avg_over_kinds(diff: String, key: String) -> float:
	var s := 0.0
	var n := 0
	for k in KINDS:
		var r: Dictionary = find(k, diff)
		if not r.is_empty():
			s += float(r[key])
			n += 1
	return s / maxf(float(n), 1.0)


func dodge_choice(kind: String) -> float:
	var a := 0.0
	var b := 0.0
	for r in results:
		if r["kind"] == kind:
			a += float(r["choice_dodge"])
			b += float(r["choice_dodge"]) + float(r["choice_guard"])
	return a / maxf(b, 1.0)


func print_signature() -> void:
	print("")
	print("== personality signature at normal difficulty ==")
	print("kind       atk/min  mean m  <3 m %   guard%  kite+reset+hold%  dodge choice  guard choice  retreats  calls  musou  punish")
	for k in KINDS:
		var r: Dictionary = find(k, "normal")
		if r.is_empty():
			continue
		var sh: Array = r["shares"]
		var near: float = float(r["hist"][0]) + float(r["hist"][1]) * 0.5
		var line: String = str(k).rpad(10) + " " + f1(r["atk_min"]).lpad(7) + "  " + f1(r["d_mean"]).lpad(6) + "  " + f1(near).lpad(6) + "  " + f1(float(sh[3]) * 100.0).lpad(6)
		line += "  " + f1((float(sh[8]) + float(sh[10]) + float(sh[11])) * 100.0).lpad(14) + "  " + f2(dodge_choice(k)).lpad(12) + "  " + f2(1.0 - dodge_choice(k)).lpad(12)
		line += "  " + str(r["retreats"]).lpad(8) + "  " + str(r["calls"]).lpad(5) + "  " + str(r["musou"]).lpad(5) + "  " + str(r["punish"]).lpad(6)
		print(line)


func rate(num: String, den: String, diff: String) -> float:
	var a := 0.0
	var b := 0.0
	for k in KINDS:
		var r: Dictionary = find(k, diff)
		if not r.is_empty():
			a += float(r[num])
			b += float(r[den])
	return a / maxf(b, 1.0)


func checks() -> void:
	var g := "safety"
	for r in results:
		var tag: String = str(r["kind"]) + "/" + str(r["diff"])
		ck(g, tag + " never idles more than 0.8 s", float(r["max_idle"]) <= 0.8, f2(r["max_idle"]) + " s")
		ck(g, tag + " at most 3 attacks in a row (mock log)", int(r["max_run"]) <= 3, "run " + str(r["max_run"]))
		ck(g, tag + " at most 3 attacks in a row (AI counter)", int(r["ai_max_consec"]) <= 3, "run " + str(r["ai_max_consec"]))
		ck(g, tag + " break between bursts >= 0.38 s", float(r["min_gap"]) >= 0.38, f2(r["min_gap"]) + " s")
		ck(g, tag + " no attack press at an unreachable opponent", int(r["unreach"]) == 0, str(r["unreach"]) + " presses")
		ck(g, tag + " fights (attacks per minute > 0.5)", float(r["atk_min"]) > 0.5 or str(r["kind"]) == "coward", f1(r["atk_min"]))
	g = "cost"
	for r in results:
		ck(g, str(r["kind"]) + "/" + str(r["diff"]) + " decides at 8 to 10.5 Hz", float(r["decide_hz"]) >= 8.0 and float(r["decide_hz"]) <= 10.5, f1(r["decide_hz"]) + " Hz")
	g = "reaction"
	var rmin_all := 99.0
	for r in results:
		if int(r["react_n"]) > 0:
			rmin_all = minf(rmin_all, float(r["react_min"]))
	ck(g, "no frame-perfect reaction: fastest answer >= 0.10 s", rmin_all >= 0.10, f2(rmin_all) + " s")
	var lo := {"easy": 0.50, "normal": 0.32, "hard": 0.20, "nightmare": 0.12}
	var hi := {"easy": 0.70, "normal": 0.48, "hard": 0.32, "nightmare": 0.20}
	for dname in DIFFS:
		var n := 0
		var s := 0.0
		for k in KINDS:
			var r: Dictionary = find(k, dname)
			if not r.is_empty() and int(r["react_n"]) > 0:
				s += float(r["react_mean"]) * float(r["react_n"])
				n += int(r["react_n"])
		if n > 0:
			var m: float = s / float(n)
			ck(g, dname + ": mean measured reaction in band (n=" + str(n) + ")", m >= float(lo[dname]) - 0.02 and m <= float(hi[dname]) + 0.12, f2(m) + " s, band " + f2(lo[dname]) + " to " + f2(hi[dname]) + " plus frame and motor delay")
	g = "difficulty"
	var e_atk: float = avg_over_kinds("easy", "atk_min")
	var n_atk: float = avg_over_kinds("nightmare", "atk_min")
	ck(g, "nightmare attacks more often than easy (>= 1.5x)", n_atk >= 1.5 * e_atk, f1(n_atk) + " vs " + f1(e_atk) + " per minute")
	var e_re: float = avg_over_kinds("easy", "react_mean")
	var n_re: float = avg_over_kinds("nightmare", "react_mean")
	ck(g, "nightmare reacts faster than easy (<= half the delay)", n_re <= 0.5 * e_re, f2(n_re) + " vs " + f2(e_re) + " s")
	var e_av: float = avg_over_kinds("easy", "avoid")
	var n_av: float = avg_over_kinds("nightmare", "avoid")
	ck(g, "nightmare avoids more of the bot's hits by guard or dodge", n_av >= e_av + 0.02, f2(n_av) + " vs " + f2(e_av) + " share of incoming hits")
	var e_dd: float = avg_over_kinds("easy", "dodge_att")
	var n_dd: float = avg_over_kinds("nightmare", "dodge_att")
	ck(g, "nightmare dodges more often", n_dd >= 2.0 * e_dd, f1(n_dd) + " vs " + f1(e_dd) + " dodges per run")
	var e_h: float = avg_over_kinds("easy", "bot_hits_min")
	var n_h: float = avg_over_kinds("nightmare", "bot_hits_min")
	ck(g, "nightmare hits the bot more often than easy (>= 1.4x)", n_h >= 1.4 * e_h, f1(n_h) + " vs " + f1(e_h) + " hits per minute")
	var e_ms: float = rate("react_miss", "react_n", "easy")
	var n_ms: float = rate("react_miss", "react_n", "nightmare")
	ck(g, "nightmare misses fewer of the bot's attacks (no answer within 1 s)", n_ms <= e_ms, f2(n_ms) + " vs " + f2(e_ms) + " misses per answer")
	g = "personality"
	var d := "normal"
	var duel: Dictionary = find("duelist", d)
	var chg: Dictionary = find("charger", d)
	var grd: Dictionary = find("guardian", d)
	var rng_: Dictionary = find("ranger", d)
	var tac: Dictionary = find("tactician", d)
	var cow: Dictionary = find("coward", d)
	if not (duel.is_empty() or chg.is_empty() or grd.is_empty() or rng_.is_empty() or tac.is_empty() or cow.is_empty()):
		ck(g, "ranger keeps the longest distance (mean > 7 m)", float(rng_["d_mean"]) > 7.0, f1(rng_["d_mean"]) + " m")
		ck(g, "charger stays closest (mean < 4 m)", float(chg["d_mean"]) < 4.0, f1(chg["d_mean"]) + " m")
		ck(g, "charger attacks most often", float(chg["atk_min"]) >= float(duel["atk_min"]) and float(chg["atk_min"]) >= float(grd["atk_min"]), f1(chg["atk_min"]) + "/min")
		ck(g, "guardian guards most (attempts)", int(grd["guard_att"]) >= int(chg["guard_att"]) * 2 and int(grd["guard_att"]) >= int(duel["guard_att"]), str(grd["guard_att"]) + " vs charger " + str(chg["guard_att"]))
		var dc_c: float = dodge_choice("coward")
		var dc_d: float = dodge_choice("duelist")
		var dc_g: float = dodge_choice("guardian")
		ck(g, "coward prefers dodging over guarding more than the duelist (all difficulties)", dc_c >= dc_d + 0.08, f2(dc_c) + " vs duelist " + f2(dc_d))
		ck(g, "guardian prefers guarding: dodge share below the duelist's", dc_g <= dc_d - 0.08, f2(dc_g) + " vs duelist " + f2(dc_d))
		ck(g, "coward retreats to heal", int(cow["retreats"]) >= 1, str(cow["retreats"]))
		ck(g, "coward calls help", int(cow["calls"]) >= 1, str(cow["calls"]))
		ck(g, "tactician calls troops", int(tac["calls"]) >= 1, str(tac["calls"]))
		ck(g, "troop calls keep the 20 s cool down", float(tac["call_gap"]) >= 19.9 and float(grd["call_gap"]) >= 19.9 and float(cow["call_gap"]) >= 19.9, f1(minf(float(tac["call_gap"]), minf(float(grd["call_gap"]), float(cow["call_gap"])))) + " s")
		ck(g, "guardian calls troops", int(grd["calls"]) >= 1, str(grd["calls"]))
		ck(g, "duelist holds the edge of its reach: >= 40 percent of the time at 2 to 4 m", float(duel["hist"][1]) >= 40.0, f1(duel["hist"][1]) + " percent")
		ck(g, "ranger fires: more attacks than the coward", float(rng_["atk_min"]) > float(cow["atk_min"]), f1(rng_["atk_min"]))
		ck(g, "guardian stays on its leash (< 6 percent of the time outside)", float(grd["leash_out_pct"]) < 6.0, f1(grd["leash_out_pct"]) + " percent")
		var cm: Dictionary = chg["moves"]
		var dm: Dictionary = duel["moves"]
		var c_h1: float = float(cm.get("H1", 0)) / maxf(float(chg["atk_min"]) * float(chg["mins"]), 1.0)
		var d_h1: float = float(dm.get("H1", 0)) / maxf(float(duel["atk_min"]) * float(duel["mins"]), 1.0)
		ck(g, "charger uses its armored lunge move (H1) more than the duelist", c_h1 > d_h1 + 0.05, f2(c_h1) + " vs " + f2(d_h1) + " of its attacks")
	g = "heal"
	for r in results:
		if int(r["retreats"]) > 0 and float(r["heal_time"]) > 4.0:
			ck(g, str(r["kind"]) + "/" + str(r["diff"]) + " heals 2.5 percent of hp_max per second", absf(float(r["heal_rate"]) - 0.025) < 0.004, f2(float(r["heal_rate"]) * 100.0) + " percent per second over " + f1(r["heal_time"]) + " s")
	g = "musou"
	var mu_total := 0
	var mu_mock := 0
	for r in results:
		mu_total += int(r["musou"])
		mu_mock += int(r["musou_mock"])
	ck(g, "officers cast musou in the runs", mu_total >= 1, str(mu_total) + " casts")
	ck(g, "every AI musou press is a cast in the mock (one may be lost to a hit)", mu_mock <= mu_total and mu_mock * 10 >= mu_total * 9, str(mu_total) + " presses, " + str(mu_mock) + " casts")


## Two opposing fighters near one officer: it must rotate the target and attack both.
func scenario_rotate() -> Dictionary:
	var w := World.new()
	w.setup("duelist", "normal", moves_for("duelist"), scaled(deep(SWORD), 0.35), 4242, false)
	var dummy := MockFighter.new()
	dummy.setup({"id": "dummy", "stats": {"speed": 6.6}, "moves": scaled(deep(SWORD), 0.35)}, 0, false, 4000.0, Vector2(4.0, 20.0), 70.0)
	dummy.officer_id = "dummy_officer"
	w.battle.fighters.append(dummy)
	w.off.pos = Vector2(0.0, 20.0)
	w.bot.pos = Vector2(-4.0, 20.0)
	w.bot.hp = 4000.0
	w.bot.hp_max = 4000.0
	w.botctl.stand = true
	var hit_a := 0
	var hit_b := 0
	var h0: int = dummy.hits_taken
	for i in range(int(90.0 / DT)):
		w.step(DT)
	hit_a = w.bot.hits_taken
	hit_b = dummy.hits_taken - h0
	return {"retarget": w.ai.n_retarget, "hits_bot": hit_a, "hits_dummy": hit_b}


## Six officers in one battle: their decision ticks must be spread over the 9 Hz period.
func scenario_stagger() -> Dictionary:
	var battle := MockBattle.new()
	var sim := MockSim.new()
	var nav := MockNav.new()
	var dirc := MockDirector.new()
	battle.sim = sim
	battle.nav = nav
	battle.director = dirc
	var bot := MockFighter.new()
	bot.setup({"id": "bot", "stats": {"speed": 6.6}, "moves": deep(SWORD)}, 0, true, 300.0, Vector2(0.0, -10.0), 70.0)
	battle.player = bot
	battle.fighters.append(bot)
	var ais: Array = []
	var offs: Array = []
	for i in range(6):
		var o := MockFighter.new()
		o.setup({"id": "o" + str(i), "stats": {"speed": 6.6}, "moves": moves_for(KINDS[i])}, 1, false, 1000.0, Vector2(float(i) * 4.0 - 10.0, 25.0), 70.0)
		o.officer_id = "o" + str(i)
		battle.fighters.append(o)
		offs.append(o)
	for i in range(6):
		var ai := OfficerAI.new()
		ai.setup(offs[i], KINDS[i], battle)
		ais.append(ai)
	var first: Array = [-1.0, -1.0, -1.0, -1.0, -1.0, -1.0]
	for f in range(40):
		for i in range(6):
			ais[i].think(DT)
			if first[i] < 0.0 and ais[i].n_decide >= 1:
				first[i] = ais[i].clock()
		for o in battle.fighters:
			o.tick(DT)
	var lo := 99.0
	var hi := 0.0
	var same_frame := 0
	for i in range(6):
		lo = minf(lo, float(first[i]))
		hi = maxf(hi, float(first[i]))
		for j in range(i + 1, 6):
			if absf(float(first[i]) - float(first[j])) < 0.001:
				same_frame += 1
	return {"spread": hi - lo, "same_frame": same_frame}


## Orders from the Director: retreat, hold, escort, attack.
func scenario_orders() -> Dictionary:
	var out: Dictionary = {}
	# hold: stays within the circle (7 m) around the point although the bot comes to it
	var w := World.new()
	w.setup("duelist", "normal", moves_for("duelist"), scaled(deep(SWORD), 0.35), 777, false)
	w.off.pos = Vector2(20.0, 20.0)
	w.ai.order("hold", {"pos": Vector2(20.0, 20.0), "radius": 7.0, "time": 40.0})
	var far := 0.0
	for i in range(int(40.0 / DT)):
		w.step(DT)
		far = maxf(far, w.off.pos.distance_to(Vector2(20.0, 20.0)))
	out["hold_max"] = far
	out["hold_atk"] = w.off_atk
	# retreat: runs to the point and heals there
	var w2 := World.new()
	w2.setup("charger", "normal", moves_for("charger"), scaled(deep(SWORD), 0.35), 778, false)
	w2.off.hp = 400.0
	w2.botctl.stand = true
	w2.ai.order("retreat", {"pos": Vector2(-30.0, 30.0), "radius": 5.0, "time": 30.0})
	for i in range(int(30.0 / DT)):
		w2.step(DT)
	out["retreat_dist"] = w2.off.pos.distance_to(Vector2(-30.0, 30.0))
	out["retreat_hp"] = w2.off.hp
	# attack: the named fighter is attacked although another one is nearer
	var w3 := World.new()
	w3.setup("duelist", "normal", moves_for("duelist"), scaled(deep(SWORD), 0.35), 779, false)
	var near := MockFighter.new()
	near.setup({"id": "near", "stats": {"speed": 6.6}, "moves": scaled(deep(SWORD), 0.35)}, 0, false, 4000.0, Vector2(2.0, 24.0), 70.0)
	near.officer_id = "near_officer"
	w3.battle.fighters.append(near)
	w3.off.pos = Vector2(0.0, 28.0)
	w3.bot.pos = Vector2(0.0, 8.0)
	w3.botctl.stand = true
	w3.ai.order("attack", {"target": w3.bot, "time": 30.0})
	for i in range(int(30.0 / DT)):
		w3.step(DT)
	out["attack_bot"] = w3.bot.hits_taken
	out["attack_near"] = near.hits_taken
	# escort: stays near the escorted fighter
	var w4 := World.new()
	w4.setup("guardian", "normal", moves_for("guardian"), scaled(deep(SWORD), 0.35), 780, false)
	w4.off.pos = Vector2(0.0, 28.0)
	w4.botctl.stand = false
	w4.botctl.passive = true
	w4.ai.order("escort", {"target": w4.bot, "radius": 8.0, "time": 40.0})
	var esc_far := 0.0
	for i in range(int(40.0 / DT)):
		w4.step(DT)
		if i > int(12.0 / DT):
			esc_far = maxf(esc_far, w4.off.pos.distance_to(w4.bot.pos))
	out["escort_max"] = esc_far
	return out


func run() -> int:
	for k in KINDS:
		if ONLY_KIND != "" and ONLY_KIND != k:
			continue
		for df in DIFFS:
			if ONLY_DIFF != "" and ONLY_DIFF != df:
				continue
			var r: Dictionary = run_one(k, df, MINUTES, false)
			results.append(r)
			print("done ", k, " ", df)
	print_main_table()
	print_officer_table()
	print_signature()
	print_moves_table("normal")
	print_moves_table("nightmare")
	print_hist_table("normal")
	print_hist_table("nightmare")
	print_mode_table("normal")
	print_mode_table("nightmare")
	checks()
	# allied officer scenario (smoke): duelist ally with the player, enemy officer and soldiers
	var ar: Dictionary = run_one("charger", "normal", ALLY_MINUTES, true)
	print("")
	print("== ally scenario (%.0f min): allied duelist next to a passive player, enemy charger + 18 soldiers ==" % ALLY_MINUTES)
	print("ally attacks ", ar["ally_atk"], "  soldier kos ", ar["kos"], "  ally max idle ", f2(ar["ally_max_idle"]), " s")
	ck("ally", "allied officer attacks", int(ar["ally_atk"]) > 10, str(ar["ally_atk"]))
	ck("ally", "allied officer never idles more than 0.8 s", float(ar["ally_max_idle"]) <= 0.8, f2(ar["ally_max_idle"]))
	ck("ally", "allied officer fights the enemy officer", int(ar["off_hits"]) >= 5, str(ar["off_hits"]) + " hits on the enemy officer, " + str(ar["kos"]) + " soldiers down")
	var rot: Dictionary = scenario_rotate()
	print("")
	print("== rotation scenario (90 s, duelist normal, two opposing fighters 4 m apart) ==")
	print("target changes ", rot["retarget"], "  hits on the bot ", rot["hits_bot"], "  hits on the second fighter ", rot["hits_dummy"])
	ck("rotate", "changes target at least 8 times in 90 s", int(rot["retarget"]) >= 8, str(rot["retarget"]))
	ck("rotate", "attacks both opponents", int(rot["hits_bot"]) >= 3 and int(rot["hits_dummy"]) >= 3, str(rot["hits_bot"]) + " and " + str(rot["hits_dummy"]) + " hits")
	var ord: Dictionary = scenario_orders()
	print("")
	print("== orders: hold max distance ", f1(ord["hold_max"]), " m (circle 7), hold attacks ", ord["hold_atk"], "; retreat ends ", f1(ord["retreat_dist"]), " m from its point with hp ", f1(ord["retreat_hp"]),
		"; attack order hits on the named fighter ", ord["attack_bot"], " and on the nearer one ", ord["attack_near"], "; escort max distance ", f1(ord["escort_max"]), " m ==")
	ck("orders", "hold keeps the officer in its circle (<= 7 m + 3 m of knock back)", float(ord["hold_max"]) <= 10.0, f1(ord["hold_max"]) + " m")
	ck("orders", "retreat order: arrives (<= 4 m) and heals", float(ord["retreat_dist"]) <= 4.0 and float(ord["retreat_hp"]) > 450.0, f1(ord["retreat_dist"]) + " m, hp " + f1(ord["retreat_hp"]))
	ck("orders", "attack order: the named fighter is attacked, not the nearer one", int(ord["attack_bot"]) >= 3 and int(ord["attack_bot"]) > int(ord["attack_near"]), str(ord["attack_bot"]) + " vs " + str(ord["attack_near"]))
	ck("orders", "escort order: stays within 14 m of the escorted fighter", float(ord["escort_max"]) <= 14.0, f1(ord["escort_max"]) + " m")
	var stg: Dictionary = scenario_stagger()
	print("")
	print("== stagger: first decision of six officers spread over ", f2(stg["spread"]), " s, ", stg["same_frame"], " pairs in the same frame ==")
	ck("rotate", "decision ticks of six officers are staggered", float(stg["spread"]) >= 0.07 and int(stg["same_frame"]) <= 1, f2(stg["spread"]) + " s")
	for g in ["safety", "cost", "reaction", "difficulty", "personality", "heal", "musou", "ally", "rotate", "orders"]:
		table(g)
	print("")
	print("checks: %d  failed: %d" % [rows.size(), fails])
	return fails


func _init() -> void:
	pass

class_name MoveSet
extends RefCounted
## Combo state machine for JSON moves (ARCHITECTURE 4.1). Replaces combo.gd. No scene access.
## It plays one move at a time, queues the next press, cancels at the cancel time, loops MU and chains MU -> MF.
## Events returned by start() and advance() are Dictionaries with "type": hit, fx, sfx, proj, end, chain, telegraph.

const MU_MIN := 1.0          # shortest musou cast in seconds
const CHAIN_HOLD := 0.10     # AI hold when a combo continues (seconds, before tele_scale)
const HOLD_LIGHT := 0.30
const HOLD_HEAVY := 0.45
const HOLD_MUSOU := 0.60

var moves := {}              # id -> normalized move (read only for others)
var cur := ""                # id of the running move, "" when idle
var t := 0.0                 # time in the running move, in move seconds
var queued := ""             # "light" or "heavy": the next press, used at the cancel time
var time_scale := 1.0        # move speed (weapon tier, skills)
var mu_hold := false         # musou key is held
var mu_time := 0.0           # real seconds since MU started
var loops := 0                # MU loop passes since MU started
var mu_loop_cap := 0         # > 0: the cast ends with the finisher after this many loop passes (boss phase `mu_loops`)
var allowed := {}            # non-empty: only these move ids can be reached by presses and chains (boss phase `moves`)
var finishing := false       # MF is running (the musou ends)
var starts := 0              # counts started moves, so callers can tell a start from a queued press
var tele_scale := 0.0        # AI wind-up hold factor; 0 = no hold (the player)
var heavy_held := false      # the heavy key is held (set by the Fighter; only the player ever holds)
var charging := false        # a move with `charge` waits at charge.t while the heavy key is held
var charge_h := 0.0          # seconds held so far
var charge_stage := 0        # number of charge stages reached
var hold_left := 0.0         # seconds of wind-up hold left; t stays at 0 while it runs
var _pending: Array = []     # events of t = 0, sent when the hold ends
var _trail := {"on": false, "style": "blade", "color": "", "entry": {}}

## Normalizes hero.moves. Call once. The hero dictionary is not changed.
func setup(hero: Dictionary) -> void:
	moves.clear()
	cur = ""
	var src: Dictionary = hero.get("moves", {})
	for id in src:
		moves[str(id)] = _normalize(str(id), src[id])

func has(id: String) -> bool:
	return moves.has(id)

func busy() -> bool:
	return cur != ""

func move(id: String) -> Dictionary:
	return moves.get(id, {})

func _armor_level(v: Variant) -> int:
	if v is bool:
		return 1 if v else 0
	return clampi(int(v), 0, 2)

## `charge` of a move (hold the heavy key): {t, stages[], moves[], walk, armor_stage, fx[]} or {}.
func _norm_charge(c: Variant) -> Dictionary:
	if not (c is Dictionary) or (c as Dictionary).is_empty():
		return {}
	var stages: Array = []
	for v in c.get("stages", []):
		stages.append(float(v))
	var ids: Array = []
	for v in c.get("moves", []):
		ids.append(str(v))
	return {"t": float(c.get("t", 0.3)), "stages": stages, "moves": ids, "walk": float(c.get("walk", 2.0)),
		"armor_stage": int(c.get("armor_stage", 99)), "fx": c.get("fx", [])}

## [t0, t1] window of a move field, or [] when the field is missing or wrong.
func _window(v: Variant) -> Array:
	if v is Array and (v as Array).size() == 2 and float(v[1]) > float(v[0]):
		return [float(v[0]), float(v[1])]
	return []

## lunge_t: one window [t0, t1] or a list of windows [[t0, t1], ...] -> a list of windows.
func _windows(v: Variant) -> Array:
	var out: Array = []
	if v is Array and (v as Array).size() > 0:
		if v[0] is Array:
			for w in v:
				var one := _window(w)
				if not one.is_empty():
					out.append(one)
		else:
			var one2 := _window(v)
			if not one2.is_empty():
				out.append(one2)
	return out

## lunge_path: [[t0, t1, speed m/s], ...] (signed: negative = backward) -> list of [t0, t1, speed].
func _segments(v: Variant) -> Array:
	var out: Array = []
	if v is Array:
		for s in v:
			if s is Array and (s as Array).size() >= 3 and float(s[1]) > float(s[0]):
				out.append([float(s[0]), float(s[1]), float(s[2])])
	return out

## Copies of the entries with a float `t` (a missing t is 0), so that every later read can trust the key.
func _with_t(v: Variant) -> Array:
	var out: Array = []
	if v is Array:
		for e in v:
			if e is Dictionary:
				var c: Dictionary = (e as Dictionary).duplicate()
				c["t"] = float(c.get("t", 0.0))
				out.append(c)
	return out

func _by_t(arr: Array) -> Array:
	var out: Array = []
	for e in arr:
		var i := out.size()
		while i > 0 and float(out[i - 1].get("t", 0.0)) > float(e.get("t", 0.0)):
			i -= 1
		out.insert(i, e)
	return out

func _normalize(id: String, m: Dictionary) -> Dictionary:
	var dur := float(m.get("dur", 0.5))
	var out := {"id": id, "name": str(m.get("name", id)), "dur": dur, "cancel": float(m.get("cancel", dur * 0.6)),
		"light": str(m.get("light", "")), "heavy": str(m.get("heavy", "")), "lunge": float(m.get("lunge", 0.0)),
		"armor": _armor_level(m.get("armor", false)), "turn": bool(m.get("turn", false)), "steer": bool(m.get("steer", false)),
		"hang": float(m.get("hang", 0.0)), "dive": float(m.get("dive", 0.0)),
		"end_on_land": bool(m.get("end_on_land", id == "JL")), "tele": float(m.get("tele", -1.0)),
		"has_loop": false, "loop_start": 0.0, "loop_end": 0.0, "charge": _norm_charge(m.get("charge", {})),
			"lunge_t": _windows(m.get("lunge_t", [])), "lunge_path": _segments(m.get("lunge_path", [])), "lunge_yaw": float(m.get("lunge_yaw", 0.0)),
			"invuln": _window(m.get("invuln", [])), "armor_win": _window(m.get("armor_win", [])),
			"freeze": _with_t(m.get("freeze", []))}
	var loop: Array = m.get("loop", [])
	if loop.size() == 2 and float(loop[1]) > float(loop[0]):
		out["has_loop"] = true
		out["loop_start"] = float(loop[0])
		out["loop_end"] = float(loop[1])
	var hits: Array = []
	for raw in m.get("hits", []):
		var h: Dictionary = raw.duplicate()
		h["t"] = float(h.get("t", 0.0))
		for k in ["shape", "range", "arc", "offset", "width", "inner", "from", "dmg", "knock", "launch", "stun", "stop", "break", "shake", "punch"]:
			if not h.has(k):
				h[k] = _hit_default(k)
		h["ground"] = bool(h.get("ground", false))
		hits.append(h)
	out["hits"] = _by_t(hits)
	out["fx"] = _by_t(_with_t(m.get("fx", [])))
	out["sfx"] = _by_t(_with_t(m.get("sfx", [])))
	out["proj"] = _by_t(_with_t(m.get("projectiles", [])))
	out["freeze"] = _by_t(out["freeze"])
	out["keys"] = m.get("keys", [])
	var n: int = out["hits"].size()
	var first := float(out["hits"][0]["t"]) if n > 0 else dur
	var last := float(out["hits"][n - 1]["t"]) if n > 0 else 0.0
	for pr in out["proj"]:          # a projectile is a strike too: a throw-only move has a wind-up and a recovery
		first = minf(first, float(pr["t"]))
		last = maxf(last, float(pr["t"]))
	out["first_hit"] = first
	out["last_hit"] = last
	return out

func _hit_default(k: String) -> Variant:
	match k:
		"shape":
			return "arc"
		"range":
			return 2.5
		"arc":
			return 60.0
		"dmg":
			return 10.0
		"knock":
			return 3.0
		"stun":
			return 0.4
		"stop":
			return 0.03
		"width":
			return 1.0
	return 0.0

## Summary of a move for the AI and for tests (move seconds, metres, base damage).
func info(id: String) -> Dictionary:
	if not moves.has(id):
		return {}
	var m: Dictionary = moves[id]
	var reach := 0.0
	var dmg := 0.0
	var launch := 0.0
	var gbreak := false
	var heavy := id.begins_with("H") or id == "MU" or id == "MF"
	for h in m["hits"]:
		var r: float = h["range"]
		if h["shape"] == "circle":
			r += absf(float(h["offset"]))
		reach = maxf(reach, r)
		dmg += float(h["dmg"])
		launch = maxf(launch, float(h["launch"]))
		if float(h["break"]) >= 20.0:
			gbreak = true
		if float(h["dmg"]) >= 30.0:
			heavy = true
	return {"dur": m["dur"], "cancel": m["cancel"], "first_hit": m["first_hit"], "last_hit": m["last_hit"], "reach": reach, "dmg": dmg,
		"hits": m["hits"].size(), "heavy": heavy, "armor": m["armor"], "lunge": m["lunge"], "gbreak": gbreak, "launch": launch,
		"proj": m["proj"].size() > 0, "dist": _lunge_dist(m)}

## Metres of the lunge of a normalized move (net distance along the facing, absolute).
func _lunge_dist(m: Dictionary) -> float:
	var path: Array = m["lunge_path"]
	if not path.is_empty():
		var d := 0.0
		for s in path:
			d += float(s[2]) * (float(s[1]) - float(s[0]))
		return absf(d)
	var wins: Array = m["lunge_t"]
	if not wins.is_empty():
		var secs := 0.0
		for w in wins:
			secs += float(w[1]) - float(w[0])
		return absf(float(m["lunge"])) * secs
	return absf(float(m["lunge"])) * float(m["last_hit"])

func last_hit_t() -> float:
	return float(moves[cur]["last_hit"]) if cur != "" else 0.0

## True after the last hit of the running move (recovery): the fighter may jump, guard or dodge out of it.
func in_recovery() -> bool:
	return cur != "" and t >= float(moves[cur]["last_hit"]) and hold_left <= 0.0

## Move seconds divided by the speed: real seconds until the running move ends.
func time_left() -> float:
	if cur == "":
		return 0.0
	return hold_left + maxf(0.0, float(moves[cur]["dur"]) - t) / maxf(time_scale, 0.05)

## Id of the move that a light or heavy press would start after the running one (cancel chain), "" if none.
func next_id(kind: String) -> String:
	var id := "L1" if kind == "light" else "H1"
	if cur != "":
		id = str(moves[cur].get(kind, ""))
	return id if (id == "" or is_allowed(id)) else ""

## Boss phases: when `allowed` is not empty, presses and combo chains only reach these move ids (start() and play_move() ignore it).
func is_allowed(id: String) -> bool:
	return allowed.is_empty() or allowed.has(id)

func hold_for(id: String, chain: bool) -> float:
	if tele_scale <= 0.0 or not moves.has(id):
		return 0.0
	var m: Dictionary = moves[id]
	var base := HOLD_LIGHT
	if id == "MU" or id == "MF":
		base = HOLD_MUSOU
	elif float(m["tele"]) >= 0.0:
		base = float(m["tele"])
	elif info(id)["heavy"]:
		base = HOLD_HEAVY
	if chain:
		base = minf(base, CHAIN_HOLD)
	return base * tele_scale

## Light or heavy press on the ground: starts L1 / H1 when idle, else queues for the cancel time.
func press(kind: String) -> Array:
	if cur == "":
		var id := "L1" if kind == "light" else "H1"
		return start(id, hold_for(id, false)) if (moves.has(id) and is_allowed(id)) else []
	if cur != "MU" and cur != "MF":
		queued = kind
	return []

## Attack from the air: a slash (light) or a falling slam (heavy).
func press_air(kind: String) -> Array:
	if cur == "JH" or cur == "MU" or cur == "MF" or (cur == "JL" and kind == "light"):
		return []
	var id := "JL" if kind == "light" else "JH"
	return start(id) if moves.has(id) else []

## Starts a move at t = 0. With hold > 0 the pose stays at the first key for that time (AI wind-up) and the events
## of t = 0 wait until it ends. Returns the events that are due now.
func start(id: String, hold := 0.0) -> Array:
	var out: Array = []
	if not moves.has(id):
		return out
	cur = id
	t = 0.0
	queued = ""
	starts += 1
	finishing = id == "MF"
	if id == "MU":
		mu_time = 0.0
		mu_hold = true
		loops = 0
	hold_left = maxf(hold, 0.0)
	_pending = []
	charging = false
	charge_h = 0.0
	charge_stage = 0
	if hold_left > 0.0:
		_scan(moves[id], -1.0, 0.0, _pending)
		out.append({"type": "telegraph", "move": id, "time": hold_left})
	else:
		_scan(moves[id], -1.0, 0.0, out)
	return out

func musou_begin(hold := 0.0) -> Array:
	return start("MU", hold) if moves.has("MU") else []

## The key was released: the cast ends with the finisher (after the minimum time).
func musou_release() -> void:
	mu_hold = false

## Ends the loop now and plays the finisher. Returns the events of its first instant.
func finish_musou() -> Array:
	var out: Array = []
	if cur != "MU":
		return out
	out.append({"type": "chain", "from": "MU", "move": "MF"})
	if moves.has("MF"):
		out.append_array(start("MF", hold_for("MF", true)))
	else:
		out.append({"type": "end", "move": "MU"})
		stop()
	return out

func stop() -> void:
	cur = ""
	queued = ""
	t = 0.0
	hold_left = 0.0
	_pending = []
	finishing = false
	charging = false
	charge_h = 0.0
	charge_stage = 0

## Moves time forward. Returns the events of this step.
func advance(dt: float) -> Array:
	var out: Array = []
	if cur == "":
		return out
	if hold_left > 0.0:
		hold_left -= dt
		if hold_left > 0.0:
			return out
		out.append_array(_pending)
		_pending = []
		hold_left = 0.0
		return out
	var m: Dictionary = moves[cur]
	var t0 := t
	var step_t := dt * time_scale
	var ch: Dictionary = m["charge"]
	if not ch.is_empty():
		if charging:
			return _charge_hold(ch, dt)
		var tc := float(ch["t"])
		if heavy_held and t < tc and t + step_t >= tc:      # the heavy key is still down at charge.t: the pose holds
			step_t = tc - t
			charging = true
			charge_h = 0.0
			charge_stage = 0
	t += step_t
	if m["has_loop"] and not finishing:
		mu_time += dt
		if not mu_hold and mu_time >= MU_MIN:
			_scan(m, t0, minf(t, float(m["loop_end"])), out)
			out.append_array(finish_musou())
			return out
		var t1: float = m["loop_end"]
		if t >= t1:
			_scan(m, t0, t1, out)
			loops += 1
			if mu_loop_cap > 0 and loops >= mu_loop_cap:      # boss phase `mu_loops`: the cast ends with the finisher after n loops
				out.append_array(finish_musou())
				return out
			t -= t1 - float(m["loop_start"])
			t0 = float(m["loop_start"])
			_scan(m, t0, t, out)
		else:
			_scan(m, t0, t, out)
	else:
		_scan(m, t0, t, out)
	if queued != "" and t >= float(m["cancel"]):
		var nxt: String = str(m.get(queued, ""))
		queued = ""
		if nxt != "" and moves.has(nxt) and is_allowed(nxt):
			out.append({"type": "chain", "from": cur, "move": nxt})
			out.append_array(start(nxt, hold_for(nxt, true)))
			return out
	if t >= float(m["dur"]) and not m["has_loop"]:
		if cur == "MU" and moves.has("MF"):      # every musou cast ends with the finisher, also without a loop
			out.append_array(finish_musou())
			return out
		out.append({"type": "end", "move": cur})
		stop()
	return out

## One step of a held charge: counts the time, plays the stage fx once, and on release starts the move of the stage reached
## (stage 0: the move simply goes on from charge.t).
func _charge_hold(ch: Dictionary, dt: float) -> Array:
	var out: Array = []
	if heavy_held:
		charge_h += dt
		var n := 0
		for s in ch["stages"]:
			if charge_h >= float(s):
				n += 1
		while charge_stage < n:
			charge_stage += 1
			for e in ch["fx"]:
				if int(e.get("stage", 1)) == charge_stage:
					out.append({"type": "fx", "e": e})
					if e.get("sfx") is Dictionary:
						out.append({"type": "sfx", "e": e["sfx"]})
		return out
	charging = false
	if charge_stage >= 1:
		var ids: Array = ch["moves"]
		if ids.size() > 0:
			var nid: String = ids[mini(charge_stage, ids.size()) - 1]
			if moves.has(nid):
				out.append({"type": "chain", "from": cur, "move": nid})
				out.append_array(start(nid))
	return out

## Events with t0 < time <= t1 in this move. Hits come last so that effects of the same instant show first.
func _scan(m: Dictionary, t0: float, t1: float, out: Array) -> void:
	for e in m["sfx"]:
		if float(e["t"]) > t0 and float(e["t"]) <= t1:
			out.append({"type": "sfx", "e": e})
	for e in m["fx"]:
		if str(e.get("type", "")) != "trail" and float(e["t"]) > t0 and float(e["t"]) <= t1:
			out.append({"type": "fx", "e": e})
	for e in m["proj"]:
		if float(e["t"]) > t0 and float(e["t"]) <= t1:
			out.append({"type": "proj", "p": e, "move": m["id"]})
	for e in m["freeze"]:
		if float(e["t"]) > t0 and float(e["t"]) <= t1:
			out.append({"type": "freeze", "dur": float(e.get("dur", 0.3)), "fx": e.get("fx", [])})
	var hits: Array = m["hits"]
	for i in hits.size():
		var ht: float = hits[i]["t"]
		if ht > t0 and ht <= t1:
			out.append({"type": "hit", "h": hits[i], "index": i, "last": i == hits.size() - 1, "move": m["id"]})

## Weapon trail state of the running move: {"on": bool, "style": String, "color": String}. The dictionary is reused.
func trail() -> Dictionary:
	_trail["on"] = false
	if cur != "" and hold_left <= 0.0:
		for e in moves[cur]["fx"]:
			if str(e.get("type", "")) == "trail" and t >= float(e["t"]) and t < float(e["t"]) + float(e.get("dur", 0.3)):
				_trail["on"] = true
				_trail["style"] = str(e.get("style", "blade"))
				_trail["color"] = str(e.get("color", ""))
				_trail["entry"] = e
	return _trail

class_name Projectiles
extends RefCounted
## Engine side of projectiles (docs/INTERFACES.md 9): moves arrows, waves, fireballs, tornados and so on,
## hits soldiers and fighters through BattleCore.resolve_strike, ends them on walls and at the end of life.
## Fx draws them: spawn and end come as events, the view reads `items` every frame (pos, dir3, vid).
## No scene access, so gdsim can run it.

const MAX := 64
const MAX_VISUAL := 40            # soldier arrows without damage
const FAST := 12.0                # m/s: faster projectiles hit along the whole path of the frame (line shape)
const KINDS := {
	"arrow": {"speed": 30.0, "life": 1.0, "radius": 0.25},
	"wave": {"speed": 16.0, "life": 0.6, "radius": 0.9, "pierce": true},
	"fireball": {"speed": 14.0, "life": 1.2, "radius": 0.6, "explode": 2.2},
	"tornado": {"speed": 5.0, "life": 3.0, "radius": 1.6, "pierce": true, "interval": 0.2},
	"bolt": {"speed": 40.0, "life": 0.5, "radius": 0.5, "pierce": true},
	"orb": {"speed": 8.0, "life": 2.0, "radius": 0.8, "explode": 1.8},
	"talisman": {"speed": 18.0, "life": 1.2, "radius": 0.5},
	"blade": {"speed": 22.0, "life": 0.7, "radius": 0.7, "pierce": true},
	"ice": {"speed": 18.0, "life": 1.0, "radius": 0.5, "explode": 1.5},
	"water": {"speed": 12.0, "life": 1.0, "radius": 1.0, "pierce": true},
	"petals": {"speed": 10.0, "life": 1.4, "radius": 1.0, "pierce": true, "interval": 0.2},
	"dart": {"speed": 34.0, "life": 0.8, "radius": 0.2},
	"meteor": {"speed": 14.0, "life": 1.2, "radius": 0.8, "explode": 2.6},
	"spear": {"speed": 30.0, "life": 0.8, "radius": 0.4, "pierce": true},
	"boomerang": {"speed": 18.0, "life": 1.0, "radius": 0.6, "pierce": true, "interval": 0.25}}

var items: Array[Dictionary] = []
var _pending: Array = []
var _next_id := 1

func count() -> int:
	return items.size()

## Creates count projectiles from p (a move `projectiles` entry). h is the finished hit dictionary built by the Fighter.
## Returns the id of the first one.
func spawn(p: Dictionary, team: int, src: Fighter, origin: Vector3, dir: Vector2, h: Dictionary) -> int:
	var kind := str(p.get("kind", "wave"))
	var base: Dictionary = KINDS.get(kind, KINDS["wave"])
	var n := maxi(1, int(p.get("count", 1)))
	var spread := float(p.get("spread", 0.0))
	var first := -1
	for i in n:
		var a := 0.0 if n == 1 else lerpf(-spread * 0.5, spread * 0.5, float(i) / float(n - 1))
		var d := dir.rotated(deg_to_rad(a)).normalized()
		var it := _item(kind, team, src, origin, h)
		it["dir"] = d
		it["dir3"] = Vector3(d.x, 0.0, d.y)
		it["speed"] = float(p.get("speed", base["speed"]))
		it["life"] = float(p.get("life", base["life"]))
		it["radius"] = float(p.get("radius", base["radius"]))
		it["pierce"] = bool(p.get("pierce", base.get("pierce", false)))
		it["homing"] = float(p.get("homing", 0.0))
		it["interval"] = float(p.get("interval", base.get("interval", 0.25)))
		it["explode"] = float(p.get("explode", base.get("explode", 0.0)))
		it["color"] = str(p.get("color", "fx"))
		it["element"] = str(p.get("element", h.get("element", "none")))
		# The hit of each frame is a copy made once, in line and in circle form.
		var hl: Dictionary = h.duplicate()
		hl["shape"] = "line"
		hl["offset"] = 0.0
		hl["hit_id"] = _next_hit_id()        # the same id on every frame of the flight: CrowdSim.apply_hit hurts a soldier once per id
		it["hl"] = hl
		var hc: Dictionary = h.duplicate()
		hc["shape"] = "circle"
		hc["offset"] = 0.0
		it["hc"] = hc
		_add(it)
		if first < 0:
			first = int(it["id"])
	return first

## A projectile without damage (soldier arrows: the crowd sends the damage as a strike event later).
func visual(kind: String, from: Vector3, to: Vector3, flight: float, color := "") -> int:
	var n_vis := 0
	for old in items:
		if bool(old["visual"]):
			n_vis += 1
	if n_vis >= MAX_VISUAL:
		return -1
	var it := _item(kind, 1, null, from, {})
	var d := Vector2(to.x - from.x, to.z - from.z)
	var dist := d.length()
	it["visual"] = true
	it["from"] = from
	it["to"] = to
	it["life"] = maxf(flight, 0.05)
	it["dir"] = d.normalized() if dist > 0.01 else Vector2(0.0, 1.0)
	it["dir3"] = (to - from).normalized() if dist > 0.01 else Vector3.FORWARD
	it["speed"] = dist / maxf(flight, 0.05)
	it["arc"] = minf(3.0, dist * 0.06)
	it["radius"] = 0.1
	it["color"] = color
	_add(it)
	return int(it["id"])

func _item(kind: String, team: int, src: Fighter, pos: Vector3, h: Dictionary) -> Dictionary:
	var id := _next_id
	_next_id += 1
	return {"id": id, "vid": -1, "kind": kind, "team": team, "src": src, "pos": pos, "dir": Vector2(0.0, 1.0), "dir3": Vector3.FORWARD,
		"speed": 10.0, "life": 1.0, "age": 0.0, "radius": 0.5, "pierce": false, "homing": 0.0, "interval": 0.25, "acc": 0.0,
		"explode": 0.0, "h": h, "skip": {}, "hit_any": false, "dead": false, "visual": false, "color": "fx", "element": "none"}

func _add(it: Dictionary) -> void:
	if items.size() >= MAX:
		var k := 0                       # evict a soldier arrow first, else the oldest projectile
		for j in items.size():
			if bool(items[j]["visual"]):
				k = j
				break
		var old := items[k]
		items.remove_at(k)
		_pending.append({"type": "projectile", "op": "end", "item": old, "hit": false})
	items.append(it)
	_pending.append({"type": "projectile", "op": "spawn", "item": it})

## Moves everything by dt. Returns the presentation events (spawn and end). core is the BattleCore.
func step(dt: float, core) -> Array:
	var out := _pending
	_pending = []
	var i := items.size() - 1
	while i >= 0:
		var it := items[i]
		if bool(it["visual"]):
			_step_visual(it, dt)
		else:
			_step_real(it, dt, core)
		if bool(it["dead"]):
			out.append({"type": "projectile", "op": "end", "item": it, "hit": bool(it["hit_any"])})
			items.remove_at(i)
		i -= 1
	return out

func _step_visual(it: Dictionary, dt: float) -> void:
	it["age"] = float(it["age"]) + dt
	var k := clampf(float(it["age"]) / float(it["life"]), 0.0, 1.0)
	var from: Vector3 = it["from"]
	var to: Vector3 = it["to"]
	var arc := float(it["arc"])
	var p := from.lerp(to, k) + Vector3(0.0, sin(k * PI) * arc, 0.0)
	var k2 := minf(k + 0.05, 1.0)
	var q := from.lerp(to, k2) + Vector3(0.0, sin(k2 * PI) * arc, 0.0)
	if q.distance_to(p) > 0.001:
		it["dir3"] = (q - p).normalized()
	it["pos"] = p
	if k >= 1.0:
		it["dead"] = true
		it["hit_any"] = true

var _hit_seq := 0

## Unique id of one hit of a projectile (hit dictionary key `hit_id`, for CrowdSim.apply_hit to skip a soldier that this hit already hurt).
func _next_hit_id() -> int:
	_hit_seq += 1
	return _hit_seq

func _step_real(it: Dictionary, dt: float, core) -> void:
	it["age"] = float(it["age"]) + dt
	var pos: Vector3 = it["pos"]
	var dir: Vector2 = it["dir"]
	if float(it["homing"]) > 0.0:
		dir = _home(it, pos, dir, dt, core)
	var speed := float(it["speed"])
	var step_len := speed * dt
	var prev := Vector2(pos.x, pos.z)
	pos.x += dir.x * step_len
	pos.z += dir.y * step_len
	it["pos"] = pos
	it["dir"] = dir
	it["dir3"] = Vector3(dir.x, 0.0, dir.y)
	var now := Vector2(pos.x, pos.z)
	var src: Fighter = it["src"] if is_instance_valid(it["src"]) else null
	var team: int = it["team"]
	var radius := float(it["radius"])
	# Walls and obstacles end the flight (all kinds).
	if core.nav != null and not core.nav.line_clear(prev, now):
		it["dead"] = true
		it["hit_any"] = true
		_explode(it, now, core)
		return
	var hits := 0
	if speed >= FAST or step_len >= radius:
		var h: Dictionary = it["hl"]
		h["range"] = maxf(step_len, 0.01)
		h["width"] = radius * 2.0
		hits = core.resolve_strike(h, prev, dir, src, team, it["skip"])
	else:
		var run := true
		if bool(it["pierce"]):
			it["acc"] = float(it["acc"]) + dt
			run = float(it["acc"]) >= float(it["interval"])
			if run:
				it["acc"] = 0.0
				(it["skip"] as Dictionary).clear()
		if run:
			var hc: Dictionary = it["hc"]
			hc["hit_id"] = _next_hit_id()    # a new id for each interval tick of a slow piercing projectile
			hc["range"] = radius
			hits = core.resolve_strike(hc, now, dir, src, team, it["skip"])
	if hits > 0:
		it["hit_any"] = true
		if not bool(it["pierce"]):
			it["dead"] = true
			_explode(it, now, core)
			return
	if float(it["age"]) >= float(it["life"]):
		it["dead"] = true
		_explode(it, now, core)

func _home(it: Dictionary, pos: Vector3, dir: Vector2, dt: float, core) -> Vector2:
	var me := Vector2(pos.x, pos.z)
	var best := Vector2.ZERO
	var best_d := 14.0
	var team: int = it["team"]
	for f in core.fighters:
		if f.team != team and f.alive():
			var d := me.distance_to(f.pos2())
			if d < best_d:
				best_d = d
				best = f.pos2()
	var idx: int = core.sim.nearest_soldier(1 - team, me, minf(best_d, 14.0))
	if idx >= 0:
		best = core.sim.pos_of(idx)
		best_d = me.distance_to(best)
	if best_d >= 14.0:
		return dir
	var want := (best - me).angle()
	var cur := dir.angle()
	return Vector2.from_angle(rotate_toward(cur, want, float(it["homing"]) * dt))

## Area hit at the end of a fireball, orb, ice and meteor.
func _explode(it: Dictionary, at: Vector2, core) -> void:
	var r := float(it["explode"])
	if r <= 0.0:
		return
	it["hit_any"] = true
	var h: Dictionary = (it["h"] as Dictionary).duplicate()
	h["shape"] = "circle"
	h["range"] = r
	h["offset"] = 0.0
	h["dmg"] = float(h.get("dmg", 10.0)) * 0.6
	h["hit_id"] = _next_hit_id()
	core.resolve_strike(h, at, it["dir"], (it["src"] if is_instance_valid(it["src"]) else null), it["team"], {})

## Removes everything. Returns the end events so that the view can free its effects.
func clear() -> Array:
	var out: Array = _pending
	_pending = []
	for it in items:
		out.append({"type": "projectile", "op": "end", "item": it, "hit": false})
	items.clear()
	return out

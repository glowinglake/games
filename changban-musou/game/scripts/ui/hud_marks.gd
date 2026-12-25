class_name HudMarks
extends RefCounted
## Marks that sit on the game view: name plates over officers (name and health bar; plates of officers at nearly the same place are
## stacked upward with a thin leader line to the officer, and they keep away from the boss bar and the dialogue panel), the lock-on
## reticle, red chevrons toward enemies outside the view, and red wedges at the screen edge toward the source of a hit.
## Positions come from the camera of the viewport.

const BAR_RANGE := 45.0
const MAX_BARS := 6
const THREAT_RANGE := 35.0
const MAX_THREATS := 4
const STRIKE_RANGE := 6.0
const HURT_TIME := 1.2
const WARN_TIME := 1.0
const HEAD_UP := 2.4
const CHEST_UP := 1.15
const NAME_W := 400.0
const WEDGE_DEPTH := 150.0
## Plate stacking: clear space between two plates, distance to the top of the screen, how fast a plate slides to its place (1/s).
const PLATE_GAP := 5.0
const EDGE_TOP := 6.0
const SLIDE := 16.0
## Perspective scaling for overhead officer & troop HP bars (inverse distance from the camera).
const PERSP_REF := 10.5
const PERSP_MIN := 0.24
const PERSP_MAX := 1.16
const BAR_BASE_W := 156.0
const BAR_BASE_H := 10.5
const LOCK_SCALE := 1.18
## Troop HP bars: shown only for recently attacked soldiers within range, fading out smoothly.
const SOLDIER_BAR_RANGE := 34.0
const SOLDIER_BAR_WINDOW := 2.6
const SOLDIER_BAR_FADE := 0.7
const MAX_SOLDIER_BARS := 24
const SOLDIER_BASE_W := 52.0
const SOLDIER_CAPTAIN_W := 66.0
const SOLDIER_BASE_H := 5.0

## Plates of this frame: {"p": Vector2 (screen, the head), "w", "ps", "nsz", "a", "hp", "lag", "en", "cn", "team", "lock", "boss", "dist",
## "box": Rect2 (where the plate would sit over the head), "dy": offset that the stacking gave it (seconds eased), "goal": same without easing}
var bars: Array[Dictionary] = []
## Compact overhead HP bars for recently attacked soldiers.
var soldier_bars: Array[Dictionary] = []
## Screen rects that no plate should sit on (boss bar, dialogue panel). The Hud sets them every frame before gather().
var avoid: Array[Rect2] = []
## Lock-on mark: {} or {"p", "r", "hp", "team"}
var lock := {}
## Threat arrows: {"ang": radians from up (clockwise), "strike": bool, "dist": float}
var threats: Array[Dictionary] = []
## Hit wedges: {"d": Vector2 (world direction player to source), "age": float}
var hurts: Array[Dictionary] = []
## Wind-up warnings: {"p": Vector2 (world), "age": float}
var warns: Array[Dictionary] = []

var _lag := {}
var _slag := {}
var _slide := {}
var _wcache := {}
var _dt := 0.016
var _view_h := 1080.0
var _pp := Vector2.ZERO
var _yaw := 0.0

func clear() -> void:
	bars = []
	soldier_bars = []
	lock = {}
	threats = []
	hurts = []
	warns = []
	avoid = []
	_lag = {}
	_slag = {}
	_slide = {}

func tick(dt: float) -> void:
	_dt = dt
	for h in hurts:
		h["age"] = float(h["age"]) + dt
	for w in warns:
		w["age"] = float(w["age"]) + dt
	var keep: Array[Dictionary] = []
	for h in hurts:
		if float(h["age"]) < HURT_TIME:
			keep.append(h)
	hurts = keep
	var wk: Array[Dictionary] = []
	for w in warns:
		if float(w["age"]) < WARN_TIME:
			wk.append(w)
	warns = wk

func add_hurt(world_pos: Vector3) -> void:
	var d := Vector2(world_pos.x, world_pos.z) - _pp
	if d.length() < 0.05:
		d = Vector2(0.0, -1.0).rotated(-_yaw)
	hurts.append({"d": d.normalized(), "age": 0.0})
	if hurts.size() > 6:
		hurts.remove_at(0)

func add_warn(world_pos: Vector3) -> void:
	warns.append({"p": Vector2(world_pos.x, world_pos.z), "age": 0.0})
	if warns.size() > 8:
		warns.remove_at(0)

## Angle of a world offset (x, z) seen from a camera with this yaw: 0 = straight ahead (up on the screen), clockwise, radians.
static func bearing(rel: Vector2, cam_yaw: float) -> float:
	var m := HudMinimap.to_map(rel, cam_yaw)
	return atan2(m.x, -m.y)

## Insertion sort of small dictionary lists by a float key (stable). Lists here have a handful of entries.
static func sort_by(list: Array[Dictionary], key: String, descending := false) -> void:
	for i in range(1, list.size()):
		var item := list[i]
		var v := float(item[key])
		var j := i - 1
		while j >= 0:
			var u := float(list[j][key])
			var move := (u < v) if descending else (u > v)
			if not move:
				break
			list[j + 1] = list[j]
			j -= 1
		list[j + 1] = item

## The threats to show: attackers about to strike first, then the nearest. cands: {"dist", "strike", "ang"}. At most max_n.
static func pick_threats(cands: Array, max_n: int) -> Array[Dictionary]:
	var list: Array[Dictionary] = []
	for c in cands:
		var d: Dictionary = c
		var e := d.duplicate()
		e["score"] = float(e["dist"]) - (1000.0 if bool(e["strike"]) else 0.0)
		list.append(e)
	sort_by(list, "score")
	var out: Array[Dictionary] = []
	for c in list:
		if out.size() < max_n:
			out.append(c)
	return out

## True when the screen point is inside the view (a small margin keeps marks from sitting on the edge).
static func on_screen(sp: Vector2, vsize: Vector2, margin := 30.0) -> bool:
	return sp.x >= margin and sp.x <= vsize.x - margin and sp.y >= margin and sp.y <= vsize.y - margin

## Inverse-distance perspective scale factor for overhead HP bars.
static func persp_scale(cam_dist: float) -> float:
	return clampf(PERSP_REF / maxf(cam_dist, 1.0), PERSP_MIN, PERSP_MAX)

static func _cam_dist(cam: Camera3D, world_pos: Vector3, fallback_dist: float) -> float:
	if cam != null:
		return cam.global_position.distance_to(world_pos)
	return fallback_dist + 6.0

## Box of a plate with its head point at p (name over the bar, marker left of the bar, crown right of it, notch under it).
## name_w = width of the name line, w = bar width, big = the bigger plate of the lock target, ps = perspective scale.
static func plate_box(p: Vector2, w: float, name_w: float, big: bool, name_size: int, ps := 1.0) -> Rect2:
	var k := LOCK_SCALE if big else 1.0
	var bar_h := maxf(4.2, BAR_BASE_H * ps * k)
	var gap_head := lerpf(10.0, 20.0, clampf(ps, 0.0, 1.0))
	var gap_name := lerpf(4.0, 9.0, clampf(ps, 0.0, 1.0))
	var pad_x := maxf(14.0, 26.0 * ps * k)
	var half := maxf(w * k * 0.5 + pad_x, name_w * 0.5 + 4.0)
	var top := p.y - gap_head - bar_h - gap_name - name_size * 1.1 - 3.0
	var bot := p.y - maxf(4.0, 8.0 * ps)
	return Rect2(p.x - half, top, half * 2.0, bot - top)

## Moves plates apart. boxes are in priority order (the first one keeps its place). For each plate the free places next to the plates
## that are already placed and next to the blocked rects are the candidates: above or below them, or on the screen if it was outside.
## It takes the cheapest free place: going up costs its distance, going down four times that (plates belong above the head).
## Returns the vertical offset of each box, in the same order.
static func declutter(boxes: Array[Rect2], blocked: Array[Rect2], view_h: float) -> PackedFloat32Array:
	var out := PackedFloat32Array()
	var placed: Array[Rect2] = []
	for b in boxes:
		var cands := PackedFloat32Array([0.0])
		if b.position.y < EDGE_TOP:
			cands.append(EDGE_TOP - b.position.y)
		for q in placed:
			cands.append(q.position.y - PLATE_GAP - b.end.y)
			cands.append(q.end.y + PLATE_GAP - b.position.y)
		for a in blocked:
			cands.append(a.position.y - PLATE_GAP - b.end.y)
			cands.append(a.end.y + PLATE_GAP - b.position.y)
		var best := 0.0
		var best_cost := 1.0e9
		for dy in cands:
			var r := Rect2(b.position.x, b.position.y + dy, b.size.x, b.size.y)
			if r.position.y < EDGE_TOP - 0.01 or r.end.y > view_h - EDGE_TOP + 0.01 or _meets(r, placed, blocked):
				continue
			var cost := -dy if dy < 0.0 else (dy * 4.0 + 16.0 if dy > 0.0 else 0.0)
			if cost < best_cost:
				best_cost = cost
				best = dy
		out.append(best)
		placed.append(Rect2(b.position.x, b.position.y + best, b.size.x, b.size.y))
	return out

static func _meets(r: Rect2, placed: Array[Rect2], blocked: Array[Rect2]) -> bool:
	var rg := r.grow(PLATE_GAP * 0.5)
	for q in placed:
		if rg.intersects(q):
			return true
	for a in blocked:
		if rg.intersects(a):
			return true
	return false

## Name line width of a plate, cached (measuring text every frame for 6 plates is wasteful).
func _name_w(en: String, cn: String, size: int) -> float:
	var key := "%s|%s|%d|%s" % [en, cn, size, String(Profile.setting("name_lang"))]
	if not _wcache.has(key):
		if _wcache.size() > 40:
			_wcache = {}
		_wcache[key] = HudDraw.name_pair_w(en, cn, size, NAME_W)
	return float(_wcache[key])

func _project(cam: Camera3D, p: Vector3) -> Dictionary:
	if cam == null or cam.is_position_behind(p):
		return {"ok": false, "p": Vector2.ZERO}
	return {"ok": true, "p": cam.unproject_position(p)}

func gather(battle: Battle, cam: Camera3D, vsize: Vector2, cam_yaw: float, _t: float) -> void:
	_yaw = cam_yaw
	_view_h = vsize.y
	var pf: Fighter = battle.player
	bars = []
	soldier_bars = []
	lock = {}
	threats = []
	if not is_instance_valid(pf):
		return
	_pp = Vector2(pf.global_position.x, pf.global_position.z)
	var lt: Fighter = battle.lock_target
	if not is_instance_valid(lt) or not lt.alive():
		lt = null
	var near: Array[Dictionary] = []
	var tc: Array = []
	var seen := {}
	for f in battle.fighters:
		if not is_instance_valid(f) or f == pf or not f.alive() or f.officer_id == "":
			continue
		var f2 := Vector2(f.global_position.x, f.global_position.z)
		var dist := f2.distance_to(_pp)
		seen[f.get_instance_id()] = true
		if dist <= BAR_RANGE or f == lt:
			near.append({"f": f, "dist": dist})
		if f.team != pf.team and dist <= THREAT_RANGE:
			var body := _project(cam, f.global_position + Vector3(0.0, 1.1, 0.0))
			if cam == null:
				body["ok"] = absf(bearing(f2 - _pp, _yaw)) < 0.9
			if not (bool(body["ok"]) and on_screen(body["p"], vsize, 40.0)):
				tc.append({"dist": dist, "ang": bearing(f2 - _pp, _yaw), "strike": f.phase == "attack" and dist <= STRIKE_RANGE})
	for w in warns:
		var wp: Vector2 = w["p"]
		var wd := wp.distance_to(_pp)
		var wsp := _project(cam, Vector3(wp.x, 1.0, wp.y))
		if not (bool(wsp["ok"]) and on_screen(wsp["p"], vsize, 40.0)):
			tc.append({"dist": wd, "ang": bearing(wp - _pp, _yaw), "strike": true})
	threats = pick_threats(tc, MAX_THREATS)
	for k in _lag.keys():
		if not seen.has(k):
			_lag.erase(k)
			_slide.erase(k)
	sort_by(near, "dist")
	var n := 0
	for rec in near:
		if n >= MAX_BARS and rec["f"] != lt:
			continue
		var f: Fighter = rec["f"]
		var hpf := clampf(f.hp / maxf(f.hp_max, 1.0), 0.0, 1.0)
		var id := f.get_instance_id()
		var lg: float = _lag.get(id, hpf)
		lg = maxf(hpf, lerpf(lg, hpf, 0.12))
		_lag[id] = lg
		n += 1
		var head := f.global_position + Vector3(0.0, HEAD_UP, 0.0)
		var sp := _project(cam, head)
		if not bool(sp["ok"]):
			continue
		var p: Vector2 = sp["p"]
		if p.x < -60.0 or p.x > vsize.x + 60.0 or p.y < -30.0 or p.y > vsize.y + 30.0:
			continue
		var dist: float = rec["dist"]
		var cdist := _cam_dist(cam, head, dist)
		var ps := persp_scale(cdist)
		var fade := 1.0 - 0.72 * smoothstep(16.0, BAR_RANGE, dist)
		var nm := HudDraw.fighter_names(f)
		var en := String(nm[0]) if String(nm[0]) != "" else "Officer"
		var cn := String(nm[1])
		var bw := BAR_BASE_W * ps
		var lk := f == lt
		var nsz := clampi(int(roundf((22.0 if lk else 19.0) * lerpf(0.58, 1.06, clampf(ps, 0.0, 1.0)))), 11, 24)
		bars.append({"p": p, "w": bw, "ps": ps, "nsz": nsz, "a": 1.0 if lk else fade, "hp": hpf, "lag": lg, "id": id, "key": p.y + (100000.0 if lk else 0.0),
			"en": en, "cn": cn, "team": f.team, "lock": lk, "boss": f.boss, "dist": dist, "dy": 0.0, "goal": 0.0,
			"box": plate_box(p, bw, _name_w(en, cn, nsz), lk, nsz, ps)})
	_stack_plates()
	sort_by(bars, "dist", true)
	# Recently attacked soldiers get compact perspective-scaled HP bars.
	if battle.sim != null and battle.sim.has_method("hurt_bars"):
		var hurt: Array = battle.sim.hurt_bars(_pp, SOLDIER_BAR_RANGE, SOLDIER_BAR_WINDOW, MAX_SOLDIER_BARS)
		var seen_s := {}
		for s in hurt:
			var sd: Dictionary = s
			var sid := int(sd.get("id", -1))
			seen_s[sid] = true
			var age := float(sd.get("age", 0.0))
			if age < 0.0 or age >= SOLDIER_BAR_WINDOW:
				continue
			var wp: Vector3 = sd["pos"]
			var ssp := _project(cam, wp)
			if not bool(ssp["ok"]):
				continue
			var sp2: Vector2 = ssp["p"]
			if sp2.x < -40.0 or sp2.x > vsize.x + 40.0 or sp2.y < -20.0 or sp2.y > vsize.y + 20.0:
				continue
			var sdist := float(sd.get("dist", _pp.distance_to(Vector2(wp.x, wp.z))))
			var sps := persp_scale(_cam_dist(cam, wp, sdist))
			var life_a := clampf((SOLDIER_BAR_WINDOW - age) / SOLDIER_BAR_FADE, 0.0, 1.0)
			var dist_a := 1.0 - 0.5 * smoothstep(14.0, SOLDIER_BAR_RANGE, sdist)
			var sa := life_a * dist_a
			if sa <= 0.02:
				continue
			var kd := int(sd.get("kind", 0))
			var sbw := (SOLDIER_CAPTAIN_W if kd == 3 else SOLDIER_BASE_W) * sps
			var sbh := maxf(2.5, SOLDIER_BASE_H * sps)
			var shp := clampf(float(sd.get("hp", 1.0)), 0.0, 1.0)
			var slg: float = _slag.get(sid, shp)
			slg = maxf(shp, lerpf(slg, shp, 0.16))
			_slag[sid] = slg
			soldier_bars.append({"p": sp2, "w": sbw, "h": sbh, "ps": sps, "a": sa, "hp": shp, "lag": slg,
				"team": int(sd.get("team", 1)), "kind": kd, "dist": sdist})
		for sk in _slag.keys():
			if not seen_s.has(sk):
				_slag.erase(sk)
		sort_by(soldier_bars, "dist", true)
	if lt != null:
		var c0 := _project(cam, lt.global_position + Vector3(0.0, CHEST_UP, 0.0))
		var c1 := _project(cam, lt.global_position + Vector3(0.0, CHEST_UP + 0.7, 0.0))
		if bool(c0["ok"]) and bool(c1["ok"]):
			var ppm := absf((c1["p"] as Vector2).y - (c0["p"] as Vector2).y) / 0.7
			lock = {"p": c0["p"], "r": clampf(ppm * 0.9, 34.0, 130.0), "hp": clampf(lt.hp / maxf(lt.hp_max, 1.0), 0.0, 1.0), "team": lt.team}

## Stacks the plates of this frame: the lock target first, then the ones lowest on the screen (the nearest officers), so that the
## far ones go up. The offset eases to its goal, so a plate slides instead of jumping when two officers walk past each other.
func _stack_plates() -> void:
	if bars.size() == 0:
		return
	var order: Array[Dictionary] = bars.duplicate()
	sort_by(order, "key", true)
	var boxes: Array[Rect2] = []
	for b in order:
		boxes.append(b["box"])
	var goals := declutter(boxes, avoid, _view_h)
	for i in order.size():
		var b := order[i]
		var id: int = b["id"]
		var goal := goals[i]
		var cur: float = _slide.get(id, goal)
		cur = lerpf(cur, goal, 1.0 - exp(-SLIDE * _dt))
		if absf(cur - goal) < 0.4:
			cur = goal
		_slide[id] = cur
		b["goal"] = goal
		b["dy"] = cur

# ---------------------------------------------------------------- drawing

func draw(ci: CanvasItem, z: Vector2, t: float) -> void:
	for h in hurts:
		_draw_hurt(ci, z, h)
	for sb in soldier_bars:
		_draw_soldier_bar(ci, sb)
	for b in bars:
		if absf(float(b["dy"])) > 6.0:
			_draw_leader(ci, b)
	for b in bars:
		_draw_bar(ci, b)
	if lock.size() > 0:
		_draw_lock(ci, lock, t)
	for i in threats.size():
		_draw_threat(ci, z, threats[i], t)

func _draw_soldier_bar(ci: CanvasItem, sb: Dictionary) -> void:
	var p: Vector2 = sb["p"]
	var ps := float(sb["ps"])
	var w := float(sb["w"])
	var h := float(sb["h"])
	var a := float(sb["a"])
	var team := int(sb["team"])
	var tc := Profile.team_color(team)
	var gap := lerpf(4.0, 9.0, clampf(ps, 0.0, 1.0))
	var r := Rect2(p.x - w * 0.5, p.y - gap - h, w, h)
	var fg := maxf(1.0, 1.6 * ps)
	ci.draw_rect(r.grow(fg), Color(0.02, 0.012, 0.01, 0.78 * a))
	ci.draw_rect(r, Color(0.1, 0.04, 0.035, 0.85 * a))
	var hp := float(sb["hp"])
	var lg := float(sb["lag"])
	if lg > hp:
		ci.draw_rect(Rect2(r.position.x + w * hp, r.position.y, w * (lg - hp), h), Color(1.0, 0.9, 0.75, 0.85 * a))
	if hp > 0.001:
		UiStyle.quad(ci, r.position.x, r.position.y, w * hp, h, 0.0, UiStyle.with_a(tc.lightened(0.28), a), UiStyle.with_a(tc.darkened(0.4), a))
		ci.draw_rect(Rect2(r.position.x, r.position.y, w * hp, h * 0.42), Color(1, 1, 1, 0.2 * a))
	var edge := UiStyle.GOLD if int(sb.get("kind", 0)) == 3 else UiStyle.BRONZE_MID
	ci.draw_rect(r.grow(fg), UiStyle.with_a(edge, 0.78 * a), false, maxf(0.8, 1.1 * clampf(ps, 0.5, 1.1)))

func _draw_hurt(ci: CanvasItem, z: Vector2, h: Dictionary) -> void:
	var age := float(h["age"])
	var a := clampf(age / 0.06, 0.0, 1.0) * pow(1.0 - age / HURT_TIME, 1.4)
	if a <= 0.01:
		return
	var ang := bearing(h["d"], _yaw)
	var c := z * 0.5
	var half := 0.36
	var n := 12
	var red := Color(0.95, 0.1, 0.06)
	var outer: Array[Vector2] = []
	var inner: Array[Vector2] = []
	var wt: Array[float] = []
	for i in n + 1:
		var u := lerpf(-1.0, 1.0, float(i) / n)
		var o := HudDraw.on_ellipse(c, z.x * 0.5, z.y * 0.5, ang + u * half)
		outer.append(o)
		inner.append(o - (o - c).normalized() * WEDGE_DEPTH)
		wt.append(1.0 - u * u)
	for i in n:
		ci.draw_polygon(PackedVector2Array([outer[i], outer[i + 1], inner[i + 1], inner[i]]),
			PackedColorArray([Color(red.r, red.g, red.b, 1.0 * a * wt[i]), Color(red.r, red.g, red.b, 1.0 * a * wt[i + 1]), Color(red.r, red.g, red.b, 0.0), Color(red.r, red.g, red.b, 0.0)]))
		var e0 := outer[i] - (outer[i] - c).normalized() * 3.0
		var e1 := outer[i + 1] - (outer[i + 1] - c).normalized() * 3.0
		ci.draw_line(e0, e1, Color(1.0, 0.3, 0.2, 0.95 * a * wt[i]), 6.0)

func _draw_threat(ci: CanvasItem, z: Vector2, th: Dictionary, t: float) -> void:
	var c := Vector2(z.x * 0.5, z.y * 0.5)
	var rx := minf(z.x * 0.34, 640.0)
	var ry := z.y * 0.31
	var ang := float(th["ang"])
	var p := HudDraw.on_ellipse(c, rx, ry, ang)
	var out := p - c
	var dir := atan2(out.x, -out.y)
	var strike := bool(th["strike"])
	var d := float(th["dist"])
	var a := 0.85 - 0.35 * clampf(d / THREAT_RANGE, 0.0, 1.0)
	var sz := 15.0
	var col := Color(0.95, 0.2, 0.15, a)
	if strike:
		var fl := 0.5 + 0.5 * sin(t * 24.0)
		sz = 19.0 + 3.0 * fl
		col = Color(1.0, 0.35 + 0.3 * fl, 0.15 + 0.3 * fl, 0.55 + 0.45 * fl)
		UiStyle.glow(ci, p, 40.0, Color(1.0, 0.2, 0.1, 0.4 * fl), 5)
	HudDraw.chevron(ci, p, dir, sz, col)

## Thin line from a displaced plate down to the head of its officer, drawn under all plates. It is cut where it would run through the
## box of another plate, so only the pieces in the gaps (and the end at the head) show.
func _draw_leader(ci: CanvasItem, b: Dictionary) -> void:
	var p: Vector2 = b["p"]
	var a := float(b["a"])
	var dy := float(b["dy"])
	var head := p.y - 3.0
	var ya := p.y + dy - 8.0
	var yb := head
	if dy > 0.0:
		ya = head
		yb = (b["box"] as Rect2).position.y + dy
	if yb - ya < 6.0:
		return
	var bid: int = b["id"]
	var cuts: Array[Vector2] = []
	for o in bars:
		if int(o["id"]) == bid:
			continue
		var bx: Rect2 = o["box"]
		var top: float = bx.position.y + float(o["dy"])
		var bot: float = bx.end.y + float(o["dy"])
		if p.x >= bx.position.x and p.x <= bx.end.x and bot > ya and top < yb:
			var at := cuts.size()
			while at > 0 and cuts[at - 1].x > top:
				at -= 1
			cuts.insert(at, Vector2(top, bot))
	var edge := UiStyle.GOLD if bool(b["lock"]) else UiStyle.BRONZE_HI
	var cur := ya
	for c in cuts:
		if c.x - cur > 2.0:
			_leader_seg(ci, p.x, cur, minf(c.x, yb), edge, a)
		cur = maxf(cur, c.y)
	if yb - cur > 2.0:
		_leader_seg(ci, p.x, cur, yb, edge, a)
	ci.draw_circle(Vector2(p.x, head), 4.0, Color(0.02, 0.012, 0.01, 0.85 * a))
	ci.draw_circle(Vector2(p.x, head), 2.4, UiStyle.with_a(edge, a))

func _leader_seg(ci: CanvasItem, x: float, ya: float, yb: float, edge: Color, a: float) -> void:
	ci.draw_line(Vector2(x, ya), Vector2(x, yb), Color(0.02, 0.012, 0.01, 0.7 * a), 4.0, true)
	ci.draw_line(Vector2(x, ya), Vector2(x, yb), UiStyle.with_a(edge, 0.85 * a), 1.6, true)

func _draw_bar(ci: CanvasItem, b: Dictionary) -> void:
	var p: Vector2 = b["p"]
	p.y += float(b["dy"])
	var a := float(b["a"])
	var lk := bool(b["lock"])
	var ps := float(b.get("ps", 1.0))
	var k := LOCK_SCALE if lk else 1.0
	var isc := clampf(ps * k, 0.45, 1.2)
	var w := float(b["w"]) * k
	var h := maxf(4.2, BAR_BASE_H * ps * k)
	var gap_head := lerpf(10.0, 20.0, clampf(ps, 0.0, 1.0))
	var gap_name := lerpf(4.0, 9.0, clampf(ps, 0.0, 1.0))
	var team := int(b["team"])
	var tc := Profile.team_color(team)
	var r := Rect2(p.x - w * 0.5, p.y - gap_head - h, w, h)
	var sz := int(b.get("nsz", 18))
	var col := Color(1.0, 0.95, 0.78, a) if lk else Color(0.96, 0.93, 0.86, a)
	HudDraw.name_pair(ci, p.x, r.position.y - gap_name, String(b["en"]), String(b["cn"]), sz, col, NAME_W, 3 if ps >= 0.5 else 2)
	var fg := maxf(1.5, 3.0 * ps)
	ci.draw_rect(r.grow(fg), Color(0.02, 0.012, 0.01, 0.8 * a))
	ci.draw_rect(r, Color(0.1, 0.04, 0.035, 0.85 * a))
	var hp := float(b["hp"])
	var lg := float(b["lag"])
	if lg > hp:
		ci.draw_rect(Rect2(r.position.x + w * hp, r.position.y, w * (lg - hp), h), Color(1.0, 0.9, 0.75, 0.85 * a))
	UiStyle.quad(ci, r.position.x, r.position.y, w * hp, h, 0.0, UiStyle.with_a(tc.lightened(0.28), a), UiStyle.with_a(tc.darkened(0.42), a))
	ci.draw_rect(Rect2(r.position.x, r.position.y, w * hp, h * 0.42), Color(1, 1, 1, 0.2 * a))
	var edge := UiStyle.GOLD if lk else UiStyle.BRONZE_MID
	ci.draw_rect(r.grow(fg), UiStyle.with_a(edge, a * (1.0 if lk else 0.85)), false, maxf(1.0, (2.0 if lk else 1.4) * clampf(ps, 0.6, 1.15)))
	# shape redundancy: diamond for enemies, circle for allies
	var mp := Vector2(r.position.x - maxf(9.0, 15.0 * isc), r.position.y + h * 0.5)
	if team == 0:
		ci.draw_circle(mp, 6.2 * isc, Color(0, 0, 0, 0.85 * a))
		ci.draw_circle(mp, 4.6 * isc, UiStyle.with_a(tc, a))
	else:
		UiStyle.diamond(ci, mp, 7.6 * isc, Color(0, 0, 0, 0.85 * a))
		UiStyle.diamond(ci, mp, 5.7 * isc, UiStyle.with_a(tc, a))
	if bool(b["boss"]):
		var cy := r.position.y - 2.0 * isc
		var cx := r.end.x + maxf(9.0, 15.0 * isc)
		ci.draw_colored_polygon(PackedVector2Array([
			Vector2(cx - 7.0 * isc, cy + 12.0 * isc),
			Vector2(cx - 7.0 * isc, cy + 3.0 * isc),
			Vector2(cx - 3.5 * isc, cy + 7.0 * isc),
			Vector2(cx, cy),
			Vector2(cx + 3.5 * isc, cy + 7.0 * isc),
			Vector2(cx + 7.0 * isc, cy + 3.0 * isc),
			Vector2(cx + 7.0 * isc, cy + 12.0 * isc),
		]), UiStyle.with_a(UiStyle.GOLD, a))
	# a small notch under the bar points at the head
	var nw := 5.0 * isc
	var nh := 6.0 * isc
	var ny := r.end.y + fg + 1.5
	ci.draw_colored_polygon(PackedVector2Array([Vector2(p.x - nw, ny), Vector2(p.x + nw, ny), Vector2(p.x, ny + nh)]), UiStyle.with_a(edge, 0.9 * a))
	if lk:
		UiStyle.glow(ci, Vector2(p.x, r.position.y + h * 0.5), w * 0.75, Color(1.0, 0.85, 0.4, 0.07), 4)

func _draw_lock(ci: CanvasItem, lk: Dictionary, t: float) -> void:
	var p: Vector2 = lk["p"]
	var r := float(lk["r"])
	var gold := Color(1.0, 0.86, 0.42)
	var rot := t * 0.7
	var dark := Color(0.04, 0.02, 0.01, 0.65)
	for i in 4:
		var a0 := rot + i * TAU / 4.0 + 0.22
		HudDraw.ring(ci, p, r, a0, a0 + TAU / 4.0 - 0.44, dark, 5.0)
		HudDraw.ring(ci, p, r, a0, a0 + TAU / 4.0 - 0.44, gold, 2.4)
	for i in 4:
		var a := rot + i * TAU / 4.0
		var d := Vector2(sin(a), -cos(a))
		var tip := p + d * (r - 3.0)
		var base := p + d * (r + 12.0)
		var side := Vector2(-d.y, d.x) * 6.0
		ci.draw_colored_polygon(PackedVector2Array([tip, base + side, base - side]), dark)
		ci.draw_colored_polygon(PackedVector2Array([p + d * (r - 1.0), base + side * 0.7 - d * 1.5, base - side * 0.7 - d * 1.5]), gold)
	ci.draw_arc(p, r * 0.62, 0.0, TAU, 40, Color(gold.r, gold.g, gold.b, 0.22), 1.2, true)
	UiStyle.diamond(ci, p, 4.5, Color(0, 0, 0, 0.7))
	UiStyle.diamond(ci, p, 3.2, gold)
	# health pip under the ring
	var hp := float(lk["hp"])
	var w := clampf(r * 0.95, 34.0, 96.0)
	var ph := clampf(r * 0.11, 4.5, 8.0)
	var pr := Rect2(p.x - w * 0.5, p.y + r + clampf(r * 0.28, 12.0, 22.0), w, ph)
	var pfg := clampf(r * 0.04, 1.5, 2.5)
	ci.draw_rect(pr.grow(pfg), Color(0, 0, 0, 0.8))
	var tc := Profile.team_color(int(lk["team"]))
	UiStyle.quad(ci, pr.position.x, pr.position.y, w * hp, pr.size.y, 0.0, tc.lightened(0.3), tc.darkened(0.35))
	ci.draw_rect(pr.grow(pfg), UiStyle.with_a(gold, 0.9), false, 1.3)

class_name KitWalls
extends RefCounted
## Walls, gates, towers and bridges kit (owner: walls agent). Parameters: docs/MAP_KIT.md section 9.
## Landmark types: watchtower corner_tower gate_tower beacon bridge_stone bridge_wood.  Walls: wall_footprint(w) / build_wall(w, ctx).
## Meshes come from assets/world/kits/{wall_<style>,gate_<kind>,tower_*,bridge_*,rubble_*,wall_ladder}.wkm.* (Blender scripts: tools/world/kits/walls/).
## The tables below mirror the numbers of those scripts (STYLES in wall_modules.py, GATES in build_gates.py, ...): keep both in sync.
## Kit space (Godot axes): x along the wall, y up, z = inside; the OUTSIDE of a wall or gate is local -z. Landmarks are turned by 180 degrees so that
## their front (ladder, gate outside, bridge end A) looks along +z at yaw 0. For a wall, local +x is the path direction and the outside is the LEFT of the path
## (west of an eastbound path on the top-down map, x east, z south): draw loops clockwise on the map and the battlements face outwards.

const TYPES := ["watchtower", "corner_tower", "gate_tower", "beacon", "bridge_stone", "bridge_wood"]
const SEG_L := 4.0
const STAIR_L := 12.0
const MAX_ANGLE_STRAIGHT := 0.14

## h = heights of the three module variants, t = nominal thickness, zp = plinth top, par = parapet height, pier = pier width, ok = [hmin, hmax, tmin, tmax]
const STYLES := {
	"rammed": {"h": [5.0, 7.0, 9.0], "t": 3.0, "zp": 1.0, "par": 1.5, "pier": 3.7, "lim": [3.5, 12.0, 2.0, 4.5], "stairs": true, "ruin": false},
	"brick": {"h": [6.0, 8.0, 10.0], "t": 3.2, "zp": 1.2, "par": 1.7, "pier": 3.9, "lim": [4.0, 13.0, 2.2, 4.8], "stairs": true, "ruin": false},
	"stone": {"h": [4.5, 6.0, 8.0], "t": 2.6, "zp": 0.0, "par": 1.0, "pier": 3.4, "lim": [3.0, 10.0, 1.8, 4.0], "stairs": true, "ruin": false},
	"palisade": {"h": [2.8, 3.6, 4.4], "t": 0.6, "zp": 0.0, "par": 0.0, "pier": 1.0, "lim": [2.2, 5.5, 0.6, 0.6], "stairs": false, "ruin": false},
	"fence": {"h": [1.0, 1.4, 1.8], "t": 0.3, "zp": 0.0, "par": 0.0, "pier": 0.4, "lim": [0.8, 2.2, 0.3, 0.3], "stairs": false, "ruin": false},
	"ruin": {"h": [3.2, 4.4, 5.6], "t": 3.0, "zp": 1.0, "par": 0.0, "pier": 3.7, "lim": [2.5, 7.0, 2.0, 4.5], "stairs": false, "ruin": true},
}

## w, d = mass size (m), p = passage width, hm = mass top, bat = batter, yd = door plane (outside is -z), leaf = leaf width, hinge = |x| of the hinges, h = total height
const GATES := {
	"great": {"file": "gate_great", "w": 26.0, "d": 12.0, "p": 10.0, "hm": 9.8, "bat": 0.9, "yd": 1.4, "leaf": 4.78, "hinge": 4.98, "h": 21.9, "angle": 100.0},
	"town": {"file": "gate_town", "w": 15.0, "d": 8.0, "p": 7.0, "hm": 6.4, "bat": 0.6, "yd": 0.8, "leaf": 3.28, "hinge": 3.48, "h": 12.6, "angle": 100.0},
	"small": {"file": "gate_small", "w": 9.0, "d": 4.4, "p": 4.0, "hm": 4.0, "bat": 0.3, "yd": 0.5, "leaf": 1.88, "hinge": 1.98, "h": 8.6, "angle": 100.0},
	"postern": {"file": "gate_postern", "w": 5.2, "d": 3.4, "p": 2.5, "hm": 7.0, "bat": 0.35, "yd": 0.3, "leaf": 1.13, "hinge": 1.23, "h": 8.0, "angle": 100.0},
}

## Towers: file, nominal height, footprint legs/half size, rubble scale
const TOWERS := {
	"watchtower": {"file": "tower_watch", "h": 10.0, "base": 2.3, "hp": 6.0, "fire": [[0.0, 7.5, 0.0, 2.6], [0.0, 3.0, 0.0, 2.0]]},
	"corner_tower": {"file": "tower_corner", "h": 14.0, "half": 3.6, "hb": 6.6, "fire": [[0.0, 7.0, 0.0, 3.0], [0.0, 10.5, 0.0, 2.6]]},
	"beacon": {"file": "tower_beacon", "h": 10.4, "half": 4.0, "hb": 8.8, "fire": [[0.0, 9.9, 0.0, 2.2]]},
}

const BRIDGES := {
	"bridge_stone": {"file": "bridge_stone", "span": 8.0, "abut": 2.0, "w": 6.0, "len": 24.0, "lmin": 14.0, "lmax": 40.0, "rail": 0.22, "railw": 0.4},
	"bridge_wood": {"file": "bridge_wood", "span": 4.0, "abut": 1.5, "w": 3.6, "len": 18.0, "lmin": 8.0, "lmax": 40.0, "rail": 0.14, "railw": 0.2},
}


class Acc:
	extends RefCounted
	var mat := ""
	var v := PackedVector3Array()
	var n := PackedVector3Array()
	var uv := PackedVector2Array()
	var c := PackedColorArray()
	var i := PackedInt32Array()


## Wall piece with the start "down" mechanics: everything of the wall hangs under `lift`; raise(secs) lets it grow out of the ground.
class WallPiece:
	extends WorldPiece
	var lift: Node3D
	var drop := 0.0                      ## the lift node starts at y = -drop
	var raised := true
	var dust_pts: Array = []             ## Vector3 ground positions for the dust bursts
	var fx_ctx: WorldCtx

	func raise(secs: float = 3.0) -> void:
		if raised:
			return
		raised = true
		if lift == null:
			return
		if not is_inside_tree() or secs <= 0.0:
			lift.position = Vector3.ZERO
			return
		var tw := create_tween().set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
		tw.tween_property(lift, "position:y", 0.0, secs)
		var tj := create_tween()          # a short shudder at the start
		tj.tween_property(lift, "position:x", 0.03, 0.05)
		tj.tween_property(lift, "position:x", -0.03, 0.08)
		tj.tween_property(lift, "position:x", 0.0, 0.05)
		var n := dust_pts.size()
		for i in n:
			var pos: Vector3 = dust_pts[i]
			var delay := secs * 0.7 * float(i) / float(maxi(1, n))
			tw.parallel().tween_callback(func() -> void:
				var hdl := KitWalls._fx_call(fx_ctx, "smoke_at", self, pos, 5.0, "dust")
				if hdl != null and is_inside_tree():
					get_tree().create_timer(3.0).timeout.connect(func() -> void:
						if is_instance_valid(hdl):
							hdl.queue_free())).set_delay(delay)


static func types() -> PackedStringArray:
	return PackedStringArray(TYPES)

# ---------------------------------------------------------------------------------------------------------------- small helpers

static func _pos(p: Dictionary) -> Vector2:
	var q: Variant = p.get("pos", Vector2.ZERO)
	if q is Vector2:
		return q
	if q is Array:
		var a: Array = q
		return Vector2(float(a[0]), float(a[1]))
	return Vector2.ZERO

static func _params(p: Dictionary) -> Dictionary:
	var q: Variant = p.get("params", {})
	if q is Dictionary:
		return q
	return {}

## local (x, z) of a landmark (kit space, already flipped by 180 degrees) to world; r and scale as the build does it
static func _xf(p: Dictionary, lx: float, lz: float) -> Vector2:
	var yaw := float(p.get("yaw", 0.0))
	var sc := float(p.get("scale", 1.0))
	var x := -lx * sc
	var z := -lz * sc
	var c := cos(yaw)
	var s := sin(yaw)
	var pos := _pos(p)
	return Vector2(pos.x + x * c + z * s, pos.y - x * s + z * c)

## the same for a frame given by an origin, a direction d (local +x) and no flip (walls and wall gates)
static func _wf(origin: Vector2, d: Vector2, lx: float, lz: float) -> Vector2:
	var n := Vector2(-d.y, d.x)
	return origin + d * lx + n * lz

static func _ground(ctx: WorldCtx, x: float, z: float) -> float:
	if ctx == null:
		return 0.0
	return ctx.height(x, z)

static func _num(d: Dictionary, k: String, def: float) -> float:
	return float(d.get(k, def))

## capsule bands that approximate a rectangle (centre c, half sizes hx along u, hz along v, axes u and v unit vectors) with at most `rmax` radius
static func _rect_bands(c: Vector2, u: Vector2, v: Vector2, hx: float, hz: float, rmax: float) -> Array:
	var out: Array = []
	var long_u := hx >= hz
	var hs := hz if long_u else hx    # short half size
	var hl := hx if long_u else hz
	var nb := maxi(1, int(ceil(hs / rmax)))
	var r := hs / float(nb)
	var a_dir := u if long_u else v
	var b_dir := v if long_u else u
	var ext := maxf(0.0, hl - r)
	for k in nb:
		var off := -hs + r * (2.0 * k + 1.0)
		var m := c + b_dir * off
		var p0 := m - a_dir * ext
		var p1 := m + a_dir * ext
		out.append([p0.x, p0.y, p1.x, p1.y, r])
	return out

## segments of one gate (mass sides and leaves) in a frame (origin, direction d). Returns {"segments": [...], "leaves": [indices of the leaf segments]}
static func _gate_segments(def: Dictionary, origin: Vector2, d: Vector2, open: bool, sc: float) -> Dictionary:
	var segs: Array = []
	var leaves: Array = []
	var w := float(def["w"]) * sc
	var dd := float(def["d"]) * sc
	var pp := float(def["p"]) * sc
	var n := Vector2(-d.y, d.x)
	var dx := d
	var nz := n
	for sx in [-1.0, 1.0]:
		var xlo := pp / 2.0
		var xhi := w / 2.0 - 0.3 * sc
		var cx: float = sx * (xlo + xhi) / 2.0
		var c := origin + dx * cx
		var bands := _rect_bands(c, dx, nz, (xhi - xlo) / 2.0, dd / 2.0 - 0.3 * sc, 1.5 * sc)
		for b in bands:
			segs.append(b)
	if not open:
		var yd := float(def["yd"]) * sc
		var hinge := float(def["hinge"]) * sc
		var lz := -yd
		for sx in [-1.0, 1.0]:
			var a: Vector2 = origin + dx * (sx * hinge) + nz * lz
			var b: Vector2 = origin + dx * (sx * 0.2 * sc) + nz * lz
			segs.append([a.x, a.y, b.x, b.y, 0.5 * sc])
			leaves.append(segs.size() - 1)
	return {"segments": segs, "leaves": leaves}

# ---------------------------------------------------------------------------------------------------------------- landmark footprints

static func footprint(type: String, p: Dictionary) -> Dictionary:
	var out := {"circles": [], "segments": [], "ways": [], "water": [], "gates": {}, "breaks": {}}
	var segs: Array = out["segments"]
	var sc := float(p.get("scale", 1.0))
	var id := str(p.get("id", ""))
	var params := _params(p)
	if type == "watchtower":
		var b := float(TOWERS[type]["base"]) * sc
		for sx in [-1.0, 1.0]:
			for sz in [-1.0, 1.0]:
				var q := _xf(p, sx * b, sz * b)
				segs.append([q.x, q.y, q.x, q.y, 0.55 * sc])
	elif type == "corner_tower" or type == "beacon":
		var h := float(TOWERS[type]["half"]) * sc
		var o := _xf(p, 0.0, 0.0)
		var ax := _xf(p, 1.0, 0.0) - o
		var az := _xf(p, 0.0, 1.0) - o
		var u := ax.normalized()
		var v := az.normalized()
		for b in _rect_bands(o, u, v, h, h, 1.3 * sc):
			segs.append(b)
	elif type == "gate_tower":
		var kind := str(params.get("kind", "great"))
		if not GATES.has(kind):
			kind = "great"
		var def: Dictionary = GATES[kind]
		var o := _xf(p, 0.0, 0.0)
		var ax := (_xf(p, 1.0, 0.0) - o).normalized()   # the image of kit +x (already flipped); the local +z side is (-ax.y, ax.x)
		var g2 := _gate_segments(def, o, ax, bool(params.get("open", false)), sc)
		segs.append_array(g2["segments"])
		if id != "":
			var gm: Dictionary = out["gates"]
			gm[id] = g2["leaves"]
	elif BRIDGES.has(type):
		var bd: Dictionary = BRIDGES[type]
		var blen := clampf(float(params.get("length", bd["len"])), float(bd["lmin"]), float(bd["lmax"]))
		var bwid := clampf(float(params.get("width", bd["w"])), 2.0, 12.0)
		var a := _xf(p, 0.0, -blen / 2.0 - 0.6)
		var b2 := _xf(p, 0.0, blen / 2.0 + 0.6)
		var ways: Array = out["ways"]
		ways.append([a.x, a.y, b2.x, b2.y, (bwid / 2.0 - float(bd["rail"]) - 0.2) * sc])
		for sx in [-1.0, 1.0]:
			var r0 := _xf(p, sx * (bwid / 2.0 - float(bd["rail"])), -blen / 2.0)
			var r1 := _xf(p, sx * (bwid / 2.0 - float(bd["rail"])), blen / 2.0)
			segs.append([r0.x, r0.y, r1.x, r1.y, float(bd["railw"]) * 0.5 * sc])
	if id != "" and (type == "watchtower" or type == "corner_tower" or type == "beacon" or type == "gate_tower"):
		var all: Array = []
		for i in segs.size():
			all.append(i)
		var bk: Dictionary = out["breaks"]
		bk[id] = all
	return out

# ---------------------------------------------------------------------------------------------------------------- wall plan (pure)

static func _style(sname: String) -> Dictionary:
	if STYLES.has(sname):
		return STYLES[sname]
	return STYLES["rammed"]

## Resolves a map.walls entry into numbers: effective height/thickness, cumulative path lengths, gates, towers, cuts, solid runs and sections.
static func wall_plan(w: Dictionary) -> Dictionary:
	var plan := {"ok": false}
	var pts: Array[Vector2] = []
	var raw: Array = w.get("path", [])
	for q in raw:
		var qa: Array = q
		var v := Vector2(float(qa[0]), float(qa[1]))
		if pts.is_empty() or pts[pts.size() - 1].distance_to(v) > 0.05:
			pts.append(v)
	if pts.size() < 2:
		return plan
	var cum: Array[float] = [0.0]
	for i in range(1, pts.size()):
		cum.append(cum[i - 1] + pts[i].distance_to(pts[i - 1]))
	var total: float = cum[cum.size() - 1]
	var sname := str(w.get("style", "rammed"))
	var st := _style(sname)
	if not STYLES.has(sname):
		sname = "rammed"
	var lim: Array = st["lim"]
	var hts: Array = st["h"]
	var h_eff := clampf(float(w.get("height", hts[1])), float(lim[0]), float(lim[1]))
	var t_eff := clampf(float(w.get("thick", st["t"])), float(lim[2]), float(lim[3]))
	plan = {"ok": true, "pts": pts, "cum": cum, "total": total, "style": sname, "h": h_eff, "t": t_eff, "id": str(w.get("id", "")), "down": str(w.get("start", "up")) == "down"}
	# cuts: [s0, s1, kind, ref]
	var cuts: Array = []
	var gates: Array = []
	var gi := 0
	for g in w.get("gates", []):
		var gd: Dictionary = g
		var kind := str(gd.get("kind", "great"))
		if not GATES.has(kind):
			kind = "small"
		var def: Dictionary = GATES[kind]
		var s := _at_to_s(gd.get("at", 0.5), cum, total)
		var half := float(def["w"]) / 2.0 - float(def["bat"])
		var id := str(gd.get("id", ""))
		if id == "":
			id = "gate_%d" % gi
		var loc := _locate(pts, cum, s)
		gates.append({"id": id, "kind": kind, "s": s, "pos": loc["pos"], "dir": loc["dir"], "open": bool(gd.get("open", false)), "half": half})
		cuts.append([s - half, s + half, "gate", gi])
		gi += 1
	plan["gates"] = gates
	for b in w.get("broken", []):
		var ba: Array = b
		if ba.size() >= 2:
			var s0 := clampf(minf(float(ba[0]), float(ba[1])), 0.0, 1.0) * total
			var s1 := clampf(maxf(float(ba[0]), float(ba[1])), 0.0, 1.0) * total
			if s1 - s0 > 0.5:
				cuts.append([s0, s1, "broken", -1])
	var towers: Array = []
	var tw: Variant = w.get("towers", null)
	if tw is Dictionary:
		var td: Dictionary = tw
		var every := maxf(6.0, float(td.get("every", 36.0)))
		var tkind := str(td.get("kind", "watch"))
		var ids: Array = td.get("ids", [])
		var n := maxi(1, int(round(total / every)))
		var tpos: Array = []
		for i in range(n + 1):
			tpos.append(total * float(i) / float(n))
		if tkind == "corner":
			for i in range(1, pts.size() - 1):
				var a := (pts[i] - pts[i - 1]).normalized()
				var b2 := (pts[i + 1] - pts[i]).normalized()
				if absf(a.angle_to(b2)) > 0.35:
					var dup := false
					for e in tpos:
						if absf(float(e) - cum[i]) < 8.0:
							dup = true
					if not dup:
						tpos.append(cum[i])
		tpos.sort()
		var ti := 0
		for e in tpos:
			var s := float(e)
			var halfw := 3.3 if tkind == "corner" else 0.0
			var blocked := false
			for c in cuts:
				var ca: Array = c
				if s > float(ca[0]) - halfw - 3.0 and s < float(ca[1]) + halfw + 3.0:
					blocked = true
			if blocked:
				continue
			var loc2 := _locate(pts, cum, s)
			var tid := ""
			if ti < ids.size():
				tid = str(ids[ti])
			towers.append({"s": s, "pos": loc2["pos"], "dir": loc2["dir"], "kind": "corner_tower" if tkind == "corner" else "watchtower", "id": tid, "height": float(td.get("height", 0.0))})
			ti += 1
			if tkind == "corner":
				cuts.append([s - halfw, s + halfw, "tower", ti - 1])
	plan["towers"] = towers
	var stairs: Array = []
	if bool(st["stairs"]):
		for q in w.get("stairs", []):
			var qv: Variant = q
			if qv is Array:
				qv = (qv as Array)[0]
			var s2 := _at_to_s(qv, cum, total)
			var lo := clampf(s2 - STAIR_L / 2.0, 0.0, total)
			var hi := clampf(s2 + STAIR_L / 2.0, 0.0, total)
			if hi - lo > STAIR_L - 0.5:
				var loc3 := _locate(pts, cum, (lo + hi) / 2.0)
				stairs.append({"s0": lo, "s1": hi, "pos": loc3["pos"], "dir": loc3["dir"]})
				cuts.append([lo, hi, "stairs", stairs.size() - 1])
	plan["stairs"] = stairs
	plan["cuts"] = cuts
	plan["runs"] = _complement(cuts, total, false)
	plan["runs_fp"] = _complement(cuts, total, true)
	# breakable sections (dynamic breaks)
	var secs: Array = []
	var bl: Array = w.get("breakable", [])
	for b in bl:
		var bd: Dictionary = b
		var sc0 := _at_to_s(bd.get("at", 0.5), cum, total)
		var ln := maxf(3.0, float(bd.get("len", 10.0)))
		secs.append({"id": str(bd.get("id", "break_%d" % secs.size())), "s0": clampf(sc0 - ln / 2.0, 0.0, total), "s1": clampf(sc0 + ln / 2.0, 0.0, total)})
	if secs.is_empty() and str(w.get("id", "")) != "" and total > 12.0:
		var ln2 := minf(10.0, total * 0.25)
		secs.append({"id": str(w.get("id", "")), "s0": total / 2.0 - ln2 / 2.0, "s1": total / 2.0 + ln2 / 2.0})
	plan["sections"] = secs
	return plan

static func _at_to_s(at_v: Variant, cum: Array[float], total: float) -> float:
	var v := float(at_v)
	if v >= 1.999:
		return cum[clampi(int(round(v)), 0, cum.size() - 1)]
	return clampf(v, 0.0, 1.0) * total

## position and unit direction of the path at arc length s (direction of the edge that contains s)
static func _locate(pts: Array[Vector2], cum: Array[float], s: float) -> Dictionary:
	var i := 0
	while i < pts.size() - 2 and cum[i + 1] < s:
		i += 1
	var e0: float = cum[i]
	var e1: float = cum[i + 1]
	var t := 0.0 if e1 - e0 < 1e-6 else clampf((s - e0) / (e1 - e0), 0.0, 1.0)
	var d := (pts[i + 1] - pts[i]).normalized()
	return {"pos": pts[i].lerp(pts[i + 1], t), "dir": d, "edge": i}

## the intervals of [0, total] that are not covered by cuts; for the footprint the "stairs" cuts do not count (the wall goes on under the stair)
static func _complement(cuts: Array, total: float, footprint_only: bool) -> Array:
	var cs: Array = []
	for c in cuts:
		var ca: Array = c
		if footprint_only and str(ca[2]) == "stairs":
			continue
		cs.append([maxf(0.0, float(ca[0])), minf(total, float(ca[1])), str(ca[2])])
	cs.sort_custom(func(a: Array, b: Array) -> bool: return float(a[0]) < float(b[0]))
	var runs: Array = []
	var cur := 0.0
	var cur_kind := "free"
	for c in cs:
		var ca: Array = c
		if float(ca[0]) > cur + 0.01:
			runs.append([cur, float(ca[0]), cur_kind, str(ca[2])])
		if float(ca[1]) > cur:
			cur = float(ca[1])
			cur_kind = str(ca[2])
	if total > cur + 0.01:
		runs.append([cur, total, cur_kind, "free"])
	return runs

# ---------------------------------------------------------------------------------------------------------------- wall footprint

static func wall_footprint(w: Dictionary) -> Dictionary:
	var out := {"circles": [], "segments": [], "ways": [], "water": [], "gates": {}, "breaks": {}, "raise": []}
	var plan := wall_plan(w)
	if not bool(plan["ok"]):
		return out
	var segs: Array = out["segments"]
	var circles: Array = out["circles"]
	var pts: Array[Vector2] = plan["pts"]
	var cum: Array[float] = plan["cum"]
	var half := float(plan["t"]) / 2.0
	var secs: Array = plan["sections"]
	var breaks: Dictionary = out["breaks"]
	for s in secs:
		var sd: Dictionary = s
		breaks[str(sd["id"])] = []
	for run in plan["runs_fp"]:
		var ra: Array = run
		var a := float(ra[0])
		var b := float(ra[1])
		# split the run at the vertices and at the section boundaries
		var marks: Array = [a, b]
		for i in range(1, pts.size() - 1):
			if cum[i] > a + 0.01 and cum[i] < b - 0.01:
				marks.append(cum[i])
		for s in secs:
			var sd: Dictionary = s
			for k in ["s0", "s1"]:
				var m := float(sd[k])
				if m > a + 0.01 and m < b - 0.01:
					marks.append(m)
		marks.sort()
		for k in range(marks.size() - 1):
			var u0 := float(marks[k])
			var u1 := float(marks[k + 1])
			if u1 - u0 < 0.05:
				continue
			var p0: Vector2 = _locate(pts, cum, u0 + 0.001)["pos"]
			var p1: Vector2 = _locate(pts, cum, u1 - 0.001)["pos"]
			segs.append([p0.x, p0.y, p1.x, p1.y, half])
			var mid := (u0 + u1) / 2.0
			for s in secs:
				var sd: Dictionary = s
				if mid > float(sd["s0"]) and mid < float(sd["s1"]):
					var bl: Array = breaks[str(sd["id"])]
					bl.append(segs.size() - 1)
	# rubble circles at both ends of a static breach
	var down: bool = plan["down"]
	for c in plan["cuts"]:
		var ca: Array = c
		if not down and str(ca[2]) == "broken" and float(ca[1]) - float(ca[0]) >= 5.0:
			for e in [float(ca[0]) + 1.3, float(ca[1]) - 1.3]:
				var q: Vector2 = _locate(pts, cum, float(e))["pos"]
				circles.append([q.x, q.y, 0.9])
	# gates
	var gates: Dictionary = out["gates"]
	for g in plan["gates"]:
		var gd: Dictionary = g
		var def: Dictionary = GATES[str(gd["kind"])]
		var gs := _gate_segments(def, gd["pos"], gd["dir"], bool(gd["open"]), 1.0)
		var base := segs.size()
		var idx: Array = []
		var ls: Array = gs["leaves"]
		for l in ls:
			idx.append(base + int(l))
		segs.append_array(gs["segments"])
		gates[str(gd["id"])] = idx
		if not breaks.has(str(gd["id"])):
			breaks[str(gd["id"])] = idx.duplicate()
	# towers
	for t in plan["towers"]:
		var td: Dictionary = t
		var d: Vector2 = td["dir"]
		var o: Vector2 = td["pos"]
		var first := segs.size()
		if str(td["kind"]) == "corner_tower":
			var n := Vector2(-d.y, d.x)
			for b in _rect_bands(o, d, n, 3.6, 3.6, 1.3):
				segs.append(b)
		else:
			var tb := float(TOWERS["watchtower"]["base"])
			for sx in [-1.0, 1.0]:
				for sz in [-1.0, 1.0]:
					var q := _wf(o, d, sx * tb, sz * tb)
					segs.append([q.x, q.y, q.x, q.y, 0.55])
		if str(td["id"]) != "":
			var all2: Array = []
			for i in range(first, segs.size()):
				all2.append(i)
			breaks[str(td["id"])] = all2
	# stairs: the wedge on the inside
	for s in plan["stairs"]:
		var sd2: Dictionary = s
		var d2: Vector2 = sd2["dir"]
		var o2: Vector2 = sd2["pos"]
		var a2 := _wf(o2, d2, -STAIR_L / 2.0 + 1.4, float(plan["t"]) / 2.0 + 1.5)
		var b3 := _wf(o2, d2, STAIR_L / 2.0 - 1.4, float(plan["t"]) / 2.0 + 1.5)
		segs.append([a2.x, a2.y, b3.x, b3.y, 1.4])
	# start "down": every segment of this wall is blocked only after raise(); world-core starts them open
	if down:
		var rz: Array = out["raise"]
		for i in segs.size():
			rz.append(i)
	return out

# ---------------------------------------------------------------------------------------------------------------- mesh merging

## remaps y: m = [a0, b0, a1, b1, ...] (a sorted ascending, b = new heights); below a0 identity, above the last pair a shift. Returns (new y, slope)
static func _ymap(y: float, m: PackedFloat32Array) -> Vector2:
	var n := int(m.size() * 0.5)
	if n == 0 or y <= m[0]:
		return Vector2(y, 1.0)
	for k in range(n - 1):
		var a0 := m[2 * k]
		var a1 := m[2 * k + 2]
		if y <= a1:
			var s := (m[2 * k + 3] - m[2 * k + 1]) / maxf(a1 - a0, 1e-5)
			return Vector2(m[2 * k + 1] + (y - a0) * s, maxf(s, 0.05))
	return Vector2(y + (m[2 * n - 1] - m[2 * n - 2]), 1.0)

static func _acc_for(accs: Dictionary, mat: String, tag: String) -> Acc:
	var key := mat + "|" + tag
	if not accs.has(key):
		var a := Acc.new()
		a.mat = mat
		accs[key] = a
	return accs[key]

static func _acc_add(acc: Acc, mesh: ArrayMesh, xf: Transform3D, kx: float, kz: float, ym: PackedFloat32Array) -> void:
	var arr := mesh.surface_get_arrays(0)
	var vs: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
	var ns: PackedVector3Array = arr[Mesh.ARRAY_NORMAL]
	var uvs: PackedVector2Array = arr[Mesh.ARRAY_TEX_UV]
	var cs: PackedColorArray = arr[Mesh.ARRAY_COLOR]
	var ix: PackedInt32Array = arr[Mesh.ARRAY_INDEX]
	var base := acc.v.size()
	var identity_y := ym.is_empty()
	for k in vs.size():
		var p := vs[k]
		var yy := p.y
		var sl := 1.0
		if not identity_y:
			var r := _ymap(p.y, ym)
			yy = r.x
			sl = r.y
		acc.v.append(xf * Vector3(p.x * kx, yy, p.z * kz))
		var nn := ns[k]
		var nw := Vector3(nn.x / kx, nn.y / sl, nn.z / kz).normalized()
		acc.n.append(xf.basis * nw)
		acc.uv.append(uvs[k])
		acc.c.append(cs[k])
	for k in ix.size():
		acc.i.append(ix[k] + base)

static func _acc_node(acc: Acc, nm: String) -> MeshInstance3D:
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = acc.v
	arr[Mesh.ARRAY_NORMAL] = acc.n
	arr[Mesh.ARRAY_TEX_UV] = acc.uv
	arr[Mesh.ARRAY_COLOR] = acc.c
	arr[Mesh.ARRAY_INDEX] = acc.i
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	var mi := MeshInstance3D.new()
	mi.name = nm
	mi.mesh = m
	mi.material_override = WorldTrims.material(acc.mat)
	return mi

## the parts of one module (name prefix before the dot) of a loaded kit
static func _module(kit: Dictionary, prefix: String) -> Array:
	var out: Array = []
	if kit.is_empty():
		return out
	var parts: Dictionary = kit["parts"]
	for pn in parts:
		var nm := str(pn)
		if nm == prefix or nm.begins_with(prefix + "."):
			out.append(parts[pn])
	return out

static func _place_module(accs: Dictionary, tag: String, kit: Dictionary, prefix: String, xf: Transform3D, kx: float, kz: float, ym: PackedFloat32Array) -> void:
	for part in _module(kit, prefix):
		var pd: Dictionary = part
		var acc := _acc_for(accs, str(pd["mat"]), tag)
		_acc_add(acc, pd["mesh"], xf, kx, kz, ym)

static func _frame(pos: Vector3, yaw: float) -> Transform3D:
	return Transform3D(Basis(Vector3.UP, yaw), pos)

static func _nodes(accs: Dictionary, parent: Node3D, prefix: String) -> Array:
	var out: Array = []
	for key in accs:
		var a: Acc = accs[key]
		var tag := str(key).get_slice("|", 1)
		var mi := _acc_node(a, "%s_%s_%s" % [prefix, tag, a.mat])
		parent.add_child(mi)
		out.append(mi)
	return out

# ---------------------------------------------------------------------------------------------------------------- effects

static func _fx_call(ctx: WorldCtx, fn: String, parent: Node3D, pos: Vector3, size: float, kind: String = "") -> Node3D:
	if ctx == null or ctx.fx == null or not ctx.fx.has_method(fn):
		return null
	var h: Variant
	if kind == "":
		h = ctx.fx.call(fn, parent, pos, size)
	else:
		h = ctx.fx.call(fn, parent, pos, size, kind)
	if h is Node3D:
		return h
	return null

static func _dust(ctx: WorldCtx, parent: Node3D, pos: Vector3, size: float) -> void:
	var h := _fx_call(ctx, "smoke_at", parent, pos, size)
	if h != null and parent.is_inside_tree():
		parent.get_tree().create_timer(4.0).timeout.connect(func() -> void:
			if is_instance_valid(h):
				h.queue_free())

# ---------------------------------------------------------------------------------------------------------------- gates and towers

## Loads a kit file; parts whose name starts with leaf_l / leaf_r become two pivot nodes (hinge), everything else is merged per material (optionally y-remapped).
static func _kit_node(file: String, ym: PackedFloat32Array) -> Dictionary:
	var root := Node3D.new()
	root.name = file
	var kit := WorldKitMesh.load_kit(file)
	var res := {"node": root, "leaf_l": null, "leaf_r": null}
	if kit.is_empty():
		return res
	var accs := {}
	var parts: Dictionary = kit["parts"]
	for pn in parts:
		var nm := str(pn)
		var pd: Dictionary = parts[pn]
		if nm.begins_with("leaf_l") or nm.begins_with("leaf_r"):
			var key := "leaf_l" if nm.begins_with("leaf_l") else "leaf_r"
			var pivot_node: Node3D = res[key]
			var pv: Vector3 = pd["pivot"]
			if pivot_node == null:
				pivot_node = Node3D.new()
				pivot_node.name = key
				pivot_node.position = pv
				root.add_child(pivot_node)
				res[key] = pivot_node
			var src: ArrayMesh = pd["mesh"]
			var acc := Acc.new()
			acc.mat = str(pd["mat"])
			_acc_add(acc, src, Transform3D(Basis.IDENTITY, -pv), 1.0, 1.0, PackedFloat32Array())
			var mi := _acc_node(acc, nm)
			mi.position = Vector3.ZERO
			pivot_node.add_child(mi)
		else:
			_acc_add(_acc_for(accs, str(pd["mat"]), "s"), pd["mesh"], Transform3D.IDENTITY, 1.0, 1.0, ym)
	_nodes(accs, root, "k")
	return res

static func _gate_visual(kind: String, wall_h: float) -> Dictionary:
	var def: Dictionary = GATES[kind]
	var ym := PackedFloat32Array()
	if kind == "postern" and absf(wall_h - 7.0) > 0.05:
		ym = PackedFloat32Array([3.4, 3.4, 7.05, 7.05 + (wall_h - 7.0)])
	return _kit_node(str(def["file"]), ym)

## Gate piece in a frame (origin, direction d): the passage runs along local z. For landmarks flip = true turns the frame by 180 degrees.
static func _make_gate(kind: String, id: String, open: bool, ctx: WorldCtx, wall_h: float) -> WorldPiece:
	var def: Dictionary = GATES[kind]
	var piece := WorldPiece.new()
	piece.piece_id = id
	piece.piece_type = "gate_" + kind
	var vis := _gate_visual(kind, wall_h)
	var node: Node3D = vis["node"]
	piece.add_child(node)
	var ll: Node3D = vis["leaf_l"]
	var lr: Node3D = vis["leaf_r"]
	var ang := deg_to_rad(float(def["angle"]))
	# the leaves swing to the inside (+z): left leaf (hinge at -x) turns by -angle about y, right leaf by +angle (100 degrees, 2.2 s)
	if open:
		piece.is_open = true
		if ll != null:
			ll.rotation.y = -ang
		if lr != null:
			lr.rotation.y = ang
	var rub := WorldKitMesh.instance("rubble_gate")
	rub.visible = false
	var sc := float(def["p"]) / 5.0
	rub.scale = Vector3(sc, 1.0, sc * 0.8)
	rub.position = Vector3(0, 0, -float(def["yd"]))
	piece.add_child(rub)
	piece.on_open = func() -> void:
		if ll == null or piece.broken or not piece.is_inside_tree():
			return
		var tw := piece.create_tween().set_parallel(true).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
		tw.tween_property(ll, "rotation:y", -ang, 2.2)
		tw.tween_property(lr, "rotation:y", ang, 2.2)
	piece.on_close = func() -> void:
		if ll == null or piece.broken or not piece.is_inside_tree():
			return
		var tw2 := piece.create_tween().set_parallel(true).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
		tw2.tween_property(ll, "rotation:y", 0.0, 2.2)
		tw2.tween_property(lr, "rotation:y", 0.0, 2.2)
	piece.on_break = func() -> void:
		if ll != null:
			ll.visible = false
		if lr != null:
			lr.visible = false
		rub.visible = true
		piece.is_open = true
		_dust(ctx, piece, Vector3(0, 2.0, -float(def["yd"])), 6.0)
	return piece

static func _tower_height(type: String, params: Dictionary) -> float:
	var d: Dictionary = TOWERS[type]
	var h := float(params.get("height", d["h"]))
	if type == "watchtower":
		return clampf(h, 8.0, 14.0)
	if type == "corner_tower":
		return clampf(h, 10.0, 20.0)
	return clampf(h, 8.0, 14.0)

static func _tower_ymap(type: String, h: float) -> PackedFloat32Array:
	var d: Dictionary = TOWERS[type]
	var dh := h - float(d["h"])
	if absf(dh) < 0.05:
		return PackedFloat32Array()
	if type == "watchtower":
		var hp := float(d["hp"])
		return PackedFloat32Array([0.0, 0.0, hp - 0.3, hp - 0.3 + dh])
	if type == "corner_tower":
		var hb := float(d["hb"])
		return PackedFloat32Array([1.2, 1.2, hb - 0.7, hb - 0.7 + dh])
	var hb2 := float(d["hb"])
	return PackedFloat32Array([0.5, 0.5, hb2 - 0.7, hb2 - 0.7 + dh])

static func _make_tower(type: String, id: String, params: Dictionary, ctx: WorldCtx, flip: bool) -> WorldPiece:
	var d: Dictionary = TOWERS[type]
	var piece := WorldPiece.new()
	piece.piece_id = id
	piece.piece_type = type
	var h := _tower_height(type, params)
	var vis := _kit_node(str(d["file"]), _tower_ymap(type, h))
	var node: Node3D = vis["node"]
	if flip:
		node.rotation.y = PI
	piece.add_child(node)
	var rub := WorldKitMesh.instance("rubble_tower")
	rub.visible = false
	var rs := 1.0 if type != "watchtower" else 0.7
	rub.scale = Vector3.ONE * rs
	if flip:
		rub.rotation.y = PI
	piece.add_child(rub)
	var fires: Array = []
	piece.on_ignite = func() -> void:
		for f in d["fire"]:
			var fa: Array = f
			var hdl := _fx_call(ctx, "fire_at", piece, Vector3(float(fa[0]), float(fa[1]) * h / float(d["h"]), float(fa[2])), float(fa[3]))
			if hdl != null:
				fires.append(hdl)
		if type == "beacon":
			var sm := _fx_call(ctx, "smoke_at", piece, Vector3(0, 11.0, 0), 5.0)
			if sm != null:
				fires.append(sm)
	piece.on_extinguish = func() -> void:
		for hdl in fires:
			if is_instance_valid(hdl):
				(hdl as Node).queue_free()
		fires.clear()
	piece.on_break = func() -> void:
		node.visible = false
		rub.visible = true
		piece.on_extinguish.call()
		_dust(ctx, piece, Vector3(0, 2.5, 0), 8.0)
	return piece

# ---------------------------------------------------------------------------------------------------------------- landmarks

static func build(type: String, p: Dictionary, ctx: WorldCtx) -> WorldPiece:
	var params := _params(p)
	var id := str(p.get("id", ""))
	var piece: WorldPiece
	if type == "gate_tower":
		var kind := str(params.get("kind", "great"))
		if not GATES.has(kind):
			kind = "great"
		piece = _make_gate(kind, id, bool(params.get("open", false)), ctx, 7.0)
		var holder := Node3D.new()
		holder.name = "frame"
		holder.rotation.y = PI    # the gate's outside (kit -z) looks along +z at yaw 0
		for c in piece.get_children():
			piece.remove_child(c)
			holder.add_child(c)
		piece.add_child(holder)
	elif TOWERS.has(type):
		piece = _make_tower(type, id, params, ctx, true)
		if bool(params.get("burning", false)):
			piece.ignite()
	elif BRIDGES.has(type):
		piece = _make_bridge(type, id, params, ctx)
	else:
		piece = WorldPiece.new()
	piece.piece_id = id
	piece.piece_type = type
	piece.team = int(p.get("team", -1))
	var pos := _pos(p)
	var py := 0.0 if BRIDGES.has(type) else _ground(ctx, pos.x, pos.y)
	piece.position = Vector3(pos.x, py, pos.y)
	piece.rotation.y = float(p.get("yaw", 0.0))
	piece.scale = Vector3.ONE * float(p.get("scale", 1.0))
	if ctx != null and id != "":
		ctx.pieces[id] = piece
	return piece

static func _make_bridge(type: String, _id: String, params: Dictionary, _ctx: WorldCtx) -> WorldPiece:
	var d: Dictionary = BRIDGES[type]
	var piece := WorldPiece.new()
	var len_ := clampf(float(params.get("length", d["len"])), float(d["lmin"]), float(d["lmax"]))
	var wid := clampf(float(params.get("width", d["w"])), 2.0, 12.0)
	var kit := WorldKitMesh.load_kit(str(d["file"]))
	var span := float(d["span"])
	var abut := float(d["abut"])
	var run := len_ - 2.0 * abut
	var n := maxi(1, int(round(run / span)))
	var kz := run / (float(n) * span)
	var kx := wid / float(d["w"])
	var accs := {}
	var ym := PackedFloat32Array()
	for i in n:
		var z := -run / 2.0 + (float(i) + 0.5) * run / float(n)
		_place_module(accs, "b", kit, "span", Transform3D(Basis.IDENTITY, Vector3(0, 0, z)), kx, kz, ym)
	_place_module(accs, "b", kit, "abut", Transform3D(Basis.IDENTITY, Vector3(0, 0, run / 2.0)), kx, 1.0, ym)
	_place_module(accs, "b", kit, "abut", Transform3D(Basis(Vector3.UP, PI), Vector3(0, 0, -run / 2.0)), kx, 1.0, ym)
	var holder := Node3D.new()
	holder.name = "bridge"
	holder.rotation.y = PI
	piece.add_child(holder)
	_nodes(accs, holder, "br")
	return piece

# ---------------------------------------------------------------------------------------------------------------- wall build

static func _module_name(style: String, h: float, idx: int) -> String:
	var st := _style(style)
	if bool(st["ruin"]):
		return "seg_" + "abc".substr(idx % 3, 1)
	var hs: Array = st["h"]
	var best := 0
	for k in range(1, 3):
		if absf(float(hs[k]) - h) < absf(float(hs[best]) - h):
			best = k
	return "seg_" + "abc".substr(best, 1)

static func _wall_ymap(style: String, mod_h: float, h: float) -> PackedFloat32Array:
	var st := _style(style)
	var dh := h - mod_h
	if absf(dh) < 0.02:
		return PackedFloat32Array()
	var zp := float(st["zp"])
	var par := float(st["par"])
	if par <= 0.0:
		return PackedFloat32Array([0.0, 0.0, mod_h, mod_h + dh])
	var zw := mod_h - par
	return PackedFloat32Array([zp, zp, zw, zw + dh, mod_h, mod_h + dh])

static func _module_h(style: String, nm: String) -> float:
	var hs: Array = _style(style)["h"]
	return float(hs["abc".find(nm.substr(nm.length() - 1, 1))])

static func build_wall(w: Dictionary, ctx: WorldCtx) -> WorldPiece:
	var piece := WallPiece.new()
	piece.piece_type = "wall"
	var plan := wall_plan(w)
	if not bool(plan["ok"]):
		return piece
	var wid := str(plan["id"])
	piece.piece_id = wid
	var style: String = plan["style"]
	var h_eff: float = plan["h"]
	var t_eff: float = plan["t"]
	var st := _style(style)
	var kit := WorldKitMesh.load_kit("wall_" + style)
	var pts: Array[Vector2] = plan["pts"]
	var cum: Array[float] = plan["cum"]
	var total: float = plan["total"]
	var kz := t_eff / float(st["t"])
	var secs: Array = plan["sections"]
	var accs := {}
	var broken_accs := {}
	var sec_accs := {}
	var counter := [0]
	for s in secs:
		var sd: Dictionary = s
		sec_accs[str(sd["id"])] = {}
	var pier_half := float(st["pier"]) / 2.0 - 0.1
	var seed_i := int(w.get("seed", 1))
	# ---- the solid runs
	for run in plan["runs"]:
		var ra: Array = run
		var a := float(ra[0])
		var b := float(ra[1])
		var kind_a := str(ra[2])
		var kind_b := str(ra[3])
		if b - a < 0.8:
			continue
		var res_a := 0.0
		var res_b := 0.0
		if a <= 0.01 or kind_a == "free":
			_end_cap(accs, kit, style, pts, cum, a, 0.5, false, h_eff, kz, ctx)
			res_a = 1.0
		elif kind_a == "broken":
			_broken_end(accs, kit, style, pts, cum, a + 1.5, true, h_eff, kz, ctx)
			res_a = 3.0
		if b >= total - 0.01 or kind_b == "free":
			_end_cap(accs, kit, style, pts, cum, b, -0.5, false, h_eff, kz, ctx)
			res_b = 1.0
		elif kind_b == "broken":
			_broken_end(accs, kit, style, pts, cum, b - 1.5, false, h_eff, kz, ctx)
			res_b = 3.0
		var a2 := a + res_a
		var b2 := b - res_b
		if b2 - a2 < 0.8:
			continue
		_fill_run(accs, sec_accs, kit, style, pts, cum, a2, b2, pier_half, h_eff, kz, secs, counter, seed_i, ctx)
	# ---- stairs modules
	for s in plan["stairs"]:
		var sd2: Dictionary = s
		var d: Vector2 = sd2["dir"]
		var o: Vector2 = sd2["pos"]
		var yaw := atan2(-d.y, d.x)
		var mh := _module_h(style, "seg_b")
		_place_module(accs, "m", kit, "stairs", _frame(Vector3(o.x, _ground(ctx, o.x, o.y), o.y), yaw), 1.0, kz, _wall_ymap(style, mh, h_eff))
	# ---- the static breaches: rubble in the middle of the gap
	for c in plan["cuts"]:
		var ca: Array = c
		if str(ca[2]) == "broken":
			var gap := float(ca[1]) - float(ca[0])
			if gap > 4.0:
				var loc := _locate(pts, cum, (float(ca[0]) + float(ca[1])) / 2.0)
				var q: Vector2 = loc["pos"]
				var dd: Vector2 = loc["dir"]
				_place_module(accs, "m", kit, "breach", _frame(Vector3(q.x, _ground(ctx, q.x, q.y), q.y), atan2(-dd.y, dd.x)), minf(1.6, gap / 5.0), kz, PackedFloat32Array())
	# ---- dynamic breaks: broken composition (hidden until break_down)
	var piece_secs := {}
	for s in secs:
		var sd3: Dictionary = s
		var s0 := float(sd3["s0"])
		var s1 := float(sd3["s1"])
		var bacc := {}
		var len_s := s1 - s0
		if len_s >= 7.0:
			_broken_end(bacc, kit, style, pts, cum, s0 + 1.5, true, h_eff, kz, ctx)
			_broken_end(bacc, kit, style, pts, cum, s1 - 1.5, false, h_eff, kz, ctx)
			var loc2 := _locate(pts, cum, (s0 + s1) / 2.0)
			var q2: Vector2 = loc2["pos"]
			var dd2: Vector2 = loc2["dir"]
			_place_module(bacc, "b", kit, "breach", _frame(Vector3(q2.x, _ground(ctx, q2.x, q2.y), q2.y), atan2(-dd2.y, dd2.x)), minf(1.6, (len_s - 6.0) / 3.0 + 0.8), kz, PackedFloat32Array())
		else:
			var loc3 := _locate(pts, cum, (s0 + s1) / 2.0)
			var q3: Vector2 = loc3["pos"]
			var dd3: Vector2 = loc3["dir"]
			_place_module(bacc, "b", kit, "breach", _frame(Vector3(q3.x, _ground(ctx, q3.x, q3.y), q3.y), atan2(-dd3.y, dd3.x)), 1.0, kz, PackedFloat32Array())
		broken_accs[str(sd3["id"])] = bacc
	# ---- materialise the meshes
	var down: bool = plan["down"]
	var lift := Node3D.new()
	lift.name = "lift"
	piece.add_child(lift)
	piece.lift = lift
	piece.fx_ctx = ctx
	var root := Node3D.new()
	root.name = "wall"
	lift.add_child(root)
	_nodes_chunked(accs, root, "w")
	for s in secs:
		var sd4: Dictionary = s
		var sid := str(sd4["id"])
		var sp := WorldPiece.new()
		sp.piece_id = sid
		sp.piece_type = "wall_section"
		var hold_ok := Node3D.new()
		var hold_br := Node3D.new()
		hold_br.visible = false
		sp.add_child(hold_ok)
		sp.add_child(hold_br)
		_nodes(sec_accs[sid], hold_ok, "s")
		_nodes(broken_accs[sid], hold_br, "b")
		sp.on_break = func() -> void:
			hold_ok.visible = false
			hold_br.visible = true
			var loc4 := _locate(pts, cum, (float(sd4["s0"]) + float(sd4["s1"])) / 2.0)
			var q4: Vector2 = loc4["pos"]
			_dust(ctx, sp, Vector3(q4.x, _ground(ctx, q4.x, q4.y) + 3.0, q4.y), 7.0)
		lift.add_child(sp)
		piece_secs[sid] = sp
		if ctx != null:
			ctx.pieces[sid] = sp
	# ---- gates
	var gdefs: Array = plan["gates"]
	for g in gdefs:
		var gd: Dictionary = g
		var gp := _make_gate(str(gd["kind"]), str(gd["id"]), bool(gd["open"]), ctx, h_eff)
		var d3: Vector2 = gd["dir"]
		var o3: Vector2 = gd["pos"]
		gp.position = Vector3(o3.x, _ground(ctx, o3.x, o3.y), o3.y)
		gp.rotation.y = atan2(-d3.y, d3.x)
		lift.add_child(gp)
		if ctx != null:
			ctx.pieces[str(gd["id"])] = gp
	# ---- towers
	for t in plan["towers"]:
		var td: Dictionary = t
		var tp := _make_tower(str(td["kind"]), str(td["id"]), {"height": float(td["height"])} if float(td["height"]) > 0.0 else {}, ctx, false)
		var d4: Vector2 = td["dir"]
		var o4: Vector2 = td["pos"]
		tp.position = Vector3(o4.x, _ground(ctx, o4.x, o4.y), o4.y)
		tp.rotation.y = atan2(-d4.y, d4.x)
		lift.add_child(tp)
		if ctx != null and str(td["id"]) != "":
			ctx.pieces[str(td["id"])] = tp
	# ---- start "down": the whole wall waits below the ground until raise()
	if down:
		var tall := h_eff
		for g in gdefs:
			var gdd: Dictionary = g
			if str(gdd["kind"]) != "postern":
				tall = maxf(tall, float(GATES[str(gdd["kind"])]["h"]))
		for t in plan["towers"]:
			var tdd: Dictionary = t
			tall = maxf(tall, float(TOWERS[str(tdd["kind"])]["h"]))
		piece.drop = tall + 0.6
		lift.position.y = -piece.drop
		piece.raised = false
		var nd := clampi(int(ceil(total / 6.0)), 1, 8)
		for i in nd:
			var lc := _locate(pts, cum, total * (float(i) + 0.5) / float(nd))
			var qd: Vector2 = lc["pos"]
			piece.dust_pts.append(Vector3(qd.x, _ground(ctx, qd.x, qd.y) + 0.3, qd.y))
	# ---- ladders (decoration) and fire
	_ladders(lift, w, plan, ctx)
	var flames: Array = []
	var fire_pts: Array = []
	for t in ([] if down else w.get("burning", [])):
		var loc5 := _locate(pts, cum, clampf(float(t), 0.0, 1.0) * total)
		var q5: Vector2 = loc5["pos"]
		fire_pts.append(Vector3(q5.x, _ground(ctx, q5.x, q5.y) + h_eff, q5.y))
	piece.on_ignite = func() -> void:
		for fp in fire_pts:
			var hdl := _fx_call(ctx, "fire_at", piece, fp, 3.0)
			if hdl != null:
				flames.append(hdl)
	piece.on_extinguish = func() -> void:
		for hdl in flames:
			if is_instance_valid(hdl):
				(hdl as Node).queue_free()
		flames.clear()
	piece.on_break = func() -> void:
		for sid2 in piece_secs:
			(piece_secs[sid2] as WorldPiece).break_down()
	if not fire_pts.is_empty():
		piece.ignite()
	if ctx != null and wid != "":
		ctx.pieces[wid] = piece
	return piece

static func _nodes_chunked(accs: Dictionary, parent: Node3D, prefix: String) -> void:
	_nodes(accs, parent, prefix)

## module placement helpers --------------------------------------------------------------------------------------------

static func _end_cap(accs: Dictionary, kit: Dictionary, style: String, pts: Array[Vector2], cum: Array[float], s: float, off: float, _unused: bool, h: float, kz: float, ctx: WorldCtx) -> void:
	var loc := _locate(pts, cum, clampf(s + off, 0.0, cum[cum.size() - 1]))
	var q: Vector2 = loc["pos"]
	var d: Vector2 = loc["dir"]
	var mh := _module_h(style, "seg_b")
	_place_module(accs, "m", kit, "end", _frame(Vector3(q.x, _ground(ctx, q.x, q.y), q.y), atan2(-d.y, d.x)), 1.0, kz, _wall_ymap(style, mh, h))

## broken end (3 m): left = true when the wall continues to the right of the module (the closed face points to -s)
static func _broken_end(accs: Dictionary, kit: Dictionary, style: String, pts: Array[Vector2], cum: Array[float], s: float, left: bool, h: float, kz: float, ctx: WorldCtx) -> void:
	var loc := _locate(pts, cum, clampf(s, 0.0, cum[cum.size() - 1]))
	var q: Vector2 = loc["pos"]
	var d: Vector2 = loc["dir"]
	var mh := _module_h(style, "seg_b")
	var nm := "endbkl" if left else "endbk"
	_place_module(accs, "m", kit, nm, _frame(Vector3(q.x, _ground(ctx, q.x, q.y), q.y), atan2(-d.y, d.x)), 1.0, kz, _wall_ymap(style, mh, h))

static func _fill_run(accs: Dictionary, sec_accs: Dictionary, kit: Dictionary, style: String, pts: Array[Vector2], cum: Array[float], a: float, b: float,
		pier_half: float, h: float, kz: float, secs: Array, counter: Array, seed_i: int, ctx: WorldCtx) -> void:
	# split at the vertices that lie inside the run
	var marks: Array = [a]
	for i in range(1, pts.size() - 1):
		if cum[i] > a + 0.3 and cum[i] < b - 0.3:
			marks.append(cum[i])
	marks.append(b)
	var piers: Array = []
	for k in range(marks.size() - 1):
		var u0 := float(marks[k])
		var u1 := float(marks[k + 1])
		var corner0 := k > 0
		var corner1 := k < marks.size() - 2
		if corner0:
			var vi := _vertex_index(cum, u0)
			if _turn(pts, vi) < MAX_ANGLE_STRAIGHT:
				corner0 = false
			else:
				u0 += pier_half
				piers.append(vi)
		if corner1:
			var vj := _vertex_index(cum, u1)
			if _turn(pts, vj) < MAX_ANGLE_STRAIGHT:
				corner1 = false
			else:
				u1 -= pier_half
		var ln := u1 - u0
		if ln < 0.8:
			continue
		var n := maxi(1, int(round(ln / SEG_L)))
		var mlen := ln / float(n)
		var kx := mlen / SEG_L
		var loc := _locate(pts, cum, (u0 + u1) / 2.0)
		var d: Vector2 = loc["dir"]
		var yaw := atan2(-d.y, d.x)
		for m in n:
			var sm := u0 + mlen * (float(m) + 0.5)
			var pos := pts[int(loc["edge"])] + d * (sm - cum[int(loc["edge"])])
			var idx: int = counter[0] + seed_i
			counter[0] += 1
			var mod := _module_name(style, h, idx)
			var mh := _module_h(style, mod)
			var tag := "m"
			var target := accs
			for s in secs:
				var sd: Dictionary = s
				if sm > float(sd["s0"]) and sm < float(sd["s1"]):
					target = sec_accs[str(sd["id"])]
					tag = "s"
			_place_module(target, tag, kit, mod, _frame(Vector3(pos.x, _ground(ctx, pos.x, pos.y), pos.y), yaw), kx, kz, _wall_ymap(style, mh, h))
	for vi2 in piers:
		var q: Vector2 = pts[int(vi2)]
		var d_in := (pts[int(vi2)] - pts[int(vi2) - 1]).normalized()
		var mh2 := _module_h(style, "seg_b")
		_place_module(accs, "m", kit, "pier", _frame(Vector3(q.x, _ground(ctx, q.x, q.y), q.y), atan2(-d_in.y, d_in.x)), 1.0, kz, _wall_ymap(style, mh2, h))

static func _vertex_index(cum: Array[float], s: float) -> int:
	var best := 0
	for i in cum.size():
		if absf(cum[i] - s) < absf(cum[best] - s):
			best = i
	return best

## turn angle at vertex i (radians); 0 at the ends
static func _turn(pts: Array[Vector2], i: int) -> float:
	if i <= 0 or i >= pts.size() - 1:
		return 0.0
	var a := (pts[i] - pts[i - 1]).normalized()
	var b := (pts[i + 1] - pts[i]).normalized()
	return absf(a.angle_to(b))

static func _ladders(parent: Node3D, w: Dictionary, plan: Dictionary, ctx: WorldCtx) -> void:
	var lads: Array = w.get("ladders", [])
	if lads.is_empty():
		return
	var kit := WorldKitMesh.load_kit("wall_ladder")
	if kit.is_empty():
		return
	var pts: Array[Vector2] = plan["pts"]
	var cum: Array[float] = plan["cum"]
	var total: float = plan["total"]
	var h: float = plan["h"]
	var k := (h - 0.6) / 7.2
	var ym := PackedFloat32Array([0.0, 0.0, 7.2, 7.2 * k])
	var accs := {}
	var st := _style(str(plan["style"]))
	var face := float(plan["t"]) / 2.0 - (0.2 if float(st["par"]) > 0.0 else 0.0)
	for l in lads:
		var la: Array = l
		var t := clampf(float(la[0]), 0.0, 1.0)
		var cnt := maxi(1, int(la[1])) if la.size() > 1 else 1
		for i in cnt:
			var s := t * total + (float(i) - float(cnt - 1) / 2.0) * 1.6
			var loc := _locate(pts, cum, clampf(s, 0.0, total))
			var q: Vector2 = loc["pos"]
			var d: Vector2 = loc["dir"]
			var out := Vector2(d.y, -d.x)    # the outside is the left side: local -z = -(-d.y, d.x)
			var o := q + out * face
			_place_module(accs, "l", kit, "ladder", _frame(Vector3(o.x, _ground(ctx, o.x, o.y), o.y), atan2(-d.y, d.x)), 1.0, k, ym)
	var holder := Node3D.new()
	holder.name = "ladders"
	parent.add_child(holder)
	_nodes(accs, holder, "ld")

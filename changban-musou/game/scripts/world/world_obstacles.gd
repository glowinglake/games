class_name WorldObstacles
extends RefCounted
## What the AI must walk around, computed from the map block alone (owner: world-core). docs/MAP_KIT.md section 13.
## compute(map) is static, pure and deterministic (every random number comes from map.seed and the entry's own seed); NavMap calls it with the map block.
## The world builds its visuals from the very same plan() result (items, scatter points), so what you see is what blocks you.
## The result of plan() is cached per map content, so the second call (World after NavMap) costs nothing.
##
## Result keys (section 13): bounds, circles, segments, water, gates, breaks, ids.
## Extra keys for the world: items [{kind: wall|landmark|prop, type, id, p, w, circles, segments}], scatter [{type, id, pos, yaw, scale, params, seed, team}],
## cliffs [{side, inset, height, line}], water_list (the map.water entries plus the sea of terrain features).
## The "center" avoid rule uses map.bases / map.start when the map block has them, else the bases and start of the campaign whose map block matches (seed, theme, size).

const CELL := 8.0
const CENTER_R := 22.0
## Scatter kinds that stand above a person (trees, rocks, haystacks, tents, banners, carts) keep this far from the start point and every base, whatever
## the author wrote in `avoid`: no trunk or rock fills the first view. Authored landmarks and props are the author's; they are only reported (tests/world_plan_sim.gd).
const CLEAR_TALL := 12.0
const TALL_KINDS := ["pine", "pine_snow", "fir", "cypress", "broadleaf", "maple", "willow", "bamboo", "dead", "burnt", "boulder", "rock_cluster", "rock_spire",
	"haystack", "banner_pole", "tent", "tent_big", "tent_round", "cart", "wagon", "barricade"]
## Reeds on the fighting ground are cut to this share of their height (the hero is 1.8 m tall; flora reads params.hscale when it supports it).
const REED_PLAY_HSCALE := 0.55

static var _cache_hash := 0
static var _cache := {}

## Section 13 dictionary (plus the extra keys).
static func compute(map: Dictionary) -> Dictionary:
	return plan(map)

static func plan(map: Dictionary) -> Dictionary:
	var h := map.hash()
	if h == _cache_hash and not _cache.is_empty():
		return _cache
	var b := Builder.new()
	b.begin(map)
	while not b.step():
		pass
	store(map, b.result())
	return _cache

## Starts a sliced build: call step() on the builder until it returns true, then store(map, builder.result()).
## Returns null when the plan is cached already (use plan(map) then).
static func begin_sliced(map: Dictionary) -> Builder:
	if map.hash() == _cache_hash and not _cache.is_empty():
		return null
	var b := Builder.new()
	b.begin(map)
	return b

static func store(map: Dictionary, res: Dictionary) -> void:
	_cache_hash = map.hash()
	_cache = res

## map.water plus a sea entry for every terrain feature {type: "sea", side} that has no sea entry on that side (same rule as WorldWater).
static func water_list(map: Dictionary) -> Array:
	var out: Array = []
	var raw: Variant = map.get("water", [])
	if raw is Array:
		for w in raw as Array:
			if w is Dictionary:
				out.append(w)
	var terr: Variant = map.get("terrain", [])
	if terr is Array:
		for t in terr as Array:
			if not t is Dictionary:
				continue
			var td := t as Dictionary
			if str(td.get("type", "")) != "sea":
				continue
			var side := str(td.get("side", "s"))
			var have := false
			for e in out:
				var ed: Dictionary = e
				if str(ed.get("kind", "")) == "sea" and str(ed.get("side", "s")) == side:
					have = true
			if not have:
				out.append({"kind": "sea", "side": side, "depth": float(td.get("depth", 8.0))})
	return out

static var _extras_cache := {}

## Bases and start for the "center" avoid rule and the clear zone of tall scatter. Order: an explicit map.bases / map.start in the block; what World registered for
## this very map block (register_extras, from the campaign id it was given); the campaign whose map block is identical (same hash); the campaign with the same
## seed + theme + size. Returns {"bases": Array, "start": Dictionary} (empty when nothing matches).
static func campaign_extras(map: Dictionary) -> Dictionary:
	var h := map.hash()
	if _extras_cache.has(h):
		return _extras_cache[h]
	var out := {}
	if not map.has("bases") and not map.has("start"):
		var by_shape := {}
		for id in GameData.campaign_ids():
			var c := GameData.campaign(id)
			var mm: Dictionary = c.get("map", {})
			var pair := {"bases": c.get("bases", []), "start": c.get("start", {})}
			if mm.hash() == h:
				out = pair
				break
			if by_shape.is_empty() and int(mm.get("seed", -1)) == int(map.get("seed", -2)) and str(mm.get("theme", "")) == str(map.get("theme", "")) and mm.get("size", []) == map.get("size", []):
				by_shape = pair
		if out.is_empty():
			out = by_shape
	_extras_cache[h] = out
	return out

## World tells the plan which bases and start belong to a map block (it knows the campaign id): the plan then does not depend on a match by shape.
static func register_extras(map: Dictionary, bases: Array, start: Dictionary) -> void:
	if map.has("bases") or map.has("start") or (bases.is_empty() and start.is_empty()):
		return
	_extras_cache[map.hash()] = {"bases": bases, "start": start}

## Outlines of all water: WorldWater.polygons when the module exists (single source with the water mesh), else a plain version of the same:
## [{poly: [[x, z]...], shallow, ways, kind, level, rect: [x0, z0, x1, z1]}].
static func water_polygons(list: Array, size: Vector2) -> Array:
	if WorldTerrain.use_water_module:
		var v: Array = WorldWater.polygons(list, size)
		if not v.is_empty() or list.is_empty():
			return v
	var out: Array = []
	for w_v in list:
		var w := w_v as Dictionary
		var kind := str(w.get("kind", "river"))
		var poly := PackedVector2Array()
		if kind == "river":
			var o := WorldTerrain.river_outline(w.get("path", []) as Array, float(w.get("width", 20.0)))
			var c: PackedVector2Array = o["c"]
			var nr: PackedVector2Array = o["norm"]
			var hw: PackedFloat32Array = o["hw"]
			var right := PackedVector2Array()
			for i in c.size():
				poly.append(c[i] + nr[i] * hw[i])
				right.append(c[i] - nr[i] * hw[i])
			right.reverse()
			poly = poly + right
		elif kind == "sea":
			poly = WorldTerrain.sea_rect(str(w.get("side", "s")).substr(0, 1), size.x * 0.5, size.y * 0.5, 800.0)
		else:
			for q in w.get("poly", []):
				poly.append(_v2(q))
		if poly.size() < 3:
			continue
		var arr: Array = []
		var r0 := Rect2(poly[0], Vector2.ZERO)
		for p in poly:
			arr.append([p.x, p.y])
			r0 = r0.expand(p)
		out.append({"poly": arr, "shallow": bool(w.get("shallow", kind == "marsh")), "ways": (w.get("ways", []) as Array).duplicate(true), "kind": kind,
			"level": float(w.get("level", WorldTerrain.WATER_LEVEL)), "rect": [r0.position.x, r0.position.y, r0.end.x, r0.end.y]})
	return out

static func _v2(v: Variant, def := Vector2.ZERO) -> Vector2:
	if v is Vector2:
		return v as Vector2
	if v is Array and (v as Array).size() >= 2:
		return Vector2(float((v as Array)[0]), float((v as Array)[1]))
	return def

## [x0, z0, x1, z1] (any corner order) as a Rect2; an empty Rect2 when v is not such an array.
static func rect_of(v: Variant) -> Rect2:
	if not (v is Array) or (v as Array).size() < 4:
		return Rect2()
	var a: Array = v
	var x0 := minf(float(a[0]), float(a[2]))
	var z0 := minf(float(a[1]), float(a[3]))
	return Rect2(x0, z0, maxf(float(a[0]), float(a[2])) - x0, maxf(float(a[1]), float(a[3])) - z0)

## Placement dictionary of a landmark / prop entry (angles to radians).
static func placement(e: Dictionary, default_type := "") -> Dictionary:
	var prm: Variant = e.get("params", {})
	return {"id": str(e.get("id", "")), "type": str(e.get("type", default_type)), "pos": _v2(e.get("pos")), "yaw": deg_to_rad(float(e.get("yaw", 0.0))),
		"scale": float(e.get("scale", 1.0)), "params": prm if prm is Dictionary else {}, "seed": int(e.get("seed", 0)), "team": int(e.get("team", -1))}

static func _area(area: Dictionary, b: Array) -> Dictionary:
	# -> {"bb": Rect2, "kind": String, "a": Variant}
	if area.has("rect"):
		var a: Array = area["rect"]
		var x0 := minf(float(a[0]), float(a[2]))
		var z0 := minf(float(a[1]), float(a[3]))
		var x1 := maxf(float(a[0]), float(a[2]))
		var z1 := maxf(float(a[1]), float(a[3]))
		return {"bb": Rect2(x0, z0, x1 - x0, z1 - z0), "kind": "rect", "a": a}
	if area.has("circle"):
		var c: Array = area["circle"]
		var r := float(c[2])
		return {"bb": Rect2(float(c[0]) - r, float(c[1]) - r, r * 2.0, r * 2.0), "kind": "circle", "a": c}
	if area.has("ring"):
		var rg: Array = area["ring"]
		var r1 := float(rg[3])
		return {"bb": Rect2(float(rg[0]) - r1, float(rg[1]) - r1, r1 * 2.0, r1 * 2.0), "kind": "ring", "a": rg}
	if area.has("poly"):
		var pl := PackedVector2Array()
		for q in area["poly"]:
			pl.append(_v2(q))
		var bb := Rect2(pl[0], Vector2.ZERO)
		for p in pl:
			bb = bb.expand(p)
		return {"bb": bb, "kind": "poly", "a": pl}
	return {"bb": Rect2(float(b[0]), float(b[1]), float(b[2]) - float(b[0]), float(b[3]) - float(b[1])), "kind": "rect", "a": [b[0], b[1], b[2], b[3]]}

static func _in_area(ar: Dictionary, x: float, z: float) -> bool:
	match str(ar["kind"]):
		"rect":
			var bb: Rect2 = ar["bb"]
			return x >= bb.position.x and x <= bb.end.x and z >= bb.position.y and z <= bb.end.y
		"circle":
			var c: Array = ar["a"]
			return Vector2(x, z).distance_to(Vector2(float(c[0]), float(c[1]))) <= float(c[2])
		"ring":
			var rg: Array = ar["a"]
			var d := Vector2(x, z).distance_to(Vector2(float(rg[0]), float(rg[1])))
			return d >= float(rg[2]) and d <= float(rg[3])
		"poly":
			return WorldTerrain.point_in_poly(Vector2(x, z), ar["a"] as PackedVector2Array)
	return false

# ======================================================================================================== the builder (sliceable)

class Builder extends RefCounted:
	var map := {}
	var bounds: Array = [-100.0, -80.0, 100.0, 80.0]
	var circles: Array = []
	var segments: Array = []
	var water: Array = []
	var gates := {}
	var breaks := {}
	var raises := {}                ## wall id -> segment indices of a wall that starts "down" (they block only after the Director raised it)
	var ids := {}
	var items: Array = []
	var scatter: Array = []
	var cliffs: Array = []
	var _queue: Array = []          ## [[kind, index]]
	var _qi := 0
	var _grid := {}                 ## cell key -> Array of shape ids; shape id >= 0 circle index in _sh_c, < 0 segment ~index in _sh_s
	var _sh_c: Array = []           ## [x, z, r_margin]
	var _sh_s: Array = []           ## [x0, z0, x1, z1, half_margin]
	var _grid_ready := false
	var _roads: Array = []
	var _poly_water: Array = []     ## [{poly: PackedVector2Array, rect: Rect2}]
	var _sea_rects: Array = []
	var _blocked: Array = []
	var _clear: Array = []
	var _clear_tall: Array = []   ## start point and bases (CLEAR_TALL)
	var _half := Vector2(100.0, 80.0)

	func begin(m: Dictionary) -> void:
		map = m
		var size: Array = m.get("size", [200, 160])
		_half = Vector2(float(size[0]) * 0.5, float(size[1]) * 0.5)
		bounds = [-_half.x, -_half.y, _half.x, _half.y]
		_queue.clear()
		_qi = 0
		_queue.append(["water", 0])
		_queue.append(["terrain", 0])
		var walls: Array = m.get("walls", [])
		for i in walls.size():
			_queue.append(["wall", i])
		# chained fleet (red_cliffs): decks and the links between them become pieces
		var decks: Variant = m.get("decks", [])
		if decks is Array:
			for i in (decks as Array).size():
				_queue.append(["deck", i])
		var links: Variant = m.get("links", [])
		if links is Array:
			for i in (links as Array).size():
				_queue.append(["link", i])
		var lms: Array = m.get("landmarks", [])
		for i in lms.size():
			_queue.append(["landmark", i])
		var props: Array = m.get("props", [])
		for i in props.size():
			var e: Dictionary = props[i]
			if str(e.get("type", "")) == "scatter":
				_queue.append(["scatter", i])
			else:
				_queue.append(["prop", i])

	func result() -> Dictionary:
		return {"bounds": bounds, "circles": circles, "segments": segments, "water": water, "gates": gates, "breaks": breaks, "raises": raises, "ids": ids,
			"items": items, "scatter": scatter, "cliffs": cliffs, "water_list": WorldObstacles.water_list(map), "half": _half}

	func progress() -> float:
		return float(_qi) / float(maxi(_queue.size(), 1))

	## One unit of work (a wall, a landmark, a prop, one scatter entry). Returns true when everything is done.
	func step() -> bool:
		if _qi >= _queue.size():
			return true
		var q: Array = _queue[_qi]
		_qi += 1
		var k := str(q[0])
		var i := int(q[1])
		match k:
			"water":
				_do_water()
			"terrain":
				_do_terrain()
			"wall":
				_do_wall(i)
			"deck":
				_do_deck(i)
			"link":
				_do_link(i)
			"landmark":
				_do_piece((map.get("landmarks", []) as Array)[i] as Dictionary, "landmark")
			"prop":
				_do_prop((map.get("props", []) as Array)[i] as Dictionary)
			"scatter":
				_do_scatter((map.get("props", []) as Array)[i] as Dictionary, i)
		return _qi >= _queue.size()

	func _absorb(fp: Dictionary, item: Dictionary) -> void:
		var c0 := circles.size()
		var s0 := segments.size()
		for c in fp.get("circles", []):
			circles.append(c)
		for s in fp.get("segments", []):
			segments.append(s)
		var ci: Array = []
		for i in range(c0, circles.size()):
			ci.append(i)
		var si: Array = []
		for i in range(s0, segments.size()):
			si.append(i)
		item["circles"] = ci
		item["segments"] = si
		var gm: Dictionary = fp.get("gates", {})
		for gid in gm:
			var idx: Array = []
			for k in gm[gid]:
				idx.append(s0 + int(k))
			var pos: Variant = item.get("pos")
			gates[str(gid)] = {"segments": idx, "pos": [(pos as Vector2).x, (pos as Vector2).y] if pos is Vector2 else [0.0, 0.0]}
		# a wall that starts "down": its segments are listed under its id; they also stand in `gates` under that id as "open at the start",
		# so that the nav map's set_gate(id, false) (the raise_wall command) switches them on
		var rzv: Variant = fp.get("raise", [])
		var wid := str(item.get("id", ""))
		if wid != "" and rzv is Array and not (rzv as Array).is_empty():
			var rz: Array = []
			for k in rzv as Array:
				rz.append(s0 + int(k))
			raises[wid] = rz
			if not gates.has(wid):
				var cx := 0.0
				var cz := 0.0
				for si2 in rz:
					var sg: Array = segments[int(si2)]
					cx += (float(sg[0]) + float(sg[2])) * 0.5
					cz += (float(sg[1]) + float(sg[3])) * 0.5
				gates[wid] = {"segments": rz.duplicate(), "pos": [cx / float(rz.size()), cz / float(rz.size())]}
		var bm: Dictionary = fp.get("breaks", {})
		for bid in bm:
			var idx2: Array = []
			for k in bm[bid]:
				idx2.append(s0 + int(k))
			breaks[str(bid)] = idx2
		for wy in fp.get("ways", []):
			water.append({"poly": [], "shallow": false, "ways": [wy]})
		var id := str(item.get("id", ""))
		if id != "":
			var pv: Variant = item.get("pos")
			ids[id] = {"pos": [(pv as Vector2).x, (pv as Vector2).y] if pv is Vector2 else null, "circles": ci, "segments": si}

	func _do_water() -> void:
		var list := WorldObstacles.water_list(map)
		for e in WorldObstacles.water_polygons(list, _half * 2.0):
			var d: Dictionary = e
			water.append({"poly": d["poly"], "shallow": d["shallow"], "ways": d["ways"], "kind": d["kind"]})
		var seas: Array = []
		for e in list:
			if str((e as Dictionary).get("kind", "")) == "sea":
				seas.append(str((e as Dictionary).get("side", "s")).substr(0, 1))
		_poly_water.clear()
		for e in water:
			var d2: Dictionary = e
			var pl: Array = d2["poly"]
			if pl.size() >= 3:
				var pv := PackedVector2Array()
				for q in pl:
					pv.append(WorldObstacles._v2(q))
				var rc := Rect2(pv[0], Vector2.ZERO)
				for p in pv:
					rc = rc.expand(p)
				_poly_water.append({"poly": pv, "rect": rc})

	func _do_terrain() -> void:
		_blocked.clear()
		var feats: Variant = map.get("terrain", [])
		if feats is Array:
			for f in feats as Array:
				if not f is Dictionary:
					continue
				var fd: Dictionary = f
				var t := str(fd.get("type", ""))
				if t == "cliffs":
					var s := str(fd.get("side", "w")).substr(0, 1)
					var sides: Array = ["n", "s", "e", "w"] if s == "a" else [s]
					var ins := float(fd.get("inset", 0.0))
					for sd in sides:
						var ln := _cliff_line(str(sd), ins)
						cliffs.append({"side": sd, "inset": ins, "height": float(fd.get("height", 30.0)), "line": ln})
						segments.append([ln[0], ln[1], ln[2], ln[3], 1.0])
						_blocked.append(_cliff_band(str(sd), ins))
				elif t == "mound":
					var mp := WorldObstacles._v2(fd.get("pos"))
					var r := float(fd.get("radius", 8.0))
					circles.append([mp.x, mp.y, r])
					items.append({"kind": "mound", "type": "mound", "id": "", "pos": mp, "p": {}, "circles": [circles.size() - 1], "segments": []})
				elif t == "sea":
					var side := str(fd.get("side", "s")).substr(0, 1)
					_sea_rects.append(_sea_rect(side))
		for e in water:
			var d: Dictionary = e
			if str(d.get("kind", "")) == "sea":
				var pl: Array = d["poly"]
				if pl.size() >= 3:
					var pv := PackedVector2Array()
					for q in pl:
						pv.append(WorldObstacles._v2(q))
					var rc := Rect2(pv[0], Vector2.ZERO)
					for p in pv:
						rc = rc.expand(p)
					_sea_rects.append(rc)
		# roads (for the scatter) with the same Catmull-Rom as the ground baker
		_roads.clear()
		var rv: Variant = map.get("roads", [])
		if rv is Array:
			for r in rv as Array:
				var rd: Dictionary = r
				var path: Array = rd.get("path", [])
				if path.size() >= 2:
					_roads.append({"line": WorldTerrain.catmull(path, 8), "hw": float(rd.get("width", 4.0)) * 0.5 + 1.0})
		# the clear zones of the "center" avoid rule
		_clear.clear()
		_clear_tall.clear()
		_clear.append(Vector2.ZERO)
		var ex := WorldObstacles.campaign_extras(map)
		var bs: Variant = map.get("bases", ex.get("bases", []))
		if bs is Array:
			for b in bs as Array:
				if b is Dictionary:
					var bp := WorldObstacles._v2((b as Dictionary).get("pos"))
					_clear.append(bp)
					_clear_tall.append(bp)
		var st: Variant = map.get("start", ex.get("start", {}))
		if st is Dictionary and (st as Dictionary).has("pos"):
			var sp := WorldObstacles._v2((st as Dictionary).get("pos"))
			_clear.append(sp)
			_clear_tall.append(sp)

	func _cliff_line(side: String, ins: float) -> Array:
		match side:
			"n":
				return [-_half.x, -_half.y + ins, _half.x, -_half.y + ins]
			"s":
				return [-_half.x, _half.y - ins, _half.x, _half.y - ins]
			"w":
				return [-_half.x + ins, -_half.y, -_half.x + ins, _half.y]
		return [_half.x - ins, -_half.y, _half.x - ins, _half.y]

	func _cliff_band(side: String, ins: float) -> Rect2:
		match side:
			"n":
				return Rect2(-_half.x, -_half.y, _half.x * 2.0, ins)
			"s":
				return Rect2(-_half.x, _half.y - ins, _half.x * 2.0, ins)
			"w":
				return Rect2(-_half.x, -_half.y, ins, _half.y * 2.0)
		return Rect2(_half.x - ins, -_half.y, ins, _half.y * 2.0)

	func _sea_rect(side: String) -> Rect2:
		var pv := WorldTerrain.sea_rect(side, _half.x, _half.y, 400.0)
		var rc := Rect2(pv[0], Vector2.ZERO)
		for p in pv:
			rc = rc.expand(p)
		return rc

	func _do_wall(i: int) -> void:
		var w: Dictionary = (map.get("walls", []) as Array)[i]
		var fp := WorldRegistry.wall_footprint(w)
		var item := {"kind": "wall", "type": "wall", "id": str(w.get("id", "")), "pos": null, "p": {}, "w": w}
		_absorb(fp, item)
		var plan := WorldRegistry.wall_plan(w)
		if bool(plan.get("ok", false)):
			for g in plan["gates"]:
				var gd: Dictionary = g
				var gp: Vector2 = gd["pos"]
				var gid := str(gd["id"])
				if gates.has(gid):
					(gates[gid] as Dictionary)["pos"] = [gp.x, gp.y]
				else:
					gates[gid] = {"segments": [], "pos": [gp.x, gp.y]}
			items.append(item)

	## map.decks [{id, name, rect [x0, z0, x1, z1], sink_after}] -> a piece of type "deck" at the rect centre (KitSiege reads params.rect).
	func _do_deck(i: int) -> void:
		var d: Dictionary = (map.get("decks", []) as Array)[i]
		var rect := WorldObstacles.rect_of(d.get("rect", null))
		if rect.size == Vector2.ZERO:
			return
		var prm := {"rect": [rect.position.x, rect.position.y, rect.end.x, rect.end.y], "name": str(d.get("name", "")), "sink_after": float(d.get("sink_after", 0.0))}
		_do_piece({"type": "deck", "id": str(d.get("id", "")), "pos": [rect.get_center().x, rect.get_center().y], "yaw": 0.0, "params": prm, "seed": int(str(d.get("id", "")).hash() % 9973)}, "prop")

	## map.links [{id, a, b, rect, winch, cut_after}] -> a piece of type "link". a and b are deck ids or points; KitSiege wants the deck centres in params.a / params.b.
	func _do_link(i: int) -> void:
		var d: Dictionary = (map.get("links", []) as Array)[i]
		var pa := _deck_centre(d.get("a", null))
		var pb := _deck_centre(d.get("b", null))
		var rect := WorldObstacles.rect_of(d.get("rect", null))
		if rect.size == Vector2.ZERO:
			# no rect given: a 6 m wide strip between the two centres
			var lo := Vector2(minf(pa.x, pb.x), minf(pa.y, pb.y))
			var hi := Vector2(maxf(pa.x, pb.x), maxf(pa.y, pb.y))
			if absf(hi.x - lo.x) >= absf(hi.y - lo.y):
				rect = Rect2(lo.x, (lo.y + hi.y) * 0.5 - 3.0, hi.x - lo.x, 6.0)
			else:
				rect = Rect2((lo.x + hi.x) * 0.5 - 3.0, lo.y, 6.0, hi.y - lo.y)
		if rect.size == Vector2.ZERO:
			return
		var prm := {"rect": [rect.position.x, rect.position.y, rect.end.x, rect.end.y], "a": [pa.x, pa.y], "b": [pb.x, pb.y], "winch": bool(d.get("winch", false)), "cut_after": float(d.get("cut_after", 0.0))}
		_do_piece({"type": "link", "id": str(d.get("id", "")), "pos": [rect.get_center().x, rect.get_center().y], "yaw": 0.0, "params": prm, "seed": int(str(d.get("id", "")).hash() % 9973)}, "prop")

	## A deck id (centre of its rect) or a point [x, z].
	func _deck_centre(v: Variant) -> Vector2:
		if v is Array or v is Vector2:
			return WorldObstacles._v2(v)
		var decks: Variant = map.get("decks", [])
		if decks is Array:
			for dd in decks as Array:
				if dd is Dictionary and str((dd as Dictionary).get("id", "")) == str(v):
					return WorldObstacles.rect_of((dd as Dictionary).get("rect", null)).get_center()
		return Vector2.ZERO

	func _do_piece(e: Dictionary, kind: String) -> void:
		var p := WorldObstacles.placement(e)
		var t := str(p["type"])
		var fp := WorldRegistry.footprint(t, p)
		var item := {"kind": kind, "type": t, "id": str(p["id"]), "pos": p["pos"], "p": p}
		if not WorldRegistry.has(t):
			item["unknown"] = true
		if bool(e.get("solid", false)) and (fp["circles"] as Array).is_empty() and (fp["segments"] as Array).is_empty():
			(fp["circles"] as Array).append([(p["pos"] as Vector2).x, (p["pos"] as Vector2).y, float(e.get("r", 1.0))])
		_absorb(fp, item)
		items.append(item)

	func _do_prop(e: Dictionary) -> void:
		_do_piece(e, "prop")

	# ---- scatter ---------------------------------------------------------------------------------

	func _build_grid() -> void:
		_grid_ready = true
		_grid.clear()
		_sh_c.clear()
		_sh_s.clear()
		for it in items:
			var d: Dictionary = it
			var k := str(d["kind"])
			if k != "wall" and k != "landmark" and k != "prop":
				continue
			var wall := k == "wall"
			for ci in d.get("circles", []):
				var c: Array = circles[int(ci)]
				_sh_c.append([float(c[0]), float(c[1]), float(c[2]) + 2.5])
			for si in d.get("segments", []):
				var s: Array = segments[int(si)]
				_sh_s.append([float(s[0]), float(s[1]), float(s[2]), float(s[3]), float(s[4]) + (1.5 if wall else 2.0)])
		for i in _sh_c.size():
			var c2: Array = _sh_c[i]
			_grid_add(float(c2[0]) - float(c2[2]), float(c2[1]) - float(c2[2]), float(c2[0]) + float(c2[2]), float(c2[1]) + float(c2[2]), i)
		for i in _sh_s.size():
			var s2: Array = _sh_s[i]
			var hm := float(s2[4])
			_grid_add(minf(float(s2[0]), float(s2[2])) - hm, minf(float(s2[1]), float(s2[3])) - hm, maxf(float(s2[0]), float(s2[2])) + hm, maxf(float(s2[1]), float(s2[3])) + hm, -1 - i)

	func _key(ix: int, iz: int) -> int:
		return (ix + 4096) * 8192 + (iz + 4096)

	func _grid_add(x0: float, z0: float, x1: float, z1: float, shape: int) -> void:
		var ix0 := int(floorf(x0 / WorldObstacles.CELL))
		var ix1 := int(floorf(x1 / WorldObstacles.CELL))
		var iz0 := int(floorf(z0 / WorldObstacles.CELL))
		var iz1 := int(floorf(z1 / WorldObstacles.CELL))
		for ix in range(ix0, ix1 + 1):
			for iz in range(iz0, iz1 + 1):
				var key := _key(ix, iz)
				if not _grid.has(key):
					_grid[key] = []
				(_grid[key] as Array).append(shape)

	func _blocked_by_shapes(x: float, z: float) -> bool:
		var key := _key(int(floorf(x / WorldObstacles.CELL)), int(floorf(z / WorldObstacles.CELL)))
		if not _grid.has(key):
			return false
		var pt := Vector2(x, z)
		for sid in _grid[key]:
			var si := int(sid)
			if si >= 0:
				var c: Array = _sh_c[si]
				if pt.distance_to(Vector2(float(c[0]), float(c[1]))) < float(c[2]):
					return true
			else:
				var s: Array = _sh_s[-1 - si]
				var q := Geometry2D.get_closest_point_to_segment(pt, Vector2(float(s[0]), float(s[1])), Vector2(float(s[2]), float(s[3])))
				if pt.distance_to(q) < float(s[4]):
					return true
		return false

	func _do_scatter(e: Dictionary, entry_index: int) -> void:
		if not _grid_ready:
			_build_grid()
		var kind := str(e.get("kind", "pine"))
		var count := int(e.get("count", 20))
		var ar := WorldObstacles._area(e.get("in", {}) as Dictionary, bounds)
		var scl: Array = [0.8, 1.3]
		var sv: Variant = e.get("scale", scl)
		if sv is Array and (sv as Array).size() >= 2:
			scl = sv
		elif sv is float or sv is int:
			scl = [float(sv), float(sv)]
		var mind := float(e.get("min_dist", 2.0))
		var avoid: Array = e.get("avoid", [])
		var rng := RandomNumberGenerator.new()
		rng.seed = (int(e.get("seed", 1)) * 1000003 + int(map.get("seed", 0)) * 7919 + entry_index * 31 + 17) & 0x7FFFFFFF
		var bb: Rect2 = ar["bb"]
		var tries := 0
		var pts := {}
		var placed := 0
		var cell := maxf(mind, 0.5)
		var prm: Variant = e.get("params", {})
		var a_roads := avoid.has("roads")
		var a_water := avoid.has("water")
		var a_walls := avoid.has("walls") or avoid.has("landmarks")
		var a_center := avoid.has("center")
		var tall := WorldObstacles.TALL_KINDS.has(kind)
		var prm_play: Dictionary = {}
		if kind == "reeds":
			prm_play = (prm as Dictionary).duplicate() if prm is Dictionary else {}
			if not prm_play.has("hscale"):
				prm_play["hscale"] = WorldObstacles.REED_PLAY_HSCALE
		while placed < count and tries < count * 30 + 200:
			tries += 1
			var x := rng.randf_range(bb.position.x, bb.end.x)
			var z := rng.randf_range(bb.position.y, bb.end.y)
			if not WorldObstacles._in_area(ar, x, z):
				continue
			var inside := absf(x) <= _half.x and absf(z) <= _half.y
			var ok := true
			for br in _blocked:
				if (br as Rect2).has_point(Vector2(x, z)):
					ok = false
					break
			if not ok:
				continue
			if a_center:
				for q in _clear:
					if Vector2(x, z).distance_to(q as Vector2) < WorldObstacles.CENTER_R:
						ok = false
						break
			if ok and tall:
				for q in _clear_tall:
					if Vector2(x, z).distance_to(q as Vector2) < WorldObstacles.CLEAR_TALL:
						ok = false
						break
			if ok and a_roads:
				var pt := Vector2(x, z)
				for r in _roads:
					var rd: Dictionary = r
					var ln: PackedVector2Array = rd["line"]
					var hw := float(rd["hw"])
					for k in ln.size() - 1:
						var q2 := Geometry2D.get_closest_point_to_segment(pt, ln[k], ln[k + 1])
						if pt.distance_to(q2) < hw:
							ok = false
							break
					if not ok:
						break
			if ok and a_water:
				var pt2 := Vector2(x, z)
				for w in _poly_water:
					var wd: Dictionary = w
					if (wd["rect"] as Rect2).has_point(pt2) and WorldTerrain.point_in_poly(pt2, wd["poly"] as PackedVector2Array):
						ok = false
						break
				if ok:
					for sr in _sea_rects:
						if (sr as Rect2).has_point(pt2):
							ok = false
							break
			if ok and a_walls and _blocked_by_shapes(x, z):
				ok = false
			if not ok:
				continue
			var gx := int(floorf(x / cell))
			var gz := int(floorf(z / cell))
			var near := false
			for dx in range(-1, 2):
				for dz in range(-1, 2):
					var key := _key(gx + dx, gz + dz)
					if pts.has(key):
						for q3 in pts[key]:
							if Vector2(x, z).distance_to(q3 as Vector2) < mind:
								near = true
								break
					if near:
						break
				if near:
					break
			if near:
				continue
			var sc := rng.randf_range(float(scl[0]), float(scl[1]))
			var yaw := rng.randf() * TAU
			var sd := rng.randi() % 99991 + 1
			var key2 := _key(gx, gz)
			if not pts.has(key2):
				pts[key2] = []
			(pts[key2] as Array).append(Vector2(x, z))
			placed += 1
			var pr: Variant = prm_play if (inside and kind == "reeds") else prm
			var p := {"id": "", "type": kind, "pos": Vector2(x, z), "yaw": yaw, "scale": sc, "params": pr if pr is Dictionary else {}, "seed": sd, "team": -1}
			scatter.append(p)
			if inside and WorldRegistry.has(kind):
				var fp := WorldRegistry.footprint(kind, p)
				for c in fp.get("circles", []):
					circles.append(c)
				for s in fp.get("segments", []):
					segments.append(s)

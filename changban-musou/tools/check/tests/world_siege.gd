extends RefCounted
## gdsim test for scripts/world/kit_siege.gd (class KitSiege): footprint() of every type is pure data, finite (no NaN),
## deterministic, and turns and scales exactly as build() does (distances to the piece origin stay the same under yaw,
## radii and half thicknesses grow with the scale; the boat bridge ways run exactly from params.from to params.to).
## Run: python3 tools/check/gdsim.py tools/check/tests/world_siege.gd

const EXPECTED := [
	"warship", "warship_small", "boat", "boat_bridge", "pier", "siege_ladder", "catapult", "ram", "siege_tower",
	"tent", "tent_big", "tent_round", "camp", "barricade", "cart", "wagon", "haystack", "wreck",
	"brazier", "lantern_post", "banner_pole", "arrows", "spears", "shields", "barrel", "crate", "stump", "log", "corpses_pile",
	"deck", "link",
]

var rows := 0
var fails := 0


func _ok(name: String, cond: bool, detail := "") -> void:
	rows += 1
	if not cond:
		fails += 1
		print("FAIL ", name, " ", detail)


func _finite(v: float) -> bool:
	return not is_nan(v) and not is_inf(v)


func _place(type: String, pos: Vector2, yaw: float, scale: float, params: Dictionary) -> Dictionary:
	return {"id": "t", "type": type, "pos": pos, "yaw": yaw, "scale": scale, "params": params, "seed": 7, "team": 0}


func _params(type: String) -> Dictionary:
	match type:
		"camp":
			return {"size": 40.0, "tents": 10, "seed": 3, "palisade": true}
		"barricade":
			return {"length": 10.0}
		"pier":
			return {"length": 12.0}
		"corpses_pile":
			return {"size": 1.5}
		"deck":
			return {"rect": [7.0, -20.0, 19.0, 5.0], "name": "deck_a"}
		"link":
			return {"rect": [10.0, -15.0, 16.0, 0.0], "a": [13.0, -30.0], "b": [13.0, 20.0], "winch": true}
	return {}


func _walk(type: String, fp: Dictionary) -> int:
	var n := 0
	for key in ["circles", "segments", "ways"]:
		_ok(type + " has " + key, fp.has(key))
		for item in fp[key]:
			var a: Array = item
			var want := 3 if key == "circles" else 5
			_ok(type + " " + key + " size", a.size() == want, str(a))
			for v in a:
				_ok(type + " " + key + " finite", _finite(float(v)), str(a))
			_ok(type + " " + key + " last value > 0", float(a[a.size() - 1]) > 0.0, str(a))
			n += 1
	_ok(type + " has gates", fp.has("gates") and fp.has("breaks") and fp.has("water"))
	return n


func _dist_to(item: Array, pos: Vector2) -> Array:
	# distances from the piece origin to the first point (and the second one for segments), rounded
	var out: Array = []
	out.append(snappedf(Vector2(float(item[0]), float(item[1])).distance_to(pos), 0.001))
	if item.size() == 5:
		out.append(snappedf(Vector2(float(item[2]), float(item[3])).distance_to(pos), 0.001))
	return out


func t_types() -> void:
	var t := KitSiege.types()
	_ok("types count", t.size() == EXPECTED.size(), str(t.size()))
	for id in EXPECTED:
		_ok("type listed " + id, id in t)


func t_footprints() -> void:
	for type in EXPECTED:
		var prm := _params(type)
		var pos := Vector2(13.0, -7.5)
		var f0 := KitSiege.footprint(type, _place(type, pos, 0.0, 1.0, prm))
		var f1 := KitSiege.footprint(type, _place(type, pos, 0.7, 1.0, prm))
		var f2 := KitSiege.footprint(type, _place(type, pos, 0.7, 1.5, prm))
		var f3 := KitSiege.footprint(type, _place(type, pos, 0.7, 1.5, prm))
		var n0 := _walk(type, f0)
		var n1 := _walk(type, f1)
		var n2 := _walk(type, f2)
		_ok(type + " same count under yaw", n0 == n1, "%d %d" % [n0, n1])
		_ok(type + " same count under scale", n0 == n2)
		_ok(type + " deterministic", str(f2) == str(f3))
		if type == "boat_bridge":
			continue
		for key in ["circles", "segments", "ways"]:
			var a0: Array = f0[key]
			var a1: Array = f1[key]
			var a2: Array = f2[key]
			for i in a0.size():
				var d0 := _dist_to(a0[i], pos)
				var d1 := _dist_to(a1[i], pos)
				var d2 := _dist_to(a2[i], pos)
				for k in d0.size():
					_ok(type + " " + key + " distance is turned, not changed", absf(float(d0[k]) - float(d1[k])) < 0.01, "%s %s" % [d0, d1])
					_ok(type + " " + key + " distance scales", absf(float(d0[k]) * 1.5 - float(d2[k])) < 0.01, "%s %s" % [d0, d2])
				var last0 := float((a0[i] as Array)[(a0[i] as Array).size() - 1])
				var last2 := float((a2[i] as Array)[(a2[i] as Array).size() - 1])
				_ok(type + " " + key + " radius scales", absf(last0 * 1.5 - last2) < 0.001)
	# the small things are not obstacles
	for type in ["arrows", "spears", "shields", "corpses_pile"]:
		var fp := KitSiege.footprint(type, _place(type, Vector2.ZERO, 0.0, 1.0, {}))
		_ok(type + " has no obstacle", (fp["circles"] as Array).is_empty() and (fp["segments"] as Array).is_empty() and (fp["ways"] as Array).is_empty())


func t_bridge() -> void:
	var from := Vector2(-20.0, 5.0)
	var to := Vector2(31.0, 22.0)
	var p := _place("boat_bridge", Vector2(4.0, 12.0), 0.9, 1.3, {"from": [from.x, from.y], "to": [to.x, to.y], "count": 12})
	var fp := KitSiege.footprint("boat_bridge", p)
	var ways: Array = fp["ways"]
	_ok("bridge has one way", ways.size() == 1)
	var w: Array = ways[0]
	_ok("bridge way starts at from", Vector2(float(w[0]), float(w[1])).distance_to(from) < 0.01, str(w))
	_ok("bridge way ends at to", Vector2(float(w[2]), float(w[3])).distance_to(to) < 0.01, str(w))
	_ok("bridge way half width", absf(float(w[4]) - 1.75 * 1.3) < 0.001)
	_ok("bridge has two rails", (fp["segments"] as Array).size() == 2)
	var d := KitSiege.footprint("boat_bridge", _place("boat_bridge", Vector2.ZERO, 0.0, 1.0, {}))
	var dw: Array = (d["ways"] as Array)[0]
	_ok("default bridge runs along z", absf(float(dw[0])) < 0.01 and absf(float(dw[2])) < 0.01 and float(dw[3]) > float(dw[1]), str(dw))


func t_decks() -> void:
	var dp := _place("deck", Vector2(13.0, -7.5), 0.0, 1.0, {"rect": [7.0, -20.0, 19.0, 5.0]})
	var w: Array = (KitSiege.footprint("deck", dp)["ways"] as Array)[0]
	_ok("deck way runs along its long side", absf(float(w[0]) - 13.0) < 0.01 and absf(float(w[2]) - 13.0) < 0.01 and absf(float(w[1]) + 14.0) < 0.01 and absf(float(w[3]) + 1.0) < 0.01, str(w))
	_ok("deck way half width = short side / 2", absf(float(w[4]) - 6.0) < 0.001)
	_ok("deck has no circles or segments", (KitSiege.footprint("deck", dp)["circles"] as Array).is_empty() and (KitSiege.footprint("deck", dp)["segments"] as Array).is_empty())
	var wide := _place("deck", Vector2(0.0, 0.0), 0.0, 1.0, {"rect": [-15.0, -4.0, 15.0, 4.0]})
	var w2: Array = (KitSiege.footprint("deck", wide)["ways"] as Array)[0]
	_ok("wide deck way runs along x", absf(float(w2[1])) < 0.01 and absf(float(w2[3])) < 0.01 and absf(float(w2[0]) + 11.0) < 0.01 and absf(float(w2[2]) - 11.0) < 0.01, str(w2))
	var lp := _place("link", Vector2(0.0, 0.0), 0.0, 1.0, {"rect": [-3.0, -8.0, 3.0, 8.0], "a": [0.0, -20.0], "b": [0.0, 20.0]})
	var l: Array = (KitSiege.footprint("link", lp)["ways"] as Array)[0]
	_ok("link way from deck a to deck b", absf(float(l[1]) + 8.0) < 0.01 and absf(float(l[3]) - 8.0) < 0.01 and absf(float(l[4]) - 3.0) < 0.001, str(l))
	var lr := _place("link", Vector2(0.0, 0.0), 0.0, 1.0, {"rect": [-3.0, -8.0, 3.0, 8.0], "a": [0.0, 20.0], "b": [0.0, -20.0]})
	var l2: Array = (KitSiege.footprint("link", lr)["ways"] as Array)[0]
	_ok("link way follows a to b", absf(float(l2[1]) - 8.0) < 0.01 and absf(float(l2[3]) + 8.0) < 0.01, str(l2))


func t_camp() -> void:
	var a := KitSiege.footprint("camp", _place("camp", Vector2.ZERO, 0.0, 1.0, {"size": 36.0, "seed": 5}))
	var b := KitSiege.footprint("camp", _place("camp", Vector2.ZERO, 0.0, 1.0, {"size": 36.0, "seed": 5}))
	var c := KitSiege.footprint("camp", _place("camp", Vector2.ZERO, 0.0, 1.0, {"size": 36.0, "seed": 6}))
	_ok("camp same seed same layout", str(a) == str(b))
	_ok("camp other seed other layout", str(a) != str(c))
	_ok("camp has circles", (a["circles"] as Array).size() >= 6, str((a["circles"] as Array).size()))
	_ok("camp without palisade has no segments", (a["segments"] as Array).is_empty())
	var pal := KitSiege.footprint("camp", _place("camp", Vector2.ZERO, 0.0, 1.0, {"size": 36.0, "seed": 5, "palisade": true}))
	_ok("camp palisade ring", (pal["segments"] as Array).size() > 20, str((pal["segments"] as Array).size()))
	var more := KitSiege.footprint("camp", _place("camp", Vector2.ZERO, 0.0, 1.0, {"size": 36.0, "seed": 5, "tents": 14}))
	_ok("camp tents param", (more["circles"] as Array).size() > (a["circles"] as Array).size())


func _count(node: Node, cls: String) -> int:
	var n := 0
	var stack: Array = [node]
	while not stack.is_empty():
		var nd: Node = stack.pop_back()
		for ch in nd.get_children():
			stack.append(ch)
		if nd.get_class() == cls:
			n += 1
	return n


## Every type builds without a context (tools) and the handlers run without errors; decks and links answer set_state.
func t_build() -> void:
	for type in EXPECTED:
		var p := _place(type, Vector2(13.0, -7.5), 0.3, 1.0, _params(type))
		var pc := KitSiege.build(type, p, null)
		_ok(type + " builds", pc != null and pc.piece_type == type)
		_ok(type + " has meshes", _count(pc, "MeshInstance3D") > 0, str(_count(pc, "MeshInstance3D")))
		pc.set_team(1)
		pc.ignite()
		pc.extinguish()
		pc.break_down()
		_ok(type + " handlers ran", pc.broken)
	for type in ["deck", "link"]:
		var pc2 := KitSiege.build(type, _place(type, Vector2(13.0, -7.5), 0.0, 1.0, _params(type)), null)
		_ok(type + " has set_state", pc2.has_method("set_state"))


## Generated meshes (planks, beams, ropes, chains) face the right way: for every triangle the Godot clockwise rule
## (c - a) x (b - a) agrees with the vertex normal, and no normal or vertex is NaN.
func t_winding() -> void:
	for type in ["deck", "link", "banner_pole"]:
		var pc := KitSiege.build(type, _place(type, Vector2(13.0, -7.5), 0.0, 1.0, _params(type)), null)
		var stack: Array = [pc]
		var tris := 0
		var bad := 0
		var nan_n := 0
		while not stack.is_empty():
			var nd: Node = stack.pop_back()
			for ch in nd.get_children():
				stack.append(ch)
			if nd is MeshInstance3D and (nd as MeshInstance3D).mesh != null and String(nd.name).begins_with("m_") or String(nd.name) == "chain":
				var arr := ((nd as MeshInstance3D).mesh as ArrayMesh).surface_get_arrays(0)
				var vs: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
				var ns: PackedVector3Array = arr[Mesh.ARRAY_NORMAL]
				var ix: PackedInt32Array = arr[Mesh.ARRAY_INDEX]
				for i in vs.size():
					if not _finite(vs[i].x + vs[i].y + vs[i].z) or not _finite(ns[i].x + ns[i].y + ns[i].z):
						nan_n += 1
				for t in range(0, ix.size(), 3):
					var a := vs[ix[t]]
					var b := vs[ix[t + 1]]
					var c := vs[ix[t + 2]]
					var g := (c - a).cross(b - a)
					if g.length() < 1e-9:
						continue
					tris += 1
					if g.dot(ns[ix[t]] + ns[ix[t + 1]] + ns[ix[t + 2]]) < 0.0:
						bad += 1
		_ok(type + " generated triangles face their normals", bad == 0 and tris > 0, "%d bad of %d" % [bad, tris])
		_ok(type + " generated meshes have no NaN", nan_n == 0)


## Bounds of all meshes under `node` (children and grandchildren with their own transforms), seen through `xf`; the triangles go to _last_tris.
func _bounds_of_piece(node: Node, xf: Transform3D) -> AABB:
	_lo = Vector3(1e9, 1e9, 1e9)
	_hi = Vector3(-1e9, -1e9, -1e9)
	_last_tris = 0
	_walk_meshes(node, xf)
	return AABB(_lo, _hi - _lo)


var _lo := Vector3.ZERO
var _hi := Vector3.ZERO


func _walk_meshes(node: Node, xf: Transform3D) -> void:
	for ch in node.get_children():
		var cx := xf
		if ch is Node3D:
			cx = xf * (ch as Node3D).transform
		if ch is MeshInstance3D and (ch as MeshInstance3D).mesh != null:
			var arr := ((ch as MeshInstance3D).mesh as ArrayMesh).surface_get_arrays(0)
			var vs: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
			var ix: PackedInt32Array = arr[Mesh.ARRAY_INDEX]
			_last_tris += ix.size() / 3
			for v in vs:
				var w := cx * v
				_lo = Vector3(minf(_lo.x, w.x), minf(_lo.y, w.y), minf(_lo.z, w.z))
				_hi = Vector3(maxf(_hi.x, w.x), maxf(_hi.y, w.y), maxf(_hi.z, w.z))
		_walk_meshes(ch, cx)


var _last_tris := 0


func _bounds_of_batch(node: Node) -> AABB:
	var lo := Vector3(1e9, 1e9, 1e9)
	var hi := Vector3(-1e9, -1e9, -1e9)
	var tris := 0
	for ch in node.get_children():
		var mmi := ch as MultiMeshInstance3D
		var mm := mmi.multimesh
		var arr := (mm.mesh as ArrayMesh).surface_get_arrays(0)
		var vs: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
		var ix: PackedInt32Array = arr[Mesh.ARRAY_INDEX]
		tris += (ix.size() / 3) * mm.instance_count
		for i in mm.instance_count:
			var xf := mm.get_instance_transform(i)
			for v in vs:
				var w := xf * v
				lo = Vector3(minf(lo.x, w.x), minf(lo.y, w.y), minf(lo.z, w.z))
				hi = Vector3(maxf(hi.x, w.x), maxf(hi.y, w.y), maxf(hi.z, w.z))
	_last_tris = tris
	return AABB(lo, hi - lo)


## build_batch draws what build() draws: for every batched type one placement gives the same triangles and the same world bounds,
## and many placements give the sum of their triangles, with one MultiMesh per cell and part.
func t_batch() -> void:
	var batched := ["barrel", "crate", "cart", "haystack", "stump", "log", "arrows", "spears", "shields"]
	for type in KitSiege.types():
		_ok("has_batch " + type, KitSiege.has_batch(type) == (type in batched))
	for type in batched:
		var prm := {}
		if type == "barrel" or type == "crate":
			prm = {"count": 3}
		elif type == "cart":
			prm = {"broken": true, "loaded": false}
		elif type == "log":
			prm = {"length": 4.5}
		var one := _place(type, Vector2(21.0, -33.0), 1.1, 1.3, prm)
		one["params"]["seed"] = 11
		var xf := Transform3D(Basis(Vector3.UP, 1.1) * Basis.from_scale(Vector3.ONE * 1.3), Vector3(21.0, 0.0, -33.0))
		var pc := KitSiege.build(type, one, null)
		var bb_single := _bounds_of_piece(pc, xf)
		var tris_single := _last_tris
		var node := KitSiege.build_batch(type, [one], null)
		var bb_batch := _bounds_of_batch(node)
		var tris_batch := _last_tris
		_ok(type + " batch triangles", tris_single == tris_batch and tris_batch > 0, "%d vs %d" % [tris_single, tris_batch])
		_ok(type + " batch bounds", bb_single.position.distance_to(bb_batch.position) < 1e-3 and bb_single.size.distance_to(bb_batch.size) < 1e-3, "%s vs %s" % [bb_single, bb_batch])
		var list: Array = []
		var sum := 0
		for i in 40:
			var q := _place(type, Vector2(-100.0 + float(i) * 5.3, -60.0 + float((i * 37) % 120)), float(i) * 0.7, 0.8 + float(i % 4) * 0.2, prm.duplicate())
			q["params"]["seed"] = i + 1
			list.append(q)
			var pcq := KitSiege.build(type, q, null)
			_bounds_of_piece(pcq, Transform3D.IDENTITY)
			sum += _last_tris
		var big := KitSiege.build_batch(type, list, null)
		_bounds_of_batch(big)
		_ok(type + " 40 placements sum of triangles", _last_tris == sum, "%d vs %d" % [_last_tris, sum])
		var cells := {}
		for q in list:
			var pq := (q as Dictionary)["pos"] as Vector2
			cells[Vector2i(int(floor(pq.x / 48.0)), int(floor(pq.y / 48.0)))] = true
		_ok(type + " batch cells", big.get_child_count() >= cells.size() and big.get_child_count() <= cells.size() * 12, "%d nodes %d cells" % [big.get_child_count(), cells.size()])
		var mmi := big.get_child(0) as MultiMeshInstance3D
		_ok(type + " batch view distance", mmi.visibility_range_end > 50.0 and mmi.material_override != null)
	_ok("empty batch", KitSiege.build_batch("barrel", [], null).get_child_count() == 0)
	_ok("unknown batch type", KitSiege.build_batch("warship", [_place("warship", Vector2.ZERO, 0.0, 1.0, {})], null).get_child_count() == 0)


## banner_pole: params.height (7 m, at most 9 m), flag at the pole top from WorldBanners.flag, colours of the team or params.
func t_banner() -> void:
	for h in [0.0, 5.0, 7.0, 12.0]:
		var prm := {"team": 1}
		if h > 0.0:
			prm["height"] = h
		var pc := KitSiege.build("banner_pole", _place("banner_pole", Vector2.ZERO, 0.4, 1.0, prm), null)
		var want := clampf(h if h > 0.0 else 7.0, 4.3, 9.0)
		var holder := pc.get_node_or_null("flag_holder") as Node3D
		_ok("banner_pole holder (height %s)" % h, holder != null)
		if holder == null:
			continue
		_ok("banner_pole flag at pole top (height %s)" % h, absf(holder.position.y - (want - 0.12)) < 1e-4, str(holder.position.y))
		_ok("banner_pole has a flag", holder.get_child_count() == 1 and holder.get_child(0) is MeshInstance3D)
	var pc2 := KitSiege.build("banner_pole", _place("banner_pole", Vector2.ZERO, 0.0, 1.0, {"team": 0, "color": "gold", "glyph": "zhao"}), null)
	var f2 := (pc2.get_node("flag_holder") as Node3D).get_child(0) as MeshInstance3D
	var sm2 := f2.material_override as ShaderMaterial
	_ok("banner_pole color param", sm2 != null and (sm2.get_shader_parameter("cloth") as Color).is_equal_approx((WorldBanners.flag_colors("gold") as Array)[0] as Color))
	pc2.set_team(1)
	var f3 := (pc2.get_node("flag_holder") as Node3D).get_child(0) as MeshInstance3D
	var sm3 := f3.material_override as ShaderMaterial
	_ok("banner_pole fixed colour survives team change", sm3 != null and (sm3.get_shader_parameter("cloth") as Color).is_equal_approx((WorldBanners.flag_colors("gold") as Array)[0] as Color))
	var pc4 := KitSiege.build("banner_pole", _place("banner_pole", Vector2.ZERO, 0.0, 1.0, {}), null)
	pc4.set_team(0)
	var sm4 := ((pc4.get_node("flag_holder") as Node3D).get_child(0) as MeshInstance3D).material_override as ShaderMaterial
	_ok("banner_pole team 0 colour", sm4 != null and (sm4.get_shader_parameter("cloth") as Color).is_equal_approx(WorldBanners.CLOTH[0] as Color))
	pc4.set_team(1)
	var sm5 := ((pc4.get_node("flag_holder") as Node3D).get_child(0) as MeshInstance3D).material_override as ShaderMaterial
	_ok("banner_pole team 1 colour", sm5 != null and (sm5.get_shader_parameter("cloth") as Color).is_equal_approx(WorldBanners.CLOTH[1] as Color))


func run() -> int:
	t_types()
	t_build()
	t_winding()
	t_batch()
	t_banner()
	t_footprints()
	t_bridge()
	t_decks()
	t_camp()
	print("checks: %d  failed: %d" % [rows, fails])
	return fails


func _init() -> void:
	pass

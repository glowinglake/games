class_name KitSiege
extends RefCounted
## Siege kit: ships, boat bridge, pier, siege engines, tents, camps, wagons, obstacles, wrecks and small battlefield props.
## Meshes: assets/world/kits/sg_*.wkm.* (Blender scripts in tools/world/kits/siege/). Parameters of every type: docs/MAP_KIT.md section 10.
## Local frame of every type: +Z is the front (bow, door, assault face), +X the left side, y = 0 is the ground (ships: the waterline).

const TYPES := [
	"warship", "warship_small", "boat", "boat_bridge", "pier",
	"siege_ladder", "catapult", "ram", "siege_tower",
	"tent", "tent_big", "tent_round", "camp", "barricade", "cart", "wagon", "haystack", "wreck",
	"brazier", "lantern_post", "banner_pole", "arrows", "spears", "shields", "barrel", "crate", "stump", "log", "corpses_pile",
	"deck", "link",
]
const WATER := -0.35
const SAIL_SHADER := "res://shaders/world_sail.gdshader"
## Materials that turn to charred wood when a ship or an engine burns.
const CHAR_MATS := ["hull", "wood_plank", "wood_dark", "wood_red", "wood_weathered", "wood_bark", "bamboo", "cloth_canvas", "cloth_red", "cloth_blue", "leather", "rope", "thatch"]
const LEAN_DEG := [12.0, 18.0, 24.0]
## Chained fleet: the plank surface of a deck or link lies this high above the waterline, so it is at world y 0.05 when the waterline is -0.35.
const DECK_TOP := 0.40
const PLANK_W := 0.28
const PLANK_PITCH := 0.292
const PLANK_LEN := 3.2
## Parts of the two warship sails: cloth, patches, battens (they flutter in the sail shader) and the wooden yard.
const SAIL_GROUPS := [["sail", "sail_p1", "sail_p2", "sail_b", "yard"], ["sail_aft", "sail_aft_p1", "sail_aft_p2", "sail_aft_b", "yard_aft"]]
## Types that build_batch draws with MultiMeshes: [cell size m, view distance m, casts shadows].
const BATCH := {
	"barrel": [48.0, 140.0, true], "crate": [48.0, 140.0, true], "stump": [48.0, 120.0, true], "log": [48.0, 130.0, true],
	"cart": [64.0, 200.0, true], "haystack": [64.0, 220.0, true],
	"arrows": [48.0, 80.0, false], "spears": [48.0, 100.0, false], "shields": [48.0, 110.0, true],
}


# ======================================================================= small runtime helpers
## Floating hull root: sits on the water level, bobs and rolls gently, lists when burning, sinks when broken, burns the sails.
class Bob extends Node3D:
	var level := -0.35
	var amp := 1.0
	var speed := 1.0
	var phase := 0.0
	var base := 0.0
	var list_deg := 0.0
	var list_target := 0.0
	var list_rate := 0.0
	var sink := 0.0
	var sink_target := 0.0
	var sink_rate := 0.0
	var burn := 0.0
	var burn_target := 0.0
	var burn_rate := 0.0
	var sails: Array = []
	var fires: Array = []
	var _t := 0.0

	func _process(dt: float) -> void:
		_t += dt
		list_deg = move_toward(list_deg, list_target, list_rate * dt)
		sink = move_toward(sink, sink_target, sink_rate * dt)
		if burn != burn_target:
			burn = move_toward(burn, burn_target, burn_rate * dt)
			for m in sails:
				(m as ShaderMaterial).set_shader_parameter("burn", burn)
		var pc := get_parent() as Node3D
		var gy := 0.0
		var sy := 1.0
		if pc != null:
			gy = pc.global_position.y
			sy = maxf(0.001, pc.global_transform.basis.get_scale().y)
		var k := amp * clampf(1.0 + sink * 0.25, 0.0, 1.0)
		position.y = (level - gy) / sy + base + sink + sin(_t * 1.1 * speed + phase) * 0.05 * k
		rotation.x = sin(_t * 0.8 * speed + phase * 1.3) * 0.012 * k
		rotation.z = deg_to_rad(list_deg) + sin(_t * 0.6 * speed + phase * 0.7) * 0.018 * k
		if sink_target < -0.5 and sink <= sink_target + 0.01 and not fires.is_empty():
			for f in fires:
				if is_instance_valid(f):
					(f as Node).queue_free()
			fires.clear()


## Small mesh builder for generated geometry (planks, beams, rope lines, chains). Metre UVs, clockwise front faces like the kit files.
class Mb extends RefCounted:
	var v := PackedVector3Array()
	var n := PackedVector3Array()
	var uv := PackedVector2Array()
	var c := PackedColorArray()
	var idx := PackedInt32Array()

	## One quad. p0..p3 go round the quad; n_out is the side that is the front (the order is fixed when it is the wrong way round).
	func quad(p0: Vector3, p1: Vector3, p2: Vector3, p3: Vector3, n_out: Vector3, u0: Vector2, u1: Vector2, u2: Vector2, u3: Vector2, col := Color.WHITE) -> void:
		var q: Array = [p0, p1, p2, p3]
		var qu: Array = [u0, u1, u2, u3]
		if (p1 - p0).cross(p3 - p0).dot(n_out) < 0.0:
			q = [p0, p3, p2, p1]
			qu = [u0, u3, u2, u1]
		var nn := n_out.normalized()
		var k := v.size()
		for i in 4:
			v.append(q[i])
			n.append(nn)
			uv.append(qu[i])
			c.append(col)
		# counter-clockwise seen from outside in the list, Godot wants clockwise: reverse each triangle
		idx.append_array([k, k + 2, k + 1, k, k + 3, k + 2])

	## Box without a bottom, UVs in metres by world projection.
	func box(ctr: Vector3, size: Vector3, col := Color.WHITE) -> void:
		var h := size * 0.5
		var x0 := ctr.x - h.x
		var x1 := ctr.x + h.x
		var y0 := ctr.y - h.y
		var y1 := ctr.y + h.y
		var z0 := ctr.z - h.z
		var z1 := ctr.z + h.z
		quad(Vector3(x0, y1, z0), Vector3(x0, y1, z1), Vector3(x1, y1, z1), Vector3(x1, y1, z0), Vector3.UP, Vector2(x0, z0), Vector2(x0, z1), Vector2(x1, z1), Vector2(x1, z0), col)
		quad(Vector3(x1, y0, z0), Vector3(x1, y1, z0), Vector3(x1, y1, z1), Vector3(x1, y0, z1), Vector3.RIGHT, Vector2(z0, y0), Vector2(z0, y1), Vector2(z1, y1), Vector2(z1, y0), col)
		quad(Vector3(x0, y0, z0), Vector3(x0, y1, z0), Vector3(x0, y1, z1), Vector3(x0, y0, z1), Vector3.LEFT, Vector2(z0, y0), Vector2(z0, y1), Vector2(z1, y1), Vector2(z1, y0), col)
		quad(Vector3(x0, y0, z1), Vector3(x0, y1, z1), Vector3(x1, y1, z1), Vector3(x1, y0, z1), Vector3.BACK, Vector2(x0, y0), Vector2(x0, y1), Vector2(x1, y1), Vector2(x1, y0), col)
		quad(Vector3(x0, y0, z0), Vector3(x0, y1, z0), Vector3(x1, y1, z0), Vector3(x1, y0, z0), Vector3.FORWARD, Vector2(x0, y0), Vector2(x0, y1), Vector2(x1, y1), Vector2(x1, y0), col)

	## Tube of radius r along a polyline (flat shaded sides); r_end >= 0 makes the radius change linearly along the line (a mast, a spike).
	func tube(pts: Array, r: float, sides: int, col := Color.WHITE, r_end := -1.0) -> void:
		var rings: Array = []
		var count := pts.size()
		for i in count:
			var pa: Vector3 = pts[maxi(i - 1, 0)]
			var pb: Vector3 = pts[mini(i + 1, count - 1)]
			var dir := (pb - pa).normalized()
			var ref := Vector3.UP if absf(dir.y) < 0.9 else Vector3.RIGHT
			var ua := dir.cross(ref).normalized()
			var wa := dir.cross(ua).normalized()
			var ring: Array = []
			var pc: Vector3 = pts[i]
			var rr := r if r_end < 0.0 else lerpf(r, r_end, float(i) / float(maxi(count - 1, 1)))
			for k in sides:
				var a := TAU * float(k) / float(sides)
				ring.append(pc + (ua * cos(a) + wa * sin(a)) * rr)
			rings.append(ring)
		var along := 0.0
		var arc := TAU * r / float(sides)
		for i in count - 1:
			var pa2: Vector3 = pts[i]
			var pb2: Vector3 = pts[i + 1]
			var seg_len := pa2.distance_to(pb2)
			for k in sides:
				var k2 := (k + 1) % sides
				var ra: Array = rings[i]
				var rb: Array = rings[i + 1]
				var q0: Vector3 = ra[k]
				var q1: Vector3 = ra[k2]
				var q2: Vector3 = rb[k2]
				var q3: Vector3 = rb[k]
				var out_dir := (q0 + q1 + q2 + q3) * 0.25 - (pa2 + pb2) * 0.5
				quad(q0, q1, q2, q3, out_dir, Vector2(along, float(k) * arc), Vector2(along, float(k + 1) * arc), Vector2(along + seg_len, float(k + 1) * arc), Vector2(along + seg_len, float(k) * arc), col)
			along += seg_len

	func build() -> ArrayMesh:
		if v.is_empty():
			return null
		var arr := []
		arr.resize(Mesh.ARRAY_MAX)
		arr[Mesh.ARRAY_VERTEX] = v
		arr[Mesh.ARRAY_NORMAL] = n
		arr[Mesh.ARRAY_TEX_UV] = uv
		arr[Mesh.ARRAY_COLOR] = c
		arr[Mesh.ARRAY_INDEX] = idx
		var m := ArrayMesh.new()
		m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
		return m


## A deck of lashed hulls. set_state("intact" | "burning" | "burnt" | "sunk") drives the same handlers as ignite / extinguish / break_down.
class DeckPiece extends WorldPiece:
	var bob: Bob
	var ctx: WorldCtx
	var fire_pts: Array = []
	var smoke_pts: Array = []
	var state := "intact"
	var _saved := {}

	func setup(b: Bob, c: WorldCtx, fires: Array, smokes: Array) -> void:
		bob = b
		ctx = c
		fire_pts = fires
		smoke_pts = smokes
		on_ignite = _flames_on
		on_extinguish = _flames_off
		on_break = _sink

	func set_state(s: String) -> void:
		if broken:
			return
		match s:
			"intact":
				if burning:
					extinguish()
				_restore()
			"burning":
				ignite()
			"burnt":
				if burning:
					extinguish()
				_char()
			"sunk":
				break_down()
			_:
				return
		state = s

	func _char() -> void:
		for ch in bob.get_children():
			if ch is MeshInstance3D and String(ch.name).begins_with("m_") and String(ch.name).substr(2) in KitSiege.CHAR_MATS:
				var mi := ch as MeshInstance3D
				if not _saved.has(mi):
					_saved[mi] = mi.material_override
				mi.material_override = WorldTrims.material("charred")

	func _restore() -> void:
		for k in _saved:
			var mi := k as MeshInstance3D
			if is_instance_valid(mi):
				mi.material_override = _saved[k]
		_saved.clear()

	func _flames_on() -> void:
		_char()
		KitSiege._free_all(bob.fires)
		for pos in fire_pts:
			var f := KitSiege._fire(ctx, bob, pos, 2.0)
			if f != null:
				bob.fires.append(f)
		for pos2 in smoke_pts:
			var sm := KitSiege._smoke(ctx, bob, pos2, 2.5)
			if sm != null:
				bob.fires.append(sm)

	func _flames_off() -> void:
		KitSiege._free_all(bob.fires)

	func _sink() -> void:
		bob.sink_target = -3.5
		bob.sink_rate = 3.5 / 8.0
		bob.list_target = 3.0
		bob.list_rate = 3.0 / 8.0


## A walkway between two decks on small lashed boats, chains along both sides. set_state("intact" | "heating" | "cut").
class LinkPiece extends WorldPiece:
	var bob: Bob
	var ctx: WorldCtx
	var half_a: Node3D
	var half_b: Node3D
	var base_a := Quaternion.IDENTITY
	var base_b := Quaternion.IDENTITY
	var axis := Vector3.RIGHT
	var cut_angle := 0.25
	var chains: Array = []
	var smoke_pts: Array = []
	var state := "intact"
	var _iron: Material
	var _smoke: Array = []

	func setup(b: Bob, c: WorldCtx, a: Node3D, bb: Node3D, ch: Array, smokes: Array, rot_axis: Vector3, angle: float) -> void:
		bob = b
		ctx = c
		half_a = a
		half_b = bb
		base_a = a.quaternion
		base_b = bb.quaternion
		chains = ch
		smoke_pts = smokes
		axis = rot_axis
		cut_angle = angle
		on_ignite = _heat
		on_extinguish = _cool
		on_break = _cut

	func set_state(s: String) -> void:
		match s:
			"intact":
				if burning:
					extinguish()
				if broken:
					_mend()
			"heating":
				if not broken:
					ignite()
			"cut":
				break_down()
			_:
				return
		state = s

	func _heat() -> void:
		var em := WorldTrims.material("ember")
		for ch in chains:
			var mi := ch as MeshInstance3D
			if _iron == null:
				_iron = mi.material_override
			mi.material_override = em
		_free_smoke()
		for pos in smoke_pts:
			var sm := KitSiege._smoke(ctx, bob, pos, 1.6)
			if sm != null:
				_smoke.append(sm)

	func _cool() -> void:
		if _iron != null:
			for ch in chains:
				(ch as MeshInstance3D).material_override = _iron
		_free_smoke()

	func _free_smoke() -> void:
		KitSiege._free_all(_smoke)

	## The walkway snaps in the middle: both halves tilt down about their outer ends into the water in 2 s, the chains hang from the decks.
	func _cut() -> void:
		var qa := Quaternion(axis, cut_angle) * base_a
		var qb := Quaternion(axis, -cut_angle) * base_b
		if is_inside_tree():
			var tw := create_tween()
			tw.set_parallel(true)
			tw.tween_property(half_a, "quaternion", qa, 2.0).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
			tw.tween_property(half_b, "quaternion", qb, 2.0).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
			tw.chain().tween_callback(_free_smoke)
		else:
			half_a.quaternion = qa
			half_b.quaternion = qb
			_free_smoke()

	func _mend() -> void:
		half_a.quaternion = base_a
		half_b.quaternion = base_b
		broken = false


## Merges kit parts (many placements) into one mesh per trim material.
class Merger extends RefCounted:
	var _st := {}

	func add(kit_name: String, prefix: String, xf: Transform3D, exclude: Array = [], over: Dictionary = {}) -> void:
		var kit := WorldKitMesh.load_kit(kit_name)
		if kit.is_empty():
			return
		var parts: Dictionary = kit["parts"]
		for key in parts:
			var pn: String = key
			if prefix != "" and not pn.begins_with(prefix):
				continue
			if KitSiege._starts_any(pn, exclude):
				continue
			var part: Dictionary = parts[key]
			var mat: String = over.get(pn, part["mat"])
			if not _st.has(mat):
				_st[mat] = SurfaceTool.new()
			var st: SurfaceTool = _st[mat]
			var me: ArrayMesh = part["mesh"]
			st.append_from(me, 0, xf)

	## Adds a ready made mesh (one surface) under a trim material.
	func add_mesh(trim: String, mesh: ArrayMesh, xf: Transform3D) -> void:
		if mesh == null:
			return
		if not _st.has(trim):
			_st[trim] = SurfaceTool.new()
		var st: SurfaceTool = _st[trim]
		st.append_from(mesh, 0, xf)

	func build(parent: Node3D) -> Array:
		var out: Array = []
		for mat in _st:
			var st: SurfaceTool = _st[mat]
			var mi := MeshInstance3D.new()
			mi.name = "m_" + str(mat)
			mi.mesh = st.commit()
			mi.material_override = WorldTrims.material(str(mat))
			parent.add_child(mi)
			out.append(mi)
		return out


## A Merger that only records what it is asked to add: [kit, part prefix, transform, exclude, over]. The input of build_batch.
class Recorder extends Merger:
	var items: Array = []

	func add(kit_name: String, prefix: String, xf: Transform3D, exclude: Array = [], over: Dictionary = {}) -> void:
		items.append([kit_name, prefix, xf, exclude, over])


static func types() -> PackedStringArray:
	return PackedStringArray(TYPES)


static func _starts_any(s: String, prefixes: Array) -> bool:
	for pf in prefixes:
		if s.begins_with(str(pf)):
			return true
	return false


static func _v2(v: Variant) -> Vector2:
	if v is Vector2:
		return v
	if v is Array:
		var a: Array = v
		if a.size() >= 2:
			return Vector2(float(a[0]), float(a[1]))
	return Vector2.ZERO


static func _pos(p: Dictionary) -> Vector2:
	return _v2(p.get("pos", Vector2.ZERO))


static func _yaw(p: Dictionary) -> float:
	return float(p.get("yaw", 0.0))


static func _sc(p: Dictionary) -> float:
	return float(p.get("scale", 1.0))


static func _prm(p: Dictionary) -> Dictionary:
	var d: Dictionary = p.get("params", {})
	return d


static func _seed(p: Dictionary) -> int:
	return int(_prm(p).get("seed", p.get("seed", 1)))


## Local point (lx, lz) to world, rotated by yaw and scaled exactly as build() does.
static func _w(p: Dictionary, lx: float, lz: float) -> Vector2:
	var yaw := _yaw(p)
	var s := _sc(p)
	var c := cos(yaw)
	var sn := sin(yaw)
	return _pos(p) + Vector2((lx * c + lz * sn) * s, (-lx * sn + lz * c) * s)


static func _circ(p: Dictionary, lx: float, lz: float, r: float) -> Array:
	var w := _w(p, lx, lz)
	return [w.x, w.y, r * _sc(p)]


static func _seg(p: Dictionary, ax: float, az: float, bx: float, bz: float, ht: float) -> Array:
	var a := _w(p, ax, az)
	var b := _w(p, bx, bz)
	return [a.x, a.y, b.x, b.y, ht * _sc(p)]


## Pseudo random number in 0..1 from an integer seed and an index (pure, the same in footprint() and build()).
static func _h(s: int, i: int) -> float:
	# every value stays non-negative: `>>` raises in debug builds for negative operands
	var x: int = ((absi(s) * 73856093) ^ (absi(i) * 19349663) ^ 0x5bd1e995) & 0x7FFFFFFF
	x = ((x ^ (x >> 13)) * 1274126177) & 0x7FFFFFFF
	x = x ^ (x >> 16)
	return float(x & 0xFFFF) / 65535.0


static func _new_out() -> Dictionary:
	return {"circles": [], "segments": [], "ways": [], "water": [], "gates": {}, "breaks": {}}


static func _add(out: Dictionary, key: String, item: Array) -> void:
	var a: Array = out[key]
	a.append(item)


static func _rect4(out: Dictionary, p: Dictionary, hx: float, z0: float, z1: float, ht: float) -> void:
	_add(out, "segments", _seg(p, -hx, z0, hx, z0, ht))
	_add(out, "segments", _seg(p, hx, z0, hx, z1, ht))
	_add(out, "segments", _seg(p, hx, z1, -hx, z1, ht))
	_add(out, "segments", _seg(p, -hx, z1, -hx, z0, ht))


static func _hull_fp(out: Dictionary, p: Dictionary, hw: float, z0: float, z1: float, hw_tip: float, z_tip: float, ht: float, stern: Array, bow: Array) -> void:
	for sx in [-1.0, 1.0]:
		_add(out, "segments", _seg(p, sx * hw, z0, sx * hw, z1, ht))
		_add(out, "segments", _seg(p, sx * hw, z1, sx * hw_tip, z_tip, ht))
	_add(out, "circles", _circ(p, 0.0, float(stern[0]), float(stern[1])))
	_add(out, "circles", _circ(p, 0.0, float(bow[0]), float(bow[1])))


# ======================================================================= footprints
static func footprint(type: String, p: Dictionary) -> Dictionary:
	var out := _new_out()
	var prm := _prm(p)
	match type:
		"warship":
			_hull_fp(out, p, 3.7, -17.0, 6.0, 1.3, 18.0, 0.8, [-18.4, 3.4], [19.0, 1.2])
		"warship_small":
			_hull_fp(out, p, 2.0, -8.0, 3.5, 0.8, 9.0, 0.7, [-9.0, 2.0], [9.6, 0.7])
		"boat":
			_hull_fp(out, p, 0.45, -1.8, 1.4, 0.2, 2.8, 0.3, [-2.6, 0.5], [3.0, 0.25])
		"boat_bridge":
			var g := _bridge_geom(p)
			var a: Vector2 = g["a"]
			var b: Vector2 = g["b"]
			var d: Vector2 = g["dir"]
			var nrm := Vector2(-d.y, d.x)
			var s := _sc(p)
			var wa := _w(p, a.x, a.y)
			var wb := _w(p, b.x, b.y)
			_add(out, "ways", [wa.x, wa.y, wb.x, wb.y, 1.75 * s])
			for sgn in [-1.0, 1.0]:
				var ra: Vector2 = a + nrm * (1.8 * float(sgn))
				var rb: Vector2 = b + nrm * (1.8 * float(sgn))
				_add(out, "segments", _seg(p, ra.x, ra.y, rb.x, rb.y, 0.12))
		"pier":
			var ln := float(prm.get("length", 10.0))
			_add(out, "ways", _seg(p, 0.0, -3.0, 0.0, ln, 1.55))
		"siege_ladder":
			var lean := deg_to_rad(LEAN_DEG[_ladder_variant(p)])
			_add(out, "segments", _seg(p, 0.0, 0.0, 0.0, 6.5 * sin(lean), 0.3))
		"catapult":
			_rect4(out, p, 1.95, -2.8, 2.8, 0.3)
		"ram":
			_rect4(out, p, 2.0, -3.8, 3.8, 0.3)
		"siege_tower":
			_rect4(out, p, 2.6, -2.6, 2.6, 0.3)
		"tent":
			_add(out, "circles", _circ(p, 0.0, 0.0, 2.4))
		"tent_big":
			_add(out, "circles", _circ(p, 0.0, 0.0, 4.4))
		"tent_round":
			_add(out, "circles", _circ(p, 0.0, 0.0, 3.0))
		"camp":
			_camp_fp(out, p)
		"barricade":
			var half := float(prm.get("length", 8.0)) * 0.5
			var st := str(prm.get("style", "cheval"))
			_add(out, "segments", _seg(p, -half, 0.0, half, 0.0, 0.6 if st == "cheval" else 0.55))
		"cart":
			_rect4(out, p, 0.8, -1.1, 1.1, 0.12)
		"wagon":
			_rect4(out, p, 1.0, -1.9, 1.9, 0.14)
		"haystack":
			_add(out, "circles", _circ(p, 0.0, 0.0, 1.5))
		"wreck":
			if str(prm.get("kind", "ship")) == "wagon":
				_rect4(out, p, 1.0, -1.5, 1.5, 0.15)
			else:
				_hull_fp(out, p, 1.5, -5.0, 3.0, 0.5, 6.0, 0.7, [-6.0, 1.8], [6.5, 0.6])
		"brazier":
			_add(out, "circles", _circ(p, 0.0, 0.0, 0.45))
		"lantern_post":
			_add(out, "circles", _circ(p, 0.0, 0.0, 0.25))
		"banner_pole":
			_add(out, "circles", _circ(p, 0.0, 0.0, 0.3))
		"barrel":
			_add(out, "circles", _circ(p, 0.0, 0.0, 0.4 + 0.25 * float(int(prm.get("count", 1)) - 1)))
		"crate":
			_add(out, "circles", _circ(p, 0.0, 0.0, 0.55 + 0.3 * float(int(prm.get("count", 1)) - 1)))
		"stump":
			_add(out, "circles", _circ(p, 0.0, 0.0, 0.4))
		"log":
			var hl := float(prm.get("length", 3.0)) * 0.5
			_add(out, "segments", _seg(p, 0.0, -hl, 0.0, hl, 0.28))
		"deck":
			var gd := _deck_rect(p, Vector2(12.0, 24.0))
			var dhw: float = gd["wid"] * 0.5
			var dhalf := maxf(0.005, float(gd["len"]) * 0.5 - dhw)
			var dcx: float = gd["cx"]
			var dcz: float = gd["cz"]
			if bool(gd["along_z"]):
				_add(out, "ways", _seg(p, dcx, dcz - dhalf, dcx, dcz + dhalf, dhw))
			else:
				_add(out, "ways", _seg(p, dcx - dhalf, dcz, dcx + dhalf, dcz, dhw))
		"link":
			var gl := _link_geom(p)
			var e0: Vector2 = gl["e0"]
			var e1: Vector2 = gl["e1"]
			_add(out, "ways", _seg(p, e0.x, e0.y, e1.x, e1.y, 3.0))
		"arrows", "spears", "shields", "corpses_pile":
			pass
	return out


# ======================================================================= build
static func build(type: String, p: Dictionary, ctx: WorldCtx) -> WorldPiece:
	var piece: WorldPiece = WorldPiece.new()
	if type == "deck":
		piece = DeckPiece.new()
	elif type == "link":
		piece = LinkPiece.new()
	piece.piece_id = str(p.get("id", ""))
	piece.piece_type = type
	piece.team = int(p.get("team", -1))
	piece.name = type if piece.piece_id == "" else piece.piece_id
	match type:
		"warship":
			_ship(piece, p, ctx, "sg_warship")
		"warship_small":
			_ship(piece, p, ctx, "sg_warship_small")
		"boat":
			_ship(piece, p, ctx, "sg_boat")
		"boat_bridge":
			_boat_bridge(piece, p, ctx)
		"pier":
			_pier(piece, p, ctx)
		"siege_ladder":
			_ladder(piece, p)
		"catapult":
			_catapult(piece, p, ctx)
		"ram":
			_engine(piece, p, ctx, "sg_ram", "")
		"siege_tower":
			_tower(piece, p, ctx)
		"tent", "tent_big", "tent_round":
			_tent(piece, type, p, ctx)
		"camp":
			_camp(piece, p, ctx)
		"barricade":
			_barricade(piece, p)
		"cart", "wagon":
			_cart(piece, type, p, ctx)
		"haystack":
			_haystack(piece, p, ctx)
		"wreck":
			_wreck(piece, p, ctx)
		"brazier":
			_brazier(piece, p, ctx)
		"lantern_post":
			_lantern_post(piece, p, ctx)
		"banner_pole":
			_banner_pole(piece, p)
		"arrows", "spears", "shields", "corpses_pile":
			_scatter(piece, type, p, ctx)
		"barrel", "crate", "stump", "log":
			_small(piece, type, p, ctx)
		"deck":
			_deck(piece as DeckPiece, p, ctx)
		"link":
			_link(piece as LinkPiece, p, ctx)
	_place(piece, p, ctx)
	return piece


static func _place(piece: WorldPiece, p: Dictionary, ctx: WorldCtx) -> void:
	var pos := _pos(p)
	var py := 0.0 if piece.piece_type == "pier" else _hgt(ctx, pos.x, pos.y)
	piece.position = Vector3(pos.x, py, pos.y)
	piece.rotation.y = _yaw(p)
	piece.scale = Vector3.ONE * _sc(p)


static func _hgt(ctx: WorldCtx, x: float, z: float) -> float:
	return ctx.height(x, z) if ctx != null else 0.0


## Ground height at a local point relative to the piece origin (so small things sit on uneven ground).
static func _gy(ctx: WorldCtx, p: Dictionary, lx: float, lz: float) -> float:
	if ctx == null:
		return 0.0
	var w := _w(p, lx, lz)
	var o := _pos(p)
	return ctx.height(w.x, w.y) - ctx.height(o.x, o.y)


static func _dark(ctx: WorldCtx) -> bool:
	if ctx == null:
		return false
	var t := str(ctx.map.get("time", "")).to_lower()
	return t.contains("night") or t.contains("dusk") or t.contains("dawn") or t.contains("evening") or str(ctx.map.get("theme", "")) == "river_night"


static func _team_col(t: int) -> Color:
	if t == 0:
		return Color(0.10, 0.20, 0.50)
	if t == 1:
		return Color(0.58, 0.10, 0.08)
	return Color(0.42, 0.40, 0.36)


static func _team_trim(t: int, default_trim: String) -> String:
	if t == 0:
		return "cloth_blue"
	if t == 1:
		return "cloth_red"
	return default_trim


## Colour name in params ("canvas", "red", "blue", "black") or the team decides.
static func _cloth(prm: Dictionary, team: int, default_trim := "cloth_canvas") -> String:
	var c := str(prm.get("color", ""))
	match c:
		"red":
			return "cloth_red"
		"blue":
			return "cloth_blue"
		"black":
			return "cloth_black"
		"canvas":
			return "cloth_canvas"
	return _team_trim(team, default_trim)


static func _fire(ctx: WorldCtx, parent: Node3D, pos: Vector3, size: float) -> Node3D:
	if ctx == null or ctx.fx == null:
		return null
	return ctx.fx.fire_at(parent, pos, size)


static func _smoke(ctx: WorldCtx, parent: Node3D, pos: Vector3, size: float) -> Node3D:
	if ctx == null or ctx.fx == null:
		return null
	return ctx.fx.smoke_at(parent, pos, size)


static func _free_all(list: Array) -> void:
	for f in list:
		if is_instance_valid(f):
			(f as Node).queue_free()
	list.clear()


static func _shifted(mesh: ArrayMesh, off: Vector3) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.append_from(mesh, 0, Transform3D(Basis.IDENTITY, off))
	return st.commit()


## Adds the parts of one kit to `parent`: merged per trim, except the named `separate` parts which keep their own node
## (name = part name, position = pivot). `prefix` selects one item of a multi-item kit, `exclude` skips part-name prefixes,
## `over` maps a part name to another trim id. Returns {node name: node}.
static func _assemble(parent: Node3D, kit_name: String, prefix := "", exclude: Array = [], separate: Array = [], over: Dictionary = {}) -> Dictionary:
	var out := {}
	var kit := WorldKitMesh.load_kit(kit_name)
	if kit.is_empty():
		return out
	var parts: Dictionary = kit["parts"]
	var merged := {}
	for key in parts:
		var pn: String = key
		if prefix != "" and not pn.begins_with(prefix):
			continue
		if _starts_any(pn, exclude):
			continue
		var part: Dictionary = parts[key]
		var mat: String = over.get(pn, part["mat"])
		var me: ArrayMesh = part["mesh"]
		if pn in separate:
			var pv: Vector3 = part["pivot"]
			var mi := MeshInstance3D.new()
			mi.name = pn
			mi.mesh = _shifted(me, -pv)
			mi.position = pv
			mi.material_override = WorldTrims.material(mat)
			parent.add_child(mi)
			out[pn] = mi
		else:
			if not merged.has(mat):
				merged[mat] = SurfaceTool.new()
			var st: SurfaceTool = merged[mat]
			st.append_from(me, 0, Transform3D.IDENTITY)
	for mat2 in merged:
		var st2: SurfaceTool = merged[mat2]
		var mi2 := MeshInstance3D.new()
		mi2.name = "m_" + str(mat2)
		mi2.mesh = st2.commit()
		mi2.material_override = WorldTrims.material(str(mat2))
		parent.add_child(mi2)
		out["m_" + str(mat2)] = mi2
	return out


static func _anchors(kit_name: String) -> Dictionary:
	var kit := WorldKitMesh.load_kit(kit_name)
	if kit.is_empty():
		return {}
	var a: Dictionary = kit["anchors"]
	return a


## All anchors whose name starts with `prefix`, as local positions.
static func _anchor_list(kit_name: String, prefix: String) -> Array:
	var out: Array = []
	var an := _anchors(kit_name)
	var keys: Array = an.keys()
	keys.sort()
	for k in keys:
		if str(k).begins_with(prefix):
			out.append(an[k])
	return out


# ======================================================================= cloth: flags, pennants, banners, sails
static func _flag_mesh(w: float, h: float, nx := 8, ny := 4) -> ArrayMesh:
	var v := PackedVector3Array()
	var n := PackedVector3Array()
	var uv := PackedVector2Array()
	var idx := PackedInt32Array()
	for j in ny + 1:
		for i in nx + 1:
			var u := float(i) / float(nx)
			var t := float(j) / float(ny)
			v.append(Vector3(u * w, -t * h, 0.0))
			n.append(Vector3(0.0, 0.0, 1.0))
			uv.append(Vector2(u, t))
	for j in ny:
		for i in nx:
			var a := j * (nx + 1) + i
			idx.append_array([a, a + nx + 1, a + 1, a + 1, a + nx + 1, a + nx + 2])
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = v
	arr[Mesh.ARRAY_NORMAL] = n
	arr[Mesh.ARRAY_TEX_UV] = uv
	arr[Mesh.ARRAY_INDEX] = idx
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	m.custom_aabb = AABB(Vector3(-0.6, -h - 0.6, -1.0), Vector3(w + 1.2, h + 1.2, 2.0))
	return m


## Cloth on a pole. mode 1 = flies sideways (pennant, flag), mode 2 = hangs (banner). Returns the material for recolouring.
static func _flag(parent: Node3D, pos: Vector3, team: int, w: float, h: float, cloth_mode: float, flag_shape: float, yaw: float, seed_value: float, emblem := 1.0) -> ShaderMaterial:
	var mi := MeshInstance3D.new()
	mi.mesh = _flag_mesh(w, h)
	var sm := ShaderMaterial.new()
	var sh := load(SAIL_SHADER) as Shader
	if sh != null:
		sm.shader = sh
	sm.set_shader_parameter("cloth_mode", cloth_mode)
	sm.set_shader_parameter("flag_shape", flag_shape)
	sm.set_shader_parameter("emblem", emblem)
	sm.set_shader_parameter("tint", _team_col(team))
	sm.set_shader_parameter("seed", seed_value)
	sm.set_shader_parameter("amp", 0.22 if cloth_mode < 1.5 else 0.12)
	mi.material_override = sm
	mi.position = pos
	mi.rotation.y = yaw
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(mi)
	return sm


## Local yaw that makes a flag point downwind (the wind comes from World.wind()), for a piece rotated by `piece_yaw`.
static func _wind_yaw(piece_yaw: float) -> float:
	var w := World.wind()
	return atan2(-w.z, w.x) - piece_yaw


static func _sail_material(seed_value: float) -> ShaderMaterial:
	var sm := ShaderMaterial.new()
	var sh := load(SAIL_SHADER) as Shader
	if sh != null:
		sm.shader = sh
	sm.set_shader_parameter("cloth_mode", 0.0)
	sm.set_shader_parameter("seed", seed_value)
	var base := WorldTrims.material("sail")
	if base is BaseMaterial3D:
		var tx: Texture2D = (base as BaseMaterial3D).albedo_texture
		if tx != null:
			sm.set_shader_parameter("albedo_tex", tx)
			sm.set_shader_parameter("use_tex", 1.0)
	return sm


# ======================================================================= ships
static func _ship(piece: WorldPiece, p: Dictionary, ctx: WorldCtx, kit_name: String) -> void:
	var prm := _prm(p)
	var sd := _seed(p)
	var bob := Bob.new()
	bob.name = "float"
	bob.level = float(prm.get("level", WATER))
	var small := kit_name == "sg_boat"
	bob.amp = float(prm.get("bob", 1.0)) * (2.2 if small else 1.0)
	bob.speed = 1.6 if small else (1.15 if kit_name == "sg_warship_small" else 1.0)
	bob.phase = _h(sd, 3) * TAU
	piece.add_child(bob)
	var is_war := kit_name == "sg_warship"
	var sep: Array = []
	if is_war:
		for grp in SAIL_GROUPS:
			sep.append_array(grp)
	var nodes := _assemble(bob, kit_name, "", [], sep)
	var team := piece.team
	if is_war:
		_rig_sails(bob, nodes, str(prm.get("sail", "up")), sd)
		var flags: Array = []
		var an := _anchors(kit_name)
		var wy := _wind_yaw(_yaw(p))
		var i := 0
		for k in an:
			if str(k).begins_with("flag_"):
				var big := str(k) == "flag_top" or str(k) == "flag_mast"
				var pos: Vector3 = an[k]
				flags.append(_flag(bob, pos + Vector3(0.05, 0.0, 0.0), team, 2.6 if big else 1.9, 0.95 if big else 0.7, 1.0, 1.0, wy + _h(sd, 10 + i) * 0.3, float(i) * 1.9, 1.0))
				i += 1
		piece.on_team = func(t: int) -> void:
			for m in flags:
				(m as ShaderMaterial).set_shader_parameter("tint", _team_col(t))
	elif kit_name == "sg_warship_small":
		var an2 := _anchors(kit_name)
		var wy2 := _wind_yaw(_yaw(p))
		var flags2: Array = []
		var j := 0
		for k2 in an2:
			if str(k2).begins_with("flag_"):
				var pos2: Vector3 = an2[k2]
				flags2.append(_flag(bob, pos2, team, 1.6, 0.6, 1.0, 1.0, wy2 + float(j) * 0.4, float(j) * 2.3, 1.0))
				j += 1
		piece.on_team = func(t: int) -> void:
			for m in flags2:
				(m as ShaderMaterial).set_shader_parameter("tint", _team_col(t))
	if kit_name != "sg_boat":
		piece.on_ignite = func() -> void:
			_ship_ignite(piece, ctx, bob, kit_name, false)
		piece.on_extinguish = func() -> void:
			_free_all(bob.fires)
			bob.burn_target = bob.burn
		piece.on_break = func() -> void:
			bob.sink_target = -3.0
			bob.sink_rate = 3.0 / 12.0
			bob.list_target = maxf(bob.list_target, 12.0)
			bob.list_rate = maxf(bob.list_rate, 1.0)
	else:
		piece.on_break = func() -> void:
			bob.sink_target = -1.0
			bob.sink_rate = 0.5
			bob.list_target = 20.0
			bob.list_rate = 6.0
	if bool(prm.get("burning", false)) and kit_name != "sg_boat":
		piece.burning = true
		_ship_ignite(piece, ctx, bob, kit_name, true)


## Sets up the sail nodes: "up" (default), "furled" (gathered at the yard) or "lowered" (yard down, sail furled).
static func _rig_sails(bob: Bob, nodes: Dictionary, mode: String, sd: int) -> void:
	var drops := [14.0, 7.8]
	for g in 2:
		var names: Array = SAIL_GROUPS[g]
		var sm := _sail_material(_h(sd, 20 + g) * 20.0)
		bob.sails.append(sm)
		for nm in names:
			var n: MeshInstance3D = nodes.get(nm)
			if n == null:
				continue
			if not str(nm).begins_with("yard"):
				n.material_override = sm
				if mode == "furled" or mode == "lowered":
					n.scale.y = 0.12
			if mode == "lowered":
				n.position.y -= float(drops[g])


static func _ship_ignite(_piece: WorldPiece, ctx: WorldCtx, bob: Bob, kit_name: String, instant: bool) -> void:
	for ch in bob.get_children():
		if ch is MeshInstance3D:
			var nm := String(ch.name)
			if nm.begins_with("m_") and nm.substr(2) in CHAR_MATS:
				(ch as MeshInstance3D).material_override = WorldTrims.material("charred")
	var kit_anchors := _anchors(kit_name)
	for k in kit_anchors:
		var ks := str(k)
		var pos: Vector3 = kit_anchors[k]
		var f: Node3D = null
		if ks.begins_with("fire_sail"):
			f = _fire(ctx, bob, pos, 4.0)
		elif ks.begins_with("fire_pavilion"):
			f = _fire(ctx, bob, pos, 3.6)
		elif ks.begins_with("fire_tower"):
			f = _fire(ctx, bob, pos, 3.2)
		elif ks.begins_with("fire_"):
			f = _fire(ctx, bob, pos, 2.6)
		elif ks.begins_with("smoke_"):
			f = _smoke(ctx, bob, pos, 5.0)
		if f != null:
			bob.fires.append(f)
	bob.burn_target = 1.0
	bob.list_target = 4.0
	if instant:
		bob.burn = 0.85
		bob.list_deg = 4.0
		bob.burn_rate = 0.02
		for m in bob.sails:
			(m as ShaderMaterial).set_shader_parameter("burn", bob.burn)
	else:
		bob.burn_rate = 1.0 / 40.0
	bob.list_rate = 4.0 / 20.0


# ======================================================================= boat bridge and pier
## Bridge geometry in LOCAL coordinates: {"a": start, "b": end, "dir": unit vector, "count": boats, "len": length}.
## params.from / params.to are WORLD points [x, z] of the two bank ends (ramps included); without them the bridge runs along local z.
static func _bridge_geom(p: Dictionary) -> Dictionary:
	var prm := _prm(p)
	var a := Vector2.ZERO
	var b := Vector2.ZERO
	var count := int(prm.get("count", 0))
	if prm.has("from") and prm.has("to"):
		var wa := _v2(prm["from"])
		var wb := _v2(prm["to"])
		a = _to_local(p, wa)
		b = _to_local(p, wb)
		if count <= 0:
			count = clampi(roundi((a.distance_to(b) - 6.0) / 3.0), 10, 14)
	else:
		if count <= 0:
			count = 12
		var half := (float(count) * 3.0 + 6.0) * 0.5
		a = Vector2(0.0, -half)
		b = Vector2(0.0, half)
	var d := (b - a)
	var ln := d.length()
	return {"a": a, "b": b, "dir": d / maxf(ln, 0.001), "count": clampi(count, 3, 40), "len": ln}


static func _to_local(p: Dictionary, w: Vector2) -> Vector2:
	var d := w - _pos(p)
	var yaw := _yaw(p)
	var s := maxf(0.001, _sc(p))
	var c := cos(yaw)
	var sn := sin(yaw)
	# inverse of: world = pos + (x*c + z*sn, -x*sn + z*c) * s
	return Vector2((d.x * c - d.y * sn) / s, (d.x * sn + d.y * c) / s)


static func _boat_bridge(piece: WorldPiece, p: Dictionary, _ctx: WorldCtx) -> void:
	var g := _bridge_geom(p)
	var a: Vector2 = g["a"]
	var b: Vector2 = g["b"]
	var dirv: Vector2 = g["dir"]
	var count: int = g["count"]
	var ln: float = g["len"]
	var bob := Bob.new()
	bob.name = "float"
	bob.level = float(_prm(p).get("level", WATER))
	bob.base = -0.56
	bob.amp = 0.0
	piece.add_child(bob)
	var span := maxf(1.0, ln - 6.0)
	var sp := span / float(count)
	var yaw := atan2(dirv.x, dirv.y)
	var mg := Merger.new()
	for i in count:
		var c := a + dirv * (3.0 + (float(i) + 0.5) * sp)
		var bas := Basis(Vector3.UP, yaw) * Basis.from_scale(Vector3(1.0, 1.0, sp / 3.0))
		mg.add("sg_boat_bridge", "seg-", Transform3D(bas, Vector3(c.x, 0.0, c.y)))
	# ramps at both banks: local +z of the ramp points to the ground
	mg.add("sg_boat_bridge", "ramp-", Transform3D(Basis(Vector3.UP, yaw + PI), Vector3(a.x + dirv.x * 3.0, 0.0, a.y + dirv.y * 3.0)))
	mg.add("sg_boat_bridge", "ramp-", Transform3D(Basis(Vector3.UP, yaw), Vector3(b.x - dirv.x * 3.0, 0.0, b.y - dirv.y * 3.0)))
	mg.build(bob)
	piece.on_break = func() -> void:
		bob.sink_target = -1.2
		bob.sink_rate = 0.3
		bob.list_target = 8.0
		bob.list_rate = 1.0


static func _pier(piece: WorldPiece, p: Dictionary, ctx: WorldCtx) -> void:
	var prm := _prm(p)
	var ln := maxf(4.0, float(prm.get("length", 10.0)))
	var n := maxi(2, ceili(ln / 2.0))
	var mg := Merger.new()
	for i in n:
		var pre := "end-" if i == n - 1 else "mod-"
		mg.add("sg_pier", pre, Transform3D(Basis.IDENTITY, Vector3(0.0, -0.91, 1.0 + 2.0 * float(i))))
	mg.build(piece)
	piece.on_ignite = func() -> void:
		for ch in piece.get_children():
			if ch is MeshInstance3D and String(ch.name) in ["m_wood_plank", "m_wood_dark", "m_wood_bark"]:
				(ch as MeshInstance3D).material_override = WorldTrims.material("charred")
		for i in range(0, n, 2):
			var f := _fire(ctx, piece, Vector3(0.0, 0.15, 1.0 + 2.0 * float(i)), 2.2)
			if f != null:
				piece.set_meta("fire_%d" % i, f)
	piece.on_break = func() -> void:
		for ch in piece.get_children():
			if ch is Node3D:
				(ch as Node3D).rotation.z = 0.12
				(ch as Node3D).position.y -= 0.6


# ======================================================================= ladder, engines
static func _ladder_variant(p: Dictionary) -> int:
	var prm := _prm(p)
	if prm.has("variant"):
		return clampi(int(prm["variant"]), 0, 2)
	return int(_h(_seed(p), 1) * 2.999)


static func _ladder(piece: WorldPiece, p: Dictionary) -> void:
	var root := Node3D.new()
	root.name = "lean"
	root.rotation.x = deg_to_rad(LEAN_DEG[_ladder_variant(p)])
	piece.add_child(root)
	_assemble(root, "sg_ladder")


static func _collapse(piece: WorldPiece, roll_deg: float, drop: float, squash: float) -> void:
	var tilt := deg_to_rad(roll_deg)
	if piece.is_inside_tree():
		var tw := piece.create_tween()
		tw.set_parallel(true)
		tw.tween_property(piece, "rotation:z", tilt, 0.9).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
		tw.tween_property(piece, "position:y", piece.position.y - drop, 0.9)
		tw.tween_property(piece, "scale:y", piece.scale.y * squash, 0.9)
	else:
		piece.rotation.z = tilt
		piece.position.y -= drop
		piece.scale.y *= squash


## Common handlers of an engine: fire on the anchors fire*, charred wood, collapse on break.
static func _engine(piece: WorldPiece, p: Dictionary, ctx: WorldCtx, kit_name: String, prefix: String) -> Dictionary:
	var nodes := _assemble(piece, kit_name, prefix, [], [])
	_engine_handlers(piece, p, ctx, kit_name)
	return nodes


static func _engine_handlers(piece: WorldPiece, p: Dictionary, ctx: WorldCtx, kit_name: String) -> void:
	var fires: Array = []
	piece.on_ignite = func() -> void:
		for ch in piece.get_children():
			if ch is MeshInstance3D and String(ch.name).begins_with("m_") and String(ch.name).substr(2) in CHAR_MATS:
				(ch as MeshInstance3D).material_override = WorldTrims.material("charred")
		for pos in _anchor_list(kit_name, "fire"):
			var f := _fire(ctx, piece, pos, 2.2)
			if f != null:
				fires.append(f)
		var sm := _smoke(ctx, piece, Vector3(0.0, 3.0, 0.0), 4.0)
		if sm != null:
			fires.append(sm)
	piece.on_extinguish = func() -> void:
		_free_all(fires)
	piece.on_break = func() -> void:
		_collapse(piece, 14.0 * (1.0 if _h(_seed(p), 5) > 0.5 else -1.0), 0.25 * _sc(p), 0.8)
		_free_all(fires)
	if bool(_prm(p).get("burning", false)):
		piece.burning = true
		piece.on_ignite.call()


static func _catapult(piece: WorldPiece, p: Dictionary, ctx: WorldCtx) -> void:
	var prm := _prm(p)
	var loaded := bool(prm.get("loaded", true))
	var nodes := _assemble(piece, "sg_catapult", "", [], ["arm", "arm_iron", "pull", "pull_bar", "sling_a", "stone", "sling_b"])
	var axle := Vector3(0.0, 3.6, 0.0)
	var theta := 105.0 if loaded else -35.0
	var root := Node3D.new()
	root.name = "arm_root"
	root.position = axle
	root.rotation.x = deg_to_rad(theta)
	piece.add_child(root)
	for nm in ["arm", "arm_iron", "pull", "pull_bar", "sling_a", "stone", "sling_b"]:
		var n: Node3D = nodes.get(nm)
		if n == null:
			continue
		n.get_parent().remove_child(n)
		root.add_child(n)
		n.position -= axle
		if nm != "arm" and nm != "arm_iron":
			n.rotation.x = -deg_to_rad(theta)  # ropes and sling hang in the world frame
	var sa: Node3D = nodes.get("sling_a")
	var st: Node3D = nodes.get("stone")
	var sb: Node3D = nodes.get("sling_b")
	if sa != null:
		sa.visible = loaded
	if st != null:
		st.visible = loaded
	if sb != null:
		sb.visible = not loaded
	_engine_handlers(piece, p, ctx, "sg_catapult")
	var base_break: Callable = piece.on_break
	piece.on_break = func() -> void:
		if root.is_inside_tree():
			var tw := root.create_tween()
			tw.tween_property(root, "rotation:x", deg_to_rad(165.0), 0.7).set_trans(Tween.TRANS_BOUNCE).set_ease(Tween.EASE_OUT)
		else:
			root.rotation.x = deg_to_rad(165.0)
		base_break.call()


static func _tower(piece: WorldPiece, p: Dictionary, ctx: WorldCtx) -> void:
	var prm := _prm(p)
	var nodes := _assemble(piece, "sg_siege_tower", "", [], ["bridge", "bridge_frame"])
	var hinge := Vector3(0.0, 9.5, 1.8)
	var an := _anchors("sg_siege_tower")
	if an.has("bridge_hinge"):
		hinge = an["bridge_hinge"]
	var root := Node3D.new()
	root.name = "bridge_root"
	root.position = hinge
	piece.add_child(root)
	for nm in ["bridge", "bridge_frame"]:
		var n: Node3D = nodes.get(nm)
		if n == null:
			continue
		n.get_parent().remove_child(n)
		root.add_child(n)
		n.position = Vector3.ZERO
	var down := str(prm.get("ramp", "up")) == "down"
	root.rotation.x = deg_to_rad(90.0) if down else 0.0
	if down:
		piece.is_open = true
	piece.on_open = func() -> void:
		if root.is_inside_tree():
			root.create_tween().tween_property(root, "rotation:x", deg_to_rad(90.0), 1.4).set_trans(Tween.TRANS_QUAD)
		else:
			root.rotation.x = deg_to_rad(90.0)
	piece.on_close = func() -> void:
		if root.is_inside_tree():
			root.create_tween().tween_property(root, "rotation:x", 0.0, 1.4).set_trans(Tween.TRANS_QUAD)
		else:
			root.rotation.x = 0.0
	_engine_handlers(piece, p, ctx, "sg_siege_tower")
	var flag_pos := Vector3(0.0, 12.3, -1.45)
	if an.has("flag"):
		flag_pos = an["flag"]
	var fm := _flag(piece, flag_pos + Vector3(0.05, -0.1, 0.0), piece.team, 2.0, 0.8, 1.0, 1.0, _wind_yaw(_yaw(p)), 0.7, 1.0)
	piece.on_team = func(t: int) -> void:
		fm.set_shader_parameter("tint", _team_col(t))


# ======================================================================= tents and camps
static func _tent(piece: WorldPiece, type: String, p: Dictionary, ctx: WorldCtx) -> void:
	var prm := _prm(p)
	var prefix := {"tent": "tent-", "tent_big": "tentbig-", "tent_round": "tentround-"}[type] as String
	var over := {}
	var canvas := _cloth(prm, piece.team if type != "tent_big" else -1)
	over[prefix + "canvas"] = canvas
	if type == "tent":
		over[prefix + "flap_0"] = canvas
		over[prefix + "flap_2"] = canvas
	if type == "tent_big":
		var trim := _cloth(prm, piece.team, "cloth_red")
		over[prefix + "trim"] = trim
		over[prefix + "carpet"] = trim
	_assemble(piece, "sg_camp", prefix, [], [], over)
	var pen_mats: Array = []
	if type == "tent_big" or type == "tent_round":
		var wy := _wind_yaw(_yaw(p))
		var an_all := _anchors("sg_camp")
		var i := 0
		for k in an_all:
			if str(k).begins_with(prefix + "pennant"):
				var ap: Vector3 = an_all[k]
				pen_mats.append(_flag(piece, ap, piece.team, 1.5, 0.5, 1.0, 2.0, wy + float(i) * 0.25, float(i) * 1.7, 0.0))
				i += 1
	piece.on_team = func(t: int) -> void:
		for m in pen_mats:
			(m as ShaderMaterial).set_shader_parameter("tint", _team_col(t))
	piece.on_ignite = func() -> void:
		for ch in piece.get_children():
			if ch is MeshInstance3D and String(ch.name) in ["m_cloth_canvas", "m_cloth_red", "m_cloth_blue", "m_wood_dark", "m_wood_red", "m_rope"]:
				(ch as MeshInstance3D).material_override = WorldTrims.material("charred")
		var f := _fire(ctx, piece, Vector3(0.0, 1.4, 0.0), 2.8)
		if f != null:
			piece.set_meta("fire", f)
		var sm := _smoke(ctx, piece, Vector3(0.0, 2.5, 0.0), 4.0)
		if sm != null:
			piece.set_meta("smoke", sm)
	piece.on_break = func() -> void:
		_collapse(piece, 0.0, 0.0, 0.18)


## Layout of a camp in local coordinates (shared by build() and footprint()): [[kind, x, z, yaw]].
static func _camp_layout(p: Dictionary) -> Dictionary:
	var prm := _prm(p)
	var size := clampf(float(prm.get("size", 36.0)), 16.0, 120.0)
	var half := size * 0.5
	var sd := _seed(p)
	var n_tents := int(prm.get("tents", maxi(4, int(size * size / 110.0))))
	var n_round := int(prm.get("round", int(float(n_tents) / 5.0)))
	var items: Array = []
	var street := 3.4
	items.append(["tentbig", 0.0, half - 6.5, PI])
	# tents in rows on both sides of the street: column 0 faces the street, column 1 stands back to back with it and faces outwards
	var rows_max := maxi(1, int((size - 24.0) / 6.0) + 1)
	var rows := mini(rows_max, ceili(float(n_tents) / 4.0))
	var rs := 6.0 if rows <= 1 else clampf((size - 24.0) / float(rows - 1), 6.0, 9.0)
	var placed := 0
	var door_tents: Array = []
	for r in rows:
		var z := -half + 8.0 + float(r) * rs
		for col in 2:
			for side in [-1.0, 1.0]:
				if placed >= n_tents:
					break
				var sf := float(side)
				var x: float = sf * (street + 2.5 + float(col) * 6.6)
				var jx := (_h(sd, placed * 3 + 1) - 0.5) * 0.4
				var jz := (_h(sd, placed * 3 + 2) - 0.5) * 0.6
				var jy := (_h(sd, placed * 3 + 3) - 0.5) * 0.16
				var face := -sf * PI * 0.5 if col == 0 else sf * PI * 0.5
				items.append(["tent", x + jx, z + jz, face + jy])
				if col == 0:
					door_tents.append([x + jx, z + jz, sf])
				placed += 1
	for i in n_round:
		var side2 := -1.0 if i % 2 == 0 else 1.0
		items.append(["tentround", side2 * (half - 6.0), half - 6.0 - floorf(float(i) / 2.0) * 8.0, 0.0])
	var fz := -half + 5.0
	while fz < half - 10.0:
		items.append(["fire", 0.0, fz, 0.0])
		fz += 13.0
	items.append(["fire", 0.0, half - 11.5, 0.0])
	items.append(["banner", -street - 0.8, -half + 2.0, 0.0])
	items.append(["banner", street + 0.8, -half + 2.0, 0.0])
	items.append(["banner", -3.4, half - 3.0, 0.0])
	items.append(["banner", 3.4, half - 3.0, 0.0])
	if not door_tents.is_empty():
		var nb := maxi(2, int(float(n_tents) / 2.0))
		for i in nb:
			var dt: Array = door_tents[i % door_tents.size()]
			var dx := float(dt[0])
			var dz := float(dt[1])
			var dsg := float(dt[2])
			items.append(["barrel" if _h(sd, 100 + i) < 0.55 else "crate", dx - dsg * 3.0, dz + 1.7 + _h(sd, 120 + i) * 0.8, _h(sd, 140 + i) * TAU])
	if size >= 30.0:
		items.append(["cart", -(street + 4.5), half - 4.0, 0.3 + _h(sd, 150) * 0.4])
		items.append(["cart", street + 4.5, half - 4.5, -0.3 - _h(sd, 151) * 0.4])
		items.append(["haystack", half - 3.0, -half + 2.0, 0.0])
	var ring: Array = []
	var gate_ang := PI
	var rr := half + 5.0
	if bool(prm.get("palisade", false)):
		var n := maxi(12, roundi(TAU * rr / 3.0))
		for k in n:
			var a0 := TAU * float(k) / float(n)
			var a1 := TAU * float(k + 1) / float(n)
			var am := (a0 + a1) * 0.5
			if absf(angle_difference(am, gate_ang)) < 3.9 / rr:
				continue
			ring.append([rr * sin(a0), rr * cos(a0), rr * sin(a1), rr * cos(a1), am])
		for sgn2 in [-1.0, 1.0]:
			var ga: float = gate_ang + float(sgn2) * 3.9 / rr
			items.append(["palipost", rr * sin(ga), rr * cos(ga), ga])
	return {"items": items, "ring": ring}


static func _camp_fp(out: Dictionary, p: Dictionary) -> void:
	var lay := _camp_layout(p)
	for it in lay["items"]:
		var a: Array = it
		var k := str(a[0])
		var x := float(a[1])
		var z := float(a[2])
		if k == "tent":
			_add(out, "circles", _circ(p, x, z, 2.4))
		elif k == "tentbig":
			_add(out, "circles", _circ(p, x, z, 4.4))
		elif k == "tentround":
			_add(out, "circles", _circ(p, x, z, 3.0))
		elif k == "fire":
			_add(out, "circles", _circ(p, x, z, 0.8))
	for r in lay["ring"]:
		var ra: Array = r
		_add(out, "segments", _seg(p, float(ra[0]), float(ra[1]), float(ra[2]), float(ra[3]), 0.25))


static func _camp(piece: WorldPiece, p: Dictionary, ctx: WorldCtx) -> void:
	var prm := _prm(p)
	var lay := _camp_layout(p)
	var mg := Merger.new()
	var team := piece.team
	var canvas := _cloth(prm, -1)
	var red := _team_trim(team, "cloth_red")
	var fire_pos: Array = []
	var banner_pos: Array = []
	var pen_pos: Array = []
	var sd := _seed(p)
	var lit := bool(prm.get("lit", true))
	for it in lay["items"]:
		var a: Array = it
		var k := str(a[0])
		var x := float(a[1])
		var z := float(a[2])
		var yaw := float(a[3])
		var y := _gy(ctx, p, x, z)
		var xf := Transform3D(Basis(Vector3.UP, yaw), Vector3(x, y, z))
		match k:
			"tent":
				mg.add("sg_camp", "tent-", xf, [], {"tent-canvas": canvas, "tent-flap_0": canvas, "tent-flap_2": canvas})
			"tentbig":
				mg.add("sg_camp", "tentbig-", xf, [], {"tentbig-canvas": canvas, "tentbig-trim": red, "tentbig-carpet": red})
				for an in _anchor_list("sg_camp", "tentbig-pennant"):
					var ap: Vector3 = an
					pen_pos.append(xf * ap)
			"tentround":
				mg.add("sg_camp", "tentround-", xf, [], {"tentround-canvas": canvas})
			"fire":
				fire_pos.append(Vector3(x, y, z))
			"banner":
				mg.add("sg_props", "banner_pole-", xf)
				banner_pos.append(xf * Vector3(0.02, 5.36, 0.0))
			"barrel":
				mg.add("sg_props", "barrel-", xf)
			"crate":
				mg.add("sg_props", "crate-", xf)
			"cart":
				mg.add("sg_camp", "cart-", xf)
			"haystack":
				mg.add("sg_camp", "haystack-", xf)
			"palipost":
				mg.add("sg_camp", "palipost-", xf)
	# three short logs lie crossed at every fire
	for fp in fire_pos:
		var fv: Vector3 = fp
		for i in 3:
			var ang := float(i) * TAU / 3.0 + _h(sd, 200 + i) * 0.4
			mg.add("sg_props", "log-", Transform3D(Basis(Vector3.UP, ang) * Basis.from_scale(Vector3(0.45, 0.45, 0.45)), fv + Vector3(0.0, 0.0, 0.0)))
	for r in lay["ring"]:
		var ra: Array = r
		var p0 := Vector2(float(ra[0]), float(ra[1]))
		var p1 := Vector2(float(ra[2]), float(ra[3]))
		var mid := (p0 + p1) * 0.5
		var ln := p0.distance_to(p1)
		var am := float(ra[4])
		var basis := Basis(Vector3.UP, am + PI) * Basis.from_scale(Vector3(ln / 3.0, 1.0, 1.0))
		mg.add("sg_camp", "palisade-", Transform3D(basis, Vector3(mid.x, _gy(ctx, p, mid.x, mid.y), mid.y)))
	mg.build(piece)
	var mats: Array = []
	var wy := _wind_yaw(_yaw(p))
	var j := 0
	for bp in banner_pos:
		mats.append(_flag(piece, bp as Vector3, team, 1.1, 3.0, 2.0, 3.0, _h(sd, 300 + j) * 0.6 - 0.3, float(j) * 2.1, 1.0))
		j += 1
	for pp in pen_pos:
		mats.append(_flag(piece, pp as Vector3, team, 1.5, 0.5, 1.0, 2.0, wy + float(j) * 0.2, float(j) * 1.3, 0.0))
		j += 1
	piece.on_team = func(t: int) -> void:
		for m in mats:
			(m as ShaderMaterial).set_shader_parameter("tint", _team_col(t))
	var fires: Array = []
	if lit and ctx != null and ctx.fx != null:
		for fp2 in fire_pos:
			var f := _fire(ctx, piece, (fp2 as Vector3) + Vector3(0.0, 0.1, 0.0), 1.3)
			if f != null:
				fires.append(f)
	piece.on_extinguish = func() -> void:
		_free_all(fires)
	piece.on_ignite = func() -> void:
		for fp3 in fire_pos:
			var f2 := _fire(ctx, piece, (fp3 as Vector3) + Vector3(0.0, 1.0, 0.0), 3.0)
			if f2 != null:
				fires.append(f2)
	piece.on_break = func() -> void:
		_collapse(piece, 0.0, 0.0, 0.3)


# ======================================================================= obstacles, carts, haystack, wreck
static func _barricade(piece: WorldPiece, p: Dictionary) -> void:
	var prm := _prm(p)
	var length := float(prm.get("length", 8.0))
	var style := str(prm.get("style", "cheval"))
	var sd := _seed(p)
	var step := 2.4 if style == "cheval" else 2.0
	var n := maxi(1, ceili(length / step))
	var mg := Merger.new()
	for i in n:
		var x := -length * 0.5 + (float(i) + 0.5) * length / float(n)
		var yaw := (_h(sd, i * 2 + 1) - 0.5) * 0.22
		var z := (_h(sd, i * 2 + 2) - 0.5) * 0.3
		var xf := Transform3D(Basis(Vector3.UP, yaw), Vector3(x, 0.0, z))
		mg.add("sg_camp", "cheval-" if style == "cheval" else "stakes-", xf)
	mg.build(piece)


## Parts left out of a cart or wagon: the right wheel of a broken one, the load of an empty one.
static func _cart_excl(prm: Dictionary, prefix: String) -> Array:
	var excl: Array = []
	if bool(prm.get("broken", false)):
		excl.append(prefix + "wheelr")
	if not bool(prm.get("loaded", true)):
		excl.append(prefix + "load")
	return excl


static func _cart(piece: WorldPiece, type: String, p: Dictionary, ctx: WorldCtx) -> void:
	var prm := _prm(p)
	var prefix := "cart-" if type == "cart" else "wagon-"
	var excl := _cart_excl(prm, prefix)
	var broken := bool(prm.get("broken", false))
	var over := {}
	if type == "wagon":
		over["wagon-canvas"] = _cloth(prm, piece.team)
	var root := Node3D.new()
	root.name = "body"
	piece.add_child(root)
	_assemble(root, "sg_camp", prefix, excl, [], over)
	if broken:
		root.rotation.z = deg_to_rad(11.0)
		root.position.y = -0.1
	piece.on_ignite = func() -> void:
		for ch in root.get_children():
			if ch is MeshInstance3D and String(ch.name).substr(2) in CHAR_MATS:
				(ch as MeshInstance3D).material_override = WorldTrims.material("charred")
		var f := _fire(ctx, piece, Vector3(0.0, 1.5, 0.0), 2.0)
		if f != null:
			piece.set_meta("fire", f)
	piece.on_break = func() -> void:
		_collapse(piece, 16.0, 0.0, 0.9)
		if piece.has_meta("fire") and is_instance_valid(piece.get_meta("fire")):
			(piece.get_meta("fire") as Node).queue_free()


static func _haystack(piece: WorldPiece, _p: Dictionary, ctx: WorldCtx) -> void:
	_assemble(piece, "sg_camp", "haystack-")
	piece.on_ignite = func() -> void:
		for ch in piece.get_children():
			if ch is MeshInstance3D and String(ch.name) == "m_thatch":
				(ch as MeshInstance3D).material_override = WorldTrims.material("charred")
		var f := _fire(ctx, piece, Vector3(0.0, 1.0, 0.0), 3.2)
		if f != null:
			piece.set_meta("fire", f)
		var sm := _smoke(ctx, piece, Vector3(0.0, 2.2, 0.0), 4.5)
		if sm != null:
			piece.set_meta("smoke", sm)
	piece.on_break = func() -> void:
		_collapse(piece, 0.0, 0.0, 0.25)


static func _wreck(piece: WorldPiece, p: Dictionary, ctx: WorldCtx) -> void:
	var prm := _prm(p)
	if str(prm.get("kind", "ship")) == "wagon":
		_assemble(piece, "sg_camp", "wreckwagon-")
		if bool(prm.get("burning", false)):
			var f := _fire(ctx, piece, Vector3(0.0, 0.7, 0.0), 1.8)
			if f != null:
				piece.set_meta("fire", f)
		return
	var bob := Bob.new()
	bob.name = "float"
	bob.level = float(prm.get("level", WATER))
	bob.amp = 0.0
	bob.base = -0.45
	piece.add_child(bob)
	_assemble(bob, "sg_wreck")
	if bool(prm.get("burning", false)):
		for pos in _anchor_list("sg_wreck", "fire_"):
			var f2 := _fire(ctx, bob, pos, 1.8)
			if f2 != null:
				bob.fires.append(f2)
		for pos2 in _anchor_list("sg_wreck", "smoke_"):
			var s2 := _smoke(ctx, bob, pos2, 3.5)
			if s2 != null:
				bob.fires.append(s2)
	piece.on_break = func() -> void:
		bob.sink_target = -1.5
		bob.sink_rate = 0.2


# ======================================================================= single props
static func _brazier(piece: WorldPiece, p: Dictionary, ctx: WorldCtx) -> void:
	var prm := _prm(p)
	_assemble(piece, "sg_props", "brazier-")
	var lit_p: Variant = prm.get("lit", "auto")
	var lit := _dark(ctx) if (lit_p is String and str(lit_p) == "auto") else bool(lit_p)
	var pos := Vector3(0.0, 1.05, 0.0)
	var an := _anchors("sg_props")
	if an.has("brazier-fire"):
		pos = an["brazier-fire"]
	var handle: Array = []
	var light := func() -> void:
		if handle.is_empty():
			var f := _fire(ctx, piece, pos, float(prm.get("size", 0.9)))
			if f != null:
				handle.append(f)
	if lit:
		light.call()
	piece.on_ignite = light
	piece.on_extinguish = func() -> void:
		_free_all(handle)


static func _lantern_post(piece: WorldPiece, p: Dictionary, _ctx: WorldCtx) -> void:
	var prm := _prm(p)
	_assemble(piece, "sg_props", "lantern_post-")
	if bool(prm.get("light", false)):
		var an := _anchors("sg_props")
		var pos := Vector3(0.85, 2.05, 0.0)
		if an.has("lantern_post-light"):
			pos = an["lantern_post-light"]
		var l := OmniLight3D.new()
		l.light_color = Color(1.0, 0.72, 0.4)
		l.light_energy = 1.6
		l.omni_range = 7.0
		l.omni_attenuation = 1.4
		l.shadow_enabled = false
		l.position = pos
		piece.add_child(l)


## Standard on a pole: the pole is generated (params.height, 7 m by default, at most 9 m) and the flag is WorldBanners.flag at the pole top.
## params.color (blue red black gold green white or #rrggbb) and params.glyph (name of tex/glyph_<name>.png, "ally", "") fix the flag;
## whatever is not given follows the team (blue-teal + ally mark for 0, red + cao for 1, grey without mark otherwise) and changes with set_team.
static func _banner_pole(piece: WorldPiece, p: Dictionary) -> void:
	var prm := _prm(p)
	var sd := _seed(p)
	var k := clampf(float(prm.get("size_scale", float(prm.get("width", 1.15)) / 1.15)), 0.5, 2.5)
	var size := Vector2(1.15, 3.1) * k
	var top := clampf(float(prm.get("height", 7.0)), size.y + 1.2, 9.0)
	var mbs := {}
	var stone := _mb(mbs, "stone")
	stone.box(Vector3(0.0, 0.09, 0.0), Vector3(0.64, 0.18, 0.64))
	stone.box(Vector3(0.0, 0.26, 0.0), Vector3(0.42, 0.16, 0.42))
	_mb(mbs, "wood_dark").tube([Vector3(0.0, 0.3, 0.0), Vector3(0.0, top, 0.0)], 0.095, 8, Color.WHITE, 0.05)
	for i in 4:
		var a := TAU * float(i) / 4.0 + 0.4 + _h(sd, 20 + i) * 0.2
		_mb(mbs, "wood_dark").tube([Vector3(cos(a) * 0.5, 0.18, sin(a) * 0.5), Vector3(cos(a) * 0.09, 0.85, sin(a) * 0.09)], 0.06, 4, Color.WHITE, 0.045)
	var bronze := _mb(mbs, "bronze")
	bronze.tube([Vector3(0.0, top - 0.34, 0.0), Vector3(0.0, top - 0.2, 0.0)], 0.075, 8)
	bronze.tube([Vector3(0.0, top - 0.02, 0.0), Vector3(0.0, top + 0.5, 0.0)], 0.07, 6, Color.WHITE, 0.0)
	var mg := Merger.new()
	for trim in mbs:
		mg.add_mesh(str(trim), (mbs[trim] as Mb).build(), Transform3D.IDENTITY)
	mg.build(piece)
	var attach := Vector3(0.0, top - 0.12, 0.0)
	var yaw := _wind_yaw(_yaw(p))
	var flag_seed := _h(sd, 7) * 20.0
	var holder := Node3D.new()
	holder.name = "flag_holder"
	holder.position = attach
	holder.rotation.y = yaw
	piece.add_child(holder)
	holder.add_child(_pole_flag(prm, piece.team, size, flag_seed))
	piece.on_team = func(t: int) -> void:
		for ch in holder.get_children():
			holder.remove_child(ch)
			ch.queue_free()
		holder.add_child(_pole_flag(prm, t, size, flag_seed))
	piece.on_break = func() -> void:
		_collapse(piece, 70.0, 0.0, 1.0)


## The flag of a banner pole: params.color / params.glyph if given, else the colours and the glyph of the team.
static func _pole_flag(prm: Dictionary, team_in: int, size: Vector2, seed_value: float) -> MeshInstance3D:
	var team := team_in if team_in >= 0 else int(prm.get("team", -1))    # authors write the team in params
	var glyph := str(prm.get("glyph", "ally" if team == 0 else ("cao" if team == 1 else "")))
	var color := str(prm.get("color", ""))
	var mi := WorldBanners.flag(color if color != "" else "red", glyph, size, seed_value)
	if color == "" and WorldBanners.CLOTH.has(team):
		var sm := mi.material_override as ShaderMaterial
		if sm != null:
			sm.set_shader_parameter("cloth", WorldBanners.CLOTH[team])
			sm.set_shader_parameter("gold", WorldBanners.MARK[team])
	return mi


## Barrel, crate, stump and log: one to three of them (`count`), params.seed varies the arrangement.
static func _small(piece: WorldPiece, type: String, p: Dictionary, ctx: WorldCtx) -> void:
	var mg := Merger.new()
	_small_items(mg, type, p, ctx)
	mg.build(piece)
	if type == "barrel" or type == "crate" or type == "log" or type == "stump":
		piece.on_ignite = func() -> void:
			for ch in piece.get_children():
				if ch is MeshInstance3D and String(ch.name).substr(2) in CHAR_MATS:
					(ch as MeshInstance3D).material_override = WorldTrims.material("charred")
			var f := _fire(ctx, piece, Vector3(0.0, 0.6, 0.0), 1.2)
			if f != null:
				piece.set_meta("fire", f)
		piece.on_break = func() -> void:
			_collapse(piece, 30.0, 0.0, 0.5)


## The items (kit, part prefix, transform in the piece frame) of barrel, crate, stump and log; `mg` is a Merger (one piece) or a Recorder (batch).
static func _small_items(mg: Merger, type: String, p: Dictionary, ctx: WorldCtx) -> void:
	var prm := _prm(p)
	var sd := _seed(p)
	var count := clampi(int(prm.get("count", 1)), 1, 3)
	var offs := [Vector2(0.0, 0.0), Vector2(0.62, 0.35), Vector2(-0.3, 0.7)]
	for i in count:
		var o: Vector2 = offs[i]
		var yaw := _h(sd, i + 1) * TAU
		var y := _gy(ctx, p, o.x, o.y)
		var bas := Basis(Vector3.UP, yaw)
		match type:
			"barrel":
				mg.add("sg_props", "barrel-", Transform3D(bas, Vector3(o.x, y, o.y)))
			"crate":
				var up := Vector3(o.x, y, o.y)
				if count == 3 and i == 2:
					up = Vector3(0.28, y + 0.62, 0.17)
				mg.add("sg_props", "crate-", Transform3D(bas, up))
			"stump":
				mg.add("sg_props", "stump-", Transform3D(bas, Vector3(o.x * 1.3, y, o.y * 1.3)))
			"log":
				var ln := float(prm.get("length", 3.0))
				var bl := Basis(Vector3.UP, yaw * 0.15) * Basis.from_scale(Vector3(1.0, 1.0, ln / 3.0))
				mg.add("sg_props", "log-", Transform3D(bl, Vector3(o.x * 0.8, y, o.y * 0.8 - 0.1)))


## arrows, spears, shields and corpses_pile: many small things merged into a few meshes.
static func _scatter(piece: WorldPiece, type: String, p: Dictionary, ctx: WorldCtx) -> void:
	var mg := Merger.new()
	_scatter_items(mg, type, p, ctx)
	mg.build(piece)


## The items of arrows, spears, shields and corpses_pile (see _small_items).
static func _scatter_items(mg: Merger, type: String, p: Dictionary, ctx: WorldCtx) -> void:
	var prm := _prm(p)
	var sd := _seed(p)
	match type:
		"arrows":
			var count := clampi(int(prm.get("count", 8)), 1, 60)
			var radius := float(prm.get("radius", 1.2))
			var base_yaw := _h(sd, 0) * TAU
			for i in count:
				var a := _h(sd, i * 4 + 1) * TAU
				var r := sqrt(_h(sd, i * 4 + 2)) * radius
				var x := cos(a) * r
				var z := sin(a) * r
				var tilt := 0.15 + _h(sd, i * 4 + 3) * 0.55
				var bas := Basis(Vector3.UP, base_yaw + (_h(sd, i * 4 + 4) - 0.5) * 0.8) * Basis(Vector3.RIGHT, tilt)
				mg.add("sg_props", "arrow-", Transform3D(bas, Vector3(x, _gy(ctx, p, x, z), z)))
		"spears":
			var count2 := clampi(int(prm.get("count", 6)), 1, 40)
			var radius2 := float(prm.get("radius", 1.8))
			var kinds := ["spear-", "spear_broken-", "dao-", "ji-", "bow-", "spear-", "spear_broken-"]
			for i in count2:
				var a2 := _h(sd, i * 5 + 1) * TAU
				var r2 := sqrt(_h(sd, i * 5 + 2)) * radius2
				var x2 := cos(a2) * r2
				var z2 := sin(a2) * r2
				var kind: String = kinds[int(_h(sd, i * 5 + 3) * 6.999)]
				var bas2 := Basis(Vector3.UP, _h(sd, i * 5 + 4) * TAU) * Basis(Vector3.RIGHT, (_h(sd, i * 5 + 5) - 0.5) * 0.12)
				mg.add("sg_props", kind, Transform3D(bas2, Vector3(x2, _gy(ctx, p, x2, z2), z2)))
		"shields":
			var count3 := clampi(int(prm.get("count", 5)), 1, 40)
			var radius3 := float(prm.get("radius", 1.6))
			for i in count3:
				var a3 := _h(sd, i * 5 + 1) * TAU
				var r3 := sqrt(_h(sd, i * 5 + 2)) * radius3
				var x3 := cos(a3) * r3
				var z3 := sin(a3) * r3
				var tall := _h(sd, i * 5 + 3) < 0.3
				var bas3 := Basis(Vector3.UP, _h(sd, i * 5 + 4) * TAU) * Basis(Vector3.RIGHT, (_h(sd, i * 5 + 5) - 0.5) * 0.35) * Basis(Vector3.FORWARD, (_h(sd, i * 5 + 6) - 0.5) * 0.3)
				mg.add("sg_props", "shield_tall-" if tall else "shield-", Transform3D(bas3, Vector3(x3, _gy(ctx, p, x3, z3), z3)))
		"corpses_pile":
			var size := clampf(float(prm.get("size", 1.0)), 0.4, 3.0)
			var heap := Basis(Vector3.UP, _h(sd, 8) * TAU) * Basis.from_scale(Vector3(size, size, size))
			mg.add("sg_props", "armor_heap-", Transform3D(heap, Vector3(0.0, _gy(ctx, p, 0.0, 0.0), 0.0)))
			var extra := clampi(int(prm.get("extra", 6)), 0, 30)
			for i in extra:
				var a4 := _h(sd, i * 4 + 20) * TAU
				var r4 := (1.3 + _h(sd, i * 4 + 21) * 1.4) * size
				var x4 := cos(a4) * r4
				var z4 := sin(a4) * r4
				var y4 := _gy(ctx, p, x4, z4)
				var kind4 := _h(sd, i * 4 + 22)
				var yaw4 := _h(sd, i * 4 + 23) * TAU
				if kind4 < 0.3:
					mg.add("sg_props", "helmet-", Transform3D(Basis(Vector3.UP, yaw4) * Basis(Vector3.RIGHT, (_h(sd, i + 60) - 0.5) * 2.4), Vector3(x4, y4 + 0.1, z4)))
				elif kind4 < 0.55:
					mg.add("sg_props", "shield-", Transform3D(Basis(Vector3.UP, yaw4) * Basis(Vector3.RIGHT, (_h(sd, i + 70) - 0.5) * 0.3), Vector3(x4, y4, z4)))
				elif kind4 < 0.8:
					mg.add("sg_props", "spear-" if _h(sd, i + 80) < 0.5 else "ji-", Transform3D(Basis(Vector3.UP, yaw4), Vector3(x4, y4, z4)))
				else:
					mg.add("sg_props", "dao-", Transform3D(Basis(Vector3.UP, yaw4), Vector3(x4, y4, z4)))


# ======================================================================= batches
## True for the types that build_batch draws with MultiMeshes (many placements, one node).
static func has_batch(type: String) -> bool:
	return BATCH.has(type)


## ONE node for ALL placements (the dictionaries of build(): pos, yaw, scale, params, seed) of one type: per cell of opts.cell metres
## (default from BATCH) and per kit part one MultiMeshInstance3D, hidden beyond the view distance (times opts.far_scale).
## It draws exactly what build() makes (the same items, see _small_items), but it is static: no ids, no ignite, break or team colours.
## A placement that must burn or break is built with build() instead. Node meta: "instances", "multimeshes".
static func build_batch(type: String, placements: Array, ctx: WorldCtx, opts := {}) -> Node3D:
	var root := Node3D.new()
	root.name = "siege_" + type
	root.set_meta("instances", 0)
	root.set_meta("multimeshes", 0)
	if not BATCH.has(type) or placements.is_empty():
		return root
	var cfg: Array = BATCH[type]
	var cell := maxf(8.0, float(opts.get("cell", cfg[0])))
	var reach := float(cfg[1]) * float(opts.get("far_scale", 1.0)) + cell * 0.7
	var cells := {}
	var resolved := {}
	var total := 0
	for pl in placements:
		var p: Dictionary = pl
		var pos := _pos(p)
		var ck := Vector2i(int(floor(pos.x / cell)), int(floor(pos.y / cell)))
		if not cells.has(ck):
			cells[ck] = {}
		var groups: Dictionary = cells[ck]
		var rec := Recorder.new()
		_batch_items(rec, type, p, ctx)
		var place := Transform3D(Basis(Vector3.UP, _yaw(p)) * Basis.from_scale(Vector3.ONE * _sc(p)), Vector3(pos.x, _hgt(ctx, pos.x, pos.y), pos.y))
		for it in rec.items:
			var item: Array = it
			var rk := "%s|%s|%s|%s" % [item[0], item[1], str(item[3]), str(item[4])]
			if not resolved.has(rk):
				resolved[rk] = _batch_parts(str(item[0]), str(item[1]), item[3] as Array, item[4] as Dictionary)
			for part in resolved[rk]:
				var pd: Dictionary = part
				var gk := str(pd["key"])
				if not groups.has(gk):
					groups[gk] = {"mesh": pd["mesh"], "mat": pd["mat"], "xf": []}
				var xfs: Array = (groups[gk] as Dictionary)["xf"]
				xfs.append(place * (item[2] as Transform3D))
				total += 1
	var shadow := GeometryInstance3D.SHADOW_CASTING_SETTING_ON if bool(cfg[2]) else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var count := 0
	for ck in cells:
		var k2: Vector2i = ck
		var groups2: Dictionary = cells[ck]
		for gk in groups2:
			var g: Dictionary = groups2[gk]
			var xfs2: Array = g["xf"]
			var mm := MultiMesh.new()
			mm.transform_format = MultiMesh.TRANSFORM_3D
			mm.mesh = g["mesh"] as Mesh
			mm.instance_count = xfs2.size()
			for i in xfs2.size():
				mm.set_instance_transform(i, xfs2[i] as Transform3D)
			var mmi := MultiMeshInstance3D.new()
			mmi.name = "c%d_%d_%s" % [k2.x, k2.y, str(gk)]
			mmi.multimesh = mm
			mmi.material_override = WorldTrims.material(str(g["mat"]))
			mmi.cast_shadow = shadow
			mmi.visibility_range_end = reach
			mmi.visibility_range_end_margin = reach * 0.06
			root.add_child(mmi)
			count += 1
	root.set_meta("instances", total)
	root.set_meta("multimeshes", count)
	return root


## The items of one placement, in the frame of the piece (the same geometry as build()).
static func _batch_items(mg: Recorder, type: String, p: Dictionary, ctx: WorldCtx) -> void:
	match type:
		"barrel", "crate", "stump", "log":
			_small_items(mg, type, p, ctx)
		"arrows", "spears", "shields":
			_scatter_items(mg, type, p, ctx)
		"haystack":
			mg.add("sg_camp", "haystack-", Transform3D.IDENTITY)
		"cart":
			var prm := _prm(p)
			var xf := Transform3D.IDENTITY
			if bool(prm.get("broken", false)):
				xf = Transform3D(Basis(Vector3.BACK, deg_to_rad(11.0)), Vector3(0.0, -0.1, 0.0))
			mg.add("sg_camp", "cart-", xf, _cart_excl(prm, "cart-"))


## Kit parts that an item adds: [{"key", "mesh", "mat"}] (the filter of Merger.add).
static func _batch_parts(kit_name: String, prefix: String, exclude: Array, over: Dictionary) -> Array:
	var out: Array = []
	var kit := WorldKitMesh.load_kit(kit_name)
	if kit.is_empty():
		return out
	var parts: Dictionary = kit["parts"]
	for key in parts:
		var pn: String = key
		if prefix != "" and not pn.begins_with(prefix):
			continue
		if _starts_any(pn, exclude):
			continue
		var part: Dictionary = parts[key]
		var mat: String = over.get(pn, part["mat"])
		out.append({"key": kit_name + "_" + pn.replace("-", "_") + "_" + mat, "mesh": part["mesh"], "mat": mat})
	return out


# ======================================================================= chained fleet: decks and links
## Rectangle of a deck or link in local coordinates (relative to the piece origin, which is the rect centre):
## {"x0","x1","z0","z1","cx","cz","lx","lz","len","wid","along_z"}. params.rect = [x0, z0, x1, z1] in world coordinates.
static func _deck_rect(p: Dictionary, default_size: Vector2) -> Dictionary:
	var prm := _prm(p)
	var pos := _pos(p)
	var x0 := pos.x - default_size.x * 0.5
	var x1 := pos.x + default_size.x * 0.5
	var z0 := pos.y - default_size.y * 0.5
	var z1 := pos.y + default_size.y * 0.5
	var rv: Variant = prm.get("rect", null)
	if rv is Array and (rv as Array).size() >= 4:
		var a: Array = rv
		x0 = minf(float(a[0]), float(a[2]))
		x1 = maxf(float(a[0]), float(a[2]))
		z0 = minf(float(a[1]), float(a[3]))
		z1 = maxf(float(a[1]), float(a[3]))
	x0 -= pos.x
	x1 -= pos.x
	z0 -= pos.y
	z1 -= pos.y
	var lx := maxf(x1 - x0, 0.5)
	var lz := maxf(z1 - z0, 0.5)
	return {"x0": x0, "x1": x1, "z0": z0, "z1": z1, "cx": (x0 + x1) * 0.5, "cz": (z0 + z1) * 0.5, "lx": lx, "lz": lz,
		"along_z": lz >= lx, "len": maxf(lx, lz), "wid": minf(lx, lz)}


## Ends of a link in local coordinates: {"e0","e1","dir","len","c"}; dir points from deck a to deck b (params.a, params.b are the deck centres).
static func _link_geom(p: Dictionary) -> Dictionary:
	var prm := _prm(p)
	var g := _deck_rect(p, Vector2(6.0, 16.0))
	var d := Vector2(0.0, 1.0) if bool(g["along_z"]) else Vector2(1.0, 0.0)
	if prm.has("a") and prm.has("b"):
		var pa := _v2(prm["a"])
		var pb := _v2(prm["b"])
		if (pb - pa).dot(d) < 0.0:
			d = -d
	var c := Vector2(float(g["cx"]), float(g["cz"]))
	var ln: float = g["len"]
	return {"e0": c - d * ln * 0.5, "e1": c + d * ln * 0.5, "dir": d, "len": ln, "c": c}


## Planks 3.2 m long laid across the field: rows are stacked along x (pitch 0.292), the planks of a row run along z with
## staggered butt joints. The top face is at `y`, every plank has its own shade and texture offset.
static func _plank_field(b: Mb, x0: float, x1: float, z0: float, z1: float, y: float, sd: int) -> void:
	var rows := ceili((x1 - x0) / PLANK_PITCH)
	for r in rows:
		var xa := x0 + float(r) * PLANK_PITCH
		var xb := minf(xa + PLANK_W, x1)
		if xb - xa < 0.05:
			continue
		var za := z0 - _h(sd, r * 7 + 3) * PLANK_LEN
		var seg := 0
		while za < z1 - 0.01:
			var zb := za + PLANK_LEN
			var pa := maxf(za, z0)
			var pb := minf(zb, z1)
			if za > z0:
				pa += 0.012
			if zb < z1:
				pb -= 0.012
			if pb - pa > 0.05:
				var shade := 0.8 + 0.32 * _h(sd, r * 31 + seg * 5 + 11)
				var col := Color(shade, shade * 0.98, shade * 0.94)
				var uo := _h(sd, r * 13 + seg * 3 + 5) * 6.0
				b.quad(Vector3(xa, y, pa), Vector3(xa, y, pb), Vector3(xb, y, pb), Vector3(xb, y, pa), Vector3.UP,
					Vector2(pa + uo, xa), Vector2(pb + uo, xa), Vector2(pb + uo, xb), Vector2(pa + uo, xb), col)
			za = zb
			seg += 1


static func _mb(mbs: Dictionary, trim: String) -> Mb:
	if not mbs.has(trim):
		mbs[trim] = Mb.new()
	return mbs[trim]


## A rope that lies on the deck between two points with a little slack.
static func _rope_pts(a: Vector3, b: Vector3, wobble: float, n: int, sd: int) -> Array:
	var pts: Array = []
	var d := b - a
	var side := Vector3(-d.z, 0.0, d.x).normalized()
	for i in n + 1:
		var t := float(i) / float(n)
		var q := a.lerp(b, t)
		q += side * (sin(t * PI * 2.0 + float(sd % 7)) * wobble)
		q.y = a.y + 0.03 * sin(t * PI * 3.0 + float(sd % 5))
		pts.append(q)
	return pts


## Catenary-like chain between two post tops that sags by `sag` in the middle.
static func _chain_pts(a: Vector3, b: Vector3, sag: float, n: int) -> Array:
	var pts: Array = []
	for i in n + 1:
		var t := float(i) / float(n)
		var q := a.lerp(b, t)
		q.y -= 4.0 * sag * t * (1.0 - t)
		pts.append(q)
	return pts


static func _deck(piece: DeckPiece, p: Dictionary, ctx: WorldCtx) -> void:
	var prm := _prm(p)
	var g := _deck_rect(p, Vector2(12.0, 24.0))
	var ln: float = g["len"]
	var wid: float = g["wid"]
	var along_z: bool = g["along_z"]
	var cx: float = g["cx"]
	var cz: float = g["cz"]
	var label := str(prm.get("name", piece.piece_id))
	if label != "":
		piece.name = label.validate_node_name()
	var sd := int(prm.get("seed", p.get("seed", label.hash())))
	var bob := Bob.new()
	bob.name = "float"
	bob.level = float(prm.get("level", WATER))
	bob.amp = 0.0
	piece.add_child(bob)
	# canonical frame: long axis = x, across = z, centred; T puts it on the rectangle
	var tf := Transform3D(Basis(Vector3.UP, -PI * 0.5) if along_z else Basis.IDENTITY, Vector3(cx, 0.0, cz))
	var mg := Merger.new()
	var mbs := {}
	var half_l := ln * 0.5
	var half_w := wid * 0.5
	# lashed hulls under the planks, side by side across the deck, in modules along it
	var n_h := clampi(int(prm.get("hulls", clampi(roundi(wid / 3.0), 3, 5))), 3, 5)
	var n_mod := maxi(1, roundi(ln / 10.0))
	var l_mod := ln / float(n_mod)
	var bw := clampf((wid / float(n_h) - 0.35) / 2.4, 0.5, 1.8)
	for j in n_h:
		var zj := -half_w + (float(j) + 0.5) * wid / float(n_h)
		for k in n_mod:
			var xk := -half_l + (float(k) + 0.5) * l_mod
			var hb := Basis(Vector3.UP, PI * 0.5) * Basis.from_scale(Vector3(bw, 1.0, (l_mod + 0.4) / 10.0))
			mg.add("sg_deck", "hull-", tf * Transform3D(hb, Vector3(xk, 0.0, zj)))
	# dark floor under the planks so that the joints never show the water, cross beams on the hulls
	var dark := _mb(mbs, "wood_dark")
	dark.quad(Vector3(-half_l, DECK_TOP - 0.065, -half_w), Vector3(-half_l, DECK_TOP - 0.065, half_w), Vector3(half_l, DECK_TOP - 0.065, half_w), Vector3(half_l, DECK_TOP - 0.065, -half_w),
		Vector3.UP, Vector2(-half_l, -half_w), Vector2(-half_l, half_w), Vector2(half_l, half_w), Vector2(half_l, -half_w))
	var bx := -half_l + 1.0
	while bx < half_l - 0.5:
		dark.box(Vector3(bx, 0.27, 0.0), Vector3(0.2, 0.14, wid - 0.1))
		bx += 2.4
	# planks and the weathered edge boards
	_plank_field(_mb(mbs, "wood_plank"), -half_l, half_l, -half_w, half_w, DECK_TOP, sd)
	var edge := _mb(mbs, "wood_weathered")
	for sgn in [-1.0, 1.0]:
		edge.box(Vector3(0.0, 0.31, float(sgn) * (half_w - 0.14)), Vector3(ln, 0.22, 0.28))
		edge.box(Vector3(float(sgn) * (half_l - 0.14), 0.31, 0.0), Vector3(0.28, 0.22, maxf(0.1, wid - 0.56)))
	# mast stumps
	var n_st := clampi(int(prm.get("stumps", clampi(int(ln / 9.0), 1, 3))), 0, 4)
	var stumps: Array = []
	for i in n_st:
		var su := -half_l + (float(i) + 0.5) * ln / float(n_st) + (_h(sd, 40 + i) - 0.5) * ln / float(n_st) * 0.4
		var sw := (_h(sd, 50 + i) - 0.5) * maxf(0.0, wid - 3.4)
		stumps.append(Vector2(su, sw))
		mg.add("sg_deck", "stump-", tf * Transform3D(Basis(Vector3.UP, _h(sd, 60 + i) * TAU), Vector3(su, DECK_TOP, sw)))
	# cleats on both edges and rope lines across the deck, one long line, rope coils
	var n_rope := clampi(int(ln / 7.0), 1, 5)
	var rope := _mb(mbs, "rope")
	for i in n_rope:
		var ru := -half_l + (float(i) + 0.5) * ln / float(n_rope) + (_h(sd, 70 + i) - 0.5) * 1.2
		var ra := Vector3(ru, DECK_TOP + 0.045, -half_w + 0.5)
		var rb := Vector3(ru + (_h(sd, 80 + i) - 0.5) * 2.0, DECK_TOP + 0.045, half_w - 0.5)
		mg.add("sg_deck", "cleat-", tf * Transform3D(Basis.IDENTITY, Vector3(ra.x, DECK_TOP, ra.z)))
		mg.add("sg_deck", "cleat-", tf * Transform3D(Basis.IDENTITY, Vector3(rb.x, DECK_TOP, rb.z)))
		rope.tube(_rope_pts(ra, rb, 0.2, 10, sd + i), 0.035, 4)
	var long_a := Vector3(-half_l + 1.2, DECK_TOP + 0.045, (_h(sd, 90) - 0.5) * wid * 0.5)
	var long_b := Vector3(half_l - 1.2, DECK_TOP + 0.045, (_h(sd, 91) - 0.5) * wid * 0.5)
	rope.tube(_rope_pts(long_a, long_b, 0.35, maxi(8, int(ln / 2.0)), sd), 0.03, 4)
	for i in 2:
		var cu := -half_l + 1.6 + _h(sd, 95 + i) * (ln - 3.2)
		var cw := (half_w - 1.1) * (1.0 if i == 0 else -1.0)
		mg.add("sg_deck", "coil-", tf * Transform3D(Basis(Vector3.UP, _h(sd, 97 + i) * TAU), Vector3(cu, DECK_TOP, cw)))
	# cargo: barrels, crates and sacks that keep clear of the stumps
	var n_cargo := clampi(int(prm.get("cargo", int(ln * wid / 50.0))), 0, 24)
	var placed: Array = []
	for i in n_cargo:
		for attempt in 6:
			var cu2 := -half_l + 1.0 + _h(sd, 200 + i * 7 + attempt) * (ln - 2.0)
			var cw2 := (_h(sd, 300 + i * 7 + attempt) - 0.5) * (wid - 2.0)
			var q := Vector2(cu2, cw2)
			var clear := true
			for st in stumps:
				if (st as Vector2).distance_to(q) < 1.5:
					clear = false
			for o in placed:
				if (o as Vector2).distance_to(q) < 1.0:
					clear = false
			if not clear:
				continue
			placed.append(q)
			var kind := _h(sd, 400 + i)
			var yaw := _h(sd, 500 + i) * TAU
			var at := Vector3(cu2, DECK_TOP, cw2)
			if kind < 0.45:
				mg.add("sg_props", "barrel-", tf * Transform3D(Basis(Vector3.UP, yaw), at))
			elif kind < 0.8:
				mg.add("sg_props", "crate-", tf * Transform3D(Basis(Vector3.UP, yaw), at))
				if kind > 0.7:
					mg.add("sg_props", "crate-", tf * Transform3D(Basis(Vector3.UP, yaw + 0.5), at + Vector3(0.0, 0.62, 0.0)))
			else:
				mg.add("sg_props", "sack-", tf * Transform3D(Basis(Vector3.UP, yaw), at))
				mg.add("sg_props", "sack-", tf * Transform3D(Basis(Vector3.UP, yaw + 1.0), at + Vector3(0.35, 0.0, 0.2)))
			break
	for trim in mbs:
		var mesh: ArrayMesh = (mbs[trim] as Mb).build()
		mg.add_mesh(str(trim), mesh, tf)
	mg.build(bob)
	# flames along the deck: at most 6, cheap
	var n_fire := clampi(int(ln / 5.0), 2, 6)
	var fires: Array = []
	for i in n_fire:
		var fu := -half_l + (float(i) + 0.5) * ln / float(n_fire) + (_h(sd, 600 + i) - 0.5) * 1.5
		var fw := (_h(sd, 700 + i) - 0.5) * wid * 0.45
		fires.append(tf * Vector3(fu, DECK_TOP + 0.05, fw))
	var smokes: Array = []
	smokes.append(tf * Vector3(-half_l * 0.35, DECK_TOP + 0.6, 0.0))
	smokes.append(tf * Vector3(half_l * 0.35, DECK_TOP + 0.6, 0.0))
	piece.setup(bob, ctx, fires, smokes)
	if bool(prm.get("burning", false)):
		piece.set_state("burning")
	elif str(prm.get("state", "intact")) != "intact":
		piece.set_state(str(prm.get("state")))


## One half of a link in its own frame: hinge at the origin, +x towards the middle, z across (6 m), y up from the waterline.
## Returns the chain mesh instance (so that the chains can glow).
static func _link_half(half: Node3D, lh: float, sd: int, winch: bool) -> MeshInstance3D:
	var mg := Merger.new()
	var mbs := {}
	var chain := Mb.new()
	var dark := _mb(mbs, "wood_dark")
	dark.quad(Vector3(0.0, DECK_TOP - 0.065, -3.0), Vector3(0.0, DECK_TOP - 0.065, 3.0), Vector3(lh, DECK_TOP - 0.065, 3.0), Vector3(lh, DECK_TOP - 0.065, -3.0),
		Vector3.UP, Vector2(0.0, -3.0), Vector2(0.0, 3.0), Vector2(lh, 3.0), Vector2(lh, -3.0))
	var bx := 0.9
	while bx < lh - 0.3:
		dark.box(Vector3(bx, 0.27, 0.0), Vector3(0.2, 0.14, 5.9))
		bx += 2.4
	_plank_field(_mb(mbs, "wood_plank"), 0.0, lh, -3.0, 3.0, DECK_TOP, sd)
	var edge := _mb(mbs, "wood_weathered")
	for sgn in [-1.0, 1.0]:
		edge.box(Vector3(lh * 0.5, 0.31, float(sgn) * 2.86), Vector3(lh, 0.22, 0.28))
	edge.box(Vector3(0.14, 0.31, 0.0), Vector3(0.28, 0.22, 5.44))
	# small boats under the planks, lying across the walkway
	var nb := maxi(1, roundi(lh / 3.0))
	var sp := lh / float(nb)
	for i in nb:
		var hb := Basis.from_scale(Vector3(clampf((sp - 0.3) / 2.4, 0.5, 1.4), 1.0, 0.56))
		mg.add("sg_deck", "hull-", Transform3D(hb, Vector3((float(i) + 0.5) * sp, 0.0, 0.0)), ["hull-rope"])
	# chain posts on both edges, chains between them (sag 0.4 m)
	var n_seg := maxi(1, ceili(lh / 4.5))
	var post := _mb(mbs, "wood_dark")
	var cap := _mb(mbs, "iron")
	var top_y := DECK_TOP + 1.05
	for sgn2 in [-1.0, 1.0]:
		var tops: Array = []
		for k in n_seg + 1:
			var px := clampf(float(k) * lh / float(n_seg), 0.16, lh - 0.1)
			var pz := float(sgn2) * 2.86
			post.box(Vector3(px, DECK_TOP + 0.55, pz), Vector3(0.14, 1.1, 0.14))
			cap.box(Vector3(px, top_y + 0.02, pz), Vector3(0.2, 0.1, 0.2))
			tops.append(Vector3(px, top_y - 0.02, pz))
		for k in n_seg:
			chain.tube(_chain_pts(tops[k], tops[k + 1], 0.4, 8), 0.03, 4)
		if winch:
			var first: Vector3 = tops[0]
			var drum := Vector3(1.6, DECK_TOP + 0.95, float(sgn2) * 0.95)
			chain.tube(_chain_pts(drum, first, 0.1, 5), 0.03, 4)
	if winch:
		mg.add("sg_deck", "winch-", Transform3D(Basis(Vector3.UP, PI * 0.5), Vector3(1.6, DECK_TOP, 0.0)))
	for trim in mbs:
		mg.add_mesh(str(trim), (mbs[trim] as Mb).build(), Transform3D.IDENTITY)
	mg.build(half)
	var cm := MeshInstance3D.new()
	cm.name = "chain"
	cm.mesh = chain.build()
	cm.material_override = WorldTrims.material("iron")
	half.add_child(cm)
	return cm


static func _link(piece: LinkPiece, p: Dictionary, ctx: WorldCtx) -> void:
	var prm := _prm(p)
	var g := _link_geom(p)
	var e0: Vector2 = g["e0"]
	var e1: Vector2 = g["e1"]
	var d: Vector2 = g["dir"]
	var ln: float = g["len"]
	var lh := ln * 0.5
	var sd := int(prm.get("seed", p.get("seed", piece.piece_id.hash())))
	var bob := Bob.new()
	bob.name = "float"
	bob.level = float(prm.get("level", WATER))
	bob.amp = 0.0
	piece.add_child(bob)
	var u3 := Vector3(d.x, 0.0, d.y)
	var half_a := Node3D.new()
	half_a.name = "half_a"
	half_a.transform = Transform3D(Basis(u3, Vector3.UP, u3.cross(Vector3.UP)), Vector3(e0.x, 0.0, e0.y))
	var half_b := Node3D.new()
	half_b.name = "half_b"
	half_b.transform = Transform3D(Basis(-u3, Vector3.UP, (-u3).cross(Vector3.UP)), Vector3(e1.x, 0.0, e1.y))
	bob.add_child(half_a)
	bob.add_child(half_b)
	var ca := _link_half(half_a, lh, sd, bool(prm.get("winch", false)))
	var cb := _link_half(half_b, lh, sd + 17, false)
	var mid := (e0 + e1) * 0.5
	var smokes: Array = [Vector3(e0.x + d.x * lh * 0.5, DECK_TOP + 0.8, e0.y + d.y * lh * 0.5), Vector3(mid.x, DECK_TOP + 0.8, mid.y), Vector3(e1.x - d.x * lh * 0.5, DECK_TOP + 0.8, e1.y - d.y * lh * 0.5)]
	var angle := clampf(asin(clampf(1.6 / maxf(lh, 1.7), 0.0, 0.95)), 0.1, 0.45)
	piece.setup(bob, ctx, half_a, half_b, [ca, cb], smokes, Vector3.UP.cross(u3), angle)
	var st := str(prm.get("state", "intact"))
	if st != "intact":
		piece.set_state(st)

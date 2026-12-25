class_name WorldWater
extends Node3D
## Water surfaces (owner: weather agent): rivers (ribbon along a smoothed path), lakes and marsh (triangulated polygon), sea (a big grid
## beyond one edge). Contract: docs/MAP_KIT.md 2 and 5b. One shader (world_water.gdshader), no planar reflection.
##   build_steps(ctx) -> small callables;  level() -> float;  is_water(x, z) -> bool;  is_deep(x, z) -> bool
##   static polygons(water, size) -> [{poly: [[x, z]...], shallow: bool, ways: [...], kind, level, rect: [x0, z0, x1, z1]}]
## polygons() is the single source of the outline: the visuals use the same smoothed river path, and the obstacle code (WorldObstacles) and the
## terrain use this function. NOTE for the terrain: the water plane lies at `level` (default -0.35). The ground must dip below it inside the
## polygons (use shore_factor() for a smooth bank), otherwise the plane is hidden under the flat ground. The mesh reaches BANK metres past the
## outline so that the bank slope never shows a gap; the depth texture makes the water clear and foamy where the ground comes up.

const ASSET := "res://assets/world/"
const SHADER := "res://shaders/world_water.gdshader"
const DEFAULT_LEVEL := -0.35
const BANK := 2.0        ## metres the river mesh reaches past its outline
const STEP := 2.0        ## metres between samples of a smoothed path
const COLS := 7          ## vertices across a river ribbon: outer, edge, half, centre, half, edge, outer

var _ctx: WorldCtx
var _entries: Array = []
var _polys: Array = []
var _pv: Array[PackedVector2Array] = []
var _rects: Array[Rect2] = []
var _level := DEFAULT_LEVEL
var _mats: Array[ShaderMaterial] = []
var _nmap: Texture2D
var _wet_timer := 0.0
var _glint_timer := 0.0

func _init() -> void:
	WorldWeather.register_globals()

# ============================================================================================ shared geometry (pure, static)

static func _v2(v: Variant) -> Vector2:
	if v is Vector2:
		return v as Vector2
	if v is Array and (v as Array).size() >= 2:
		return Vector2(float((v as Array)[0]), float((v as Array)[1]))
	return Vector2.ZERO

static func _cr(p0: Vector2, p1: Vector2, p2: Vector2, p3: Vector2, t: float) -> Vector2:
	var t2 := t * t
	var t3 := t2 * t
	return 0.5 * ((2.0 * p1) + (-p0 + p2) * t + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2 + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3)

## Catmull-Rom smoothed polyline [[x, z]...] -> points about `step` metres apart (the first and last point are kept).
static func smooth_path(path: Array, step := STEP) -> PackedVector2Array:
	var pts: Array[Vector2] = []
	for p in path:
		pts.append(_v2(p))
	var out := PackedVector2Array()
	var n := pts.size()
	if n < 2:
		return out
	for i in n - 1:
		var p0 := pts[maxi(i - 1, 0)]
		var p1 := pts[i]
		var p2 := pts[i + 1]
		var p3 := pts[mini(i + 2, n - 1)]
		var cnt := maxi(int(ceil(p1.distance_to(p2) / maxf(step, 0.5))), 1)
		for j in cnt:
			out.append(_cr(p0, p1, p2, p3, float(j) / float(cnt)))
	out.append(pts[n - 1])
	return out

## Outline data of a river: {c: centre points, norm: unit normals, hw: half width of the water (shrunk at tight bends so that the two banks never
## cross), off: half width of the mesh (hw + bank), endk: 0..1 fade at both ends of the path}.
static func river_outline(path: Array, width: float, bank: float) -> Dictionary:
	var c := smooth_path(path, STEP)
	var n := c.size()
	var norm := PackedVector2Array()
	var hw := PackedFloat32Array()
	var off := PackedFloat32Array()
	var endk := PackedFloat32Array()
	if n < 2:
		return {"c": c, "norm": norm, "hw": hw, "off": off, "endk": endk}
	norm.resize(n)
	hw.resize(n)
	off.resize(n)
	endk.resize(n)
	var rad := PackedFloat32Array()
	rad.resize(n)
	for i in n:
		var a := c[maxi(i - 1, 0)]
		var b := c[mini(i + 1, n - 1)]
		var t := b - a
		t = Vector2(1, 0) if t.length() < 0.0001 else t.normalized()
		norm[i] = Vector2(-t.y, t.x)
		var r := 100000.0
		if i > 0 and i < n - 1:
			var p0 := c[i - 1]
			var p1 := c[i]
			var p2 := c[i + 1]
			var area2 := absf((p1 - p0).cross(p2 - p0))
			if area2 > 0.0001:
				r = p0.distance_to(p1) * p1.distance_to(p2) * p0.distance_to(p2) / (2.0 * area2)
		rad[i] = r
		hw[i] = maxf(minf(width * 0.5, 0.9 * r), 0.5)
	for pass_i in 2:
		var tmp := hw.duplicate()
		for i in range(1, n - 1):
			tmp[i] = 0.25 * hw[i - 1] + 0.5 * hw[i] + 0.25 * hw[i + 1]
		hw = tmp
	var cum := PackedFloat32Array()
	cum.resize(n)
	for i in range(1, n):
		cum[i] = cum[i - 1] + c[i].distance_to(c[i - 1])
	var total := cum[n - 1]
	for i in n:
		off[i] = maxf(hw[i], minf(hw[i] + bank, 0.97 * rad[i]))
		endk[i] = clampf(minf(cum[i], total - cum[i]) / 18.0, 0.0, 1.0)
	return {"c": c, "norm": norm, "hw": hw, "off": off, "endk": endk}

## The rectangle of a sea entry (kind sea, `side` n s e w; n = -z, s = +z, e = +x, w = -x): from the edge of the walkable
## rectangle (`size` = [W, D]) outwards `reach` metres (default 800), `inset` metres inside the edge (default 0).
static func sea_rect(w: Dictionary, size: Vector2) -> PackedVector2Array:
	var side := String(w.get("side", "s"))
	var hx := size.x * 0.5
	var hz := size.y * 0.5
	var reach := float(w.get("reach", 800.0))
	var inset := float(w.get("inset", 0.0))
	var along := maxf(hx, hz) + reach
	var x0 := -along
	var x1 := along
	var z0 := -along
	var z1 := along
	match side:
		"n":
			z0 = -hz - reach
			z1 = -hz + inset
		"e":
			x0 = hx - inset
			x1 = hx + reach
		"w":
			x0 = -hx - reach
			x1 = -hx + inset
		_:
			z0 = hz - inset
			z1 = hz + reach
	return PackedVector2Array([Vector2(x0, z0), Vector2(x1, z0), Vector2(x1, z1), Vector2(x0, z1)])

static func _arr(p: PackedVector2Array) -> Array:
	var out: Array = []
	for v in p:
		out.append([v.x, v.y])
	return out

## Outlines of all water for navigation, terrain and visuals: [{poly: [[x, z]...], shallow: bool, ways: [[x0, z0, x1, z1, hw]...],
## kind, level, rect}]. `size` = [W, D] of map.size (only the sea needs it). River: outline of the smoothed ribbon (same as the mesh).
## Lake and marsh: the polygon as given. Sea: a rectangle beyond one edge. `shallow` defaults to true for marsh. Entries without
## a usable shape are left out. Pure function: no scene access.
static func polygons(water: Array, size := Vector2(200.0, 160.0)) -> Array:
	var out: Array = []
	for w_v in water:
		if not w_v is Dictionary:
			continue
		var w := w_v as Dictionary
		var kind := String(w.get("kind", "river"))
		var poly := PackedVector2Array()
		if kind == "river":
			var o := river_outline(w.get("path", []) as Array, float(w.get("width", 20.0)), 0.0)
			var c: PackedVector2Array = o["c"]
			if c.size() >= 2:
				var nr: PackedVector2Array = o["norm"]
				var hw: PackedFloat32Array = o["hw"]
				var left := PackedVector2Array()
				var right := PackedVector2Array()
				for i in c.size():
					left.append(c[i] + nr[i] * hw[i])
					right.append(c[i] - nr[i] * hw[i])
				right.reverse()
				poly = left + right
		elif kind == "sea":
			poly = sea_rect(w, size)
		else:
			for p in w.get("poly", []) as Array:
				poly.append(_v2(p))
		if poly.size() < 3:
			continue
		var r0 := Rect2(poly[0], Vector2.ZERO)
		for p2 in poly:
			r0 = r0.expand(p2)
		out.append({
			"poly": _arr(poly),
			"shallow": bool(w.get("shallow", kind == "marsh")),
			"ways": (w.get("ways", []) as Array).duplicate(true),
			"kind": kind,
			"level": float(w.get("level", DEFAULT_LEVEL)),
			"rect": [r0.position.x, r0.position.y, r0.end.x, r0.end.y],
		})
	return out

## Even-odd point in polygon (no engine call: Geometry2D.is_point_in_polygon triangulates and fails on collinear points).
static func point_in_poly(p: Vector2, poly: PackedVector2Array) -> bool:
	var inside := false
	var n := poly.size()
	var j := n - 1
	for i in n:
		var a := poly[i]
		var b := poly[j]
		if (a.y > p.y) != (b.y > p.y) and p.x < (b.x - a.x) * (p.y - a.y) / (b.y - a.y) + a.x:
			inside = not inside
		j = i
	return inside

static func closest_on_segment(p: Vector2, a: Vector2, b: Vector2) -> Vector2:
	var ab := b - a
	var l2 := ab.length_squared()
	if l2 < 0.000001:
		return a
	return a + ab * clampf((p - a).dot(ab) / l2, 0.0, 1.0)

static func _in_tri(p: Vector2, a: Vector2, b: Vector2, c: Vector2) -> bool:
	var d1 := (p - a).cross(b - a)
	var d2 := (p - b).cross(c - b)
	var d3 := (p - c).cross(a - c)
	var neg := d1 < 0.0 or d2 < 0.0 or d3 < 0.0
	var pos := d1 > 0.0 or d2 > 0.0 or d3 > 0.0
	return not (neg and pos)

## Ear clipping triangulation of a simple polygon (either winding). Collinear and duplicate points are dropped without a triangle, so it never
## fails on straight outlines; a self-touching polygon ends in a fan of what is left. Returns indices into `poly`. Polygons above 220 points
## give a fan from the first point (nobody draws a lake with that many corners).
static func triangulate(poly: PackedVector2Array) -> PackedInt32Array:
	var n := poly.size()
	var out := PackedInt32Array()
	if n < 3:
		return out
	var area := 0.0
	for i in n:
		area += poly[i].cross(poly[(i + 1) % n])
	var ccw := area > 0.0
	var idx: Array[int] = []
	for i in n:
		idx.append(i)
	var guard := 0
	while idx.size() > 3 and n <= 220 and guard < n * 3:
		guard += 1
		var m := idx.size()
		var done := false
		for k in m:
			var i0 := idx[(k + m - 1) % m]
			var i1 := idx[k]
			var i2 := idx[(k + 1) % m]
			var a := poly[i0]
			var b := poly[i1]
			var c := poly[i2]
			var cr := (b - a).cross(c - b)
			if absf(cr) <= 0.000001:
				idx.remove_at(k)
				done = true
				break
			if (cr > 0.0) != ccw:
				continue
			var empty := true
			for j in m:
				var ij := idx[j]
				if ij == i0 or ij == i1 or ij == i2:
					continue
				if _in_tri(poly[ij], a, b, c):
					empty = false
					break
			if not empty:
				continue
			out.append_array(PackedInt32Array([i0, i1, i2]))
			idx.remove_at(k)
			done = true
			break
		if not done:
			break
	for k in range(1, idx.size() - 1):
		out.append_array(PackedInt32Array([idx[0], idx[k], idx[k + 1]]))
	return out

## Distance from the point to the outline of the polygon [[x, z]...] (always >= 0).
static func edge_distance(poly: Array, x: float, z: float) -> float:
	var p := Vector2(x, z)
	var best := 1.0e20
	var n := poly.size()
	for i in n:
		var a := _v2(poly[i])
		var b := _v2(poly[(i + 1) % n])
		var q := closest_on_segment(p, a, b)
		best = minf(best, p.distance_to(q))
	return best

## 1 inside any water polygon, falling smoothly to 0 `bank` metres outside it. For the terrain: dip = shore_factor(...) * depth.
## `polys` is the result of polygons(). Polygons whose rectangle is farther than `bank` away are skipped without any work.
static func shore_factor(polys: Array, x: float, z: float, bank := 3.0) -> float:
	var best := 0.0
	var p := Vector2(x, z)
	for e in polys:
		var d: Dictionary = e
		var r: Array = d["rect"]
		if x < float(r[0]) - bank or x > float(r[2]) + bank or z < float(r[1]) - bank or z > float(r[3]) + bank:
			continue
		var poly: Array = d["poly"]
		var pv := PackedVector2Array()
		for q in poly:
			pv.append(_v2(q))
		if point_in_poly(p, pv):
			return 1.0
		var dist := edge_distance(poly, x, z)
		if dist < bank:
			var t := 1.0 - dist / bank
			best = maxf(best, t * t * (3.0 - 2.0 * t))
	return best

# ============================================================================================ queries

## Water height of the first water body (default -0.35).
func level() -> float:
	return _level

## True when (x, z) lies in any water polygon (also shallow ones; the `ways` crossings are not subtracted).
func is_water(x: float, z: float) -> bool:
	return _in_water(x, z, false)

## True when (x, z) lies in deep water: not shallow and not on a crossing (`ways`).
func is_deep(x: float, z: float) -> bool:
	return _in_water(x, z, true)

func _in_water(x: float, z: float, deep: bool) -> bool:
	var p := Vector2(x, z)
	for i in _pv.size():
		if not _rects[i].has_point(p):
			continue
		if not point_in_poly(p, _pv[i]):
			continue
		if not deep:
			return true
		var d: Dictionary = _polys[i]
		if bool(d["shallow"]):
			continue
		var on_way := false
		for wy in d["ways"] as Array:
			var a := wy as Array
			if a.size() >= 5:
				var q := closest_on_segment(p, Vector2(float(a[0]), float(a[1])), Vector2(float(a[2]), float(a[3])))
				if p.distance_to(q) <= float(a[4]):
					on_way = true
					break
		if not on_way:
			return true
	return false

# ============================================================================================ build steps

func build_steps(ctx: WorldCtx) -> Array[Callable]:
	_ctx = ctx
	var steps: Array[Callable] = []
	_entries = _collect(ctx)
	if _entries.is_empty():
		return steps
	var size := Vector2(ctx.half.x * 2.0, ctx.half.y * 2.0)
	_polys = polygons(_entries, size)
	_pv.clear()
	_rects.clear()
	for d in _polys:
		var pd: Dictionary = d
		var pv := PackedVector2Array()
		for q in pd["poly"] as Array:
			pv.append(_v2(q))
		_pv.append(pv)
		var r: Array = pd["rect"]
		_rects.append(Rect2(Vector2(float(r[0]), float(r[1])), Vector2(float(r[2]) - float(r[0]), float(r[3]) - float(r[1]))))
	_level = float((_entries[0] as Dictionary).get("level", DEFAULT_LEVEL))
	steps.append(_step_init)
	for i in _entries.size():
		steps.append(_step_entry.bind(i))
	return steps

## The water list of the map plus a sea entry for each terrain feature {type: "sea", side, depth} that has no sea entry on that side.
func _collect(ctx: WorldCtx) -> Array:
	var out: Array = []
	var raw: Variant = ctx.map.get("water", [])
	if raw is Array:
		for w in raw as Array:
			if w is Dictionary:
				out.append((w as Dictionary).duplicate(true))
	var terr: Variant = ctx.map.get("terrain", [])
	if terr is Array:
		for t in terr as Array:
			if not t is Dictionary:
				continue
			var td := t as Dictionary
			if String(td.get("type", "")) != "sea":
				continue
			var side := String(td.get("side", "s"))
			var have := false
			for e in out:
				var ed: Dictionary = e
				if String(ed.get("kind", "")) == "sea" and String(ed.get("side", "s")) == side:
					have = true
			if not have:
				out.append({"kind": "sea", "side": side, "depth": float(td.get("depth", 8.0))})
	return out

func _step_init() -> void:
	_nmap = _normal_tex()

func _normal_tex() -> Texture2D:
	var path := ASSET + "tex/fx_water_nor_gl.png"
	if ResourceLoader.exists(path):
		var t := load(path) as Texture2D
		if t != null:
			return t
	# fallback made in code: smooth noise turned into a normal map (tileable)
	var n := FastNoiseLite.new()
	n.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	n.fractal_type = FastNoiseLite.FRACTAL_FBM
	n.fractal_octaves = 3
	n.frequency = 0.03
	n.seed = 77
	var img := n.get_seamless_image(128, 128, false, false, 0.1, true)
	img.bump_map_to_normal_map(4.0)
	img.generate_mipmaps()
	return ImageTexture.create_from_image(img)

func _step_entry(i: int) -> void:
	var w: Dictionary = _entries[i]
	var kind := String(w.get("kind", "river"))
	var lvl := float(w.get("level", DEFAULT_LEVEL))
	var flow := _v2(w.get("flow", []))
	var mesh: ArrayMesh = null
	match kind:
		"river":
			mesh = _river_mesh(w, lvl, flow)
		"sea":
			mesh = _sea_mesh(w, lvl)
		_:
			mesh = _poly_mesh(w, lvl, flow)
	if mesh == null:
		return
	var mi := MeshInstance3D.new()
	mi.name = "Water_%s_%d" % [kind, i]
	mi.mesh = mesh
	mi.material_override = _material(kind, w, flow)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)

# ============================================================================================ material

func _hex(w: Dictionary, key: String, fallback: Color) -> Color:
	var s := String(w.get(key, ""))
	if s.begins_with("#"):
		return Color(s)
	return fallback

func _material(kind: String, w: Dictionary, flow: Vector2) -> ShaderMaterial:
	var deep := Color(0.025, 0.075, 0.10)
	var shallow := Color(0.12, 0.27, 0.27)
	var absorb := 2.0
	var clarity := 0.8
	var strength := 1.0
	var foam := 1.0
	var chop := 0.0
	var amp := 0.0
	var wave_len := 9.0
	var tile_a := 0.19
	var tile_b := 0.53
	match kind:
		"lake":
			deep = Color(0.02, 0.07, 0.11)
			strength = 0.7
		"marsh":
			deep = Color(0.045, 0.065, 0.035)
			shallow = Color(0.2, 0.22, 0.12)
			absorb = 0.8
			clarity = 0.35
			strength = 0.5
			foam = 0.4
		"sea":
			deep = Color(0.01, 0.05, 0.09)
			shallow = Color(0.08, 0.28, 0.30)
			absorb = 6.0
			clarity = 2.5
			strength = 1.3
			chop = 1.0
			amp = 0.35
			wave_len = 14.0
			tile_a = 0.09
			tile_b = 0.31
	if w.has("color"):
		deep = _hex(w, "color", deep)
		shallow = _hex(w, "shallow_color", deep.lerp(Color(0.25, 0.45, 0.42), 0.45))
	else:
		shallow = _hex(w, "shallow_color", shallow)
	var m := ShaderMaterial.new()
	m.shader = load(SHADER) as Shader
	m.set_shader_parameter("nmap", _nmap)
	m.set_shader_parameter("deep_col", deep)
	m.set_shader_parameter("shallow_col", shallow)
	m.set_shader_parameter("absorb", absorb)
	m.set_shader_parameter("clarity", clarity)
	m.set_shader_parameter("normal_strength", strength)
	m.set_shader_parameter("foam_amount", foam)
	m.set_shader_parameter("chop", chop)
	m.set_shader_parameter("wave_amp", amp)
	m.set_shader_parameter("wave_len", wave_len)
	m.set_shader_parameter("tile_a", tile_a)
	m.set_shader_parameter("tile_b", tile_b)
	m.set_shader_parameter("flow_speed", clampf(flow.length(), 0.0, 4.0) if flow.length() > 0.001 else 1.0)
	m.render_priority = -8
	_mats.append(m)
	return m

func _process(dt: float) -> void:
	if _mats.is_empty():
		return
	_wet_timer -= dt
	if _wet_timer <= 0.0:
		_wet_timer = 0.3
		for m in _mats:
			m.set_shader_parameter("wet", WorldWeather.wet_now)
	_glint_timer -= dt
	if _glint_timer <= 0.0:
		_glint_timer = 0.25
		_update_glints()

## Hands the 4 nearest fires that stand within 40 m of some water to the shader, which draws their reflection (see world_water.gdshader).
func _update_glints() -> void:
	if _ctx == null or _ctx.fx == null or not is_inside_tree():
		return
	var cam := get_viewport().get_camera_3d()
	var cpos := cam.global_position if cam != null else Vector3.ZERO
	var best: Array = []
	for e_v in _ctx.fx.fire_sources():
		var e: Array = e_v
		var pos: Vector3 = e[0]
		var p2 := Vector2(pos.x, pos.z)
		var near := false
		for r in _rects:
			if r.grow(40.0).has_point(p2):
				near = true
				break
		if near:
			best.append([pos.distance_to(cpos), pos, float(e[1])])
	best.sort_custom(func(a: Array, b: Array) -> bool: return float(a[0]) < float(b[0]))
	var arr := PackedVector4Array()
	for i in 4:
		if i < best.size():
			var b: Array = best[i]
			var pp: Vector3 = b[1]
			arr.append(Vector4(pp.x, pp.y, pp.z, float(b[2])))
		else:
			arr.append(Vector4(0.0, 0.0, 0.0, 0.0))
	var gain := 1.6 if _ctx.night else 0.5
	for m in _mats:
		m.set_shader_parameter("fire_pos", arr)
		m.set_shader_parameter("fire_gain", gain)

# ============================================================================================ meshes

func _mesh_from(verts: PackedVector3Array, cols: PackedColorArray, idx: PackedInt32Array) -> ArrayMesh:
	var nrm := PackedVector3Array()
	nrm.resize(verts.size())
	nrm.fill(Vector3.UP)
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = verts
	arr[Mesh.ARRAY_NORMAL] = nrm
	arr[Mesh.ARRAY_COLOR] = cols
	arr[Mesh.ARRAY_INDEX] = idx
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	return m

func _enc(dir: Vector2, strength: float, edge: float) -> Color:
	return Color(dir.x * 0.5 + 0.5, dir.y * 0.5 + 0.5, edge, strength)

func _river_mesh(w: Dictionary, lvl: float, flow: Vector2) -> ArrayMesh:
	var o := river_outline(w.get("path", []) as Array, float(w.get("width", 20.0)), BANK)
	var c: PackedVector2Array = o["c"]
	var n := c.size()
	if n < 2:
		return null
	var nr: PackedVector2Array = o["norm"]
	var hw: PackedFloat32Array = o["hw"]
	var off: PackedFloat32Array = o["off"]
	var endk: PackedFloat32Array = o["endk"]
	# current: along the path, forward or backward as the `flow` vector says (forward without it)
	var sgn := 1.0
	if flow.length() > 0.001:
		var whole := c[n - 1] - c[0]
		sgn = 1.0 if flow.dot(whole) >= 0.0 else -1.0
	var verts := PackedVector3Array()
	var cols := PackedColorArray()
	var idx := PackedInt32Array()
	for i in n:
		var tg := Vector2(nr[i].y, -nr[i].x) * sgn
		for j in COLS:
			var o_j := 0.0
			var edge := 1.0
			match j:
				0:
					o_j = -off[i]
					edge = 0.0
				1:
					o_j = -hw[i]
				2:
					o_j = -hw[i] * 0.5
				3:
					o_j = 0.0
				4:
					o_j = hw[i] * 0.5
				5:
					o_j = hw[i]
				_:
					o_j = off[i]
					edge = 0.0
			var p := c[i] + nr[i] * o_j
			verts.append(Vector3(p.x, lvl, p.y))
			cols.append(_enc(tg, 1.0, edge * endk[i]))
	for i in n - 1:
		for j in COLS - 1:
			var a := i * COLS + j
			idx.append_array(PackedInt32Array([a, a + COLS, a + 1, a + 1, a + COLS, a + COLS + 1]))
	return _mesh_from(verts, cols, idx)

## Lake and marsh: the polygon grown by BANK, triangulated. No interior vertices, so no vertex waves; the normal maps and the depth fade do the work.
func _poly_mesh(w: Dictionary, lvl: float, flow: Vector2) -> ArrayMesh:
	var poly := PackedVector2Array()
	for p in w.get("poly", []) as Array:
		poly.append(_v2(p))
	if poly.size() < 3:
		return null
	var grown := Geometry2D.offset_polygon(poly, BANK, Geometry2D.JOIN_ROUND)
	var use := poly
	if grown.size() > 0 and grown[0].size() >= 3:
		use = grown[0]
	var tri := triangulate(use)
	var verts := PackedVector3Array()
	var cols := PackedColorArray()
	var idx := PackedInt32Array()
	var dir := flow.normalized() if flow.length() > 0.001 else Vector2.ZERO
	var strength := 1.0 if flow.length() > 0.001 else 0.0
	var col := _enc(dir, strength, 1.0)
	if tri.is_empty():
		# not simple (self-touching) or degenerate: fan from the centre, good enough for a convex-ish pond
		var ctr := Vector2.ZERO
		for p in use:
			ctr += p
		ctr /= float(use.size())
		verts.append(Vector3(ctr.x, lvl, ctr.y))
		cols.append(col)
		for p in use:
			verts.append(Vector3(p.x, lvl, p.y))
			cols.append(col)
		for i in use.size():
			idx.append_array(PackedInt32Array([0, 1 + i, 1 + (i + 1) % use.size()]))
	else:
		for p in use:
			verts.append(Vector3(p.x, lvl, p.y))
			cols.append(col)
		idx = tri
	return _mesh_from(verts, cols, idx)

## Sea: a grid whose cells grow with the distance from the walkable edge (fine near the shore, coarse at the horizon).
func _sea_mesh(w: Dictionary, lvl: float) -> ArrayMesh:
	var size := Vector2(_ctx.half.x * 2.0, _ctx.half.y * 2.0)
	var side := String(w.get("side", "s"))
	var hx := size.x * 0.5
	var hz := size.y * 0.5
	var reach := float(w.get("reach", 800.0))
	var along := maxf(hx, hz) + reach
	# rows go outwards from 6 m inside the edge (hidden under the ground); columns run along the edge
	var vs: Array[float] = [-6.0]
	var step := 2.0
	while vs[vs.size() - 1] < reach:
		vs.append(minf(vs[vs.size() - 1] + step, reach))
		step = minf(step * 1.12, 60.0)
	var us: Array[float] = [0.0]
	var inner := maxf(hx, hz) + 40.0
	var ustep := 3.0
	var pos := 0.0
	while pos < along:
		pos = minf(pos + ustep, along)
		us.append(pos)
		us.insert(0, -pos)
		if pos > inner:
			ustep = minf(ustep * 1.15, 90.0)
	var nu := us.size()
	var nv := vs.size()
	var verts := PackedVector3Array()
	var cols := PackedColorArray()
	var idx := PackedInt32Array()
	var toward := Vector2.ZERO
	var wx := 0.0
	var wz := 0.0
	match side:
		"n":
			wz = 1.0
		"e":
			wx = -1.0
		"w":
			wx = 1.0
		_:
			wz = -1.0
	toward = Vector2(wx, wz)
	var col := _enc(toward, 0.35, 1.0)
	for j in nv:
		for i in nu:
			var u := us[i]
			var v := vs[j]
			var x := u
			var z := hz + v
			match side:
				"n":
					z = -hz - v
				"e":
					x = hx + v
					z = u
				"w":
					x = -hx - v
					z = u
			verts.append(Vector3(x, lvl, z))
			cols.append(col)
	for j in nv - 1:
		for i in nu - 1:
			var a := j * nu + i
			idx.append_array(PackedInt32Array([a, a + nu, a + 1, a + 1, a + nu, a + nu + 1]))
	return _mesh_from(verts, cols, idx)

class_name FxRibbons
extends RefCounted
## Camera facing ribbons from a pool: lightning, beams, dragon bodies, wind streaks, water streams, ink strokes.
## The vertex shader (fx_ribbon.gdshader) joins the points with a Catmull-Rom curve, so the CPU only fills a few points.
##
##   ribbons.pool("bolt", 8)                                    # in setup(), once; ribbons.pool("ink", 6, "fx_ribbon_mix") for alpha blend
##   var id := ribbons.add("bolt", {"mode": 1, "dur": 0.3, "width": 0.25, "col_a": c1, "col_b": c2, "col_c": c3,
##        "points": PackedVector4Array([...]), "update": Callable})
##
## add() keys:
##   mode: int. 0 beam, 1 lightning, 2 dragon (scales), 3 flame, 4 wind, 5 water, 6 ink, 7 light, 8 energy, 9 poison, 10 spirit.
##   points: PackedVector4Array, xyz = position, w = width scale (0..1). Up to MAX_PTS points.
##   update: Callable(id: int, age: float, k: float) -> PackedVector4Array, called every tick. Optional.
##   dur: seconds (0 = until stop()).   width: metres (half width at w = 1).   intensity: float.
##   col_a, col_b, col_c: Color (core, mid, edge).   u: more uniforms.   seed: float.
## stop(id) hides it. set_points(id, pts) replaces the points.

const MAX_PTS := 24
const SEG := 96
const ROWS := 2

var _fx: Node3D
var _pools := {}
var _plist: Array = []
var _live: Array[int] = []
static var _grid: ArrayMesh

func setup(fx: Node3D) -> void:
	_fx = fx

static func grid() -> ArrayMesh:
	if _grid == null:
		var v := PackedVector3Array()
		var uv := PackedVector2Array()
		var idx := PackedInt32Array()
		for i in SEG + 1:
			for j in ROWS + 1:
				v.append(Vector3.ZERO)
				uv.append(Vector2(float(i) / SEG, float(j) / ROWS))
		for i in SEG:
			for j in ROWS:
				var a := i * (ROWS + 1) + j
				var b := a + ROWS + 1
				idx.append_array(PackedInt32Array([a, b, a + 1, a + 1, b, b + 1]))
		var arr := []
		arr.resize(Mesh.ARRAY_MAX)
		arr[Mesh.ARRAY_VERTEX] = v
		arr[Mesh.ARRAY_TEX_UV] = uv
		arr[Mesh.ARRAY_INDEX] = idx
		var m := ArrayMesh.new()
		m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
		m.custom_aabb = AABB(Vector3(-300, -60, -300), Vector3(600, 120, 600))
		_grid = m
	return _grid

## shader: "fx_ribbon" (additive: lights, fire, lightning) or "fx_ribbon_mix" (alpha blend: ink, smoke, dark).
func pool(pname: String, n: int, shader: String = "fx_ribbon") -> void:
	var P := {"nodes": [], "mats": [], "st": [], "i": 0, "idx": _plist.size()}
	var sh := load("res://shaders/%s.gdshader" % shader)
	var tex := Fx.noise_fbm()
	for k in n:
		var m := MeshInstance3D.new()
		m.mesh = grid()
		m.top_level = true
		m.custom_aabb = AABB(Vector3(-300, -60, -300), Vector3(600, 120, 600))
		var mat := ShaderMaterial.new()
		mat.shader = sh
		mat.set_shader_parameter("noise", tex)
		m.material_override = mat
		m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		m.visible = false
		_fx.add_child(m)
		m.global_transform = Transform3D.IDENTITY
		P.nodes.append(m)
		P.mats.append(mat)
		P.st.append({"live": false})
	_pools[pname] = P
	_plist.append(P)

func add(pname: String, p: Dictionary) -> int:
	var P: Dictionary = _pools.get(pname, {})
	if P.is_empty():
		return -1
	var slot: int = P.i
	P.i = (slot + 1) % P.nodes.size()
	var id: int = (int(P.idx) << 8) | slot
	var d: float = float(p.get("dur", 1.0))
	var was_live: bool = P.st[slot].get("live", false)
	var s := {"live": true, "age": 0.0, "dur": maxf(d, 0.001), "inf": d <= 0.0, "update": p.get("update", null)}
	P.st[slot] = s
	var mat: ShaderMaterial = P.mats[slot]
	mat.set_shader_parameter("mode", int(p.get("mode", 0)))
	mat.set_shader_parameter("width", float(p.get("width", 0.2)))
	mat.set_shader_parameter("intensity", float(p.get("intensity", 1.0)))
	mat.set_shader_parameter("seed", float(p.get("seed", randf() * 10.0)))
	mat.set_shader_parameter("col_a", p.get("col_a", Color(2.0, 2.0, 2.0)))
	mat.set_shader_parameter("col_b", p.get("col_b", Color(1.0, 1.0, 1.0)))
	mat.set_shader_parameter("col_c", p.get("col_c", Color(0.3, 0.3, 0.3)))
	var u: Dictionary = p.get("u", {})
	for key in u:
		mat.set_shader_parameter(key, u[key])
	mat.set_shader_parameter("t", 0.0)
	mat.set_shader_parameter("age", 0.0)
	var pts: PackedVector4Array = p.get("points", PackedVector4Array())
	_upload(mat, pts)
	(P.nodes[slot] as MeshInstance3D).visible = pts.size() >= 2 or s.update != null
	if not was_live:
		_live.append(id)
	return id

func set_points(id: int, pts: PackedVector4Array) -> void:
	if id < 0:
		return
	var P: Dictionary = _plist[id >> 8]
	var slot := id & 255
	if not P.st[slot].live:
		return
	_upload(P.mats[slot], pts)
	(P.nodes[slot] as MeshInstance3D).visible = pts.size() >= 2

func _upload(mat: ShaderMaterial, pts: PackedVector4Array) -> void:
	var n := mini(pts.size(), MAX_PTS)
	var arr := PackedVector4Array()
	arr.resize(MAX_PTS)
	for i in n:
		arr[i] = pts[i]
	mat.set_shader_parameter("pts", arr)
	mat.set_shader_parameter("count", n)

func stop(id: int) -> void:
	if id < 0:
		return
	var P: Dictionary = _plist[id >> 8]
	var slot := id & 255
	if P.st[slot].live:
		P.st[slot].live = false
		(P.nodes[slot] as MeshInstance3D).visible = false

func tick(dt: float) -> void:
	var i := 0
	while i < _live.size():
		var id: int = _live[i]
		var P: Dictionary = _plist[id >> 8]
		var slot := id & 255
		var s: Dictionary = P.st[slot]
		if not s.live:
			_live.remove_at(i)
			continue
		s.age += dt
		if not s.inf and s.age >= s.dur:
			s.live = false
			(P.nodes[slot] as MeshInstance3D).visible = false
			_live.remove_at(i)
			continue
		var k := 0.0 if s.inf else clampf(s.age / s.dur, 0.0, 1.0)
		var mat: ShaderMaterial = P.mats[slot]
		mat.set_shader_parameter("t", k)
		mat.set_shader_parameter("age", s.age)
		if s.update != null:
			var cb: Callable = s.update
			var pts: PackedVector4Array = cb.call(id, s.age, k)
			_upload(mat, pts)
			(P.nodes[slot] as MeshInstance3D).visible = pts.size() >= 2
		i += 1

func clear() -> void:
	for P in _plist:
		for k in P.nodes.size():
			P.st[k].live = false
			(P.nodes[k] as MeshInstance3D).visible = false
	_live.clear()

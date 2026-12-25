class_name WorldProps
extends Node3D
## Rocks, logs, dead trees, palisade, chevaux-de-frise, tents, carts, arrows and spears.
## Solid props stay outside 40 m of the centre (no collision); small things may lie closer.

const ASSET := "res://assets/world/"

var _rng := RandomNumberGenerator.new()
var _cpu: Image
var _mats := {}
var _scenes := {}

# ---------------- helpers ----------------

class MB:
	var v := PackedVector3Array()
	var n := PackedVector3Array()
	var uv := PackedVector2Array()
	var c := PackedColorArray()
	var i := PackedInt32Array()

	func add(arrs: Array, xf: Transform3D, uv_scale := Vector2.ONE, uv_off := Vector2.ZERO, col := Color.WHITE) -> void:
		var av: PackedVector3Array = arrs[Mesh.ARRAY_VERTEX]
		var an: PackedVector3Array = arrs[Mesh.ARRAY_NORMAL]
		var au: PackedVector2Array = arrs[Mesh.ARRAY_TEX_UV]
		var ai: PackedInt32Array = arrs[Mesh.ARRAY_INDEX]
		var k := v.size()
		var nb := xf.basis.inverse().transposed()
		for q in av.size():
			v.append(xf * av[q])
			n.append((nb * an[q]).normalized())
			uv.append(au[q] * uv_scale + uv_off if au.size() > q else uv_off)
			c.append(col)
		for q in ai:
			i.append(k + q)

	func tri(a: Vector3, b: Vector3, d: Vector3, ua: Vector2, ub: Vector2, ud: Vector2, col := Color.WHITE) -> void:
		var nn := (b - a).cross(d - a).normalized()
		var k := v.size()
		v.append_array([a, b, d])
		n.append_array([nn, nn, nn])
		uv.append_array([ua, ub, ud])
		c.append_array([col, col, col])
		i.append_array([k, k + 1, k + 2])

	func build() -> ArrayMesh:
		var arr := []
		arr.resize(Mesh.ARRAY_MAX)
		arr[Mesh.ARRAY_VERTEX] = v
		arr[Mesh.ARRAY_NORMAL] = n
		arr[Mesh.ARRAY_TEX_UV] = uv
		arr[Mesh.ARRAY_COLOR] = c
		arr[Mesh.ARRAY_INDEX] = i
		var m := ArrayMesh.new()
		m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
		return m

func _tex(n: String) -> Texture2D:
	return load(ASSET + "tex/props/" + n) as Texture2D

func _orm(key: String, scale := Vector3(1, 1, 1), tint := Color.WHITE, rough := 1.0, triplanar := false) -> ORMMaterial3D:
	var id := "%s%s%s" % [key, scale, tint]
	if _mats.has(id):
		return _mats[id]
	var m := ORMMaterial3D.new()
	m.albedo_texture = _tex(key + "_d.jpg")
	m.albedo_color = tint
	m.normal_enabled = true
	m.normal_texture = _tex(key + "_n.jpg")
	m.orm_texture = _tex(key + "_m.jpg")
	m.roughness = rough
	m.uv1_scale = scale
	m.cull_mode = BaseMaterial3D.CULL_DISABLED if key == "linen" else BaseMaterial3D.CULL_BACK
	if key == "linen":
		m.backlight_enabled = true
		m.backlight = Color(0.22, 0.16, 0.1)
	if triplanar:
		m.uv1_triplanar = true
	_mats[id] = m
	return m

func _plain(col: Color, rough := 0.8, metal := 0.0) -> StandardMaterial3D:
	var id := "p%s%s%s" % [col, rough, metal]
	if _mats.has(id):
		return _mats[id]
	var m := StandardMaterial3D.new()
	m.albedo_color = col
	m.roughness = rough
	m.metallic = metal
	_mats[id] = m
	return m

func _scene(name: String) -> PackedScene:
	if not _scenes.has(name):
		_scenes[name] = load(ASSET + "models/%s.glb" % name)
	return _scenes[name]

func _y(x: float, z: float) -> float:
	return WorldTerrain.height(x, z) if WorldTerrain.sq_dist(x, z) > WorldTerrain.FLAT else 0.0

func _cpu_at(x: float, z: float) -> Color:
	var px := clampi(int((x + 96.0) / 192.0 * _cpu.get_width()), 0, _cpu.get_width() - 1)
	var pz := clampi(int((z + 96.0) / 192.0 * _cpu.get_height()), 0, _cpu.get_height() - 1)
	return _cpu.get_pixel(px, pz)

func _dry(x: float, z: float) -> bool:
	return _cpu_at(x, z).a < 0.35 and _cpu_at(x, z).b < 0.5

## Instantiates a GLB scene as a child (keeps materials, shares meshes).
func _put(name: String, p: Vector3, yaw: float, s: float, tilt := Vector3.ZERO, sink := 0.0, shadow := true) -> Node3D:
	var n: Node3D = _scene(name).instantiate()
	_tint(n, name)
	n.position = p + Vector3(0, -sink * s, 0)
	n.rotation = Vector3(tilt.x, yaw, tilt.z)
	n.scale = Vector3.ONE * s
	add_child(n)
	if not shadow:
		for c in n.get_children():
			if c is GeometryInstance3D:
				c.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return n

const TINTS := {"dead_quiver_trunk": 0.42, "dead_tree_trunk_02": 0.7, "tree_stump_01": 0.75, "dry_branches_medium_01": 0.8, "namaqualand_boulder_02": 0.8, "namaqualand_boulder_05": 0.7, "barrel_03": 0.75}

func _tint(n: Node, name: String) -> void:
	if not TINTS.has(name):
		return
	for c in n.get_children():
		if c is MeshInstance3D:
			var key := "tint_" + name
			if not _mats.has(key):
				var m: StandardMaterial3D = (c.mesh.surface_get_material(0) as StandardMaterial3D).duplicate()
				var t: float = TINTS[name]
				m.albedo_color = Color(t, t * 0.97, t * 0.94)
				_mats[key] = m
			c.material_override = _mats[key]

func _inst(mesh: Mesh, mat: Material, p: Vector3, yaw := 0.0, s := 1.0, tilt := Vector3.ZERO) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	mi.material_override = mat
	mi.position = p
	mi.rotation = Vector3(tilt.x, yaw, tilt.z)
	mi.scale = Vector3.ONE * s
	add_child(mi)
	return mi

func _rand_pos(rmin: float, rmax: float, margin := 0.0) -> Vector2:
	for k in 40:
		var a := _rng.randf() * TAU
		var r := _rng.randf_range(rmin, rmax)
		var x := cos(a) * r
		var z := sin(a) * r
		if absf(x) > 92.0 or absf(z) > 92.0:
			continue
		var c := _cpu_at(x, z)
		if c.a > 0.4 or c.b > 0.55 + margin:
			continue
		return Vector2(x, z)
	return Vector2(rmax, 0)

# ---------------- main ----------------

func build(layout: Dictionary) -> void:
	_rng.seed = 2024
	_cpu = (load(ASSET + "tex/ground_cpu.png") as Texture2D).get_image()
	_rocks()
	_debris()
	_dead_trees()
	_palisade_and_gate()
	_chevaux()
	_camp()
	_carts(layout)
	_fire_pits(layout)
	_small_things()

# ---------------- rocks and natural debris ----------------

func _rocks() -> void:
	# big mossy rocks, only far out
	for k in 14:
		var p := _rand_pos(46.0, 92.0)
		var n := "rock_moss_set_01"
		var sc: PackedScene = _scene(n)
		var root: Node3D = sc.instantiate()
		var kids := root.get_children()
		var pick: Node3D = kids[_rng.randi() % kids.size()]
		root.remove_child(pick)
		pick.owner = null
		root.queue_free()
		pick.position = Vector3(p.x, _y(p.x, p.y) - 0.45, p.y)
		pick.rotation = Vector3(_rng.randf_range(-0.12, 0.12), _rng.randf() * TAU, _rng.randf_range(-0.12, 0.12))
		pick.scale = Vector3.ONE * _rng.randf_range(0.7, 1.5)
		add_child(pick)
	# boulders, small near the middle
	for k in 70:
		var p := _rand_pos(12.0, 92.0)
		var r := Vector2(p.x, p.y).length()
		var s := _rng.randf_range(0.25, 0.5) if r < 40.0 else _rng.randf_range(0.6, 1.5)
		var n := "namaqualand_boulder_02" if _rng.randf() < 0.55 else "namaqualand_boulder_05"
		_put(n, Vector3(p.x, _y(p.x, p.y), p.y), _rng.randf() * TAU, s, Vector3(_rng.randf_range(-0.15, 0.15), 0, _rng.randf_range(-0.15, 0.15)), 0.12)

func _debris() -> void:
	for k in 22:
		var p := _rand_pos(10.0, 85.0)
		var r := Vector2(p.x, p.y).length()
		var y := _y(p.x, p.y)
		if k < 10 and r > 42.0:
			_put("dead_tree_trunk_02", Vector3(p.x, y, p.y), _rng.randf() * TAU, _rng.randf_range(0.6, 1.2), Vector3(0, 0, _rng.randf_range(-0.08, 0.08)), 0.2)
		elif k < 14 and r > 40.0:
			_put("tree_stump_01", Vector3(p.x, y, p.y), _rng.randf() * TAU, _rng.randf_range(0.7, 1.3), Vector3.ZERO, 0.15)
		else:
			_put("dry_branches_medium_01", Vector3(p.x, y + 0.05, p.y), _rng.randf() * TAU, _rng.randf_range(0.9, 1.8), Vector3(0, 0, _rng.randf_range(-0.1, 0.1)), 0.05)
	for k in 14:
		var p := _rand_pos(46.0, 90.0)
		_put("dead_quiver_trunk", Vector3(p.x, _y(p.x, p.y), p.y), _rng.randf() * TAU, _rng.randf_range(1.0, 2.1), Vector3.ZERO, 0.05)

# ---------------- procedural dead trees ----------------

func _branch(mb: MB, base: Vector3, dir: Vector3, length: float, r0: float, depth: int) -> void:
	var segs := 4
	var p := base
	var d := dir
	var r := r0
	for s in segs:
		var step := length / segs
		var np := p + d * step
		var r1 := r * 0.78 if s < segs - 1 else r0 * 0.12
		var cyl := CylinderMesh.new()
		cyl.top_radius = r1
		cyl.bottom_radius = r
		cyl.height = step * 1.04
		cyl.radial_segments = 6 if depth > 0 else 8
		cyl.rings = 1
		var up := d
		var axis := Vector3.UP.cross(up)
		var ang := Vector3.UP.angle_to(up)
		var b := Basis(axis.normalized(), ang) if axis.length() > 0.001 else Basis.IDENTITY
		mb.add(cyl.get_mesh_arrays(), Transform3D(b, (p + np) * 0.5), Vector2(1.0, step * 1.2), Vector2(_rng.randf(), _rng.randf()))
		if depth < 2 and s >= 1 and _rng.randf() < 0.75:
			var side := Vector3(_rng.randf_range(-1, 1), _rng.randf_range(0.2, 0.9), _rng.randf_range(-1, 1)).normalized()
			_branch(mb, np, (d * 0.5 + side).normalized(), length * _rng.randf_range(0.5, 0.7), r1 * 0.7, depth + 1)
		p = np
		r = r1
		d = (d + Vector3(_rng.randf_range(-0.25, 0.25), _rng.randf_range(-0.05, 0.1), _rng.randf_range(-0.25, 0.25))).normalized()

func _dead_trees() -> void:
	var mat := _orm("bark", Vector3(1, 1, 1), Color(0.8, 0.74, 0.7))
	for k in 16:
		var p := _rand_pos(46.0, 94.0)
		var mb := MB.new()
		var h := _rng.randf_range(3.5, 6.5)
		var lean := Vector3(_rng.randf_range(-0.12, 0.12), 1.0, _rng.randf_range(-0.12, 0.12)).normalized()
		_branch(mb, Vector3.ZERO, lean, h, _rng.randf_range(0.18, 0.3), 0)
		# root flare
		var fl := CylinderMesh.new()
		fl.top_radius = 0.2
		fl.bottom_radius = 0.42
		fl.height = 0.6
		fl.radial_segments = 8
		fl.rings = 1
		mb.add(fl.get_mesh_arrays(), Transform3D(Basis.IDENTITY, Vector3(0, 0.22, 0)), Vector2(1, 0.6))
		_inst(mb.build(), mat, Vector3(p.x, _y(p.x, p.y) - 0.1, p.y), _rng.randf() * TAU)

# ---------------- palisade ----------------

func _log_arrays(h: float, r: float, point: bool) -> Array:
	var segs := 9
	var rings := 5
	var v := PackedVector3Array()
	var n := PackedVector3Array()
	var uv := PackedVector2Array()
	var idx := PackedInt32Array()
	var wob := _rng.randf() * 10.0
	for ri in rings + 1:
		var t := float(ri) / rings
		var y := t * h
		var rr := r * (1.0 + 0.08 * sin(t * 6.0 + wob))
		if point and y > h - 0.5:
			rr *= maxf(0.0, (h - y) / 0.5) * 0.9 + 0.08
		for si in segs + 1:
			var a := float(si) / segs * TAU
			var jit := 1.0 + 0.1 * sin(a * 3.0 + wob + t * 4.0)
			v.append(Vector3(cos(a) * rr * jit, y, sin(a) * rr * jit))
			n.append(Vector3(cos(a), 0.25 if (point and y > h - 0.5) else 0.0, sin(a)).normalized())
			uv.append(Vector2(float(si) / segs * 0.9, y * 0.9))
	for ri in rings:
		for si in segs:
			var a := ri * (segs + 1) + si
			idx.append_array([a, a + 1, a + segs + 1, a + 1, a + segs + 2, a + segs + 1])
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = v
	arr[Mesh.ARRAY_NORMAL] = n
	arr[Mesh.ARRAY_TEX_UV] = uv
	arr[Mesh.ARRAY_INDEX] = idx
	return arr

func _palisade(a: Vector2, b: Vector2, gap: Vector2, damage: float) -> void:
	var mb := MB.new()
	var len := a.distance_to(b)
	var dir := (b - a) / len
	var yaw := atan2(dir.x, dir.y)
	var cnt := int(len / 0.36)
	for k in cnt:
		var t := (k + 0.5) / cnt * len
		if gap.y > gap.x and t > gap.x and t < gap.y:
			continue
		if _rng.randf() < damage * 0.35:
			continue
		var p := a + dir * t + Vector2(-dir.y, dir.x) * _rng.randf_range(-0.05, 0.05)
		var h := _rng.randf_range(3.0, 3.9)
		if _rng.randf() < damage:
			h *= _rng.randf_range(0.25, 0.7)
		var lg := _log_arrays(h, _rng.randf_range(0.15, 0.2), true)
		var lean := Vector3(_rng.randf_range(-0.07, 0.07), 0, _rng.randf_range(-0.07, 0.07))
		var base_y := _y(p.x, p.y) - 0.35
		mb.add(lg, Transform3D(Basis.from_euler(lean), Vector3(p.x, base_y, p.y)), Vector2(1, 1), Vector2(_rng.randf(), _rng.randf()))
	# two rails on the inside
	for hy in [0.9, 2.1]:
		var bx := BoxMesh.new()
		bx.size = Vector3(0.16, 0.16, len)
		var mid := (a + b) * 0.5
		var seg_gap := gap.y > gap.x
		mb.add(bx.get_mesh_arrays(), Transform3D(Basis(Vector3.UP, yaw), Vector3(mid.x - dir.y * 0.22, _y(mid.x, mid.y) + hy, mid.y + dir.x * 0.22)), Vector2(len * 0.5, 0.2))
	_inst(mb.build(), _orm("bark", Vector3(1, 1, 1), Color(0.72, 0.66, 0.6)), Vector3.ZERO)

func _palisade_and_gate() -> void:
	_palisade(Vector2(-48, 63), Vector2(-4, 65), Vector2.ZERO, 0.12)
	_palisade(Vector2(6, 65), Vector2(52, 62), Vector2(18, 21), 0.2)
	_palisade(Vector2(-66, 50), Vector2(-66, -12), Vector2.ZERO, 0.45)
	_palisade(Vector2(70, 40), Vector2(72, -30), Vector2.ZERO, 0.55)
	# gate posts with cross beam
	var mb := MB.new()
	for sx in [-4.0, 6.0]:
		var lg := _log_arrays(5.2, 0.28, false)
		mb.add(lg, Transform3D(Basis.IDENTITY, Vector3(sx, -0.4, 65.2)), Vector2(1, 1))
	var bm := BoxMesh.new()
	bm.size = Vector3(11.2, 0.35, 0.35)
	mb.add(bm.get_mesh_arrays(), Transform3D(Basis.from_euler(Vector3(0, 0, 0.03)), Vector3(1, 4.2, 65.2)), Vector2(4, 0.3))
	bm.size = Vector3(11.8, 0.25, 0.25)
	mb.add(bm.get_mesh_arrays(), Transform3D(Basis.IDENTITY, Vector3(1, 5.15, 65.2)), Vector2(4, 0.3))
	_inst(mb.build(), _orm("bark", Vector3(1, 1, 1), Color(0.65, 0.6, 0.55)), Vector3.ZERO)

# ---------------- chevaux-de-frise ----------------

func _cheval_mesh() -> ArrayMesh:
	var mb := MB.new()
	var beam := _log_arrays(2.6, 0.085, false)
	mb.add(beam, Transform3D(Basis.from_euler(Vector3(0, 0, PI / 2)), Vector3(1.3, 0.62, 0)), Vector2(1, 1))
	for k in 6:
		var x := -0.8 + k * 0.32
		var ang := k * PI / 3.0
		var sp := _log_arrays(1.5, 0.035, true)
		var b := Basis.from_euler(Vector3(ang, 0, 0))
		mb.add(sp, Transform3D(b, Vector3(x + 1.3 - 0.0, 0.62, 0) + b * Vector3(0, -0.75, 0)), Vector2(1, 1))
	return mb.build()

func _chevaux() -> void:
	var m := _cheval_mesh()
	var mat := _orm("bark", Vector3(1, 1, 1), Color(0.78, 0.7, 0.62))
	var rows := [[Vector2(-30, 50), Vector2(-6, 52)], [Vector2(14, 52), Vector2(40, 49)], [Vector2(-58, 34), Vector2(-56, 12)], [Vector2(56, 22), Vector2(58, -4)]]
	for row in rows:
		var a: Vector2 = row[0]
		var b: Vector2 = row[1]
		var L := a.distance_to(b)
		var cnt := int(L / 2.9)
		var dir := (b - a) / L
		for k in cnt:
			if _rng.randf() < 0.18:
				continue
			var p := a + dir * (k + 0.5) * 2.9 + Vector2(_rng.randf_range(-0.2, 0.2), _rng.randf_range(-0.2, 0.2))
			var mi := _inst(m, mat, Vector3(p.x, _y(p.x, p.y) - 0.02, p.y), atan2(dir.x, dir.y) + PI / 2.0 + _rng.randf_range(-0.2, 0.2), _rng.randf_range(0.9, 1.15), Vector3(0, 0, _rng.randf_range(-0.05, 0.05)))

# ---------------- camp: tents, barrels, crates ----------------

func _tent_mesh(w: float, l: float, wall_h: float, ridge_h: float) -> ArrayMesh:
	# Ridge tent: cross-section (profile) swept along z, roof panels sag between the poles.
	var prof := [Vector2(-w / 2, 0.0), Vector2(-w / 2, wall_h), Vector2(0, ridge_h), Vector2(w / 2, wall_h), Vector2(w / 2, 0.0)]
	var nz := 8
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	st.set_smooth_group(0)
	var cum := [0.0]
	for q in 4:
		cum.append(cum[q] + (prof[q + 1] - prof[q]).length())
	# one grid vertex per (profile point, z step); panels share them so shading is smooth
	var grid := []
	for pi in 5:
		var col := []
		for zi in nz + 1:
			var z := -l / 2 + l * zi / nz
			var s := sin(PI * float(zi) / nz)
			var pp: Vector2 = prof[pi]
			var y := pp.y
			var x := pp.x
			if pi == 1 or pi == 3:
				y -= 0.04 * s
			if pi == 2:
				y -= 0.03 * s
			if pi == 0 or pi == 4:
				x += 0.05 * s * signf(pp.x)
			col.append([Vector3(x, y, z), Vector2(cum[min(pi, 4)] / 1.6, (z + l / 2) / 1.6)])
		grid.append(col)
	for q in 4:
		for zi in nz:
			var a: Array = grid[q][zi]
			var b: Array = grid[q + 1][zi]
			var c: Array = grid[q][zi + 1]
			var d: Array = grid[q + 1][zi + 1]
			for tri in [[a, c, b], [b, c, d]]:
				for vtx in tri:
					st.set_uv(vtx[1])
					st.add_vertex(vtx[0])
	# gable ends
	for end in [-1, 1]:
		var z: float = end * l / 2
		var ctr := Vector3(0, wall_h * 0.5, z)
		for q in 4:
			var pa := Vector3(prof[q].x, prof[q].y, z)
			var pb := Vector3(prof[q + 1].x, prof[q + 1].y, z)
			var tri := [ctr, pa, pb] if end > 0 else [ctr, pb, pa]
			for vtx in tri:
				st.set_uv(Vector2(vtx.x / 1.6, vtx.y / 1.6))
				st.add_vertex(vtx)
	st.generate_normals()
	var m := st.commit()
	# ridge pole and end posts as a second mesh surface would need another material; keep them in the same mesh via MB
	return m

func _camp() -> void:
	var canvas := _orm("linen", Vector3(2.2, 2.2, 1), Color(0.55, 0.45, 0.34))
	var canvas_b := _orm("linen", Vector3(2.2, 2.2, 1), Color(0.25, 0.3, 0.42))
	var canvas_r := _orm("linen", Vector3(2.2, 2.2, 1), Color(0.5, 0.2, 0.15))
	var small := _tent_mesh(3.4, 4.6, 1.1, 2.3)
	var big := _tent_mesh(5.2, 7.5, 1.6, 3.7)
	var dark := _plain(Color(0.02, 0.018, 0.016), 1.0)
	# main camp behind the palisade
	var rows := [[Vector2(-40, 86), 6, 7.0, 0.0], [Vector2(-34, 100), 5, 8.0, 0.0]]
	for row in rows:
		var o: Vector2 = row[0]
		for k in int(row[1]):
			var p: Vector2 = o + Vector2(k * float(row[2]) + _rng.randf_range(-1.0, 1.0), _rng.randf_range(-1.5, 1.5))
			var mat: Material = canvas if _rng.randf() < 0.7 else canvas_b
			_tent(small, mat, dark, p, _rng.randf_range(-0.12, 0.12), 3.4, 4.6)
	_tent(big, canvas_r, dark, Vector2(8, 96), 0.0, 5.2, 7.5)
	_tent(small, canvas, dark, Vector2(-62, 66), 0.5, 3.4, 4.6)
	# outlying tents
	_tent(small, canvas, dark, Vector2(-70, -34), 1.1, 3.4, 4.6)
	_tent(small, canvas_b, dark, Vector2(-74, -20), 0.7, 3.4, 4.6)
	_tent(small, canvas, dark, Vector2(64, -60), -0.4, 3.4, 4.6)
	_tent(small, canvas, dark, Vector2(78, 14), 1.9, 3.4, 4.6)
	# barrels and crates beside tents
	for k in 26:
		var p := _rand_pos(46.0, 92.0)
		var y := _y(p.x, p.y)
		if _rng.randf() < 0.65:
			_put("barrel_03", Vector3(p.x, y, p.y), _rng.randf() * TAU, _rng.randf_range(1.0, 1.4), Vector3.ZERO, 0.02)
		else:
			var bx := BoxMesh.new()
			var s := _rng.randf_range(0.5, 0.85)
			bx.size = Vector3(s, s * 0.8, s)
			_inst(bx, _orm("planks", Vector3(0.6, 0.6, 1), Color(0.8, 0.72, 0.62)), Vector3(p.x, y + s * 0.4 - 0.03, p.y), _rng.randf() * TAU)

func _tent(m: Mesh, mat: Material, dark: Material, p: Vector2, yaw: float, w: float, l: float) -> void:
	var y := _y(p.x, p.y) - 0.04
	_inst(m, mat, Vector3(p.x, y, p.y), yaw)
	# door slit on the front gable
	var q := QuadMesh.new()
	q.size = Vector2(0.9, 1.55)
	var f := Vector3(sin(yaw), 0, cos(yaw))
	var door := _inst(q, dark, Vector3(p.x, y + 0.8, p.y) + f * (l * 0.5 + 0.015), yaw)
	door.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	# guy ropes
	for sx in [-1.0, 1.0]:
		for sz in [-1.0, 1.0]:
			var cyl := CylinderMesh.new()
			cyl.top_radius = 0.008
			cyl.bottom_radius = 0.008
			cyl.height = 1.5
			cyl.radial_segments = 3
			cyl.rings = 1
			var a := Vector3(sx * w * 0.5, 1.0, sz * l * 0.5)
			var b := Vector3(sx * (w * 0.5 + 0.9), 0.0, sz * (l * 0.5 + 0.9))
			var mid := (a + b) * 0.5
			var dir := (b - a).normalized()
			var ax := Vector3.UP.cross(dir).normalized()
			var rope := _inst(cyl, _plain(Color(0.28, 0.22, 0.16), 1.0), Vector3(p.x, y, p.y) + Basis(Vector3.UP, yaw) * mid, 0.0, 1.0)
			rope.basis = Basis(Vector3.UP, yaw) * Basis(ax, Vector3.UP.angle_to(dir)) * Basis.from_scale(Vector3(1, (b - a).length() / 1.5, 1))
			rope.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF

# ---------------- carts ----------------

func _wheel(mb: MB, center: Vector3, r: float, broken: bool) -> void:
	var rim := CylinderMesh.new()
	rim.top_radius = r
	rim.bottom_radius = r
	rim.height = 0.09
	rim.radial_segments = 20
	rim.rings = 1
	var rot := Basis.from_euler(Vector3(0, 0, PI / 2))
	# rim as thin disc ring: outer cylinder + dark inner not needed, spokes show through via missing inner disc
	var ring := _torus(r, 0.045, 20, 6)
	mb.add(ring, Transform3D(rot, center))
	var hub := CylinderMesh.new()
	hub.top_radius = 0.09
	hub.bottom_radius = 0.09
	hub.height = 0.16
	hub.radial_segments = 8
	hub.rings = 1
	mb.add(hub.get_mesh_arrays(), Transform3D(rot, center))
	for k in 10:
		if broken and k % 3 == 0:
			continue
		var sp := BoxMesh.new()
		sp.size = Vector3(0.06, r * 0.95, 0.045)
		var ang := k * TAU / 10.0
		var b := rot * Basis(Vector3(0, 0, 1), ang)
		mb.add(sp.get_mesh_arrays(), Transform3D(b, center + b * Vector3(0, r * 0.5, 0)))

func _torus(R: float, r: float, segs: int, rsegs: int) -> Array:
	var v := PackedVector3Array()
	var n := PackedVector3Array()
	var uv := PackedVector2Array()
	var idx := PackedInt32Array()
	for i in segs + 1:
		var a := float(i) / segs * TAU
		for j in rsegs + 1:
			var b := float(j) / rsegs * TAU
			var c := Vector3(cos(a) * R, 0, sin(a) * R)
			var nn := Vector3(cos(a) * cos(b), sin(b), sin(a) * cos(b))
			v.append(c + nn * r)
			n.append(nn)
			uv.append(Vector2(float(i) / segs * 3.0, float(j) / rsegs))
	for i in segs:
		for j in rsegs:
			var a := i * (rsegs + 1) + j
			idx.append_array([a, a + 1, a + rsegs + 1, a + 1, a + rsegs + 2, a + rsegs + 1])
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = v
	arr[Mesh.ARRAY_NORMAL] = n
	arr[Mesh.ARRAY_TEX_UV] = uv
	arr[Mesh.ARRAY_INDEX] = idx
	return arr

func _cart_mesh(broken: bool) -> ArrayMesh:
	var mb := MB.new()
	var bx := BoxMesh.new()
	# bed planks
	for k in 7:
		bx.size = Vector3(0.22, 0.06, 2.2)
		mb.add(bx.get_mesh_arrays(), Transform3D(Basis.IDENTITY, Vector3(-0.66 + k * 0.22, 0.78, 0)), Vector2(0.4, 1.0), Vector2(_rng.randf(), 0))
	for sx in [-0.76, 0.76]:
		bx.size = Vector3(0.07, 0.5, 2.3)
		mb.add(bx.get_mesh_arrays(), Transform3D(Basis.IDENTITY, Vector3(sx, 1.04, 0)), Vector2(1.0, 0.3))
	for sz in [-1.08, 1.08]:
		bx.size = Vector3(1.6, 0.4, 0.07)
		mb.add(bx.get_mesh_arrays(), Transform3D(Basis.IDENTITY, Vector3(0, 1.0, sz)), Vector2(0.8, 0.3))
	bx.size = Vector3(1.9, 0.09, 0.09)
	mb.add(bx.get_mesh_arrays(), Transform3D(Basis.IDENTITY, Vector3(0, 0.55, 0.2)), Vector2(1, 1))
	_wheel(mb, Vector3(-0.92, 0.55, 0.2), 0.55, false)
	if not broken:
		_wheel(mb, Vector3(0.92, 0.55, 0.2), 0.55, false)
	for sx in [-0.3, 0.3]:
		bx.size = Vector3(0.09, 0.09, 2.6)
		mb.add(bx.get_mesh_arrays(), Transform3D(Basis.from_euler(Vector3(-0.12, 0, 0)), Vector3(sx, 0.68, -2.1)), Vector2(1, 1))
	return mb.build()

func _carts(layout: Dictionary) -> void:
	var wood := _orm("planks", Vector3(1, 1, 1), Color(0.75, 0.68, 0.6))
	var good := _cart_mesh(false)
	var bad := _cart_mesh(true)
	var spots := [[Vector2(46, 4), 0.3, false], [Vector2(-52, -26), 2.5, true], [Vector2(-20, 58), 1.6, false], [Vector2(60, -40), 0.9, true], [Vector2(-60, 44), 3.4, true]]
	for s in spots:
		var p: Vector2 = s[0]
		var y := _y(p.x, p.y)
		var tilt := Vector3(0, 0, 0.14) if s[2] else Vector3(0.03, 0, 0.0)
		_inst(bad if s[2] else good, wood, Vector3(p.x, y, p.y), s[1], 1.0, tilt)

# ---------------- fires ----------------

func _fire_pits(layout: Dictionary) -> void:
	for f in layout.get("fires", []):
		var c := Vector3(f[0], 0, f[1])
		for k in 9:
			var a := k * TAU / 9.0 + _rng.randf() * 0.3
			var r := 0.62 + _rng.randf() * 0.1
			_put("namaqualand_boulder_05", c + Vector3(cos(a) * r, 0, sin(a) * r), _rng.randf() * TAU, _rng.randf_range(0.2, 0.3), Vector3.ZERO, 0.2)

# ---------------- small things (inside the arena too) ----------------

func _arrow_mesh() -> ArrayMesh:
	var mb := MB.new()
	var sh := CylinderMesh.new()
	sh.top_radius = 0.0065
	sh.bottom_radius = 0.0065
	sh.height = 0.9
	sh.radial_segments = 5
	sh.rings = 1
	mb.add(sh.get_mesh_arrays(), Transform3D(Basis.IDENTITY, Vector3(0, 0.45, 0)), Vector2.ONE, Vector2.ZERO, Color(0.45, 0.33, 0.2))
	var hd := CylinderMesh.new()
	hd.top_radius = 0.0
	hd.bottom_radius = 0.016
	hd.height = 0.07
	hd.radial_segments = 5
	hd.rings = 1
	mb.add(hd.get_mesh_arrays(), Transform3D(Basis.IDENTITY, Vector3(0, -0.03, 0)), Vector2.ONE, Vector2.ZERO, Color(0.32, 0.31, 0.3))
	for k in 3:
		var q := QuadMesh.new()
		q.size = Vector2(0.03, 0.14)
		mb.add(q.get_mesh_arrays(), Transform3D(Basis(Vector3.UP, k * PI / 3.0), Vector3(0, 0.84, 0)), Vector2.ONE, Vector2.ZERO, Color(0.72, 0.68, 0.6))
	return mb.build()

func _spear_mesh() -> ArrayMesh:
	var mb := MB.new()
	var sh := CylinderMesh.new()
	sh.top_radius = 0.016
	sh.bottom_radius = 0.02
	sh.height = 1.7
	sh.radial_segments = 6
	sh.rings = 1
	mb.add(sh.get_mesh_arrays(), Transform3D(Basis.IDENTITY, Vector3(0, 0.85, 0)), Vector2.ONE, Vector2.ZERO, Color(0.36, 0.26, 0.17))
	var hd := CylinderMesh.new()
	hd.top_radius = 0.0
	hd.bottom_radius = 0.035
	hd.height = 0.24
	hd.radial_segments = 4
	hd.rings = 1
	mb.add(hd.get_mesh_arrays(), Transform3D(Basis.IDENTITY.scaled(Vector3(1, 1, 0.35)), Vector3(0, 1.78, 0)), Vector2.ONE, Vector2.ZERO, Color(0.42, 0.42, 0.42))
	var tuft := CylinderMesh.new()
	tuft.top_radius = 0.012
	tuft.bottom_radius = 0.05
	tuft.height = 0.14
	tuft.radial_segments = 6
	tuft.rings = 1
	mb.add(tuft.get_mesh_arrays(), Transform3D(Basis.IDENTITY, Vector3(0, 1.62, 0)), Vector2.ONE, Vector2.ZERO, Color(0.55, 0.08, 0.06))
	return mb.build()

func _small_things() -> void:
	var vmat := StandardMaterial3D.new()
	vmat.vertex_color_use_as_albedo = true
	vmat.roughness = 0.8
	vmat.cull_mode = BaseMaterial3D.CULL_DISABLED
	# arrows in clusters
	var am := _arrow_mesh()
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = am
	var xs: Array[Transform3D] = []
	for cl in 34:
		var cp := _rand_pos(4.0, 58.0)
		var n := _rng.randi_range(3, 9)
		var base_yaw := _rng.randf() * TAU
		for k in n:
			var p := cp + Vector2(_rng.randf_range(-2.0, 2.0), _rng.randf_range(-2.0, 2.0))
			var y := _y(p.x, p.y)
			var tilt := _rng.randf_range(0.15, 0.7)
			var b := Basis(Vector3.UP, base_yaw + _rng.randf_range(-0.4, 0.4)) * Basis(Vector3.RIGHT, tilt)
			xs.append(Transform3D(b, Vector3(p.x, y - 0.22, p.y)))
	mm.instance_count = xs.size()
	for k in xs.size():
		mm.set_instance_transform(k, xs[k])
	var mi := MultiMeshInstance3D.new()
	mi.multimesh = mm
	mi.material_override = vmat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)
	# spears: lying and leaning
	var sm := _spear_mesh()
	for k in 34:
		var p := _rand_pos(6.0, 60.0)
		var y := _y(p.x, p.y)
		var lying := _rng.randf() < 0.6
		var tilt := _rng.randf_range(1.35, 1.52) if lying else _rng.randf_range(0.1, 0.45)
		var s := _inst(sm, vmat, Vector3(p.x, y + (0.03 if lying else -0.25), p.y), _rng.randf() * TAU, _rng.randf_range(0.7, 1.0), Vector3(tilt, 0, 0))
		s.rotation = Vector3(0, _rng.randf() * TAU, 0)
		s.basis = Basis(Vector3.UP, _rng.randf() * TAU) * Basis(Vector3.RIGHT, tilt) * Basis.from_scale(Vector3.ONE * _rng.randf_range(0.7, 1.0))
		s.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	# round shields
	var disc := CylinderMesh.new()
	disc.top_radius = 0.36
	disc.bottom_radius = 0.36
	disc.height = 0.035
	disc.radial_segments = 16
	disc.rings = 1
	var boss := SphereMesh.new()
	boss.radius = 0.09
	boss.height = 0.09
	boss.radial_segments = 8
	boss.rings = 3
	var sm2 := MB.new()
	sm2.add(disc.get_mesh_arrays(), Transform3D.IDENTITY, Vector2.ONE, Vector2.ZERO, Color(0.5, 0.2, 0.12))
	sm2.add(boss.get_mesh_arrays(), Transform3D(Basis.IDENTITY, Vector3(0, 0.03, 0)), Vector2.ONE, Vector2.ZERO, Color(0.45, 0.4, 0.3))
	var shield := sm2.build()
	for k in 14:
		var p := _rand_pos(5.0, 55.0)
		var y := _y(p.x, p.y)
		var s := _inst(shield, vmat, Vector3(p.x, y + 0.03, p.y), 0.0)
		s.basis = Basis(Vector3.UP, _rng.randf() * TAU) * Basis(Vector3.RIGHT, _rng.randf_range(-0.2, 0.2)) * Basis(Vector3.FORWARD, _rng.randf_range(-0.2, 0.2))

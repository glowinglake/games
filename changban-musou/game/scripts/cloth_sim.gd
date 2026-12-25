class_name ClothSim
extends MeshInstance3D
## Small cloth sheet (cape, ribbon, tassel) solved with Verlet steps in world space.

const GPU_NX := 7                # the cape shader reads a fixed 7 x 9 grid of points (shaders/cape.gdshader NX, NY)
const GPU_NY := 9
var STEP := 1.0 / 120.0          # length of a solver step (a coarser step is the cheap level of detail)
var max_steps := 5               # steps in one frame at most; a slow frame drops the rest of the time
var nx := 2
var ny := 2
var p := PackedVector3Array()
var q := PackedVector3Array()
var _lx := PackedFloat32Array()
var _ly := 0.1
var _acc := 0.0
var _idx := PackedInt32Array()
var _uv := PackedVector2Array()
var _col := PackedColorArray()
var _mesh := ArrayMesh.new()
var _t := 0.0
var _fresh := true
var drag := 0.985            # velocity kept per 1/120 s (the solver scales it to its own step length)
var weight := 9.0
var iterations := 5
var air := 0.0               # above 0: real wind pressure on the cloth face
var _gpu := false
var _top := 0.5
var _bottom := 0.8
var _len := 1.0
var _top_height := 1.4
var _gpts := PackedVector3Array()
var interp := false          # GPU sheet only: solve at a low rate and draw the blend of the last two states every frame (the top row stays exact)
var _pa := PackedVector3Array()
var _pb := PackedVector3Array()
var _ca := PackedVector3Array()
var _cab := PackedVector3Array()
var _cinv := PackedFloat32Array()
var _cr := PackedFloat32Array()
var _cr2 := PackedFloat32Array()
var proj_from := -1               # GPU sheet: from this capsule on, the DRAWN points of rows proj_row.. are pushed out of the capsules too (the last ones given to step())
var proj_row := 3                 # (the solver state is not touched): a leg that moves fast does not show through the blended last two solver states

## Uses a smooth, pleated GPU surface over this coarse sheet.
func use_gpu(columns: int, rows: int) -> void:
	_gpu = true
	var pm := PlaneMesh.new()
	pm.subdivide_width = columns
	pm.subdivide_depth = rows
	mesh = pm
	custom_aabb = AABB(Vector3(-80, -5, -80), Vector3(160, 30, 160))

func setup(columns: int, rows: int, top: float, bottom: float, length: float, mat: Material, top_height := 1.4) -> void:
	_top = top
	_bottom = bottom
	_len = length
	_top_height = top_height
	_alloc(columns, rows)
	mesh = _mesh
	material_override = mat
	top_level = true
	global_transform = Transform3D()

## The cloth hangs from the pins again at the next step (after a teleport or when the fighter was not drawn for a while).
func reset() -> void:
	_fresh = true

## Builds the grid again with another number of points (level of detail). The cloth hangs from the pins again afterwards.
func resize(columns: int, rows: int) -> void:
	if columns == nx and rows == ny:
		return
	_alloc(columns, rows)

func _alloc(columns: int, rows: int) -> void:
	nx = columns
	ny = rows
	p.resize(nx * ny)
	q.resize(nx * ny)
	_lx = PackedFloat32Array()
	_uv = PackedVector2Array()
	_col = PackedColorArray()
	_idx = PackedInt32Array()
	_ly = _len / (ny - 1)
	for j in ny:
		var w := lerpf(_top, _bottom, pow(float(j) / (ny - 1), 0.8))
		_lx.append(w / (nx - 1))
		for i in nx:
			_uv.append(Vector2((float(i) / (nx - 1) - 0.5) * w, j * _ly))
			_col.append(Color(1, clampf((_top_height - j * _ly) * 0.5, 0, 1), 0, 1))
	for j in ny - 1:
		for i in nx - 1:
			var a := i + j * nx
			_idx.append_array(PackedInt32Array([a, a + 1, a + nx, a + 1, a + nx + 1, a + nx]))
	_fresh = true
	_pa = PackedVector3Array()
	_pb = PackedVector3Array()
	if _gpu:
		_gpts.resize(GPU_NX * GPU_NY)

## True when the next step() runs the solver. A caller can skip the work of building pins and capsules when it is false.
func due(dt: float) -> bool:
	return _fresh or _acc + dt >= STEP

## Capsules as packed arrays: start, axis, 1 / axis length squared, radius, radius squared.
func _pack(capsules: Array) -> int:
	var ncap := capsules.size()
	_ca.resize(ncap)
	_cab.resize(ncap)
	_cinv.resize(ncap)
	_cr.resize(ncap)
	_cr2.resize(ncap)
	for c in ncap:
		var cap: Array = capsules[c]
		var c0: Vector3 = cap[0]
		var ab: Vector3 = (cap[1] as Vector3) - c0
		_ca[c] = c0
		_cab[c] = ab
		_cinv[c] = 1.0 / maxf(ab.length_squared(), 0.0000001)
		_cr[c] = float(cap[2])
		_cr2[c] = float(cap[2]) * float(cap[2])
	return ncap

## Time passes without a solver step (the caller found due() false and did not call step()).
func skip(dt: float) -> void:
	_acc = minf(_acc + dt, STEP * max_steps)

## pins: world positions of the top row. capsules: [from, to, radius].
func step(dt: float, pins_in: PackedVector3Array, capsules: Array, wind: Vector3) -> void:
	var pins := pins_in
	if pins_in.size() != nx:
		pins = PackedVector3Array()
		pins.resize(nx)
		var m := pins_in.size() - 1
		for i in nx:
			var u := float(i) / (nx - 1) * m
			var i0 := mini(int(u), maxi(m - 1, 0))
			pins[i] = pins_in[i0].lerp(pins_in[mini(i0 + 1, m)], u - i0) if m > 0 else pins_in[0]
	if _fresh or p[0].distance_to(pins[0]) > 1.5:
		_fresh = false
		for j in ny:
			for i in nx:
				p[i + j * nx] = pins[i] + Vector3(0, -_ly * j, 0)
				q[i + j * nx] = p[i + j * nx]
	_acc = minf(_acc + dt, STEP * max_steps)
	var n := int(_acc / STEP)
	var ncap := _pack(capsules)
	if n == 0:
		# Between two solver steps only the top row follows its pins.
		for i in nx:
			p[i] = pins[i]
		if _gpu:
			_upload(pins)
		return
	_acc -= n * STEP
	var from := PackedVector3Array()
	for i in nx:
		from.append(p[i])
	var dr := pow(drag, STEP * 120.0)
	var wl := wind.length() * 0.42
	var gx := PackedFloat32Array()
	var ey2 := PackedFloat32Array()
	gx.resize(nx)
	ey2.resize(nx)
	for s in n:
		_t += STEP
		if air > 0.0:
			# Terms of the wind that depend on the column only.
			var s27 := 0.25 * sin(_t * 2.7)
			for i in nx:
				gx[i] = 0.7 + 0.5 * sin(_t * 1.1 + i * 0.16) + s27
				ey2[i] = sin(_t * 2.3 + i * 0.8) * 0.5
		var k := float(s + 1) / n
		for i in nx:
			p[i] = from[i].lerp(pins[i], k)
			q[i] = p[i]
		for j in range(1, ny):
			for i in nx:
				var a := i + j * nx
				var v := (p[a] - q[a]) * dr
				q[a] = p[a]
				if air > 0.0:
					# Pressure acts along the normal, so the sheet fills and spills like a sail.
					var ex := p[mini(i + 1, nx - 1) + j * nx] - p[maxi(i - 1, 0) + j * nx]
					var ey := p[i + mini(j + 1, ny - 1) * nx] - p[i + (j - 1) * nx]
					var nn := ex.cross(ey).normalized()
					var eddy := Vector3(sin(_t * 3.1 + j * 0.55 + i * 0.35), ey2[i], cos(_t * 2.7 + j * 0.4 - i * 0.5))
					var rel := wind * gx[i] + eddy * wl - v / STEP
					var press := nn.dot(rel)
					p[a] += v + (Vector3(0, -weight, 0) + (nn * press * 1.0 + rel * 0.10).limit_length(9.0) * air) * STEP * STEP
					continue
				var gust := sin(_t * 2.3 + i * 0.7 + j * 0.45) * 0.5 + sin(_t * 5.1 + i * 1.3 - j * 0.6) * 0.3 + 0.8
				p[a] += v + (Vector3(0, -weight, 0) + wind * gust) * STEP * STEP
		for it in iterations:
			for j in range(1, ny):
				var lx := _lx[j]
				for i in nx:
					var a := i + j * nx
					# Up: the top row is fixed.
					var d := p[a] - p[a - nx]
					var l := d.length()
					if l > 0.0001:
						var c := d * ((l - _ly) / l)
						if j == 1:
							p[a] -= c
						else:
							p[a] -= c * 0.5
							p[a - nx] += c * 0.5
					if i > 0:
						d = p[a] - p[a - 1]
						l = d.length()
						if l > 0.0001:
							var c := d * ((l - lx) / l) * 0.45
							p[a] -= c
							p[a - 1] += c
		for j in range(1, ny):
			for i in nx:
				var a := i + j * nx
				var x := p[a]
				for c in ncap:
					var dc := x - _ca[c]
					var h := clampf(dc.dot(_cab[c]) * _cinv[c], 0.0, 1.0)
					var o := dc - _cab[c] * h
					var l2 := o.length_squared()
					if l2 < _cr2[c] and l2 > 0.00000001:
						var l := sqrt(l2)
						x += o * ((_cr[c] - l) / l)
						q[a] = q[a].lerp(x, 0.25)
				if x.y < 0.03:
					x.y = 0.03
				p[a] = x
	if _gpu:
		if interp:
			_pa = _pb if _pb.size() == p.size() else p.duplicate()
			_pb = p.duplicate()
		_upload(pins)
	else:
		_rebuild()

func _upload(pins: PackedVector3Array) -> void:
	var direct := nx == GPU_NX and ny == GPU_NY
	if interp and direct and _pa.size() == p.size():
		var f := clampf(_acc / STEP, 0.0, 1.0)
		_gpts.resize(p.size())
		for k in p.size():
			_gpts[k] = _pa[k].lerp(_pb[k], f)
		for i in nx:
			_gpts[i] = pins[i]
		if proj_from >= 0 and _ca.size() > proj_from:
			_project()
		(material_override as ShaderMaterial).set_shader_parameter("pts", _gpts)
		return
	if direct:
		(material_override as ShaderMaterial).set_shader_parameter("pts", p)
		return
	_grid_points()
	if proj_from >= 0 and _ca.size() > proj_from:
		_project()
	(material_override as ShaderMaterial).set_shader_parameter("pts", _gpts)

## The drawn points of the rows from proj_row on, pushed out of the capsules (from proj_from) of this frame. Same rule as in step().
func _project() -> void:
	var nc := _ca.size()
	for j in range(proj_row, GPU_NY):
		for i in GPU_NX:
			var a := i + j * GPU_NX
			var x := _gpts[a]
			for c in range(proj_from, nc):
				var dc := x - _ca[c]
				var h := clampf(dc.dot(_cab[c]) * _cinv[c], 0.0, 1.0)
				var o := dc - _cab[c] * h
				var l2 := o.length_squared()
				if l2 < _cr2[c] and l2 > 0.00000001:
					var l := sqrt(l2)
					x += o * ((_cr[c] - l) / l)
			_gpts[a] = x

## The simulated grid sampled at the GPU_NX x GPU_NY points the cape shader needs (bilinear).
func _grid_points() -> PackedVector3Array:
	_gpts.resize(GPU_NX * GPU_NY)
	for j in GPU_NY:
		var v := float(j) / (GPU_NY - 1) * (ny - 1)
		var j0 := mini(int(v), ny - 2)
		var fv := v - j0
		for i in GPU_NX:
			var u := float(i) / (GPU_NX - 1) * (nx - 1)
			var i0 := mini(int(u), nx - 2)
			var fu := u - i0
			var a := p[i0 + j0 * nx].lerp(p[i0 + 1 + j0 * nx], fu)
			var b := p[i0 + (j0 + 1) * nx].lerp(p[i0 + 1 + (j0 + 1) * nx], fu)
			_gpts[i + j * GPU_NX] = a.lerp(b, fv)
	return _gpts

func _rebuild() -> void:
	var nr := PackedVector3Array()
	var tg := PackedFloat32Array()
	nr.resize(p.size())
	for j in ny:
		for i in nx:
			var dx := p[mini(i + 1, nx - 1) + j * nx] - p[maxi(i - 1, 0) + j * nx]
			var dy := p[i + mini(j + 1, ny - 1) * nx] - p[i + maxi(j - 1, 0) * nx]
			var t := dx.normalized()
			nr[i + j * nx] = dx.cross(dy).normalized()
			tg.append(t.x)
			tg.append(t.y)
			tg.append(t.z)
			tg.append(1.0)
	var a := []
	a.resize(Mesh.ARRAY_MAX)
	a[Mesh.ARRAY_VERTEX] = p
	a[Mesh.ARRAY_NORMAL] = nr
	a[Mesh.ARRAY_TANGENT] = tg
	a[Mesh.ARRAY_TEX_UV] = _uv
	a[Mesh.ARRAY_TEX_UV2] = _uv
	a[Mesh.ARRAY_COLOR] = _col
	a[Mesh.ARRAY_INDEX] = _idx
	_mesh.clear_surfaces()
	_mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)

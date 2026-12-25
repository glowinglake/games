class_name WorldTerrain
extends RefCounted
## Height field and ground mesh of one battlefield (owner: world-core).
## Inside the walkable rectangle the ground is exactly y = 0, except where water, mounds and cliffs are cut into it.
## Outside it rises into hills, the ridges of map.terrain, and layered far mountains out to RMAX.
## The mesh is a tensor-product grid: 2 m cells over the rectangle plus a 64 m margin, then cells that grow by 8.5 % per step to RMAX and two skirt rows.
## Heights are evaluated once into a grid (in time-boxed slices), so sample(x, z) is a cheap bilinear lookup.
## Water carve: rivers, lakes and marsh are dug into the grid so that the water plane (level -0.35, shallow water -0.04) meets the ground at the shore.
## Static callers of the old API keep working: height(x, z), sq_dist(x, z), FLAT.

const FLAT := 70.0
const RMAX := 2200.0
const STEP := 2.0
const MARGIN := 64.0
const WATER_LEVEL := -0.35
const SHALLOW_LEVEL := -0.04
const SKIRT_A := 3600.0
const SKIRT_B := 9000.0

static var current: WorldTerrain

var half := Vector2(100.0, 80.0)
var map_seed := 1
var hill_amp := 1.0
var far_amp := 1.0
var sun_az := -0.6
var ridges: Array = []
var cliffs: Array = []
var mounds: Array = []
var seas: Array = []
var shapes: Array = []        ## water shapes (see water_shapes)
var xs := PackedFloat32Array()
var zs := PackedFloat32Array()
var nx := 0
var nz := 0
var hm := PackedFloat32Array()
var carve := PackedFloat32Array()
var grid_ready := false
var mesh_done := false

var _hill := FastNoiseLite.new()
var _det := FastNoiseLite.new()
var _mid := FastNoiseLite.new()
var _far := FastNoiseLite.new()
var _ridge := FastNoiseLite.new()
var _tint := FastNoiseLite.new()
var _inner_step := STEP
var _n_in := 0
var _lo := 0                  ## number of outer columns on the left (x < -E); the same for z (_lo_z)
var _lo_z := 0
var _n_in_z := 0
var _step_z := STEP
var _phase := 0
var _job := 0
var _jobs: Array = []
var _row := 0
# mesh build state
var _verts := PackedVector3Array()
var _norms := PackedVector3Array()
var _cols := PackedColorArray()
var _idx := PackedInt32Array()
var _mrow := 0
var _mphase := 0
var _mesh: ArrayMesh

# ======================================================================================================== legacy static API

## Height at (x, z) of the terrain that is built now (0 when none).
static func height(x: float, z: float) -> float:
	return current.sample(x, z) if current != null else 0.0

## Old meaning: "70" is the edge of the flat play area. Now normalised by the walkable rectangle.
static func sq_dist(x: float, z: float) -> float:
	if current == null:
		return maxf(absf(x), absf(z))
	return maxf(absf(x) / current.half.x, absf(z) / current.half.y) * FLAT

static func normal_at(x: float, z: float, e := 1.5) -> Vector3:
	var hx := height(x + e, z) - height(x - e, z)
	var hz := height(x, z + e) - height(x, z - e)
	return Vector3(-hx, 2.0 * e, -hz).normalized()

## Mesh of the terrain that is built now (legacy name). Without one a default 200 x 160 terrain is built at once.
static func build_mesh(_segs := 768) -> ArrayMesh:
	if current != null and current.mesh_done:
		return current.mesh()
	var t := WorldTerrain.new()
	t.configure({"size": [200, 160]}, {})
	t.begin()
	while not t.step(1000000000):
		pass
	t.begin_mesh()
	while not t.mesh_step(1000000000):
		pass
	return t.mesh()

## Even-odd point in polygon. Geometry2D.is_point_in_polygon triangulates the polygon at every call and fails (error "triangulation failed") on collinear
## points, as the outline of a straight river has: use this one.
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

# ======================================================================================================== setup

static func create(map: Dictionary, theme: Dictionary) -> WorldTerrain:
	var t := WorldTerrain.new()
	t.configure(map, theme)
	return t

func configure(map: Dictionary, theme: Dictionary) -> void:
	var size: Array = map.get("size", [200, 160])
	half = Vector2(float(size[0]) * 0.5, float(size[1]) * 0.5)
	map_seed = int(map.get("seed", 1))
	var tt: Dictionary = {}
	var tv: Variant = theme.get("terrain", {})
	if tv is Dictionary:
		tt = tv
	hill_amp = float(tt.get("hills", 1.0))
	var ridge_mul := float(tt.get("ridge", 1.0))
	far_amp = clampf(0.45 + 0.5 * ridge_mul, 0.5, 1.5)
	var sun: Dictionary = {}
	var sv: Variant = theme.get("sun", map.get("sun", {}))
	if sv is Dictionary:
		sun = sv
	sun_az = deg_to_rad(float(sun.get("azim", -35.0)))
	_init_noise()
	ridges.clear()
	cliffs.clear()
	mounds.clear()
	seas.clear()
	var feats: Array = []
	var fv: Variant = map.get("terrain", [])
	if fv is Array:
		feats = fv
	var has_ridge := false
	var hills_amp_feature := 1.0
	for f in feats:
		if not f is Dictionary:
			continue
		var fd: Dictionary = f
		match str(fd.get("type", "")):
			"hills":
				hills_amp_feature = float(fd.get("amp", 1.0))
			"ridge":
				has_ridge = true
				for sd in _sides(str(fd.get("side", "all"))):
					ridges.append({"side": sd, "height": float(fd.get("height", 80.0)), "dist": maxf(float(fd.get("dist", 80.0)), 10.0), "off": float(ridges.size()) * 91.0})
			"cliffs":
				for sd in _sides(str(fd.get("side", "w"))):
					cliffs.append({"side": sd, "height": float(fd.get("height", 20.0)), "inset": float(fd.get("inset", 0.0)), "terraces": int(fd.get("terraces", 0))})
			"mound":
				var mp: Array = fd.get("pos", [0, 0])
				mounds.append({"pos": Vector2(float(mp[0]), float(mp[1])), "r": maxf(float(fd.get("radius", 8.0)), 1.0), "h": float(fd.get("height", 4.0))})
			"sea":
				seas.append({"side": str(fd.get("side", "s")).substr(0, 1), "depth": float(fd.get("depth", 3.0))})
	hill_amp *= hills_amp_feature
	if not has_ridge:
		for sd in ["n", "s", "e", "w"]:
			ridges.append({"side": sd, "height": 60.0 * ridge_mul, "dist": 90.0, "off": float(ridges.size()) * 91.0})
	shapes = water_shapes(map)
	for s in shapes:
		var sh: Dictionary = s
		if str(sh["kind"]) == "sea":
			var found := false
			for e in seas:
				if str((e as Dictionary)["side"]) == str(sh["sea"]):
					found = true
			if not found:
				seas.append({"side": str(sh["sea"]), "depth": 3.0})

static func _sides(side: String) -> Array:
	var c := side.substr(0, 1).to_lower()
	if c == "a":
		return ["n", "s", "e", "w"]
	return [c]

func _init_noise() -> void:
	_hill.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	_hill.frequency = 1.0 / 190.0
	_hill.fractal_octaves = 3
	_hill.seed = 21 + map_seed
	_det.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	_det.frequency = 1.0 / 38.0
	_det.fractal_octaves = 3
	_det.seed = 5 + map_seed
	_mid.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	_mid.frequency = 1.0 / 430.0
	_mid.fractal_type = FastNoiseLite.FRACTAL_RIDGED
	_mid.fractal_octaves = 4
	_mid.fractal_gain = 0.32
	_mid.seed = 8 + map_seed
	_far.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	_far.frequency = 1.0 / 820.0
	_far.fractal_type = FastNoiseLite.FRACTAL_RIDGED
	_far.fractal_octaves = 4
	_far.fractal_gain = 0.3
	_far.seed = 13 + map_seed
	_ridge.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	_ridge.frequency = 1.0 / 150.0
	_ridge.fractal_type = FastNoiseLite.FRACTAL_RIDGED
	_ridge.fractal_octaves = 4
	_ridge.fractal_gain = 0.45
	_ridge.seed = 31 + map_seed
	_tint.frequency = 1.0 / 60.0
	_tint.fractal_octaves = 3
	_tint.seed = 3 + map_seed

# ======================================================================================================== analytic height

## Height without the water carve.
func raw(x: float, z: float) -> float:
	var h := 0.0
	var ox := absf(x) - half.x
	var oz := absf(z) - half.y
	var d := Vector2(maxf(ox, 0.0), maxf(oz, 0.0)).length()
	var sea_w := 0.0
	var sea_h := 0.0
	for s in seas:
		var sd: Dictionary = s
		var t := _out_dist(str(sd["side"]), x, z)
		if t > 0.0:
			var l := _lateral(str(sd["side"]), x, z)
			var w := smoothstep(0.0, 30.0, t) * (1.0 - smoothstep(0.0, 300.0, l))
			if w > sea_w:
				sea_w = w
			sea_h = minf(sea_h, -float(sd["depth"]) * smoothstep(0.0, 30.0, t) * (1.0 - smoothstep(0.0, 300.0, l)) - t * 0.01 * w)
	if d > 0.0:
		var land := 1.0 - sea_w
		var d_eff := maxf(d - 2.0, 0.0)
		var rise := smoothstep(0.0, 90.0, d_eff)
		h += land * rise * hill_amp * (3.0 + (_hill.get_noise_2d(x, z) * 0.5 + 0.5) * 20.0 + _det.get_noise_2d(x, z) * 2.4 * smoothstep(0.0, 160.0, d_eff))
		var rh := 0.0
		for r in ridges:
			var rd: Dictionary = r
			var side := str(rd["side"])
			var t := _out_dist(side, x, z)
			var t_eff := maxf(t - 2.0, 0.0)
			if t_eff <= 0.0:
				continue
			var dist := float(rd["dist"])
			var l := _lateral(side, x, z)
			var wl := 1.0 - smoothstep(0.0, dist * 1.6 + 60.0, l)
			if wl <= 0.001:
				continue
			var up := smoothstep(0.0, dist, t_eff)
			var down := 1.0 - 0.5 * smoothstep(dist * 1.1, dist * 2.6 + 80.0, t_eff)
			var u := x if (side == "n" or side == "s") else z
			var v := 0.4 + 0.95 * (_ridge.get_noise_2d(u + float(rd["off"]), t_eff * 0.8) * 0.5 + 0.5) + 0.12 * _det.get_noise_2d(x, z)
			rh = maxf(rh, float(rd["height"]) * up * down * v * wl)
		h += rh * land
		var gap := 1.0 - 0.8 * exp(-pow(angle_difference(atan2(x, z), sun_az) / 0.42, 2.0))
		var r1 := smoothstep(230.0, 650.0, d)
		if r1 > 0.0:
			h += land * r1 * pow(_mid.get_noise_2d(x + 311.0, z - 97.0) * 0.5 + 0.5, 1.25) * 150.0 * gap * far_amp
			var r2 := smoothstep(700.0, 1250.0, d)
			if r2 > 0.0:
				h += land * r2 * pow(_far.get_noise_2d(x - 521.0, z + 211.0) * 0.5 + 0.5, 1.2) * 290.0 * gap * far_amp
	h += sea_h
	for c in cliffs:
		var cd: Dictionary = c
		var side := str(cd["side"])
		var t := _cliff_dist(side, float(cd["inset"]), x, z)
		if t > 0.0:
			var l := _lateral(side, x, z)
			var wl := 1.0 - smoothstep(0.0, 40.0, l)
			var ch := float(cd["height"])
			var face := clampf(ch * 0.5, 6.0, 18.0)
			var g := clampf(t / face, 0.0, 1.0)
			var terr := int(cd["terraces"])
			var prof := 0.0
			if terr > 0:
				var k := g * float(terr)
				var fk := floorf(k)
				prof = (fk + smoothstep(0.55, 1.0, k - fk)) / float(terr)
				if g >= 1.0:
					prof = 1.0
			else:
				prof = smoothstep(0.0, 1.0, g)
			var top := _det.get_noise_2d(x * 1.3, z * 1.3) * 1.2 * smoothstep(0.8, 1.0, g)
			h += wl * (ch * prof + top)
	for m in mounds:
		var md: Dictionary = m
		var mp: Vector2 = md["pos"]
		var r := float(md["r"])
		var inner_r := maxf(r - 1.5, r * 0.5)
		var dd := Vector2(x, z).distance_to(mp)
		if dd < inner_r:
			var prof := smoothstep(0.0, 1.0, (inner_r - dd) / maxf(inner_r * 0.75, 1.0))
			h += float(md["h"]) * prof + _det.get_noise_2d(x * 2.0, z * 2.0) * 0.25 * prof
	return h

## Distance beyond one edge of the walkable rectangle (n = -z, s = +z, w = -x, e = +x).
func _out_dist(side: String, x: float, z: float) -> float:
	match side:
		"n":
			return -z - half.y
		"s":
			return z - half.y
		"w":
			return -x - half.x
		_:
			return x - half.x

func _cliff_dist(side: String, inset: float, x: float, z: float) -> float:
	match side:
		"n":
			return (-half.y + inset - 2.0) - z
		"s":
			return z - (half.y - inset + 2.0)
		"w":
			return (-half.x + inset - 2.0) - x
		_:
			return x - (half.x - inset + 2.0)

func _lateral(side: String, x: float, z: float) -> float:
	if side == "n" or side == "s":
		return maxf(absf(x) - half.x, 0.0)
	return maxf(absf(z) - half.y, 0.0)

# ======================================================================================================== sampling

## Terrain height at (x, z): bilinear lookup in the grid (analytic when the grid is not built yet).
func sample(x: float, z: float) -> float:
	if not grid_ready:
		return raw(x, z)
	var xi := clampi(xs.bsearch(x) - 1, 0, nx - 2)
	var zi := clampi(zs.bsearch(z) - 1, 0, nz - 2)
	var x0 := xs[xi]
	var x1 := xs[xi + 1]
	var z0 := zs[zi]
	var z1 := zs[zi + 1]
	var fx := clampf((x - x0) / (x1 - x0), 0.0, 1.0)
	var fz := clampf((z - z0) / (z1 - z0), 0.0, 1.0)
	var a := hm[zi * nx + xi]
	var b := hm[zi * nx + xi + 1]
	var c := hm[(zi + 1) * nx + xi]
	var e := hm[(zi + 1) * nx + xi + 1]
	return lerpf(lerpf(a, b, fx), lerpf(c, e, fx), fz)

## True when (x, z) is under water: inside a deep water shape (not shallow).
func is_deep_water(x: float, z: float) -> bool:
	for s in shapes:
		var sh: Dictionary = s
		if bool(sh["shallow"]):
			continue
		if str(sh["kind"]) == "sea":
			if _out_dist(str(sh["sea"]), x, z) > 0.0:
				return true
		elif point_in_poly(Vector2(x, z), sh["poly"] as PackedVector2Array):
			return true
	return false

# ======================================================================================================== grid build (time-boxed)

## Starts the grid build. Call step() until it returns true.
func begin() -> void:
	current = self
	_build_axes()
	hm.resize(nx * nz)
	hm.fill(0.0)
	carve.resize(nx * nz)
	carve.fill(0.0)
	_jobs.clear()
	for si in shapes.size():
		var sh: Dictionary = shapes[si]
		if str(sh["kind"]) == "sea":
			continue
		if str(sh["kind"]) == "river":
			var pts: PackedVector2Array = sh["c"]
			var n := pts.size() - 1
			var k := 0
			while k < n:
				_jobs.append([si, 0, k, mini(k + 6, n)])
				k += 6
		else:
			_jobs.append([si, 1, 0, 0])
	_job = 0
	_row = 0
	_phase = 0
	grid_ready = false

func _build_axes() -> void:
	var ex := half.x + MARGIN
	var ez := half.y + MARGIN
	_n_in = int(ceilf(ex / STEP))
	_inner_step = ex / float(_n_in)
	_n_in_z = int(ceilf(ez / STEP))
	_step_z = ez / float(_n_in_z)
	xs = _axis(ex, _n_in, _inner_step)
	zs = _axis(ez, _n_in_z, _step_z)
	nx = xs.size()
	nz = zs.size()
	_lo = int(float(nx - (2 * _n_in + 1)) / 2.0)
	_lo_z = int(float(nz - (2 * _n_in_z + 1)) / 2.0)

static func _axis(e: float, n_in: int, cell: float) -> PackedFloat32Array:
	var outer: Array[float] = []
	var r := e
	var s := cell
	while r < RMAX:
		s *= 1.085
		r += s
		outer.append(r)
	outer.append(SKIRT_A)
	outer.append(SKIRT_B)
	var out := PackedFloat32Array()
	for i in range(outer.size() - 1, -1, -1):
		out.append(-outer[i])
	for k in range(-n_in, n_in + 1):
		out.append(float(k) * cell)
	for v in outer:
		out.append(v)
	return out

## Runs build work for about `budget_us` microseconds. Returns true when the grid is complete.
func step(budget_us: int) -> bool:
	var t0 := Time.get_ticks_usec()
	while grid_ready == false:
		if _phase == 0:
			if _job >= _jobs.size():
				_phase = 1
			else:
				_run_job(_jobs[_job] as Array)
				_job += 1
		else:
			_row_heights()
			_row += 1
			if _row >= nz:
				grid_ready = true
		if Time.get_ticks_usec() - t0 > budget_us:
			break
	return grid_ready

func _row_heights() -> void:
	var j := _row
	var zz := zs[j]
	var base := j * nx
	for i in nx:
		var xx := xs[i]
		var c := carve[base + i]
		hm[base + i] = raw(xx, zz) + c

# ---- water raster ---------------------------------------------------------------------------------

func _vx_range(a: float, b: float) -> Vector2i:
	var ex := half.x + MARGIN
	var k0 := clampi(int(floorf(maxf(a, -ex) / _inner_step)), -_n_in, _n_in)
	var k1 := clampi(int(ceilf(minf(b, ex) / _inner_step)), -_n_in, _n_in)
	return Vector2i(_lo + _n_in + k0, _lo + _n_in + k1)

func _vz_range(a: float, b: float) -> Vector2i:
	var ez := half.y + MARGIN
	var k0 := clampi(int(floorf(maxf(a, -ez) / _step_z)), -_n_in_z, _n_in_z)
	var k1 := clampi(int(ceilf(minf(b, ez) / _step_z)), -_n_in_z, _n_in_z)
	return Vector2i(_lo_z + _n_in_z + k0, _lo_z + _n_in_z + k1)

## Carve profile from the signed distance to the shore (negative inside the water). The ground reaches the water level at sd = 0.5.
static func carve_height(sd: float, level: float, depth: float, shallow: bool) -> float:
	if sd >= 3.0:
		return 0.0
	if sd >= 0.5:
		return level * smoothstep(0.0, 1.0, (3.0 - sd) / 2.5)
	var bed := depth + level if not shallow else 0.26
	return level - bed * smoothstep(0.0, 1.0, (0.5 - sd) / 3.0)

func _run_job(job: Array) -> void:
	var si := int(job[0])
	var sh: Dictionary = shapes[si]
	var level := float(sh["level"])
	var depth := float(sh["depth"])
	var shallow := bool(sh["shallow"])
	var fade_x := half.x + MARGIN - 28.0
	var fade_z := half.y + MARGIN - 28.0
	if int(job[1]) == 0:
		var pts: PackedVector2Array = sh["c"]
		var hws: PackedFloat32Array = sh["hw"]
		var eks: PackedFloat32Array = sh["endk"]
		for k in range(int(job[2]), int(job[3])):
			var a := pts[k]
			var b := pts[k + 1]
			var reach := maxf(hws[k], hws[k + 1]) + 4.0
			var rx := _vx_range(minf(a.x, b.x) - reach, maxf(a.x, b.x) + reach)
			var rz := _vz_range(minf(a.y, b.y) - reach, maxf(a.y, b.y) + reach)
			var ab := b - a
			var l2 := maxf(ab.length_squared(), 0.000001)
			for j in range(rz.x, rz.y + 1):
				var zz := zs[j]
				for i in range(rx.x, rx.y + 1):
					var xx := xs[i]
					var pt := Vector2(xx, zz)
					var tt := clampf((pt - a).dot(ab) / l2, 0.0, 1.0)
					var sd := pt.distance_to(a + ab * tt) - lerpf(hws[k], hws[k + 1], tt)
					if sd >= 3.0:
						continue
					var c := carve_height(sd, level, depth, shallow) * lerpf(eks[k], eks[k + 1], tt)
					c *= 1.0 - maxf(smoothstep(fade_x, fade_x + 28.0, absf(xx)), smoothstep(fade_z, fade_z + 28.0, absf(zz)))
					var idx := j * nx + i
					if c < carve[idx]:
						carve[idx] = c
	else:
		var poly: PackedVector2Array = sh["poly"]
		var bb := Rect2(poly[0], Vector2.ZERO)
		for p in poly:
			bb = bb.expand(p)
		var rx := _vx_range(bb.position.x - 4.0, bb.end.x + 4.0)
		var rz := _vz_range(bb.position.y - 4.0, bb.end.y + 4.0)
		var n := poly.size()
		for j in range(rz.x, rz.y + 1):
			var zz := zs[j]
			for i in range(rx.x, rx.y + 1):
				var xx := xs[i]
				var pt := Vector2(xx, zz)
				var best := 1.0e9
				for e in n:
					var q := Geometry2D.get_closest_point_to_segment(pt, poly[e], poly[(e + 1) % n])
					best = minf(best, pt.distance_to(q))
				var sd := best
				if point_in_poly(pt, poly):
					sd = -best
				if sd >= 3.0:
					continue
				var c := carve_height(sd, level, depth, shallow)
				c *= 1.0 - maxf(smoothstep(fade_x, fade_x + 28.0, absf(xx)), smoothstep(fade_z, fade_z + 28.0, absf(zz)))
				var idx := j * nx + i
				if c < carve[idx]:
					carve[idx] = c

# ======================================================================================================== water shapes

## Catmull-Rom through pts (ends reflected), `per` samples per span. Same maths as tools/world/mapgeo.py (used for roads).
static func catmull(pts: Array, per := 8) -> PackedVector2Array:
	var p: Array[Vector2] = []
	for q in pts:
		var qa: Array = q
		p.append(Vector2(float(qa[0]), float(qa[1])))
	var out := PackedVector2Array()
	if p.size() < 2:
		for v in p:
			out.append(v)
		return out
	if p.size() == 2:
		for k in per:
			out.append(p[0] + (p[1] - p[0]) * float(k) / float(per))
		out.append(p[1])
		return out
	var e: Array[Vector2] = [p[0] * 2.0 - p[1]]
	e.append_array(p)
	e.append(p[p.size() - 1] * 2.0 - p[p.size() - 2])
	for i in range(1, e.size() - 2):
		var p0 := e[i - 1]
		var p1 := e[i]
		var p2 := e[i + 1]
		var p3 := e[i + 2]
		for k in per:
			var t := float(k) / float(per)
			out.append(((p1 * 2.0) + (-p0 + p2) * t + (p0 * 2.0 - p1 * 5.0 + p2 * 4.0 - p3) * t * t + (-p0 + p1 * 3.0 - p2 * 3.0 + p3) * t * t * t) * 0.5)
	out.append(e[e.size() - 2])
	return out

const WATER_SCRIPT := "res://scripts/world/world_water.gd"
## false = never call the water module (tests of the fallback; the module is called by name, so a missing or broken one only switches to the fallback)
static var use_water_module := true

## Outline of a river: {c: centre points, norm: unit normals, hw: half width of the water, endk: 0..1 fade at both ends}. The water module's own function when it exists
## (then the carve follows the very ribbon that the water mesh uses), else a plain Catmull-Rom ribbon of the same kind.
static func river_outline(path: Array, width: float) -> Dictionary:
	if use_water_module:
		var od: Dictionary = WorldWater.river_outline(path, width, 0.0)
		var cc: Variant = od.get("c", null)
		if cc is PackedVector2Array and (cc as PackedVector2Array).size() >= 2:
			return od
	var c := catmull(path, 8)
	var n := c.size()
	var norm := PackedVector2Array()
	var hw := PackedFloat32Array()
	var endk := PackedFloat32Array()
	var cum := PackedFloat32Array()
	norm.resize(n)
	hw.resize(n)
	endk.resize(n)
	cum.resize(n)
	for i in n:
		var a := c[maxi(i - 1, 0)]
		var b := c[mini(i + 1, n - 1)]
		var t := (b - a)
		t = Vector2.RIGHT if t.length() < 0.0001 else t.normalized()
		norm[i] = Vector2(-t.y, t.x)
		hw[i] = width * 0.5
		if i > 0:
			cum[i] = cum[i - 1] + c[i].distance_to(c[i - 1])
	var total := cum[n - 1] if n > 0 else 0.0
	for i in n:
		endk[i] = clampf(minf(cum[i], total - cum[i]) / 18.0, 0.0, 1.0)
	return {"c": c, "norm": norm, "hw": hw, "off": hw, "endk": endk}

## Water shapes for the carve: [{kind, level, depth, shallow, c (river centre line), hw (half width of the water), endk (0..1 fade at both ends), poly (lake/marsh/river outline), sea}].
## Rivers use WorldWater.river_outline, so the carve follows the very ribbon that the water mesh and the AI use.
static func water_shapes(map: Dictionary) -> Array:
	var out: Array = []
	for e in WorldObstacles.water_list(map):
		var w: Dictionary = e
		var kind := str(w.get("kind", "river"))
		var shallow := bool(w.get("shallow", kind == "marsh"))
		var level := float(w.get("level", SHALLOW_LEVEL if shallow else WATER_LEVEL))
		var d := {"kind": kind, "level": level, "depth": float(w.get("depth", 0.5 if shallow else 1.5)), "shallow": shallow,
			"c": PackedVector2Array(), "hw": PackedFloat32Array(), "endk": PackedFloat32Array(), "poly": PackedVector2Array(), "sea": ""}
		if kind == "river":
			var path: Array = w.get("path", [])
			if path.size() < 2:
				continue
			var o: Dictionary = river_outline(path, float(w.get("width", 20.0)))
			var c: PackedVector2Array = o["c"]
			if c.size() < 2:
				continue
			d["c"] = c
			d["hw"] = o["hw"]
			d["endk"] = o["endk"]
			var nr: PackedVector2Array = o["norm"]
			var hw: PackedFloat32Array = o["hw"]
			var left := PackedVector2Array()
			var right := PackedVector2Array()
			for i in c.size():
				left.append(c[i] + nr[i] * hw[i])
				right.append(c[i] - nr[i] * hw[i])
			right.reverse()
			d["poly"] = left + right
		elif kind == "sea":
			d["sea"] = str(w.get("side", "s")).substr(0, 1)
			d["depth"] = float(w.get("depth", 8.0))
		else:
			var pl := PackedVector2Array()
			for q in w.get("poly", []):
				var qa: Array = q
				pl.append(Vector2(float(qa[0]), float(qa[1])))
			if pl.size() < 3:
				continue
			d["poly"] = pl
		out.append(d)
	return out

## Rectangle of open water beyond one edge (ext metres deep, a little wider than the map).
static func sea_rect(side: String, hx: float, hz: float, ext: float) -> PackedVector2Array:
	var x0 := -hx - ext
	var z0 := -hz - ext
	var x1 := hx + ext
	var z1 := hz + ext
	match side:
		"n":
			return PackedVector2Array([Vector2(x0, z0), Vector2(x1, z0), Vector2(x1, -hz), Vector2(x0, -hz)])
		"w":
			return PackedVector2Array([Vector2(x0, z0), Vector2(-hx, z0), Vector2(-hx, z1), Vector2(x0, z1)])
		"e":
			return PackedVector2Array([Vector2(hx, z0), Vector2(x1, z0), Vector2(x1, z1), Vector2(hx, z1)])
		_:
			return PackedVector2Array([Vector2(x0, hz), Vector2(x1, hz), Vector2(x1, z1), Vector2(x0, z1)])

# ======================================================================================================== mesh (time-boxed)

func begin_mesh() -> void:
	_verts.resize(nx * nz)
	_norms.resize(nx * nz)
	_cols.resize(nx * nz)
	_idx.resize((nx - 1) * (nz - 1) * 6)
	_mrow = 0
	_mphase = 0
	mesh_done = false

## Builds vertex normals, colours and indices row by row. Returns true when mesh() is ready.
func mesh_step(budget_us: int) -> bool:
	var t0 := Time.get_ticks_usec()
	while not mesh_done:
		if _mphase == 0:
			_mesh_row(_mrow)
			_mrow += 1
			if _mrow >= nz:
				_mrow = 0
				_mphase = 1
		elif _mphase == 1:
			_index_row(_mrow)
			_mrow += 1
			if _mrow >= nz - 1:
				_mphase = 2
		else:
			var arr := []
			arr.resize(Mesh.ARRAY_MAX)
			arr[Mesh.ARRAY_VERTEX] = _verts
			arr[Mesh.ARRAY_NORMAL] = _norms
			arr[Mesh.ARRAY_COLOR] = _cols
			arr[Mesh.ARRAY_INDEX] = _idx
			var m := ArrayMesh.new()
			m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
			m.custom_aabb = AABB(Vector3(-RMAX, -40, -RMAX), Vector3(RMAX * 2.0, 800, RMAX * 2.0))
			_mesh = m
			mesh_done = true
			_verts = PackedVector3Array()
			_norms = PackedVector3Array()
			_cols = PackedColorArray()
			_idx = PackedInt32Array()
		if Time.get_ticks_usec() - t0 > budget_us:
			break
	return mesh_done

func mesh() -> ArrayMesh:
	return _mesh

func _mesh_row(j: int) -> void:
	var jm := maxi(j - 1, 0)
	var jp := mini(j + 1, nz - 1)
	for i in nx:
		var im := maxi(i - 1, 0)
		var ip := mini(i + 1, nx - 1)
		var y := hm[j * nx + i]
		var dhx := (hm[j * nx + ip] - hm[j * nx + im]) / maxf(xs[ip] - xs[im], 0.001)
		var dhz := (hm[jp * nx + i] - hm[jm * nx + i]) / maxf(zs[jp] - zs[jm], 0.001)
		var n := Vector3(-dhx, 1.0, -dhz).normalized()
		var px := xs[i]
		var pz := zs[j]
		var k := j * nx + i
		_verts[k] = Vector3(px, y, pz)
		_norms[k] = n
		var slope := 1.0 - n.y
		var rock := clampf(smoothstep(0.08, 0.38, slope) + smoothstep(70.0, 260.0, y) * 0.7, 0.0, 1.0)
		var green := smoothstep(140.0, 10.0, y) * (1.0 - rock * 0.8)
		_cols[k] = Color(rock, _tint.get_noise_2d(px, pz) * 0.5 + 0.5, green, 1.0)

func _index_row(j: int) -> void:
	var base := j * (nx - 1) * 6
	for i in nx - 1:
		var a := j * nx + i
		var b := a + 1
		var c := (j + 1) * nx + i
		var d := c + 1
		var o := base + i * 6
		if (i + j) % 2 == 0:
			_idx[o] = a
			_idx[o + 1] = b
			_idx[o + 2] = c
			_idx[o + 3] = b
			_idx[o + 4] = d
			_idx[o + 5] = c
		else:
			_idx[o] = a
			_idx[o + 1] = b
			_idx[o + 2] = d
			_idx[o + 3] = a
			_idx[o + 4] = d
			_idx[o + 5] = c

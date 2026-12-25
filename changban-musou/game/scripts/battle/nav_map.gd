class_name NavMap
extends RefCounted
## Obstacles and flow fields for soldiers and officers. Pure logic, no scene access.
## Exact push-out uses a bucket grid of circles and capsules; line tests use a 1 m occupancy grid;
## flow fields (one per goal) are built on a coarse grid in small slices, so nothing hitches.
##
## Input: `WorldObstacles.compute(map)` (docs/MAP_KIT.md section 13) or a `map.nav` / obstacles dictionary of the same shape:
## {"bounds": [minx, minz, maxx, maxz], "circles": [[x,z,r]], "segments": [[x0,z0,x1,z1,half_thick]],
##  "water": [{"poly": [[x,z]], "shallow": false, "ways": [[x0,z0,x1,z1,hw]]}], "gates": {id: {"segments": [i]} or [i]}, "breaks": {id: [i]}}

const FINE := 1.0                 # occupancy cell size (m)
const BUCKET := 4.0               # bucket size of the exact lists (m)
const OCC_CLEAR := 0.6            # a fine cell is blocked when its centre is closer than this to an obstacle edge
const PUSH_MARGIN := 1.8          # obstacles are listed in buckets this far around their shape
const OBS := 1
const WAT := 2
const SLOW := 4
const COST_STRAIGHT := 5
const COST_DIAG := 7
const INF_COST := 1.0e9
const MAX_EPHEMERAL := 6
const FLOW_BLOCK_CLEAR := 0.55
const WATER_SPEED := 0.6

var min_x := -100.0
var min_z := -80.0
var max_x := 100.0
var max_z := 80.0
var bounds := Rect2(-100.0, -80.0, 200.0, 160.0)

# Exact shapes.
var circ := PackedVector3Array()        # x, z, r
var c_on := PackedByteArray()
var sa := PackedVector2Array()
var sb := PackedVector2Array()
var sh := PackedFloat32Array()
var s_on := PackedByteArray()
var _gates := {}
var _breaks := {}
var _bw := 1
var _bh := 1
var _bk_start := PackedInt32Array()
var _bk_items := PackedInt32Array()

# Fine occupancy.
var _fw := 1
var _fh := 1
var occ := PackedByteArray()

# Flow fields.
var _cell := 2.0
var _cw := 1
var _ch := 1
var _blocked := PackedByteArray()
var _f_key: Array[String] = []
var _f_goal := PackedVector2Array()
var _f_dist: Array[PackedFloat32Array] = []
var _f_ready := PackedByteArray()
var _f_use := PackedInt32Array()          # last use stamp, for the ephemeral least-recently-used choice
var _f_fixed := PackedByteArray()         # 1 = registered goal (never dropped)
var _queue: Array[int] = []
var _job := -1
var _job_dist := PackedFloat32Array()
var _jb: Array[PackedInt32Array] = []
var _jhead := PackedInt32Array()
var _jcur := 0
var _jpending := 0
var _stamp := 0
var version := 0                         # grows when the obstacles change (gates, breaks)

func _init() -> void:
	for i in 8:
		_jb.append(PackedInt32Array())
	_jhead.resize(8)

# ---- build -----------------------------------------------------------------------------------------

func build(map: Dictionary, obstacles := {}) -> void:
	var obs: Dictionary = obstacles
	if obs.is_empty():
		obs = _obstacles_of(map)
	var size: Array = map.get("size", [200, 160])
	min_x = -float(size[0]) * 0.5
	max_x = float(size[0]) * 0.5
	min_z = -float(size[1]) * 0.5
	max_z = float(size[1]) * 0.5
	if obs.has("bounds"):
		var b: Array = obs["bounds"]
		min_x = float(b[0])
		min_z = float(b[1])
		max_x = float(b[2])
		max_z = float(b[3])
	bounds = Rect2(min_x, min_z, max_x - min_x, max_z - min_z)
	_load_shapes(obs)
	_build_buckets()
	_fw = maxi(1, int(ceilf((max_x - min_x) / FINE)))
	_fh = maxi(1, int(ceilf((max_z - min_z) / FINE)))
	occ.resize(_fw * _fh)
	occ.fill(0)
	_raster_obstacles(0, 0, _fw - 1, _fh - 1)
	_raster_water(obs.get("water", []))
	var span := maxf(max_x - min_x, max_z - min_z)
	_cell = maxf(2.0, ceilf(span / 150.0))
	_cw = maxi(1, int(ceilf((max_x - min_x) / _cell)))
	_ch = maxi(1, int(ceilf((max_z - min_z) / _cell)))
	_blocked.resize(_cw * _ch)
	_refresh_blocked(0, 0, _cw - 1, _ch - 1)
	_f_key.clear()
	_f_goal.resize(0)
	_f_dist.clear()
	_f_ready.resize(0)
	_f_use.resize(0)
	_f_fixed.resize(0)
	_queue.clear()
	_job = -1
	version += 1

func _obstacles_of(map: Dictionary) -> Dictionary:
	var nav: Variant = map.get("nav", null)
	if nav is Dictionary and not (nav as Dictionary).is_empty():
		return nav          # explicit obstacle list in the map data (tests, hand made maps)
	return WorldObstacles.compute(map)

func _load_shapes(obs: Dictionary) -> void:
	circ.resize(0)
	sa.resize(0)
	sb.resize(0)
	sh.resize(0)
	_gates.clear()
	_breaks.clear()
	var cs: Array = obs.get("circles", [])
	circ.resize(cs.size())
	for i in cs.size():
		var c: Array = cs[i]
		circ[i] = Vector3(float(c[0]), float(c[1]), float(c[2]))
	c_on.resize(cs.size())
	c_on.fill(1)
	var ss: Array = obs.get("segments", [])
	sa.resize(ss.size())
	sb.resize(ss.size())
	sh.resize(ss.size())
	for i in ss.size():
		var s: Array = ss[i]
		sa[i] = Vector2(float(s[0]), float(s[1]))
		sb[i] = Vector2(float(s[2]), float(s[3]))
		sh[i] = float(s[4]) if s.size() > 4 else 0.3
	s_on.resize(ss.size())
	s_on.fill(1)
	var gt: Dictionary = obs.get("gates", {})
	for id in gt:
		var g: Variant = gt[id]
		_gates[str(id)] = _indices(g["segments"] if g is Dictionary and g.has("segments") else g)
	var bt: Dictionary = obs.get("breaks", {})
	for id in bt:
		_breaks[str(id)] = _indices(bt[id])

func _indices(v: Variant) -> PackedInt32Array:
	var out := PackedInt32Array()
	if v is Array:
		for x in v:
			out.append(int(x))
	return out

func _build_buckets() -> void:
	_bw = maxi(1, int(ceilf((max_x - min_x) / BUCKET)))
	_bh = maxi(1, int(ceilf((max_z - min_z) / BUCKET)))
	var counts := PackedInt32Array()
	counts.resize(_bw * _bh + 1)
	var nc := circ.size()
	for pass_no in 2:
		var fill := PackedInt32Array()
		if pass_no == 1:
			_bk_start = PackedInt32Array()
			_bk_start.resize(_bw * _bh + 1)
			var run := 0
			for b in _bw * _bh:
				_bk_start[b] = run
				run += counts[b]
			_bk_start[_bw * _bh] = run
			_bk_items.resize(run)
			fill.resize(_bw * _bh)
		for i in nc + sa.size():
			var lo := Vector2.ZERO
			var hi := Vector2.ZERO
			if i < nc:
				var c := circ[i]
				lo = Vector2(c.x - c.z, c.y - c.z)
				hi = Vector2(c.x + c.z, c.y + c.z)
			else:
				var k := i - nc
				var half := sh[k]
				lo = Vector2(minf(sa[k].x, sb[k].x) - half, minf(sa[k].y, sb[k].y) - half)
				hi = Vector2(maxf(sa[k].x, sb[k].x) + half, maxf(sa[k].y, sb[k].y) + half)
			var x0 := clampi(int(floorf((lo.x - PUSH_MARGIN - min_x) / BUCKET)), 0, _bw - 1)
			var x1 := clampi(int(floorf((hi.x + PUSH_MARGIN - min_x) / BUCKET)), 0, _bw - 1)
			var z0 := clampi(int(floorf((lo.y - PUSH_MARGIN - min_z) / BUCKET)), 0, _bh - 1)
			var z1 := clampi(int(floorf((hi.y + PUSH_MARGIN - min_z) / BUCKET)), 0, _bh - 1)
			for bz in range(z0, z1 + 1):
				for bx in range(x0, x1 + 1):
					var b := bx + bz * _bw
					if pass_no == 0:
						counts[b] += 1
					else:
						_bk_items[_bk_start[b] + fill[b]] = i
						fill[b] += 1

# ---- rasters ---------------------------------------------------------------------------------------

func _raster_obstacles(ix0: int, iz0: int, ix1: int, iz1: int) -> void:
	# Clears the OBS bit in the rectangle of fine cells and sets it again from the active shapes of the buckets.
	for iz in range(iz0, iz1 + 1):
		for ix in range(ix0, ix1 + 1):
			occ[ix + iz * _fw] &= ~OBS
	var nc := circ.size()
	var bx0 := clampi(int(floorf((min_x + ix0 * FINE - min_x) / BUCKET)), 0, _bw - 1)
	var bx1 := clampi(int(floorf(((ix1 + 1) * FINE) / BUCKET)), 0, _bw - 1)
	var bz0 := clampi(int(floorf((iz0 * FINE) / BUCKET)), 0, _bh - 1)
	var bz1 := clampi(int(floorf(((iz1 + 1) * FINE) / BUCKET)), 0, _bh - 1)
	var seen := {}
	for bz in range(bz0, bz1 + 1):
		for bx in range(bx0, bx1 + 1):
			var b := bx + bz * _bw
			for k in range(_bk_start[b], _bk_start[b + 1]):
				var it := _bk_items[k]
				if seen.has(it):
					continue
				seen[it] = true
				if it < nc:
					if c_on[it] == 0:
						continue
					var c := circ[it]
					_mark_circle(Vector2(c.x, c.y), c.z + OCC_CLEAR, ix0, iz0, ix1, iz1)
				else:
					var s := it - nc
					if s_on[s] == 0:
						continue
					_mark_capsule(sa[s], sb[s], sh[s] + OCC_CLEAR, ix0, iz0, ix1, iz1)

func _mark_circle(c: Vector2, r: float, ix0: int, iz0: int, ix1: int, iz1: int) -> void:
	var x0 := maxi(ix0, int(floorf((c.x - r - min_x) / FINE)))
	var x1 := mini(ix1, int(floorf((c.x + r - min_x) / FINE)))
	var z0 := maxi(iz0, int(floorf((c.y - r - min_z) / FINE)))
	var z1 := mini(iz1, int(floorf((c.y + r - min_z) / FINE)))
	var r2 := r * r
	for iz in range(z0, z1 + 1):
		var pz := min_z + (iz + 0.5) * FINE - c.y
		for ix in range(x0, x1 + 1):
			var px := min_x + (ix + 0.5) * FINE - c.x
			if px * px + pz * pz < r2:
				occ[ix + iz * _fw] |= OBS

func _mark_capsule(a: Vector2, b: Vector2, r: float, ix0: int, iz0: int, ix1: int, iz1: int) -> void:
	var x0 := maxi(ix0, int(floorf((minf(a.x, b.x) - r - min_x) / FINE)))
	var x1 := mini(ix1, int(floorf((maxf(a.x, b.x) + r - min_x) / FINE)))
	var z0 := maxi(iz0, int(floorf((minf(a.y, b.y) - r - min_z) / FINE)))
	var z1 := mini(iz1, int(floorf((maxf(a.y, b.y) + r - min_z) / FINE)))
	var r2 := r * r
	var ab := b - a
	var l2 := maxf(ab.length_squared(), 0.000001)
	for iz in range(z0, z1 + 1):
		var pz := min_z + (iz + 0.5) * FINE
		for ix in range(x0, x1 + 1):
			var p := Vector2(min_x + (ix + 0.5) * FINE, pz)
			var t := clampf((p - a).dot(ab) / l2, 0.0, 1.0)
			if (a + ab * t).distance_squared_to(p) < r2:
				occ[ix + iz * _fw] |= OBS

func _raster_water(water: Array) -> void:
	var ways: Array = []
	for w in water:
		var wd: Dictionary = w
		var poly: Array = wd.get("poly", [])
		var bit := SLOW if bool(wd.get("shallow", false)) else WAT
		if poly.size() >= 3:
			_fill_poly(poly, bit)
		for way in wd.get("ways", []):
			ways.append(way)
	# Crossings (bridges, fords, decks) re-open the water.
	for way in ways:
		var wy: Array = way
		var a := Vector2(float(wy[0]), float(wy[1]))
		var b := Vector2(float(wy[2]), float(wy[3]))
		var hw := float(wy[4])
		var x0 := maxi(0, int(floorf((minf(a.x, b.x) - hw - min_x) / FINE)))
		var x1 := mini(_fw - 1, int(floorf((maxf(a.x, b.x) + hw - min_x) / FINE)))
		var z0 := maxi(0, int(floorf((minf(a.y, b.y) - hw - min_z) / FINE)))
		var z1 := mini(_fh - 1, int(floorf((maxf(a.y, b.y) + hw - min_z) / FINE)))
		var ab := b - a
		var l2 := maxf(ab.length_squared(), 0.000001)
		for iz in range(z0, z1 + 1):
			for ix in range(x0, x1 + 1):
				var p := Vector2(min_x + (ix + 0.5) * FINE, min_z + (iz + 0.5) * FINE)
				var t := clampf((p - a).dot(ab) / l2, 0.0, 1.0)
				if (a + ab * t).distance_squared_to(p) <= hw * hw:
					occ[ix + iz * _fw] &= ~(WAT | SLOW)

func _fill_poly(poly: Array, bit: int) -> void:
	var n := poly.size()
	var xs := PackedFloat32Array()
	for iz in _fh:
		var z := min_z + (iz + 0.5) * FINE
		xs.resize(0)
		for i in n:
			var p: Array = poly[i]
			var q: Array = poly[(i + 1) % n]
			var z0 := float(p[1])
			var z1 := float(q[1])
			if (z0 <= z and z1 > z) or (z1 <= z and z0 > z):
				xs.append(float(p[0]) + (z - z0) / (z1 - z0) * (float(q[0]) - float(p[0])))
		if xs.size() < 2:
			continue
		xs.sort()
		var k := 0
		while k + 1 < xs.size():
			var ix0 := maxi(0, int(ceilf((xs[k] - min_x) / FINE - 0.5)))
			var ix1 := mini(_fw - 1, int(floorf((xs[k + 1] - min_x) / FINE - 0.5)))
			for ix in range(ix0, ix1 + 1):
				occ[ix + iz * _fw] |= bit
			k += 2

func _refresh_blocked(cx0: int, cz0: int, cx1: int, cz1: int) -> void:
	for cz in range(cz0, cz1 + 1):
		for cx in range(cx0, cx1 + 1):
			var p := Vector2(min_x + (cx + 0.5) * _cell, min_z + (cz + 0.5) * _cell)
			_blocked[cx + cz * _cw] = 1 if _flow_blocked(p) else 0

func _flow_blocked(p: Vector2) -> bool:
	if p.x < min_x or p.x > max_x or p.y < min_z or p.y > max_z:
		return true
	var o := _occ_at(p)
	if (o & (OBS | WAT)) != 0:
		return true
	return not _clear_exact(p, FLOW_BLOCK_CLEAR)

# ---- queries ---------------------------------------------------------------------------------------

func _occ_at(p: Vector2) -> int:
	var ix := int(floorf((p.x - min_x) / FINE))
	var iz := int(floorf((p.y - min_z) / FINE))
	if ix < 0 or iz < 0 or ix >= _fw or iz >= _fh:
		return OBS
	return occ[ix + iz * _fw]

func _bucket_of(p: Vector2) -> int:
	return clampi(int((p.x - min_x) / BUCKET), 0, _bw - 1) + clampi(int((p.y - min_z) / BUCKET), 0, _bh - 1) * _bw

func _clear_exact(p: Vector2, r: float) -> bool:
	var b := _bucket_of(p)
	var nc := circ.size()
	for k in range(_bk_start[b], _bk_start[b + 1]):
		var it := _bk_items[k]
		if it < nc:
			if c_on[it] == 0:
				continue
			var c := circ[it]
			var rr := c.z + r
			var dx := p.x - c.x
			var dz := p.y - c.y
			if dx * dx + dz * dz < rr * rr:
				return false
		else:
			var s := it - nc
			if s_on[s] == 0:
				continue
			var ab := sb[s] - sa[s]
			var t := clampf((p - sa[s]).dot(ab) / maxf(ab.length_squared(), 0.000001), 0.0, 1.0)
			var rr2 := sh[s] + r
			if (sa[s] + ab * t).distance_squared_to(p) < rr2 * rr2:
				return false
	return true

## True when a body of this radius can stand at p (inside the map, away from obstacles and water).
func is_free(p: Vector2, radius: float) -> bool:
	if p.x < min_x + radius or p.x > max_x - radius or p.y < min_z + radius or p.y > max_z - radius:
		return false
	if (_occ_at(p) & WAT) != 0:
		return false
	return _clear_exact(p, radius)

func is_water(p: Vector2) -> bool:
	return (_occ_at(p) & WAT) != 0

## Speed factor on this ground: shallow water is slow.
func speed_at(p: Vector2) -> float:
	return WATER_SPEED if (_occ_at(p) & SLOW) != 0 else 1.0

## Keeps a body of this radius inside the map, out of obstacles and out of deep water.
func clamp_pos(p: Vector2, radius: float) -> Vector2:
	var q := Vector2(clampf(p.x, min_x + radius, max_x - radius), clampf(p.y, min_z + radius, max_z - radius))
	var b := _bucket_of(q)
	var nc := circ.size()
	for k in range(_bk_start[b], _bk_start[b + 1]):
		var it := _bk_items[k]
		if it < nc:
			if c_on[it] == 0:
				continue
			var c := circ[it]
			var rr := c.z + radius
			var dx := q.x - c.x
			var dz := q.y - c.y
			var d2 := dx * dx + dz * dz
			if d2 < rr * rr:
				var d := sqrt(d2)
				if d > 0.0001:
					q += Vector2(dx, dz) * ((rr - d) / d)
				else:
					q.x += rr
		else:
			var s := it - nc
			if s_on[s] == 0:
				continue
			var ab := sb[s] - sa[s]
			var t := clampf((q - sa[s]).dot(ab) / maxf(ab.length_squared(), 0.000001), 0.0, 1.0)
			var cp := sa[s] + ab * t
			var rr2 := sh[s] + radius
			var off := q - cp
			var d2s := off.length_squared()
			if d2s < rr2 * rr2:
				var ds := sqrt(d2s)
				if ds > 0.0001:
					q = cp + off * (rr2 / ds)
				else:
					var nrm := ab.orthogonal().normalized() if ab.length_squared() > 0.0001 else Vector2.RIGHT
					q = cp + nrm * rr2
	if (_occ_at(q) & WAT) != 0:
		q = _out_of_water(q)
	return q

func _out_of_water(p: Vector2) -> Vector2:
	var ix := clampi(int(floorf((p.x - min_x) / FINE)), 0, _fw - 1)
	var iz := clampi(int(floorf((p.y - min_z) / FINE)), 0, _fh - 1)
	var best := p
	var best_d := INF_COST
	for ring in range(1, 28):
		for dz in range(-ring, ring + 1):
			for dx in range(-ring, ring + 1):
				if maxi(absi(dx), absi(dz)) != ring:
					continue
				var jx := ix + dx
				var jz := iz + dz
				if jx < 0 or jz < 0 or jx >= _fw or jz >= _fh:
					continue
				if (occ[jx + jz * _fw] & (WAT | OBS)) != 0:
					continue
				var c := Vector2(min_x + (jx + 0.5) * FINE, min_z + (jz + 0.5) * FINE)
				var d := c.distance_squared_to(p)
				if d < best_d:
					best_d = d
					best = c
		if best_d < INF_COST:
			return best
	return p

## Nearest standing place: p itself when it is free, else the closest free fine cell centre.
func nearest_free(p: Vector2, radius: float) -> Vector2:
	var q := clamp_pos(p, radius)
	if is_free(q, radius):
		return q
	var ix := clampi(int(floorf((q.x - min_x) / FINE)), 0, _fw - 1)
	var iz := clampi(int(floorf((q.y - min_z) / FINE)), 0, _fh - 1)
	for ring in range(1, 16):
		var best := q
		var best_d := INF_COST
		for dz in range(-ring, ring + 1):
			for dx in range(-ring, ring + 1):
				if maxi(absi(dx), absi(dz)) != ring:
					continue
				var c := Vector2(min_x + (ix + dx + 0.5) * FINE, min_z + (iz + dz + 0.5) * FINE)
				if is_free(c, radius):
					var d := c.distance_squared_to(q)
					if d < best_d:
						best_d = d
						best = c
		if best_d < INF_COST:
			return best
	return q

## A free random place in a ring around c. Falls back to the nearest free place.
func random_free(rng: RandomNumberGenerator, c: Vector2, r_min: float, r_max: float, radius := 0.5) -> Vector2:
	for k in 10:
		var a := rng.randf() * TAU
		var d := lerpf(r_min, r_max, sqrt(rng.randf()))
		var p := c + Vector2(cos(a), sin(a)) * d
		if is_free(p, radius):
			return p
	var a2 := rng.randf() * TAU
	return nearest_free(c + Vector2(cos(a2), sin(a2)) * lerpf(r_min, r_max, rng.randf()), radius)

## True when nothing blocks the straight way from a to b (1 m raster, about 0.75 m steps).
func line_clear(a: Vector2, b: Vector2) -> bool:
	var d := b - a
	var l := d.length()
	if l < 1.5:
		return true
	var n := int(l / 0.75)
	var step := d / float(n + 1)
	var p := a
	for i in n:
		p += step
		if (_occ_at(p) & (OBS | WAT)) != 0:
			return false
	return true

## Distance to the nearest map edge, used to keep spawns and routes inside.
func edge_dist(p: Vector2) -> float:
	return minf(minf(p.x - min_x, max_x - p.x), minf(p.y - min_z, max_z - p.y))

# ---- gates and breaks --------------------------------------------------------------------------------

func set_gate(id: String, open: bool) -> void:
	if _gates.has(id):
		_set_segments(_gates[id], not open)

func set_break(id: String) -> void:
	if _breaks.has(id):
		_set_segments(_breaks[id], false)

func disable_segments(idx: Array) -> void:
	_set_segments(_indices(idx), false)

func _set_segments(idx: PackedInt32Array, on: bool) -> void:
	var lo_x := 1.0e9
	var lo_z := 1.0e9
	var hi_x := -1.0e9
	var hi_z := -1.0e9
	for i in idx:
		if i < 0 or i >= sa.size():
			continue
		s_on[i] = 1 if on else 0
		var half := sh[i] + OCC_CLEAR + _cell
		lo_x = minf(lo_x, minf(sa[i].x, sb[i].x) - half)
		hi_x = maxf(hi_x, maxf(sa[i].x, sb[i].x) + half)
		lo_z = minf(lo_z, minf(sa[i].y, sb[i].y) - half)
		hi_z = maxf(hi_z, maxf(sa[i].y, sb[i].y) + half)
	if lo_x > hi_x:
		return
	var ix0 := clampi(int(floorf((lo_x - min_x) / FINE)), 0, _fw - 1)
	var ix1 := clampi(int(floorf((hi_x - min_x) / FINE)), 0, _fw - 1)
	var iz0 := clampi(int(floorf((lo_z - min_z) / FINE)), 0, _fh - 1)
	var iz1 := clampi(int(floorf((hi_z - min_z) / FINE)), 0, _fh - 1)
	_raster_obstacles(ix0, iz0, ix1, iz1)
	_refresh_blocked(clampi(int(floorf((lo_x - min_x) / _cell)), 0, _cw - 1), clampi(int(floorf((lo_z - min_z) / _cell)), 0, _ch - 1),
		clampi(int(floorf((hi_x - min_x) / _cell)), 0, _cw - 1), clampi(int(floorf((hi_z - min_z) / _cell)), 0, _ch - 1))
	version += 1
	for k in _f_key.size():
		if _f_ready[k] == 1:
			_enqueue(k)

# ---- flow fields -----------------------------------------------------------------------------------

func _cell_of(p: Vector2) -> int:
	return clampi(int((p.x - min_x) / _cell), 0, _cw - 1) + clampi(int((p.y - min_z) / _cell), 0, _ch - 1) * _cw

func _centre_of(c: int) -> Vector2:
	return Vector2(min_x + ((c % _cw) + 0.5) * _cell, min_z + (floorf(c / float(_cw)) + 0.5) * _cell)

func _enqueue(k: int) -> void:
	if not _queue.has(k) and k != _job:
		_queue.append(k)

func _field_index(key: String) -> int:
	for k in _f_key.size():
		if _f_key[k] == key:
			return k
	return -1

func _new_field(key: String, goal: Vector2, fixed: bool) -> int:
	var k := _f_key.size()
	_f_key.append(key)
	_f_goal.append(goal)
	_f_dist.append(PackedFloat32Array())
	_f_ready.append(0)
	_f_use.append(_stamp)
	_f_fixed.append(1 if fixed else 0)
	_enqueue(k)
	return k

func _oldest_ephemeral() -> int:
	var best := -1
	var best_use := 1 << 30
	for k in _f_key.size():
		if _f_fixed[k] == 0 and _f_use[k] < best_use and k != _job:
			best_use = _f_use[k]
			best = k
	if best < 0:
		best = 0
	_queue.erase(best)
	return best

## A long-lived goal such as a base or a rally point. Returns the field index (use with field_dir).
func register_goal(id: String, pos: Vector2) -> int:
	var key := "g:" + id
	var k := _field_index(key)
	if k >= 0:
		if _f_goal[k].distance_to(pos) > 3.0:
			_f_goal[k] = pos
			_enqueue(k)
		return k
	return _new_field(key, pos, true)

## A field for a moving goal (the player). A ready field within 3 m of the goal is reused; while the new one is built the
## nearest ready field within 14 m answers, so soldiers keep going. At most 6 such fields live.
func field_for(goal: Vector2) -> int:
	_stamp += 1
	var near_ready := -1
	var near_d := 14.0
	var building := -1
	for k in _f_key.size():
		var d := _f_goal[k].distance_to(goal)
		if d < 3.0:
			_f_use[k] = _stamp
			if _f_ready[k] == 1:
				return k
			building = k
		elif _f_ready[k] == 1 and d < near_d:
			near_d = d
			near_ready = k
	if building < 0:
		var eph := 0
		for j in _f_key.size():
			if _f_fixed[j] == 0:
				eph += 1
		var key := "e:%d" % _stamp
		if eph >= MAX_EPHEMERAL:
			var o := _oldest_ephemeral()
			_f_key[o] = key
			_f_goal[o] = goal
			_f_ready[o] = 0
			_f_dist[o] = PackedFloat32Array()
			_f_use[o] = _stamp
			_enqueue(o)
			building = o
		else:
			building = _new_field(key, goal, false)
	return near_ready if near_ready >= 0 else building

func field_ready(k: int) -> bool:
	return k >= 0 and k < _f_ready.size() and _f_ready[k] == 1

## Advances the field job by about `budget` cells. Call every frame (CrowdSim does).
func pump(budget := 350) -> void:
	if _job < 0:
		while not _queue.is_empty():
			var k: int = _queue.pop_front()
			if k < _f_key.size():
				_start_job(k)
				break
	if _job < 0:
		return
	var dist := _job_dist
	var cw := _cw
	var ch := _ch
	var left := budget
	while left > 0 and _jpending > 0:
		var bi := _jcur & 7
		var bucket := _jb[bi]
		var head := _jhead[bi]
		if head >= bucket.size():
			bucket.resize(0)
			_jhead[bi] = 0
			_jcur += 1
			continue
		var c := bucket[head]
		_jhead[bi] = head + 1
		_jpending -= 1
		if dist[c] != float(_jcur):
			continue
		left -= 1
		var cx := c % cw
		var cz := int(c / float(cw))
		for dz in range(-1, 2):
			var nz := cz + dz
			if nz < 0 or nz >= ch:
				continue
			for dx in range(-1, 2):
				if dx == 0 and dz == 0:
					continue
				var nx := cx + dx
				if nx < 0 or nx >= cw:
					continue
				var n := nx + nz * cw
				if _blocked[n] == 1:
					continue
				var w := COST_STRAIGHT
				if dx != 0 and dz != 0:
					if _blocked[cx + dx + cz * cw] == 1 or _blocked[cx + (cz + dz) * cw] == 1:
						continue
					w = COST_DIAG
				var nd := float(_jcur + w)
				if nd < dist[n]:
					dist[n] = nd
					_jb[(_jcur + w) & 7].append(n)
					_jpending += 1
	if _jpending <= 0:
		_f_dist[_job] = _job_dist
		_f_ready[_job] = 1
		_job = -1

func _start_job(k: int) -> void:
	_job = k
	_job_dist = PackedFloat32Array()
	_job_dist.resize(_cw * _ch)
	_job_dist.fill(INF_COST)
	for i in 8:
		_jb[i].resize(0)
		_jhead[i] = 0
	var g := _cell_of(_f_goal[k])
	if _blocked[g] == 1:
		g = _nearest_open_cell(g)
	_job_dist[g] = 0.0
	_jb[0].append(g)
	_jpending = 1
	_jcur = 0

func _nearest_open_cell(c: int) -> int:
	var cx := c % _cw
	var cz := int(c / float(_cw))
	for ring in range(1, 20):
		for dz in range(-ring, ring + 1):
			for dx in range(-ring, ring + 1):
				if maxi(absi(dx), absi(dz)) != ring:
					continue
				var nx := cx + dx
				var nz := cz + dz
				if nx >= 0 and nz >= 0 and nx < _cw and nz < _ch and _blocked[nx + nz * _cw] == 0:
					return nx + nz * _cw
	return c

## Unit direction that leads from p toward the goal of field k. Zero when the field is not ready or p is at the goal.
func field_dir(k: int, p: Vector2) -> Vector2:
	if k < 0 or k >= _f_ready.size() or _f_ready[k] == 0:
		return Vector2.ZERO
	var dist: PackedFloat32Array = _f_dist[k]
	var cx := clampi(int((p.x - min_x) / _cell), 0, _cw - 1)
	var cz := clampi(int((p.y - min_z) / _cell), 0, _ch - 1)
	var here := dist[cx + cz * _cw]
	var best := Vector2.ZERO
	var base := here
	if here >= INF_COST:
		base = 1.0e8
	var best_v := Vector2.ZERO
	var best_d := base
	var cands: Array[Vector3] = []
	for dz in range(-1, 2):
		var nz := cz + dz
		if nz < 0 or nz >= _ch:
			continue
		for dx in range(-1, 2):
			if dx == 0 and dz == 0:
				continue
			var nx := cx + dx
			if nx < 0 or nx >= _cw:
				continue
			var n := nx + nz * _cw
			if _blocked[n] == 1:
				continue
			if dx != 0 and dz != 0 and here < INF_COST:
				if _blocked[cx + dx + cz * _cw] == 1 or _blocked[cx + (cz + dz) * _cw] == 1:
					continue
			var d := dist[n]
			if d < base:
				var v := Vector2(dx, dz).normalized()
				var drop := base - d
				cands.append(Vector3(v.x, v.y, drop))
				if d < best_d:
					best_d = d
					best_v = v
	if cands.is_empty():
		return Vector2.ZERO
	# Only blend neighbors that agree with the steepest open step so opposing routes
	# around a wall (north vs south saddle point) never cancel into the wall face.
	var sum := Vector2.ZERO
	for c in cands:
		var cv := Vector2(c.x, c.y)
		if cv.dot(best_v) > 0.0:
			sum += cv * c.z
	best = sum if sum.length_squared() > 0.0001 else best_v
	if best.length_squared() < 0.0001:
		return Vector2.ZERO
	return best.normalized()

## Straight when nothing blocks the way, else along the flow field of the goal. Builds the field in the background.
func dir_to(from: Vector2, goal: Vector2) -> Vector2:
	var d := goal - from
	var l := d.length()
	if l < 0.001:
		return Vector2.ZERO
	if l < 4.0 or line_clear(from, goal):
		return d / l
	var k := field_for(goal)
	var fd := field_dir(k, from)
	return fd if fd != Vector2.ZERO else d / l

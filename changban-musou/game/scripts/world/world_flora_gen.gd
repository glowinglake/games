class_name WorldFloraGen
extends RefCounted
## Pure mesh generators of the flora kit (trees, bamboo, bushes, rock spires, rock blobs). No scene access: every function returns
## vertex arrays in the Mesh.ARRAY_MAX layout, so the same code runs in the engine (kit_flora.gd) and in tools/world/flora_view.py.
## Local frame: y up, the tree stands on y = 0, one unit = 1 metre at scale 1.
## Vertex colours of LEAF cards: R = sway weight (0 at the branch .. 1 at the free end), G = card random, B = crown shade (0 inside .. 1 outside),
## A = snow cap weight. Vertex colours of BARK: R = 0, G = random, B = ember weight (glowing cracks), A = ambient occlusion.
## Card UV: x across the width, y = vb at the base and vt at the free end of the card.
## Winding: front faces are clockwise (Godot), the same rule as the Blender kits.

const UP := Vector3(0.0, 1.0, 0.0)
## Number of different shapes per tree type (the kit picks one from the seed).
const VARIANTS := 8


class Mb:
	var v := PackedVector3Array()
	var n := PackedVector3Array()
	var uv := PackedVector2Array()
	var c := PackedColorArray()
	var i := PackedInt32Array()

	func vert(p: Vector3, nm: Vector3, u: Vector2, col: Color) -> int:
		v.append(p)
		n.append(nm)
		uv.append(u)
		c.append(col)
		return v.size() - 1

	func tri(a: int, b: int, d: int) -> void:
		i.append(a)
		i.append(b)
		i.append(d)

	func tri_count() -> int:
		return int(float(i.size()) / 3.0)

	func arrays() -> Array:
		var arr := []
		arr.resize(Mesh.ARRAY_MAX)
		if v.size() == 0:
			return arr
		arr[Mesh.ARRAY_VERTEX] = v
		arr[Mesh.ARRAY_NORMAL] = n
		arr[Mesh.ARRAY_TEX_UV] = uv
		arr[Mesh.ARRAY_COLOR] = c
		arr[Mesh.ARRAY_INDEX] = i
		return arr


static func seed_of(kind: String, variant: int) -> int:
	var h := 7
	for k in kind.length():
		h = (h * 31 + kind.unicode_at(k)) % 1000003
	return h * 131 + variant * 7919 + 17


static func _perp(t: Vector3) -> Vector3:
	var a := Vector3(1.0, 0.0, 0.0)
	if absf(t.x) > 0.8:
		a = Vector3(0.0, 0.0, 1.0)
	return t.cross(a).normalized()


static func _unit(rng: RandomNumberGenerator) -> Vector3:
	var v := Vector3(rng.randf_range(-1.0, 1.0), rng.randf_range(-1.0, 1.0), rng.randf_range(-1.0, 1.0))
	if v.length() < 0.05:
		return UP
	return v.normalized()


# ====================================================================================== primitives

## Tapering tube along a polyline. radii has one entry per point. Outward normals, UV in metres (u around, v along).
static func tube(mb: Mb, pts: PackedVector3Array, radii: PackedFloat32Array, sides: int, rnd: float, ao0: float, ao1: float, ember: float, cap: bool) -> void:
	var m := pts.size()
	if m < 2 or radii.size() < m:
		return
	var base := mb.v.size()
	var u_ref := _perp((pts[1] - pts[0]).normalized())
	var run := 0.0
	var circ := TAU * maxf(radii[0], 0.03)
	for k in m:
		var t := Vector3.ZERO
		if k == 0:
			t = pts[1] - pts[0]
		elif k == m - 1:
			t = pts[k] - pts[k - 1]
		else:
			t = pts[k + 1] - pts[k - 1]
		t = t.normalized()
		u_ref = (u_ref - t * u_ref.dot(t)).normalized()
		var w_ref := t.cross(u_ref)
		if k > 0:
			run += pts[k].distance_to(pts[k - 1])
		var ao := lerpf(ao0, ao1, float(k) / float(m - 1))
		for s in sides + 1:
			var a := TAU * float(s) / float(sides)
			var nrm := u_ref * cos(a) + w_ref * sin(a)
			mb.vert(pts[k] + nrm * radii[k], nrm, Vector2(float(s) / float(sides) * circ, run), Color(0.0, rnd, ember, ao))
	var ring := sides + 1
	for k in m - 1:
		for s in sides:
			var a := base + k * ring + s
			var b := a + 1
			var c := a + ring
			var d := c + 1
			mb.tri(a, c, b)
			mb.tri(b, c, d)
	if cap:
		var top := m - 1
		var tp := pts[top]
		var tn := (pts[top] - pts[top - 1]).normalized()
		var ci := mb.vert(tp + tn * (radii[top] * 0.15), tn, Vector2(0.5, run), Color(0.0, rnd, ember, ao1))
		for s in sides:
			mb.tri(base + top * ring + s + 1, base + top * ring + s, ci)


## One strip card: from point a along unit direction d, width axis s_in (any perpendicular, flipped so that the front face looks up),
## length l, width w, droop = sag of the free end in metres, rows segments. Normals blend the face normal with the direction away from the crown centre.
static func card(mb: Mb, a: Vector3, d: Vector3, s_in: Vector3, l: float, w: float, droop: float, rows: int, centre: Vector3, bias: float, sh0: float, sh1: float, rnd: float, sw0: float, sw1: float, vb: float, vt: float) -> void:
	var s := s_in
	var fn := d.cross(s)
	if fn.y < 0.0:
		s = -s
		fn = -fn
	fn = fn.normalized()
	var base := mb.v.size()
	for r in rows + 1:
		var t := float(r) / float(rows)
		var p := a + d * (l * t) + Vector3(0.0, -droop * t * t, 0.0)
		var out := p - centre
		var nrm := fn
		if out.length() > 0.01:
			nrm = (fn * (1.0 - bias) + out.normalized() * bias).normalized()
		var col := Color(lerpf(sw0, sw1, t), rnd, lerpf(sh0, sh1, t), lerpf(1.0, 0.3, t))
		var uvy := lerpf(vb, vt, t)
		mb.vert(p - s * (w * 0.5), nrm, Vector2(0.0, uvy), col)
		mb.vert(p + s * (w * 0.5), nrm, Vector2(1.0, uvy), col)
	for r in rows:
		var k := base + r * 2
		mb.tri(k, k + 1, k + 2)
		mb.tri(k + 1, k + 3, k + 2)


## Square plate with a random orientation around a point (crowns of broadleaf, maple, bushes).
static func plate(mb: Mb, rng: RandomNumberGenerator, pos: Vector3, size: float, centre: Vector3, out_bias: float, shade: float, sway: float) -> void:
	var outward := (pos - centre)
	var n := _unit(rng) * 0.65 + UP * 0.12
	if outward.length() > 0.01:
		n += outward.normalized() * out_bias
	n = n.normalized()
	var d := _perp(n)
	var s := n.cross(d)
	var ang := rng.randf() * TAU
	var d2 := d * cos(ang) + s * sin(ang)
	var s2 := n.cross(d2)
	card(mb, pos - d2 * (size * 0.5), d2, s2, size, size, 0.0, 1, centre, 0.8, shade, shade, rng.randf(), sway, sway, 1.0, 0.0)


static func _result(bark: Mb, leaf: Mb, height: float, crown: float, trunk_r: float) -> Dictionary:
	return {"bark": bark.arrays(), "leaf": leaf.arrays(), "height": height, "crown": crown, "trunk_r": trunk_r, "tris": bark.tri_count() + leaf.tri_count()}


# ====================================================================================== trees

## Returns {"bark": arrays, "leaf": arrays, "height", "crown" (radius), "trunk_r", "tris"}. kind: pine pine_snow fir cypress broadleaf maple willow bamboo dead burnt bush.
## lod 0 = near (about 300 to 800 triangles), 1 = mid, 2 = far.
static func tree(kind: String, variant: int, lod: int) -> Dictionary:
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_of(kind, variant)
	var lo := clampi(lod, 0, 2)
	match kind:
		"pine", "pine_snow":
			return _conifer(rng, lo, false)
		"fir":
			return _conifer(rng, lo, true)
		"cypress":
			return _cypress(rng, lo)
		"broadleaf":
			return _crown(rng, lo, false)
		"maple":
			return _crown(rng, lo, true)
		"willow":
			return _willow(rng, lo)
		"bamboo":
			return _bamboo(rng, lo)
		"dead":
			return _dead(rng, lo, false)
		"burnt":
			return _dead(rng, lo, true)
		"bush":
			return _bush(rng, lo)
	return {}


static func _conifer(rng: RandomNumberGenerator, lod: int, fir: bool) -> Dictionary:
	var h := rng.randf_range(8.0, 10.5) if fir else rng.randf_range(9.5, 13.5)
	var rmax := rng.randf_range(1.8, 2.3) if fir else rng.randf_range(2.3, 3.0)
	var lean := Vector3(rng.randf_range(-1.0, 1.0), 0.0, rng.randf_range(-1.0, 1.0)) * (h * 0.012)
	var r0 := h * (0.028 if fir else 0.03)
	var tiers := 9
	if fir:
		tiers = 12
	if lod == 1:
		tiers = 8 if not fir else 10
	elif lod == 2:
		tiers = 5 if not fir else 6
	var bark := Mb.new()
	var leaf := Mb.new()
	var pts := PackedVector3Array()
	var radii := PackedFloat32Array()
	pts.append(Vector3(0.0, -0.15, 0.0))
	radii.append(r0 * 1.3)
	for k in 6:
		var t := float(k) / 5.0
		pts.append(lean * (t * t) + Vector3(0.0, h * t, 0.0))
		radii.append(r0 * (1.0 - 0.9 * pow(t, 0.85)) + 0.025)
	tube(bark, pts, radii, 7 if lod == 0 else (5 if lod == 1 else 4), rng.randf(), 0.45, 1.0, 0.0, true)
	var centre := Vector3(0.0, h * 0.42, 0.0)
	if lod == 2:
		_skirts(leaf, h, rmax, lean, rng)
		return _result(bark, leaf, h, rmax, r0)
	var y0 := 1.4 if fir else 2.2
	var rows := 2 if lod == 0 else 1
	for i in tiers:
		var u := float(i) / float(maxi(tiers - 1, 1))
		var y := lerpf(y0, h * 0.93, pow(u, 0.9))
		var rad := rmax * pow(1.0 - u, 0.85) + 0.3
		var cnt_f := lerpf(11.0, 5.0, u)
		if lod == 1:
			cnt_f *= 1.15
		elif lod == 2:
			cnt_f *= 0.6
		var cnt := maxi(3, int(round(cnt_f)))
		var phi := lerpf(-0.45, 0.35, u) if fir else lerpf(-0.30, 0.45, u)
		var off := rng.randf() * TAU
		var tp := lean * ((y / h) * (y / h)) + Vector3(0.0, y, 0.0)
		for k in cnt:
			var a := off + TAU * (float(k) + rng.randf_range(-0.25, 0.25)) / float(cnt)
			var ph := phi + rng.randf_range(-0.12, 0.12)
			var dh := Vector3(cos(a), 0.0, sin(a))
			var d := (dh * cos(ph) + UP * sin(ph)).normalized()
			var l := rad * rng.randf_range(0.85, 1.1)
			var w := clampf(l * 0.95, 0.8, 2.4) * (1.0 if lod == 0 else (1.6 if lod == 1 else 2.0))
			var s := UP.cross(d).normalized()
			var nrm := d.cross(s)
			var ncard := 2 if lod == 0 else 1
			for q in ncard:
				var roll := rng.randf_range(-0.7, 0.7)
				if lod == 0:
					roll = rng.randf_range(0.45, 0.7) * (1.0 if q == 0 else -1.0)
				var sr := s * cos(roll) + nrm * sin(roll)
				card(leaf, tp + dh * 0.15, d, sr, l, w, l * 0.18, rows, centre, 0.55, 0.28 + 0.25 * u, 0.85 + 0.15 * u, rng.randf(), 0.0, 1.0, 1.0, 0.0)
	var top := lean + Vector3(0.0, h * 0.9, 0.0)
	for q in 3:
		var a := TAU * float(q) / 3.0 + rng.randf()
		card(leaf, top, UP, Vector3(cos(a), 0.0, sin(a)), 1.7 if fir else 1.5, 0.85, 0.0, 1, centre, 0.2, 0.6, 1.0, rng.randf(), 0.0, 0.6, 1.0, 0.0)
	return _result(bark, leaf, h, rmax, r0)


## Far level of detail of a conifer: four nested open cones, the dense middle of the needle card mapped on each facet (a filled silhouette).
static func _skirts(mb: Mb, h: float, rmax: float, lean: Vector3, rng: RandomNumberGenerator) -> void:
	var sides := 8
	var apex_y := [1.0, 0.82, 0.62, 0.42]
	var base_y := [0.68, 0.5, 0.3, 0.1]
	var rad_k := [0.38, 0.66, 0.9, 1.05]
	var off := rng.randf() * TAU
	for k in 4:
		var ay: float = float(apex_y[k]) * h
		var by: float = maxf(float(base_y[k]) * h, 1.0)
		var rr: float = rmax * float(rad_k[k])
		var ap := lean * ((ay / h) * (ay / h)) + Vector3(0.0, ay, 0.0)
		var sh := lerpf(0.45, 0.9, float(k) / 3.0)
		for sg in sides:
			var a0 := off + TAU * float(sg) / float(sides)
			var a1 := off + TAU * float(sg + 1) / float(sides)
			var d0 := Vector3(cos(a0), 0.0, sin(a0))
			var d1 := Vector3(cos(a1), 0.0, sin(a1))
			var b0 := lean * ((by / h) * (by / h)) + Vector3(d0.x * rr, by, d0.z * rr)
			var b1 := lean * ((by / h) * (by / h)) + Vector3(d1.x * rr, by, d1.z * rr)
			var n0 := (d0 * 0.8 + UP * 0.45).normalized()
			var n1 := (d1 * 0.8 + UP * 0.45).normalized()
			var rnd := rng.randf()
			var q := mb.vert(ap, n0, Vector2(0.25, 0.97), Color(0.3, rnd, sh * 0.7, 1.0))
			mb.vert(ap, n1, Vector2(0.75, 0.97), Color(0.3, rnd, sh * 0.7, 1.0))
			mb.vert(b0, n0, Vector2(0.1, 0.28), Color(1.0, rnd, sh, 0.6))
			mb.vert(b1, n1, Vector2(0.9, 0.28), Color(1.0, rnd, sh, 0.6))
			mb.tri(q, q + 2, q + 1)
			mb.tri(q + 1, q + 2, q + 3)


static func _cypress(rng: RandomNumberGenerator, lod: int) -> Dictionary:
	var h := rng.randf_range(8.5, 12.5)
	var rc := rng.randf_range(0.95, 1.35)
	var lean := Vector3(rng.randf_range(-1.0, 1.0), 0.0, rng.randf_range(-1.0, 1.0)) * (h * 0.008)
	var r0 := h * 0.022
	var tiers := 15
	if lod == 1:
		tiers = 9
	elif lod == 2:
		tiers = 5
	var bark := Mb.new()
	var leaf := Mb.new()
	var pts := PackedVector3Array()
	var radii := PackedFloat32Array()
	pts.append(Vector3(0.0, -0.15, 0.0))
	radii.append(r0 * 1.3)
	for k in 4:
		var t := float(k) / 3.0
		pts.append(lean * (t * t) + Vector3(0.0, h * 0.6 * t, 0.0))
		radii.append(r0 * (1.0 - 0.7 * t))
	tube(bark, pts, radii, 6 if lod == 0 else 4, rng.randf(), 0.45, 1.0, 0.0, true)
	var centre := Vector3(0.0, h * 0.45, 0.0)
	var cnt := 5 if lod == 0 else (4 if lod == 1 else 3)
	for i in tiers:
		var u := float(i) / float(maxi(tiers - 1, 1))
		var y := lerpf(0.5, h * 0.97, u)
		var prof := pow(sin(PI * pow(u, 0.75)), 0.8) * (1.0 - 0.3 * u)
		var rad := rc * (0.25 + 0.75 * prof)
		var tp := lean * ((y / h) * (y / h)) + Vector3(0.0, y, 0.0)
		var off := rng.randf() * TAU
		for k in cnt:
			var a := off + TAU * float(k) / float(cnt) + rng.randf_range(-0.3, 0.3)
			var dh := Vector3(cos(a), 0.0, sin(a))
			var d := (dh * 0.5 + UP * 0.86).normalized()
			var l := (rad * 1.5 + 0.5) * (1.0 if lod == 0 else (1.4 if lod == 1 else 1.9))
			var s := UP.cross(d).normalized()
			var nrm := d.cross(s)
			var roll := rng.randf_range(-0.6, 0.6)
			var sr := s * cos(roll) + nrm * sin(roll)
			card(leaf, tp + dh * rad * 0.2, d, sr, l, l * 0.85 + 0.2, l * 0.05, 1, centre, 0.7, 0.3 + 0.3 * u, 0.9, rng.randf(), 0.0, 1.0, 1.0, 0.0)
	return _result(bark, leaf, h, rc, r0)


## Round crown of leaf plates on an ellipsoid: oak-like broadleaf or the denser, smaller maple.
static func _crown(rng: RandomNumberGenerator, lod: int, maple: bool) -> Dictionary:
	var ht := rng.randf_range(1.8, 2.6) if maple else rng.randf_range(2.4, 3.6)
	var rc := rng.randf_range(3.2, 4.2) if maple else rng.randf_range(3.6, 4.8)
	var r0 := rng.randf_range(0.22, 0.32) if maple else rng.randf_range(0.30, 0.42)
	var lean := Vector3(rng.randf_range(-1.0, 1.0), 0.0, rng.randf_range(-1.0, 1.0)) * 0.18
	var csz := rng.randf_range(2.1, 2.7) if maple else rng.randf_range(2.5, 3.3)
	var blobs := 14 if maple else 12
	var plates := 9 if maple else 8
	var nl := 5
	if lod == 1:
		blobs = 8 if maple else 7
		plates = 6
		nl = 4
		csz *= 1.25
	elif lod == 2:
		blobs = 6
		plates = 4
		nl = 0
		csz *= 1.7
	var bark := Mb.new()
	var leaf := Mb.new()
	var centre := Vector3(0.0, ht + rc * 0.7, 0.0) + lean
	var pts := PackedVector3Array()
	var radii := PackedFloat32Array()
	pts.append(Vector3(0.0, -0.15, 0.0))
	radii.append(r0 * 1.35)
	pts.append(lean * 0.1 + Vector3(0.0, ht * 0.4, 0.0))
	radii.append(r0)
	pts.append(lean * 0.4 + Vector3(0.0, ht * 0.8, 0.0))
	radii.append(r0 * 0.82)
	pts.append(lean + Vector3(0.0, ht + rc * 0.3, 0.0))
	radii.append(r0 * 0.5)
	tube(bark, pts, radii, 7 if lod == 0 else 5, rng.randf(), 0.4, 1.0, 0.0, true)
	var a0 := rng.randf() * TAU
	for k in nl:
		var a := a0 + TAU * float(k) / float(nl) + rng.randf_range(-0.3, 0.3)
		var st := lean * 0.5 + Vector3(0.0, ht * rng.randf_range(0.72, 0.92), 0.0)
		var tip := centre + Vector3(cos(a) * rc * 0.55, rng.randf_range(-0.1, 0.35) * rc, sin(a) * rc * 0.55)
		var mid := st.lerp(tip, 0.5) + Vector3(cos(a) * 0.25, 0.25, sin(a) * 0.25)
		var lp := PackedVector3Array([st, mid, tip])
		var lr := PackedFloat32Array([r0 * 0.6, r0 * 0.4, 0.05])
		tube(bark, lp, lr, 5, rng.randf(), 0.5, 0.9, 0.0, false)
	for b in blobs:
		var pos := centre + Vector3(0.0, rc * 0.4, 0.0)
		if b > 0:
			var dir := Vector3(rng.randf_range(-1.0, 1.0), rng.randf_range(-0.35, 1.0), rng.randf_range(-1.0, 1.0)).normalized()
			pos = centre + Vector3(dir.x * rc * 0.62, dir.y * rc * 0.52, dir.z * rc * 0.62) * rng.randf_range(0.8, 1.05)
		for q in plates:
			var cp := pos + _unit(rng) * (csz * 0.35)
			var rel := (cp - centre).length() / (rc * 0.95)
			var hh := clampf((cp.y - (centre.y - rc * 0.6)) / (rc * 1.2), 0.0, 1.0)
			var shade := clampf(0.22 + 0.9 * rel, 0.0, 1.0) * (0.62 + 0.38 * hh)
			plate(leaf, rng, cp, csz * rng.randf_range(0.8, 1.15), centre, 0.45, clampf(shade, 0.15, 1.0), 1.0)
	return _result(bark, leaf, ht + rc * 1.5, rc, r0)


static func _willow(rng: RandomNumberGenerator, lod: int) -> Dictionary:
	var ht := rng.randf_range(3.0, 3.8)
	var r0 := rng.randf_range(0.32, 0.42)
	var rc := rng.randf_range(3.4, 4.4)
	var lean := Vector3(rng.randf_range(-1.0, 1.0), 0.0, rng.randf_range(-1.0, 1.0)) * 0.3
	var ytop := ht + rng.randf_range(2.2, 2.8)
	var bark := Mb.new()
	var leaf := Mb.new()
	var pts := PackedVector3Array()
	var radii := PackedFloat32Array()
	pts.append(Vector3(0.0, -0.15, 0.0))
	radii.append(r0 * 1.45)
	pts.append(lean * 0.3 + Vector3(0.0, ht * 0.5, 0.0))
	radii.append(r0)
	pts.append(lean + Vector3(0.0, ht, 0.0))
	radii.append(r0 * 0.78)
	tube(bark, pts, radii, 7 if lod == 0 else 5, rng.randf(), 0.4, 1.0, 0.0, true)
	var nl := 5 if lod == 0 else (4 if lod == 1 else 0)
	var a0 := rng.randf() * TAU
	var centre := Vector3(0.0, ytop - 0.8, 0.0) + lean
	for k in nl:
		var a := a0 + TAU * float(k) / float(nl) + rng.randf_range(-0.25, 0.25)
		var st := lean + Vector3(0.0, ht * 0.9, 0.0)
		var tip := Vector3(cos(a) * rc * 0.45, ytop - rng.randf_range(0.5, 1.0), sin(a) * rc * 0.45) + lean
		var mid := Vector3(cos(a) * rc * 0.16, ht + (ytop - ht) * 0.4, sin(a) * rc * 0.16) + lean
		tube(bark, PackedVector3Array([st, mid, tip]), PackedFloat32Array([r0 * 0.55, r0 * 0.36, 0.06]), 5, rng.randf(), 0.5, 0.9, 0.0, false)
	# dome of short strips over the top, then three rings of long curtains
	var cap_n := 8 if lod == 0 else (5 if lod == 1 else 4)
	var coff := rng.randf() * TAU
	for k in cap_n:
		var a := coff + TAU * float(k) / float(cap_n) + rng.randf_range(-0.2, 0.2)
		var dh := Vector3(cos(a), 0.0, sin(a))
		var d := (dh * 0.8 + Vector3(0.0, -0.55, 0.0)).normalized()
		card(leaf, lean + dh * 0.25 + Vector3(0.0, ytop + 0.15, 0.0), d, dh.cross(UP).normalized(), rng.randf_range(2.0, 2.6), rng.randf_range(1.7, 2.2), 0.0, 2, centre, 0.35, 0.8, 1.0, rng.randf(), 0.1, 1.0, 0.0, 0.85)
	var rings := [[0.45, 9, 0.0], [0.75, 13, 0.5], [1.0, 18, 1.0]]
	if lod == 1:
		rings = [[0.5, 6, 0.0], [0.8, 9, 0.5], [1.0, 12, 1.0]]
	elif lod == 2:
		rings = [[0.6, 5, 0.0], [1.0, 8, 1.0]]
	for rg in rings:
		var rr: float = rg[0]
		var cnt: int = rg[1]
		var off := rng.randf() * TAU
		for k in cnt:
			var a := off + TAU * (float(k) + rng.randf_range(-0.25, 0.25)) / float(cnt)
			var dh := Vector3(cos(a), 0.0, sin(a))
			var ay := ytop - 0.6 * rr * rr - 0.2
			var at := lean + dh * (rc * rr * 0.92) + Vector3(0.0, ay, 0.0)
			var l := clampf(ay - 0.35, 2.2, 6.0) * rng.randf_range(0.88, 1.0)
			var d := (dh * 0.22 + Vector3(0.0, -1.0, 0.0)).normalized()
			var s := dh.cross(UP).normalized()
			var shade_top := 0.5 + 0.45 * rr
			card(leaf, at, d, s, l, rng.randf_range(1.5, 2.1), 0.0, 3, centre, 0.35, shade_top, minf(1.0, shade_top + 0.25), rng.randf(), 0.15, 1.0, 0.0, 1.0)
	return _result(bark, leaf, ytop + 0.5, rc, r0)


static func _bamboo(rng: RandomNumberGenerator, lod: int) -> Dictionary:
	var nc := 11 if lod == 0 else (7 if lod == 1 else 5)
	var rb := rng.randf_range(0.9, 1.2)
	var bark := Mb.new()
	var leaf := Mb.new()
	var hmax := 0.0
	var centre := Vector3(0.0, 4.0, 0.0)
	for c in nc:
		var ang := rng.randf() * TAU
		var rr := sqrt(rng.randf()) * rb
		var base := Vector3(cos(ang) * rr, -0.1, sin(ang) * rr)
		var hc := rng.randf_range(5.5, 9.0)
		var rc := rng.randf_range(0.045, 0.06)
		var outd := Vector3(base.x, 0.0, base.z)
		if outd.length() < 0.05:
			outd = Vector3(cos(ang), 0.0, sin(ang))
		outd = outd.normalized()
		var tilt := rng.randf_range(0.03, 0.09)
		var bend := rng.randf_range(0.04, 0.12)
		var rows := 6
		var pts := PackedVector3Array()
		var radii := PackedFloat32Array()
		for k in rows + 1:
			var t := float(k) / float(rows)
			pts.append(base + outd * (hc * (tilt * t + bend * t * t * t)) + Vector3(0.0, hc * t, 0.0))
			radii.append(rc * (1.0 - 0.5 * t))
		tube(bark, pts, radii, 5 if lod == 0 else 4, rng.randf(), 0.5, 1.0, 0.0, true)
		hmax = maxf(hmax, hc)
		var np := 8 if lod == 0 else (4 if lod == 1 else 2)
		for q in np:
			var t := lerpf(0.5, 1.0, (float(q) + rng.randf_range(0.0, 0.8)) / float(np))
			var k0 := mini(int(t * rows), rows - 1)
			var f := t * rows - float(k0)
			var at := pts[k0].lerp(pts[k0 + 1], f)
			var dir := (outd * rng.randf_range(0.4, 1.0) + _unit(rng) * 0.6 + UP * rng.randf_range(-0.2, 0.5)).normalized()
			var l := rng.randf_range(1.3, 1.9) * (1.4 if lod == 2 else 1.0)
			var s := UP.cross(dir)
			if s.length() < 0.05:
				s = Vector3(1.0, 0.0, 0.0)
			s = s.normalized()
			var nrm := dir.cross(s)
			var roll := rng.randf_range(-1.0, 1.0)
			var sr := s * cos(roll) + nrm * sin(roll)
			card(leaf, at, dir, sr, l, l * 0.95, l * 0.28, 2 if lod == 0 else 1, centre, 0.3, 0.45 + 0.4 * t, 0.9, rng.randf(), 0.5, 1.0, 1.0, 0.0)
	return _result(bark, leaf, hmax, rb + 1.0, rb)


## Branching bare tree. burnt = shorter, thicker, broken top, glowing cracks (bark ember weight).
static func _dead(rng: RandomNumberGenerator, lod: int, burnt: bool) -> Dictionary:
	var h := rng.randf_range(3.0, 5.2) if burnt else rng.randf_range(4.6, 7.2)
	var r0 := rng.randf_range(0.28, 0.42) if burnt else rng.randf_range(0.26, 0.36)
	var lean := Vector3(rng.randf_range(-0.12, 0.12), 1.0, rng.randf_range(-0.12, 0.12)).normalized()
	var depth := 3 if lod == 0 else (2 if lod == 1 else 1)
	if burnt:
		depth = mini(depth, 2)
	var bark := Mb.new()
	_grow(bark, rng, Vector3(0.0, -0.15, 0.0), lean, h, r0, depth, burnt, lod, true)
	return _result(bark, Mb.new(), h, h * 0.4, r0)


static func _grow(mb: Mb, rng: RandomNumberGenerator, p0: Vector3, dir0: Vector3, length: float, r0: float, depth: int, burnt: bool, lod: int, trunk: bool) -> void:
	var segs := 4 if trunk else 3
	var pts := PackedVector3Array()
	var radii := PackedFloat32Array()
	pts.append(p0)
	radii.append(r0 * (1.25 if trunk else 1.0))
	var kid_p := PackedVector3Array()
	var kid_d := PackedVector3Array()
	var kid_l := PackedFloat32Array()
	var kid_r := PackedFloat32Array()
	var p := p0
	var d := dir0
	var end_k := 0.35 if (burnt and trunk) else 0.2
	for s in segs:
		var step := length / float(segs)
		p = p + d * step
		d = (d + Vector3(rng.randf_range(-0.28, 0.28), rng.randf_range(-0.02, 0.12), rng.randf_range(-0.28, 0.28))).normalized()
		var r := r0 * lerpf(1.0, end_k, float(s + 1) / float(segs))
		pts.append(p)
		radii.append(r)
		var want := depth > 0 and s >= 1 and rng.randf() < (0.62 if burnt else 0.85)
		if depth > 0 and s == segs - 1 and kid_p.size() == 0:
			want = true
		if want:
			var nk := 1
			if s >= 2 and not burnt and rng.randf() < 0.4:
				nk = 2
			for _q in nk:
				var side := Vector3(rng.randf_range(-1.0, 1.0), rng.randf_range(0.0, 0.6), rng.randf_range(-1.0, 1.0))
				kid_p.append(p)
				kid_d.append((d * 0.45 + side * 0.9).normalized())
				kid_l.append(length * rng.randf_range(0.45, 0.68) * (0.65 if burnt else 1.0))
				kid_r.append(r * 0.72)
	var sides := 6 if trunk else 5
	if lod == 2:
		sides = 4
	var ember := 0.0
	if burnt and rng.randf() < 0.55:
		ember = 1.0
	tube(mb, pts, radii, sides, rng.randf(), 0.35 if trunk else 0.6, 1.0, ember, burnt or lod > 0)
	for k in kid_p.size():
		_grow(mb, rng, kid_p[k], kid_d[k], kid_l[k], kid_r[k], depth - 1, burnt, lod, false)


static func _bush(rng: RandomNumberGenerator, lod: int) -> Dictionary:
	var rc := rng.randf_range(1.0, 1.4)
	var hh := rng.randf_range(0.8, 1.15)
	var leaf := Mb.new()
	var centre := Vector3(0.0, hh * 0.5, 0.0)
	var blobs := 5 if lod == 0 else 3
	var plates := 4 if lod == 0 else 3
	for b in blobs:
		var a := rng.randf() * TAU
		var rr := rc * 0.55 * (0.4 + 0.6 * rng.randf())
		var pos := Vector3(cos(a) * rr, hh * rng.randf_range(0.35, 0.75), sin(a) * rr)
		for q in plates:
			var cp := pos + _unit(rng) * 0.22
			cp.y = maxf(cp.y, 0.22)
			var shade := clampf(0.3 + 0.7 * (cp - centre).length() / (rc * 0.9), 0.2, 1.0)
			plate(leaf, rng, cp, rng.randf_range(1.0, 1.5) * (1.0 if lod == 0 else 1.3), centre, 0.5, shade, 1.0)
	return _result(Mb.new(), leaf, hh * 1.2, rc, 0.0)


# ====================================================================================== rocks

static func _noise3(x: float, y: float, z: float, ph: float) -> float:
	return 0.5 * sin(x * 2.1 + y * 0.9 + ph) + 0.3 * sin(z * 3.3 - y * 1.7 + ph * 1.7) + 0.2 * sin((x + z) * 4.6 + y * 2.9 + ph * 2.3)


## Columns of one spire: [[dx, dz, height, radius], ...] in local metres at scale 1 (a main column and two smaller ones beside it).
## Pure and cheap: footprint() uses it too, so the AI circles match the mesh.
static func spire_layout(variant: int, height: float) -> Array:
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_of("rock_spire", variant)
	var r_main := 0.1 * height + 1.2
	var out: Array = [[0.0, 0.0, height, r_main]]
	var d1 := rng.randf_range(0.55, 0.9) * r_main
	var a1 := rng.randf() * TAU
	var d2 := rng.randf_range(0.7, 1.1) * r_main
	var a2 := rng.randf() * TAU
	out.append([cos(a1) * d1, sin(a1) * d1, height * 0.5, r_main * 0.62])
	out.append([cos(a2) * d2, sin(a2) * d2, height * 0.34, r_main * 0.45])
	return out


## Tall rock column with flat facets and strata colours (vertex colour). Returns {"stone": arrays, "height", "radius", "circles": [[dx, dz, r], ...], "tris"}.
## tint multiplies the vertex colours (canyon red, snow grey ...). Uses the trim "stone" (1 UV unit = 1 m).
static func spire(variant: int, lod: int, height: float, tint: Color) -> Dictionary:
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_of("rock_spire", variant) + 1
	var mb := Mb.new()
	var circles: Array = []
	var layout := spire_layout(variant, height)
	var n_parts := 1 if lod >= 2 else layout.size()
	for pidx in n_parts:
		var pp: Array = layout[pidx]
		var ox: float = pp[0]
		var oz: float = pp[1]
		var hs: float = pp[2]
		var rs: float = pp[3]
		circles.append([ox, oz, rs * 0.85])
		_spire_column(mb, rng, Vector3(ox, -0.4, oz), hs + 0.4, rs, lod, tint, pidx)
	var r_main: float = (layout[0] as Array)[3]
	return {"stone": mb.arrays(), "height": height, "radius": r_main, "circles": circles, "tris": mb.tri_count()}


static func _spire_column(mb: Mb, rng: RandomNumberGenerator, base: Vector3, h: float, r0: float, lod: int, tint: Color, idx: int) -> void:
	var sides := 11 if lod == 0 else 8
	var rings := 9 if lod == 0 else 5
	var ph := rng.randf() * TAU
	var lean_a := rng.randf() * TAU
	var lean := rng.randf_range(0.0, 0.16) * h
	var warm := rng.randf_range(0.9, 1.1)
	var prof := PackedVector3Array()
	prof.resize((rings + 1) * sides)
	for j in rings + 1:
		var t := float(j) / float(rings)
		var ct := Vector3(cos(lean_a) * lean * t * t, base.y + h * t, sin(lean_a) * lean * t * t) + Vector3(base.x, 0.0, base.z)
		var rt := r0 * (1.0 - 0.72 * pow(t, 1.1)) * (1.0 + 0.16 * sin(t * 15.0 + ph))
		rt *= 1.0 + 0.25 * smoothstep(0.55, 0.62, sin(t * 7.0 + ph * 0.5) * 0.5 + 0.5) * (1.0 - t)
		if j == rings:
			rt *= 0.3
		for s in sides:
			var a := TAU * float(s) / float(sides)
			var nz := _noise3(cos(a) * 1.7, t * 5.0, sin(a) * 1.7, ph)
			var rr := rt * (1.0 + 0.22 * nz)
			prof[j * sides + s] = Vector3(ct.x + cos(a) * rr, ct.y, ct.z + sin(a) * rr)
	for j in rings:
		var t := (float(j) + 0.5) / float(rings)
		for s in sides:
			var s2 := (s + 1) % sides
			var a := prof[j * sides + s]
			var b := prof[j * sides + s2]
			var c := prof[(j + 1) * sides + s]
			var d := prof[(j + 1) * sides + s2]
			var band := 0.5 + 0.5 * sin(a.y * 1.3 + ph + float(idx))
			var shade := (0.74 + 0.2 * band + 0.1 * rng.randf()) * lerpf(0.88, 1.08, t)
			var col := Color(minf(tint.r * shade * warm, 1.0), minf(tint.g * shade, 1.0), minf(tint.b * shade / warm, 1.0), 1.0)
			var u0 := TAU * float(s) / float(sides) * r0 * 0.4
			var u1 := TAU * float(s + 1) / float(sides) * r0 * 0.4
			_facet(mb, a, b, c, col, Vector2(u0, a.y * 0.4), Vector2(u1, b.y * 0.4), Vector2(u0, c.y * 0.4))
			_facet(mb, b, d, c, col, Vector2(u1, b.y * 0.4), Vector2(u1, d.y * 0.4), Vector2(u0, c.y * 0.4))
	# flat top
	var top := PackedVector3Array()
	var tc := Vector3.ZERO
	for s in sides:
		var p := prof[rings * sides + s]
		top.append(p)
		tc += p
	tc /= float(sides)
	tc.y += 0.15 * r0
	for s in sides:
		_facet(mb, top[s], top[(s + 1) % sides], tc, Color(minf(tint.r * 0.9, 1.0), minf(tint.g * 0.9, 1.0), minf(tint.b * 0.9, 1.0), 1.0), Vector2(top[s].x, top[s].z) * 0.4, Vector2(top[(s + 1) % sides].x, top[(s + 1) % sides].z) * 0.4, Vector2(tc.x, tc.z) * 0.4)


## One flat triangle, clockwise seen from outside (Godot front face), with its own face normal.
static func _facet(mb: Mb, a: Vector3, b: Vector3, c: Vector3, col: Color, ua: Vector2, ub: Vector2, uc: Vector2) -> void:
	var fnm := (c - a).cross(b - a)
	if fnm.length() < 0.000001:
		return
	fnm = fnm.normalized()
	var k := mb.vert(a, fnm, ua, col)
	mb.vert(b, fnm, ub, col)
	mb.vert(c, fnm, uc, col)
	mb.tri(k, k + 1, k + 2)


## Low poly rock for far distance, with the UV of the rock texture mapped as a sphere. Returns arrays (smooth normals, white vertex colour).
static func rock_blob(variant: int, rings: int, sides: int) -> Array:
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_of("rock_blob", variant)
	var ph := rng.randf() * TAU
	var sx := rng.randf_range(0.9, 1.25)
	var sz := rng.randf_range(0.8, 1.1)
	var sy := rng.randf_range(0.5, 0.8)
	var mb := Mb.new()
	for j in rings + 1:
		var t := float(j) / float(rings)
		var el := PI * (t - 0.5)
		for s in sides + 1:
			var a := TAU * float(s) / float(sides)
			var dir := Vector3(cos(el) * cos(a), sin(el), cos(el) * sin(a))
			var r := 1.0 + 0.18 * _noise3(dir.x * 2.0, dir.y * 2.0, dir.z * 2.0, ph)
			var p := Vector3(dir.x * r * sx, maxf(dir.y * r * sy, -0.1), dir.z * r * sz)
			mb.vert(p, dir, Vector2(float(s) / float(sides) * 2.0, t * 1.5), Color(1.0, 1.0, 1.0, 1.0))
	var ring := sides + 1
	for j in rings:
		for s in sides:
			var a := j * ring + s
			mb.tri(a, a + 1, a + ring)
			mb.tri(a + 1, a + ring + 1, a + ring)
	return mb.arrays()

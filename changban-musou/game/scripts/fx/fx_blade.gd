class_name FxBlade
extends FxModule
## Blade family (docs/FX_CATALOG.md 2.1): `trail` (the sword ribbon of a fighter), `crescent` (a wave that flies out),
## `thrust` (spear streak, speed lines, ring, flash) and `slash` (arc, cross, flurry, claw, ring).
## Drawing: props (planes with the shaders fx_slash_wave*, fx_thrust), GPU sparks, flashes and one light.

# Style ids of fx_slash_style.gdshaderinc.
const STYLE_IDS := {"energy": 0, "flame": 1, "ice": 2, "lightning": 3, "wind": 4, "ink": 5, "dark": 6, "light": 7, "petals": 8}
# Style ids of fx_thrust.gdshader.
const THRUST_IDS := {"spear": 0, "flame": 1, "ice": 2, "lightning": 3, "light": 4, "wind": 5}

var _rng := RandomNumberGenerator.new()
var _plane: PlaneMesh
var _warm_trail: SwordTrail      # draws one swing while the warm up runs, so the trail shader is compiled
var _warm_t := 0.0
var _warm_fade := 0.0
var _warm_a := 0.0

func setup(fx_: Fx) -> void:
	fx = fx_
	_rng.seed = 91
	_plane = PlaneMesh.new()
	_plane.size = Vector2(2, 2)
	var nz := Fx.noise_fbm()
	fx.props.pool("bl_cres", 6, _plane, "fx_slash_wave", {"noise": nz})
	fx.props.pool("bl_cres_m", 3, _plane, "fx_slash_wave_mix", {"noise": nz})
	fx.props.pool("bl_arc", 5, _plane, "fx_slash_wave", {"noise": nz})
	fx.props.pool("bl_arc_m", 3, _plane, "fx_slash_wave_mix", {"noise": nz})
	fx.props.pool("bl_cut", 20, _plane, "fx_slash_wave", {"noise": nz})
	fx.props.pool("bl_cut_m", 6, _plane, "fx_slash_wave_mix", {"noise": nz})
	fx.props.pool("bl_streak", 8, _plane, "fx_thrust", {"noise": nz})
	fx.props.pool("bl_lines", 6, _plane, "fx_thrust", {"noise": nz})
	fx.props.pool("bl_ring", 8, _plane, "fx_thrust", {"noise": nz})
	_warm_trail = SwordTrail.new()
	fx.add_child(_warm_trail)

func register(types: Dictionary, presets: Dictionary) -> void:
	types["trail"] = _trail
	types["crescent"] = _crescent
	types["thrust"] = _thrust
	types["slash"] = _slash
	for s in SwordTrail.NAMES:
		presets["trail_" + s] = {"type": "trail", "style": s}
	presets["crescent_flat"] = {"type": "crescent", "mode": "flat", "style": "energy"}
	presets["crescent_up"] = {"type": "crescent", "mode": "up", "style": "energy"}
	presets["crescent_diag"] = {"type": "crescent", "mode": "diag_r", "style": "energy"}
	presets["crescent_x"] = {"type": "crescent", "mode": "x", "style": "energy"}
	presets["crescent_flame"] = {"type": "crescent", "mode": "flat", "style": "flame", "color": "fire", "color2": "#ffe08a"}
	presets["crescent_ice"] = {"type": "crescent", "mode": "up", "style": "ice", "color": "ice", "color2": "white"}
	presets["crescent_lightning"] = {"type": "crescent", "mode": "diag_r", "style": "lightning", "color": "lightning", "color2": "white"}
	presets["crescent_wind"] = {"type": "crescent", "mode": "flat", "style": "wind", "color": "wind", "color2": "white"}
	presets["crescent_ink"] = {"type": "crescent", "mode": "diag_l", "style": "ink", "color": "ink", "color2": "#e8e2d0"}
	presets["crescent_dark"] = {"type": "crescent", "mode": "flat", "style": "dark", "color": "dark", "color2": "#ff3a3a"}
	presets["crescent_light"] = {"type": "crescent", "mode": "up", "style": "light", "color": "light", "color2": "white"}
	presets["thrust_spear"] = {"type": "thrust", "style": "spear"}
	presets["thrust_flame"] = {"type": "thrust", "style": "flame", "color": "fire", "color2": "#ffe08a"}
	presets["thrust_ice"] = {"type": "thrust", "style": "ice", "color": "ice", "color2": "white"}
	presets["thrust_light"] = {"type": "thrust", "style": "light", "color": "light", "color2": "white"}
	presets["thrust_wind"] = {"type": "thrust", "style": "wind", "color": "wind", "color2": "white"}
	presets["thrust_barrage"] = {"type": "thrust", "style": "spear", "count": 5, "time": 0.6, "spread": 7}
	presets["slash_arc"] = {"type": "slash", "mode": "arc"}
	presets["slash_cross"] = {"type": "slash", "mode": "cross"}
	presets["slash_flurry"] = {"type": "slash", "mode": "flurry"}
	presets["slash_claw"] = {"type": "slash", "mode": "claw"}
	presets["slash_ring"] = {"type": "slash", "mode": "ring"}

func tick(_dt: float, real: float) -> void:
	# The warm up swing: a circle in front of the camera for a few frames, then the ribbon fades.
	if _warm_t > 0.0 or _warm_fade > 0.0:
		var c := fx.origin + Vector3(0.0, 1.2, 0.0)
		var a := Vector3(cos(_warm_a), 0.0, sin(_warm_a))
		var on := _warm_t > 0.0
		_warm_a += real * 9.0
		_warm_t -= real
		_warm_fade -= real
		_warm_trail.push(c + a * 0.6, c + a * 1.8, real, on)

func clear() -> void:
	_warm_t = 0.0
	_warm_fade = 0.0
	if _warm_trail != null:
		_warm_trail.clear_style()
		_warm_trail.visible = false

# ---------------------------------------------------------------- helpers

static func _plane_basis(d: Vector3, roll_deg: float) -> Basis:
	var x := d.normalized()
	var up := Vector3.UP - x * Vector3.UP.dot(x)
	if up.length() < 0.01:
		up = Vector3.FORWARD
	up = up.normalized().rotated(x, deg_to_rad(roll_deg))
	var z := x.cross(up).normalized()
	return Basis(x, up, z)

func _style_id(e: Dictionary) -> int:
	return int(STYLE_IDS.get(String(e.get("style", "energy")), 0))

## Body and hot color (HDR, as the shader reads them) from the entry. Ink and dark are drawn with alpha blend: a dark body, a bright rim.
func _stroke_colors(e: Dictionary, f: Node3D, sid: int) -> Array[Color]:
	var c1 := col(e, "color", f, "fx")
	var c2 := col(e, "color2", f, "fx2")
	var has2 := e.has("color2")
	var out: Array[Color] = []
	if sid == 5:
		out.append(Color(c1.r * 0.3, c1.g * 0.3, c1.b * 0.3))
		out.append(c2 if has2 else Color(2.2, 2.1, 1.9))
	elif sid == 6:
		out.append(Color(c1.r * 0.14, c1.g * 0.1, c1.b * 0.16))
		out.append(c2 * 3.0 if has2 else Color(3.0, 0.3, 0.35))
	else:
		var dd: Dictionary = SwordTrail.derive(c1, c2) if has2 else SwordTrail.derive(c1)
		var body: Color = dd["mid"]
		var hot: Color = dd["core"]
		out.append(body)
		out.append(hot)
	return out

func _stroke_u(kind: int, sid: int, cols: Array[Color], glow: float) -> Dictionary:
	return {"kind": kind, "style": sid, "col_body": cols[0], "col_hot": cols[1], "intensity": glow, "seed": _rng.randf() * 30.0,
		"cut": 0.3, "arc_h": 1.4, "taper": 1.0, "flip": 0.0, "draw": 0.35, "nl": 1, "bend": 0.1, "stag": 0.12, "face_cam": 0.0, "roll": 0.0}

func _is_mixed(sid: int) -> bool:
	return sid == 5 or sid == 6

func _cool(sid: int) -> bool:
	return sid == 2 or sid == 3 or sid == 4 or sid == 7

## A small burst of sparks. Flame uses the orange pool, the others the cold pool tinted with the color.
func _spark_at(at: Vector3, d: Vector3, sid: int, c: Color, n: float, speed: float) -> void:
	var m := maxf(c.r, maxf(c.g, maxf(c.b, 0.01)))
	var tint := Vector3(1, 1, 1)
	var pool := "spark"
	if sid != 1:
		pool = "spark_c"
		tint = Vector3(lerpf(c.r / m, 1.0, 0.25), lerpf(c.g / m, 1.0, 0.25), lerpf(c.b / m, 1.0, 0.25))
	fx.emit(pool, at, {"dir": d.normalized(), "cone": 0.8, "cone_pow": 0.8, "speed": Vector2(speed * 0.3, speed), "count": n,
		"life": Vector2(0.2, 0.5), "psize": Vector2(0.6, 1.2), "stagger": 0.03, "tint": tint})

func _flash_at(at: Vector3, d: Vector3, sid: int, size_k: float) -> void:
	var pool := "flash_c" if _cool(sid) else "flash"
	fx.emit(pool, at, {"dir": d, "cone": 0.3, "count": 2.0, "life": Vector2(0.08, 0.12), "psize": Vector2(0.8, 1.2) * size_k})

# ---------------------------------------------------------------- trail

## The sword ribbon of a fighter that gives `fx_trails()`. The ribbon is forced on for `time` seconds (the fighter keeps pushing the blade positions).
## While the warm up runs (e.warm) it draws a test swing on its own ribbon to compile the shader.
func _trail(e: Dictionary, f: Node3D) -> void:
	if e.get("warm", false):
		_warm_trail.apply_entry(e, {})
		_warm_t = 0.35
		_warm_fade = 0.6
		return
	if f == null or not f.has_method("fx_trails"):
		return
	var prio := int(e.get("prio", 1))
	var q := fx.admit(2.0, prio)
	if q < 0.15 and prio < 2:
		return
	var secs := float(e.get("time", e.get("dur", 0.8)))
	var list: Array = f.call("fx_trails")
	var hand := String(e.get("hand", "r"))
	var ids: Array[int] = [0]
	if hand == "l":
		ids = [1]
	elif hand == "both":
		ids = [0, 1]
	var pal := fx.palette(f)
	for k in ids:
		if k >= list.size() or not is_instance_valid(list[k]):
			continue
		var st := list[k] as SwordTrail
		if st == null:
			continue
		st.apply_entry(e, pal)
		var gen := st.hold(secs)
		fx.after(secs + 0.05, _release.bind(st, gen))

func _release(st: Variant, gen: int) -> void:
	if is_instance_valid(st):
		(st as SwordTrail).clear_style(gen)

# ---------------------------------------------------------------- crescent

## A wave of energy that flies out. mode: flat up diag_l diag_r x. The shape is a plane that flies along `dir` for `reach` metres.
func _crescent(e: Dictionary, f: Node3D) -> void:
	var prio := int(e.get("prio", 1))
	var q := fx.admit(4.0, prio)
	if q < 0.15 and prio < 2:
		return
	var sid := _style_id(e)
	var mode := String(e.get("mode", "flat"))
	var d := dir(e, f)
	if mode == "flat":
		d.y = 0.0
		d = d.normalized() if d.length() > 0.01 else Vector3.FORWARD
	var reach := float(e.get("reach", 5.0))
	var life := dur(e, 0.4)
	var wsz := size(e)
	var p0 := pos(e, f, "chest")
	if mode == "flat" and not e.has("at"):
		p0.y -= 0.3
	var cols := _stroke_colors(e, f, sid)
	var glow := gain(e)
	var rad := reach * 0.5
	var rolls: Array[float] = [0.0]
	match mode:
		"up":
			rolls = [90.0]
		"diag_l":
			rolls = [50.0]
		"diag_r":
			rolls = [-50.0]
		"x":
			rolls = [50.0, -50.0]
	var start := p0 + d * (rad * 0.4)
	var pool := "bl_cres_m" if _is_mixed(sid) else "bl_cres"
	for roll_deg in rolls:
		var u := _stroke_u(0, sid, cols, glow)
		fx.props.add(pool, {"pos": start, "basis": _plane_basis(d, roll_deg), "dur": life, "to": start + d * reach, "ease": "out",
			"s0": Vector3(rad * 0.55, 1.0, rad * 0.55 * wsz), "s1": Vector3(rad * 1.1, 1.0, rad * 1.1 * wsz), "s_ease": "out", "u": u})
	# Sparks trail behind the wave.
	var back := -d + Vector3(0.0, 0.4, 0.0)
	var n := 9.0 * q
	var spd := 6.0
	if sid == 4:
		spd = 9.0
	for i in 3:
		var k := 1.0 - pow(1.0 - float(i) / 3.0 * 0.85, 3.0)
		var at := start + d * reach * k
		var delay := life * float(i) * 0.22
		if delay <= 0.001:
			_spark_at(at, back, sid, cols[1] if _is_mixed(sid) else cols[0], n, spd)
		else:
			fx.after(delay, _spark_at.bind(at, back, sid, cols[1] if _is_mixed(sid) else cols[0], n, spd))
	if sid == 1 or sid == 3 or sid == 7:
		fx.light(start, cols[0] if not _is_mixed(sid) else cols[1], 2.2, 5.0, 0.12)

# ---------------------------------------------------------------- thrust

## A spear thrust: a long streak, speed lines, a ring at the tip, a flash. count > 1 = a barrage of quick thrusts over `time`.
func _thrust(e: Dictionary, f: Node3D) -> void:
	var prio := int(e.get("prio", 1))
	var n := maxi(int(e.get("count", 1)), 1)
	var q := fx.admit(5.0 * minf(float(n), 4.0) * 0.6, prio)
	if q < 0.15 and prio < 2:
		return
	if q < 0.7 and n > 1:
		n = maxi(1, int(round(float(n) * q)))
	n = mini(n, 8)
	var total := dur(e, 0.5)
	var each := total if n == 1 else minf(total, 0.32)
	var spread := float(e.get("spread", 6.0))
	var tname := String(e.get("style", "spear"))
	var tid := int(THRUST_IDS.get(tname, 0))
	var sid := 4 if tid == 5 else (7 if tid == 4 else (0 if tid == 0 else tid))     # the style id used for sparks and flash
	var c1 := col(e, "color", f, "fx")
	var c2 := col(e, "color2", f, "fx2")
	var dd: Dictionary = SwordTrail.derive(c1, c2) if e.has("color2") else SwordTrail.derive(c1)
	var d0 := dir(e, f)
	var p0 := pos(e, f, "base")
	var warm := bool(e.get("warm", false))
	for i in n:
		var d := d0
		var o := p0
		if n > 1 and not warm:
			d = d0.rotated(Vector3.UP, deg_to_rad(_rng.randf_range(-spread, spread)))
			var side := d.cross(Vector3.UP)
			if side.length() > 0.01:
				d = d.rotated(side.normalized(), deg_to_rad(_rng.randf_range(-spread, spread) * 0.5))
			o = p0 + Vector3(_rng.randf_range(-0.12, 0.12), _rng.randf_range(-0.12, 0.12), 0.0)
		var p := {"p0": o, "d": d.normalized(), "reach": float(e.get("reach", 5.0)), "width": float(e.get("width", 0.5)) * size(e), "life": each,
			"tid": tid, "sid": sid, "body": dd["mid"], "hot": dd["core"], "glow": gain(e), "q": q, "size": size(e)}
		var delay := 0.0
		if n > 1:
			delay = (total - each) * float(i) / float(n - 1)
		if delay <= 0.001:
			_thrust_one(p)
		else:
			fx.after(delay, _thrust_one.bind(p))

func _thrust_one(p: Dictionary) -> void:
	var p0: Vector3 = p["p0"]
	var d: Vector3 = p["d"]
	var reach: float = p["reach"]
	var life: float = p["life"]
	var tid: int = p["tid"]
	var sid: int = p["sid"]
	var body: Color = p["body"]
	var hot: Color = p["hot"]
	var glow: float = p["glow"]
	var sz: float = p["size"]
	var wid: float = p["width"]
	var q: float = p["q"]
	var bs := _plane_basis(d, 0.0)
	var mid := p0 + d * (reach * 0.5)
	var seed_v := _rng.randf() * 30.0
	var tip := p0 + d * reach
	var u := {"layer": 0, "style": tid, "col_body": body, "col_hot": hot, "intensity": glow, "seed": seed_v, "len_m": reach}
	fx.props.add("bl_streak", {"pos": mid, "basis": bs, "dur": life, "s0": Vector3(reach * 0.5, 1.0, maxf(wid * 0.6, 0.12)), "u": u})
	var ul := {"layer": 1, "style": tid, "col_body": body, "col_hot": hot, "intensity": glow * 0.8, "seed": seed_v + 3.0, "len_m": reach}
	fx.props.add("bl_lines", {"pos": mid, "basis": bs, "dur": life, "s0": Vector3(reach * 0.55, 1.0, 1.0 * sz), "u": ul})
	fx.after(life * 0.18, _thrust_tip.bind(tip, d, sid, body, hot, glow, sz, q, life))

func _thrust_tip(tip: Vector3, d: Vector3, sid: int, body: Color, hot: Color, glow: float, sz: float, q: float, life: float) -> void:
	var ur := {"layer": 2, "style": 0, "col_body": body, "col_hot": hot, "intensity": glow, "seed": _rng.randf() * 30.0, "len_m": 1.0}
	var rad := 1.1 * sz
	fx.props.add("bl_ring", {"pos": tip, "dur": clampf(life * 0.9, 0.2, 0.5), "s0": Vector3(rad, 1.0, rad), "u": ur})
	_flash_at(tip, d, sid, sz)
	_spark_at(tip, d + Vector3(0.0, 0.2, 0.0), sid, body, 12.0 * q, 11.0)
	fx.light(tip, body, 2.6, 5.0, 0.12)

# ---------------------------------------------------------------- slash

## mode: arc cross flurry claw ring. Style as for crescent.
func _slash(e: Dictionary, f: Node3D) -> void:
	var mode := String(e.get("mode", "arc"))
	match mode:
		"cross":
			_slash_cuts(e, f, 2)
		"claw":
			_slash_cuts(e, f, 3)
		"flurry":
			_slash_flurry(e, f)
		"ring":
			_slash_arc(e, f, true)
		_:
			_slash_arc(e, f, false)

## A glowing arc (or a full ring) around the fighter at waist height. The bright head runs along it, then it fades.
func _slash_arc(e: Dictionary, f: Node3D, ring: bool) -> void:
	var prio := int(e.get("prio", 1))
	var q := fx.admit(3.0, prio)
	if q < 0.15 and prio < 2:
		return
	var sid := _style_id(e)
	var cols := _stroke_colors(e, f, sid)
	var d := dir(e, f)
	d.y = 0.0
	d = d.normalized() if d.length() > 0.01 else Vector3.FORWARD
	var c := pos(e, f, "root")
	if not e.has("at"):
		c.y += 0.95
	var radius := float(e.get("radius", 3.0 if ring else 2.2)) * size(e)
	var arc_deg := 360.0 if ring else float(e.get("arc", 160.0))
	var tilt := float(e.get("tilt", 0.0 if ring else 18.0))
	var life := dur(e, 0.5 if ring else 0.34)
	var u := _stroke_u(1, sid, cols, gain(e))
	u["arc_h"] = deg_to_rad(arc_deg * 0.5)
	u["taper"] = 0.0 if ring else 1.0
	u["draw"] = 0.5 if ring else 0.38
	u["flip"] = 1.0 if _rng.randf() < 0.5 else 0.0
	var pool := "bl_arc_m" if _is_mixed(sid) else "bl_arc"
	fx.props.add(pool, {"pos": c, "basis": _plane_basis(d, tilt), "dur": life, "s0": Vector3(radius * 0.88, 1.0, radius * 0.88),
		"s1": Vector3(radius * 1.08, 1.0, radius * 1.08), "s_ease": "out", "u": u})
	var hotc: Color = cols[1]
	if ring:
		fx.light(c, hotc if _is_mixed(sid) else cols[0], 2.0, 6.0, 0.15)

## A cross (X) or three claw scratches in front of the fighter, facing the camera.
func _slash_cuts(e: Dictionary, f: Node3D, lines: int) -> void:
	var prio := int(e.get("prio", 1))
	var q := fx.admit(3.0, prio)
	if q < 0.15 and prio < 2:
		return
	var sid := _style_id(e)
	var cols := _stroke_colors(e, f, sid)
	var c := pos(e, f, "target")
	var life := dur(e, 0.45 if lines == 3 else 0.4)
	var half := (1.4 if lines == 3 else 1.6) * size(e)
	var rays := _claw_angles(e, f)
	if lines == 3 and not rays.is_empty():
		_claw_star(e, f, c, rays, sid, cols, life, q)
		return
	var u := _stroke_u(2, sid, cols, gain(e))
	u["nl"] = lines
	u["face_cam"] = 1.0
	u["roll"] = _rng.randf_range(-0.2, 0.2) if lines == 2 else _rng.randf_range(-0.45, 0.45)
	u["draw"] = 0.3
	u["stag"] = 0.14
	u["bend"] = 0.12 if lines == 3 else 0.08
	var pool := "bl_cut_m" if _is_mixed(sid) else "bl_cut"
	fx.props.add(pool, {"pos": c, "dur": life, "s0": Vector3(half, 1.0, half), "u": u})
	var hotc: Color = cols[1]
	var bodyc: Color = cols[1] if _is_mixed(sid) else cols[0]
	fx.after(life * 0.25, _flash_at.bind(c, dir(e, f, "back"), sid, 0.8 * size(e)))
	fx.after(life * 0.2, _spark_at.bind(c, dir(e, f, "back") + Vector3(0, 0.3, 0), sid, bodyc, 12.0 * q, 8.0))
	if sid == 1 or sid == 7 or sid == 3:
		fx.light(c, hotc if _is_mixed(sid) else bodyc, 2.4, 5.0, 0.12)

## Screen plane angles (radians, 0 = right, counter clockwise) of a claw star. `angles` is a list of degrees. `dir` can be a list
## of local vectors (x left, z forward, like `dir`), they are projected on the screen plane. Empty if the entry has neither.
func _claw_angles(e: Dictionary, f: Node3D) -> Array[float]:
	var out: Array[float] = []
	var al: Variant = e.get("angles")
	if al is Array:
		for v in (al as Array):
			out.append(deg_to_rad(float(v)))
		return out
	var dl: Variant = e.get("dir")
	if dl is Array and (dl as Array).size() > 0 and (dl as Array)[0] is Array:
		var cam := fx.get_viewport().get_camera_3d()
		var side := Vector3.RIGHT
		var upv := Vector3.UP
		if cam != null:
			side = cam.global_transform.basis.x
			upv = cam.global_transform.basis.y
		for v in (dl as Array):
			var a: Array = v
			if a.size() < 3:
				continue
			var w := fx.to_world(f, Vector3(float(a[0]), float(a[1]), float(a[2])))
			out.append(atan2(w.dot(upv), w.dot(side)))
	return out

## Several claws that start at one point and run outward at the given angles (e.g. three at 120 degrees).
func _claw_star(e: Dictionary, f: Node3D, c: Vector3, rays: Array[float], sid: int, cols: Array[Color], life: float, q: float) -> void:
	var half := 0.9 * size(e)
	var pool := "bl_cut_m" if _is_mixed(sid) else "bl_cut"
	var cam := fx.get_viewport().get_camera_3d()
	var side := Vector3.RIGHT
	var upv := Vector3.UP
	if cam != null:
		var to_cam := (cam.global_position - c).normalized()
		side = Vector3.UP.cross(to_cam)
		side = side.normalized() if side.length() > 0.001 else Vector3.RIGHT
		upv = to_cam.cross(side)
	for a in rays:
		var u := _stroke_u(2, sid, cols, gain(e))
		u["nl"] = 3
		u["face_cam"] = 1.0
		u["roll"] = a - 1.0                  # the claw lines run along 1 rad when roll is 0
		u["draw"] = 0.3
		u["stag"] = 0.14
		u["bend"] = 0.1
		var at := c + (side * cos(a) + upv * sin(a)) * half
		fx.props.add(pool, {"pos": at, "dur": life, "s0": Vector3(half, 1.0, half), "u": u})
	var hotc: Color = cols[1]
	var bodyc: Color = cols[1] if _is_mixed(sid) else cols[0]
	fx.after(life * 0.2, _flash_at.bind(c, -fx.fwd(f), sid, 0.9 * size(e)))
	fx.after(life * 0.2, _spark_at.bind(c, Vector3.UP, sid, bodyc, 14.0 * q, 8.0))
	if sid == 1 or sid == 7 or sid == 3:
		fx.light(c, hotc if _is_mixed(sid) else bodyc, 2.4, 5.0, 0.12)

## Many short cuts at random spots in a volume around the target, one after another.
func _slash_flurry(e: Dictionary, f: Node3D) -> void:
	var prio := int(e.get("prio", 1))
	var q := fx.admit(6.0, prio)
	if q < 0.15 and prio < 2:
		return
	var sid := _style_id(e)
	var cols := _stroke_colors(e, f, sid)
	var c := pos(e, f, "target")
	var n := clampi(cnt(e, 10, q), 3, 16)
	var radius := float(e.get("radius", 2.0)) * size(e)
	var total := dur(e, 0.5)
	var each := 0.3
	var pool := "bl_cut_m" if _is_mixed(sid) else "bl_cut"
	var glow := gain(e)
	for i in n:
		var u := _stroke_u(2, sid, cols, glow)
		u["nl"] = 1
		u["face_cam"] = 1.0
		u["roll"] = _rng.randf() * TAU
		u["draw"] = 0.3
		u["bend"] = _rng.randf_range(-0.12, 0.12)
		var off := Vector3(_rng.randf_range(-1.0, 1.0), _rng.randf_range(-0.6, 0.8), _rng.randf_range(-1.0, 1.0)) * radius * 0.8
		var half := _rng.randf_range(0.7, 1.2) * (0.7 + 0.3 * radius)
		var delay := (total - each) * float(i) / float(maxi(n - 1, 1))
		var p := {"pos": c + off, "dur": each, "s0": Vector3(half, 1.0, half), "u": u}
		if delay <= 0.001:
			fx.props.add(pool, p)
		else:
			fx.after(delay, _add_prop.bind(pool, p))
		if i % 3 == 0:
			var hit_at := c + off
			var bodyc: Color = cols[1] if _is_mixed(sid) else cols[0]
			if delay <= 0.001:
				_spark_at(hit_at, Vector3.UP, sid, bodyc, 6.0 * q, 6.0)
			else:
				fx.after(delay + each * 0.3, _spark_at.bind(hit_at, Vector3.UP, sid, bodyc, 6.0 * q, 6.0))

func _add_prop(pool: String, p: Dictionary) -> void:
	fx.props.add(pool, p)

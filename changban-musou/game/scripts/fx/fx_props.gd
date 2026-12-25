class_name FxProps
extends RefCounted
## Timed mesh effects from fixed pools (rings, pillars, tornados, walls, spikes, ground circles, telegraphs, ghosts).
## A prop is one MeshInstance3D with its own ShaderMaterial. The shader gets `t` (0..1 life) and `age` (seconds).
## The CPU only moves, scales, and sets a few uniforms each frame. Never create nodes outside pool().
##
##   props.pool("pillar", 3, mesh, "fx_pillar", {"noise": Fx.noise_fbm()})      # in setup(), once
##   var id := props.add("pillar", {"pos": p, "dur": 1.2, "s0": Vector3(0.6, 0.2, 0.6), "s1": Vector3(1, 1, 1),
##       "u": {"col_a": c1, "mode": 0}, "ua": {"intensity": [0.0, 1.0]}})
##
## add() keys:
##   pos: Vector3 world position (default 0).      yaw: float radians around Y.      basis: Basis, replaces yaw.
##   dur: seconds, or 0 for a prop that lives until stop() (then t stays 0 and age grows).
##   s0, s1: Vector3 or float scale at start and end (default 1).    s_ease: ease of the scale ("out").
##   to: Vector3 end position, or vel: Vector3 velocity in m/s.     ease: ease of the move ("out").
##   spin: radians per second around the local Y axis.
##   follow: Node3D to follow, with follow_off: Vector3 (world offset), or follow_anchor: String (anchor name of a fighter).
##   u: static uniforms {name: value}.    ua: animated uniforms {name: [from, to]} (float, Vector2/3, Color), eased with `ease`.
##   hold: seconds that `t` stays at 1 after the end (shader may show a fade); default 0.
## Returns a handle (int). stop(id) hides the prop. update(id, {...}) changes pos, yaw, scale, u.

const EASE_OUT := 0
const EASE_IN := 1
const EASE_INOUT := 2
const EASE_LIN := 3

var _fx: Node3D
var _pools := {}
var _plist: Array = []
var _live: Array[int] = []

func setup(fx: Node3D) -> void:
	_fx = fx

func pool(pname: String, n: int, mesh: Mesh, shader: String, base: Dictionary = {}) -> void:
	var P := {"nodes": [], "mats": [], "st": [], "i": 0, "idx": _plist.size()}
	var sh := load("res://shaders/%s.gdshader" % shader)
	for k in n:
		var m := MeshInstance3D.new()
		m.mesh = mesh
		var mat := ShaderMaterial.new()
		mat.shader = sh
		Fx.bind_glyphs(mat)
		for key in base:
			mat.set_shader_parameter(key, base[key])
		m.material_override = mat
		m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		m.visible = false
		_fx.add_child(m)
		P.nodes.append(m)
		P.mats.append(mat)
		P.st.append({"live": false})
	_pools[pname] = P
	_plist.append(P)

func has_pool(pname: String) -> bool:
	return _pools.has(pname)

static func _ease(k: float, mode: int) -> float:
	k = clampf(k, 0.0, 1.0)
	match mode:
		EASE_OUT:
			return 1.0 - pow(1.0 - k, 3.0)
		EASE_IN:
			return k * k * k
		EASE_INOUT:
			return k * k * (3.0 - 2.0 * k)
	return k

static func _mode(v: Variant) -> int:
	if v is String:
		match String(v):
			"in":
				return EASE_IN
			"inout":
				return EASE_INOUT
			"lin":
				return EASE_LIN
		return EASE_OUT
	return int(v) if v != null else EASE_OUT

static func _vec3(v: Variant, def: Vector3) -> Vector3:
	if v is Vector3:
		return v
	if v is float or v is int:
		return Vector3.ONE * float(v)
	return def

static func lerp_any(a: Variant, b: Variant, k: float) -> Variant:
	if a is float or a is int:
		return lerpf(float(a), float(b), k)
	if a is Color:
		return (a as Color).lerp(b as Color, k)
	if a is Vector3:
		return (a as Vector3).lerp(b as Vector3, k)
	if a is Vector2:
		return (a as Vector2).lerp(b as Vector2, k)
	return b

func add(pname: String, p: Dictionary) -> int:
	var P: Dictionary = _pools.get(pname, {})
	if P.is_empty():
		return -1
	var slot: int = P.i
	P.i = (slot + 1) % P.nodes.size()
	var m: MeshInstance3D = P.nodes[slot]
	var mat: ShaderMaterial = P.mats[slot]
	var id: int = (int(P.idx) << 8) | slot
	var d: float = float(p.get("dur", 1.0))
	var s := {"live": true, "age": 0.0, "dur": maxf(d, 0.001), "inf": d <= 0.0, "hold": float(p.get("hold", 0.0)),
		"pos": p.get("pos", Vector3.ZERO), "yaw": float(p.get("yaw", 0.0)), "basis": p.get("basis", null),
		"s0": _vec3(p.get("s0"), Vector3.ONE), "s1": _vec3(p.get("s1"), _vec3(p.get("s0"), Vector3.ONE)),
		"s_ease": _mode(p.get("s_ease", "out")), "ease": _mode(p.get("ease", "out")),
		"to": p.get("to", null), "vel": p.get("vel", Vector3.ZERO), "spin": float(p.get("spin", 0.0)),
		"follow": p.get("follow", null), "off": p.get("follow_off", Vector3.ZERO), "fixed": null,
		"ua": p.get("ua", {})}
	if s.follow == null and p.has("follow_anchor") and p.has("fighter"):
		s["follow_anchor"] = String(p.follow_anchor)
		s["fighter"] = p.fighter
	var was_live: bool = P.st[slot].get("live", false)
	P.st[slot] = s
	var u: Dictionary = p.get("u", {})
	for key in u:
		mat.set_shader_parameter(key, u[key])
	mat.set_shader_parameter("t", 0.0)
	mat.set_shader_parameter("age", 0.0)
	var ua: Dictionary = s.ua
	for key in ua:
		mat.set_shader_parameter(key, ua[key][0])
	_place(m, s, 0.0)
	m.visible = true
	if not was_live:
		_live.append(id)
	return id

func stop(id: int) -> void:
	if id < 0:
		return
	var P: Dictionary = _plist[id >> 8]
	var slot := id & 255
	var s: Dictionary = P.st[slot]
	if s.live:
		s.live = false
		(P.nodes[slot] as MeshInstance3D).visible = false

func is_live(id: int) -> bool:
	if id < 0:
		return false
	var P: Dictionary = _plist[id >> 8]
	return P.st[id & 255].live

func update(id: int, p: Dictionary) -> void:
	if id < 0:
		return
	var P: Dictionary = _plist[id >> 8]
	var slot := id & 255
	var s: Dictionary = P.st[slot]
	if not s.live:
		return
	if p.has("pos"):
		s.pos = p.pos
		s.to = null
	if p.has("yaw"):
		s.yaw = float(p.yaw)
	if p.has("basis"):
		s.basis = p.basis
	if p.has("scale"):
		s.fixed = _vec3(p.scale, Vector3.ONE)
	var mat: ShaderMaterial = P.mats[slot]
	var u: Dictionary = p.get("u", {})
	for key in u:
		mat.set_shader_parameter(key, u[key])

func _place(m: MeshInstance3D, s: Dictionary, k: float) -> void:
	var e := _ease(k, s.ease)
	var sc: Vector3 = s.fixed if s.fixed != null else (s.s0 as Vector3).lerp(s.s1, _ease(k, s.s_ease))
	var wp: Vector3 = s.pos
	if s.to != null:
		wp = (s.pos as Vector3).lerp(s.to, e)
	else:
		wp = s.pos + s.vel * s.age
	var fo = s.follow
	if fo != null and is_instance_valid(fo):
		wp = (fo as Node3D).global_position + (s.off as Vector3)
	elif s.has("follow_anchor") and is_instance_valid(s.fighter):
		var fx: Fx = _fx as Fx
		wp = fx.anchor(s.fighter, s.follow_anchor) + (s.off as Vector3)
	var b: Basis
	if s.basis != null:
		b = s.basis
	else:
		b = Basis(Vector3.UP, float(s.yaw) + float(s.spin) * float(s.age))
	m.global_transform = Transform3D(Basis(b.x * sc.x, b.y * sc.y, b.z * sc.z), wp)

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
		var m: MeshInstance3D = P.nodes[slot]
		var mat: ShaderMaterial = P.mats[slot]
		s.age += dt
		var k: float = 0.0 if s.inf else s.age / s.dur
		if not s.inf and s.age >= s.dur + s.hold:
			s.live = false
			m.visible = false
			_live.remove_at(i)
			continue
		k = clampf(k, 0.0, 1.0)
		_place(m, s, k)
		mat.set_shader_parameter("t", k)
		mat.set_shader_parameter("age", s.age)
		var ua: Dictionary = s.ua
		if not ua.is_empty():
			var e := _ease(k, s.ease)
			for key in ua:
				var r: Array = ua[key]
				mat.set_shader_parameter(key, lerp_any(r[0], r[1], e))
		i += 1

func clear() -> void:
	for P in _plist:
		for k in P.nodes.size():
			P.st[k].live = false
			(P.nodes[k] as MeshInstance3D).visible = false
	_live.clear()

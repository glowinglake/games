class_name FxState
extends FxModule
## State, warning and world effects (docs/FX_CATALOG.md section 2.5).
##   status     13 states on a fighter (burn freeze poison shock stun slow weak atk_up armor fear regen guard_break sleep)
##   warn       wind-up warning on a fighter (light heavy unblockable musou)
##   telegraph  ground warning of an attack (circle arc line ring cone cross) with an id
##   base       persistent base markers (ring, light column, capture arc) and the capture burst
##   weather    rain snow ash leaves embers fog sand, drawn from quad meshes around the camera
##   screen     full screen effects (flash vignette tint speed_lines ink_border pulse)
## Everything is built in setup(). The status effects are sprite swarms: one mesh of up to 24 camera facing quads whose motion
## and shape come from a vertex shader, so a status costs one or two draw calls and no particles. Weather works the same way.
## Own pools are used for everything that lives longer than a moment (status, telegraph, base), because the ring allocation of
## FxProps and FxRibbons would reuse a slot that is still in use. FxProps and FxRibbons draw only the short warn pieces and shock arcs.

const MAX_FIGHTERS := 10          # fighters with status effects at the same time
const FADE_IN := 0.25
const FADE_OUT := 0.35
const KINDS := ["burn", "freeze", "poison", "shock", "stun", "slow", "weak", "atk_up", "armor", "fear", "regen", "guard_break", "sleep"]
const ALIASES := {"buff_atk": "atk_up", "buff_def": "armor", "def_up": "armor", "atk": "atk_up", "guard_broken": "guard_break"}
const TELE_SHAPES := ["circle", "arc", "line", "ring", "cone", "cross"]
const SCREEN_MODES := ["flash", "vignette", "tint", "speed_lines", "ink_border", "pulse"]
const WEATHER_KINDS := ["rain", "snow", "ash", "leaves", "embers", "fog", "sand"]
const N_TELE := 8
const N_BASE := 12
const N_SCREEN := 3
const WEATHER_FADE := 1.6          # seconds to fade a weather in or out

var _rng := RandomNumberGenerator.new()
var _m_swarm: ArrayMesh
var _m_sphere: SphereMesh
var _m_plane: PlaneMesh
var _m_tube: ArrayMesh
var _m_shards: ArrayMesh
var _m_quad: QuadMesh
var _recipe := {}                  # kind -> Array of part specs
var _pool := {}                    # kind -> Array of slots {"parts": Array, "used": bool}
var _rec := {}                     # fighter instance id (0 = world) -> {"f", "world", "h", "kinds": {kind: entry}}
var _tele: Array = []
var _tele_gen := 0
var _bases: Array = []
var _base_map := {}                # base id -> index in _bases
var _wx := {}                      # weather kind -> {"layers": Array, "k": float, "tgt": float}
var _scr: Array = []
var _warn_spec := {}
var _age := 0.0                    # seconds since setup (real time)
var _wx_kind := ""                 # the weather the game asked for last
var _wx_int := 1.0

# ================================================================ setup

func setup(fx_: Fx) -> void:
	super.setup(fx_)
	_rng.seed = 20261222
	_build_meshes()
	_build_status()
	_build_warn()
	_build_telegraph()
	_build_bases()
	_build_weather()
	_build_screen()

func register(types: Dictionary, presets: Dictionary) -> void:
	types["status"] = _t_status
	types["warn"] = _t_warn
	types["telegraph"] = _t_telegraph
	types["base_capture"] = _t_base_capture
	types["weather"] = _t_weather
	types["screen"] = _t_screen
	for k in KINDS:
		presets["status_" + String(k)] = {"type": "status", "kind": k}
	for k in ["light", "heavy", "unblockable", "musou"]:
		presets["warn_" + String(k)] = {"type": "warn", "kind": k}
	presets["telegraph_circle"] = {"type": "telegraph", "shape": "circle"}
	presets["telegraph_arc"] = {"type": "telegraph", "shape": "arc", "radius": 3.5, "arc": 100.0}
	presets["telegraph_line"] = {"type": "telegraph", "shape": "line"}
	presets["telegraph_ring"] = {"type": "telegraph", "shape": "ring", "radius": 4.0, "inner": 1.8}
	presets["telegraph_cone"] = {"type": "telegraph", "shape": "cone", "radius": 6.0, "inner": 1.2, "arc": 50.0}
	presets["telegraph_cross"] = {"type": "telegraph", "shape": "cross", "length": 7.0}
	presets["base_captured"] = {"type": "base_capture", "team": 0}
	presets["base_lost"] = {"type": "base_capture", "team": 1}
	for k in WEATHER_KINDS:
		presets["weather_" + String(k)] = {"type": "weather", "kind": k}
	presets["screen_flash"] = {"type": "screen", "mode": "flash"}
	presets["screen_vignette"] = {"type": "screen", "mode": "vignette"}
	presets["screen_tint"] = {"type": "screen", "mode": "tint"}
	presets["screen_speed_lines"] = {"type": "screen", "mode": "speed_lines"}
	presets["screen_ink_border"] = {"type": "screen", "mode": "ink_border"}
	presets["screen_pulse"] = {"type": "screen", "mode": "pulse"}

## Stops everything. Fx also calls this once at the end of its start warm up. Then the markers and the weather that the game
## asked for in the first seconds stay (only the warm up pieces go).
func clear() -> void:
	var early := _age < 4.0
	for key in _rec.keys():
		_release_rec(key)
	_rec.clear()
	for s in _tele:
		_tele_hide(s)
	if early:
		var wi: int = _base_map.get("__warm", -1)
		if wi >= 0:
			_base_hide(_bases[wi])
			_base_map.erase("__warm")
	else:
		for b in _bases:
			_base_hide(b)
		_base_map.clear()
	for wk in _wx:
		var w: Dictionary = _wx[wk]
		w["k"] = 0.0
		w["tgt"] = 0.0
		_weather_apply(w, 0.0)
	if early and _wx_kind != "":
		_weather_set(_wx_kind, _wx_int)
	for sc in _scr:
		var sd: Dictionary = sc
		sd["live"] = false
		(sd["rect"] as ColorRect).visible = false

func tick(dt: float, real: float) -> void:
	_age += real
	_tick_status(dt, real)
	_tick_tele(dt, real)
	_tick_bases(real)
	_tick_weather(real)
	_tick_screen(real)

# ================================================================ meshes

func _build_meshes() -> void:
	_m_swarm = _quad_swarm(24, 7, true, AABB(Vector3(-2.5, -0.5, -2.5), Vector3(5.0, 4.5, 5.0)))
	_m_sphere = SphereMesh.new()
	_m_sphere.radius = 1.0
	_m_sphere.height = 2.0
	_m_sphere.radial_segments = 32
	_m_sphere.rings = 16
	_m_plane = PlaneMesh.new()
	_m_plane.size = Vector2(2.0, 2.0)
	_m_tube = _tube_mesh(0.62, 0.62, 2.3, 32, 2)
	_m_shards = _shard_mesh()
	_m_quad = QuadMesh.new()
	_m_quad.size = Vector2(1.0, 1.0)

## A mesh of n separate camera facing quads. The shader moves them: VERTEX.xy is the corner, UV the corner 0..1,
## UV2 two random numbers, COLOR (random, random, index or rank). id_mode: COLOR.b = index / 255, else rank 0..1.
func _quad_swarm(n: int, seed_v: int, id_mode: bool, bounds: AABB) -> ArrayMesh:
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_v
	var vs := PackedVector3Array()
	var uvs := PackedVector2Array()
	var uv2s := PackedVector2Array()
	var cs := PackedColorArray()
	var idx := PackedInt32Array()
	var cx := PackedFloat32Array([-0.5, 0.5, 0.5, -0.5])
	var cy := PackedFloat32Array([-0.5, -0.5, 0.5, 0.5])
	for i in n:
		var ra := rng.randf()
		var rb := rng.randf()
		var rc := rng.randf()
		var rd := rng.randf()
		var rank := float(i) / float(maxi(n - 1, 1))
		if id_mode:
			rank = float(i) / 255.0
		var b := i * 4
		for k in 4:
			vs.append(Vector3(cx[k], cy[k], 0.0))
			uvs.append(Vector2(cx[k] + 0.5, cy[k] + 0.5))
			uv2s.append(Vector2(ra, rb))
			cs.append(Color(rc, rd, rank, 1.0))
		idx.append_array(PackedInt32Array([b, b + 1, b + 2, b, b + 2, b + 3]))
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = vs
	arr[Mesh.ARRAY_TEX_UV] = uvs
	arr[Mesh.ARRAY_TEX_UV2] = uv2s
	arr[Mesh.ARRAY_COLOR] = cs
	arr[Mesh.ARRAY_INDEX] = idx
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	m.custom_aabb = bounds
	return m

## Open tube, UV.x around, UV.y 0 at the bottom to 1 at the top.
func _tube_mesh(r0: float, r1: float, hgt: float, seg: int, rows: int) -> ArrayMesh:
	var vs := PackedVector3Array()
	var nr := PackedVector3Array()
	var uvs := PackedVector2Array()
	var idx := PackedInt32Array()
	for j in rows + 1:
		var fj := float(j) / float(rows)
		var rad := lerpf(r0, r1, fj)
		for i in seg + 1:
			var a := float(i) / float(seg) * TAU
			vs.append(Vector3(cos(a) * rad, fj * hgt, sin(a) * rad))
			nr.append(Vector3(cos(a), 0.0, sin(a)))
			uvs.append(Vector2(float(i) / float(seg), fj))
	for j in rows:
		for i in seg:
			var a0 := j * (seg + 1) + i
			var b0 := a0 + seg + 1
			idx.append_array(PackedInt32Array([a0, a0 + 1, b0, a0 + 1, b0 + 1, b0]))
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = vs
	arr[Mesh.ARRAY_NORMAL] = nr
	arr[Mesh.ARRAY_TEX_UV] = uvs
	arr[Mesh.ARRAY_INDEX] = idx
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	return m

## Ice crystals around the feet and shoulders: elongated five sided bipyramids with flat normals. UV.x is a random per crystal.
func _shard_mesh() -> ArrayMesh:
	var rng := RandomNumberGenerator.new()
	rng.seed = 12
	var vs := PackedVector3Array()
	var nr := PackedVector3Array()
	var uvs := PackedVector2Array()
	var idx := PackedInt32Array()
	var specs: Array = []
	for i in 9:
		var a := TAU * (float(i) + rng.randf_range(-0.25, 0.25)) / 9.0
		var rd := rng.randf_range(0.5, 0.78)
		var ax := Vector3(cos(a) * 0.55, 1.0, sin(a) * 0.55).normalized()
		specs.append([Vector3(cos(a) * rd, 0.0, sin(a) * rd), ax, rng.randf_range(0.55, 1.15), rng.randf_range(0.07, 0.12)])
	for i in 4:
		var a := TAU * (float(i) + 0.5) / 4.0 + rng.randf_range(-0.3, 0.3)
		var ax := Vector3(cos(a), 0.8, sin(a)).normalized()
		specs.append([Vector3(cos(a) * 0.42, rng.randf_range(1.0, 1.35), sin(a) * 0.42), ax, rng.randf_range(0.4, 0.7), rng.randf_range(0.06, 0.09)])
	for sp in specs:
		var s: Array = sp
		var base: Vector3 = s[0]
		var ax: Vector3 = s[1]
		var ln: float = s[2]
		var rr: float = s[3]
		var tip := base + ax * ln
		var tail := base - ax * ln * 0.12
		var mid := base + ax * ln * 0.25
		var ref := Vector3.UP if absf(ax.y) < 0.9 else Vector3.RIGHT
		var t1 := ax.cross(ref).normalized()
		var t2 := ax.cross(t1)
		var ring: Array[Vector3] = []
		for i in 5:
			var ph := float(i) / 5.0 * TAU
			ring.append(mid + (t1 * cos(ph) + t2 * sin(ph)) * rr)
		var rid := rng.randf()
		for i in 5:
			var r0 := ring[i]
			var r1 := ring[(i + 1) % 5]
			_tri(vs, nr, uvs, idx, tip, r1, r0, mid, rid)
			_tri(vs, nr, uvs, idx, tail, r0, r1, mid, rid)
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = vs
	arr[Mesh.ARRAY_NORMAL] = nr
	arr[Mesh.ARRAY_TEX_UV] = uvs
	arr[Mesh.ARRAY_INDEX] = idx
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	return m

## One flat triangle that faces away from `mid`. Godot front faces are clockwise.
func _tri(vs: PackedVector3Array, nr: PackedVector3Array, uvs: PackedVector2Array, idx: PackedInt32Array, a: Vector3, b: Vector3, c: Vector3, mid: Vector3, rid: float) -> void:
	var cen := (a + b + c) / 3.0
	var outward := cen - mid
	var g := (b - a).cross(c - a)
	var p1 := b
	var p2 := c
	if g.dot(outward) > 0.0:
		p1 = c
		p2 = b
		g = -g
	var n := (-g).normalized()
	var base := vs.size()
	vs.append(a)
	vs.append(p1)
	vs.append(p2)
	for k in 3:
		nr.append(n)
		uvs.append(Vector2(rid, 0.0))
	idx.append_array(PackedInt32Array([base, base + 1, base + 2]))

# ================================================================ status

func _sp(role: String, u: Dictionary, sc: Vector3 = Vector3.ONE, y: float = 0.0, agu: String = "") -> Dictionary:
	return {"r": role, "u": u, "sc": sc, "y": y, "agu": agu}

func _make_recipes() -> Dictionary:
	var r := {}
	r["burn"] = [_sp("add", {"style": 8, "count": 14, "col_a": Color(1.0, 0.82, 0.38), "col_b": Color(1.0, 0.42, 0.05),
		"col_c": Color(0.6, 0.05, 0.0), "intensity": 1.25})]
	r["freeze"] = [
		_sp("shell", {"part": 0, "inv_rad": Vector3(1.0 / 0.62, 1.0 / 0.98, 1.0 / 0.62)}, Vector3(0.62, 0.98, 0.62), 0.95),
		_sp("shard", {"part": 1}),
		_sp("mix", {"style": 10, "count": 9, "col_a": Color(0.9, 0.98, 1.0), "col_b": Color(0.62, 0.85, 1.0),
			"col_c": Color(0.35, 0.6, 0.85), "intensity": 0.95})]
	r["poison"] = [_sp("mix", {"style": 7, "count": 14, "col_a": Color(0.6, 1.0, 0.25), "col_b": Color(0.25, 0.75, 0.12),
		"col_c": Color(0.05, 0.3, 0.05), "intensity": 1.3})]
	r["shock"] = [_sp("add", {"style": 9, "count": 10, "col_a": Color(1.0, 1.0, 1.0), "col_b": Color(0.35, 0.55, 1.0),
		"col_c": Color(0.1, 0.2, 0.8), "intensity": 2.4})]
	r["stun"] = [
		_sp("add", {"style": 0, "count": 5, "col_a": Color(1.0, 0.97, 0.7), "col_b": Color(1.0, 0.78, 0.2),
			"col_c": Color(0.6, 0.3, 0.0), "intensity": 1.6}),
		_sp("ring", {"mode": 3, "col_a": Color(1.0, 0.96, 0.7), "col_b": Color(1.0, 0.8, 0.25), "intensity": 1.1}, Vector3(0.55, 1.0, 0.55), 1.93)]
	r["slow"] = [
		_sp("ring", {"mode": 0, "col_a": Color(0.82, 0.94, 1.0), "col_b": Color(0.25, 0.56, 1.0), "col_c": Color(0.05, 0.12, 0.4),
			"intensity": 1.3}, Vector3(1.15, 1.0, 1.15), 0.04),
		_sp("add", {"style": 6, "count": 12, "col_a": Color(1.0, 1.0, 1.0), "col_b": Color(0.4, 0.7, 1.0),
			"col_c": Color(0.1, 0.3, 0.7), "intensity": 1.8})]
	r["weak"] = [
		_sp("ring", {"mode": 1, "col_a": Color(0.78, 0.8, 0.85), "col_b": Color(0.52, 0.55, 0.62), "col_c": Color(0.18, 0.2, 0.25),
			"intensity": 1.1}, Vector3(0.55, 1.0, 0.55), 2.0),
		_sp("mix", {"style": 4, "count": 6, "col_a": Color(0.86, 0.88, 0.92), "col_b": Color(0.55, 0.58, 0.65),
			"col_c": Color(0.12, 0.13, 0.16), "intensity": 1.0})]
	r["atk_up"] = [
		_sp("column", {"mode": 0, "col_a": Color(1.0, 0.85, 0.5), "col_b": Color(1.0, 0.18, 0.06), "intensity": 1.4}),
		_sp("add", {"style": 3, "count": 12, "col_a": Color(1.0, 0.88, 0.55), "col_b": Color(1.0, 0.2, 0.07),
			"col_c": Color(0.5, 0.0, 0.0), "intensity": 2.0})]
	r["armor"] = [_sp("shield", {"col_a": Color(1.0, 0.93, 0.62), "col_b": Color(1.0, 0.68, 0.16), "intensity": 1.0},
		Vector3(0.8, 1.08, 0.8), 0.97)]
	r["fear"] = [_sp("mix", {"style": 5, "count": 9, "col_a": Color(0.92, 0.55, 1.0), "col_b": Color(0.55, 0.15, 0.85),
		"col_c": Color(0.1, 0.0, 0.18), "intensity": 1.5})]
	r["regen"] = [
		_sp("column", {"mode": 1, "col_a": Color(0.85, 1.0, 0.8), "col_b": Color(0.25, 0.9, 0.35), "intensity": 1.2}),
		_sp("add", {"style": 2, "count": 10, "col_a": Color(0.88, 1.0, 0.84), "col_b": Color(0.3, 0.92, 0.4),
			"col_c": Color(0.05, 0.4, 0.15), "intensity": 1.8})]
	r["guard_break"] = [
		_sp("ring", {"mode": 2, "col_a": Color(1.0, 1.0, 0.95), "col_b": Color(1.0, 0.55, 0.12), "col_c": Color(0.5, 0.12, 0.0),
			"intensity": 1.6}, Vector3(1.5, 1.0, 1.5), 0.04, "age"),
		_sp("add", {"style": 11, "count": 14, "col_a": Color(1.0, 1.0, 0.95), "col_b": Color(1.0, 0.75, 0.25),
			"col_c": Color(0.5, 0.25, 0.0), "intensity": 2.0}, Vector3.ONE, 0.0, "burst_age")]
	r["sleep"] = [_sp("add", {"style": 1, "count": 4, "col_a": Color(0.9, 0.95, 1.0), "col_b": Color(0.55, 0.65, 1.0),
		"col_c": Color(0.2, 0.2, 0.6), "intensity": 1.8})]
	return r

func _build_status() -> void:
	_recipe = _make_recipes()
	for kind in KINDS:
		var specs: Array = _recipe[kind]
		var slots: Array = []
		for i in MAX_FIGHTERS:
			var parts: Array = []
			for sp in specs:
				parts.append(_make_part(sp))
			slots.append({"parts": parts, "used": false})
		_pool[kind] = slots
	fx.ribbons.pool("st_arc", 24)

func _make_part(sp: Dictionary) -> Dictionary:
	var role: String = sp["r"]
	var mesh: Mesh = _m_tube
	var shader := "fx_status_column"
	if role == "add":
		mesh = _m_swarm
		shader = "fx_status_swarm"
	elif role == "mix":
		mesh = _m_swarm
		shader = "fx_status_swarm_mix"
	elif role == "shell":
		mesh = _m_sphere
		shader = "fx_status_shell"
	elif role == "shard":
		mesh = _m_shards
		shader = "fx_status_shell"
	elif role == "shield":
		mesh = _m_sphere
		shader = "fx_status_shield"
	elif role == "ring":
		mesh = _m_plane
		shader = "fx_status_ring"
	var mat := fx.sm(shader, {"noise": Fx.noise_fbm(), "sun_dir": fx.sun_dir()})
	var u: Dictionary = sp["u"]
	for key in u:
		mat.set_shader_parameter(key, u[key])
	var n := MeshInstance3D.new()
	n.mesh = mesh
	n.material_override = mat
	n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	n.visible = false
	fx.add_child(n)
	return {"n": n, "m": mat, "role": role, "sc": sp["sc"], "y": float(sp["y"]), "agu": String(sp["agu"]), "cnt": int(u.get("count", 0))}

func _alias(kind: String) -> String:
	return String(ALIASES.get(kind, kind))

func _height(f: Node3D) -> float:
	if f != null:
		var d: Variant = f.get("data")
		if d is Dictionary:
			return clampf(float((d as Dictionary).get("height", 1.0)), 0.5, 2.5)
	return 1.0

## Engine call: start (or refresh) a state on a fighter. time 0 = until status_off.
func status(f: Node3D, kind: String, time: float) -> void:
	var k := _alias(kind)
	if not _pool.has(k):
		return
	var world := f == null
	if not world and not is_instance_valid(f):
		return
	var key := 0
	if not world:
		key = f.get_instance_id()
	var rec: Dictionary = _rec.get(key, {})
	if rec.is_empty():
		if _rec.size() >= MAX_FIGHTERS:
			return
		rec = {"f": f, "world": world, "h": _height(f), "kinds": {}}
		_rec[key] = rec
	var kinds: Dictionary = rec["kinds"]
	if kinds.has(k):
		var old: Dictionary = kinds[k]
		old["off"] = false
		if time <= 0.0:
			old["inf"] = true
		else:
			old["inf"] = false
			old["left"] = maxf(float(old["left"]), time)
		return
	var q := fx.admit(3.0, 1)
	var slot := {}
	if q >= 0.15:
		slot = _take_slot(k)
	if slot.is_empty():
		if kinds.is_empty():
			_rec.erase(key)
		return
	_activate(slot, q)
	var ent := {"slot": slot, "left": time, "inf": time <= 0.0, "fade": 0.0, "fshown": -1.0, "off": false, "age": 0.0, "arc": 0.1}
	kinds[k] = ent
	_status_start(k, _rec_pos(rec), float(rec["h"]), q)

func status_off(f: Node3D, kind: String) -> void:
	var rec := _rec_of(f)
	if rec.is_empty():
		return
	var kinds: Dictionary = rec["kinds"]
	var k := _alias(kind)
	if kinds.has(k):
		var ent: Dictionary = kinds[k]
		ent["off"] = true

func status_clear(f: Node3D) -> void:
	var rec := _rec_of(f)
	if rec.is_empty():
		return
	var kinds: Dictionary = rec["kinds"]
	for k in kinds:
		var ent: Dictionary = kinds[k]
		ent["off"] = true

func _rec_of(f: Node3D) -> Dictionary:
	var key := 0
	if f != null:
		if not is_instance_valid(f):
			return {}
		key = f.get_instance_id()
	return _rec.get(key, {})

func _rec_pos(rec: Dictionary) -> Vector3:
	if bool(rec["world"]):
		return fx.origin
	var fo: Variant = rec["f"]
	if is_instance_valid(fo):
		return (fo as Node3D).global_position
	return fx.origin

func _take_slot(kind: String) -> Dictionary:
	var slots: Array = _pool[kind]
	for s in slots:
		var sd: Dictionary = s
		if not sd["used"]:
			return sd
	return {}

func _activate(slot: Dictionary, q: float) -> void:
	slot["used"] = true
	var parts: Array = slot["parts"]
	for p in parts:
		var part: Dictionary = p
		var m: ShaderMaterial = part["m"]
		m.set_shader_parameter("fade", 0.0)
		var role: String = part["role"]
		if role == "add" or role == "mix":
			m.set_shader_parameter("seed", _rng.randf() * 60.0)
			m.set_shader_parameter("count", maxi(2, int(round(float(part["cnt"]) * lerpf(0.55, 1.0, q)))))
		if String(part["agu"]) != "":
			m.set_shader_parameter(String(part["agu"]), 0.0)
		if role == "shield":
			m.set_shader_parameter("flash", 1.0)
		(part["n"] as MeshInstance3D).visible = true

func _release_slot(slot: Dictionary) -> void:
	slot["used"] = false
	for p in slot["parts"]:
		((p as Dictionary)["n"] as MeshInstance3D).visible = false

func _release_rec(key: int) -> void:
	var rec: Dictionary = _rec.get(key, {})
	if rec.is_empty():
		return
	var kinds: Dictionary = rec["kinds"]
	for k in kinds:
		var ent: Dictionary = kinds[k]
		_release_slot(ent["slot"])
	kinds.clear()

## One-time burst when a state starts.
func _status_start(kind: String, p: Vector3, h: float, q: float) -> void:
	if kind == "guard_break":
		fx.emit("spark", p + Vector3(0.0, 1.1 * h, 0.0), {"dir": Vector3.UP, "cone": 1.3, "cone_pow": 0.8, "speed": Vector2(3.0, 9.0),
			"count": 26.0 * q, "life": Vector2(0.25, 0.6), "psize": Vector2(0.7, 1.3), "stagger": 0.02, "disc_r": 0.3 * h,
			"tint": Vector3(1.0, 0.85, 0.6)})
		fx.emit("flash", p + Vector3(0.0, 1.1 * h, 0.0), {"dir": Vector3.UP, "cone": 0.2, "count": 2.0, "life": Vector2(0.1, 0.14),
			"psize": Vector2(1.6, 2.0)})
		fx.light(p + Vector3(0.0, 1.2 * h, 0.0), Color(1.0, 0.7, 0.3), 4.0, 5.0, 0.2)
	elif kind == "freeze":
		fx.emit("spark_c", p + Vector3(0.0, 0.9 * h, 0.0), {"dir": Vector3.UP, "cone": 1.4, "cone_pow": 0.8, "speed": Vector2(1.5, 6.0),
			"count": 22.0 * q, "life": Vector2(0.25, 0.6), "psize": Vector2(0.6, 1.1), "stagger": 0.03, "disc_r": 0.4 * h,
			"tint": Vector3(0.8, 1.0, 1.2)})
		fx.light(p + Vector3(0.0, 1.0 * h, 0.0), Color(0.6, 0.85, 1.0), 3.0, 4.5, 0.25)

func _tick_status(dt: float, real: float) -> void:
	if _rec.is_empty():
		return
	var drop_keys: Array = []
	for key in _rec:
		var rec: Dictionary = _rec[key]
		var world: bool = rec["world"]
		var f: Node3D = null
		var alive_f := true
		if not world:
			var fo: Variant = rec["f"]
			if not is_instance_valid(fo):
				_release_rec(int(key))
				drop_keys.append(key)
				continue
			f = fo as Node3D
			if f.has_method("alive"):
				alive_f = bool(f.call("alive"))
		var p := fx.origin if world else f.global_position
		var shown := world or f.is_visible_in_tree()
		var h: float = rec["h"]
		var kinds: Dictionary = rec["kinds"]
		var gone: Array = []
		for k in kinds:
			var ent: Dictionary = kinds[k]
			if not alive_f:
				ent["off"] = true
			if not bool(ent["off"]):
				if not bool(ent["inf"]):
					ent["left"] = float(ent["left"]) - dt
					if float(ent["left"]) <= 0.0:
						ent["off"] = true
			var fd := float(ent["fade"])
			if bool(ent["off"]):
				fd = maxf(fd - real / FADE_OUT, 0.0)
			else:
				fd = minf(fd + real / FADE_IN, 1.0)
			ent["fade"] = fd
			ent["age"] = float(ent["age"]) + real
			if bool(ent["off"]) and fd <= 0.0:
				gone.append(k)
				continue
			var changed := absf(fd - float(ent["fshown"])) > 0.002
			if changed:
				ent["fshown"] = fd
			var slot: Dictionary = ent["slot"]
			for pt in slot["parts"]:
				_upd_part(pt, ent, p, h, shown, changed)
			if String(k) == "shock" and fd > 0.4 and shown:
				ent["arc"] = float(ent["arc"]) - dt
				if float(ent["arc"]) <= 0.0:
					ent["arc"] = _rng.randf_range(0.06, 0.2)
					_spawn_arc(f, p, h)
		for k in gone:
			var ent2: Dictionary = kinds[k]
			_release_slot(ent2["slot"])
			kinds.erase(k)
		if kinds.is_empty():
			drop_keys.append(key)
	for key in drop_keys:
		_rec.erase(key)

func _upd_part(pt: Dictionary, ent: Dictionary, p: Vector3, h: float, shown: bool, changed: bool) -> void:
	var n: MeshInstance3D = pt["n"]
	n.visible = shown
	if not shown:
		return
	var sc: Vector3 = pt["sc"]
	n.global_transform = Transform3D(Basis.from_scale(sc * h), p + Vector3(0.0, float(pt["y"]) * h, 0.0))
	var m: ShaderMaterial = pt["m"]
	if changed:
		m.set_shader_parameter("fade", float(ent["fade"]))
	var agu: String = pt["agu"]
	if agu != "":
		m.set_shader_parameter(agu, float(ent["age"]))
	if String(pt["role"]) == "shield":
		m.set_shader_parameter("flash", clampf(1.0 - float(ent["age"]) * 2.2, 0.0, 1.0))

## A short lightning arc around the body. It follows the fighter for its 0.15 s of life.
func _spawn_arc(f: Node3D, p: Vector3, h: float) -> void:
	var q := fx.admit(0.4, 0)
	if q < 0.15:
		return
	var offs := PackedVector3Array()
	var a0 := _rng.randf() * TAU
	var y0 := _rng.randf_range(0.25, 1.7) * h
	var rad := _rng.randf_range(0.34, 0.62) * h
	var span := _rng.randf_range(0.8, 1.7)
	var dy := _rng.randf_range(-0.6, 0.6) * h
	var n := 6
	for i in n:
		var k := float(i) / float(n - 1)
		var a := a0 + span * k
		var rj := rad * (1.0 + _rng.randf_range(-0.14, 0.14))
		var y := y0 + dy * k + _rng.randf_range(-0.08, 0.08) * h
		offs.append(Vector3(cos(a) * rj, y, sin(a) * rj))
	var holder: Variant = f
	var fallback := p
	var upd := func(_id: int, _age: float, _kk: float) -> PackedVector4Array:
		return _arc_points(holder, fallback, offs)
	fx.ribbons.add("st_arc", {"mode": 1, "dur": 0.15, "width": 0.05 * h, "intensity": 2.6,
		"col_a": Color(1.6, 1.8, 2.2), "col_b": Color(0.45, 0.65, 1.0), "col_c": Color(0.15, 0.25, 0.9),
		"points": _arc_points(holder, fallback, offs), "update": upd})

static func _arc_points(holder: Variant, fallback: Vector3, offs: PackedVector3Array) -> PackedVector4Array:
	var base := fallback
	if is_instance_valid(holder):
		base = (holder as Node3D).global_position
	var out := PackedVector4Array()
	var n := offs.size()
	for i in n:
		var w := 0.25 + 0.75 * sin(PI * float(i) / float(maxi(n - 1, 1)))
		var o := offs[i]
		out.append(Vector4(base.x + o.x, base.y + o.y, base.z + o.z, w))
	return out

# ================================================================ warn

func _build_warn() -> void:
	fx.props.pool("st_wflare", 12, _m_quad, "fx_warn_glyph")
	fx.props.pool("st_wglyph", 8, _m_quad, "fx_warn_glyph")
	fx.props.pool("st_wring", 12, _m_plane, "fx_warn_ring")
	# ring mode, ring radius at the start and at the end (m), flare size at the start and at the end (m), colors
	_warn_spec = {
		"light": {"mode": 0, "r0": 1.5, "r1": 0.8, "f0": 0.5, "f1": 0.85, "a": Color(1.0, 0.95, 0.72), "b": Color(1.0, 0.82, 0.4), "gain": 1.4},
		"heavy": {"mode": 1, "r0": 2.7, "r1": 1.1, "f0": 0.75, "f1": 1.3, "a": Color(1.0, 0.85, 0.55), "b": Color(1.0, 0.45, 0.1), "gain": 1.6},
		"unblockable": {"mode": 2, "r0": 3.0, "r1": 1.2, "f0": 0.85, "f1": 1.5, "a": Color(1.0, 0.8, 0.7), "b": Color(1.0, 0.08, 0.05), "gain": 1.7},
		"musou": {"mode": 3, "r0": 0.6, "r1": 3.8, "f0": 0.95, "f1": 1.8, "a": Color(0.95, 0.8, 1.0), "b": Color(0.65, 0.2, 1.0), "gain": 1.7}}

## Engine call: a short wind-up warning on a fighter.
func warn(f: Node3D, kind: String, time: float) -> void:
	var q := fx.admit(3.0, 2)
	var k := kind if _warn_spec.has(kind) else "light"
	var sp: Dictionary = _warn_spec[k]
	var tm := maxf(time, 0.15)
	var fo: Node3D = f if (f != null and is_instance_valid(f)) else null
	var feet := fx.anchor(fo, "feet")
	var ca: Color = sp["a"]
	var cb: Color = sp["b"]
	var gn: float = sp["gain"]
	var r0: float = sp["r0"]
	var r1: float = sp["r1"]
	var ring := {"pos": Vector3(feet.x, 0.03, feet.z), "dur": tm, "s0": Vector3(r0, 1.0, r0), "s1": Vector3(r1, 1.0, r1), "s_ease": "lin",
		"u": {"mode": int(sp["mode"]), "col_a": ca, "col_b": cb, "intensity": gn}}
	if fo != null:
		ring["follow"] = fo
		ring["follow_off"] = Vector3(0.0, 0.03, 0.0)
	fx.props.add("st_wring", ring)
	var hand := fx.anchor(fo, "hand_r")
	var flare := {"pos": hand, "dur": tm, "s0": float(sp["f0"]), "s1": float(sp["f1"]), "s_ease": "lin",
		"u": {"mode": 0, "col_a": ca, "col_b": cb, "intensity": gn}}
	if fo != null:
		flare["follow_anchor"] = "hand_r"
		flare["fighter"] = fo
	fx.props.add("st_wflare", flare)
	if k == "unblockable":
		var head := fx.anchor(fo, "head") + Vector3(0.0, 0.8, 0.0)
		var gl := {"pos": head, "dur": maxf(tm, 0.3), "s0": 0.8, "s1": 1.15, "s_ease": "lin",
			"u": {"mode": 1, "col_a": Color(1.0, 0.93, 0.85), "col_b": Color(1.0, 0.1, 0.05), "intensity": 1.2,
				"pulses": clampf(round(tm * 6.0), 2.0, 4.0)}}
		if fo != null:
			gl["follow_anchor"] = "head"
			gl["fighter"] = fo
			gl["follow_off"] = Vector3(0.0, 0.8, 0.0)
		fx.props.add("st_wglyph", gl)
	if k == "heavy" or k == "unblockable" or k == "musou":
		fx.light(hand, cb, 2.0 * q, 3.5, 0.2)

# ================================================================ telegraph

func _build_telegraph() -> void:
	for i in N_TELE:
		var mat := fx.sm("fx_telegraph")
		var n := MeshInstance3D.new()
		n.mesh = _m_plane
		n.material_override = mat
		n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		n.visible = false
		fx.add_child(n)
		_tele.append({"n": n, "m": mat, "live": false, "gen": 0, "age": 0.0, "time": 0.8, "fill": 0.0, "auto": true, "ending": false,
			"fade": 0.0, "pos": Vector3.ZERO, "yaw": 0.0, "off": Vector3.ZERO, "c0": Vector2.ZERO, "ext": 3.0, "follow": null, "idle": 0.0, "dirty": true})

## Engine call: a ground warning. Returns an id for telegraph_set and telegraph_end.
func telegraph(e: Dictionary, f: Node3D) -> int:
	var fo: Node3D = f if (f != null and is_instance_valid(f)) else null
	var q := fx.admit(2.0, 2)
	var sc := size(e)
	var shape := maxi(TELE_SHAPES.find(String(e.get("shape", "circle"))), 0)
	var radius := float(e.get("radius", 3.0)) * sc
	var arc := clampf(float(e.get("arc", 90.0)), 5.0, 340.0)
	var length := float(e.get("length", 6.0)) * sc
	var width := float(e.get("width", 1.5)) * sc
	var inner := float(e.get("inner", 1.5)) * sc
	var tm := dur(e, 0.8)
	# plane half size and its center (x lateral, y forward) relative to the shape origin
	var ext := radius * 1.08 + 0.2
	var c0 := Vector2.ZERO
	if shape == 2:
		ext = maxf(length * 0.5, width * 0.5) * 1.1 + 0.3
		c0 = Vector2(0.0, length * 0.5)
	elif shape == 4:
		var hw := tan(deg_to_rad(minf(arc, 140.0) * 0.5)) * radius
		ext = maxf(radius, hw) * 1.08 + 0.2
	elif shape == 5:
		ext = length * 0.5 * 1.08 + 0.2
	var slot := _tele_take()
	var s: Dictionary = _tele[slot]
	_tele_gen += 1
	s["gen"] = _tele_gen
	s["live"] = true
	s["age"] = 0.0
	s["time"] = tm
	s["fill"] = 0.0
	s["auto"] = true
	s["ending"] = false
	s["fade"] = 0.0
	s["idle"] = 0.0
	s["ext"] = ext
	s["c0"] = c0
	s["dirty"] = true
	var p := fx.place(e, fo, "feet")
	var d := fx.dir_of(e, fo)
	d.y = 0.0
	s["pos"] = Vector3(p.x, 0.04, p.z)
	s["yaw"] = atan2(d.x, d.z) if d.length() > 0.001 else fx.yaw_of(fo)
	if bool(e.get("follow", false)) and fo != null:
		s["follow"] = fo
		s["off"] = Vector3(p.x, 0.0, p.z) - fo.global_position
	else:
		s["follow"] = null
	var col_a := Color(1.0, 0.16, 0.08)
	var col_b := Color(1.0, 0.5, 0.12)
	if e.has("color"):
		col_a = fx.col(e, "color", fo, "red")
		col_b = col_a.lightened(0.35)
	if e.has("color2"):
		col_b = fx.col(e, "color2", fo, "fx2")
	var m: ShaderMaterial = s["m"]
	m.set_shader_parameter("shape", shape)
	m.set_shader_parameter("fill", 0.0)
	m.set_shader_parameter("radius", radius)
	m.set_shader_parameter("inner", inner)
	m.set_shader_parameter("arc", arc)
	m.set_shader_parameter("len_m", length)
	m.set_shader_parameter("wid_m", width)
	m.set_shader_parameter("ext", ext)
	m.set_shader_parameter("c0", c0)
	m.set_shader_parameter("fade", 0.0)
	m.set_shader_parameter("intensity", gain(e) * (0.8 + 0.4 * q))
	m.set_shader_parameter("col_a", col_a)
	m.set_shader_parameter("col_b", col_b)
	_tele_place(s)
	(s["n"] as MeshInstance3D).visible = true
	return (_tele_gen << 4) | slot

func telegraph_set(id: int, at: Vector3, d: Vector3, fill: float) -> void:
	var s := _tele_get(id)
	if s.is_empty():
		return
	s["pos"] = Vector3(at.x, 0.04, at.z)
	var dd := Vector3(d.x, 0.0, d.z)
	if dd.length() > 0.001:
		s["yaw"] = atan2(dd.x, dd.z)
	if fill >= 0.0:
		s["auto"] = false
		s["fill"] = clampf(fill, 0.0, 1.0)
	s["follow"] = null
	s["idle"] = 0.0
	s["dirty"] = true

func telegraph_end(id: int) -> void:
	var s := _tele_get(id)
	if s.is_empty():
		return
	s["ending"] = true

func _tele_get(id: int) -> Dictionary:
	if id < 0:
		return {}
	var slot := id & 15
	if slot >= _tele.size():
		return {}
	var s: Dictionary = _tele[slot]
	if not bool(s["live"]) or int(s["gen"]) != (id >> 4):
		return {}
	return s

func _tele_take() -> int:
	var best := 0
	var best_age := -1.0
	for i in _tele.size():
		var s: Dictionary = _tele[i]
		if not bool(s["live"]):
			return i
		if float(s["age"]) > best_age:
			best_age = float(s["age"])
			best = i
	return best

func _tele_place(s: Dictionary) -> void:
	var ext: float = s["ext"]
	var yaw: float = s["yaw"]
	var c0: Vector2 = s["c0"]
	var b := Basis(Vector3.UP, yaw)
	var origin: Vector3 = s["pos"]
	var n: MeshInstance3D = s["n"]
	n.global_transform = Transform3D(b * Basis.from_scale(Vector3(ext, 1.0, ext)), origin + b * Vector3(c0.x, 0.0, c0.y))

func _tele_hide(s: Dictionary) -> void:
	s["live"] = false
	(s["n"] as MeshInstance3D).visible = false

func _tick_tele(dt: float, real: float) -> void:
	for sv in _tele:
		var s: Dictionary = sv
		if not bool(s["live"]):
			continue
		s["age"] = float(s["age"]) + dt
		s["idle"] = float(s["idle"]) + dt
		var fo: Variant = s["follow"]
		if fo != null:
			if is_instance_valid(fo):
				var np := (fo as Node3D).global_position + (s["off"] as Vector3)
				s["pos"] = Vector3(np.x, 0.04, np.z)
				s["dirty"] = true
			else:
				s["follow"] = null
		var m: ShaderMaterial = s["m"]
		var tm := float(s["time"])
		if bool(s["auto"]):
			s["fill"] = minf(float(s["age"]) / tm, 1.0)
			if float(s["age"]) >= tm + 0.2:
				s["ending"] = true
		elif float(s["idle"]) > 1.5:
			s["ending"] = true
		var fd := float(s["fade"])
		if bool(s["ending"]):
			fd = maxf(fd - real / 0.15, 0.0)
		else:
			fd = minf(fd + real / 0.08, 1.0)
		s["fade"] = fd
		if bool(s["ending"]) and fd <= 0.0:
			_tele_hide(s)
			continue
		m.set_shader_parameter("fill", float(s["fill"]))
		m.set_shader_parameter("fade", fd)
		if bool(s["dirty"]):
			s["dirty"] = false
			_tele_place(s)

# ================================================================ bases

func _build_bases() -> void:
	var bm := _base_mesh()
	# Slow embers that drift up from the ring of a base. Own pool, so that the other effects keep their slots.
	var ember := fx.sm("fx_spark", {"hot": Color(2.2, 1.1, 0.5), "cold": Color(1.0, 0.3, 0.08), "width": 0.05, "min_len": 0.07, "boost": 1.6, "flicker": 0.5})
	fx.pool_new("b_ember", 6, 40, 6.0, fx.quad_mesh(ember), {"gravity": Vector3(0.0, 0.25, 0.0), "drag": 0.9})
	for i in N_BASE:
		var mat := fx.sm("fx_base", {"noise": Fx.noise_fbm()})
		var n := MeshInstance3D.new()
		n.mesh = bm
		n.material_override = mat
		n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		n.visible = false
		fx.add_child(n)
		_bases.append({"n": n, "m": mat, "used": false, "id": "", "team": -2, "prog": 0.0, "dprog": 0.0, "flash": 0.0, "fade": 0.0,
			"off": false, "r": 0.0, "pos": Vector3.ZERO, "ember": 0.0})

## One mesh: a ground plane (COLOR.r = 0) and a unit tube for the light column (COLOR.r = 1). The shader sets the sizes.
func _base_mesh() -> ArrayMesh:
	var vs := PackedVector3Array()
	var uvs := PackedVector2Array()
	var cs := PackedColorArray()
	var idx := PackedInt32Array()
	var gx := PackedFloat32Array([-1.0, 1.0, 1.0, -1.0])
	var gz := PackedFloat32Array([-1.0, -1.0, 1.0, 1.0])
	for k in 4:
		vs.append(Vector3(gx[k], 0.04, gz[k]))
		uvs.append(Vector2(gx[k] * 0.5 + 0.5, gz[k] * 0.5 + 0.5))
		cs.append(Color(0.0, 0.0, 0.0, 1.0))
	idx.append_array(PackedInt32Array([0, 1, 2, 0, 2, 3]))
	var seg := 24
	var b0 := vs.size()
	for j in 2:
		for i in seg + 1:
			var a := float(i) / float(seg) * TAU
			vs.append(Vector3(cos(a), float(j), sin(a)))
			uvs.append(Vector2(float(i) / float(seg), float(j)))
			cs.append(Color(1.0, 0.0, 0.0, 1.0))
	for i in seg:
		var a0 := b0 + i
		var c0 := a0 + seg + 1
		idx.append_array(PackedInt32Array([a0, a0 + 1, c0, a0 + 1, c0 + 1, c0]))
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = vs
	arr[Mesh.ARRAY_TEX_UV] = uvs
	arr[Mesh.ARRAY_COLOR] = cs
	arr[Mesh.ARRAY_INDEX] = idx
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	m.custom_aabb = AABB(Vector3(-80.0, -1.0, -80.0), Vector3(160.0, 60.0, 160.0))
	return m

func _team_color(team: int) -> Color:
	if team == 0:
		return Color(0.25, 0.55, 1.0)
	if team == 1:
		return Color(1.0, 0.25, 0.18)
	return Color(0.85, 0.85, 0.75)

## Engine call: draw or update a base marker. team 0 blue, 1 red, other values neutral. progress 0..1 is how far the other
## side has taken the base (the arc is drawn in the other side's color). A changed team plays the capture burst.
func base_mark(id: String, at: Vector3, radius: float, team: int, progress: float) -> void:
	var si: int = _base_map.get(id, -1)
	var fresh := false
	if si < 0:
		si = _base_take()
		if si < 0:
			return
		_base_map[id] = si
		fresh = true
	var b: Dictionary = _bases[si]
	var m: ShaderMaterial = b["m"]
	var changed := fresh or int(b["team"]) != team
	if fresh:
		b["used"] = true
		b["id"] = id
		b["fade"] = 0.0
		b["flash"] = 0.0
		b["dprog"] = clampf(progress, 0.0, 1.0)
		(b["n"] as MeshInstance3D).visible = true
	elif changed:
		_base_burst(at, radius, team)
		b["flash"] = 1.0
	b["off"] = false
	if changed:
		b["team"] = team
		var other := 1 if team == 0 else 0
		m.set_shader_parameter("own_col", _team_color(team))
		m.set_shader_parameter("opp_col", _team_color(other))
	if fresh or absf(float(b["r"]) - radius) > 0.01:
		b["r"] = radius
		m.set_shader_parameter("radius", radius)
		m.set_shader_parameter("col_r", clampf(radius * 0.3, 2.0, 5.0))
		m.set_shader_parameter("col_h", 36.0)
	if fresh or (b["pos"] as Vector3).distance_squared_to(at) > 0.0001:
		b["pos"] = at
		(b["n"] as MeshInstance3D).global_position = Vector3(at.x, 0.0, at.z)
	b["prog"] = clampf(progress, 0.0, 1.0)

func base_clear(id: String) -> void:
	var si: int = _base_map.get(id, -1)
	if si < 0:
		return
	var b: Dictionary = _bases[si]
	b["off"] = true

func _base_take() -> int:
	for i in _bases.size():
		var b: Dictionary = _bases[i]
		if not bool(b["used"]):
			return i
	return -1

func _base_hide(b: Dictionary) -> void:
	b["used"] = false
	b["off"] = false
	b["team"] = -2
	b["id"] = ""
	(b["n"] as MeshInstance3D).visible = false

## The flash when a base changes owner. Team 0 is the player side.
func _base_burst(at: Vector3, radius: float, team: int) -> void:
	var q := fx.admit(8.0, 2)
	var p := Vector3(at.x, 0.2, at.z)
	var c := _team_color(team)
	if team == 0:
		fx.emit("spark_c", p, {"dir": Vector3.UP, "cone": 1.3, "cone_pow": 0.8, "speed": Vector2(5.0, 16.0), "count": 36.0 * q,
			"life": Vector2(0.4, 0.9), "psize": Vector2(0.8, 1.5), "stagger": 0.08, "disc_r": radius * 0.5, "tint": Vector3(1.0, 1.0, 1.0)})
	else:
		fx.emit("spark", p, {"dir": Vector3.UP, "cone": 1.3, "cone_pow": 0.8, "speed": Vector2(5.0, 16.0), "count": 36.0 * q,
			"life": Vector2(0.4, 0.9), "psize": Vector2(0.8, 1.5), "stagger": 0.08, "disc_r": radius * 0.5, "tint": Vector3(1.0, 0.3, 0.2)})
	fx.light(p + Vector3(0.0, 2.0, 0.0), c, 7.0, maxf(radius * 1.2, 8.0), 0.55)

func _tick_bases(real: float) -> void:
	var cam := fx.get_viewport().get_camera_3d() if fx.is_inside_tree() else null
	var ember_left := 1       # at most one ember burst per frame
	for bv in _bases:
		var b: Dictionary = bv
		if not bool(b["used"]):
			continue
		var fd := float(b["fade"])
		if bool(b["off"]):
			fd = maxf(fd - real / 0.5, 0.0)
		else:
			fd = minf(fd + real / 0.6, 1.0)
		b["fade"] = fd
		if bool(b["off"]) and fd <= 0.0:
			_base_map.erase(String(b["id"]))
			_base_hide(b)
			continue
		var dp := float(b["dprog"])
		dp += (float(b["prog"]) - dp) * minf(real * 6.0, 1.0)
		b["dprog"] = dp
		var fl := maxf(float(b["flash"]) - real / 1.3, 0.0)
		b["flash"] = fl
		var m: ShaderMaterial = b["m"]
		m.set_shader_parameter("progress", dp)
		m.set_shader_parameter("flash", fl * fl)
		m.set_shader_parameter("fade", fd)
		# Embers: only for bases near the camera, one burst every 2.5 s.
		var et := float(b["ember"]) - real
		if et <= 0.0 and ember_left > 0 and cam != null and fd > 0.5 and not bool(b["off"]):
			var bp: Vector3 = b["pos"]
			if cam.global_position.distance_squared_to(bp) < 70.0 * 70.0:
				var q := fx.admit(1.5, 0)
				if q > 0.5:
					ember_left -= 1
					et = 2.5
					var ec := _team_color(int(b["team"]))
					var warm := Color(1.0, 0.55, 0.28).lerp(ec, 0.3)
					fx.emit("b_ember", Vector3(bp.x, 0.15, bp.z), {"dir": Vector3.UP, "cone": 0.6, "speed": Vector2(0.4, 1.4),
						"count": 30.0 * q, "life": Vector2(1.6, 3.2), "psize": Vector2(1.0, 1.8), "stagger": 2.5, "ring_r": float(b["r"]),
						"turb": 1.2, "tint": Vector3(warm.r, warm.g, warm.b)})
				else:
					et = 1.0
		b["ember"] = maxf(et, 0.0)

## Entry type: the flash alone, at a place (for a base that has no marker). team 0 or 1, radius.
func _t_base_capture(e: Dictionary, f: Node3D) -> void:
	var p := pos(e, f, "feet")
	var team := int(e.get("team", 0))
	var radius := float(e.get("radius", 9.0)) * size(e)
	if bool(e.get("warm", false)):
		# Draws the marker once so its shader is compiled.
		base_mark("__warm", p, radius, team, 0.5)
		base_mark("__warm", p, radius, 1 - team, 0.5)
		fx.after(0.3, func() -> void: base_clear("__warm"))
		return
	_base_burst(p, radius, team)

# ================================================================ weather

func _build_weather() -> void:
	var big := _quad_swarm(1800, 31, false, AABB(Vector3(-30.0, -2.0, -30.0), Vector3(60.0, 38.0, 60.0)))
	var puff := _quad_swarm(16, 32, false, AABB(Vector3(-45.0, -2.0, -45.0), Vector3(90.0, 16.0, 90.0)))
	var spl := _quad_swarm(160, 33, false, AABB(Vector3(-24.0, -1.0, -24.0), Vector3(48.0, 3.0, 48.0)))
	_wx["rain"] = {"k": 0.0, "tgt": 0.0, "layers": [
		_wx_layer(big, 0, 0.95, {"box": Vector3(34.0, 22.0, 34.0), "wind": Vector3(2.6, 0.0, 0.9), "speed": 1.0, "size_k": 1.0,
			"intensity": 1.5, "col_a": Color(0.78, 0.84, 0.94)}),
		_wx_layer(spl, 7, 1.0, {"box": Vector3(26.0, 4.0, 26.0), "size_k": 1.0, "intensity": 1.4, "col_a": Color(0.86, 0.9, 0.96)})]}
	_wx["snow"] = {"k": 0.0, "tgt": 0.0, "layers": [
		_wx_layer(big, 1, 0.8, {"box": Vector3(28.0, 16.0, 28.0), "wind": Vector3(1.6, 0.0, 0.6), "speed": 1.0, "size_k": 1.0,
			"intensity": 1.3, "col_a": Color(0.94, 0.97, 1.0)})]}
	_wx["ash"] = {"k": 0.0, "tgt": 0.0, "layers": [
		_wx_layer(big, 2, 0.55, {"box": Vector3(30.0, 16.0, 30.0), "wind": Vector3(1.8, 0.0, 0.6), "speed": 1.0, "size_k": 1.3,
			"intensity": 1.2, "col_a": Color(0.76, 0.74, 0.71), "col_b": Color(0.4, 0.38, 0.36), "col_c": Color(1.0, 0.45, 0.12)})]}
	_wx["leaves"] = {"k": 0.0, "tgt": 0.0, "layers": [
		_wx_layer(big, 3, 0.07, {"box": Vector3(30.0, 14.0, 30.0), "wind": Vector3(3.4, 0.0, 1.2), "speed": 1.0, "size_k": 1.0,
			"intensity": 1.0, "col_a": Color(0.85, 0.4, 0.1), "col_b": Color(0.9, 0.65, 0.18), "col_c": Color(0.5, 0.2, 0.07)})]}
	_wx["embers"] = {"k": 0.0, "tgt": 0.0, "layers": [
		_wx_layer(big, 4, 0.3, {"box": Vector3(28.0, 14.0, 28.0), "wind": Vector3(1.2, 0.0, 0.4), "speed": 1.0, "size_k": 1.0,
			"intensity": 2.2, "col_a": Color(1.0, 0.85, 0.5), "col_b": Color(1.0, 0.4, 0.08)})]}
	_wx["fog"] = {"k": 0.0, "tgt": 0.0, "layers": [
		_wx_layer(puff, 5, 1.0, {"box": Vector3(44.0, 6.0, 44.0), "wind": Vector3(1.4, 0.0, 0.5), "size_k": 1.0, "yband": Vector2(0.6, 3.0),
			"opacity": 0.3, "intensity": 1.0, "col_a": Color(0.66, 0.7, 0.78), "col_b": Color(0.48, 0.53, 0.62)})]}
	_wx["sand"] = {"k": 0.0, "tgt": 0.0, "layers": [
		_wx_layer(big, 6, 0.5, {"box": Vector3(30.0, 8.0, 30.0), "wind": Vector3(15.0, 0.0, 4.5), "speed": 1.0, "size_k": 1.0,
			"intensity": 1.0, "col_a": Color(0.88, 0.74, 0.5)}),
		_wx_layer(puff, 8, 0.9, {"box": Vector3(44.0, 6.0, 44.0), "wind": Vector3(15.0, 0.0, 4.5), "size_k": 1.2, "yband": Vector2(0.3, 4.0),
			"opacity": 0.24, "intensity": 1.0, "col_a": Color(0.8, 0.64, 0.42), "col_b": Color(0.62, 0.48, 0.32)})]}

func _wx_layer(mesh: Mesh, kind: int, dmax: float, u: Dictionary) -> Dictionary:
	var mat := fx.sm("fx_weather", {"noise": Fx.noise_fbm(), "kind": kind, "density": 0.0, "fade": 0.0})
	for key in u:
		mat.set_shader_parameter(key, u[key])
	var n := MeshInstance3D.new()
	n.mesh = mesh
	n.material_override = mat
	n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	n.visible = false
	fx.add_child(n)
	return {"n": n, "m": mat, "dmax": dmax}

## Engine call: start a weather ("none" or "clear" stops it). intensity 1 is normal; up to 1.6 gives more.
func weather(kind: String, intensity: float) -> void:
	_wx_kind = kind if _wx.has(kind) else ""
	_wx_int = intensity
	_weather_set(kind, intensity)

func _weather_set(kind: String, intensity: float) -> void:
	for wk in _wx:
		var w: Dictionary = _wx[wk]
		if String(wk) == kind:
			w["tgt"] = clampf(intensity, 0.0, 1.6)
		else:
			w["tgt"] = 0.0

func _weather_apply(w: Dictionary, k: float) -> void:
	var layers: Array = w["layers"]
	for lv in layers:
		var l: Dictionary = lv
		var n: MeshInstance3D = l["n"]
		var m: ShaderMaterial = l["m"]
		if k <= 0.002:
			n.visible = false
		else:
			n.visible = true
			m.set_shader_parameter("density", clampf(float(l["dmax"]) * k, 0.0, 1.0))
			m.set_shader_parameter("fade", clampf(k, 0.0, 1.0))

func _tick_weather(real: float) -> void:
	var active := false
	for wk in _wx:
		var w0: Dictionary = _wx[wk]
		if float(w0["k"]) > 0.002 or float(w0["tgt"]) > 0.0:
			active = true
			break
	if not active:
		return
	var cam := fx.get_viewport().get_camera_3d()
	var at := fx.origin
	if cam != null:
		at = cam.global_position
	var follow := Vector3(at.x, 0.0, at.z)
	for wk in _wx:
		var w: Dictionary = _wx[wk]
		var k := float(w["k"])
		var tgt := float(w["tgt"])
		if k == tgt and k <= 0.002:
			continue
		if k != tgt:
			k = move_toward(k, tgt, real / WEATHER_FADE * maxf(tgt, 1.0))
			w["k"] = k
			_weather_apply(w, k)
		var layers: Array = w["layers"]
		for lv in layers:
			((lv as Dictionary)["n"] as MeshInstance3D).global_position = follow

func _t_weather(e: Dictionary, _f: Node3D) -> void:
	var kind := String(e.get("kind", "rain"))
	var inten := float(e.get("intensity", 1.0))
	if bool(e.get("warm", false)):
		# Shows the layer at once, so its shader is drawn (and compiled) under the start fade. The game's own weather is not touched.
		if _wx.has(kind):
			var w: Dictionary = _wx[kind]
			w["k"] = 0.5
			_weather_apply(w, 0.5)
			_weather_set(kind, inten)
			fx.after(0.3, func() -> void: _weather_set(_wx_kind, _wx_int))
		return
	weather(kind, inten)

# ================================================================ screen

func _build_screen() -> void:
	var layer := CanvasLayer.new()
	layer.layer = 0
	fx.add_child(layer)
	for i in N_SCREEN:
		var r := ColorRect.new()
		r.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		r.mouse_filter = Control.MOUSE_FILTER_IGNORE
		var mat := fx.sm("fx_screen2")
		r.material = mat
		r.visible = false
		layer.add_child(r)
		_scr.append({"rect": r, "m": mat, "live": false, "age": 0.0, "dur": 0.4, "mode": -1})

## Engine call: a full screen effect. kind: flash vignette tint speed_lines ink_border pulse. e: time, intensity, color.
func screen(kind: String, e: Dictionary) -> void:
	var mode := SCREEN_MODES.find(kind)
	if mode < 0:
		return
	var best := 0
	var best_age := -1.0
	var pick := -1
	for i in _scr.size():
		var s: Dictionary = _scr[i]
		if bool(s["live"]) and int(s["mode"]) == mode:
			pick = i
			break
		if not bool(s["live"]):
			if pick < 0:
				pick = i
		elif float(s["age"]) > best_age:
			best_age = float(s["age"])
			best = i
	if pick < 0:
		pick = best
	var sd: Dictionary = _scr[pick]
	var tm := float(e.get("time", 0.4))
	if bool(e.get("warm", false)):
		tm = minf(tm, 0.3)
	sd["live"] = true
	sd["age"] = 0.0
	sd["dur"] = maxf(tm, 0.05)
	sd["mode"] = mode
	var c := _screen_color(mode)
	if e.has("color"):
		c = fx.col(e, "color", null, "white")
	var vs := fx.get_viewport().get_visible_rect().size
	var m: ShaderMaterial = sd["m"]
	m.set_shader_parameter("mode", mode)
	m.set_shader_parameter("t", 0.0)
	m.set_shader_parameter("intensity", float(e.get("intensity", 1.0)))
	m.set_shader_parameter("aspect", vs.x / maxf(vs.y, 1.0))
	m.set_shader_parameter("col", Vector3(c.r, c.g, c.b))
	(sd["rect"] as ColorRect).visible = true

func _screen_color(mode: int) -> Color:
	match mode:
		0:
			return Color(1.0, 0.97, 0.9)
		1:
			return Color(0.1, 0.0, 0.02)
		2:
			return Color(0.4, 0.62, 1.0)
		3:
			return Color(1.0, 1.0, 1.0)
		4:
			return Color(0.02, 0.02, 0.03)
	return Color(1.0, 0.82, 0.45)

func _tick_screen(real: float) -> void:
	for sv in _scr:
		var s: Dictionary = sv
		if not bool(s["live"]):
			continue
		s["age"] = float(s["age"]) + real
		var t := float(s["age"]) / float(s["dur"])
		if t >= 1.0:
			s["live"] = false
			(s["rect"] as ColorRect).visible = false
			continue
		(s["m"] as ShaderMaterial).set_shader_parameter("t", t)

# ================================================================ type handlers

func _t_status(e: Dictionary, f: Node3D) -> void:
	var tm := float(e.get("time", 3.0))
	if bool(e.get("warm", false)):
		tm = 0.3
	status(f, String(e.get("kind", "burn")), tm)

func _t_warn(e: Dictionary, f: Node3D) -> void:
	warn(f, String(e.get("kind", "light")), dur(e, 0.4))

func _t_telegraph(e: Dictionary, f: Node3D) -> void:
	telegraph(e, f)

func _t_screen(e: Dictionary, _f: Node3D) -> void:
	screen(String(e.get("mode", "flash")), e)

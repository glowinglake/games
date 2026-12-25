class_name FxSpirit
extends FxModule
## Phantoms and spirit beasts (docs/FX_CATALOG.md section 2.4).
##   phantom_weapons: ghost weapons on a pattern, hover, then strike. Two MultiMesh sets of 16. The vertex shader
##                    (fx_phantom) does all the motion from a few uniforms; the CPU only sets them and `t`.
##   afterimage:      ghosts of the fighter (pool of 10 shells, shader fx_ghost).
##   spirit:          beasts of light (dragon tiger phoenix wolf crane serpent) from ribbons, SDF sprites (fx_beast)
##                    and a few particles. At most 2 beasts live at once.

const MAX_W := 16
const GHOST_N := 10
const BEAST_MAX := 2
const KINDS := ["sword", "spear", "halberd", "arrow", "fan", "dagger"]
const PATTERNS := ["ring", "arc", "rain", "fan"]
const T_LAUNCH := 0.34                       # must equal the default of t_launch in fx_phantom.gdshader
const T_STAG := 0.3
const T_FLY := 0.13

# Word lists that map a weapon type to a phantom kind. "exact" words must match the whole type.
const KIND_WORDS := [
	["halberd", ["ji"], ["halberd", "glaive", "guandao", "polearm", "axe", "scythe", "crescent", "naginata"]],
	["spear", ["qiang"], ["spear", "lance", "pike", "trident"]],
	["arrow", [], ["bow", "arrow", "crossbow"]],
	["fan", [], ["fan", "feather"]],
	["dagger", ["dao_short"], ["dagger", "knife", "fist", "claw", "gauntlet", "tonfa", "dart"]],
]

# Weapon shapes. A part is a loft along a path in the XZ plane: p = [x, z] points, w = half width in the plane,
# h = half thickness (Y), m = material brightness. zr = [z of the butt, z of the tip] (the tip is TIPZ in fx_phantom).
# "rz" = extra copies rolled around the Z axis (degrees), "mx" = 1 adds a mirrored copy (x -> -x).
# "fan" = [inner radius, outer radius, half angle in degrees, ribs, pivot z].
const WEAPONS := {
	0: {"zr": [-0.46, 0.8], "parts": [
		{"p": [[0, -0.12], [0, 0.2], [0, 0.55], [0, 0.72], [0, 0.8]], "w": [0.05, 0.052, 0.045, 0.026, 0.0], "h": [0.012, 0.013, 0.011, 0.007, 0.0], "m": 1.0},
		{"p": [[0, -0.145], [0, -0.125], [0, -0.105]], "w": [0.0, 0.17, 0.0], "h": [0.015, 0.022, 0.015], "m": 0.8},
		{"p": [[0, -0.4], [0, -0.14]], "w": [0.02, 0.02], "h": [0.02, 0.02], "m": 0.4},
		{"p": [[0, -0.46], [0, -0.43], [0, -0.4]], "w": [0.0, 0.035, 0.0], "h": [0.0, 0.035, 0.0], "m": 0.7}]},
	1: {"zr": [-1.3, 1.5], "parts": [
		{"p": [[0, 0.95], [0, 1.05], [0, 1.22], [0, 1.38], [0, 1.5]], "w": [0.025, 0.075, 0.07, 0.035, 0.0], "h": [0.02, 0.017, 0.016, 0.01, 0.0], "m": 1.0},
		{"p": [[0, 0.86], [0, 0.96]], "w": [0.03, 0.03], "h": [0.03, 0.03], "m": 0.7},
		{"p": [[0, -1.3], [0, 0.9]], "w": [0.016, 0.016], "h": [0.016, 0.016], "m": 0.4},
		{"p": [[0, 0.9], [0, 0.78], [0, 0.6]], "w": [0.015, 0.075, 0.0], "h": [0.015, 0.075, 0.0], "m": 0.6}]},
	2: {"zr": [-1.3, 1.5], "parts": [
		{"p": [[0, -1.3], [0, 1.0]], "w": [0.018, 0.018], "h": [0.018, 0.018], "m": 0.4},
		{"p": [[0, 0.95], [0, 1.1], [0, 1.3], [0, 1.5]], "w": [0.03, 0.06, 0.04, 0.0], "h": [0.02, 0.016, 0.012, 0.0], "m": 1.0},
		{"p": [[0.03, 0.62], [0.26, 0.68], [0.45, 0.84], [0.42, 1.02], [0.2, 1.14], [0.03, 1.16]], "w": [0.0, 0.05, 0.09, 0.09, 0.05, 0.0], "h": [0.01, 0.012, 0.012, 0.012, 0.01, 0.01], "m": 1.0, "mx": 1}]},
	3: {"zr": [-0.5, 0.5], "parts": [
		{"p": [[0, 0.3], [0, 0.36], [0, 0.42], [0, 0.5]], "w": [0.0, 0.04, 0.025, 0.0], "h": [0.0, 0.012, 0.008, 0.0], "m": 1.0},
		{"p": [[0, -0.45], [0, 0.3]], "w": [0.008, 0.008], "h": [0.008, 0.008], "m": 0.5},
		{"p": [[0, -0.5], [0, -0.42], [0, -0.3]], "w": [0.045, 0.05, 0.0], "h": [0.004, 0.004, 0.0], "m": 0.8, "rz": [0, 120, 240]}]},
	4: {"zr": [-0.3, 0.36], "parts": [
		{"fan": [0.06, 0.5, 70, 9, -0.14], "m": 0.8},
		{"p": [[0, -0.3], [0, -0.14]], "w": [0.02, 0.02], "h": [0.02, 0.02], "m": 0.4},
		{"p": [[0, -0.14], [0, 0.36]], "w": [0.01, 0.01], "h": [0.012, 0.012], "m": 1.0}]},
	5: {"zr": [-0.2, 0.36], "parts": [
		{"p": [[0, -0.03], [0, 0.2], [0, 0.3], [0, 0.36]], "w": [0.035, 0.038, 0.022, 0.0], "h": [0.01, 0.01, 0.007, 0.0], "m": 1.0},
		{"p": [[0, -0.05], [0, -0.035], [0, -0.02]], "w": [0.0, 0.07, 0.0], "h": [0.012, 0.016, 0.012], "m": 0.8},
		{"p": [[0, -0.17], [0, -0.05]], "w": [0.016, 0.016], "h": [0.016, 0.016], "m": 0.4},
		{"p": [[0, -0.2], [0, -0.185], [0, -0.17]], "w": [0.0, 0.03, 0.0], "h": [0.0, 0.03, 0.0], "m": 0.7}]},
}

# Ghost styles: default colors and shader parameters (fx_ghost).
const GHOST_STYLES := {
	"ghost": {"c": "fx", "c2": "fx2", "rim": 2.2, "fill": 0.16, "flame": 0.0, "crisp": 0.0, "sparkle": 0.0},
	"fire": {"c": "#ff6a1a", "c2": "#ffe29a", "rim": 1.8, "fill": 0.22, "flame": 1.0, "crisp": 0.0, "sparkle": 0.0},
	"ice": {"c": "#7fd8ff", "c2": "#ffffff", "rim": 2.8, "fill": 0.12, "flame": 0.0, "crisp": 1.0, "sparkle": 0.0},
	"dark": {"c": "#8a3cff", "c2": "#ff3c7a", "rim": 2.6, "fill": 0.1, "flame": 0.3, "crisp": 0.0, "sparkle": 0.0},
	"gold": {"c": "#ffc040", "c2": "#fff4c0", "rim": 2.2, "fill": 0.18, "flame": 0.2, "crisp": 0.0, "sparkle": 1.0},
}

# Beasts: allowed patterns (the first is the default), edge color hint, body length in metres.
const BEAST_PATTERNS := {
	"dragon": ["dive", "circle", "rise", "fly"],
	"tiger": ["pounce"],
	"phoenix": ["rise", "circle", "dive", "fly"],
	"wolf": ["howl", "pounce"],
	"crane": ["fly", "circle", "rise", "dive"],
	"serpent": ["pounce"],
}
const BEAST_EDGE := {
	"dragon": Color(1.0, 0.35, 0.05), "tiger": Color(1.0, 0.4, 0.05), "phoenix": Color(0.9, 0.1, 0.05),
	"wolf": Color(0.2, 0.35, 1.0), "crane": Color(0.45, 0.65, 1.0), "serpent": Color(0.1, 0.5, 0.2),
}
const BEAST_LEN := {"dragon": 15.0, "tiger": 5.0, "phoenix": 10.0, "wolf": 4.0, "crane": 8.0, "serpent": 7.0}

const P_DIVE := 0
const P_CIRCLE := 1
const P_RISE := 2
const P_FLY := 3
const P_POUNCE := 4
const P_SLITHER := 5

var _noise: Texture2D
var _rng := RandomNumberGenerator.new()
var _inst := PackedFloat32Array()            # three randoms per phantom instance
var _sets: Array[Dictionary] = []
var _gh_mesh: ArrayMesh
var _gh_nodes: Array[MeshInstance3D] = []
var _gh_mats: Array[ShaderMaterial] = []
var _gh_age := PackedFloat32Array()
var _gh_life := PackedFloat32Array()
var _gh_i := 0
var _beasts: Array[Dictionary] = []
var _cr := Vector3.RIGHT                     # camera right and up, read once per tick
var _cu := Vector3.UP
var _dt := 0.016
# mesh builder state
var _mv := PackedVector3Array()
var _mn := PackedVector3Array()
var _muv := PackedVector2Array()
var _muv2 := PackedVector2Array()
var _mcol := PackedColorArray()

func setup(fx_: Fx) -> void:
	fx = fx_
	_rng.seed = 24681
	_noise = Fx.noise_fbm()
	_build_phantoms()
	_build_ghosts()
	_build_beasts()

func register(types: Dictionary, presets: Dictionary) -> void:
	types["phantom_weapons"] = _phantom
	types["afterimage"] = _afterimage
	types["spirit"] = _spirit
	presets["phantom_swords"] = {"type": "phantom_weapons", "kind": "sword", "pattern": "ring", "count": 8}
	presets["phantom_spears"] = {"type": "phantom_weapons", "kind": "spear", "pattern": "arc", "count": 7}
	presets["phantom_halberds"] = {"type": "phantom_weapons", "kind": "halberd", "pattern": "ring", "count": 6, "radius": 3.0}
	presets["phantom_rain"] = {"type": "phantom_weapons", "kind": "auto", "pattern": "rain", "count": 14, "radius": 3.5, "time": 1.6}
	presets["phantom_fan"] = {"type": "phantom_weapons", "kind": "auto", "pattern": "fan", "count": 9}
	presets["afterimage"] = {"type": "afterimage", "style": "ghost"}
	presets["afterimage_gold"] = {"type": "afterimage", "style": "gold"}
	presets["afterimage_dark"] = {"type": "afterimage", "style": "dark"}
	presets["afterimage_fire"] = {"type": "afterimage", "style": "fire"}
	presets["afterimage_ice"] = {"type": "afterimage", "style": "ice"}
	presets["spirit_dragon"] = {"type": "spirit", "beast": "dragon", "time": 2.6, "color": "#f0c050", "color2": "#fff4d0"}
	presets["spirit_tiger"] = {"type": "spirit", "beast": "tiger", "time": 2.2, "color": "#ffb030", "color2": "#fff0c0"}
	presets["spirit_phoenix"] = {"type": "spirit", "beast": "phoenix", "time": 2.4, "color": "#ff7a28", "color2": "#ffe8a0"}
	presets["spirit_wolf"] = {"type": "spirit", "beast": "wolf", "time": 2.4, "color": "#8ab8ff", "color2": "#ffffff"}
	presets["spirit_crane"] = {"type": "spirit", "beast": "crane", "time": 2.4, "color": "#e8f4ff", "color2": "#ffffff"}
	presets["spirit_serpent"] = {"type": "spirit", "beast": "serpent", "time": 2.0, "color": "#6ae04a", "color2": "#f0ffc0"}

func clear() -> void:
	for s in _sets:
		s.live = false
		(s.mi as MultiMeshInstance3D).visible = false
	for i in GHOST_N:
		_gh_life[i] = 0.0
		_gh_nodes[i].visible = false
	for b in _beasts:
		_end_beast(b)
	_beasts.clear()

func tick(dt: float, _real: float) -> void:
	_dt = dt
	_tick_phantoms(dt)
	_tick_ghosts(dt)
	if _beasts.is_empty():
		return
	_read_camera()
	var i := 0
	while i < _beasts.size():
		var b: Dictionary = _beasts[i]
		if _tick_beast(b, dt):
			i += 1
		else:
			_end_beast(b)
			_beasts.remove_at(i)

# ================================================================ phantom weapons: meshes

func _build_phantoms() -> void:
	var mesh := _phantom_mesh()
	_inst.resize(MAX_W * 3)
	for i in MAX_W * 3:
		_inst[i] = _rng.randf()
	for k in 2:
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.use_custom_data = true
		mm.instance_count = MAX_W
		mm.mesh = mesh
		for i in MAX_W:
			mm.set_instance_transform(i, Transform3D.IDENTITY)
			mm.set_instance_custom_data(i, Color(float(i), _inst[i * 3], _inst[i * 3 + 1], _inst[i * 3 + 2]))
		mm.visible_instance_count = MAX_W
		var mat := fx.sm("fx_phantom", {"noise": _noise})
		var mi := MultiMeshInstance3D.new()
		mi.multimesh = mm
		mi.material_override = mat
		mi.top_level = true
		mi.custom_aabb = AABB(Vector3(-300, -60, -300), Vector3(600, 120, 600))
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		mi.visible = false
		fx.add_child(mi)
		mi.global_transform = Transform3D.IDENTITY
		_sets.append({"mi": mi, "mm": mm, "mat": mat, "live": false, "age": 0.0, "life": 1.0, "ref": null, "follow": false, "e": {}, "n": 0})

func _mesh_reset() -> void:
	_mv.clear()
	_mn.clear()
	_muv.clear()
	_muv2.clear()
	_mcol.clear()

## One triangle with a flat normal. Degenerate triangles are dropped.
func _tri(a: Vector3, b: Vector3, c: Vector3, ua: Vector2, ub: Vector2, uc: Vector2, tag: float, mat: float) -> void:
	var nrm := (b - a).cross(c - a)
	if nrm.length_squared() < 1.0e-12:
		return
	nrm = nrm.normalized()
	_raw_tri(a, b, c, nrm, ua, ub, uc, tag, mat)

func _raw_tri(a: Vector3, b: Vector3, c: Vector3, nrm: Vector3, ua: Vector2, ub: Vector2, uc: Vector2, tag: float, mat: float) -> void:
	_mv.append(a)
	_mv.append(b)
	_mv.append(c)
	for k in 3:
		_mn.append(nrm)
		_muv2.append(Vector2(tag, 0.0))
		_mcol.append(Color(mat, 0.0, 0.0, 1.0))
	_muv.append(ua)
	_muv.append(ub)
	_muv.append(uc)

## A loft: a diamond section (edge, ridge, edge, ridge) swept along a path in the XZ plane.
func _loft(path: Array, hw: Array, ht: Array, mat: float, tag: float, xf: Transform3D, z0: float, z1: float) -> void:
	var m := path.size()
	var rings: Array = []
	var us := PackedFloat32Array()
	for i in m:
		var pc: Array = path[i]
		var pa: Array = path[maxi(i - 1, 0)]
		var pb: Array = path[mini(i + 1, m - 1)]
		var c := Vector3(float(pc[0]), 0.0, float(pc[1]))
		var tg := Vector3(float(pb[0]) - float(pa[0]), 0.0, float(pb[1]) - float(pa[1]))
		if tg.length_squared() < 1.0e-8:
			tg = Vector3(0.0, 0.0, 1.0)
		tg = tg.normalized()
		var nrm := Vector3(tg.z, 0.0, -tg.x)
		var w := float(hw[i])
		var h := float(ht[i])
		var ring := PackedVector3Array()
		ring.append(xf * (c + nrm * w))
		ring.append(xf * (c + Vector3.UP * h))
		ring.append(xf * (c - nrm * w))
		ring.append(xf * (c - Vector3.UP * h))
		rings.append(ring)
		us.append(clampf((c.z - z0) / (z1 - z0), 0.0, 1.0))
	for i in m - 1:
		var r0: PackedVector3Array = rings[i]
		var r1: PackedVector3Array = rings[i + 1]
		var u0 := us[i]
		var u1 := us[i + 1]
		for k in 4:
			var k2 := (k + 1) % 4
			var e0 := 1.0 if k % 2 == 0 else 0.0
			var e1 := 1.0 if k2 % 2 == 0 else 0.0
			_tri(r0[k], r0[k2], r1[k2], Vector2(u0, e0), Vector2(u0, e1), Vector2(u1, e1), tag, mat)
			_tri(r0[k], r1[k2], r1[k], Vector2(u0, e0), Vector2(u1, e1), Vector2(u1, e0), tag, mat)

## A folding fan: pleated sector with two frame ribs.
func _fan(spec: Array, mat: float, tag: float, z0: float, z1: float) -> void:
	var r_in := float(spec[0])
	var r_out := float(spec[1])
	var half := deg_to_rad(float(spec[2]))
	var ribs := int(spec[3])
	var pz := float(spec[4])
	for j in ribs:
		var a0 := lerpf(-half, half, float(j) / float(ribs))
		var a1 := lerpf(-half, half, float(j + 1) / float(ribs))
		var y0 := 0.012 if j % 2 == 0 else -0.012
		var y1 := -y0
		var i0 := Vector3(sin(a0) * r_in, y0, pz + cos(a0) * r_in)
		var o0 := Vector3(sin(a0) * r_out, y0, pz + cos(a0) * r_out)
		var i1 := Vector3(sin(a1) * r_in, y1, pz + cos(a1) * r_in)
		var o1 := Vector3(sin(a1) * r_out, y1, pz + cos(a1) * r_out)
		var ua := clampf((i0.z - z0) / (z1 - z0), 0.0, 1.0)
		var ub := clampf((o0.z - z0) / (z1 - z0), 0.0, 1.0)
		var uc := clampf((o1.z - z0) / (z1 - z0), 0.0, 1.0)
		var ud := clampf((i1.z - z0) / (z1 - z0), 0.0, 1.0)
		_tri(i0, o0, o1, Vector2(ua, 0.0), Vector2(ub, 1.0), Vector2(uc, 1.0), tag, mat)
		_tri(i0, o1, i1, Vector2(ua, 0.0), Vector2(uc, 1.0), Vector2(ud, 0.0), tag, mat)

func _build_weapon(kind: int) -> void:
	var spec: Dictionary = WEAPONS[kind]
	var zr: Array = spec["zr"]
	var z0 := float(zr[0])
	var z1 := float(zr[1])
	var parts: Array = spec["parts"]
	for part in parts:
		var pd: Dictionary = part
		var mat := float(pd.get("m", 1.0))
		if pd.has("fan"):
			_fan(pd["fan"], mat, float(kind), z0, z1)
			continue
		var rolls: Array = pd.get("rz", [0])
		for rz in rolls:
			var xf := Transform3D(Basis(Vector3(0.0, 0.0, 1.0), deg_to_rad(float(rz))), Vector3.ZERO)
			_loft(pd["p"], pd["w"], pd["h"], mat, float(kind), xf, z0, z1)
			if int(pd.get("mx", 0)) == 1:
				var xm := Transform3D(Basis(Vector3(-1.0, 0.0, 0.0), Vector3(0.0, 1.0, 0.0), Vector3(0.0, 0.0, 1.0)), Vector3.ZERO)
				_loft(pd["p"], pd["w"], pd["h"], mat, float(kind), xm, z0, z1)

## A quad of two triangles whose vertex positions are set in the shader.
func _flat_quad(tag: float) -> void:
	var z := Vector3.ZERO
	var n := Vector3(0.0, 0.0, 1.0)
	_raw_tri(z, z, z, n, Vector2(0, 0), Vector2(1, 0), Vector2(1, 1), tag, 1.0)
	_raw_tri(z, z, z, n, Vector2(0, 0), Vector2(1, 1), Vector2(0, 1), tag, 1.0)

func _phantom_mesh() -> ArrayMesh:
	_mesh_reset()
	for kind in KINDS.size():
		_build_weapon(kind)
	# trail strip: 12 steps, UV = (along, side)
	var z := Vector3.ZERO
	var n := Vector3(0.0, 0.0, 1.0)
	for j in 11:
		var u0 := float(j) / 11.0
		var u1 := float(j + 1) / 11.0
		_raw_tri(z, z, z, n, Vector2(u0, 0), Vector2(u1, 0), Vector2(u1, 1), 6.0, 1.0)
		_raw_tri(z, z, z, n, Vector2(u0, 0), Vector2(u1, 1), Vector2(u0, 1), 6.0, 1.0)
	_flat_quad(7.0)
	_flat_quad(8.0)
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = _mv
	arr[Mesh.ARRAY_NORMAL] = _mn
	arr[Mesh.ARRAY_TEX_UV] = _muv
	arr[Mesh.ARRAY_TEX_UV2] = _muv2
	arr[Mesh.ARRAY_COLOR] = _mcol
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	m.custom_aabb = AABB(Vector3(-300, -60, -300), Vector3(600, 120, 600))
	return m

# ================================================================ phantom weapons: handler

func _kind_of_type(t: String) -> int:
	for row in KIND_WORDS:
		var r: Array = row
		var exact: Array = r[1]
		var subs: Array = r[2]
		if exact.has(t):
			return KINDS.find(String(r[0]))
		for w in subs:
			if t.find(String(w)) >= 0:
				return KINDS.find(String(r[0]))
	return 0

## The kind of weapon the fighter holds: f.weapon["type"], then the stance of the hero, else a sword.
func _weapon_kind(f: Node3D) -> int:
	if f == null:
		return 0
	var w = f.get("weapon")
	if w is Dictionary:
		var t := String((w as Dictionary).get("type", "")).to_lower()
		if t != "":
			return _kind_of_type(t)
	var d = f.get("data")
	if d is Dictionary:
		match String((d as Dictionary).get("stance", "")):
			"bow":
				return 3
			"fan":
				return 4
			"fist":
				return 5
	return 0

## Where the weapons strike: the lock target when it is ahead and near, else `reach` metres ahead at chest height.
func _aim_point(f: Node3D, c: Vector3, fw: Vector3, reach: float) -> Vector3:
	if f != null:
		var lt = f.get("lock_target")
		if lt is Node3D and is_instance_valid(lt):
			var tp: Vector3 = (lt as Node3D).global_position
			var d := tp - c
			d.y = 0.0
			if d.length() < reach * 1.6 and d.dot(fw) > 0.0:
				return Vector3(tp.x, c.y, tp.z)
	return c + fw * reach

func _pick_set() -> Dictionary:
	var best: Dictionary = _sets[0]
	var best_left := 1.0e9
	for s in _sets:
		if not s.live:
			return s
		var left: float = float(s.life) - float(s.age)
		if left < best_left:
			best_left = left
			best = s
	return best

func _phantom(e: Dictionary, f: Node3D) -> void:
	var prio := int(e.get("prio", 1))
	var q := fx.admit(12.0, prio)
	if q < 0.15 and prio < 2:
		return
	var n := clampi(cnt(e, 8, q), 1, MAX_W)
	var kind := _weapon_kind(f) if String(e.get("kind", "auto")) == "auto" else maxi(KINDS.find(String(e.get("kind", "auto"))), 0)
	var pname := String(e.get("pattern", "ring"))
	var pattern := maxi(PATTERNS.find(pname), 0)
	var life := dur(e, 1.4)
	var sz := size(e) * 1.3
	var radius := float(e.get("radius", 2.5))
	var reach := float(e.get("reach", 8.0))
	var c := pos(e, f, "chest")
	var fw := fx.fwd(f)
	var tgt := _aim_point(f, c, fw, reach)
	if pattern == 2:
		tgt.y = 0.03
	var cb := col(e, "color", f, "fx")
	var ca := col(e, "color2", f, "fx2")
	var cc := cb.darkened(0.35)
	var seed_v := float(e.get("seed", _rng.randf() * 10.0))
	var s := _pick_set()
	var mat: ShaderMaterial = s.mat
	mat.set_shader_parameter("kind", kind)
	mat.set_shader_parameter("pattern", pattern)
	mat.set_shader_parameter("count", float(n))
	mat.set_shader_parameter("center", c)
	mat.set_shader_parameter("fwd", fw)
	mat.set_shader_parameter("target", tgt)
	mat.set_shader_parameter("radius", radius)
	mat.set_shader_parameter("wsize", sz)
	mat.set_shader_parameter("life", life)
	mat.set_shader_parameter("seed", seed_v)
	mat.set_shader_parameter("t_launch", T_LAUNCH)
	mat.set_shader_parameter("t_stag", T_STAG)
	mat.set_shader_parameter("t_fly", T_FLY)
	mat.set_shader_parameter("intensity", gain(e) * 1.3 * clampf(0.6 + 0.4 * q, 0.0, 1.0))
	mat.set_shader_parameter("col_a", ca)
	mat.set_shader_parameter("col_b", cb)
	mat.set_shader_parameter("col_c", cc)
	mat.set_shader_parameter("t", 0.0)
	(s.mm as MultiMesh).visible_instance_count = n
	(s.mi as MultiMeshInstance3D).visible = true
	s.live = true
	s.age = 0.0
	s.life = life
	s.n = n
	s.e = e
	s.ref = weakref(f) if f != null else null
	s.follow = bool(e.get("follow", pattern != 2)) and f != null
	var hot := ca.lerp(cb, 0.3)
	fx.light(c + Vector3(0, 0.6, 0) - fw * 0.5, hot, 2.2 * clampf(radius / 2.5, 0.6, 1.6), 7.0, life * 0.55)
	# a few sparks where the first, middle and last weapons land
	var marks := mini(n, 4)
	for j in marks:
		var i := 0 if marks == 1 else roundi(float(j) * float(n - 1) / float(marks - 1))
		var order := _order_of(i, n, pattern, seed_v)
		var t_hit := (T_LAUNCH + T_STAG * order + T_FLY) * life
		fx.after(t_hit, _phantom_hit.bind(_land_point(i, n, pattern, seed_v, tgt, fw, radius, sz), hot, j == marks - 1))

func _fr(i: int, k: int, seed_v: float, mul: float) -> float:
	return fposmod(_inst[i * 3 + k] + seed_v * mul, 1.0)

func _order_of(i: int, n: int, pattern: int, seed_v: float) -> float:
	var u := (float(i) + 0.5) / float(maxi(n, 1))
	if pattern == 3:
		return absf(u - 0.5) * 2.0
	if pattern == 2:
		return _fr(i, 1, seed_v, 1.7)
	return u

## Where weapon i plants (the point it strikes; same formulas as hover() in fx_phantom.gdshader).
func _land_point(i: int, _n: int, pattern: int, seed_v: float, tgt: Vector3, fw: Vector3, radius: float, sz: float) -> Vector3:
	var lf := Vector3.UP.cross(fw).normalized()
	var r1 := _fr(i, 0, seed_v, 1.0)
	var r2 := _fr(i, 1, seed_v, 1.7)
	var r3 := _fr(i, 2, seed_v, 2.3)
	if pattern == 2:
		var a := TAU * r1
		var rr := sqrt(r2) * radius * 1.4
		var g := tgt + (lf * cos(a) + fw * sin(a)) * rr
		return Vector3(g.x, 0.15, g.z)
	var sp := 0.9 * sz
	return tgt + lf * (r1 - 0.5) * sp * 2.0 + Vector3.UP * (r2 - 0.5) * sp + fw * (r3 - 0.5) * sp

func _phantom_hit(p: Vector3, c: Color, last: bool) -> void:
	var tint := Vector3(c.r, c.g, c.b) * 1.3
	fx.emit("spark_c", p, {"dir": Vector3.UP, "cone": 1.3, "cone_pow": 0.9, "speed": Vector2(3.0, 11.0), "count": 14.0, "life": Vector2(0.14, 0.4),
		"psize": Vector2(0.6, 1.1), "stagger": 0.02, "tint": tint})
	if last:
		fx.light(p, c, 3.0, 6.0, 0.25)
		fx.ring(Vector3(p.x, 0.0, p.z), 2.2)

func _tick_phantoms(dt: float) -> void:
	for s in _sets:
		if not s.live:
			continue
		s.age += dt
		var k: float = float(s.age) / float(s.life)
		var mi: MultiMeshInstance3D = s.mi
		if k >= 1.0:
			s.live = false
			mi.visible = false
			continue
		var mat: ShaderMaterial = s.mat
		mat.set_shader_parameter("t", k)
		if s.follow and k < T_LAUNCH:
			var o = (s.ref as WeakRef).get_ref() if s.ref != null else null
			if o is Node3D:
				var f: Node3D = o
				mat.set_shader_parameter("center", pos(s.e, f, "chest"))
				mat.set_shader_parameter("fwd", fx.fwd(f))

# ================================================================ afterimage

func _build_ghosts() -> void:
	_gh_mesh = _humanoid()
	_gh_age.resize(GHOST_N)
	_gh_life.resize(GHOST_N)
	for i in GHOST_N:
		var mi := MeshInstance3D.new()
		mi.mesh = _gh_mesh
		var mat := fx.sm("fx_ghost", {"noise": _noise})
		mi.material_override = mat
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		mi.visible = false
		fx.add_child(mi)
		_gh_nodes.append(mi)
		_gh_mats.append(mat)

## A tapered capsule from a to b (radius ra at a, rb at b), appended to the mesh builder.
func _limb(a: Vector3, b: Vector3, ra: float, rb: float) -> void:
	var seg := 10
	var axis := b - a
	var ln := axis.length()
	var d := Vector3.UP if ln < 0.0001 else axis / ln
	var ref := Vector3.RIGHT if absf(d.dot(Vector3.UP)) > 0.95 else Vector3.UP
	var u := d.cross(ref).normalized()
	var v := d.cross(u)
	var rings: Array = []
	# profile rings from the start pole to the end pole: [distance along the axis, radius]
	var prof: Array = []
	for i in 4:
		var ph := PI * 0.5 * (1.0 - float(i) / 3.0)
		prof.append([-ra * sin(ph), ra * cos(ph)])
	for i in 4:
		var ph := PI * 0.5 * float(i) / 3.0
		prof.append([ln + rb * sin(ph), rb * cos(ph)])
	for row in prof:
		var pr: Array = row
		var s := float(pr[0])
		var r := float(pr[1])
		var ring := PackedVector3Array()
		var cen := a + d * clampf(s, 0.0, ln)
		for j in seg:
			var an := TAU * float(j) / float(seg)
			ring.append(a + d * s + (u * cos(an) + v * sin(an)) * r)
		rings.append([ring, cen])
	for i in rings.size() - 1:
		var r0: Array = rings[i]
		var r1: Array = rings[i + 1]
		var p0: PackedVector3Array = r0[0]
		var p1: PackedVector3Array = r1[0]
		var c0: Vector3 = r0[1]
		var c1: Vector3 = r1[1]
		for j in seg:
			var j2 := (j + 1) % seg
			var n00 := (p0[j] - c0).normalized()
			var n01 := (p0[j2] - c0).normalized()
			var n10 := (p1[j] - c1).normalized()
			var n11 := (p1[j2] - c1).normalized()
			_quad_smooth(p0[j], p0[j2], p1[j2], p1[j], n00, n01, n11, n10)

func _quad_smooth(a: Vector3, b: Vector3, c: Vector3, d: Vector3, na: Vector3, nb: Vector3, nc: Vector3, nd: Vector3) -> void:
	for tri in [[a, b, c, na, nb, nc], [a, c, d, na, nc, nd]]:
		var t: Array = tri
		for k in 3:
			_mv.append(t[k])
			_mn.append(t[k + 3])
			_muv.append(Vector2.ZERO)

func _humanoid() -> ArrayMesh:
	_mesh_reset()
	# a runner in mid stride, 1.8 m tall, facing +Z, right hand (-X) holds a weapon bar
	_limb(Vector3(0.0, 0.98, 0.0), Vector3(0.0, 1.42, 0.03), 0.2, 0.23)         # torso
	_limb(Vector3(0.0, 1.0, 0.0), Vector3(0.0, 0.55, -0.04), 0.2, 0.27)         # tunic flare
	_limb(Vector3(0.0, 1.55, 0.05), Vector3(0.0, 1.55, 0.05), 0.07, 0.07)       # neck
	_limb(Vector3(0.0, 1.69, 0.07), Vector3(0.0, 1.69, 0.07), 0.12, 0.12)       # head
	_limb(Vector3(0.0, 1.8, 0.04), Vector3(0.0, 1.8, 0.04), 0.05, 0.05)         # topknot
	_limb(Vector3(-0.26, 1.42, 0.03), Vector3(0.26, 1.42, 0.03), 0.1, 0.1)      # shoulders
	_limb(Vector3(-0.27, 1.42, 0.03), Vector3(-0.36, 1.17, 0.2), 0.075, 0.062)  # right arm
	_limb(Vector3(-0.36, 1.17, 0.2), Vector3(-0.2, 1.12, 0.52), 0.062, 0.05)
	_limb(Vector3(0.27, 1.42, 0.03), Vector3(0.38, 1.2, -0.05), 0.075, 0.062)   # left arm swings back
	_limb(Vector3(0.38, 1.2, -0.05), Vector3(0.34, 1.0, -0.22), 0.062, 0.05)
	_limb(Vector3(-0.11, 0.95, 0.0), Vector3(-0.13, 0.52, 0.28), 0.11, 0.08)    # right leg forward
	_limb(Vector3(-0.13, 0.52, 0.28), Vector3(-0.1, 0.07, 0.18), 0.08, 0.055)
	_limb(Vector3(0.11, 0.95, 0.0), Vector3(0.13, 0.5, -0.2), 0.11, 0.08)       # left leg back
	_limb(Vector3(0.13, 0.5, -0.2), Vector3(0.1, 0.1, -0.45), 0.08, 0.055)
	_limb(Vector3(-0.2, 1.12, 0.52), Vector3(-0.2, 1.5, 1.4), 0.028, 0.02)      # weapon
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = _mv
	arr[Mesh.ARRAY_NORMAL] = _mn
	arr[Mesh.ARRAY_TEX_UV] = _muv
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	return m

func _afterimage(e: Dictionary, f: Node3D) -> void:
	var prio := int(e.get("prio", 1))
	var q := fx.admit(5.0, prio)
	if q < 0.15 and prio < 2:
		return
	var n := clampi(cnt(e, 5, q), 1, 8)
	var gap := maxf(float(e.get("gap", 0.05)), 0.0)
	var wr: WeakRef = null
	if f != null:
		wr = weakref(f)
	for k in n:
		if k == 0:
			_ghost(wr, e, 0, n)
		else:
			fx.after(gap * float(k), _ghost.bind(wr, e, k, n))

## Spawns one ghost where the fighter is now (this runs after `k * gap` seconds).
func _ghost(ref: WeakRef, e: Dictionary, k: int, n: int) -> void:
	var f: Node3D = null
	if ref != null:
		var o = ref.get_ref()
		if o is Node3D:
			f = o
	var style := String(e.get("style", "ghost"))
	var st: Dictionary = GHOST_STYLES.get(style, GHOST_STYLES["ghost"])
	var c1 := col(e, "color", f, String(st.c))
	var c2 := col(e, "color2", f, String(st.c2))
	var life := dur(e, 0.5)
	var older := 1.0 - float(k) / float(maxi(n - 1, 1))      # 1 for the first (oldest) ghost
	var a0 := (1.0 - 0.45 * older) * gain(e)
	var h := 1.0
	if f != null:
		var d = f.get("data")
		if d is Dictionary:
			h = float((d as Dictionary).get("height", 1.0))
	var m: Mesh = _gh_mesh
	var scl := h
	var lean := 0.1
	if f != null and f.has_method("fx_ghost_mesh"):
		var gm = f.call("fx_ghost_mesh")
		if gm is Mesh:
			m = gm
			scl = 1.0
			lean = 0.0
	var gi := _gh_i
	_gh_i = (_gh_i + 1) % GHOST_N
	var node := _gh_nodes[gi]
	node.mesh = m
	var basis := Basis(Vector3.UP, fx.yaw_of(f)) * Basis(Vector3.RIGHT, lean) * Basis.from_scale(Vector3.ONE * scl)
	node.global_transform = Transform3D(basis, fx.base_pos(f))
	node.visible = true
	var mat := _gh_mats[gi]
	mat.set_shader_parameter("col", c1)
	mat.set_shader_parameter("col2", c2)
	mat.set_shader_parameter("alpha0", a0)
	mat.set_shader_parameter("rim_pow", float(st.rim))
	mat.set_shader_parameter("fill", float(st.fill))
	mat.set_shader_parameter("flame", float(st.flame))
	mat.set_shader_parameter("crisp", float(st.crisp))
	mat.set_shader_parameter("sparkle", float(st.sparkle))
	mat.set_shader_parameter("t", 0.0)
	mat.set_shader_parameter("age", 0.0)
	_gh_age[gi] = 0.0
	_gh_life[gi] = life

func _tick_ghosts(dt: float) -> void:
	for i in GHOST_N:
		if _gh_life[i] <= 0.0:
			continue
		_gh_age[i] += dt
		var k := _gh_age[i] / _gh_life[i]
		if k >= 1.0:
			_gh_life[i] = 0.0
			_gh_nodes[i].visible = false
		else:
			_gh_mats[i].set_shader_parameter("t", k)
			_gh_mats[i].set_shader_parameter("age", _gh_age[i])

# ================================================================ spirit beasts: setup

func _build_beasts() -> void:
	var quad := QuadMesh.new()
	quad.size = Vector2.ONE
	quad.custom_aabb = AABB(Vector3(-0.9, -0.9, -0.9), Vector3(1.8, 1.8, 1.8))
	fx.props.pool("sp_sprite", 10, quad, "fx_beast", {"noise": _noise})
	fx.ribbons.pool("sp_rib", 12, "fx_spirit_ribbon")
	var em := fx.sm("fx_spark", {"hot": Color(3.2, 2.8, 2.2), "cold": Color(1.5, 1.0, 0.6), "width": 0.03, "stretch": 0.03, "min_len": 0.06, "flicker": 0.6})
	fx.pool_new("sp_ember", 8, 12, 1.8, fx.quad_mesh(em), {"gravity": Vector3(0, -0.9, 0), "drag": 0.5, "turb": 3.0})

func _read_camera() -> void:
	var cam := fx.get_viewport().get_camera_3d()
	if cam != null:
		_cr = cam.global_transform.basis.x
		_cu = cam.global_transform.basis.y

# ---- paths in the beast frame: x left, y up, z forward (metres), u is the progress 0..1 (can go outside)

func _path_raw(pid: int, u: float, reach: float, s: float) -> Vector3:
	match pid:
		P_DIVE:
			var v := absf(2.0 * u - 1.0)
			return Vector3(3.2 * s * sin(u * 5.0), 1.4 + 12.0 * s * pow(v, 1.5), reach * (-0.1 + 1.3 * u))
		P_CIRCLE:
			var a := (u * 1.4 - 0.2) * TAU + 2.4
			var r := reach * 0.45 + 1.0
			return Vector3(cos(a) * r, 2.4 + 3.0 * s * u + 0.5 * sin(u * 9.0), sin(a) * r + reach * 0.1)
		P_RISE:
			var a2 := u * TAU * 2.0
			var r2 := 2.6 * s * (1.0 - 0.35 * u)
			return Vector3(cos(a2) * r2, 0.8 + 16.0 * s * pow(maxf(u, 0.0), 1.25), 1.8 + sin(a2) * r2 + reach * 0.15 * u)
		P_FLY:
			return Vector3(3.0 * s * sin(u * TAU * 1.25 + 0.6), 3.6 * s + 1.4 * s * sin(u * TAU * 1.5), reach * (-0.7 + 2.2 * u))
		P_POUNCE:
			return Vector3(lerpf(3.6 * s, 0.0, u), 1.0 * s + 5.6 * s * u * (1.0 - u), lerpf(-0.8, reach * 0.8, u))
		P_SLITHER:
			var wob := 2.2 * s * sin(u * 7.0) * (1.0 - 0.6 * u)
			var rear := 1.4 * s * smoothstep(0.55, 0.78, u) - 1.2 * s * smoothstep(0.78, 0.95, u)
			return Vector3(wob, 0.3 + rear, lerpf(-1.0, reach * 0.7, u) + 1.2 * smoothstep(0.78, 0.95, u))
	return Vector3.ZERO

## The path, continued in a straight line before 0 and after 1 (a body can trail out of the sky or the ground).
func _path(pid: int, u: float, reach: float, s: float) -> Vector3:
	var r := Vector3.ZERO
	if u < 0.0:
		if pid == P_RISE:
			return _path_raw(pid, 0.0, reach, s)
		var p0 := _path_raw(pid, 0.0, reach, s)
		var p1 := _path_raw(pid, 0.04, reach, s)
		r = p0 + (p1 - p0) * (u / 0.04)
		r.y = maxf(r.y, 0.2)
		return r
	if u > 1.0:
		var q1 := _path_raw(pid, 1.0, reach, s)
		var q0 := _path_raw(pid, 0.96, reach, s)
		r = q1 + (q1 - q0) * ((u - 1.0) / 0.04)
		r.y = maxf(r.y, 0.2)
		return r
	return _path_raw(pid, u, reach, s)

func _wpos(b: Dictionary, tau: float) -> Vector3:
	var p := _path(int(b.pid), tau, float(b.reach), float(b.scl))
	var c: Vector3 = b.c
	var lf: Vector3 = b.lf
	var fw: Vector3 = b.fw
	return c + lf * p.x + Vector3.UP * p.y + fw * p.z

func _path_len(pid: int, reach: float, s: float) -> float:
	var total := 0.0
	var prev := _path_raw(pid, 0.0, reach, s)
	for i in 24:
		var cur := _path_raw(pid, float(i + 1) / 24.0, reach, s)
		total += prev.distance_to(cur)
		prev = cur
	return maxf(total, 1.0)

func _tau(b: Dictionary, k: float) -> float:
	return lerpf(float(b.t0), float(b.t1), k)

func _prof(kind: int, s: float) -> float:
	match kind:
		0:
			return pow(1.0 - s, 0.6) * (0.55 + 0.45 * smoothstep(0.0, 0.2, s))
		1:
			return pow(1.0 - s, 0.8)
		2:
			return pow(1.0 - s, 1.1) * (0.35 + 0.65 * smoothstep(0.0, 0.1, s))
		3:
			return (0.7 + 0.3 * smoothstep(0.0, 0.2, s)) * pow(1.0 - s, 0.5)
	return pow(1.0 - s, 1.3)

## Body ribbon points: they follow the head path with a lag, and a wave travels down the body.
## prof: 0 dragon, 1 streak, 2 flame tail, 3 snake, 4 thin trail. lat: constant sideways offset (metres).
func _body(b: Dictionary, tau: float, n: int, span: float, amp: float, wl: float, ws: float, prof: int, env: float, lat: float) -> PackedVector4Array:
	var pts := PackedVector4Array()
	if env < 0.01 or span <= 0.0:
		return pts
	pts.resize(n)
	var age: float = b.age
	var lf: Vector3 = b.lf
	for j in n:
		var sj := float(j) / float(n - 1)
		var tj := tau - span * sj
		var p := _wpos(b, tj)
		var tg := _wpos(b, tj + 0.01) - p
		if tg.length() < 0.0001:
			tg = _wpos(b, tj) - _wpos(b, tj - 0.01)
		tg = tg.normalized() if tg.length() > 0.0001 else Vector3.FORWARD
		var side := tg.cross(Vector3.UP)
		side = lf if side.length() < 0.2 else side.normalized()
		var vside := side.cross(tg).normalized()
		var ph := float(j) * wl - age * ws
		var a := amp * (0.25 + 0.75 * sj)
		p += side * (sin(ph) * a + lat) + vside * cos(ph * 0.8 + 1.3) * a * 0.5
		pts[j] = Vector4(p.x, p.y, p.z, _prof(prof, sj) * env)
	return pts

# ---- ribbons and sprites of a beast

func _rib(b: Dictionary, mode: int, xmode: int, width: float, inten: float) -> int:
	var life: float = b.life
	var id := fx.ribbons.add("sp_rib", {"mode": mode, "dur": life / 0.6, "width": width, "intensity": inten * 1.8,
		"col_a": b.ca, "col_b": b.cb, "col_c": b.cc, "u": {"xmode": xmode}, "seed": float(b.seed) + float((b.rib as Array).size()) * 1.3})
	(b.rib as Array).append(id)
	return id

func _sprite(b: Dictionary, kind: int, size_m: float) -> int:
	var life: float = b.life
	var id := fx.props.add("sp_sprite", {"pos": b.c, "dur": life + 0.2, "s0": Vector3(size_m, size_m, 1.0),
		"u": {"kind": kind, "col_a": b.ca, "col_b": b.cb, "col_c": b.cc, "intensity": float(b.gain) * 1.4, "fade": 0.0, "face": 1.0, "tilt": 0.0, "phase": 0.0, "open": 0.0,
			"seed": float(b.seed) + float(kind)}})
	(b.spr as Array).append(id)
	return id

## Moves and shades sprite number i. `vel` orients profile sprites toward the way they travel on screen.
func _spr(b: Dictionary, i: int, p: Vector3, sz: float, vel: Vector3, env: float, ph: float, opn: float, orient: bool, tilt_add: float) -> void:
	var ids: Array = b.spr
	if i >= ids.size():
		return
	var faces: Array = b.faces
	var tilts: Array = b.tilts
	var face: float = faces[i]
	var tl := tilt_add
	if orient:
		var sp := vel.length()
		if sp > 0.05:
			var dx := vel.dot(_cr) / sp
			var dy := vel.dot(_cu) / sp
			if absf(dx) > 0.2:
				face = signf(dx)
				faces[i] = face
			tl = clampf(atan2(dy, maxf(absf(dx), 0.0001)), -1.4, 1.4) + tilt_add
			tl = lerpf(float(tilts[i]), tl, 1.0 - exp(-_dt * 12.0))
			tilts[i] = tl
		else:
			tl = float(tilts[i]) + tilt_add
	fx.props.update(ids[i], {"pos": p, "scale": Vector3(sz, sz, 1.0), "u": {"fade": env, "face": face, "tilt": tl, "phase": ph, "open": opn}})

# ================================================================ spirit beasts: handler

func _spirit(e: Dictionary, f: Node3D) -> void:
	var prio := int(e.get("prio", 1))
	var q := fx.admit(14.0, prio)
	if q < 0.15 and prio < 2:
		return
	var beast := String(e.get("beast", "dragon"))
	if not BEAST_PATTERNS.has(beast):
		beast = "dragon"
	var allowed: Array = BEAST_PATTERNS[beast]
	var pat := String(e.get("pattern", ""))
	if not allowed.has(pat):
		pat = String(allowed[0])
	while _beasts.size() >= BEAST_MAX:
		_end_beast(_beasts[0])
		_beasts.remove_at(0)
	var s := size(e) * 1.22
	var reach := float(e.get("reach", 10.0))
	var life := dur(e, 2.0)
	var fw := fx.fwd(f)
	var lf := Vector3.UP.cross(fw).normalized()
	var c := pos(e, f, "feet")
	var cb := col(e, "color", f, "fx")
	var ca := col(e, "color2", f, "fx2")
	var cc := cb.lerp(BEAST_EDGE[beast], 0.55).darkened(0.15)
	var pid := P_DIVE
	match pat:
		"circle":
			pid = P_CIRCLE
		"rise":
			pid = P_RISE
		"fly":
			pid = P_FLY
		"pounce":
			pid = P_SLITHER if beast == "serpent" else P_POUNCE
	var body_len: float = BEAST_LEN[beast] * s
	var span := body_len / _path_len(pid, reach, s)
	var t0 := -0.08
	if pid == P_RISE or pid == P_POUNCE or pid == P_SLITHER:
		t0 = 0.0
	var b := {"beast": beast, "pat": pat, "pid": pid, "age": 0.0, "life": life, "scl": s, "reach": reach, "c": c, "fw": fw, "lf": lf,
		"ca": ca, "cb": cb, "cc": cc, "gain": gain(e), "rib": [], "spr": [], "faces": [1.0, 1.0, 1.0, 1.0, 1.0, 1.0],
		"tilts": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0], "ev": 0, "em": 0.0, "span": span, "t0": t0, "t1": 1.0 + span * 0.9,
		"seed": _rng.randf() * 10.0, "howl": pat == "howl"}
	match beast:
		"dragon":
			_rib(b, 2, 24, 0.5 * s, 0.8)
			_rib(b, 10, 0, 0.35 * s, 0.7)
			_rib(b, 10, 0, 0.35 * s, 0.7)
			_sprite(b, 0, 3.8 * s)
			var lp := _wpos(b, 0.5)
			fx.light(Vector3(lp.x, 1.5, lp.z), cb, 3.2 * clampf(s, 0.6, 1.6), 10.0, life * 0.7)
		"tiger":
			_rib(b, 0, 20, 0.55 * s, 0.9)
			_rib(b, 0, 23, 0.4 * s, 0.7)
			_rib(b, 0, 23, 0.4 * s, 0.7)
			_sprite(b, 1, 3.8 * s)
			_sprite(b, 8, 5.5 * s)
		"phoenix":
			_rib(b, 3, 0, 0.5 * s, 1.0)
			_rib(b, 3, 0, 0.4 * s, 1.0)
			_rib(b, 3, 0, 0.4 * s, 1.0)
			_sprite(b, 6, 7.0 * s)
			_sprite(b, 6, 7.0 * s)
			var fcs: Array = b.faces
			fcs[1] = -1.0
			_sprite(b, 2, 2.4 * s)
			_sprite(b, 10, 3.0 * s)
			fx.light(c + Vector3(0, 2.0, 0) + fw * 2.0, cb, 3.0 * clampf(s, 0.6, 1.6), 9.0, life * 0.6)
		"wolf":
			var w0 := c + fw * (reach * 0.5) + lf * 1.5 * s
			var w1 := c + fw * (reach * 1.05) - lf * 1.0 * s
			if pat == "pounce":
				w0 = c + lf * 4.0 * s - fw * 2.0
				w1 = c + fw * (reach * 0.9)
			b["w0"] = w0
			b["w1"] = w1
			b["moon"] = w0 - lf * 5.0 * s + fw * 3.0 + Vector3.UP * 7.5 * s
			_rib(b, 0, 23, 0.5 * s, 0.9)
			_rib(b, 0, 23, 0.4 * s, 0.8)
			_sprite(b, 7, 8.0 * s)
			_sprite(b, 3, 3.4 * s)
			_sprite(b, 9, 9.0 * s)
			_sprite(b, 9, 9.0 * s)
			fx.light(w0 + Vector3(0, 2.0, 0), cb, 2.6 * clampf(s, 0.6, 1.6), 9.0, life * 0.7)
		"crane":
			_rib(b, 0, 22, 0.35 * s, 0.9)
			_rib(b, 10, 0, 0.3 * s, 0.8)
			_rib(b, 10, 0, 0.3 * s, 0.8)
			_sprite(b, 4, 6.5 * s)
		"serpent":
			_rib(b, 0, 21, 0.4 * s, 0.9)
			_rib(b, 9, 0, 0.6 * s, 0.6)
			_sprite(b, 5, 2.8 * s)
			var sp := _wpos(b, 0.9)
			fx.light(Vector3(sp.x, 0.8, sp.z), cb, 2.4 * clampf(s, 0.6, 1.6), 8.0, life * 0.5)
	_beasts.append(b)

func _end_beast(b: Dictionary) -> void:
	for id in b.rib:
		fx.ribbons.stop(int(id))
	for id in b.spr:
		fx.props.stop(int(id))

# ================================================================ spirit beasts: per frame

func _tick_beast(b: Dictionary, dt: float) -> bool:
	b.age += dt
	var life: float = b.life
	var k: float = float(b.age) / life
	if k >= 1.0:
		return false
	var env := smoothstep(0.0, 0.1, k) * (1.0 - smoothstep(0.82, 1.0, k))
	match String(b.beast):
		"dragon":
			_t_dragon(b, k, env)
		"tiger":
			_t_tiger(b, k, env)
		"phoenix":
			_t_phoenix(b, k, env, dt)
		"wolf":
			_t_wolf(b, k, env)
		"crane":
			_t_crane(b, k, env)
		"serpent":
			_t_serpent(b, k, env)
	return true

func _vel_of(b: Dictionary, tau: float) -> Vector3:
	return _wpos(b, tau + 0.01) - _wpos(b, tau)

func _t_dragon(b: Dictionary, k: float, env: float) -> void:
	var s: float = b.scl
	var span: float = b.span
	var tau := _tau(b, k)
	var head := _wpos(b, tau)
	var vel := _vel_of(b, tau)
	var ids: Array = b.rib
	fx.ribbons.set_points(ids[0], _body(b, tau, 24, span, 0.9 * s, 0.55, 7.0, 0, env, 0.0))
	fx.ribbons.set_points(ids[1], _body(b, tau - 0.02, 20, span * 0.85, 1.1 * s, 0.55, 7.0, 4, env * 0.7, 0.9 * s))
	fx.ribbons.set_points(ids[2], _body(b, tau - 0.03, 20, span * 0.8, 1.1 * s, 0.55, 7.0, 4, env * 0.7, -0.9 * s))
	var fw: Vector3 = b.fw
	var vd := vel.normalized() if vel.length() > 0.0001 else fw
	var opn := 0.35 + 0.6 * absf(sin(float(b.age) * 3.2))
	_spr(b, 0, head + vd * 1.1 * s, 3.8 * s, vel, env, 0.0, opn, true, 0.0)

func _t_tiger(b: Dictionary, k: float, env: float) -> void:
	var s: float = b.scl
	var k_land := 0.42
	var kp := clampf(k / k_land, 0.0, 1.0)
	var head := _wpos(b, kp)
	var collapse := 1.0 - smoothstep(k_land, k_land + 0.2, k)
	var span: float = float(b.span) * collapse
	var wenv := env * (1.0 - smoothstep(0.5, 0.72, k))
	var ids: Array = b.rib
	fx.ribbons.set_points(ids[0], _body(b, kp, 24, span, 0.25 * s, 0.8, 9.0, 1, wenv, 0.0))
	fx.ribbons.set_points(ids[1], _body(b, kp - 0.01, 16, span * 0.7, 0.35 * s, 1.1, 12.0, 4, wenv * 0.7, 0.55 * s))
	fx.ribbons.set_points(ids[2], _body(b, kp - 0.02, 16, span * 0.7, 0.35 * s, 1.1, 12.0, 4, wenv * 0.7, -0.55 * s))
	var punch := exp(-maxf(k - k_land, 0.0) * 9.0) if k >= k_land else 0.0
	var hs := lerpf(1.8, 3.8, smoothstep(0.0, 1.0, kp)) * s * (1.0 + 0.22 * punch)
	var opn := lerpf(0.1, 1.0, smoothstep(k_land - 0.04, k_land + 0.08, k))
	var hp := head + Vector3.UP * 0.9 * s
	_spr(b, 0, hp, hs, Vector3.ZERO, env * smoothstep(0.0, 0.2, kp), 0.0, opn, false, 0.0)
	var t_land := k_land * float(b.life)
	var claw := clampf((float(b.age) - t_land) / 0.2, 0.0, 1.0)
	var fw: Vector3 = b.fw
	_spr(b, 1, head + Vector3.UP * 1.4 * s + fw * 0.8 * s, 5.5 * s, Vector3.ZERO, env * (1.0 - smoothstep(0.7, 0.9, k)) * (1.0 if k >= k_land else 0.0), claw, 0.0, false, 0.0)
	if (int(b.ev) & 1) == 0 and k >= k_land:
		b.ev = int(b.ev) | 1
		var g := Vector3(head.x, 0.0, head.z)
		fx.ring(g, 4.5 * s)
		fx.emit("puff", g + Vector3(0, 0.2, 0), {"dir": Vector3.UP, "cone": 0.8, "count": 8.0, "speed": Vector2(0.6, 2.6), "life": Vector2(0.6, 1.0),
			"psize": Vector2(0.9, 1.5), "disc_r": 0.6, "radial": 2.0})
		fx.emit("spark", g + Vector3(0, 0.3, 0), {"dir": Vector3.UP, "cone": 1.2, "speed": Vector2(3.0, 10.0), "count": 18.0, "life": Vector2(0.2, 0.5),
			"psize": Vector2(0.7, 1.3), "stagger": 0.03, "tint": Vector3(1, 1, 1)})
		fx.light(g + Vector3(0, 1.2, 0), b.cb, 4.0 * clampf(s, 0.6, 1.6), 8.0, 0.8)

func _t_phoenix(b: Dictionary, k: float, env: float, dt: float) -> void:
	var s: float = b.scl
	var span: float = b.span
	var tau := _tau(b, k)
	var head := _wpos(b, tau)
	var vel := _vel_of(b, tau)
	var vd := vel.normalized() if vel.length() > 0.0001 else Vector3.UP
	var ids: Array = b.rib
	fx.ribbons.set_points(ids[0], _body(b, tau - 0.01, 24, span, 0.7 * s, 0.5, 6.0, 2, env, 0.0))
	fx.ribbons.set_points(ids[1], _body(b, tau - 0.01, 22, span * 0.85, 0.9 * s, 0.5, 6.0, 2, env * 0.9, 0.45 * s))
	fx.ribbons.set_points(ids[2], _body(b, tau - 0.01, 22, span * 0.85, 0.9 * s, 0.5, 6.0, 2, env * 0.9, -0.45 * s))
	var age: float = b.age
	var flap := 0.7 * sin(age * 7.0) - 0.1
	_spr(b, 0, head, 9.5 * s, Vector3.ZERO, env, 0.0, 0.0, false, flap)
	_spr(b, 1, head, 9.5 * s, Vector3.ZERO, env, 0.0, 0.0, false, flap)
	_spr(b, 2, head + vd * 1.0 * s, 2.4 * s, vel, env, 0.0, 0.0, true, 0.0)
	_spr(b, 3, head, 3.0 * s, Vector3.ZERO, env * (0.8 + 0.2 * sin(age * 11.0)), 0.0, 0.0, false, 0.0)
	b.em = float(b.em) - dt
	if float(b.em) <= 0.0 and env > 0.2:
		b.em = 0.18
		var cb: Color = b.cb
		fx.emit("sp_ember", head, {"dir": Vector3.DOWN, "cone": 2.4, "speed": Vector2(0.2, 1.6), "count": 8.0, "life": Vector2(1.0, 1.6),
			"psize": Vector2(0.8, 1.5), "tint": Vector3(cb.r, cb.g, cb.b) * 1.2, "disc_r": 0.8})

func _wolf_p(b: Dictionary, kl: float) -> Vector3:
	var w0: Vector3 = b.w0
	var w1: Vector3 = b.w1
	var s: float = b.scl
	return w0.lerp(w1, kl) + Vector3.UP * (4.0 * 1.7 * s * kl * (1.0 - kl))

func _t_wolf(b: Dictionary, k: float, env: float) -> void:
	var s: float = b.scl
	var howl: bool = b.howl
	var age: float = b.age
	var k0 := 0.45 if howl else 0.05
	var k1 := 0.78 if howl else 0.55
	var kl := clampf((k - k0) / (k1 - k0), 0.0, 1.0)
	var span := 0.5
	var ids: Array = b.rib
	var leaping := kl > 0.001 and kl < 1.0 or (kl >= 1.0 and k < k1 + 0.12)
	var wenv := env * (1.0 - smoothstep(k1, k1 + 0.15, k)) if leaping else 0.0
	for j in 2:
		var pts := PackedVector4Array()
		if wenv > 0.01:
			pts.resize(16)
			for i in 16:
				var sj := float(i) / 15.0
				var p := _wolf_p(b, maxf(kl - span * sj * 0.5, 0.0))
				var wv := sin(float(i) * 0.7 - age * 8.0 + float(j) * 2.0) * 0.35 * s * (0.3 + sj)
				var side: Vector3 = b.lf
				p += side * (wv + (0.45 if j == 0 else -0.45) * s) + Vector3.UP * (0.55 * s + cos(float(i) * 0.6 - age * 6.0) * 0.2 * s)
				pts[i] = Vector4(p.x, p.y, p.z, _prof(4, sj) * wenv)
		fx.ribbons.set_points(ids[j], pts)
	var w0: Vector3 = b.w0
	var base := _wolf_p(b, kl)
	var pose := smoothstep(0.0, 0.35, kl)
	var vel := _wolf_p(b, minf(kl + 0.02, 1.0)) - _wolf_p(b, kl)
	if kl <= 0.0 or kl >= 1.0:
		vel = Vector3.ZERO
	var c_off := lerpf(0.97, 0.5, pose) * s
	var moon: Vector3 = b.moon
	var wolf_pos := base + Vector3.UP * c_off
	var fcs: Array = b.faces
	if kl <= 0.0:
		# facing the moon while it howls
		fcs[1] = 1.0 if (moon - w0).dot(_cr) >= 0.0 else -1.0
	var opn := 0.0
	if howl and k > 0.12 and k < k0:
		opn = 0.6 + 0.4 * sin(age * 6.0)
	var wenv_w := env * (1.0 - smoothstep(k1 + 0.02, k1 + 0.16, k))
	_spr(b, 1, wolf_pos, 3.4 * s, vel, wenv_w, pose, opn, kl > 0.0 and kl < 1.0, 0.0)
	var men := 0.0
	if howl:
		men = smoothstep(0.06, 0.25, k) * (1.0 - smoothstep(0.72, 0.9, k))
	_spr(b, 0, moon, 8.0 * s, Vector3.ZERO, men * 0.9, 0.0, 0.0, false, 0.4)
	# howl rings leave the muzzle
	var face: float = fcs[1]
	var mz := w0 + Vector3.UP * c_off + _cr * (0.48 * face * 1.7 * s) + _cu * (0.6 * 1.7 * s)
	for r in 2:
		var rs := 0.18 + 0.09 * float(r)
		var rp := clampf((k - rs) / 0.2, 0.0, 1.0)
		var ren := (1.0 - rp) * (1.0 if (howl and k >= rs) else 0.0)
		_spr(b, 2 + r, mz, 9.0 * s, Vector3.ZERO, ren, rp, 0.0, false, 0.0)
	if (int(b.ev) & 1) == 0 and kl >= 1.0:
		b.ev = int(b.ev) | 1
		var w1: Vector3 = b.w1
		fx.emit("puff", Vector3(w1.x, 0.15, w1.z), {"dir": Vector3.UP, "cone": 0.7, "count": 7.0, "speed": Vector2(0.5, 2.0), "life": Vector2(0.5, 0.9),
			"psize": Vector2(0.8, 1.3), "disc_r": 0.5, "radial": 1.6})

func _t_crane(b: Dictionary, k: float, env: float) -> void:
	var s: float = b.scl
	var span: float = b.span
	var tau := _tau(b, k)
	var head := _wpos(b, tau)
	var vel := _vel_of(b, tau)
	var fw: Vector3 = b.fw
	var vd := vel.normalized() if vel.length() > 0.0001 else fw
	var ids: Array = b.rib
	fx.ribbons.set_points(ids[0], _body(b, tau - 0.015, 22, span, 0.5 * s, 0.4, 3.0, 4, env, 0.0))
	fx.ribbons.set_points(ids[1], _body(b, tau - 0.03, 18, span * 0.8, 0.8 * s, 0.5, 4.0, 4, env * 0.6, 0.9 * s))
	fx.ribbons.set_points(ids[2], _body(b, tau - 0.03, 18, span * 0.8, 0.8 * s, 0.5, 4.0, 4, env * 0.6, -0.9 * s))
	var flap := sin(float(b.age) * 5.2)
	_spr(b, 0, head + vd * 0.5 * s, 6.5 * s, vel, env, flap, 0.0, true, 0.0)

func _t_serpent(b: Dictionary, k: float, env: float) -> void:
	var s: float = b.scl
	var kp := clampf(k / 0.8, 0.0, 1.0)
	var head := _wpos(b, kp)
	var vel := _wpos(b, minf(kp + 0.02, 1.1)) - head
	var span: float = float(b.span) * (1.0 - 0.5 * smoothstep(0.8, 1.0, k))
	var ids: Array = b.rib
	fx.ribbons.set_points(ids[0], _body(b, kp, 24, span, 0.55 * s, 0.7, 6.0, 3, env, 0.0))
	fx.ribbons.set_points(ids[1], _body(b, kp - 0.02, 16, span * 0.7, 0.6 * s, 0.7, 6.0, 4, env * 0.5, 0.0))
	var strike := smoothstep(0.82, 0.95, kp)
	var fw: Vector3 = b.fw
	var vd := vel.normalized() if vel.length() > 0.0001 else fw
	_spr(b, 0, head + vd * 0.9 * s + Vector3.UP * 0.3 * s, 2.8 * s, vel, env, 0.0, 0.2 + 0.8 * strike, true, 0.0)
	if (int(b.ev) & 1) == 0 and kp >= 0.93:
		b.ev = int(b.ev) | 1
		var g := Vector3(head.x, 0.0, head.z)
		fx.ring(g, 3.0 * s)
		fx.emit("puff", g + Vector3(0, 0.2, 0), {"dir": Vector3.UP, "cone": 0.9, "count": 6.0, "speed": Vector2(0.5, 2.2), "life": Vector2(0.5, 0.9),
			"psize": Vector2(0.7, 1.2), "disc_r": 0.4, "radial": 1.6})
		fx.emit("spark", g + Vector3(0, 0.3, 0), {"dir": Vector3.UP, "cone": 1.0, "speed": Vector2(2.0, 7.0), "count": 12.0, "life": Vector2(0.2, 0.45),
			"psize": Vector2(0.6, 1.1), "stagger": 0.02, "tint": Vector3(0.7, 1.0, 0.5)})

class_name WorldBanners
extends Node3D
## Flags and bases (owner: weather agent). Contract: docs/MAP_KIT.md 4 and 5b.
##   build_steps(ctx): the 22 + 10 Wei army standards of Changban (only when ctx.map.legacy == "changban"; other maps get their banners
##     from KitSiege banner_pole pieces).
##   set_bases(bases, ctx): for every campaign base a tall flag pole with a cloth (shader world_banner) and a glowing ground ring
##     (shader world_base_ring) at the base radius. owner "player" blue-teal cloth with a white allied mark, "enemy" red with the gold
##     glyph 曹 (the glyph is `glyph` of the base: cao, wei, ally, none), "neutral" grey. style "gate" hangs the flag on the roof of the
##     gate piece (base.gate = id of the gate in ctx.pieces).
##   set_base_owner(id, team): team 0 player, 1 enemy, -1 neutral; the colours blend in 1.2 s with a flash.
##   set_base_contested(id, on): a faint light column over the base.

const ASSET := "res://assets/world/"
const W := 1.15
const H := 3.1
const WIND_YAW := -0.5191461     ## atan2(-0.5, 0.87): a flag points downwind, the same wind as grass and cloth
const BLEND_TIME := 1.2

const CLOTH := {0: Color(0.05, 0.30, 0.36), 1: Color(0.38, 0.06, 0.04), -1: Color(0.27, 0.27, 0.29)}
const MARK := {0: Color(0.92, 0.95, 0.97), 1: Color(0.78, 0.6, 0.24), -1: Color(0.58, 0.58, 0.6)}
const RING := {0: Color(0.25, 0.75, 1.0), 1: Color(1.0, 0.22, 0.12), -1: Color(0.75, 0.75, 0.78)}

var _ctx: WorldCtx
var _mesh: ArrayMesh
var _pole: ArrayMesh
var _weave: Texture2D
var _weave_n: Texture2D
var _glyphs := {}
var _solid: ShaderMaterial
var _shader: Shader
var _rng := RandomNumberGenerator.new()
var _bases := {}

# ============================================================================================ shared parts

func _flag_mesh(nx := 8, ny := 22) -> ArrayMesh:
	return cloth_mesh(W, H, nx, ny)

## A flag cloth: x from the pole (0) to the free edge (w), hanging down to -h, UV.x along the cloth, UV.y from the top; nx by ny quads.
static func cloth_mesh(w: float, h: float, nx := 8, ny := 22) -> ArrayMesh:
	var v := PackedVector3Array()
	var n := PackedVector3Array()
	var uv := PackedVector2Array()
	var idx := PackedInt32Array()
	for j in ny + 1:
		for i in nx + 1:
			var u := float(i) / nx
			var t := float(j) / ny
			v.append(Vector3(u * w, -t * h, 0))
			n.append(Vector3(0, 0, 1))
			uv.append(Vector2(u, t))
	for j in ny:
		for i in nx:
			var a := j * (nx + 1) + i
			idx.append_array(PackedInt32Array([a, a + 1, a + nx + 1, a + 1, a + nx + 2, a + nx + 1]))
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = v
	arr[Mesh.ARRAY_NORMAL] = n
	arr[Mesh.ARRAY_TEX_UV] = uv
	arr[Mesh.ARRAY_INDEX] = idx
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	m.custom_aabb = AABB(Vector3(-0.5, -h - 0.5, -1.0), Vector3(w + 1.0, h + 1.0, 2.0))
	return m

func _pole_mesh() -> ArrayMesh:
	var k := MeshKit.new()
	var wood := Color(0.16, 0.1, 0.06)
	k.add(MeshKit.cyl(0.035, 0.055, 6.0, 8), MeshKit.at(Vector3(0, 3.0, 0)), wood, 0.0, 0.8)
	k.add(MeshKit.cyl(0.022, 0.022, 1.5, 6), MeshKit.at(Vector3(0.62, 5.32, 0), Vector3(0, 0, 90)), wood, 0.0, 0.8)
	k.add(MeshKit.cyl(0.0, 0.065, 0.34, 6), MeshKit.at(Vector3(0, 6.17, 0)), Color(0.55, 0.5, 0.42), 0.8, 0.35)
	k.add(MeshKit.ball(0.05, 8), MeshKit.at(Vector3(0, 5.96, 0)), Color(0.7, 0.55, 0.2), 0.8, 0.4)
	k.add(MeshKit.cyl(0.02, 0.05, 0.28, 6), MeshKit.at(Vector3(0, 5.8, 0)), Color(0.5, 0.06, 0.05), 0.0, 0.9)
	k.add(MeshKit.ball(0.04, 8), MeshKit.at(Vector3(1.37, 5.32, 0)), Color(0.7, 0.55, 0.2), 0.8, 0.4)
	return k.build()

func _tex(file: String) -> Texture2D:
	var path := ASSET + "tex/" + file
	if ResourceLoader.exists(path):
		var t := load(path) as Texture2D
		if t != null:
			return t
	return null

func _flat_tex(c: Color) -> Texture2D:
	var img := Image.create(4, 4, false, Image.FORMAT_RGBA8)
	img.fill(c)
	return ImageTexture.create_from_image(img)

## Loads everything once; every texture has a code-made stand-in so that a missing file never stops the build.
func _prepare() -> void:
	if _mesh != null:
		return
	_mesh = _flag_mesh()
	_pole = _pole_mesh()
	_weave = _tex("props/jacquard_d.jpg")
	if _weave == null:
		_weave = _flat_tex(Color(0.33, 0.33, 0.33, 1.0))
	_weave_n = _tex("props/jacquard_n.jpg")
	if _weave_n == null:
		_weave_n = _flat_tex(Color(0.5, 0.5, 1.0, 1.0))
	var none := _flat_tex(Color(1, 1, 1, 0))
	_glyphs = {"none": none}
	for pair in [["cao", "glyph_cao.png"], ["wei", "glyph_wei.png"], ["ally", "fx_mark_ally.png"]]:
		var t := _tex(pair[1] as String)
		_glyphs[pair[0]] = t if t != null else none
	var sm := ShaderMaterial.new()
	sm.shader = load("res://shaders/solid.gdshader") as Shader
	_solid = sm
	_shader = load("res://shaders/world_banner.gdshader") as Shader

func _cloth_mat(cloth: Color, mark: Color, glyph: Texture2D, seed_value: float, amp: float) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = _shader
	m.set_shader_parameter("cloth", cloth)
	m.set_shader_parameter("gold", mark)
	m.set_shader_parameter("weave", _weave)
	m.set_shader_parameter("weave_n", _weave_n)
	m.set_shader_parameter("glyph", glyph)
	m.set_shader_parameter("seed", seed_value)
	m.set_shader_parameter("amp", amp)
	m.set_shader_parameter("size", Vector2(W, H))
	return m

func _ground(x: float, z: float) -> float:
	if _ctx != null:
		return _ctx.height(x, z)
	return 0.0

# ============================================================================================ the Changban standards

func build_steps(ctx: WorldCtx) -> Array[Callable]:
	_ctx = ctx
	var steps: Array[Callable] = []
	if String(ctx.map.get("legacy", "")) != "changban":
		return steps
	steps.append(_step_init)
	var pos := _legacy_positions()
	var i := 0
	while i < pos.size():
		steps.append(_step_standards.bind(pos.slice(i, i + 8)))
		i += 8
	return steps

## 22 standards on a ring (17..42 m from the centre) and 10 placed by hand: exactly the positions of the first version.
func _legacy_positions() -> Array:
	var rng := RandomNumberGenerator.new()
	rng.seed = 5
	var out: Array = []
	for i in 22:
		var an := i * TAU / 22.0 + rng.randf() * 0.2
		out.append(Vector3(cos(an), 0, sin(an)) * rng.randf_range(17, 42))
	for p in [Vector3(-9, 0, 59), Vector3(11, 0, 59), Vector3(-36, 0, 56), Vector3(38, 0, 54), Vector3(-60, 0, 30), Vector3(62, 0, 8), Vector3(-58, 0, -40), Vector3(48, 0, -52), Vector3(0, 0, -58), Vector3(-26, 0, -52)]:
		out.append(p)
	return out

func _step_init() -> void:
	_prepare()
	_rng.seed = 41

func _step_standards(list: Array) -> void:
	_prepare()
	for p in list:
		var pos: Vector3 = p
		pos.y = _ground(pos.x, pos.z)
		_add_standard(pos)

## One Wei standard: the order of the random numbers is the one of the first version, so the look does not change.
func _add_standard(pos: Vector3) -> void:
	var r := _rng.randf()
	var yaw := WIND_YAW + _rng.randf_range(-0.3, 0.3)
	var pm := MeshInstance3D.new()
	pm.mesh = _pole
	pm.material_override = _solid
	pm.position = pos
	pm.rotation.y = yaw
	pm.rotation.z = _rng.randf_range(-0.03, 0.03)
	add_child(pm)
	var cloth := Color(0.34, 0.25, 0.07)
	if r < 0.68:
		cloth = Color(0.07, 0.12, 0.30)
	elif r < 0.88:
		cloth = Color(0.38, 0.06, 0.04)
	var glyph := _glyphs["cao"] as Texture2D if _rng.randf() < 0.65 else _glyphs["wei"] as Texture2D
	var seed_value := _rng.randf() * 20.0
	var amp := _rng.randf_range(0.26, 0.4)
	var m := _cloth_mat(cloth, Color(0.78, 0.6, 0.24), glyph, seed_value, amp)
	var f := MeshInstance3D.new()
	f.mesh = _mesh
	f.material_override = m
	f.position = pos + Basis(Vector3.UP, yaw) * Vector3(0.04, 5.55, 0.0)
	f.rotation.y = yaw
	add_child(f)

## Positions of the first version, for callers that place standards themselves.
func build(positions: Array) -> void:
	_prepare()
	_rng.seed = 41
	for p in positions:
		_add_standard(p as Vector3)

# ============================================================================================ one flag (for banner poles and kits)

const FLAG_GOLD := Color(0.78, 0.6, 0.24)
const FLAG_INK := Color(0.3, 0.05, 0.04)
static var _s_mesh := {}
static var _s_tex := {}
static var _s_shader: Shader

static func _s_load(file: String) -> Texture2D:
	if _s_tex.has(file):
		return _s_tex[file] as Texture2D
	var t: Texture2D = null
	var path := ASSET + "tex/" + file
	if ResourceLoader.exists(path):
		t = load(path) as Texture2D
	_s_tex[file] = t
	return t

static func _s_flat(key: String, c: Color) -> Texture2D:
	if _s_tex.has(key) and _s_tex[key] != null:
		return _s_tex[key] as Texture2D
	var img := Image.create(4, 4, false, Image.FORMAT_RGBA8)
	img.fill(c)
	var t := ImageTexture.create_from_image(img)
	_s_tex[key] = t
	return t

## Cloth colour and mark colour of a flag colour name: blue red black gold green white, or "#rrggbb".
static func flag_colors(color: String) -> Array:
	match color:
		"blue":
			return [Color(0.07, 0.12, 0.30), FLAG_GOLD]
		"red":
			return [Color(0.38, 0.06, 0.04), FLAG_GOLD]
		"black":
			return [Color(0.05, 0.05, 0.065), FLAG_GOLD]
		"gold":
			return [Color(0.58, 0.44, 0.1), FLAG_INK]
		"green":
			return [Color(0.07, 0.24, 0.1), FLAG_GOLD]
		"white":
			return [Color(0.78, 0.76, 0.7), FLAG_INK]
	if color.begins_with("#") and color.length() >= 7:
		var c := Color(color)
		var lum := c.r * 0.3 + c.g * 0.59 + c.b * 0.11
		return [c, FLAG_INK if lum > 0.45 else FLAG_GOLD]
	return [Color(0.27, 0.27, 0.29), Color(0.58, 0.58, 0.6)]

## A flag that flutters in the wind: cloth mesh `size` (width x height in metres) with the army cloth shader, `glyph` = name of tex/glyph_<name>.png
## (cao wei liu shu zhao guan zhang ma zhuge sun wu zhou huang tian dong yuan lu han xu xiahou, "ally" = the allied mark, "" = none).
## The mesh starts at the origin (the pole): it extends along +X and hangs down along -Y; turn the node about Y so that it points downwind
## (atan2(-wind.z, wind.x)). `seed_value` shifts the flutter. Meshes and textures are shared between flags.
static func flag(color: String, glyph: String, size := Vector2(1.15, 3.1), seed_value := 0.0) -> MeshInstance3D:
	if _s_shader == null:
		_s_shader = load("res://shaders/world_banner.gdshader") as Shader
	var key := "%d_%d" % [int(round(size.x * 100.0)), int(round(size.y * 100.0))]
	if not _s_mesh.has(key):
		_s_mesh[key] = cloth_mesh(size.x, size.y)
	var cm := flag_colors(color)
	var tex: Texture2D = null
	if glyph == "ally":
		tex = _s_load("fx_mark_ally.png")
	elif glyph != "":
		tex = _s_load("glyph_%s.png" % glyph)
	if tex == null:
		tex = _s_flat("none", Color(1, 1, 1, 0))
	var weave := _s_load("props/jacquard_d.jpg")
	if weave == null:
		weave = _s_flat("weave", Color(0.33, 0.33, 0.33, 1.0))
	var weave_n := _s_load("props/jacquard_n.jpg")
	if weave_n == null:
		weave_n = _s_flat("weave_n", Color(0.5, 0.5, 1.0, 1.0))
	var m := ShaderMaterial.new()
	m.shader = _s_shader
	m.set_shader_parameter("cloth", cm[0] as Color)
	m.set_shader_parameter("gold", cm[1] as Color)
	m.set_shader_parameter("weave", weave)
	m.set_shader_parameter("weave_n", weave_n)
	m.set_shader_parameter("glyph", tex)
	m.set_shader_parameter("seed", seed_value)
	m.set_shader_parameter("amp", 0.34 * size.x / W)
	m.set_shader_parameter("size", size)
	var mi := MeshInstance3D.new()
	mi.name = "Flag"
	mi.mesh = _s_mesh[key] as ArrayMesh
	mi.material_override = m
	return mi

# ============================================================================================ bases

static func team_of(owner_value: Variant) -> int:
	if owner_value is String:
		var s := (owner_value as String).to_lower()
		if s == "player" or s == "ally" or s == "friendly" or s == "blue":
			return 0
		if s == "enemy" or s == "red":
			return 1
		return -1
	if owner_value is int or owner_value is float:
		var t := int(owner_value)
		return t if t == 0 or t == 1 else -1
	return -1

func _glyph_for(base: Dictionary, team: int) -> Texture2D:
	var g := String(base.get("glyph", ""))
	if g != "" and _glyphs.has(g):
		return _glyphs[g] as Texture2D
	match team:
		0:
			return _glyphs["ally"] as Texture2D
		1:
			return _glyphs["cao"] as Texture2D
	return _glyphs["none"] as Texture2D

## Builds a flag and a ring for every base ({id, name, pos: [x, z], radius, owner, style, gate}). Calling it again replaces the old ones.
func set_bases(bases: Array, ctx: WorldCtx) -> void:
	_ctx = ctx
	_prepare()
	for k in _bases:
		var old: Dictionary = _bases[k]
		var r := old["root"] as Node
		if is_instance_valid(r):
			r.queue_free()
	_bases.clear()
	var n := 0
	for b_v in bases:
		if not b_v is Dictionary:
			continue
		var b := b_v as Dictionary
		var id := String(b.get("id", "base_%d" % n))
		n += 1
		_add_base(id, b)

func _add_base(id: String, base: Dictionary) -> void:
	var team := team_of(base.get("owner", base.get("team", -1)))
	var p2 := Vector2.ZERO
	var pv: Variant = base.get("pos", [0.0, 0.0])
	if pv is Array and (pv as Array).size() >= 2:
		p2 = Vector2(float((pv as Array)[0]), float((pv as Array)[1]))
	var radius := maxf(float(base.get("radius", 8.0)), 1.0)
	var style := String(base.get("style", "flag"))
	var gy := _ground(p2.x, p2.y)
	var root := Node3D.new()
	root.name = "Base_" + id
	root.position = Vector3(p2.x, gy, p2.y)
	add_child(root)
	# ground ring
	var ring := MeshInstance3D.new()
	var q := QuadMesh.new()
	var ring_r := 0.94
	var half_quad := radius / ring_r
	q.size = Vector2.ONE * half_quad * 2.0
	q.orientation = PlaneMesh.FACE_Y
	ring.mesh = q
	var rm := ShaderMaterial.new()
	rm.shader = load("res://shaders/world_base_ring.gdshader") as Shader
	rm.set_shader_parameter("col", RING[team])
	rm.set_shader_parameter("ring_r", ring_r)
	rm.set_shader_parameter("half_width", clampf(0.14 / half_quad, 0.004, 0.05))
	rm.set_shader_parameter("seed", float(n_hash(id) % 100) * 0.37)
	ring.material_override = rm
	ring.position = Vector3(0, 0.08, 0)
	ring.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	ring.layers = 0   # not drawn: Fx.base_mark draws the ring and the haze of a base (one marker per base)
	root.add_child(ring)
	# flag: on the roof of a gate piece, or standing in the middle of the base
	var rig := Node3D.new()
	var wind_yaw := WIND_YAW
	if _ctx != null:
		wind_yaw = atan2(-_ctx.wind_dir.y, _ctx.wind_dir.x)
	var k := 1.6
	var mount: Node3D = root
	var piece: Node3D = null
	if style == "gate" and _ctx != null:
		var gv: Variant = _ctx.pieces.get(String(base.get("gate", "")), null)
		if gv is Node3D:
			piece = gv as Node3D
	if piece != null:
		var top := _piece_top(piece)
		mount = piece
		rig.position = top
		rig.rotation.y = wind_yaw - piece.rotation.y
		k = 0.9
	else:
		rig.rotation.y = wind_yaw
		if style == "camp":
			k = 1.2
	rig.scale = Vector3.ONE * k
	mount.add_child(rig)
	var pm := MeshInstance3D.new()
	pm.mesh = _pole
	pm.material_override = _solid
	rig.add_child(pm)
	var cloth := CLOTH[team] as Color
	var mark := MARK[team] as Color
	var cm := _cloth_mat(cloth, mark, _glyph_for(base, team), float(n_hash(id) % 20), 0.34)
	var f := MeshInstance3D.new()
	f.mesh = _mesh
	f.material_override = cm
	f.position = Vector3(0.04, 5.55, 0.0)
	rig.add_child(f)
	# light column (shown while contested)
	var beam := MeshInstance3D.new()
	var cyl := CylinderMesh.new()
	cyl.top_radius = 1.3
	cyl.bottom_radius = 1.3
	cyl.height = 16.0
	cyl.radial_segments = 20
	cyl.rings = 1
	cyl.cap_top = false
	cyl.cap_bottom = false
	beam.mesh = cyl
	var bm := ShaderMaterial.new()
	bm.shader = load("res://shaders/world_base_beam.gdshader") as Shader
	bm.set_shader_parameter("col", RING[team])
	bm.set_shader_parameter("height", 16.0)
	bm.set_shader_parameter("fade", 0.0)
	beam.material_override = bm
	beam.position = Vector3(0, 8.0, 0)
	beam.visible = false
	beam.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	beam.layers = 0
	root.add_child(beam)
	_bases[id] = {
		"root": root, "cloth_mat": cm, "ring_mat": rm, "beam": beam, "beam_mat": bm, "team": team, "base": base,
		"cur_cloth": cloth, "cur_mark": mark, "cur_ring": RING[team], "tween": null, "contested": false,
	}

func n_hash(s: String) -> int:
	return absi(s.hash()) % 100000

## Top of a piece (gate, tower): centre x/z and highest y of its meshes, in the piece's own frame.
func _piece_top(piece: Node3D) -> Vector3:
	var have := false
	var u := AABB()
	var stack: Array = [[piece, Transform3D.IDENTITY]]
	var visited := 0
	while not stack.is_empty() and visited < 500:
		var e: Array = stack.pop_back()
		var node := e[0] as Node
		var xf := e[1] as Transform3D
		visited += 1
		for ch in node.get_children():
			var n3 := ch as Node3D
			if n3 == null:
				continue
			var cx := xf * n3.transform
			var mi := n3 as MeshInstance3D
			if mi != null and mi.mesh != null and mi.visible:
				var bb := cx * mi.get_aabb()
				u = bb if not have else u.merge(bb)
				have = true
			stack.append([n3, cx])
	if not have:
		return Vector3(0, 12.0, 0)
	var c := u.get_center()
	return Vector3(c.x, u.end.y, c.z)

## team 0 player side, 1 enemy, -1 neutral. Cloth, mark and ring change colour in 1.2 s, with a flash; the emblem switches in the middle.
func set_base_owner(id: String, team: int) -> void:
	if not _bases.has(id):
		return
	var b: Dictionary = _bases[id]
	var t := team if team == 0 or team == 1 else -1
	if int(b["team"]) == t:
		return
	b["team"] = t
	var cm := b["cloth_mat"] as ShaderMaterial
	var rm := b["ring_mat"] as ShaderMaterial
	var bm := b["beam_mat"] as ShaderMaterial
	var c0 := b["cur_cloth"] as Color
	var m0 := b["cur_mark"] as Color
	var r0 := b["cur_ring"] as Color
	var c1 := CLOTH[t] as Color
	var m1 := MARK[t] as Color
	var r1 := RING[t] as Color
	b["cur_cloth"] = c1
	b["cur_mark"] = m1
	b["cur_ring"] = r1
	var glyph := _glyph_for(b["base"] as Dictionary, t)
	var old_tw: Variant = b.get("tween", null)
	if old_tw is Tween and (old_tw as Tween).is_valid():
		(old_tw as Tween).kill()
	if not is_inside_tree():
		cm.set_shader_parameter("cloth", c1)
		cm.set_shader_parameter("gold", m1)
		cm.set_shader_parameter("glyph", glyph)
		rm.set_shader_parameter("col", r1)
		bm.set_shader_parameter("col", r1)
		return
	var step := func(kk: float) -> void:
		cm.set_shader_parameter("cloth", c0.lerp(c1, kk))
		cm.set_shader_parameter("gold", m0.lerp(m1, kk))
		cm.set_shader_parameter("flash", 1.0 - kk)
		var rc := r0.lerp(r1, kk)
		rm.set_shader_parameter("col", rc)
		rm.set_shader_parameter("flash", 1.0 - kk)
		bm.set_shader_parameter("col", rc)
	var swap := func() -> void:
		cm.set_shader_parameter("glyph", glyph)
	var tw := create_tween()
	b["tween"] = tw
	tw.tween_method(step, 0.0, 1.0, BLEND_TIME)
	tw.parallel().tween_callback(swap).set_delay(BLEND_TIME * 0.5)

## A faint light column over the base while it is contested.
func set_base_contested(id: String, on: bool) -> void:
	if not _bases.has(id):
		return
	var b: Dictionary = _bases[id]
	if bool(b["contested"]) == on:
		return
	b["contested"] = on
	var beam := b["beam"] as MeshInstance3D
	var bm := b["beam_mat"] as ShaderMaterial
	if on:
		beam.visible = true
	if not is_inside_tree():
		bm.set_shader_parameter("fade", 1.0 if on else 0.0)
		beam.visible = on
		return
	var fade_step := func(kk: float) -> void:
		bm.set_shader_parameter("fade", kk)
	var hide_beam := func() -> void:
		beam.visible = false
	var tw := create_tween()
	tw.tween_method(fade_step, 0.0 if on else 1.0, 1.0 if on else 0.0, 0.5)
	if not on:
		tw.tween_callback(hide_beam)

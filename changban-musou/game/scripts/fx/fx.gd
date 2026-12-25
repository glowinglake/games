class_name Fx
extends Node3D
## Combat effects. Everything comes from fixed pools: GPU particle bursts, ground decals,
## shock waves, a musou aura, and a few lights. The CPU only starts and times the pieces.
##
## Public: spark(p), dust(p), ring(p, r), tick(dt)                         (old calls, still work)
##         hit(p, dir, heavy), block(p, dir), slam(p, r), launch(p), sweep(p, dir, range)
##         land(p, power), dodge_dust(p, dir), step(p, speed), hurt(p, dir)
##         musou_start(hero), musou_stop(), musou_burst(p)
## Data driven (see docs/FX_CATALOG.md):
##         play(entry, fighter), play_all(list, fighter)
##         projectile(p, f) -> id, projectile_move(id, pos, dir), projectile_end(id, hit)
##         status(f, kind, time), status_clear(f), telegraph(e, f) -> id, telegraph_set(id, pos, dir, fill), telegraph_end(id)
##         base_mark(id, pos, radius, team, progress), base_clear(id), weather(kind, intensity), screen(kind, e)
##         stop_all()

const SH := "res://shaders/"

static var _nfbm: ImageTexture

## Soft seamless noise shared by all effect shaders.
static func noise_fbm() -> ImageTexture:
	if _nfbm == null:
		var n := FastNoiseLite.new()
		n.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
		n.frequency = 0.018
		n.fractal_octaves = 4
		n.seed = 4
		var img := n.get_seamless_image(256, 256)
		img.generate_mipmaps()
		_nfbm = ImageTexture.create_from_image(img)
	return _nfbm

var _slots: Array[GPUParticles3D] = []
var _smats: Array[ShaderMaterial] = []
var _left := PackedFloat32Array()
var _live: Array[int] = []
var _pools := {}
var _tscale := 1.0
var _hit_n := 0
var _sun_dir := Vector3(0.35, 0.22, 0.9)
var _sun_col := Color(1.0, 0.68, 0.43)
var _lights: Array[OmniLight3D] = []
var _light_t := PackedFloat32Array()
var _light_e := PackedFloat32Array()
var _light_p := PackedFloat32Array()
var _rings: Array = []
var _shocks: Array = []
var _cracks: Array = []
var _crescents: Array = []
var _mu := {}
var _mu_on := false
var _mu_k := 0.0
var _mu_hero: Node3D
var _mu_burst_done := true
var _mu_stop_t := 0.0
var _mu_c1 := Color(1.0, 0.68, 0.22)
var _mu_c2 := Color(1.0, 0.92, 0.65)
var _mu_profile := {"inner": true, "outer": false, "rune": false, "orbit": true, "wind": true, "embers": false, "inner_xz": 0.82, "outer_xz": 1.0, "rune_xz": 0.85, "rune_k": 0.75}
var _burst_t := 1.0
var _flash_t := 1.0
var _screen_mat: ShaderMaterial
var _fade: ColorRect
var _warm := 0
const WARM_BATCH := 40               # effect types drawn once for each frame of the start warm up (269 types: 7 frames)
var _rng := RandomNumberGenerator.new()
var props: FxProps
var ribbons: FxRibbons
var origin := Vector3.ZERO          # where an effect happens when it has no fighter
var origin_yaw := 0.0
var quality := 1.0                  # 0..1, lower when many effects run. Handlers scale counts with the value from admit().
var _modules: Array[FxModule] = []
var _types := {}
var _presets := {}
var _timers: Array = []
var _load := 0.0
var _warm_q: Array = []
var _proj: FxProj
var _state: FxState

func _ready() -> void:
	_rng.seed = 77
	_find_sun()
	_build_pools()
	_build_cpu_pools()
	_build_screen()
	_build_musou()
	_build_modules()
	for i in 4:
		var l := OmniLight3D.new()
		l.shadow_enabled = false
		l.light_energy = 0.0
		l.visible = false
		add_child(l)
		_lights.append(l)
	_light_t.resize(4)
	_light_e.resize(4)
	_light_p.resize(4)

func _find_sun() -> void:
	var root := get_parent()
	if root == null:
		return
	for n in root.find_children("*", "DirectionalLight3D", true, false):
		var l: DirectionalLight3D = n
		if l.shadow_enabled:
			_sun_dir = l.global_transform.basis.z
			_sun_col = l.light_color
			return

# ---------------------------------------------------------------- materials

func _sm(shader: String, params := {}) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = load(SH + shader + ".gdshader")
	for k in params:
		m.set_shader_parameter(k, params[k])
	bind_glyphs(m)
	return m

static var _glyph_atlas: ImageTexture

## The 40 Han characters of assets/world/tex/glyph_*.png in one 8 x 5 atlas of 128 pixel cells (coverage in red, premultiplied).
## Effect shaders that show a character (fx_han.gdshaderinc) read it. There are no made up glyphs anywhere in the effects.
static func glyph_atlas() -> ImageTexture:
	if _glyph_atlas == null:
		var list: Array[String] = []
		for n in DirAccess.get_files_at("res://assets/world/tex"):
			if n.begins_with("glyph_") and n.ends_with(".png"):
				list.append(n)
		list.sort()
		var img := Image.create(1024, 640, false, Image.FORMAT_RGBA8)
		for i in mini(list.size(), 40):
			var t := load("res://assets/world/tex/" + list[i]) as Texture2D
			if t == null:
				continue
			var im := t.get_image()
			if im == null:
				continue
			if im.is_compressed():
				im.decompress()
			im.convert(Image.FORMAT_RGBA8)
			im.resize(128, 128, Image.INTERPOLATE_CUBIC)
			im.premultiply_alpha()
			img.blit_rect(im, Rect2i(0, 0, 128, 128), Vector2i((i % 8) * 128, floori(float(i) / 8.0) * 128))
		img.generate_mipmaps()
		_glyph_atlas = ImageTexture.create_from_image(img)
	return _glyph_atlas

## Gives the atlas to a material whose shader declares the uniform `glyphs`.
static func bind_glyphs(m: ShaderMaterial) -> void:
	if m.shader == null:
		return
	for u in m.shader.get_shader_uniform_list():
		if String((u as Dictionary).get("name", "")) == "glyphs":
			m.set_shader_parameter("glyphs", glyph_atlas())
			return

func _quad(mat: Material, size := Vector2.ONE) -> QuadMesh:
	var q := QuadMesh.new()
	q.size = size
	q.material = mat
	return q

func _smoke_mat(lit: Color, dark: Color, opacity: float, grow: float) -> ShaderMaterial:
	var tint := Color(lerpf(1.0, _sun_col.r, 0.5), lerpf(1.0, _sun_col.g, 0.5), lerpf(1.0, _sun_col.b, 0.5))
	return _sm("fx_smoke", {"noise": noise_fbm(), "lit_col": Color(lit.r * tint.r, lit.g * tint.g, lit.b * tint.b),
		"dark_col": dark, "sun_dir": _sun_dir, "opacity": opacity, "grow": grow})

# ---------------------------------------------------------------- GPU particle pools

func _pool(pool_name: String, n: int, amount: int, life: float, mesh: Mesh, defaults := {}, proc := "fx_burst") -> void:
	var first := _slots.size()
	for k in n:
		var g := GPUParticles3D.new()
		g.amount = amount
		g.lifetime = life
		g.one_shot = true
		g.explosiveness = 1.0
		g.emitting = false
		g.local_coords = false
		g.visible = false
		g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		g.visibility_aabb = AABB(Vector3(-12, -4, -12), Vector3(24, 16, 24))
		g.process_material = _sm(proc, defaults)
		g.draw_pass_1 = mesh
		add_child(g)
		_slots.append(g)
		_smats.append(g.process_material)
		_left.append(0.0)
	_pools[pool_name] = {"first": first, "n": n, "i": 0, "life": life}

func _build_pools() -> void:
	# Sparks: orange, and a cold white-blue one for blocks.
	var spark_m := _quad(_sm("fx_spark"))
	_pool("spark", 14, 40, 0.8, spark_m, {"gravity": Vector3(0, -16, 0), "drag": 1.6, "bounce": 0.35})
	var spark_c := _quad(_sm("fx_spark", {"hot": Color(3.0, 3.6, 4.5), "cold": Color(0.5, 1.2, 2.6), "width": 0.024}))
	_pool("spark_c", 6, 40, 0.8, spark_c, {"gravity": Vector3(0, -14, 0), "drag": 1.8, "bounce": 0.3})
	var flash := _quad(_sm("fx_flash"))
	_pool("flash", 8, 3, 0.2, flash, {"gravity": Vector3.ZERO, "drag": 4.0, "speed": Vector2(0, 0.2)})
	var flash_c := _quad(_sm("fx_flash", {"hot": Color(3.2, 3.8, 4.6), "edge": Color(0.7, 1.4, 2.8), "rays": 8.0}))
	_pool("flash_c", 4, 3, 0.2, flash_c, {"gravity": Vector3.ZERO, "drag": 4.0, "speed": Vector2(0, 0.2)})
	# Dust: hit puffs, soft step puffs, and the big wave.
	var dust_m := _quad(_smoke_mat(Color(0.72, 0.52, 0.36), Color(0.2, 0.16, 0.14), 0.5, 1.2))
	_pool("dust", 10, 10, 1.2, dust_m, {"gravity": Vector3(0, 0.6, 0), "drag": 2.2, "turb": 2.0})
	var puff := _quad(_smoke_mat(Color(0.66, 0.48, 0.34), Color(0.2, 0.16, 0.14), 0.5, 1.0))
	_pool("puff", 10, 8, 0.9, puff, {"gravity": Vector3(0, 0.5, 0), "drag": 2.6, "turb": 1.5})
	var wave := _quad(_smoke_mat(Color(0.64, 0.47, 0.33), Color(0.18, 0.145, 0.125), 0.42, 1.0))
	_pool("wave", 3, 36, 1.8, wave, {"gravity": Vector3(0, 0.45, 0), "drag": 1.5, "turb": 1.2})
	# Cloth scraps and dirt chunks are small lit meshes.
	var scrap := QuadMesh.new()
	scrap.size = Vector2(0.17, 0.11)
	scrap.material = _sm("fx_chunk", {"col_a": Color(0.45, 0.1, 0.07), "col_b": Color(0.16, 0.24, 0.42), "col_c": Color(0.7, 0.6, 0.45), "rough": 1.0})
	_pool("scrap", 8, 8, 1.3, scrap, {"gravity": Vector3(0, -3.2, 0), "drag": 1.6, "turb": 6.0, "tumble": 7.0, "bounce": 0.0, "psize": Vector2(0.6, 1.2)})
	var chunk := BoxMesh.new()
	chunk.size = Vector3(0.15, 0.09, 0.12)
	chunk.material = _sm("fx_chunk", {"col_a": Color(0.26, 0.19, 0.12), "col_b": Color(0.4, 0.3, 0.19), "col_c": Color(0.17, 0.13, 0.09)})
	_pool("chunk", 4, 28, 1.6, chunk, {"gravity": Vector3(0, -24, 0), "drag": 0.35, "bounce": 0.28, "tumble": 9.0})

func _build_cpu_pools() -> void:
	var tex := noise_fbm()
	for i in 4:
		var m := MeshInstance3D.new()
		var t := PlaneMesh.new()
		t.size = Vector2(2, 2)
		m.mesh = t
		var mat := _sm("ring", {"noise": tex})
		m.material_override = mat
		m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		m.visible = false
		add_child(m)
		_rings.append({"node": m, "mat": mat, "t": 1.0, "r": 1.0, "dur": 0.42})
	var sph := SphereMesh.new()
	sph.radius = 1.0
	sph.height = 2.0
	sph.radial_segments = 32
	sph.rings = 16
	for i in 3:
		var m := MeshInstance3D.new()
		m.mesh = sph
		var mat := _sm("fx_shock", {"noise": tex})
		m.material_override = mat
		m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		m.visible = false
		add_child(m)
		_shocks.append({"node": m, "mat": mat, "t": 1.0, "r": 1.0, "dur": 0.5})
	for i in 4:
		var m := MeshInstance3D.new()
		var q := PlaneMesh.new()
		q.size = Vector2(2, 2)
		m.mesh = q
		var mat := _sm("fx_crack", {"noise": tex})
		m.material_override = mat
		m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		m.visible = false
		add_child(m)
		_cracks.append({"node": m, "mat": mat, "age": 99.0, "life": 6.0})
	for i in 3:
		var m := MeshInstance3D.new()
		var q := PlaneMesh.new()
		q.size = Vector2(2, 2)
		m.mesh = q
		var mat := _sm("fx_crescent", {"noise": tex})
		m.material_override = mat
		m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		m.visible = false
		add_child(m)
		_crescents.append({"node": m, "mat": mat, "t": 1.0, "dir": Vector3.FORWARD, "start": Vector3.ZERO, "dist": 5.0, "r": 3.0, "dur": 0.4})

func _build_screen() -> void:
	var layer := CanvasLayer.new()
	layer.layer = 0
	add_child(layer)
	var r := ColorRect.new()
	r.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	r.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_screen_mat = _sm("fx_screen")
	r.material = _screen_mat
	r.visible = false
	layer.add_child(r)
	_mu["screen"] = r
	var layer2 := CanvasLayer.new()
	layer2.layer = 20
	add_child(layer2)
	_fade = ColorRect.new()
	_fade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_fade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_fade.color = Color(0.015, 0.012, 0.01, 1.0)
	layer2.add_child(_fade)

# ---------------------------------------------------------------- emitting

func _emit(pool: String, pos: Vector3, p: Dictionary) -> int:
	var P: Dictionary = _pools[pool]
	var id: int = P.first + P.i
	P.i = (P.i + 1) % P.n
	var g := _slots[id]
	var m := _smats[id]
	g.global_position = pos
	for k in p:
		m.set_shader_parameter(k, p[k])
	if not p.has("seed"):
		m.set_shader_parameter("seed", _rng.randf() * 100.0)
	g.speed_scale = _tscale
	g.visible = true
	g.restart()
	if _left[id] <= 0.0:
		_live.append(id)
	_left[id] = P.life + 0.1
	return id

## Lights: 4 real lights. A new light takes a free one; if all are in use it replaces the least important one, but only if it is more
## important itself. Importance = energy now x reach / distance to the camera x priority (0 background, 1 normal, 2 important).
func _light_score(en: float, rng: float, p: Vector3, prio: int) -> float:
	var cam := get_viewport().get_camera_3d() if is_inside_tree() else null
	var dist := 0.0 if cam == null else cam.global_position.distance_to(p)
	return en * (2.0 + rng * 0.25) * (1.0 + 0.6 * float(prio)) / (1.0 + dist * 0.06)

func _light(p: Vector3, lcol: Color, energy: float, rng: float, dur: float, prio: int = 1) -> void:
	var sc := _light_score(energy, rng, p, prio)
	var pick := -1
	var worst := INF
	for j in _lights.size():
		if _light_t[j] <= 0.0:
			pick = j
			worst = -1.0
			break
		var cur := _light_score(_light_e[j] * minf(_light_t[j] / 0.3, 1.0) * minf(_light_t[j] / 0.3, 1.0), _lights[j].omni_range, _lights[j].global_position, int(_light_p[j]))
		if cur < worst:
			worst = cur
			pick = j
	if pick < 0 or (worst >= 0.0 and sc <= worst):
		return        # all lights are busy with more important ones
	var l := _lights[pick]
	l.global_position = p
	l.light_color = lcol
	l.omni_range = rng
	l.visible = true
	_light_e[pick] = energy
	_light_t[pick] = dur
	_light_p[pick] = float(prio)
	l.light_energy = energy

# ---------------------------------------------------------------- old calls

func spark(p: Vector3) -> void:
	hit(p, Vector3.UP, false)

func dust(p: Vector3) -> void:
	_emit("dust", p + Vector3(0, 0.3, 0), {"dir": Vector3.UP, "cone": 1.2, "count": 7.0, "speed": Vector2(0.4, 2.2), "life": Vector2(0.7, 1.2),
		"psize": Vector2(1.3, 2.0), "disc_r": 0.5, "radial": 1.0, "stagger": 0.05})

func ring(p: Vector3, radius: float) -> void:
	_start_ring(p, radius, 0.42)

func _start_ring(p: Vector3, radius: float, dur: float, col := Color(1.7, 0.9, 0.4)) -> void:
	for r in _rings:
		if r.t >= 1.0:
			r.t = 0.0
			r.r = radius
			r.dur = dur
			r.node.global_position = Vector3(p.x, 0.1, p.z)
			r.node.visible = true
			r.mat.set_shader_parameter("col", col)
			return

# ---------------------------------------------------------------- hits

## A sword or spear hit. dir points from the hero toward the target.
func hit(p: Vector3, dir: Vector3, heavy := false) -> void:
	var d := dir.normalized() if dir.length() > 0.01 else Vector3.UP
	_hit_n += 1
	var full := _hit_n <= 2
	var mid := _hit_n <= 4
	var sd := (d + Vector3(0, 0.3, 0)).normalized()
	var n := 46.0 if heavy else 28.0
	if not full:
		n *= 0.55
	_emit("spark", p, {"dir": sd, "cone": 0.95 if heavy else 0.7, "cone_pow": 0.8, "speed": Vector2(4.0, 20.0 if heavy else 14.0),
		"count": n, "life": Vector2(0.2, 0.6 if heavy else 0.45), "psize": Vector2(0.6, 1.4), "stagger": 0.025,
		"tint": Vector3(1, 1, 1)})
	if mid:
		_emit("flash", p, {"dir": d, "cone": 0.3, "count": 2.0, "life": Vector2(0.08, 0.11), "psize": Vector2(0.75, 1.15) * (1.5 if heavy else 1.0)})
		_hit_light(p, heavy)
	if full:
		_emit("dust", p, {"dir": d + Vector3(0, 0.5, 0), "cone": 0.9, "count": 5.0, "speed": Vector2(0.5, 2.5), "life": Vector2(0.55, 0.95),
			"psize": Vector2(0.55, 0.9) * (1.4 if heavy else 1.0), "disc_r": 0.1, "radial": 0.3, "stagger": 0.0, "offset": Vector3.ZERO})
		_emit("scrap", p, {"dir": (d + Vector3(0, 0.55, 0)).normalized(), "cone": 0.9, "count": 6.0 if heavy else 4.0, "speed": Vector2(1.5, 5.0),
			"life": Vector2(0.8, 1.3), "psize": Vector2(0.7, 1.2)})

func _hit_light(p: Vector3, heavy: bool) -> void:
	_light(p + Vector3(0, 0.2, 0), Color(1.0, 0.72, 0.42), 3.6 if heavy else 2.4, 4.5, 0.12)

## A blocked hit: bright, cold sparks and a metal flash.
func block(p: Vector3, dir: Vector3) -> void:
	var d := dir.normalized() if dir.length() > 0.01 else Vector3.UP
	_emit("spark_c", p, {"dir": (d + Vector3(0, 0.15, 0)).normalized(), "cone": 1.1, "cone_pow": 0.9, "speed": Vector2(3.0, 13.0),
		"count": 28.0, "life": Vector2(0.14, 0.45), "psize": Vector2(0.6, 1.2), "stagger": 0.015, "tint": Vector3(1, 1, 1)})
	_emit("flash_c", p, {"dir": d, "cone": 0.2, "count": 2.0, "life": Vector2(0.1, 0.13), "psize": Vector2(1.1, 1.5)})
	_light(p, Color(0.7, 0.85, 1.0), 5.0, 5.0, 0.12)

## The hero is hurt. Dust, a few sparks, and cloth. No gore.
func hurt(p: Vector3, dir: Vector3) -> void:
	var d := dir.normalized() if dir.length() > 0.01 else Vector3.UP
	_emit("spark", p, {"dir": (d + Vector3(0, 0.3, 0)).normalized(), "cone": 0.8, "speed": Vector2(3.0, 9.0), "count": 10.0,
		"life": Vector2(0.14, 0.32), "psize": Vector2(0.5, 1.0), "stagger": 0.0, "tint": Vector3(1, 1, 1)})
	_emit("dust", p, {"dir": d + Vector3(0, 0.4, 0), "cone": 1.0, "count": 6.0, "speed": Vector2(0.6, 2.4), "life": Vector2(0.6, 1.0),
		"psize": Vector2(0.7, 1.1), "disc_r": 0.2, "radial": 0.4})
	_emit("scrap", p, {"dir": (d + Vector3(0, 0.5, 0)).normalized(), "cone": 1.0, "count": 7.0, "speed": Vector2(1.5, 4.5), "life": Vector2(0.8, 1.3), "psize": Vector2(0.7, 1.2)})

func launch(p: Vector3) -> void:
	_emit("spark", p, {"dir": Vector3.UP, "cone": 0.35, "cone_pow": 0.7, "speed": Vector2(7.0, 16.0), "count": 14.0, "life": Vector2(0.18, 0.4),
		"psize": Vector2(0.8, 1.4), "stagger": 0.04, "tint": Vector3(0.75, 0.9, 1.2)})
	_emit("puff", Vector3(p.x, 0.15, p.z), {"dir": Vector3.UP, "cone": 0.5, "count": 7.0, "speed": Vector2(0.5, 2.0), "life": Vector2(0.6, 1.0),
		"psize": Vector2(0.9, 1.5), "disc_r": 0.3, "radial": 2.0})
	_start_shock(Vector3(p.x, 0.1, p.z), 1.8, 0.28, 0.03)
	_start_ring(p, 2.0, 0.3)

# ---------------------------------------------------------------- slam, sweep, landing

func slam(p: Vector3, radius: float) -> void:
	var g := Vector3(p.x, 0.0, p.z)
	var k := clampf(radius / 5.0, 0.5, 2.0)
	_start_crack(g, radius)
	_start_shock(g + Vector3(0, 0.1, 0), radius * 1.25, 0.5, 0.06)
	_start_ring(g, radius * 1.05, 0.5)
	_emit("chunk", g + Vector3(0, 0.1, 0), {"dir": Vector3.UP, "cone": 0.95, "cone_pow": 0.85, "speed": Vector2(3.0, 8.0 + 2.0 * k), "count": 26.0,
		"life": Vector2(0.9, 1.5), "psize": Vector2(0.5, 1.5), "disc_r": radius * 0.3, "radial": 2.5 * k, "stagger": 0.03})
	_emit("wave", g + Vector3(0, 0.12, 0), {"dir": Vector3.UP, "cone": 0.2, "count": 30.0, "speed": Vector2(0.2, 1.0), "life": Vector2(1.0, 1.7),
		"psize": Vector2(1.5, 2.6) * k, "ring_r": radius * 0.2, "radial": radius * 2.4, "stagger": 0.06, "drag": 2.1})
	_emit("spark", g + Vector3(0, 0.2, 0), {"dir": Vector3.UP, "cone": 1.0, "cone_pow": 0.9, "speed": Vector2(5.0, 15.0), "count": 36.0,
		"life": Vector2(0.3, 0.7), "psize": Vector2(0.7, 1.4), "stagger": 0.05, "disc_r": radius * 0.25, "tint": Vector3(1, 1, 1)})
	_emit("flash", g + Vector3(0, 0.5, 0), {"dir": Vector3.UP, "cone": 0.2, "count": 2.0, "life": Vector2(0.14, 0.2), "psize": Vector2(2.2, 3.0) * k})
	_light(g + Vector3(0, 1.0, 0), Color(1.0, 0.62, 0.3), 14.0 * k, 9.0 * k, 0.32)

## Heavy sweep: a crescent energy wave that flies out along dir.
func sweep(p: Vector3, dir: Vector3, reach: float) -> void:
	var d := Vector3(dir.x, 0.0, dir.z)
	if d.length() < 0.01:
		return
	d = d.normalized()
	for c in _crescents:
		if c.t >= 1.0:
			c.t = 0.0
			c.dir = d
			c.start = Vector3(p.x, 0.95, p.z) + d * 0.5
			c.dist = reach * 1.5
			c.r = reach * 0.62
			c.dur = 0.4
			c.node.visible = true
			c.node.rotation = Vector3(0.0, atan2(-d.z, d.x), 0.55)
			c.mat.set_shader_parameter("t", 0.0)
			return

func land(p: Vector3, power := 1.0) -> void:
	var k := clampf(power, 0.4, 2.0)
	_emit("puff", Vector3(p.x, 0.12, p.z), {"dir": Vector3.UP, "cone": 0.25, "count": 9.0, "speed": Vector2(0.1, 0.8), "life": Vector2(0.5, 0.9),
		"psize": Vector2(0.9, 1.5) * k, "ring_r": 0.25, "radial": 3.2 * k, "disc_r": 0.0, "stagger": 0.0})
	if power > 0.8:
		_start_ring(p, 1.7 * k, 0.3)

func dodge_dust(p: Vector3, dir: Vector3) -> void:
	var back := -Vector3(dir.x, 0, dir.z).normalized()
	_emit("puff", Vector3(p.x, 0.12, p.z), {"dir": back + Vector3(0, 0.25, 0), "cone": 0.7, "count": 7.0, "speed": Vector2(0.8, 3.6), "life": Vector2(0.5, 0.9),
		"psize": Vector2(0.8, 1.3), "disc_r": 0.3, "radial": 0.0, "ring_r": 0.0, "stagger": 0.0})

func step(p: Vector3, speed := 1.0) -> void:
	var k := clampf(speed, 0.3, 1.3)
	_emit("puff", Vector3(p.x, 0.1, p.z), {"dir": Vector3.UP, "cone": 0.9, "count": 3.0, "speed": Vector2(0.2, 1.1) * k, "life": Vector2(0.4, 0.7),
		"psize": Vector2(0.45, 0.8), "disc_r": 0.15, "radial": 0.5, "ring_r": 0.0, "stagger": 0.0})

# ---------------------------------------------------------------- CPU timed pieces

func _start_shock(p: Vector3, radius: float, dur: float, strength: float, tint := Color(1.4, 0.9, 0.55)) -> void:
	for s in _shocks:
		if s.t >= 1.0:
			s.t = 0.0
			s.r = radius
			s.dur = dur
			s.node.global_position = p
			s.node.visible = true
			s.mat.set_shader_parameter("strength", strength)
			s.mat.set_shader_parameter("tint", tint)
			return

func _start_crack(p: Vector3, radius: float) -> void:
	var best: Dictionary = _cracks[0]
	for c in _cracks:
		if c.age > best.age:
			best = c
	best.age = 0.0
	best.life = 6.5
	var s := radius * 1.35
	best.node.scale = Vector3(s, 1.0, s)
	best.node.global_position = Vector3(p.x, 0.03, p.z)
	best.node.rotation.y = _rng.randf() * TAU
	best.node.visible = true
	best.mat.set_shader_parameter("seed", _rng.randf() * 20.0)
	best.mat.set_shader_parameter("age", 0.0)
	best.mat.set_shader_parameter("life", best.life)

func tick(dt: float) -> void:
	_hit_n = 0
	var real := maxf(get_process_delta_time(), 0.0001)
	var ts := clampf(dt / real, 0.05, 1.0)
	if absf(ts - _tscale) > 0.02:
		_tscale = ts
		for id in _live:
			_slots[id].speed_scale = ts
	# Live particle slots: hide a slot when its burst is finished.
	var i := 0
	while i < _live.size():
		var id := _live[i]
		_left[id] -= real * _tscale
		if _left[id] <= 0.0:
			_slots[id].visible = false
			_live.remove_at(i)
		else:
			i += 1
	for r in _rings:
		if r.t < 1.0:
			r.t += dt / r.dur
			var k := 1.0 - pow(1.0 - minf(r.t, 1.0), 3.0)
			r.node.scale = Vector3(r.r * k + 0.1, 1.0, r.r * k + 0.1)
			r.mat.set_shader_parameter("t", minf(r.t, 1.0))
			r.node.visible = r.t < 1.0
	for s in _shocks:
		if s.t < 1.0:
			s.t += dt / s.dur
			var k := 1.0 - pow(1.0 - minf(s.t, 1.0), 2.5)
			s.node.scale = Vector3.ONE * maxf(s.r * k, 0.05)
			s.mat.set_shader_parameter("t", minf(s.t, 1.0))
			s.node.visible = s.t < 1.0
	for c in _cracks:
		if c.age < c.life:
			c.age += dt
			c.mat.set_shader_parameter("age", c.age)
			c.node.visible = c.age < c.life
	for c in _crescents:
		if c.t < 1.0:
			c.t += dt / c.dur
			var k := 1.0 - pow(1.0 - minf(c.t, 1.0), 2.2)
			var sc: float = c.r * (0.55 + 0.65 * k)
			c.node.scale = Vector3(sc, 1.0, sc)
			c.node.global_position = c.start + c.dir * c.dist * k
			c.mat.set_shader_parameter("t", minf(c.t, 1.0))
			c.node.visible = c.t < 1.0
	for j in _lights.size():
		if _light_t[j] > 0.0:
			_light_t[j] -= dt
			var f := clampf(_light_t[j] / 0.3, 0.0, 1.0)
			_lights[j].light_energy = _light_e[j] * f * f
			if _light_t[j] <= 0.0:
				_lights[j].visible = false
				_lights[j].light_energy = 0.0
	_tick_musou(dt, real)
	_tick_new(dt, real)
	_tick_fade(real)

func _process(_dt: float) -> void:
	# Real time warm up: every pipeline is drawn once under the black start fade.
	# The data driven types are drawn four per frame, so there is no single long stall.
	if _warm < 6:
		if _warm >= 3 and not _warm_q.is_empty():
			for k in WARM_BATCH:
				if not _warm_q.is_empty():
					_warm_one(String(_warm_q.pop_back()))
			return
		_warm += 1
		if _warm == 2:
			_do_warmup()
			_warm_begin()
		elif _warm == 5:
			_clear_all()

func _tick_fade(_real: float) -> void:
	if _fade == null:
		return
	# Black only while the warm up draws the effects. The loading screen covers this (Battle waits for warm_ready()); there is no fade out.
	_fade.visible = _warm < 6

## True when the start warm up is finished (about 12 frames after the Fx node entered the tree). Battle should keep the loading
## screen up until then: nothing is drawn but black before that, and the black ends at once.
func warm_ready() -> bool:
	return _warm >= 6

func _do_warmup() -> void:
	var cam := get_viewport().get_camera_3d()
	if cam == null:
		return
	var p := cam.global_position - cam.global_transform.basis.z * 4.0
	hit(p, Vector3.UP, true)
	block(p, Vector3.UP)
	slam(p, 2.0)
	launch(p)
	hurt(p, Vector3.UP)
	sweep(p, -cam.global_transform.basis.z, 2.0)
	land(p, 1.0)
	step(p, 1.0)
	musou_start(self)

func _clear_all() -> void:
	for id in _live:
		_slots[id].visible = false
		_slots[id].emitting = false
		_left[id] = 0.0
	_live.clear()
	for r in _rings:
		r.t = 1.0
		r.node.visible = false
	for s in _shocks:
		s.t = 1.0
		s.node.visible = false
	for c in _cracks:
		c.age = c.life
		c.node.visible = false
	for c in _crescents:
		c.t = 1.0
		c.node.visible = false
	for j in _lights.size():
		_light_t[j] = 0.0
		_lights[j].visible = false
	_clear_new()
	_mu_on = false
	_mu_k = 0.0
	_mu_burst_done = true
	_burst_t = 1.0
	_flash_t = 1.0
	for k in ["orbit", "wind", "embers"]:
		_mu[k].emitting = false
	_mu.root.visible = false
	_mu.screen.visible = false

# ---------------------------------------------------------------- musou

func _tube(radius_bottom: float, radius_top: float, height: float, seg: int, rows: int) -> ArrayMesh:
	var v := PackedVector3Array()
	var uv := PackedVector2Array()
	var nrm := PackedVector3Array()
	var idx := PackedInt32Array()
	for j in rows + 1:
		var f := float(j) / rows
		var r := lerpf(radius_bottom, radius_top, f)
		for i in seg + 1:
			var a := float(i) / seg * TAU
			v.append(Vector3(cos(a) * r, f * height, sin(a) * r))
			nrm.append(Vector3(cos(a), 0.0, sin(a)))
			uv.append(Vector2(float(i) / seg, f))
	for j in rows:
		for i in seg:
			var a := j * (seg + 1) + i
			var b := a + seg + 1
			idx.append_array(PackedInt32Array([a, a + 1, b, a + 1, b + 1, b]))
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = v
	arr[Mesh.ARRAY_NORMAL] = nrm
	arr[Mesh.ARRAY_TEX_UV] = uv
	arr[Mesh.ARRAY_INDEX] = idx
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	return m

func _cont(amount: int, life: float, mesh: Mesh, proc: String, defaults: Dictionary, local := false) -> GPUParticles3D:
	var g := GPUParticles3D.new()
	g.amount = amount
	g.lifetime = life
	g.one_shot = false
	g.explosiveness = 0.0
	g.emitting = false
	g.local_coords = local
	g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	g.visibility_aabb = AABB(Vector3(-8, -3, -8), Vector3(16, 12, 16))
	g.process_material = _sm(proc, defaults)
	g.draw_pass_1 = mesh
	return g

func _build_musou() -> void:
	var tex := noise_fbm()
	var root := Node3D.new()
	add_child(root)
	root.visible = false
	_mu["root"] = root
	var inner := MeshInstance3D.new()
	inner.mesh = _tube(0.8, 0.45, 2.5, 36, 14)
	inner.material_override = _sm("fx_aura", {"noise": tex, "phase": 0.0})
	inner.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	root.add_child(inner)
	var outer := MeshInstance3D.new()
	outer.mesh = _tube(1.2, 0.6, 3.0, 36, 14)
	outer.material_override = _sm("fx_aura", {"noise": tex, "phase": 0.37, "speed": 0.8, "scale_u": 2.0, "inner_col": Color(2.4, 1.2, 0.3), "outer_col": Color(2.0, 0.28, 0.04)})
	outer.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	root.add_child(outer)
	_mu["inner"] = inner
	_mu["outer"] = outer
	var rune := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(7.0, 7.0)
	rune.mesh = pm
	rune.material_override = _sm("fx_rune", {"noise": tex})
	rune.position.y = 0.05
	rune.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	root.add_child(rune)
	_mu["rune"] = rune
	var orbit_mat := _sm("fx_spark", {"width": 0.03, "stretch": 0.075, "min_len": 0.22, "hot": Color(4.0, 3.2, 1.8), "cold": Color(2.5, 0.9, 0.2), "flicker": 0.15})
	var streak := _quad(orbit_mat)
	var orbit := _cont(30, 1.1, streak, "fx_swirl", {"radius": Vector2(0.75, 1.5), "radius_end": 1.25, "height": Vector2(0.0, 0.5), "omega": Vector2(6.0, 9.0),
		"rise": Vector2(1.2, 3.0), "life": Vector2(0.8, 1.1), "psize": Vector2(0.7, 1.2)}, true)
	root.add_child(orbit)
	_mu["orbit"] = orbit
	_mu["orbit_mat"] = orbit_mat
	var wind_mat := _sm("fx_spark", {"width": 0.01, "stretch": 0.08, "min_len": 0.35, "hot": Color(1.6, 1.5, 1.2), "cold": Color(1.0, 0.7, 0.35), "flicker": 0.0, "boost": 0.7})
	var wind_m := _quad(wind_mat)
	var wind := _cont(22, 0.7, wind_m, "fx_swirl", {"radius": Vector2(1.6, 3.6), "radius_end": 0.7, "height": Vector2(0.0, 1.6), "omega": Vector2(2.0, 4.0),
		"rise": Vector2(8.0, 14.0), "life": Vector2(0.45, 0.7), "psize": Vector2(1.0, 2.0)}, true)
	root.add_child(wind)
	_mu["wind"] = wind
	_mu["wind_mat"] = wind_mat
	var ember_mat := _sm("fx_spark", {"width": 0.03, "stretch": 0.02, "min_len": 0.05, "hot": Color(4.0, 2.2, 0.8), "cold": Color(2.0, 0.5, 0.08), "flicker": 0.8})
	var ember_m := _quad(ember_mat)
	var embers := _cont(70, 1.8, ember_m, "fx_burst", {"dir": Vector3.UP, "cone": 0.6, "speed": Vector2(0.8, 3.2), "gravity": Vector3(0, 0.6, 0), "drag": 0.35,
		"life": Vector2(1.0, 1.7), "psize": Vector2(0.6, 1.3), "count": 70.0, "disc_r": 1.3, "turb": 5.0, "offset": Vector3(0, 0.1, 0)})
	add_child(embers)
	_mu["embers"] = embers
	_mu["ember_mat"] = ember_mat
	var l := OmniLight3D.new()
	l.light_color = Color(1.0, 0.62, 0.25)
	l.omni_range = 9.0
	l.light_energy = 0.0
	l.shadow_enabled = false
	l.position.y = 1.2
	root.add_child(l)
	_mu["light"] = l

func _musou_colors(hero: Node3D) -> Array[Color]:
	var pal := palette(hero)
	var elem := "none"
	if hero != null:
		var d = hero.get("data")
		if d is Dictionary:
			elem = String((d as Dictionary).get("element", "none"))
	var c1: Color = Color(String(pal["fx"])) if pal.has("fx") else ELEMENTS.get(elem, Color(1.0, 0.68, 0.22))
	var c2: Color = Color(String(pal["fx2"])) if pal.has("fx2") else c1.lerp(Color.WHITE, 0.45)
	if c1.get_luminance() < 0.22:
		c1 = c1.lightened(0.35)
	if c2.get_luminance() < 0.22:
		c2 = c1.lerp(Color(1.0, 0.85, 0.9), 0.42)
	return [c1, c2]

func _scale_col(c: Color, k: float) -> Color:
	return Color(c.r * k, c.g * k, c.b * k, 1.0)

func _musou_profile_for(hero: Node3D) -> Dictionary:
	var flavor := "blade"
	if hero != null:
		var d = hero.get("data")
		if d is Dictionary:
			flavor = String((d as Dictionary).get("musou_flavor", ""))
			if flavor == "":
				flavor = String((d as Dictionary).get("element", "blade"))
	match flavor:
		"fire":
			return {"inner": true, "outer": true, "rune": true, "orbit": false, "wind": false, "embers": true,
				"inner_xz": 1.0, "outer_xz": 1.0, "rune_xz": 0.62, "inner_k": 1.15, "outer_k": 0.9, "rune_k": 0.65, "ember_k": 1.7, "ember_ck": 1.2}
		"water", "ice":
			return {"inner": false, "outer": false, "rune": true, "orbit": true, "wind": true, "embers": false,
				"inner_xz": 0.85, "outer_xz": 1.0, "rune_xz": 1.0, "inner_k": 0.9, "outer_k": 0.7, "rune_k": 0.68, "orbit_k": 1.5, "orbit_ck": 1.1}
		"lightning":
			return {"inner": false, "outer": false, "rune": true, "orbit": true, "wind": false, "embers": true,
				"inner_xz": 0.85, "outer_xz": 1.0, "rune_xz": 0.78, "inner_k": 1.0, "outer_k": 0.7, "rune_k": 0.95, "orbit_k": 1.8, "orbit_ck": 1.3, "ember_k": 1.5, "ember_ck": 1.1}
		"wind":
			return {"inner": false, "outer": true, "rune": true, "orbit": true, "wind": true, "embers": false,
				"inner_xz": 0.9, "outer_xz": 1.35, "rune_xz": 0.88, "inner_k": 0.9, "outer_k": 0.85, "rune_k": 0.50, "orbit_k": 1.4, "orbit_ck": 1.0}
		"dark":
			return {"inner": false, "outer": true, "rune": true, "orbit": false, "wind": true, "embers": true,
				"inner_xz": 0.9, "outer_xz": 1.05, "rune_xz": 0.92, "inner_k": 0.85, "outer_k": 0.95, "rune_k": 0.80, "ember_k": 1.5, "ember_ck": 1.1}
		"earth":
			return {"inner": false, "outer": false, "rune": false, "orbit": false, "wind": false, "embers": true,
				"inner_xz": 0.9, "outer_xz": 1.0, "rune_xz": 0.72, "inner_k": 0.85, "outer_k": 0.7, "rune_k": 0.6, "ember_k": 1.35, "ember_ck": 1.0}
		"poison":
			return {"inner": false, "outer": false, "rune": true, "orbit": false, "wind": false, "embers": true,
				"inner_xz": 0.9, "outer_xz": 1.0, "rune_xz": 0.72, "inner_k": 0.85, "outer_k": 0.7, "rune_k": 0.75, "ember_k": 1.35, "ember_ck": 1.0}
		_:
			# "blade" / "light" and fallback: sleek narrow rim aura with orbiting sparks and wind streaks, no ground pancake.
			return {"inner": true, "outer": false, "rune": false, "orbit": true, "wind": true, "embers": false,
				"inner_xz": 0.82, "outer_xz": 1.0, "rune_xz": 0.85, "inner_k": 1.15, "outer_k": 0.8, "rune_k": 0.6, "orbit_k": 1.6, "orbit_ck": 1.2}

func musou_start(hero: Node3D) -> void:
	if not _mu.has("root"):
		_build_musou()
	var cols := _musou_colors(hero)
	_mu_c1 = cols[0]
	_mu_c2 = cols[1]
	_mu_profile = _musou_profile_for(hero)
	_mu_hero = hero
	_mu_on = true
	_mu_k = 0.0
	_mu_stop_t = 0.0
	_mu_burst_done = false
	var inner_node := _mu.inner as MeshInstance3D
	var outer_node := _mu.outer as MeshInstance3D
	var rune_node := _mu.rune as MeshInstance3D
	inner_node.visible = bool(_mu_profile.get("inner", true))
	outer_node.visible = bool(_mu_profile.get("outer", false))
	rune_node.visible = bool(_mu_profile.get("rune", false))
	var inner_k := float(_mu_profile.get("inner_k", 1.1))
	var outer_k := float(_mu_profile.get("outer_k", 0.85))
	var rune_k := float(_mu_profile.get("rune_k", 0.7))
	var orbit_k := float(_mu_profile.get("orbit_k", 1.6))
	var orbit_ck := float(_mu_profile.get("orbit_ck", 1.2))
	var ember_k := float(_mu_profile.get("ember_k", 1.4))
	var ember_ck := float(_mu_profile.get("ember_ck", 1.0))
	var inner_mat := inner_node.material_override as ShaderMaterial
	inner_mat.set_shader_parameter("inner_col", _scale_col(_mu_c2, inner_k))
	inner_mat.set_shader_parameter("outer_col", _scale_col(_mu_c1, inner_k * 0.83))
	var outer_mat := outer_node.material_override as ShaderMaterial
	outer_mat.set_shader_parameter("inner_col", _scale_col(_mu_c1, outer_k))
	outer_mat.set_shader_parameter("outer_col", _scale_col(_mu_c1.darkened(0.35), outer_k * 0.8))
	(rune_node.material_override as ShaderMaterial).set_shader_parameter("col", _scale_col(_mu_c1, rune_k))
	(_mu.orbit_mat as ShaderMaterial).set_shader_parameter("hot", _scale_col(_mu_c2, orbit_k))
	(_mu.orbit_mat as ShaderMaterial).set_shader_parameter("cold", _scale_col(_mu_c1, orbit_ck))
	(_mu.wind_mat as ShaderMaterial).set_shader_parameter("hot", _scale_col(_mu_c2, 1.1))
	(_mu.wind_mat as ShaderMaterial).set_shader_parameter("cold", _scale_col(_mu_c1, 0.85))
	(_mu.ember_mat as ShaderMaterial).set_shader_parameter("hot", _scale_col(_mu_c2, ember_k))
	(_mu.ember_mat as ShaderMaterial).set_shader_parameter("cold", _scale_col(_mu_c1, ember_ck))
	(_mu.light as OmniLight3D).light_color = _mu_c1.lerp(Color.WHITE, 0.15)
	_screen_mat.set_shader_parameter("tint", _mu_c1)
	var root: Node3D = _mu.root
	root.visible = true
	root.global_position = hero.global_position
	var rxz := float(_mu_profile.get("rune_xz", 0.85))
	rune_node.scale = Vector3(rxz, 1.0, rxz)
	for k in ["orbit", "wind", "embers"]:
		_mu[k].emitting = bool(_mu_profile.get(k, false))
	(_mu.embers as Node3D).global_position = hero.global_position
	_mu.screen.visible = true
	var p := hero.global_position
	_start_ring(p, 5.2, 0.55, _scale_col(_mu_c1, 1.15))
	_start_shock(p + Vector3(0, 0.2, 0), 3.4, 0.45, 0.03, _scale_col(_mu_c2, 0.85))
	_emit("flash", p + Vector3(0, 1.1, 0), {"dir": Vector3.UP, "cone": 0.2, "count": 2.0, "life": Vector2(0.1, 0.15), "psize": Vector2(1.0, 1.3)})
	_flash_t = 0.0
	_light(p + Vector3(0, 1.2, 0), _mu_c1.lerp(Color.WHITE, 0.15), 5.0, 7.0, 0.28)

func musou_stop() -> void:
	if not _mu_on:
		return
	if not _mu_burst_done and is_instance_valid(_mu_hero):
		musou_burst(_mu_hero.global_position)
	_mu_on = false
	_mu_stop_t = 0.0
	for k in ["orbit", "wind", "embers"]:
		_mu[k].emitting = false

## The strong final burst of the musou attack.
func musou_burst(p: Vector3) -> void:
	_mu_burst_done = true
	var g := Vector3(p.x, 0.0, p.z)
	slam(g, 8.0)
	_start_shock(g + Vector3(0, 0.3, 0), 13.0, 0.75, 0.07, _scale_col(_mu_c2, 0.85))
	_start_shock(g + Vector3(0, 0.3, 0), 7.5, 0.5, 0.05, _scale_col(_mu_c1, 0.75))
	_start_ring(g, 11.0, 0.7, _scale_col(_mu_c1, 1.15))
	_emit("flash", g + Vector3(0, 1.2, 0), {"dir": Vector3.UP, "cone": 0.2, "count": 2.0, "life": Vector2(0.14, 0.22), "psize": Vector2(1.8, 2.3)})
	_emit("spark", g + Vector3(0, 0.4, 0), {"dir": Vector3.UP, "cone": 1.4, "cone_pow": 0.9, "speed": Vector2(8.0, 22.0), "count": 36.0, "life": Vector2(0.4, 0.9),
		"psize": Vector2(0.85, 1.45), "stagger": 0.08, "disc_r": 1.5, "tint": Vector3(_mu_c2.r, _mu_c2.g, _mu_c2.b)})
	_light(g + Vector3(0, 1.5, 0), _mu_c1.lerp(Color.WHITE, 0.2), 9.5, 14.0, 0.45, 2)
	_burst_t = 0.0
	_flash_t = 0.0
	if _mu.has("screen"):
		_mu.screen.visible = true

func _tick_musou(_dt: float, real: float) -> void:
	if not _mu.has("root"):
		return
	var scr: ColorRect = _mu.screen
	if _mu_on:
		_mu_k = minf(_mu_k + real / 0.9, 1.0)
	elif _mu_k > 0.0:
		_mu_stop_t += real
		_mu_k = maxf(0.0, _mu_k - real / 0.5)
	var root: Node3D = _mu.root
	if _mu_on and is_instance_valid(_mu_hero):
		root.global_position = _mu_hero.global_position
		(_mu.embers as Node3D).global_position = _mu_hero.global_position
	var k := _mu_k
	var ease_k := k * k * (3.0 - 2.0 * k)
	var pulse := 0.85 + 0.15 * sin(Time.get_ticks_msec() * 0.012)
	root.visible = k > 0.001
	if root.visible:
		var gh := lerpf(0.25, 1.0, ease_k)
		var inner: MeshInstance3D = _mu.inner
		var outer: MeshInstance3D = _mu.outer
		var rune: MeshInstance3D = _mu.rune
		var ixz := float(_mu_profile.get("inner_xz", 0.85))
		var oxz := float(_mu_profile.get("outer_xz", 1.0))
		var rxz := float(_mu_profile.get("rune_xz", 0.85))
		inner.visible = bool(_mu_profile.get("inner", true))
		outer.visible = bool(_mu_profile.get("outer", false))
		rune.visible = bool(_mu_profile.get("rune", false))
		inner.scale = Vector3(ixz, gh, ixz)
		outer.scale = Vector3(oxz, gh, oxz)
		rune.scale = Vector3(rxz, 1.0, rxz)
		if inner.visible:
			(inner.material_override as ShaderMaterial).set_shader_parameter("intensity", ease_k * pulse * 0.72)
		if outer.visible:
			(outer.material_override as ShaderMaterial).set_shader_parameter("intensity", ease_k * 0.45 * pulse)
		if rune.visible:
			(rune.material_override as ShaderMaterial).set_shader_parameter("intensity", ease_k * pulse * 0.75)
			rune.rotation.y += real * 0.4
		(_mu.light as OmniLight3D).light_energy = ease_k * 1.4 * pulse
	_burst_t = minf(_burst_t + real / 0.9, 1.0)
	_flash_t = minf(_flash_t + real / 0.45, 1.0)
	var fl := pow(1.0 - _flash_t, 2.0)
	var bu := pow(1.0 - _burst_t, 1.5)
	_screen_mat.set_shader_parameter("musou", ease_k)
	_screen_mat.set_shader_parameter("burst", bu)
	_screen_mat.set_shader_parameter("flash", fl)
	scr.visible = ease_k > 0.001 or bu > 0.001 or fl > 0.001


# ================================================================ data driven effects (docs/FX_CATALOG.md)

const ELEMENTS := {
	"fire": Color(1.0, 0.45, 0.12), "ice": Color(0.55, 0.85, 1.0), "lightning": Color(0.7, 0.8, 1.0),
	"wind": Color(0.8, 1.0, 0.9), "water": Color(0.3, 0.6, 1.0), "poison": Color(0.5, 0.9, 0.2),
	"light": Color(1.0, 0.95, 0.7), "dark": Color(0.55, 0.2, 0.9), "none": Color(1.0, 1.0, 1.0),
	"gold": Color(1.0, 0.8, 0.3), "jade": Color(0.4, 0.9, 0.6), "ink": Color(0.08, 0.08, 0.1),
	"earth": Color(0.6, 0.45, 0.25), "white": Color(1.0, 1.0, 1.0), "red": Color(1.0, 0.25, 0.15),
	"blue": Color(0.3, 0.5, 1.0), "green": Color(0.4, 0.9, 0.4), "purple": Color(0.7, 0.35, 1.0), "pink": Color(1.0, 0.6, 0.75)}

func _build_modules() -> void:
	props = FxProps.new()
	props.setup(self)
	ribbons = FxRibbons.new()
	ribbons.setup(self)
	_proj = FxProj.new()
	_state = FxState.new()
	_modules.append(FxBlade.new())
	_modules.append(FxGround.new())
	_modules.append(FxStorm.new())
	_modules.append(FxSpirit.new())
	_modules.append(_state)
	_modules.append(_proj)
	_modules.append(FxFinish.new())
	for m in _modules:
		m.setup(self)
		m.register(_types, _presets)
	_types["hit"] = _t_hit
	_types["block"] = _t_block
	_types["slam"] = _t_slam
	_types["launch"] = _t_launch
	_types["sweep"] = _t_sweep
	_types["land"] = _t_land
	_types["dodge"] = _t_dodge
	_types["step"] = _t_step
	_types["hurt"] = _t_hurt
	_types["ring"] = _t_ring
	_types["musou_burst"] = _t_musou_burst

# The first effects of the game, as data driven types.
func _t_hit(e: Dictionary, f: Node3D) -> void:
	hit(place(e, f, "target"), dir_of(e, f), bool(e.get("heavy", false)))

func _t_block(e: Dictionary, f: Node3D) -> void:
	block(place(e, f, "target"), dir_of(e, f, "back"))

func _t_slam(e: Dictionary, f: Node3D) -> void:
	var p := place(e, f, "feet") + fwd(f) * float(e.get("reach", 1.2))
	slam(p, float(e.get("radius", 4.5)) * float(e.get("size", 1.0)))

func _t_launch(e: Dictionary, f: Node3D) -> void:
	launch(place(e, f, "target"))

func _t_sweep(e: Dictionary, f: Node3D) -> void:
	sweep(place(e, f, "root"), dir_of(e, f), float(e.get("reach", 4.5)) * float(e.get("size", 1.0)))

func _t_land(e: Dictionary, f: Node3D) -> void:
	land(place(e, f, "feet"), float(e.get("size", 1.0)))

func _t_dodge(e: Dictionary, f: Node3D) -> void:
	dodge_dust(place(e, f, "feet"), dir_of(e, f))

func _t_step(e: Dictionary, f: Node3D) -> void:
	step(place(e, f, "feet"), float(e.get("size", 1.0)))

func _t_hurt(e: Dictionary, f: Node3D) -> void:
	hurt(place(e, f, "chest"), dir_of(e, f, "back"))

func _t_ring(e: Dictionary, f: Node3D) -> void:
	ring(place(e, f, "feet"), float(e.get("radius", 4.0)) * float(e.get("size", 1.0)))

func _t_musou_burst(e: Dictionary, f: Node3D) -> void:
	musou_burst(place(e, f, "feet"))

## Plays one entry of a move's "fx" list. f is the fighter (Fighter or any Node3D), or null for a world effect.
func play(e: Dictionary, f: Node3D = null) -> void:
	var tname := String(e.get("type", ""))
	var ent := e
	if _presets.has(tname):
		var pre: Dictionary = _presets[tname]
		ent = pre.duplicate()
		ent.merge(e, true)
		ent["type"] = pre["type"]
		tname = String(pre["type"])
	if not _types.has(tname):
		push_warning("Fx.play: unknown type '%s'" % tname)
		return
	var delay := float(ent.get("delay", 0.0))
	if delay > 0.0:
		var snap := ent.duplicate()
		var who: Node3D = f
		if bool(ent.get("lock", false)) and f != null and is_instance_valid(f) and is_inside_tree():
			who = _freeze(f)
			if who == null:
				who = f
		after(delay, func() -> void: _run(snap, who))
		return
	_run(ent, f)

## Stand-in for a fighter at one moment: same place, same facing, same anchor points. An entry with "lock": true and a
## delay is played on it, so that the effect lands where the fighter stood when the entry was played.
class Ghost extends Node3D:
	var yaw := 0.0
	var data := {}
	var weapon: Variant = null
	var lock_target: Variant = null
	var pts := {}
	var src: Node3D
	func fx_anchor(aname: String) -> Vector3:
		return pts.get(aname, global_position)
	func fx_trails() -> Array:
		if src != null and is_instance_valid(src) and src.has_method("fx_trails"):
			return src.call("fx_trails")
		return []
	func fx_ghost_mesh() -> Variant:
		if src != null and is_instance_valid(src) and src.has_method("fx_ghost_mesh"):
			return src.call("fx_ghost_mesh")
		return null
	func alive() -> bool:
		if src != null and is_instance_valid(src) and src.has_method("alive"):
			return bool(src.call("alive"))
		return true

var _ghosts: Array[Ghost] = []

func _freeze(f: Node3D) -> Ghost:
	if _ghosts.size() >= 24:
		return null
	var g := Ghost.new()
	g.src = f
	g.yaw = yaw_of(f)
	g.rotation.y = g.yaw
	var d = f.get("data")
	if d is Dictionary:
		g.data = d
	g.weapon = f.get("weapon")
	g.lock_target = f.get("lock_target")
	add_child(g)
	g.global_position = f.global_position
	for n in ["root", "feet", "chest", "head", "hand_r", "hand_l", "tip", "base", "target"]:
		g.pts[n] = anchor(f, n)
	_ghosts.append(g)
	after(9.0, func() -> void:
		_ghosts.erase(g)
		if is_instance_valid(g):
			g.queue_free())
	return g

func play_all(list: Array, f: Node3D = null) -> void:
	for e in list:
		play(e, f)

func _run(ent: Dictionary, f: Node3D) -> void:
	if f != null and not is_instance_valid(f):
		f = null
	var c: Callable = _types[String(ent["type"])]
	c.call(ent, f)

## All type names, including presets.
func type_names() -> Array:
	var out: Array = _types.keys()
	out.append_array(_presets.keys())
	out.sort()
	return out

func after(delay: float, c: Callable) -> void:
	_timers.append([delay, c])

## Asks for budget. Returns 0..1. Scale particle counts and sizes with it, and skip the effect below about 0.15.
## cost is in points (a hit spark is 2, a pillar is 10, a finisher is 30). prio: 0 background, 1 normal, 2 important.
func admit(cost: float, prio: int = 1) -> float:
	if _warm < 6:
		return 1.0     # the start up warm up draws every type once, whatever the load
	var soft := 45.0 + 25.0 * float(prio - 1)
	var hard := 85.0 + 45.0 * float(prio - 1)
	var q := clampf(1.0 - (_load - soft) / (hard - soft), 0.0, 1.0)
	_load += cost * q
	quality = clampf(1.0 - (_load - soft) / (hard - soft), 0.0, 1.0)
	return q

func _tick_new(dt: float, real: float) -> void:
	_load *= exp(-real / 0.7)
	quality = clampf(1.0 - (_load - 45.0) / 40.0, 0.0, 1.0)
	props.tick(dt)
	ribbons.tick(dt)
	for m in _modules:
		m.tick(dt, real)
	var i := 0
	while i < _timers.size():
		_timers[i][0] -= dt
		if _timers[i][0] <= 0.0:
			var c: Callable = _timers[i][1]
			_timers.remove_at(i)
			if c.is_valid():
				c.call()
		else:
			i += 1

func _clear_new() -> void:
	for g in _ghosts:
		if is_instance_valid(g):
			g.queue_free()
	_ghosts.clear()
	props.clear()
	ribbons.clear()
	for m in _modules:
		m.clear()
	_timers.clear()
	_load = 0.0

func stop_all() -> void:
	_clear_all()

func _warm_begin() -> void:
	var cam := get_viewport().get_camera_3d()
	if cam != null:
		var fw := -cam.global_transform.basis.z
		fw.y = 0.0
		fw = fw.normalized() if fw.length() > 0.01 else Vector3.FORWARD
		origin = Vector3(cam.global_position.x, 0.0, cam.global_position.z) + fw * 5.0
		origin_yaw = atan2(fw.x, fw.z)
	var names: Array = _types.keys()
	names.append_array(_presets.keys())
	# One entry of each type and style is enough to compile its shaders.
	var seen := {}
	var keep: Array = []
	for k in names:
		var pre: Dictionary = _presets.get(k, {})
		var tk := String(pre.get("type", k))
		var sub := String(pre.get("style", pre.get("mode", pre.get("kind", ""))))
		var variant := tk + "/" + sub
		if not seen.has(variant):
			seen[variant] = true
			keep.append(k)
	_warm_q = keep

func _warm_one(k: String) -> void:
	play({"type": k, "warm": true, "time": 0.3}, null)

# ---- helpers for handlers

func palette(f: Node3D) -> Dictionary:
	if f != null:
		var d = f.get("data")
		if d is Dictionary:
			return (d as Dictionary).get("palette", {})
	return {}

## Color from an entry. The value can be a palette key (fx, fx2, main, accent, metal, trim), an element name, "#rrggbb",
## or [r, g, b] in linear values above 1 for glowing colors.
func col(e: Dictionary, key: String, f: Node3D, def: String = "fx") -> Color:
	var v = e.get(key, def)
	if v is Color:
		return v
	if v is Array:
		var a: Array = v
		return Color(float(a[0]), float(a[1]), float(a[2]), float(a[3]) if a.size() > 3 else 1.0)
	var s := String(v)
	if s.begins_with("#"):
		return Color(s)
	var pal := palette(f)
	if pal.has(s):
		return Color(String(pal[s]))
	if ELEMENTS.has(s):
		return ELEMENTS[s]
	if s != def:
		return col({}, "x", f, def)
	return Color(0.8, 0.9, 1.0)

func yaw_of(f: Node3D) -> float:
	if f == null:
		return origin_yaw
	var y = f.get("yaw")
	if y != null:
		return float(y)
	return f.rotation.y

## World vector from a local one: x is left, y up, z forward, in the fighter's frame.
func to_world(f: Node3D, v: Vector3) -> Vector3:
	return Basis(Vector3.UP, yaw_of(f)) * v

func fwd(f: Node3D) -> Vector3:
	return to_world(f, Vector3(0, 0, 1))

func base_pos(f: Node3D) -> Vector3:
	return origin if f == null else f.global_position

## World position of a named point of the fighter: root feet chest head hand_r hand_l tip base target.
## A fighter can give exact points with `func fx_anchor(name: String) -> Vector3`.
func anchor(f: Node3D, aname: String) -> Vector3:
	if f != null and f.has_method("fx_anchor"):
		return f.call("fx_anchor", aname)
	var h := 1.0
	if f != null:
		var d = f.get("data")
		if d is Dictionary:
			h = float((d as Dictionary).get("height", 1.0))
	var p := base_pos(f)
	match aname:
		"root", "feet":
			return Vector3(p.x, 0.0, p.z) if aname == "feet" else p
		"chest":
			return p + Vector3(0, 1.25 * h, 0)
		"head":
			return p + Vector3(0, 1.7 * h, 0)
		"hand_r":
			return p + to_world(f, Vector3(-0.35, 1.05 * h, 0.35))
		"hand_l":
			return p + to_world(f, Vector3(0.35, 1.05 * h, 0.35))
		"tip":
			return p + to_world(f, Vector3(-0.25, 1.0 * h, 1.5))
		"base":
			return p + to_world(f, Vector3(-0.3, 1.05 * h, 0.5))
		"target":
			return p + to_world(f, Vector3(0, 1.0 * h, 3.0))
	return p

## Anchor plus the entry's offset ([x left, y up, z forward] in metres).
func place(e: Dictionary, f: Node3D, def_anchor: String = "root") -> Vector3:
	var p := anchor(f, String(e.get("at", def_anchor)))
	if e.get("pos") is Vector3:
		p = e["pos"]
	var o = e.get("offset")
	if o is Array and (o as Array).size() >= 3:
		var a: Array = o
		p += to_world(f, Vector3(float(a[0]), float(a[1]), float(a[2])))
	return p

## Direction from an entry: "forward" "back" "left" "right" "up" "down", a local [x, y, z], or a heading in degrees (0 forward, positive to the left).
## Returns a unit vector.
func dir_of(e: Dictionary, f: Node3D, def: String = "forward") -> Vector3:
	var d = e.get("dir", def)
	if d is Vector3:
		var wd: Vector3 = d
		return wd.normalized() if wd.length() > 0.001 else Vector3.FORWARD
	var v := Vector3(0, 0, 1)
	if d is float or d is int:
		# A heading in degrees from the fighter's facing; positive turns to the left (+x), negative to the right.
		var rad := deg_to_rad(float(d))
		v = Vector3(sin(rad), 0.0, cos(rad))
	elif d is Array and (d as Array).size() >= 3 and (d as Array)[0] is Array:
		var l0: Array = (d as Array)[0]        # a list of vectors: the first one (claw stars read the whole list)
		if l0.size() >= 3:
			v = Vector3(float(l0[0]), float(l0[1]), float(l0[2]))
	elif d is Array and (d as Array).size() >= 3:
		var a: Array = d
		v = Vector3(float(a[0]), float(a[1]), float(a[2]))
	else:
		match String(d):
			"back":
				v = Vector3(0, 0, -1)
			"left":
				v = Vector3(1, 0, 0)
			"right":
				v = Vector3(-1, 0, 0)
			"up":
				return Vector3.UP
			"down":
				return Vector3.DOWN
	if v.length() < 0.001:
		v = Vector3(0, 0, 1)
	return to_world(f, v.normalized()).normalized()

## Public wrappers for modules: a pool of GPU particle bursts, and the emitter.
func pool_new(pname: String, n: int, amount: int, life: float, mesh: Mesh, defaults: Dictionary = {}, proc: String = "fx_burst") -> void:
	_pool(pname, n, amount, life, mesh, defaults, proc)

func emit(pool_name: String, at: Vector3, p: Dictionary) -> int:
	return _emit(pool_name, at, p)

func light(at: Vector3, color: Color, energy: float, rng: float, duration: float, prio: int = 1) -> void:
	_light(at, color, energy, rng, duration, prio)

## Moves a live burst slot (so a storm can follow a fighter) and keeps it alive for `secs` more seconds.
func slot_move(id: int, at: Vector3, secs: float = 0.0) -> void:
	if id >= 0 and id < _slots.size():
		_slots[id].global_position = at
		if secs > 0.0:
			_left[id] = maxf(_left[id], secs)

## A continuous GPU particle emitter (starts off; set .emitting = true). Added under the Fx node.
func cont_new(amount: int, life: float, mesh: Mesh, proc: String, defaults: Dictionary, local: bool = false) -> GPUParticles3D:
	var g := _cont(amount, life, mesh, proc, defaults, local)
	add_child(g)
	return g

func sm(shader: String, params: Dictionary = {}) -> ShaderMaterial:
	return _sm(shader, params)

func quad_mesh(mat: Material, size: Vector2 = Vector2.ONE) -> QuadMesh:
	return _quad(mat, size)

func smoke_material(lit: Color, dark: Color, opacity: float, grow: float) -> ShaderMaterial:
	return _smoke_mat(lit, dark, opacity, grow)

func sun_dir() -> Vector3:
	return _sun_dir

# ---- engine facing wrappers

func projectile(p: Dictionary, f: Node3D = null) -> int:
	return _proj.projectile(p, f)

func projectile_move(id: int, at: Vector3, d: Vector3) -> void:
	_proj.move(id, at, d)

func projectile_end(id: int, was_hit: bool) -> void:
	_proj.end(id, was_hit)

func status(f: Node3D, kind: String, time: float = 3.0) -> void:
	_state.status(f, kind, time)

func status_clear(f: Node3D) -> void:
	_state.status_clear(f)

func status_off(f: Node3D, kind: String) -> void:
	_state.status_off(f, kind)

func warn(f: Node3D, kind: String, time: float = 0.4) -> void:
	_state.warn(f, kind, time)

## A hit with the color and shape of an element: the normal hit plus a burst from FxProj (hit_<element>).
func hit_fx(at: Vector3, d: Vector3, heavy: bool = false, element: String = "none", _launch: float = 0.0) -> void:
	hit(at, d, heavy)
	if element != "" and element != "none" and _types.has("hit_" + element):
		play({"type": "hit_" + element, "pos": at, "dir": d, "heavy": heavy}, null)

func telegraph(e: Dictionary, f: Node3D = null) -> int:
	return _state.telegraph(e, f)

func telegraph_set(id: int, at: Vector3, d: Vector3, fill: float) -> void:
	_state.telegraph_set(id, at, d, fill)

func telegraph_end(id: int) -> void:
	_state.telegraph_end(id)

func base_mark(id: String, at: Vector3, radius: float, team: int, progress: float) -> void:
	_state.base_mark(id, at, radius, team, progress)

func base_clear(id: String) -> void:
	_state.base_clear(id)

func weather(kind: String, intensity: float = 1.0) -> void:
	_state.weather(kind, intensity)

func screen(kind: String, e: Dictionary = {}) -> void:
	_state.screen(kind, e)

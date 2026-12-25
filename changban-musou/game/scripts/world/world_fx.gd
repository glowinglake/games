class_name WorldFx
extends Node3D
## World fire, smoke, mist, embers and fake lights (owner: weather agent). Contract: docs/WORLD_INTERNALS.md, docs/MAP_KIT.md 5b.
##   build_steps(ctx) -> small callables: map fires (camp = the approved Changban look, burn, torch), ground mist, floating embers, far smoke.
##   fire_at(parent, pos, size) / smoke_at(parent, pos, size[, kind]) -> handle node (queue_free it to stop; handle.stop() fades out)
##   start_fire(pos, radius) / stop_fire(pos, radius) / fire_count(): fire areas that grow over 8 s and fade over 4 s (at most 12)
##   glow_points(points, color, size): one MultiMesh of soft additive sprites that replace many lights (lanterns, fleets)
## Lights: at most MAX_LIGHTS OmniLight3D are on at once. Every fire joins the group GROUP when it enters the tree (so freed fires leave
## nothing behind) and a sweep every 0.5 s keeps the lights of the fires nearest to the camera. Meshes, materials and process materials
## are shared per size bucket, the 8 flame quads differ in their vertex colour (phase, speed), so one flame material serves all fires.

const ASSET := "res://assets/world/"
const GROUP := &"wfx_fire_light"
const MAX_LIGHTS := 16
const MAX_AREA := 12
const AREA_GROW := 8.0
const AREA_FADE := 4.0
const FIRE_FADE := 1.5
const MAX_PLUMES := 6      ## tall smoke columns at most (the largest fires)
const MAX_CELLS := 160     ## cheap fire cells and ash patches (one MultiMesh each for flames and scorch)
const CELL_TONGUES := 6
const FLAME_H := 2.5       ## height of the shared flame quad; its visible flame is about 2.3 m
const FLAME_W := 1.25
const SHADER_FLAME := "res://shaders/world_flame.gdshader"
const SHADER_HAZE := "res://shaders/world_haze.gdshader"
const SHADER_MIST := "res://shaders/world_mist.gdshader"
const SHADER_SCORCH := "res://shaders/world_fire_scorch.gdshader"
const SHADER_GLOW := "res://shaders/world_fire_glow.gdshader"

var _ctx: WorldCtx
var _t := 0.0
var _sweep := 0.0
var _built_at := -1.0
var _serial := 0
var _amb := 1.0                     ## 1 by day, about 0.3 at night: tint of smoke and dust (they are unshaded)
var _off := ""
var _cache := {}
var _area: Array[Node3D] = []
var _plumes: Array = []             ## [{node, size}] of the live smoke columns
var _cells: Array = []              ## Cell: burning or fading field fires
var _patches: Array = []            ## Cell: ash that stays
var _slots: Array = []
var _mm_flame: MultiMesh
var _mm_scorch: MultiMesh
var _cell_timer := 0.0

# ============================================================================================ handles (inner classes)

## Common part of a fire handle: its light, whether the light budget lets it shine, fading out.
class FireBase extends Node3D:
	var light: OmniLight3D
	var allow_light := false
	var weight := 1.0
	var dying := -1.0
	var phase := 0.0
	var energy := 3.0
	var tint_shift := 0.07
	var warm := 0.46           ## green share of the light colour (lower = redder, used at night)
	var range_k := 1.0
	var energy_k := 1.0

	func _enter_tree() -> void:
		add_to_group(WorldFx.GROUP)

	func alive() -> bool:
		return dying < 0.0 and not is_queued_for_deletion()

	func flicker(t: float) -> float:
		var f := 0.5 + 0.5 * sin(t * 9.0 + phase) * sin(t * 5.3 + phase * 1.7)
		f += 0.25 * sin(t * 23.0 + phase * 3.1)
		return 0.93 + f * 0.4

	func apply_light(t: float, k: float) -> void:
		if light == null:
			return
		light.visible = allow_light and k > 0.02
		if light.visible:
			light.light_energy = energy * k * flicker(t)
			light.light_color = Color(1.0, warm + tint_shift * sin(t * 7.0 + phase), 0.16)

## One fire from fire_at: flame quads, smoke, sparks, a light. Grows in `grow_time` seconds.
class FireHandle extends FireBase:
	var t := 0.0
	var grow_time := 0.6
	var flames: Array[MeshInstance3D] = []
	var flame_scale: Array[float] = []
	var emitters: Array[GPUParticles3D] = []

	func stop() -> void:
		if dying < 0.0:
			dying = 0.0
			for e in emitters:
				if is_instance_valid(e):
					e.emitting = false

	func _process(dt: float) -> void:
		t += dt
		var k := 1.0
		if grow_time > 0.0:
			k = smoothstep(0.0, grow_time, t)
		if dying >= 0.0:
			dying += dt
			k *= 1.0 - clampf(dying / WorldFx.FIRE_FADE, 0.0, 1.0)
			if dying >= WorldFx.FIRE_FADE:
				queue_free()
				return
		for i in flames.size():
			var f := flames[i]
			var s := flame_scale[i] * k
			f.visible = s > 0.01
			f.scale = Vector3.ONE * maxf(s, 0.001)
		apply_light(t, k)

## A fire area (start_fire): flame tongues on a disc that widens, dense smoke, a strong light, a scorched disc.
class AreaFire extends FireBase:
	var age := 0.0
	var radius := 5.0
	var center := Vector2.ZERO
	var flames: Array[MeshInstance3D] = []
	var fpos: Array[Vector2] = []
	var fsc: Array[float] = []
	var smokes: Array[GPUParticles3D] = []
	var smoke_pm: Array[ParticleProcessMaterial] = []
	var scorch_mat: ShaderMaterial
	var haze: MeshInstance3D
	var fire_id := ""
	var ash := false             ## the scorch turns into black ash that stays after the fire
	var burn_time := 0.0         ## with ash: seconds until the fire stops by itself (0 = only stop_fire stops it)
	var ash_t := -1.0
	var seed_value := 0.0
	var owner_fx: WorldFx
	var _smoke_timer := 0.0

	func stop() -> void:
		if dying < 0.0:
			dying = 0.0
			if ash and ash_t < 0.0:
				ash_t = 0.0
			for g in smokes:
				if is_instance_valid(g):
					g.emitting = false

	func _process(dt: float) -> void:
		age += dt
		if ash and burn_time > 0.0 and age >= burn_time and dying < 0.0:
			stop()
		if ash_t >= 0.0:
			ash_t += dt
		var g := clampf(age / WorldFx.AREA_GROW, 0.0, 1.0)
		var kk := g * g * (3.0 - 2.0 * g)
		var out := 1.0
		if dying >= 0.0:
			dying += dt
			out = 1.0 - clampf(dying / WorldFx.AREA_FADE, 0.0, 1.0)
			if dying >= WorldFx.AREA_FADE:
				if ash and owner_fx != null:
					owner_fx._adopt_ash(center, radius, seed_value)
				queue_free()
				return
		var rr := radius * (0.2 + 0.8 * kk)
		for i in flames.size():
			var u := fpos[i]
			var f := flames[i]
			f.position = Vector3(u.x * rr, 0.1, u.y * rr)
			var s := fsc[i] * (0.12 + 0.88 * kk) * out
			f.visible = s > 0.02
			f.scale = Vector3.ONE * maxf(s, 0.001)
		if haze != null:
			haze.visible = kk > 0.3 and out > 0.2
			haze.scale = Vector3.ONE * maxf(radius * 0.55 * kk, 0.01)
		if scorch_mat != null:
			scorch_mat.set_shader_parameter("grow", clampf(kk * 1.05, 0.0, 1.0))
			scorch_mat.set_shader_parameter("ash", clampf(ash_t / 3.0, 0.0, 1.0) if ash_t >= 0.0 else 0.0)
			scorch_mat.set_shader_parameter("alpha", 0.85 if ash else 0.85 * (0.35 + 0.65 * out))
		if light != null:
			light.omni_range = lerpf(5.0, radius * 2.4 + 8.0, kk) * range_k
		var base_e := lerpf(1.6, 7.0, kk) * out * energy_k
		energy = base_e
		apply_light(age, 1.0)
		_smoke_timer -= dt
		if _smoke_timer <= 0.0:
			_smoke_timer = 0.4
			for pm in smoke_pm:
				pm.emission_sphere_radius = maxf(radius * 0.55 * kk, 0.2)

## A cheap fire cell (a reed field square): drawn from two shared MultiMeshes, no light, no particles.
class Cell extends RefCounted:
	var center := Vector2.ZERO
	var radius := 4.0
	var age := 0.0
	var dying := -1.0
	var ash := false
	var burn_time := 0.0
	var ash_t := -1.0
	var fire_id := ""
	var seed_value := 0.0
	var slot := -1
	var y := 0.0
	var tongues: Array[Vector3] = []    ## x, z in the unit disc, y = scale factor
	var persistent := false             ## ash patch without flames

# ============================================================================================ resources

func _dict(d: Dictionary, key: String) -> Dictionary:
	var v: Variant = d.get(key, {})
	if v is Dictionary:
		return v as Dictionary
	return {}

func _ramp(colors: Array, offsets := []) -> GradientTexture1D:
	var g := Gradient.new()
	g.colors = PackedColorArray(colors)
	var o := PackedFloat32Array()
	for i in colors.size():
		o.append(offsets[i] if offsets.size() > i else float(i) / (colors.size() - 1))
	g.offsets = o
	var t := GradientTexture1D.new()
	t.gradient = g
	t.use_hdr = true
	return t

func _curve(pts: Array) -> CurveTexture:
	var c := Curve.new()
	for p in pts:
		c.add_point(p)
	var t := CurveTexture.new()
	t.curve = c
	return t

func _dot() -> Texture2D:
	if not _cache.has("dot"):
		_cache["dot"] = World.soft_dot()
	return _cache["dot"] as Texture2D

func _puff() -> Texture2D:
	if not _cache.has("puff"):
		var path := ASSET + "tex/smoke_puff.png"
		var t: Texture2D = null
		if ResourceLoader.exists(path):
			t = load(path) as Texture2D
		_cache["puff"] = t if t != null else _dot()
	return _cache["puff"] as Texture2D

func _shader(path: String) -> Shader:
	if not _cache.has(path):
		_cache[path] = load(path)
	return _cache[path] as Shader

## Eight upright quads (1.25 x 2.5, standing on y = 0) that only differ in their vertex colour: r = phase, g = speed.
func _flame_meshes() -> Array:
	if _cache.has("flame_meshes"):
		return _cache["flame_meshes"] as Array
	var out: Array = []
	var rng := RandomNumberGenerator.new()
	rng.seed = 90210
	for v in 8:
		var col := Color(rng.randf(), rng.randf(), 0.0, 1.0)
		var hw := FLAME_W * 0.5
		var arr := []
		arr.resize(Mesh.ARRAY_MAX)
		arr[Mesh.ARRAY_VERTEX] = PackedVector3Array([Vector3(-hw, 0, 0), Vector3(hw, 0, 0), Vector3(hw, FLAME_H, 0), Vector3(-hw, FLAME_H, 0)])
		arr[Mesh.ARRAY_NORMAL] = PackedVector3Array([Vector3(0, 0, 1), Vector3(0, 0, 1), Vector3(0, 0, 1), Vector3(0, 0, 1)])
		arr[Mesh.ARRAY_TEX_UV] = PackedVector2Array([Vector2(0, 1), Vector2(1, 1), Vector2(1, 0), Vector2(0, 0)])
		arr[Mesh.ARRAY_COLOR] = PackedColorArray([col, col, col, col])
		arr[Mesh.ARRAY_INDEX] = PackedInt32Array([0, 1, 2, 0, 2, 3])
		var m := ArrayMesh.new()
		m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
		m.custom_aabb = AABB(Vector3(-1.6, -0.2, -1.6), Vector3(3.2, 3.4, 3.2))
		out.append(m)
	_cache["flame_meshes"] = out
	return out

## kind: "main" and "side" (fire_at, width follows the scale), "camp_main" and "camp_side" (approved Changban look), "area".
func _flame_mat(kind: String) -> ShaderMaterial:
	var key := "fm_" + kind
	if _cache.has(key):
		return _cache[key] as ShaderMaterial
	var m := ShaderMaterial.new()
	m.shader = _shader(SHADER_FLAME)
	var inten := 2.2
	var sx := 1.0
	match kind:
		"main":
			inten = 1.45
		"side":
			inten = 1.1
		"camp_main":
			inten = 1.6
			sx = 0.0
		"camp_side":
			inten = 1.15
			sx = 0.0
		"area":
			inten = 1.2
		"field":
			inten = 1.1
			m.set_shader_parameter("use_custom", 1.0)
	m.set_shader_parameter("intensity", inten)
	m.set_shader_parameter("scale_x", sx)
	m.set_shader_parameter("flame_speed", 1.7)
	_cache[key] = m
	return m

func _haze_mat(scale_x: float) -> ShaderMaterial:
	var key := "haze_%d" % int(scale_x)
	if _cache.has(key):
		return _cache[key] as ShaderMaterial
	var m := ShaderMaterial.new()
	m.shader = _shader(SHADER_HAZE)
	m.set_shader_parameter("scale_x", scale_x)
	_cache[key] = m
	return m

func _haze_mesh() -> QuadMesh:
	if not _cache.has("haze_mesh"):
		var hq := QuadMesh.new()
		hq.size = Vector2(1.6, 3.0)
		hq.center_offset = Vector3(0, 1.5, 0)
		_cache["haze_mesh"] = hq
	return _cache["haze_mesh"] as QuadMesh

func _spark_mesh() -> QuadMesh:
	if _cache.has("spark_mesh"):
		return _cache["spark_mesh"] as QuadMesh
	var q := QuadMesh.new()
	q.size = Vector2(0.05, 0.05)
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	m.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	m.vertex_color_use_as_albedo = true
	m.albedo_texture = _dot()
	m.disable_fog = true
	q.material = m
	_cache["spark_mesh"] = q
	return q

## Unlit smoke puff quad. `edge` metres, bucketed to 0.25 m so that fires of a similar size share it.
func _smoke_mesh(edge: float, proximity: bool) -> QuadMesh:
	var e := roundf(edge * 4.0) / 4.0
	var key := "smoke_mesh_%d_%d" % [int(e * 4.0), 1 if proximity else 0]
	if _cache.has(key):
		return _cache[key] as QuadMesh
	var q := QuadMesh.new()
	q.size = Vector2.ONE * maxf(e, 0.25)
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	m.vertex_color_use_as_albedo = true
	m.albedo_texture = _puff()
	m.proximity_fade_enabled = proximity
	m.proximity_fade_distance = 0.8
	m.particles_anim_h_frames = 1
	m.particles_anim_v_frames = 1
	q.material = m
	_cache[key] = q
	return q

func _spark_pm(k: float) -> ParticleProcessMaterial:
	var key := "spark_pm_%d" % int(roundf(k * 4.0))
	if _cache.has(key):
		return _cache[key] as ParticleProcessMaterial
	var sp := ParticleProcessMaterial.new()
	sp.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_SPHERE
	sp.emission_sphere_radius = 0.25 * k
	sp.direction = Vector3(0, 1, 0)
	sp.spread = 28.0
	sp.initial_velocity_min = 1.2 * k
	sp.initial_velocity_max = 3.4 * k
	sp.gravity = Vector3(0.35, 0.5, 0.15)
	sp.turbulence_enabled = true
	sp.turbulence_noise_strength = 1.1
	sp.turbulence_noise_scale = 2.0
	sp.scale_min = 0.4
	sp.scale_max = 1.6
	sp.color_ramp = _ramp([Color(3.5, 1.7, 0.4, 0.0), Color(3.5, 1.3, 0.25, 1.0), Color(2.2, 0.55, 0.08, 0.7), Color(0.8, 0.12, 0.02, 0.0)], [0.0, 0.08, 0.55, 1.0])
	_cache[key] = sp
	return sp

## Smoke process material by style: "fire" (legacy camp fire), "smoke" (burning roof, dark), "dust" (collapse, tan, one burst).
func _smoke_pm(style: String, size: float) -> ParticleProcessMaterial:
	var key := "smoke_pm_%s_%d" % [style, int(roundf(size * 2.0))]
	if _cache.has(key):
		return _cache[key] as ParticleProcessMaterial
	var s := ParticleProcessMaterial.new()
	s.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_SPHERE
	s.angle_min = -180.0
	s.angle_max = 180.0
	s.angular_velocity_min = -14.0
	s.angular_velocity_max = 14.0
	s.turbulence_enabled = true
	s.turbulence_noise_strength = 0.5
	s.turbulence_noise_scale = 1.3
	s.scale_min = 0.8
	s.scale_max = 1.2
	var a := _amb
	if style == "plume":
		# tall thin column: a small source, rises with the speed that reaches `size` (= height in metres) in its life, widens only high up
		var life := clampf(size / 4.5, 8.0, 20.0)
		var v := size / life
		s.emission_sphere_radius = 0.5 + size * 0.008
		s.direction = Vector3(0, 1, 0)
		s.spread = 2.5
		s.initial_velocity_min = v * 0.92
		s.initial_velocity_max = v * 1.08
		s.gravity = Vector3(0.11, 0.0, 0.065)
		s.angular_velocity_min = -3.0
		s.angular_velocity_max = 3.0
		s.turbulence_noise_strength = 0.3
		s.turbulence_noise_scale = 0.7
		s.scale_curve = _curve([Vector2(0, 0.14), Vector2(0.45, 0.45), Vector2(1, 2.3)])
		s.color_ramp = _ramp([Color(0.3, 0.17, 0.09, 0.0), Color(0.15, 0.115, 0.1, 0.62) * Color(a, a, a, 1.0), Color(0.11, 0.1, 0.1, 0.5) * Color(a, a, a, 1.0), Color(0.13, 0.13, 0.15, 0.0)], [0.0, 0.07, 0.5, 1.0])
		_cache[key] = s
		return s
	if style == "fire":
		s.emission_sphere_radius = 0.3 * size / 2.3
		s.direction = Vector3(0, 1, 0)
		s.spread = 8.0
		s.initial_velocity_min = 1.0
		s.initial_velocity_max = 1.9
		s.gravity = Vector3(0.4, 0.05, 0.2)
		s.damping_min = 0.1
		s.damping_max = 0.3
		s.scale_curve = _curve([Vector2(0, 0.3), Vector2(0.5, 1.0), Vector2(1, 2.2)])
		s.color_ramp = _ramp([Color(0.55, 0.26, 0.1, 0.0), Color(0.3, 0.18, 0.12, 0.5), Color(0.14, 0.12, 0.12, 0.38), Color(0.12, 0.13, 0.16, 0.0)], [0.0, 0.1, 0.5, 1.0])
	elif style == "smoke":
		s.emission_sphere_radius = maxf(size * 0.16, 0.1)
		s.direction = Vector3(0, 1, 0)
		s.spread = 10.0
		s.initial_velocity_min = 1.1 + size * 0.1
		s.initial_velocity_max = 1.9 + size * 0.18
		s.gravity = Vector3(0.45, 0.12, 0.26)
		s.damping_min = 0.1
		s.damping_max = 0.3
		s.scale_curve = _curve([Vector2(0, 0.35), Vector2(0.5, 1.0), Vector2(1, 2.1)])
		s.color_ramp = _ramp([Color(0.42, 0.2, 0.1, 0.0), Color(0.17, 0.15, 0.14, 0.55) * Color(a, a, a, 1.0), Color(0.1, 0.1, 0.11, 0.45) * Color(a, a, a, 1.0), Color(0.1, 0.1, 0.12, 0.0)], [0.0, 0.12, 0.55, 1.0])
	else:
		s.emission_sphere_radius = maxf(size * 0.3, 0.2)
		s.direction = Vector3(0, 1, 0)
		s.spread = 80.0
		s.initial_velocity_min = 0.6 + size * 0.12
		s.initial_velocity_max = 1.4 + size * 0.3
		s.gravity = Vector3(0.3, -0.1, 0.2)
		s.damping_min = 0.6
		s.damping_max = 1.4
		s.scale_curve = _curve([Vector2(0, 0.4), Vector2(0.4, 1.0), Vector2(1, 1.7)])
		s.color_ramp = _ramp([Color(0.5, 0.45, 0.37, 0.0) * Color(a, a, a, 1.0), Color(0.5, 0.45, 0.38, 0.55) * Color(a, a, a, 1.0), Color(0.42, 0.39, 0.34, 0.35) * Color(a, a, a, 1.0), Color(0.4, 0.38, 0.34, 0.0) * Color(a, a, a, 1.0)], [0.0, 0.1, 0.5, 1.0])
	_cache[key] = s
	return s

func _particles(amount: int, life: float, pm: ParticleProcessMaterial, mesh: Mesh, aabb: AABB, pre: float) -> GPUParticles3D:
	var g := GPUParticles3D.new()
	g.amount = amount
	g.lifetime = life
	g.preprocess = pre
	g.process_material = pm
	g.draw_pass_1 = mesh
	g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	g.visibility_aabb = aabb
	return g

func _logs_mesh() -> ArrayMesh:
	if _cache.has("logs"):
		return _cache["logs"] as ArrayMesh
	var k := MeshKit.new()
	for i in 6:
		k.add(MeshKit.cyl(0.05, 0.07, 1.1, 7), MeshKit.at(Vector3(0, 0.22, 0), Vector3(62, i * 60, 0)), Color(0.04, 0.03, 0.02), 0.0, 0.9)
	var m := k.build()
	_cache["logs"] = m
	return m

func _solid_mat() -> ShaderMaterial:
	if not _cache.has("solid"):
		var sm := ShaderMaterial.new()
		sm.shader = load("res://shaders/solid.gdshader")
		_cache["solid"] = sm
	return _cache["solid"] as ShaderMaterial

func _soot_disc() -> MeshInstance3D:
	if not _cache.has("soot_mesh"):
		var dq := QuadMesh.new()
		dq.size = Vector2(5.0, 5.0)
		dq.orientation = PlaneMesh.FACE_Y
		_cache["soot_mesh"] = dq
		var dm := StandardMaterial3D.new()
		dm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		dm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		dm.albedo_color = Color(0.02, 0.015, 0.012, 0.8)
		dm.albedo_texture = _dot()
		_cache["soot_mat"] = dm
	var disc := MeshInstance3D.new()
	disc.mesh = _cache["soot_mesh"] as QuadMesh
	disc.material_override = _cache["soot_mat"] as StandardMaterial3D
	disc.position = Vector3(0, 0.025, 0)
	disc.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return disc

func _flame_node(variant: int, mat: ShaderMaterial, s: float, pos: Vector3) -> MeshInstance3D:
	var metas := _flame_meshes()
	var f := MeshInstance3D.new()
	f.mesh = metas[absi(variant) % metas.size()] as ArrayMesh
	f.material_override = mat
	f.scale = Vector3.ONE * s
	f.position = pos
	f.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return f

func _is_night() -> bool:
	return _ctx != null and _ctx.night

func _light(range_m: float, energy: float) -> OmniLight3D:
	var l := OmniLight3D.new()
	var night := _is_night()
	l.light_color = Color(1.0, 0.42, 0.13) if night else Color(1.0, 0.5, 0.18)
	l.omni_range = range_m
	l.omni_attenuation = 1.6
	l.light_energy = energy
	l.light_specular = 0.6   # fire lights on wet ground must not draw white mirror spots; water glints come from the fake reflection in world_water
	l.light_volumetric_fog_energy = 2.6 if night else 1.6
	l.shadow_enabled = false
	l.visible = false
	return l

# ============================================================================================ fires (public)

## A self-contained fire of about `size` metres of flame height under `parent` at `local_pos`. Returns the handle (FireHandle):
## queue_free() stops it at once, handle.stop() fades it out in 1.5 s. Works before `parent` is in the tree.
func fire_at(parent: Node3D, local_pos: Vector3, size: float) -> Node3D:
	var h := _make_fire(maxf(size, 0.3), 0, absi(_serial * 7919 + 13), false)
	_sweep = 0.0
	h.position = local_pos
	if parent != null:
		parent.add_child(h)
	else:
		add_child(h)
	return h

## Smoke (or dust) column. `size` = puff diameter at the source in metres (column rises about 3 times that). kind "smoke" (dark, goes on)
## or "dust" (tan, one burst of 3.5 s: use it for collapses). Returns the handle: queue_free() it to stop.
func smoke_at(parent: Node3D, local_pos: Vector3, size: float, kind := "smoke") -> Node3D:
	var sz := maxf(size, 0.5)
	var h := SmokeHandle.new()
	h.name = "Smoke"
	h.position = local_pos
	var dust := kind == "dust"
	if not dust and sz >= 2.4 and _plume_slot(sz):
		# a burning piece gets a tall thin column (height 14 + 7 x size metres) instead of a puff column
		var ph := clampf(14.0 + sz * 7.0, 25.0, 70.0)
		var pg := _make_plume(ph)
		h.add_child(pg)
		h.emitters.append(pg)
		_plumes.append({"node": pg, "size": sz})
		if parent != null:
			parent.add_child(h)
		else:
			add_child(h)
		return h
	var style := "dust" if dust else "smoke"
	var edge := sz * (0.9 if dust else 0.75)
	var amount := clampi(int(8.0 + sz * 5.0), 10, 40)
	var life := 3.5 if dust else clampf(4.0 + sz * 0.5, 4.0, 8.0)
	var pre := 0.0
	if not dust and not _is_live():
		pre = minf(life, 2.5)
	var g := _particles(amount if not dust else clampi(int(10.0 + sz * 2.0), 12, 26), life, _smoke_pm(style, sz), _smoke_mesh(edge, true), AABB(Vector3(-sz * 3.0, -2.0, -sz * 3.0), Vector3(sz * 6.0, sz * 6.0 + 8.0, sz * 6.0)), pre)
	g.visibility_range_end = 220.0
	if dust:
		g.one_shot = true
		g.explosiveness = 0.9
	h.add_child(g)
	h.emitters.append(g)
	if parent != null:
		parent.add_child(h)
	else:
		add_child(h)
	return h

## Fire area on the ground: flames on a disc that widens over 8 s up to `radius`, dense smoke, a strong light, scorched ground.
## `opts`: id (String, for stop_fire_id), ash (bool: the scorch turns into black ash that stays after the fire and after stop_fire),
## time (seconds; with ash the fire stops by itself after that time, 0 = it burns until stop_fire), kind ("field" = always a cheap cell).
## At most 12 full areas burn at once; more fires become cells: no light, no smoke, drawn from ONE shared MultiMesh (reed fields).
## A second call at the same place (or with the same id) only enlarges the fire.
func start_fire(pos: Vector2, radius: float, opts := {}) -> void:
	var r := clampf(radius, 1.0, 40.0)
	var id := String(opts.get("id", ""))
	var want_ash := bool(opts.get("ash", false))
	var burn := float(opts.get("time", 0.0))
	_prune_area()
	for a in _area:
		var af := a as AreaFire
		if af != null and af.alive() and ((id != "" and af.fire_id == id) or af.center.distance_to(pos) < 1.5):
			af.radius = maxf(af.radius, r)
			return
	for c_v in _cells:
		var c := c_v as Cell
		if c.dying < 0.0 and ((id != "" and c.fire_id == id) or c.center.distance_to(pos) < 1.5):
			c.radius = maxf(c.radius, r)
			return
	if _area.size() >= MAX_AREA or String(opts.get("kind", "")) == "field":
		_start_cell(pos, r, id, want_ash, burn)
		return
	var f := _make_area(pos, r)
	f.fire_id = id
	f.ash = want_ash
	f.burn_time = burn
	f.owner_fx = self
	add_child(f)
	_area.append(f)
	_sweep = 0.0

## Fires (areas and cells) whose centre lies within `radius` of `pos` fade out over 4 s. A fire with ash leaves its black ash.
func stop_fire(pos: Vector2, radius: float) -> void:
	_prune_area()
	for a in _area:
		var af := a as AreaFire
		if af != null and af.alive() and af.center.distance_to(pos) <= radius:
			af.stop()
	for c_v in _cells:
		var c := c_v as Cell
		if c.dying < 0.0 and c.center.distance_to(pos) <= radius:
			_stop_cell(c)

## Stops the fire that was started with opts.id (area or cell).
func stop_fire_id(id: String) -> void:
	if id == "":
		return
	_prune_area()
	for a in _area:
		var af := a as AreaFire
		if af != null and af.alive() and af.fire_id == id:
			af.stop()
	for c_v in _cells:
		var c := c_v as Cell
		if c.dying < 0.0 and c.fire_id == id:
			_stop_cell(c)

## Number of fires that burn now (fire_at handles, fire areas and cells; fading and ash patches are not counted).
func fire_count() -> int:
	var c := 0
	if is_inside_tree():
		for n in get_tree().get_nodes_in_group(GROUP):
			var fb := n as FireBase
			if fb != null and fb.alive():
				c += 1
	else:
		for a in _area:
			if is_instance_valid(a):
				c += 1
	for cv in _cells:
		if (cv as Cell).dying < 0.0:
			c += 1
	return c

## Burning fires for fake reflections on water: [[flame position Vector3, strength float]...].
func fire_sources() -> Array:
	var out: Array = []
	if not is_inside_tree():
		return out
	for n in get_tree().get_nodes_in_group(GROUP):
		var fb := n as FireBase
		if fb != null and fb.alive():
			out.append([fb.global_position + Vector3(0.0, 1.0, 0.0), clampf(fb.weight, 0.3, 2.0)])
	return out

## One MultiMesh of soft additive sprites (fake lights, no real light): lantern streets, a fleet at night. `points` = Vector3, Vector2 (x, z)
## or [x, y, z] / [x, z] arrays in world space, `size` = sprite diameter in metres. One draw call. Returns the node (free it to remove).
func glow_points(points: Array, color: Color, size: float) -> Node3D:
	var pts: Array[Vector3] = []
	for p in points:
		var v := Vector3.ZERO
		if p is Vector3:
			v = p as Vector3
		elif p is Vector2:
			var v2 := p as Vector2
			v = Vector3(v2.x, _ground(v2.x, v2.y) + 1.0, v2.y)
		elif p is Array:
			var a := p as Array
			if a.size() >= 3:
				v = Vector3(float(a[0]), float(a[1]), float(a[2]))
			elif a.size() == 2:
				v = Vector3(float(a[0]), _ground(float(a[0]), float(a[1])) + 1.0, float(a[1]))
		pts.append(v)
	var mmi := MultiMeshInstance3D.new()
	mmi.name = "GlowPoints"
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	if pts.is_empty():
		return mmi
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	var quad := QuadMesh.new()
	quad.size = Vector2.ONE
	mm.mesh = quad
	mm.instance_count = pts.size()
	var lo := pts[0]
	var hi := pts[0]
	for i in pts.size():
		mm.set_instance_transform(i, Transform3D(Basis.IDENTITY.scaled(Vector3.ONE * maxf(size, 0.05)), pts[i]))
		lo = lo.min(pts[i])
		hi = hi.max(pts[i])
	var pad := Vector3.ONE * (size + 1.0)
	mm.custom_aabb = AABB(lo - pad, (hi - lo) + pad * 2.0)
	mmi.multimesh = mm
	var m := ShaderMaterial.new()
	m.shader = _shader(SHADER_GLOW)
	m.set_shader_parameter("color", color)
	m.render_priority = 2
	mmi.material_override = m
	add_child(mmi)
	return mmi

# ============================================================================================ fire construction

func _is_live() -> bool:
	return _built_at >= 0.0 and _t > _built_at + 4.0

func _ground(x: float, z: float) -> float:
	if _ctx != null:
		return _ctx.height(x, z)
	return 0.0

## style 0 generic (fire_at), 1 camp (the approved Changban look), 2 torch, 3 burn (big fire).
func _make_fire(size: float, style: int, seed_value: int, preprocess_full: bool, want_plume := false) -> FireHandle:
	_serial += 1
	var h := FireHandle.new()
	h.name = "Fire"
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_value
	h.phase = rng.randf() * 100.0
	var k := clampf(size / 2.3, 0.25, 3.0)
	var smoke_style := "fire"
	var is_camp := style == 1
	var big := size >= 2.4
	# --- flames
	if is_camp:
		var mats := [_flame_mat("camp_main"), _flame_mat("camp_side")]
		for i in 4:
			var main := i < 2
			var s := rng.randf_range(1.0, 1.45) if main else rng.randf_range(0.65, 0.95)
			var f := _flame_node(rng.randi() % 8, mats[0 if main else 1] as ShaderMaterial, s, Vector3(rng.randf_range(-0.12, 0.12), 0.12, rng.randf_range(-0.12, 0.12)))
			h.add_child(f)
			h.flames.append(f)
			h.flame_scale.append(s)
	else:
		var n := 1
		if size >= 2.4:
			n = 3
		elif size >= 1.0:
			n = 2
		for i in n:
			var s := size / 1.95 * (1.0 if i == 0 else rng.randf_range(0.6, 0.85))
			var spread := size * 0.06
			var f2 := _flame_node(_serial * 3 + i, _flame_mat("main" if i == 0 else "side"), s, Vector3(rng.randf_range(-spread, spread) if i > 0 else 0.0, 0.05, rng.randf_range(-spread, spread) if i > 0 else 0.0))
			h.add_child(f2)
			h.flames.append(f2)
			h.flame_scale.append(s)
	# --- ground kit of the camp fire: logs and soot
	if is_camp or style == 3:
		var mi := MeshInstance3D.new()
		mi.mesh = _logs_mesh()
		mi.material_override = _solid_mat()
		mi.scale = Vector3.ONE * (1.0 if is_camp else clampf(k * 0.8, 1.0, 2.4))
		h.add_child(mi)
		var disc := _soot_disc()
		if not is_camp:
			disc.scale = Vector3.ONE * clampf(k * 0.9, 1.0, 3.0)
		h.add_child(disc)
	if style == 2:
		var kit := MeshKit.new()
		kit.add(MeshKit.cyl(0.035, 0.05, 1.6, 6), MeshKit.at(Vector3(0, 0.8, 0)), Color(0.14, 0.09, 0.05), 0.0, 0.85)
		var pole := MeshInstance3D.new()
		pole.mesh = kit.build()
		pole.material_override = _solid_mat()
		h.add_child(pole)
		for f3 in h.flames:
			f3.position.y = 1.5
	# --- heat haze
	if is_camp or size >= 2.8:
		var hz := MeshInstance3D.new()
		hz.mesh = _haze_mesh()
		hz.material_override = _haze_mat(0.0 if is_camp else 1.0)
		hz.position = Vector3(0, 0.9 * (1.0 if is_camp else k), 0)
		if not is_camp:
			hz.scale = Vector3.ONE * clampf(k * 0.9, 0.8, 2.5)
		hz.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		h.add_child(hz)
	# --- sparks and smoke
	var live := _is_live()
	var spark_n := 22 if is_camp else (12 if big else (8 if size >= 1.0 else 0))
	if style == 3:
		spark_n = 34
	if style == 2:
		spark_n = 5
	var smoke_n := 44 if is_camp else (24 if big else (12 if size >= 1.0 else 6))
	if style == 3:
		smoke_n = 64
	var life_s := 5.5 if is_camp else clampf(3.5 + size * 0.7, 4.0, 8.0)
	var pre_s := life_s if (preprocess_full or is_camp) else (0.0 if live else minf(life_s, 2.5))
	var extent := 12.0 * maxf(k, 0.6)
	if spark_n > 0:
		var sp := _particles(spark_n, 2.6 if is_camp else clampf(1.6 + size * 0.4, 1.6, 3.2), _spark_pm(clampf(k, 0.4, 2.0)), _spark_mesh(), AABB(Vector3(-extent * 0.5, -2, -extent * 0.5), Vector3(extent, extent * 1.2, extent)), pre_s)
		sp.position = Vector3(0, 0.45 * clampf(k, 0.5, 2.0) if style != 2 else 1.6, 0)
		sp.visibility_range_end = 90.0
		h.add_child(sp)
		h.emitters.append(sp)
	var smoke_edge := 1.5 if is_camp else clampf(size * 0.7, 0.7, 4.0)
	var sm := _particles(smoke_n, life_s, _smoke_pm(smoke_style, 2.3 if is_camp else size), _smoke_mesh(smoke_edge, not is_camp), AABB(Vector3(-extent, -2, -extent), Vector3(extent * 2.0, extent * 2.4 + 8.0, extent * 2.0)), pre_s)
	sm.position = Vector3(0, 1.1 * (1.0 if is_camp else clampf(k, 0.5, 2.0)) if style != 2 else 1.9, 0)
	sm.visibility_range_end = 200.0
	h.add_child(sm)
	h.emitters.append(sm)
	# --- light
	var lr := 13.0 if is_camp else clampf(4.5 + size * 2.6, 5.0, 18.0)
	var le := 4.5 if is_camp else clampf(1.6 + size * 1.1, 1.8, 7.0)
	if style == 2:
		lr = 6.0
		le = 2.0
	if _is_night():
		lr *= 1.3
		le *= 1.5
		h.warm = 0.36
	var l := _light(lr, le)
	l.position = Vector3(0, 1.1 if style != 2 else 1.7, 0)
	h.add_child(l)
	h.light = l
	h.energy = le
	h.weight = clampf(size / 2.3, 0.4, 2.0)
	# --- tall smoke column for the largest fires (at most MAX_PLUMES in the whole world)
	if want_plume and style != 2 and _plume_slot(size):
		var ph := 32.0 if is_camp else clampf(55.0 + size * 8.0, 60.0, 120.0)
		var pg := _make_plume(ph)
		pg.position = Vector3(0, 1.5, 0)
		h.add_child(pg)
		h.emitters.append(pg)
		_plumes.append({"node": pg, "size": size})
	h.grow_time = 0.0 if preprocess_full else 0.6
	if h.grow_time > 0.0:
		for i in h.flames.size():
			h.flames[i].scale = Vector3.ONE * 0.001
	return h

func _make_area(pos: Vector2, radius: float) -> AreaFire:
	_serial += 1
	var a := AreaFire.new()
	a.name = "FireArea"
	a.center = pos
	a.radius = radius
	a.position = Vector3(pos.x, _ground(pos.x, pos.y), pos.y)
	var rng := RandomNumberGenerator.new()
	rng.seed = int(pos.x * 13.0 + pos.y * 7.0) + 5
	a.phase = rng.randf() * 100.0
	a.tint_shift = 0.09
	a.weight = clampf(radius / 4.0, 1.0, 4.0)
	if _is_night():
		a.range_k = 1.3
		a.energy_k = 1.5
		a.warm = 0.36
	var seed_f := rng.randf() * 20.0
	a.seed_value = seed_f
	# scorched ground first (drawn under the flames)
	var sc := MeshInstance3D.new()
	var q := QuadMesh.new()
	q.size = Vector2.ONE * radius * 2.5
	q.orientation = PlaneMesh.FACE_Y
	sc.mesh = q
	var sm := ShaderMaterial.new()
	sm.shader = _shader(SHADER_SCORCH)
	sm.set_shader_parameter("grow", 0.0)
	sm.set_shader_parameter("seed", seed_f)
	sm.render_priority = -9
	sc.material_override = sm
	sc.position = Vector3(0, 0.03, 0)
	sc.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	a.add_child(sc)
	a.scorch_mat = sm
	# flame tongues on rings
	var n := clampi(int(radius * 1.6), 6, 22)
	for i in n:
		var ang := rng.randf() * TAU
		var rr := sqrt(rng.randf()) * 0.9
		var s := rng.randf_range(0.9, 1.5) * (1.0 + radius * 0.06)
		var f := _flame_node(i + _serial, _flame_mat("area"), s, Vector3.ZERO)
		a.add_child(f)
		a.flames.append(f)
		a.fpos.append(Vector2(cos(ang), sin(ang)) * rr)
		a.fsc.append(s)
	# heat haze
	var hz := MeshInstance3D.new()
	hz.mesh = _haze_mesh()
	hz.material_override = _haze_mat(1.0)
	hz.position = Vector3(0, 0.6, 0)
	hz.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	a.add_child(hz)
	a.haze = hz
	# dense smoke: two emitters with their own (not shared) process material because the emission radius grows
	var ext := 12.0 + radius * 2.0
	for j in 2:
		var pm := _smoke_pm("smoke", 3.0 + radius * 0.5).duplicate() as ParticleProcessMaterial
		pm.initial_velocity_min = 2.0
		pm.initial_velocity_max = 3.6
		pm.emission_sphere_radius = 0.5
		var g := _particles(36 + int(radius), 7.5, pm, _smoke_mesh(2.6 + radius * 0.3, true), AABB(Vector3(-ext, -2, -ext), Vector3(ext * 2.0, ext * 3.0 + 10.0, ext * 2.0)), 0.0)
		g.position = Vector3(0, 1.2, 0)
		g.visibility_range_end = 260.0
		a.add_child(g)
		a.smokes.append(g)
		a.smoke_pm.append(pm)
	# sparks
	var sp := _particles(clampi(int(radius * 4.0), 20, 70), 2.8, _spark_pm(clampf(radius / 3.0, 0.8, 2.5)), _spark_mesh(), AABB(Vector3(-ext, -2, -ext), Vector3(ext * 2.0, ext, ext * 2.0)), 0.0)
	sp.position = Vector3(0, 0.6, 0)
	sp.visibility_range_end = 120.0
	a.add_child(sp)
	a.smokes.append(sp)
	# light
	var l := _light(8.0, 1.6)
	l.position = Vector3(0, 1.6, 0)
	a.add_child(l)
	a.light = l
	a.energy = 1.6
	if _plume_slot(radius):
		var ph := clampf(40.0 + radius * 4.0, 45.0, 100.0)
		var pg := _make_plume(ph)
		pg.position = Vector3(0, 1.5, 0)
		a.add_child(pg)
		a.smokes.append(pg)
		_plumes.append({"node": pg, "size": radius})
	return a

# ============================================================================================ plumes

## True when a smoke column of this `size` may be built: a free slot, or it is clearly bigger than the smallest column (which is removed).
func _plume_slot(size: float) -> bool:
	var keep: Array = []
	for e_v in _plumes:
		var e: Dictionary = e_v
		var n: Variant = e["node"]
		if is_instance_valid(n) and not (n as Node).is_queued_for_deletion():
			keep.append(e)
	_plumes = keep
	if _plumes.size() < MAX_PLUMES:
		return true
	var worst := 0
	for i in _plumes.size():
		if float((_plumes[i] as Dictionary)["size"]) < float((_plumes[worst] as Dictionary)["size"]):
			worst = i
	if size > float((_plumes[worst] as Dictionary)["size"]) * 1.2:
		((_plumes[worst] as Dictionary)["node"] as Node).queue_free()
		_plumes.remove_at(worst)
		return true
	return false

## A tall thin smoke column of about `height` metres: few big dark puffs that start small and spread only high up. Unshaded, fogged.
func _make_plume(height: float) -> GPUParticles3D:
	var life := clampf(height / 4.5, 8.0, 20.0)
	var amount := clampi(int(life * 2.6), 24, 56)
	var pre := life if not _is_live() else 0.0
	var g := _particles(amount, life, _smoke_pm("plume", height), _smoke_mesh(2.0 + height * 0.05, false), AABB(Vector3(-24.0, -2.0, -24.0), Vector3(48.0, height + 12.0, 48.0)), pre)
	g.visibility_range_end = 900.0
	g.fixed_fps = 30
	g.name = "Plume"
	return g

# ============================================================================================ cells (cheap fires of reed fields) and ash patches

func _cell_aabb() -> AABB:
	var hx := 120.0
	var hz := 100.0
	if _ctx != null:
		hx = _ctx.half.x
		hz = _ctx.half.y
	return AABB(Vector3(-hx - 40.0, -10.0, -hz - 40.0), Vector3((hx + 40.0) * 2.0, 80.0, (hz + 40.0) * 2.0))

func _ensure_cells() -> void:
	if _mm_flame != null:
		return
	_slots.resize(MAX_CELLS)
	var hidden := Transform3D(Basis.IDENTITY.scaled(Vector3.ONE * 0.0001), Vector3(0.0, -500.0, 0.0))
	_mm_flame = MultiMesh.new()
	_mm_flame.transform_format = MultiMesh.TRANSFORM_3D
	_mm_flame.use_custom_data = true
	_mm_flame.mesh = _flame_meshes()[0] as ArrayMesh
	_mm_flame.instance_count = MAX_CELLS * CELL_TONGUES
	var rng := RandomNumberGenerator.new()
	rng.seed = 424242
	for i in _mm_flame.instance_count:
		_mm_flame.set_instance_transform(i, hidden)
		_mm_flame.set_instance_custom_data(i, Color(rng.randf(), rng.randf(), 0.0, 0.0))
	_mm_flame.custom_aabb = _cell_aabb()
	var fi := MultiMeshInstance3D.new()
	fi.name = "FieldFlames"
	fi.multimesh = _mm_flame
	fi.material_override = _flame_mat("field")
	fi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(fi)
	_mm_scorch = MultiMesh.new()
	_mm_scorch.transform_format = MultiMesh.TRANSFORM_3D
	_mm_scorch.use_custom_data = true
	var q := QuadMesh.new()
	q.size = Vector2.ONE
	q.orientation = PlaneMesh.FACE_Y
	_mm_scorch.mesh = q
	_mm_scorch.instance_count = MAX_CELLS
	for i in MAX_CELLS:
		_mm_scorch.set_instance_transform(i, hidden)
		_mm_scorch.set_instance_custom_data(i, Color(0, 0, 0, 0))
	_mm_scorch.custom_aabb = _cell_aabb()
	var si := MultiMeshInstance3D.new()
	si.name = "FieldScorch"
	si.multimesh = _mm_scorch
	var sm := ShaderMaterial.new()
	sm.shader = _shader(SHADER_SCORCH)
	sm.set_shader_parameter("use_custom", 1.0)
	sm.render_priority = -9
	si.material_override = sm
	si.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(si)

func _alloc_slot() -> int:
	for i in MAX_CELLS:
		if _slots[i] == null:
			return i
	if not _patches.is_empty():
		var old := _patches.pop_front() as Cell
		var sp := old.slot
		_release_cell(old)
		return sp
	if not _cells.is_empty():
		var oc := _cells.pop_front() as Cell
		var sl := oc.slot
		_release_cell(oc)
		return sl
	return -1

func _release_cell(c: Cell) -> void:
	if c.slot < 0:
		return
	var hidden := Transform3D(Basis.IDENTITY.scaled(Vector3.ONE * 0.0001), Vector3(0.0, -500.0, 0.0))
	for t in CELL_TONGUES:
		_mm_flame.set_instance_transform(c.slot * CELL_TONGUES + t, hidden)
	_mm_scorch.set_instance_transform(c.slot, hidden)
	_slots[c.slot] = null
	c.slot = -1

func _start_cell(pos: Vector2, r: float, id: String, want_ash: bool, burn: float) -> void:
	_ensure_cells()
	var slot := _alloc_slot()
	if slot < 0:
		return
	var c := Cell.new()
	c.center = pos
	c.radius = r
	c.fire_id = id
	c.ash = want_ash
	c.burn_time = burn
	c.slot = slot
	c.y = _ground(pos.x, pos.y)
	var rng := RandomNumberGenerator.new()
	rng.seed = int(pos.x * 13.0 + pos.y * 7.0) + 11
	c.seed_value = rng.randf() * 20.0
	var n := clampi(int(r * 1.1), 3, CELL_TONGUES)
	for i in n:
		var ang := rng.randf() * TAU
		var rr := sqrt(rng.randf()) * 0.9
		c.tongues.append(Vector3(cos(ang) * rr, sin(ang) * rr, rng.randf_range(0.9, 1.4) * (1.0 + r * 0.06)))
	_slots[slot] = c
	_cells.append(c)
	_write_cell(c)

func _stop_cell(c: Cell) -> void:
	if c.dying < 0.0:
		c.dying = 0.0
		if c.ash and c.ash_t < 0.0:
			c.ash_t = 0.0

## Black ash that stays where a fire area with `ash` burned (called by AreaFire at the end of its fade).
func _adopt_ash(pos: Vector2, r: float, seed_f: float) -> void:
	_ensure_cells()
	var slot := _alloc_slot()
	if slot < 0:
		return
	var c := Cell.new()
	c.center = pos
	c.radius = r
	c.ash = true
	c.ash_t = 10.0
	c.age = 100.0
	c.dying = AREA_FADE
	c.persistent = true
	c.slot = slot
	c.seed_value = seed_f
	c.y = _ground(pos.x, pos.y)
	_slots[slot] = c
	_patches.append(c)
	_write_cell(c)

func _write_cell(c: Cell) -> void:
	if c.slot < 0:
		return
	var g := clampf(c.age / AREA_GROW, 0.0, 1.0)
	var kk := g * g * (3.0 - 2.0 * g)
	var out := 1.0
	if c.dying >= 0.0:
		out = 1.0 - clampf(c.dying / AREA_FADE, 0.0, 1.0)
	var rr := c.radius * (0.2 + 0.8 * kk)
	for t in CELL_TONGUES:
		var idx := c.slot * CELL_TONGUES + t
		if c.persistent or t >= c.tongues.size():
			_mm_flame.set_instance_transform(idx, Transform3D(Basis.IDENTITY.scaled(Vector3.ONE * 0.0001), Vector3(0.0, -500.0, 0.0)))
			continue
		var u := c.tongues[t]
		var s := u.z * (0.12 + 0.88 * kk) * out
		var pos := Vector3(c.center.x + u.x * rr, c.y + 0.1, c.center.y + u.y * rr)
		_mm_flame.set_instance_transform(idx, Transform3D(Basis.IDENTITY.scaled(Vector3.ONE * maxf(s, 0.0001)), pos))
	var ash_k := clampf(c.ash_t / 3.0, 0.0, 1.0) if c.ash_t >= 0.0 else 0.0
	var alpha := 0.85 if (c.ash or c.persistent) else 0.85 * (0.35 + 0.65 * out)
	var grow := 1.0 if c.persistent else clampf(kk * 1.05, 0.0, 1.0)
	var side := c.radius * 2.5
	_mm_scorch.set_instance_transform(c.slot, Transform3D(Basis.IDENTITY.scaled(Vector3(side, 1.0, side)), Vector3(c.center.x, c.y + 0.03, c.center.y)))
	_mm_scorch.set_instance_custom_data(c.slot, Color(grow, c.seed_value, ash_k, alpha))

## Ages the cells every frame and rewrites the ones that change (growing, fading, turning to ash) 15 times a second.
func _update_cells(dt: float) -> void:
	if _cells.is_empty():
		return
	for c_v in _cells:
		var c := c_v as Cell
		c.age += dt
		if c.dying >= 0.0:
			c.dying += dt
		if c.ash_t >= 0.0:
			c.ash_t += dt
		if c.ash and c.burn_time > 0.0 and c.age >= c.burn_time and c.dying < 0.0:
			_stop_cell(c)
	_cell_timer -= dt
	if _cell_timer > 0.0:
		return
	_cell_timer = 1.0 / 15.0
	var i := _cells.size() - 1
	while i >= 0:
		var c2 := _cells[i] as Cell
		_write_cell(c2)
		if c2.dying >= AREA_FADE:
			_cells.remove_at(i)
			if c2.ash:
				c2.persistent = true
				_patches.append(c2)
				_write_cell(c2)
			else:
				_release_cell(c2)
		i -= 1

func _prune_area() -> void:
	var keep: Array[Node3D] = []
	for a in _area:
		if is_instance_valid(a) and not a.is_queued_for_deletion():
			keep.append(a)
	_area = keep

# ============================================================================================ build steps

func build_steps(ctx: WorldCtx) -> Array[Callable]:
	_ctx = ctx
	var steps: Array[Callable] = []
	steps.append(_step_init)
	var fires := _fire_list(ctx.map.get("fires", []))
	# the MAX_PLUMES largest fires (camp, burn) get a tall smoke column
	fires.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return float(a["size"]) > float(b["size"]))
	var pl := 0
	for fd in fires:
		var fdd: Dictionary = fd
		if String(fdd["kind"]) != "torch" and pl < MAX_PLUMES:
			fdd["plume"] = true
			pl += 1
	var i := 0
	while i < fires.size():
		steps.append(_step_fires.bind(fires.slice(i, i + 4)))
		i += 4
	steps.append(_step_mist)
	steps.append(_step_embers)
	steps.append(_step_far_smoke)
	steps.append(_step_done)
	return steps

## Compatibility with the first World (one call, everything at once). New code uses build_steps(ctx) and runs the steps over several frames.
func build(fires: Array) -> void:
	var ctx := WorldCtx.new()
	ctx.map = {"fires": fires, "legacy": "changban", "weather": "clear"}
	ctx.theme = {"mist": 0.055, "fog": {"color": "#5c6b94"}, "sun": {"energy": 2.7}}
	ctx.half = Vector2(110.0, 85.0)
	for st in build_steps(ctx):
		st.call()

func _step_init() -> void:
	_off = OS.get_environment("WFX_OFF")
	var sun := _dict(_ctx.map, "sun")
	var tsun := _dict(_ctx.theme, "sun")
	var e := float(sun.get("energy", tsun.get("energy", 2.0)))
	_amb = clampf(e / 2.5, 0.3, 1.0)
	if _ctx.night:
		_amb = minf(_amb, 0.35)
	_flame_meshes()
	_puff()
	_sweep = 0.0

func _step_done() -> void:
	_built_at = _t

## Fires of the map block in one form: [{pos: Vector2, radius: float, kind: String}]. Accepts {pos:[x,z], radius, kind} and legacy [x, z].
func _fire_list(raw: Variant) -> Array:
	var out: Array = []
	if not raw is Array:
		return out
	for f in raw as Array:
		var d := {"pos": Vector2.ZERO, "radius": 2.5, "kind": "camp", "size": 2.3, "plume": false}
		if f is Dictionary:
			var fd := f as Dictionary
			var p: Variant = fd.get("pos", [0.0, 0.0])
			if p is Array and (p as Array).size() >= 2:
				d["pos"] = Vector2(float((p as Array)[0]), float((p as Array)[1]))
			elif p is Vector2:
				d["pos"] = p
			d["radius"] = float(fd.get("radius", 2.5))
			d["kind"] = String(fd.get("kind", "camp"))
		elif f is Array and (f as Array).size() >= 2:
			d["pos"] = Vector2(float((f as Array)[0]), float((f as Array)[1]))
		elif f is Vector2:
			d["pos"] = f
		else:
			continue
		var kd := String(d["kind"])
		var rd := float(d["radius"])
		d["size"] = 0.75 if kd == "torch" else (clampf(rd * 1.6, 3.5, 7.0) if kd == "burn" else 2.3)
		out.append(d)
	return out

func _step_fires(list: Array) -> void:
	if "fire" in _off:
		return
	for f in list:
		var d: Dictionary = f
		var p2: Vector2 = d["pos"]
		var pos := Vector3(p2.x, _ground(p2.x, p2.y), p2.y)
		var kind: String = d["kind"]
		var radius: float = d["radius"]
		var h: FireHandle
		match kind:
			"torch":
				h = _make_fire(0.75, 2, int(p2.x * 13.0 + p2.y * 7.0), true)
			"burn":
				h = _make_fire(clampf(radius * 1.6, 3.5, 7.0), 3, int(p2.x * 13.0 + p2.y * 7.0), true, bool(d["plume"]))
			_:
				h = _make_fire(2.3, 1, int(p2.x * 13.0 + p2.y * 7.0), true, bool(d["plume"]))
		h.position = pos
		add_child(h)

func _step_mist() -> void:
	if "mist" in _off:
		return
	var th := _ctx.theme
	var dens := 0.055
	var mist: Variant = th.get("mist", 0.055)
	var col_hex := ""
	if mist is Dictionary:
		var md := mist as Dictionary
		dens = float(md.get("density", 0.055))
		col_hex = String(md.get("color", ""))
	else:
		dens = float(mist)
	var fog := _dict(th, "fog")
	var fog_col := Color(String(fog.get("color", "#5c6b94")))
	var col := fog_col.lerp(Color.WHITE, 0.22)
	if col_hex != "":
		col = Color(col_hex)
	var fv := FogVolume.new()
	fv.name = "GroundMist"
	fv.size = Vector3(_ctx.half.x * 2.0 + 30.0, 6.0, _ctx.half.y * 2.0 + 30.0)
	fv.position = Vector3(0, 2.0, 0)
	var m := ShaderMaterial.new()
	m.shader = _shader(SHADER_MIST)
	m.set_shader_parameter("density", dens)
	m.set_shader_parameter("albedo_col", col)
	fv.material = m
	add_child(fv)

func _weather_name() -> String:
	var w: Variant = _ctx.map.get("weather", _ctx.theme.get("weather", "clear"))
	return String(w)

func _step_embers() -> void:
	if "embers" in _off:
		return
	var w := _weather_name()
	if w == "embers" or w == "ash":
		return  # WorldWeather draws its own field around the camera
	var e := ParticleProcessMaterial.new()
	e.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	e.emission_box_extents = Vector3(_ctx.half.x * 0.4 + 4.0, 1.2, _ctx.half.y * 0.4 + 4.0)
	e.direction = Vector3(1, 0.5, 0.3)
	e.spread = 40.0
	e.initial_velocity_min = 0.4
	e.initial_velocity_max = 1.5
	e.gravity = Vector3(0.25, 0.15, 0.1)
	e.turbulence_enabled = true
	e.turbulence_noise_strength = 1.4
	e.turbulence_noise_scale = 3.0
	e.scale_min = 0.3
	e.scale_max = 0.8
	e.color_ramp = _ramp([Color(2.2, 0.8, 0.2, 0), Color(2.2, 0.7, 0.12, 1), Color(1.4, 0.25, 0.03, 0)])
	var area := _ctx.half.x * _ctx.half.y * 4.0
	var amount := clampi(int(area / 53.0), 80, 420)
	var hx := _ctx.half.x * 0.5 + 10.0
	var hz := _ctx.half.y * 0.5 + 10.0
	var g := _particles(amount, 7.0, e, _spark_mesh(), AABB(Vector3(-hx, -5, -hz), Vector3(hx * 2.0, 22, hz * 2.0)), 7.0)
	g.name = "Embers"
	g.position = Vector3(0, 1.5, 0)
	add_child(g)

func _step_far_smoke() -> void:
	if "far" in _off:
		return
	var want: Variant = _ctx.map.get("far_smoke", false)
	var theme_id := String(_ctx.map.get("theme", ""))
	var legacy := String(_ctx.map.get("legacy", ""))
	var on := false
	var spots: Array[Vector3] = []
	if want is Array and (want as Array).size() > 0:
		on = true
		for p in want as Array:
			if p is Array and (p as Array).size() >= 2:
				var px := float((p as Array)[0])
				var pz := float((p as Array)[1])
				spots.append(Vector3(px, _ground(px, pz), pz))
	elif want is bool and want:
		on = true
	elif theme_id == "forest_fire" or theme_id == "river_night" or legacy == "changban":
		on = true
	if not on:
		return
	if spots.is_empty() and legacy == "changban":
		for lp in [[140.0, 230.0], [-210.0, 150.0], [260.0, -90.0], [-150.0, -260.0], [60.0, 340.0], [-320.0, -60.0]]:
			var la := lp as Array
			spots.append(Vector3(float(la[0]), _ground(float(la[0]), float(la[1])), float(la[1])))
	if spots.is_empty():
		var rng := RandomNumberGenerator.new()
		rng.seed = int(_ctx.map.get("seed", 7)) + 1234
		var reach := maxf(_ctx.half.x, _ctx.half.y)
		for i in 5:
			var ang := (float(i) + rng.randf_range(0.0, 0.7)) * TAU / 5.0
			var dist := reach * rng.randf_range(1.9, 3.2)
			var sx := cos(ang) * dist
			var sz := sin(ang) * dist
			spots.append(Vector3(sx, _ground(sx, sz), sz))
	for sp in spots:
		var s := ParticleProcessMaterial.new()
		s.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_SPHERE
		s.emission_sphere_radius = 6.0
		s.direction = Vector3(0, 1, 0)
		s.spread = 3.0
		s.initial_velocity_min = 5.5
		s.initial_velocity_max = 8.0
		s.gravity = Vector3(1.6, 0.0, 0.9)
		s.angle_min = -180.0
		s.angle_max = 180.0
		s.angular_velocity_min = -3.0
		s.angular_velocity_max = 3.0
		s.scale_min = 0.8
		s.scale_max = 1.3
		s.scale_curve = _curve([Vector2(0, 0.45), Vector2(0.6, 1.0), Vector2(1, 1.7)])
		s.color_ramp = _ramp([Color(0.05, 0.04, 0.035, 0.0), Color(0.06, 0.05, 0.045, 0.7), Color(0.09, 0.08, 0.085, 0.5), Color(0.14, 0.14, 0.16, 0.0)], [0.0, 0.08, 0.6, 1.0])
		var g := _particles(72, 22.0, s, _smoke_mesh(15.0, false), AABB(Vector3(-80, -5, -80), Vector3(200, 260, 200)), 22.0)
		g.name = "FarSmoke"
		g.position = sp
		g.fixed_fps = 30
		add_child(g)

# ============================================================================================ light budget

func _process(dt: float) -> void:
	_t += dt
	_update_cells(dt)
	_sweep -= dt
	if _sweep <= 0.0:
		_sweep = 0.5
		_sort_lights()

## Keeps the lights of the MAX_LIGHTS fires that matter most (nearest to the camera, bigger fires count as nearer) and switches off the rest.
func _sort_lights() -> void:
	if not is_inside_tree():
		return
	var cam := get_viewport().get_camera_3d()
	var cpos := cam.global_position if cam != null else Vector3.ZERO
	var scored: Array = []
	for n in get_tree().get_nodes_in_group(GROUP):
		var fb := n as FireBase
		if fb == null or fb.light == null:
			continue
		var d := fb.global_position.distance_to(cpos) / maxf(fb.weight, 0.2)
		scored.append([d, fb])
	scored.sort_custom(func(a: Array, b: Array) -> bool: return (a[0] as float) < (b[0] as float))
	for i in scored.size():
		var fb2 := (scored[i] as Array)[1] as FireBase
		fb2.allow_light = i < MAX_LIGHTS

# ============================================================================================ smoke handle

class SmokeHandle extends Node3D:
	var emitters: Array[GPUParticles3D] = []

	## Stops the emission; the puffs in the air finish and the handle frees itself after 9 s.
	func stop() -> void:
		for e in emitters:
			if is_instance_valid(e):
				e.emitting = false
		if is_inside_tree():
			get_tree().create_timer(9.0).timeout.connect(func() -> void:
				if is_instance_valid(self):
					queue_free())

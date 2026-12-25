class_name WorldWeather
extends Node3D
## World weather (owner: weather agent): rain, snow, ash, leaves, embers, fog. Contract: docs/MAP_KIT.md 5b.
##   setup(ctx, env, sun) once; set_weather(kind, instant) cross-fades in 6 s; follow(camera_pos) every frame.
## Every kind is one or two GPUParticles3D emitters in a box around the camera (so the cost does not depend on the map size), plus
## changes of light and fog that are blended by weight, plus the ground globals `world_wet` and `world_snow` (0..1, the part that the
## weather adds; the ground shader adds its own `ground.wet` / `ground.snow`): rain wets the ground in 12 s (dries in 45 s), snow whitens
## it in 20 s (melts in 90 s). Register the globals with
## WorldWeather.register_globals() before any material that uses them exists. GPU cost is about 0.3 ms (rain 2400 streaks, snow 3000 flakes).
## The environment values are captured at setup(): call rebase() after you change sun, fog or ambient values by hand.

const ASSET := "res://assets/world/"
const KINDS := ["rain", "snow", "ash", "leaves", "embers", "fog"]
const FADE_TIME := 6.0
const WET_UP := 12.0
const WET_DOWN := 45.0
const SNOW_UP := 20.0
const SNOW_DOWN := 90.0

## Light and fog change per kind at weight 1: sun and ambient energy, exterior fog density, volumetric fog density, sky brightness,
## saturation (all factors), the share of the sky that fog covers (sum), and a colour that the fog light moves towards (col, col_k).
const FX := {
	"rain": {"sun": 0.55, "fog": 1.8, "vol": 1.6, "amb": 0.8, "bg": 0.6, "sat": 0.85, "sky": 0.45, "col": Color(0.52, 0.58, 0.66), "col_k": 0.35},
	"snow": {"sun": 0.8, "fog": 1.6, "vol": 1.3, "amb": 1.0, "bg": 0.9, "sat": 0.8, "sky": 0.3, "col": Color(0.82, 0.88, 0.96), "col_k": 0.3},
	"ash": {"sun": 0.65, "fog": 1.5, "vol": 1.5, "amb": 0.85, "bg": 0.8, "sat": 0.85, "sky": 0.25, "col": Color(0.55, 0.28, 0.14), "col_k": 0.35},
	"leaves": {"sun": 1.0, "fog": 1.0, "vol": 1.0, "amb": 1.0, "bg": 1.0, "sat": 1.0, "sky": 0.0, "col": Color(0.8, 0.6, 0.4), "col_k": 0.0},
	"embers": {"sun": 0.95, "fog": 1.1, "vol": 1.1, "amb": 0.95, "bg": 1.0, "sat": 1.0, "sky": 0.0, "col": Color(0.7, 0.35, 0.18), "col_k": 0.1},
	"fog": {"sun": 0.8, "fog": 3.0, "vol": 2.5, "amb": 0.95, "bg": 0.9, "sat": 0.9, "sky": 0.65, "col": Color(0.7, 0.74, 0.8), "col_k": 0.4},
}

var kind := "clear"             ## the weather that is on (or fading in)

var _ctx: WorldCtx
var _env: Environment
var _sun: DirectionalLight3D
var _w := {}                    # kind -> weight 0..1
var _emit := {}                 # kind -> Array of GPUParticles3D
var _mats := {}                 # kind -> Array of ShaderMaterial
var _base := {"sun_e": 1.0, "fog_d": 0.001, "vol_d": 0.0016, "amb": 1.0, "bg": 1.0, "sat": 1.0, "sky": 0.0, "fog_c": Color(0.4, 0.45, 0.6)}   # environment values at setup (defaults before)
var _wet := 0.0
var _snow := 0.0
var _wind_timer := 0.0
var _follow_pos := Vector3.ZERO
var _env_dirty := true
var _sent_wet := -1.0
var _sent_snow := -1.0

## Weather wetness 0..1 (what `world_wet` holds), for code that cannot read the global (WorldWater): static, so no wiring is needed.
static var wet_now := 0.0
static var _registered := false

## Adds the global shader parameters `world_wet` and `world_snow` (float 0..1) once per process. Names that project.godot declares
## in [shader_globals] are left alone. No runtime read of globals (that call is editor only).
static func register_globals() -> void:
	if _registered:
		return
	_registered = true
	if not ProjectSettings.has_setting("shader_globals/world_wet"):
		RenderingServer.global_shader_parameter_add("world_wet", RenderingServer.GLOBAL_VAR_TYPE_FLOAT, 0.0)
	if not ProjectSettings.has_setting("shader_globals/world_snow"):
		RenderingServer.global_shader_parameter_add("world_snow", RenderingServer.GLOBAL_VAR_TYPE_FLOAT, 0.0)

func setup(ctx: WorldCtx, env: Environment, sun: DirectionalLight3D) -> void:
	_ctx = ctx
	_env = env
	_sun = sun
	register_globals()
	rebase()
	_wet = 0.0
	_snow = 0.0
	_send_globals()
	var k := String(ctx.map.get("weather", ctx.theme.get("weather", "clear")))
	set_weather(k, true)

## Reads sun energy, fog and ambient values from the environment again (call it after you changed them yourself).
func rebase() -> void:
	_base = {"sun_e": 1.0, "fog_d": 0.001, "vol_d": 0.0016, "amb": 1.0, "bg": 1.0, "sat": 1.0, "sky": 0.0, "fog_c": Color(0.4, 0.45, 0.6)}
	if _sun != null:
		_base["sun_e"] = _sun.light_energy
	if _env != null:
		_base["fog_d"] = _env.fog_density
		_base["vol_d"] = _env.volumetric_fog_density
		_base["amb"] = _env.ambient_light_energy
		_base["bg"] = _env.background_energy_multiplier
		_base["sat"] = _env.adjustment_saturation
		_base["sky"] = _env.fog_sky_affect
		_base["fog_c"] = _env.fog_light_color
	_env_dirty = true

## kinds: clear rain snow ash leaves embers fog. Cross-fades in 6 s (or at once when `instant`).
func set_weather(k: String, instant := false) -> void:
	var nm := k.strip_edges().to_lower()
	if nm == "none" or not KINDS.has(nm):
		nm = "clear"
	kind = nm
	if nm != "clear":
		_ensure(nm)
	for kk in KINDS:
		if instant:
			_set_weight(kk, 1.0 if kk == nm else 0.0)
	if instant:
		_wet = 1.0 if nm == "rain" else 0.0
		_snow = 1.0 if nm == "snow" else 0.0
		_send_globals()
		_refresh_wind()
		follow(_follow_pos)
		_apply_env()
		_env_dirty = false
	else:
		_env_dirty = true

## Called every frame with the camera position: the emitters move with it.
func follow(pos: Vector3) -> void:
	_follow_pos = pos
	if not is_inside_tree():
		return
	var g := 0.0
	if _ctx != null:
		g = _ctx.height(pos.x, pos.z)
	for k in KINDS:
		if float(_w.get(k, 0.0)) <= 0.001:
			continue
		for e in _emit.get(k, []) as Array:
			var em := e as GPUParticles3D
			if em != null:
				em.global_position = Vector3(pos.x, g + float(em.get_meta("dy", 0.0)), pos.z)

func _process(dt: float) -> void:
	var changed := false
	for k in KINDS:
		var tgt := 1.0 if k == kind else 0.0
		var w := float(_w.get(k, 0.0))
		if absf(w - tgt) > 0.0001:
			_set_weight(k, move_toward(w, tgt, dt / FADE_TIME))
			changed = true
	var wet_t := float(_w.get("rain", 0.0))
	var snow_t := float(_w.get("snow", 0.0))
	_wet = move_toward(_wet, wet_t, dt / (WET_UP if wet_t > _wet else WET_DOWN))
	_snow = move_toward(_snow, snow_t, dt / (SNOW_UP if snow_t > _snow else SNOW_DOWN))
	_send_globals()
	if changed or _env_dirty:
		_apply_env()
		_env_dirty = false
	_wind_timer -= dt
	if _wind_timer <= 0.0:
		_wind_timer = 0.5
		_refresh_wind()

# ------------------------------------------------------------------------------------------------ weights, environment

func _dict(d: Dictionary, key: String) -> Dictionary:
	var v: Variant = d.get(key, {})
	if v is Dictionary:
		return v as Dictionary
	return {}

func _set_weight(k: String, w: float) -> void:
	_w[k] = w
	var on := w > 0.01
	if on:
		_ensure(k)
	for e in _emit.get(k, []) as Array:
		var em := e as GPUParticles3D
		if em == null:
			continue
		if on and not em.visible:
			em.visible = true
			em.emitting = true
			em.restart()
			follow(_follow_pos)
		elif not on and em.visible:
			em.visible = false
			em.emitting = false
		em.amount_ratio = clampf(w, 0.02, 1.0)
	for m in _mats.get(k, []) as Array:
		(m as ShaderMaterial).set_shader_parameter("fade", w)

func _apply_env() -> void:
	if _env == null and _sun == null:
		return
	var sun := 1.0
	var fog := 1.0
	var vol := 1.0
	var amb := 1.0
	var bg := 1.0
	var sat := 1.0
	var sky := 0.0
	var col: Color = _base["fog_c"]
	for k in KINDS:
		var w := float(_w.get(k, 0.0))
		if w <= 0.001:
			continue
		var f: Dictionary = FX[k]
		sun *= lerpf(1.0, float(f["sun"]), w)
		fog *= lerpf(1.0, float(f["fog"]), w)
		vol *= lerpf(1.0, float(f["vol"]), w)
		amb *= lerpf(1.0, float(f["amb"]), w)
		bg *= lerpf(1.0, float(f["bg"]), w)
		sat *= lerpf(1.0, float(f["sat"]), w)
		sky += float(f["sky"]) * w
		col = col.lerp(f["col"] as Color, float(f["col_k"]) * w)
	if _sun != null:
		_sun.light_energy = float(_base["sun_e"]) * sun
	if _env != null:
		_env.fog_density = float(_base["fog_d"]) * fog
		_env.volumetric_fog_density = float(_base["vol_d"]) * vol
		_env.ambient_light_energy = float(_base["amb"]) * amb
		_env.background_energy_multiplier = float(_base["bg"]) * bg
		_env.adjustment_saturation = float(_base["sat"]) * sat
		_env.fog_sky_affect = clampf(float(_base["sky"]) + sky, 0.0, 0.9)
		_env.fog_light_color = col

func _send_globals() -> void:
	wet_now = _wet
	if absf(_wet - _sent_wet) > 0.0005:
		_sent_wet = _wet
		RenderingServer.global_shader_parameter_set("world_wet", _wet)
	if absf(_snow - _sent_snow) > 0.0005:
		_sent_snow = _snow
		RenderingServer.global_shader_parameter_set("world_snow", _snow)

# ------------------------------------------------------------------------------------------------ wind

func _wind3() -> Vector3:
	return World.wind()

func _rain_axis(wind: Vector3) -> Vector3:
	return Vector3(wind.x * 0.9, -25.0, wind.z * 0.9).normalized()

## Brightness of unshaded particles: dark at night so that rain and snow do not glow.
func _lum() -> float:
	var l := clampf(float(_base.get("sun_e", 1.0)) / 2.5, 0.3, 1.0)
	if _ctx != null and _ctx.night:
		l = minf(l, 0.35)
	return l

func _refresh_wind() -> void:
	var wind := _wind3()
	if _emit.has("rain"):
		var axis := _rain_axis(wind)
		for m in _mats.get("rain", []) as Array:
			(m as ShaderMaterial).set_shader_parameter("axis", axis)
		var list := _emit["rain"] as Array
		if not list.is_empty():
			var pm := (list[0] as GPUParticles3D).process_material as ParticleProcessMaterial
			pm.direction = axis
	if _emit.has("leaves"):
		var pm2 := ((_emit["leaves"] as Array)[0] as GPUParticles3D).process_material as ParticleProcessMaterial
		pm2.direction = Vector3(wind.x, -0.15, wind.z).normalized()
		pm2.gravity = Vector3(wind.x * 0.15, -0.9, wind.z * 0.15)
	if _emit.has("snow"):
		var pm3 := ((_emit["snow"] as Array)[0] as GPUParticles3D).process_material as ParticleProcessMaterial
		pm3.gravity = Vector3(wind.x * 0.12, -0.05, wind.z * 0.12)
	if _emit.has("ash"):
		var pm4 := ((_emit["ash"] as Array)[0] as GPUParticles3D).process_material as ParticleProcessMaterial
		pm4.gravity = Vector3(wind.x * 0.2, 0.02, wind.z * 0.2)

# ------------------------------------------------------------------------------------------------ emitters

func _ensure(k: String) -> void:
	if _emit.has(k):
		return
	var list: Array = []
	var mats: Array = []
	match k:
		"rain":
			list = _build_rain(mats)
		"snow":
			list = _build_flakes(mats, false)
		"ash":
			list = _build_flakes(mats, true)
		"leaves":
			list = _build_leaves(mats)
		"embers":
			list = _build_embers()
	_emit[k] = list
	_mats[k] = mats
	for e in list:
		var em := e as GPUParticles3D
		em.visible = false
		em.emitting = false
		add_child(em)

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

func _emitter(amount: int, life: float, pm: ParticleProcessMaterial, mesh: Mesh, aabb: AABB, dy: float) -> GPUParticles3D:
	var g := GPUParticles3D.new()
	g.amount = amount
	g.lifetime = life
	g.preprocess = life
	g.process_material = pm
	g.draw_pass_1 = mesh
	g.local_coords = false
	g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	g.visibility_aabb = aabb
	g.set_meta("dy", dy)
	return g

func _shader_mat(path: String) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = load(path) as Shader
	return m

func _build_rain(mats: Array) -> Array:
	var wind := _wind3()
	var axis := _rain_axis(wind)
	var lum := _lum()
	# streaks
	var sm := _shader_mat("res://shaders/world_rain.gdshader")
	sm.set_shader_parameter("mode", 0)
	sm.set_shader_parameter("axis", axis)
	sm.set_shader_parameter("tint", Color(0.72, 0.8, 0.92) * lum)
	sm.set_shader_parameter("alpha", 0.55)
	var q := QuadMesh.new()
	q.size = Vector2(0.02, 0.9)
	q.material = sm
	var pm := ParticleProcessMaterial.new()
	pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	pm.emission_box_extents = Vector3(15.0, 0.3, 15.0)
	pm.direction = axis
	pm.spread = 1.2
	pm.initial_velocity_min = 22.0
	pm.initial_velocity_max = 27.0
	pm.gravity = Vector3.ZERO
	pm.scale_min = 0.85
	pm.scale_max = 1.3
	pm.color_initial_ramp = _ramp([Color(1, 1, 1, 0.45), Color(1, 1, 1, 1.0)])
	pm.color_ramp = _ramp([Color(1, 1, 1, 0.0), Color(1, 1, 1, 1.0), Color(1, 1, 1, 1.0), Color(1, 1, 1, 0.0)], [0.0, 0.12, 0.9, 1.0])
	var drops := _emitter(2400, 0.62, pm, q, AABB(Vector3(-18, -17, -18), Vector3(36, 22, 36)), 12.0)
	drops.name = "RainDrops"
	drops.fixed_fps = 0
	mats.append(sm)
	# splashes on the ground
	var sp := _shader_mat("res://shaders/world_rain.gdshader")
	sp.set_shader_parameter("mode", 1)
	sp.set_shader_parameter("tint", Color(0.8, 0.86, 0.95) * lum)
	sp.set_shader_parameter("alpha", 0.5)
	sp.set_shader_parameter("range", Vector4(1.5, 3.5, 10.0, 15.0))
	var sq := QuadMesh.new()
	sq.size = Vector2(0.34, 0.34)
	sq.material = sp
	var pm2 := ParticleProcessMaterial.new()
	pm2.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	pm2.emission_box_extents = Vector3(15.0, 0.02, 15.0)
	pm2.direction = Vector3(0, 1, 0)
	pm2.spread = 0.0
	pm2.initial_velocity_min = 0.0
	pm2.initial_velocity_max = 0.0
	pm2.gravity = Vector3.ZERO
	pm2.scale_curve = _curve([Vector2(0, 0.45), Vector2(1, 1.6)])
	pm2.color_ramp = _ramp([Color(1, 1, 1, 0.0), Color(1, 1, 1, 0.9), Color(1, 1, 1, 0.0)], [0.0, 0.15, 1.0])
	var splash := _emitter(500, 0.4, pm2, sq, AABB(Vector3(-18, -1, -18), Vector3(36, 3, 36)), 0.08)
	splash.name = "RainSplash"
	splash.fixed_fps = 0
	mats.append(sp)
	return [drops, splash]

## Snow (soft round flakes, slow, swirling) or ash (ragged dark chips that flip, drifting, with a warm tint).
func _build_flakes(mats: Array, ash: bool) -> Array:
	var wind := _wind3()
	var lum := _lum()
	var sm := _shader_mat("res://shaders/world_snow.gdshader")
	sm.set_shader_parameter("shape", 1.0 if ash else 0.0)
	sm.set_shader_parameter("flutter", 1.0 if ash else 0.0)
	sm.set_shader_parameter("tint", Color(1, 1, 1) * (lum if ash else (0.55 + 0.45 * lum)))
	sm.set_shader_parameter("alpha", 0.95 if ash else 0.9)
	var q := QuadMesh.new()
	q.size = Vector2(0.14, 0.14) if ash else Vector2(0.09, 0.09)
	q.material = sm
	var pm := ParticleProcessMaterial.new()
	pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	pm.turbulence_enabled = true
	pm.scale_min = 0.6
	pm.scale_max = 1.5
	if ash:
		pm.emission_box_extents = Vector3(18.0, 5.0, 18.0)
		pm.direction = Vector3(0.3, -0.2, 0.1).normalized()
		pm.spread = 60.0
		pm.initial_velocity_min = 0.3
		pm.initial_velocity_max = 0.9
		pm.gravity = Vector3(wind.x * 0.2, 0.02, wind.z * 0.2)
		pm.turbulence_noise_strength = 1.2
		pm.turbulence_noise_scale = 2.2
		pm.color_initial_ramp = _ramp([Color(0.07, 0.065, 0.06, 1), Color(0.2, 0.17, 0.15, 1), Color(0.42, 0.22, 0.1, 1)], [0.0, 0.6, 1.0])
		pm.color_ramp = _ramp([Color(1, 1, 1, 0.0), Color(1, 1, 1, 1.0), Color(1, 1, 1, 1.0), Color(1, 1, 1, 0.0)], [0.0, 0.06, 0.9, 1.0])
		var g := _emitter(1800, 10.0, pm, q, AABB(Vector3(-24, -14, -24), Vector3(48, 28, 48)), 8.0)
		g.name = "AshFlakes"
		mats.append(sm)
		return [g]
	pm.emission_box_extents = Vector3(16.0, 0.5, 16.0)
	pm.direction = Vector3(0, -1, 0)
	pm.spread = 25.0
	pm.initial_velocity_min = 0.8
	pm.initial_velocity_max = 1.6
	pm.gravity = Vector3(wind.x * 0.12, -0.05, wind.z * 0.12)
	pm.turbulence_noise_strength = 0.7
	pm.turbulence_noise_scale = 2.5
	pm.color_initial_ramp = _ramp([Color(0.85, 0.85, 0.85, 1), Color(1, 1, 1, 1)])
	pm.color_ramp = _ramp([Color(1, 1, 1, 0.0), Color(1, 1, 1, 1.0), Color(1, 1, 1, 1.0), Color(1, 1, 1, 0.0)], [0.0, 0.05, 0.9, 1.0])
	var s := _emitter(3000, 9.0, pm, q, AABB(Vector3(-22, -14, -22), Vector3(44, 28, 44)), 12.0)
	s.name = "SnowFlakes"
	mats.append(sm)
	return [s]

## A leaf: 6 rows of two vertices, UV.x along the leaf, UV.y across.
func _leaf_mesh() -> ArrayMesh:
	var v := PackedVector3Array()
	var n := PackedVector3Array()
	var uv := PackedVector2Array()
	var col := PackedColorArray()
	var idx := PackedInt32Array()
	var length := 0.17
	var width := 0.075
	var rows := 6
	for i in rows + 1:
		var t := float(i) / rows
		var hw := width * sin(PI * pow(t, 0.75)) + 0.002
		v.append(Vector3((t - 0.5) * length, -hw, 0.0))
		v.append(Vector3((t - 0.5) * length, hw, 0.0))
		n.append(Vector3(0, 0, 1))
		n.append(Vector3(0, 0, 1))
		uv.append(Vector2(t, 0.0))
		uv.append(Vector2(t, 1.0))
		col.append(Color.WHITE)
		col.append(Color.WHITE)
	for i in rows:
		var a := i * 2
		idx.append_array(PackedInt32Array([a, a + 1, a + 2, a + 1, a + 3, a + 2]))
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = v
	arr[Mesh.ARRAY_NORMAL] = n
	arr[Mesh.ARRAY_TEX_UV] = uv
	arr[Mesh.ARRAY_COLOR] = col
	arr[Mesh.ARRAY_INDEX] = idx
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	return m

func _build_leaves(mats: Array) -> Array:
	var wind := _wind3()
	var sm := _shader_mat("res://shaders/world_leaf.gdshader")
	var mesh := _leaf_mesh()
	mesh.surface_set_material(0, sm)
	var pm := ParticleProcessMaterial.new()
	pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	pm.emission_box_extents = Vector3(22.0, 4.0, 22.0)
	pm.direction = Vector3(wind.x, -0.15, wind.z).normalized()
	pm.spread = 35.0
	pm.initial_velocity_min = 1.2
	pm.initial_velocity_max = 3.0
	pm.gravity = Vector3(wind.x * 0.15, -0.9, wind.z * 0.15)
	pm.damping_min = 0.25
	pm.damping_max = 0.5
	pm.turbulence_enabled = true
	pm.turbulence_noise_strength = 1.3
	pm.turbulence_noise_scale = 1.8
	pm.scale_min = 0.8
	pm.scale_max = 1.4
	# red, gold, brown: three hard steps, each particle takes one
	var gr := Gradient.new()
	gr.interpolation_mode = Gradient.GRADIENT_INTERPOLATE_CONSTANT
	gr.colors = PackedColorArray([Color(0.62, 0.1, 0.05, 1), Color(0.85, 0.6, 0.1, 1), Color(0.42, 0.24, 0.09, 1)])
	gr.offsets = PackedFloat32Array([0.0, 0.34, 0.67])
	var gt := GradientTexture1D.new()
	gt.gradient = gr
	pm.color_initial_ramp = gt
	pm.color_ramp = _ramp([Color(1, 1, 1, 0.0), Color(1, 1, 1, 1.0), Color(1, 1, 1, 1.0), Color(1, 1, 1, 0.0)], [0.0, 0.06, 0.92, 1.0])
	var g := _emitter(650, 7.0, pm, mesh, AABB(Vector3(-28, -12, -28), Vector3(56, 24, 56)), 5.0)
	g.name = "Leaves"
	mats.append(sm)
	return [g]

func _build_embers() -> Array:
	var wind := _wind3()
	var q := QuadMesh.new()
	q.size = Vector2(0.05, 0.05)
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	m.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	m.vertex_color_use_as_albedo = true
	m.albedo_texture = World.soft_dot()
	m.disable_fog = true
	q.material = m
	var pm := ParticleProcessMaterial.new()
	pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	pm.emission_box_extents = Vector3(17.0, 0.6, 17.0)
	pm.direction = Vector3(0.2, 1.0, 0.1).normalized()
	pm.spread = 35.0
	pm.initial_velocity_min = 0.5
	pm.initial_velocity_max = 2.0
	pm.gravity = Vector3(wind.x * 0.1, 0.45, wind.z * 0.1)
	pm.turbulence_enabled = true
	pm.turbulence_noise_strength = 1.4
	pm.turbulence_noise_scale = 3.0
	pm.scale_min = 0.4
	pm.scale_max = 1.1
	pm.color_ramp = _ramp([Color(2.2, 0.8, 0.2, 0.0), Color(2.2, 0.7, 0.12, 1.0), Color(1.4, 0.25, 0.03, 0.0)])
	var g := _emitter(600, 6.0, pm, q, AABB(Vector3(-22, -3, -22), Vector3(44, 22, 44)), 0.4)
	g.name = "Embers"
	return [g]

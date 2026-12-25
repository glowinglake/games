class_name World
extends Node3D
## The battlefield (owner: world-core). Turns the `map` block of a campaign into the 3D world: HDRI sky and sun, fog, grade, ground with splat maps,
## terrain with hills, ridges, cliffs and water carved in, structures from the kits, scatter, far scenery, water, weather, fires, flags.
## Build in slices so that loading does not freeze:   var w := World.new(); w.begin_build(map, campaign_id); while w.build_step() < 1.0: ...; add_child(w).
## World.setup(map) builds everything at once (tools, tests) and emits ready_built.
## Director events: open_gate close_gate set_base_owner start_fire stop_fire set_weather set_look break_wall ignite extinguish raise_wall; height_at(x, z).
## Contract with the modules (they are plain classes written by the weather and flora agents, called through build_steps(ctx)): docs/reports/world_core.md.

signal ready_built

const ASSET := "res://assets/world/"
const BUDGET_US := 10000   ## one build_step call: about 10 ms (the loading screen only draws a bar); 6 ms made guandu load for 9.8 s
const HDRI_FALLBACK := "plains"
## Static batching of anonymous small pieces (tents, carts, barrels, haystacks...): meshes of one material in one 48 m cell become one mesh.
const MERGE_CELL := 48.0
## Meshes shorter than this cast no shadow (a barrel, an arrow bundle) and are not worth a shadow draw call.
const SMALL_MESH := 1.1
const MOD_FLORA := "res://scripts/world/world_flora.gd"
const MOD_WATER := "res://scripts/world/world_water.gd"
const MOD_WEATHER := "res://scripts/world/world_weather.gd"
## Dark looks are lifted: sun energy at or above BRIGHT_ENERGY stays as the author wrote it, below it the light is raised (night "like a film").
const BRIGHT_ENERGY := 1.6
## Banners fade out when they come within this many metres of the camera (they must never hide the hero).
const BANNER_NEAR := 7.0
## Fog: density up to FOG_KNEE is used as is, what lies above counts FOG_ABOVE times (authors wrote 0.012 for "thick": that clouds even the hero).
const FOG_KNEE := 0.0025
const FOG_ABOVE := 0.2
const VOL_MAX := 0.003
## Cost levers (GPU budget 5 ms for the world at 1440p; not measured yet, see docs/reports/world_core.md): volumetric fog reaches this far, the sun has two shadow
## cascades (split at SHADOW_SPLIT of SHADOW_DIST), screen space reflections march this many steps.
const VOL_LENGTH := 56.0
const SHADOW_DIST := 70.0
const SHADOW_SPLIT := 0.26   ## the first cascade reaches 18 m: soldiers near the camera keep sharp shadows
const SSR_STEPS := 16
const MERGE_TYPES := ["tent", "tent_big", "tent_round", "haystack", "cart", "wagon", "barricade", "barrel", "crate", "log", "stump", "arrows", "spears", "shields", "corpses_pile"]

static var merge_static := true   ## proved by tests/world_merge_sim.gd (gdsim) only, not yet seen in the engine; env WORLD_DBG=nomerge switches it off

static var _themes := {}
static var _luts := {}
static var _wind_t := 0.0
static var _wind_base := Vector3(3.4, 0.25, 2.1)

var ctx: WorldCtx
var env: Environment
var sun: DirectionalLight3D
var terrain: WorldTerrain
var fx: WorldFx
## The three modules of the other agents are loaded by path and called by name: a missing, late or broken module costs its picture, never the map.
var flora: Node3D
var water: Node3D
var weather: Node3D
var ground_mat: ShaderMaterial
var built := false

var _queue: Array[Callable] = []
var _total := 0
var _done := 0
var _map := {}
var _campaign_id := ""
var _theme := {}
var _root: Node3D
var _focus: Node3D
var _we: WorldEnvironment
var _lut_imgs: Array[Image] = []
var _lut_key := ""
var _lut_n := 32
var _builder: WorldObstacles.Builder
var _plan := {}
var _grade := {}
var _tween: Tween
var _bases := {}               ## base id -> WorldPiece (flag)
var _hdri_sun := Vector3(0.6, 0.03, -0.79)
var _t := 0.0
var _decks: MeshInstance3D
var _look := {}
var _pending_weather := ""
var _raw_energy := 2.7
var _amb_base := 1.0
var _exp_base := 0.9
var _base_contrast := 1.06
var _base_sat := 1.08
var _base_exp := 0.9
var _base_bg_energy := 0.7
var _base_fog_dens := 0.001
var _base_fog_col := Color(0.36, 0.42, 0.58)
var _base_vol_dens := 0.0016
var _base_vol_albedo := Color(0.78, 0.76, 0.80)
var _profile := OS.get_environment("WORLD_PROFILE") != ""

const COLOR_STYLES := {
	"vivid": {"sat": 1.24, "con": 1.07, "exp": 1.08, "fog": 0.72, "vol": 0.62, "bg": 1.18, "clean": 0.35},
	"balanced": {"sat": 1.14, "con": 1.03, "exp": 1.04, "fog": 0.85, "vol": 0.80, "bg": 1.08, "clean": 0.18},
	"classic": {"sat": 1.00, "con": 1.00, "exp": 1.00, "fog": 1.00, "vol": 1.00, "bg": 1.00, "clean": 0.00},
}

# ================================================================================================ static helpers

static func soft_dot() -> GradientTexture2D:
	var g := Gradient.new()
	g.colors = PackedColorArray([Color(1, 1, 1, 1), Color(1, 1, 1, 0.35), Color(1, 1, 1, 0)])
	g.offsets = PackedFloat32Array([0.0, 0.45, 1.0])
	var t := GradientTexture2D.new()
	t.gradient = g
	t.fill = GradientTexture2D.FILL_RADIAL
	t.fill_from = Vector2(0.5, 0.5)
	t.fill_to = Vector2(0.5, 0.0)
	return t

## World wind in m/s, with slow gusts. Cloth, cloaks, and grass all use it.
static func wind() -> Vector3:
	var g := 0.75 + 0.35 * sin(_wind_t * 0.43) + 0.25 * sin(_wind_t * 0.91 + 1.0)
	return _wind_base * maxf(g, 0.2)

static func update_wind(dt: float) -> void:
	_wind_t += dt
	var w := wind()
	RenderingServer.global_shader_parameter_set("wind_field", Vector4(w.x, w.y, w.z, _wind_t))

## Sets the base wind (Director weather action): dir = direction it blows to, speed 0..1.5 (0.8 is the old Changban breeze).
static func set_wind(dir: Vector2, speed: float) -> void:
	var d := dir.normalized() if dir.length() > 0.001 else Vector2(0.85, 0.52)
	var s := maxf(speed, 0.05) * 5.0
	_wind_base = Vector3(d.x * s, 0.07 * s, d.y * s)

static func themes() -> Dictionary:
	if _themes.is_empty():
		var f := FileAccess.open(ASSET + "themes.json", FileAccess.READ)
		if f != null:
			var v: Variant = JSON.parse_string(f.get_as_text())
			if v is Dictionary:
				_themes = v
	return _themes

## themes.json entry of map.theme with map.sun / fog / grass / ground / sky / weather merged over it (field by field).
static func merged_theme(map: Dictionary) -> Dictionary:
	var all := themes()
	var base: Variant = all.get(str(map.get("theme", "plains")), all.get("plains", {}))
	var th: Dictionary = (base as Dictionary).duplicate(true)
	for k in ["sun", "fog", "grass", "ground"]:
		var mv: Variant = map.get(k, null)
		if mv is Dictionary:
			var d: Dictionary = th.get(k, {})
			d.merge(mv as Dictionary, true)
			th[k] = d
	if map.has("time") and (not map.has("sun") or not map.has("fog")):
		var pre := _time_preset(str(map["time"]))
		for k in ["sun", "fog"]:
			if not map.has(k) and pre.has(k):
				var d2: Dictionary = th.get(k, {})
				d2.merge(pre[k] as Dictionary, true)
				th[k] = d2
	if map.has("sky"):
		th["sky"] = map["sky"]
	if map.has("weather"):
		th["weather"] = map["weather"]
	return th

static func _hex(s: Variant, fallback: Color) -> Color:
	if s is String and (s as String) != "":
		return Color(s as String)
	return fallback

static func _arr_color(a: Variant, fallback: Color) -> Color:
	if a is Array and (a as Array).size() >= 3:
		return Color(float((a as Array)[0]), float((a as Array)[1]), float((a as Array)[2]))
	return fallback

static func _load_json(path: String) -> Dictionary:
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		return {}
	var v: Variant = JSON.parse_string(f.get_as_text())
	return v if v is Dictionary else {}

static func _tex(path: String) -> Texture2D:
	if ResourceLoader.exists(path):
		return load(path) as Texture2D
	return null

# ================================================================================================ build driver

func begin_build(map: Dictionary, campaign_id := "") -> void:
	_map = map
	_campaign_id = campaign_id
	_queue.clear()
	_total = 0
	_done = 0
	built = false
	_add_steps([_s_init, _s_terrain_begin, _s_sky, _s_env, _s_lut, _s_lut, _s_lut, _s_lut, _s_lut, _s_lut, _s_lut_done, _s_terrain_grid, _s_terrain_mesh_begin, _s_terrain_mesh,
		_s_ground, _s_plan_begin, _s_plan, _s_pieces_queue, _s_modules, _s_finish])

## Runs about 6 ms of work. Returns the progress 0..1 (1 when everything is built).
func build_step() -> float:
	if built:
		return 1.0
	var t0 := Time.get_ticks_usec()
	while not _queue.is_empty():
		var c: Callable = _queue.pop_front()
		var ts := Time.get_ticks_usec()
		c.call()
		if _profile and Time.get_ticks_usec() - ts > 30000:
			print("WORLD slow step %s %.0f ms" % [c.get_method(), float(Time.get_ticks_usec() - ts) / 1000.0])
		_done += 1
		if Time.get_ticks_usec() - t0 > BUDGET_US:
			break
	if _queue.is_empty() and not built:
		built = true
		ready_built.emit()
		return 1.0
	return clampf(float(_done) / float(maxi(_total, 1)), 0.0, 0.99)

## Builds everything at once (tools and tests). The world should be in the tree first or not, both work.
func setup(map: Dictionary, campaign_id := "") -> void:
	begin_build(map, campaign_id)
	while build_step() < 1.0:
		pass

func _add_steps(list: Array) -> void:
	var cs: Array[Callable] = []
	for c in list:
		cs.append(c as Callable)
	cs.append_array(_queue)
	_queue = cs
	_total += list.size()

func _again(c: Callable) -> void:
	_queue.push_front(c)
	_total += 1

# ================================================================================================ steps: setup

func _s_init() -> void:
	if not is_in_group("world"):
		add_to_group("world")
	_theme = merged_theme(_map)
	ctx = WorldCtx.new()
	# shallow water gets a level at ankle depth so that wading looks right at the flat walking plane (y = 0)
	var m := _map.duplicate(true)
	var wl: Variant = m.get("water", [])
	if wl is Array:
		for w in wl as Array:
			if w is Dictionary:
				var wd: Dictionary = w
				if (bool(wd.get("shallow", false)) or str(wd.get("kind", "")) == "marsh") and not wd.has("level"):
					wd["level"] = WorldTerrain.SHALLOW_LEVEL
	ctx.map = m
	ctx.theme = _theme
	var size: Array = m.get("size", [200, 160])
	ctx.half = Vector2(float(size[0]) * 0.5, float(size[1]) * 0.5)
	ctx.rng.seed = int(m.get("seed", 1))
	var tm := str(m.get("time", "")).to_lower()
	ctx.night = tm.contains("night") or str(m.get("theme", "")) == "river_night"
	_root = Node3D.new()
	_root.name = "Structures"
	add_child(_root)
	ctx.root = _root
	_focus = Node3D.new()
	_focus.name = "Focus"
	add_child(_focus)
	fx = WorldFx.new()
	fx.name = "Fx"
	add_child(fx)
	ctx.fx = fx
	if not ctx.night:
		var sunv: Variant = _theme.get("sun", {})
		if sunv is Dictionary and float((sunv as Dictionary).get("energy", 2.0)) < 0.6:
			ctx.night = true

func _s_terrain_begin() -> void:
	terrain = WorldTerrain.new()
	terrain.configure(ctx.map, _theme)
	ctx.terrain = terrain
	terrain.begin()

func _s_terrain_grid() -> void:
	if not terrain.step(5000):
		_again(_s_terrain_grid)

func _s_terrain_mesh_begin() -> void:
	terrain.begin_mesh()

func _s_terrain_mesh() -> void:
	if not terrain.mesh_step(5000):
		_again(_s_terrain_mesh)
		return
	var g := MeshInstance3D.new()
	g.name = "Ground"
	g.mesh = terrain.mesh()
	g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(g)
	g.set_meta("ground", true)

# ---- sky, light, environment ----------------------------------------------------------------------

func _s_sky() -> void:
	var sky_id := str(_theme.get("sky", HDRI_FALLBACK))
	if not ResourceLoader.exists(ASSET + "hdri/" + sky_id + ".hdr"):
		sky_id = HDRI_FALLBACK
	var js := _load_json(ASSET + "hdri/" + sky_id + ".json")
	var sd: Variant = js.get("sun_dir", [0.6112, 0.0353, -0.7907])
	if sd is Array and (sd as Array).size() >= 3:
		_hdri_sun = Vector3(float((sd as Array)[0]), float((sd as Array)[1]), float((sd as Array)[2]))
	var psm := PanoramaSkyMaterial.new()
	psm.panorama = load(ASSET + "hdri/" + sky_id + ".hdr")
	var sky := Sky.new()
	sky.sky_material = psm
	sky.radiance_size = Sky.RADIANCE_SIZE_256
	env = Environment.new()
	env.sky = sky
	_we = WorldEnvironment.new()
	_we.environment = env
	add_child(_we)

func _s_env() -> void:
	var sunc: Dictionary = _theme.get("sun", {})
	var elev := float(sunc.get("elev", 13.0))
	var azim := float(sunc.get("azim", -35.0))
	var az := deg_to_rad(azim)
	var energy := float(sunc.get("energy", 2.7))
	var sun_col := _hex(sunc.get("color", ""), Color(1.0, 0.78, 0.58))
	_raw_energy = energy
	# turn the HDRI so that its glow sits where the sun is
	var have := atan2(_hdri_sun.x, _hdri_sun.z)
	env.sky_rotation = Vector3(0.0, az - have, 0.0)
	env.background_mode = Environment.BG_SKY
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	_amb_base = float(_theme.get("ambient", 1.0))
	_exp_base = float(_theme.get("exposure", 0.9))
	var amb := _ambient_for(energy, sun_col)
	env.ambient_light_energy = float(amb["energy"])
	env.ambient_light_sky_contribution = float(amb["sky"])
	env.ambient_light_color = amb["color"] as Color
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.tonemap_exposure = float(amb["exposure"])
	env.background_energy_multiplier = float(_theme.get("bg_energy", 0.7))
	env.tonemap_white = 6.0
	env.ssao_enabled = true
	env.ssao_radius = 1.6
	env.ssao_intensity = 2.2
	env.ssao_power = 1.6
	env.ssao_light_affect = 0.4
	env.ssr_enabled = true
	env.ssr_max_steps = SSR_STEPS
	env.ssr_fade_in = 0.1
	env.ssr_fade_out = 2.0
	env.ssr_depth_tolerance = 0.3
	env.glow_enabled = true
	env.glow_intensity = 0.7
	env.glow_strength = 1.0
	env.glow_bloom = 0.0
	env.glow_hdr_threshold = 1.1
	env.glow_hdr_scale = 2.0
	var fog: Dictionary = _theme.get("fog", {})
	var th_fog: Dictionary = (themes().get(str(_map.get("theme", "plains")), {}) as Dictionary).get("fog", {})
	var dens_in := float(fog.get("density", 0.001))
	var th_dens := maxf(float(th_fog.get("density", dens_in)), 0.00001)
	var dens := fog_density_eff(dens_in)
	var fcol := _hex(fog.get("color", ""), Color(0.36, 0.42, 0.58))
	var valb := _hex(fog.get("vol_albedo", ""), Color(0.78, 0.76, 0.80))
	# only thick warm fog is tamed (yiling); a light dusk haze (wuzhang) keeps its colour
	var warm := dens_in >= 0.004 and (is_warm_fog(fcol) or is_warm_fog(valb))
	if warm:
		fcol = _tame_warm(fcol)
		valb = _tame_warm(valb)
	env.fog_enabled = true
	env.fog_mode = Environment.FOG_MODE_EXPONENTIAL
	env.fog_density = dens
	env.fog_light_color = fcol
	env.fog_light_energy = 1.0
	env.fog_sun_scatter = 0.0
	env.fog_aerial_perspective = float(fog.get("aerial", 0.2))
	env.fog_sky_affect = 0.0
	var vol := float(fog.get("vol_density", 0.0016))
	if (_map.get("fog", {}) as Dictionary).has("density") and not (_map.get("fog", {}) as Dictionary).has("vol_density"):
		vol = vol * sqrt(clampf(dens_in / th_dens, 0.4, 16.0))
	if warm:
		vol *= 0.6
	vol = clampf(vol, 0.0004, VOL_MAX)
	var dbg := OS.get_environment("WORLD_DBG")
	env.volumetric_fog_enabled = not dbg.contains("novol")
	if dbg.contains("nofog"):
		env.fog_enabled = false
	env.volumetric_fog_density = vol
	env.volumetric_fog_albedo = valb
	# thick fog is lit by a dim sky and would turn dark: let it glow in the fog colour so that it veils the distance instead of blacking it out
	var glow := smoothstep(0.0015, VOL_MAX, vol)
	env.volumetric_fog_emission = fcol
	env.volumetric_fog_emission_energy = 0.7 * glow
	env.volumetric_fog_anisotropy = 0.65
	env.volumetric_fog_length = VOL_LENGTH
	env.volumetric_fog_sky_affect = 0.0
	_grade = _theme.get("grade", {})
	env.adjustment_enabled = true
	# thick grey mist (hulao_gate, tong_gate) flattens everything: a little more contrast and colour, and a warmer sun
	var grey_mist := dens_in >= 0.008 and fcol.s < 0.15
	_base_contrast = 1.06 + (0.04 if grey_mist else 0.0)
	_base_sat = float(_grade.get("saturation", 1.08)) * (1.12 if grey_mist else 1.0)
	_base_exp = env.tonemap_exposure
	_base_bg_energy = env.background_energy_multiplier
	_base_fog_dens = env.fog_density
	_base_fog_col = env.fog_light_color
	_base_vol_dens = env.volumetric_fog_density
	_base_vol_albedo = env.volumetric_fog_albedo
	apply_color_settings()
	if grey_mist:
		sun_col = sun_col.lerp(Color(1.0, 0.82, 0.62), 0.3)
	# the sun
	sun = DirectionalLight3D.new()
	sun.name = "Sun"
	_aim_sun(elev, azim)
	sun.light_color = sun_col
	sun.light_energy = lifted_energy(energy)
	sun.light_volumetric_fog_energy = 1.0
	sun.light_angular_distance = 0.7
	sun.shadow_enabled = elev > 0.5
	sun.shadow_bias = 0.04
	sun.shadow_normal_bias = 1.2
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	sun.directional_shadow_max_distance = SHADOW_DIST
	sun.directional_shadow_split_1 = SHADOW_SPLIT
	add_child(sun)
	_lut_key = "%s|%s|%s" % [str(_grade.get("shadow", [])), str(_grade.get("high", [])), str(_grade.get("contrast", 0.3))]
	_lut_imgs.clear()

func _aim_sun(elev: float, azim: float) -> void:
	var e := deg_to_rad(elev)
	var a := deg_to_rad(azim)
	var dir := Vector3(sin(a) * cos(e), sin(e), cos(a) * cos(e))
	ctx.sun_dir = dir.normalized()
	var up := Vector3.UP if absf(dir.y) < 0.99 else Vector3.RIGHT
	sun.transform = Transform3D(Basis.looking_at(-dir, up), Vector3.ZERO)

## 32^3 colour grade in six slices: tinted shadows and highlights plus a gentle S-curve. Cached per grade.
## 0 for a bright sun, 1 for the dimmest moon: how much a dark look is lifted (sun, ambient, exposure).
static func dark_lift(energy: float) -> float:
	return clampf((BRIGHT_ENERGY - energy) / (BRIGHT_ENERGY - 0.4), 0.0, 1.0)

static func lifted_energy(energy: float) -> float:
	return energy * (1.0 + 2.2 * dark_lift(energy)) * (1.0 + 0.45 * night_floor(energy))

## 0 for every map but the darkest moonlit ones (sun energy below about 0.5): they get a floor of ambient light, more moon and a brighter ground, so that the ground
## shows its colour and the hero stands out (yellow_turban, red_cliffs).
static func night_floor(energy: float) -> float:
	return smoothstep(0.8, 1.0, dark_lift(energy))

## Ambient light, sky share and exposure of a look (raw sun energy as written by the author, sun colour). Darker looks get more ambient and exposure; the darkest
## ones also a flat floor in the moon colour (the night HDRI alone is nearly black).
func _ambient_for(raw: float, sun_col: Color) -> Dictionary:
	var lift := dark_lift(raw)
	var fl := night_floor(raw)
	# the floor colour is the moon colour pulled a third toward grey: a pure blue floor turns the ground blue-black (red_cliffs)
	var lum := sun_col.get_luminance()
	var flat := sun_col.lerp(Color(lum, lum, lum), 0.35 * fl)
	return {"energy": _amb_base * (1.0 + 1.0 * lift + 1.0 * fl), "sky": 1.0 - 0.5 * fl, "color": Color(flat.r * 0.6, flat.g * 0.6, flat.b * 0.6),
		"exposure": _exp_base * (1.0 + 0.25 * lift + 0.15 * fl)}

## Exponential fog that stays clear near the camera: up to FOG_KNEE as written, above it only FOG_ABOVE of the surplus (0.012 -> 0.0044).
static func fog_density_eff(d: float) -> float:
	return d if d <= FOG_KNEE else FOG_KNEE + (d - FOG_KNEE) * FOG_ABOVE

## Orange or ochre fog (hue 0.03..0.15, saturated) colours everything it touches; it keeps about half of its saturation.
static func is_warm_fog(c: Color) -> bool:
	return c.s > 0.25 and c.h > 0.03 and c.h < 0.15

static func _tame_warm(c: Color) -> Color:
	if not is_warm_fog(c):
		return c
	return Color.from_hsv(c.h, c.s * 0.55, c.v, c.a)

func _s_lut() -> void:
	if _luts.has(_lut_key):
		return
	var n := _lut_n
	var shd := _arr_vec(_grade.get("shadow", [-0.018, 0.004, 0.04]))
	var hi := _arr_vec(_grade.get("high", [0.035, 0.012, -0.03]))
	var contrast := float(_grade.get("contrast", 0.3))
	var per := 6
	var b0 := _lut_imgs.size()
	for bi in range(b0, mini(b0 + per, n)):
		var im := Image.create(n, n, false, Image.FORMAT_RGB8)
		for gi in n:
			for ri in n:
				var c := Vector3(ri, gi, bi) / (n - 1.0)
				var l := c.dot(Vector3(0.299, 0.587, 0.114))
				var sh := pow(1.0 - l, 2.0)
				var hh := l * l
				c += shd * sh + hi * hh
				c = c.clamp(Vector3.ZERO, Vector3.ONE)
				var s := Vector3(c.x * c.x * (3.0 - 2.0 * c.x), c.y * c.y * (3.0 - 2.0 * c.y), c.z * c.z * (3.0 - 2.0 * c.z))
				c = c.lerp(s, contrast)
				im.set_pixel(ri, gi, Color(c.x, c.y, c.z))
		_lut_imgs.append(im)

func _s_lut_done() -> void:
	if not _luts.has(_lut_key):
		var t := ImageTexture3D.new()
		t.create(Image.FORMAT_RGB8, _lut_n, _lut_n, _lut_n, false, _lut_imgs)
		_luts[_lut_key] = t
	env.adjustment_color_correction = _luts[_lut_key]

static func _arr_vec(a: Variant) -> Vector3:
	if a is Array and (a as Array).size() >= 3:
		return Vector3(float((a as Array)[0]), float((a as Array)[1]), float((a as Array)[2]))
	return Vector3.ZERO

# ---- ground material and maps ------------------------------------------------------------------------

const TILES := {"mud": 0.45, "dry": 0.32, "leaf": 0.38, "grass": 0.4, "gravel": 0.5, "rock": 0.22, "snow": 0.3, "loess": 0.35, "cobble": 0.5, "needles": 0.4,
	"ash": 0.35, "sand": 0.35, "marsh": 0.35}

func _ground_id() -> String:
	if _campaign_id != "" and (_campaign_id == "changban" or ResourceLoader.exists(ASSET + "maps/" + _campaign_id + "/ctrl.png")):
		return _campaign_id
	# no id given: find the campaign whose map block looks like this one
	for id in GameData.campaign_ids():
		var mm: Dictionary = GameData.campaign(id).get("map", {})
		if int(mm.get("seed", -1)) == int(_map.get("seed", -2)) and str(mm.get("theme", "")) == str(_map.get("theme", "")) and mm.get("size", []) == _map.get("size", []):
			if id == "changban" or ResourceLoader.exists(ASSET + "maps/" + id + "/ctrl.png"):
				return id
	return ""

func _layer(mat: ShaderMaterial, role: String, id: String) -> void:
	var a := _tex(ASSET + "tex/ground_%s_a.png" % id)
	var n := _tex(ASSET + "tex/ground_%s_n.png" % id)
	if a == null:
		id = "dry"
		a = _tex(ASSET + "tex/ground_dry_a.png")
		n = _tex(ASSET + "tex/ground_dry_n.png")
	mat.set_shader_parameter(role + "_a", a)
	mat.set_shader_parameter(role + "_n", n)
	mat.set_shader_parameter("tile_" + role, float(TILES.get(id, 0.35)))

func _s_ground() -> void:
	var g: Dictionary = _theme.get("ground", {})
	var mat := ShaderMaterial.new()
	mat.shader = load("res://shaders/ground.gdshader")
	_layer(mat, "base", str(g.get("base", "dry")))
	_layer(mat, "trample", str(g.get("trample", "mud")))
	_layer(mat, "patch", str(g.get("patch", "leaf")))
	_layer(mat, "rock", "rock")
	var tint := _hex(g.get("tint", ""), Color.WHITE)
	# moonlit maps: a brighter ground, so that its colour shows at night
	var nf := night_floor(float((_theme.get("sun", {}) as Dictionary).get("energy", 2.7)))
	var gl := 1.0 + 0.7 * nf
	var tl := tint.get_luminance()
	tint = tint.lerp(Color(tl, tl, tl), 0.3 * nf)   # a bluish tint on a night map: less blue
	tint = Color(tint.r * gl, tint.g * gl, tint.b * gl)
	var boost: Array = g.get("boost", [1.0, 1.0, 1.0])
	mat.set_shader_parameter("tint_base", _hex(g.get("tint_base", ""), Color(0.78, 0.72, 0.52)) * tint)
	mat.set_shader_parameter("tint_trample", _hex(g.get("tint_trample", ""), Color(0.86, 0.80, 0.76)) * tint)
	mat.set_shader_parameter("tint_patch", _hex(g.get("tint_patch", ""), Color(0.80, 0.70, 0.58)) * tint)
	mat.set_shader_parameter("boost_base", float(boost[0]))
	mat.set_shader_parameter("boost_trample", float(boost[1]))
	mat.set_shader_parameter("boost_patch", float(boost[2]))
	mat.set_shader_parameter("far_grass", _hex(g.get("far_grass", ""), Color(0.11, 0.10, 0.05)))
	mat.set_shader_parameter("far_rock", _hex(g.get("far_rock", ""), Color(0.28, 0.26, 0.26)))
	mat.set_shader_parameter("puddle_level", 0.58)
	mat.set_shader_parameter("wet_base", 0.0)
	mat.set_shader_parameter("snow_base", 0.0)
	mat.set_shader_parameter("walk_half", ctx.half)
	# control maps
	ctx.ground_id = _ground_id()
	var gid := ctx.ground_id
	var ctrl: Texture2D = null
	var zone: Texture2D = null
	var cpu: Image = null
	var rect := Rect2(-96.0, -96.0, 192.0, 192.0)
	# changban: the baked maps/changban/ (made by tools/world/bake_maps.py, with rect.json) win; the old hand-baked tex/ground_*.png (-96..96 m) are the fallback
	if gid == "changban" and (not ResourceLoader.exists(ASSET + "maps/changban/ctrl.png") or _load_json(ASSET + "maps/changban/rect.json").is_empty()):
		ctrl = _tex(ASSET + "tex/ground_ctrl.png")
		zone = _tex(ASSET + "tex/ground_zone.png")
		cpu = _read_image(ASSET + "tex/ground_cpu.png")
	elif gid != "":
		ctrl = _tex(ASSET + "maps/" + gid + "/ctrl.png")
		zone = _tex(ASSET + "maps/" + gid + "/zone.png")
		cpu = _read_image(ASSET + "maps/" + gid + "/cpu.png")
		var rj := _load_json(ASSET + "maps/" + gid + "/rect.json")
		var o: Variant = rj.get("origin", null)
		var sz: Variant = rj.get("size", null)
		if o is Array and sz is Array:
			rect = Rect2(float((o as Array)[0]), float((o as Array)[1]), float((sz as Array)[0]), float((sz as Array)[1]))
	if ctrl == null or zone == null:
		var made := _procedural_maps()
		ctrl = made["ctrl"]
		zone = made["zone"]
		cpu = made["cpu"]
		rect = made["rect"]
	mat.set_shader_parameter("ctrl", ctrl)
	mat.set_shader_parameter("zone", zone)
	mat.set_shader_parameter("map_origin", rect.position)
	mat.set_shader_parameter("map_size", rect.size)
	ctx.ground_rect = rect
	ctx.cpu_map = cpu
	ctx.cpu_rect = rect
	ground_mat = mat
	for c in get_children():
		if c is MeshInstance3D and c.has_meta("ground"):
			(c as MeshInstance3D).material_override = mat

## A CPU copy of a baked map: the raw PNG bytes (an exported game has no source file next to the import, so Image.load_from_file would warn), else the texture.
static func _read_image(path: String) -> Image:
	var img: Image = null
	var f := FileAccess.open(path, FileAccess.READ)
	if f != null:
		var im := Image.new()
		if im.load_png_from_buffer(f.get_buffer(f.get_length())) == OK and not im.is_empty():
			img = im
	if img == null:
		var t := _tex(path)
		if t != null:
			img = t.get_image()
			if img != null and img.is_compressed():
				img.decompress()
	return img

## Small noise-based control maps when no baked ones exist: roads as trample, noise puddles, zone patches.
func _procedural_maps() -> Dictionary:
	var rect := Rect2(-ctx.half.x - 16.0, -ctx.half.y - 16.0, ctx.half.x * 2.0 + 32.0, ctx.half.y * 2.0 + 32.0)
	var n := 192
	var noise := FastNoiseLite.new()
	noise.frequency = 0.03
	noise.seed = int(_map.get("seed", 1))
	noise.fractal_octaves = 3
	var roads: Array = []
	for r in _map.get("roads", []):
		var rd: Dictionary = r
		var path: Array = rd.get("path", [])
		if path.size() >= 2:
			roads.append({"line": WorldTerrain.catmull(path, 8), "hw": float(rd.get("width", 4.0)) * 0.5})
	var wet := clampf(float((_theme.get("ground", {}) as Dictionary).get("wet", 0.0)), 0.0, 1.0)
	var ci := Image.create(n, n, false, Image.FORMAT_RGBA8)
	var zi := Image.create(n, n, false, Image.FORMAT_RGBA8)
	var pi := Image.create(n, n, false, Image.FORMAT_RGBA8)
	for j in n:
		for i in n:
			var x := rect.position.x + (float(i) + 0.5) / float(n) * rect.size.x
			var z := rect.position.y + (float(j) + 0.5) / float(n) * rect.size.y
			var trv := 0.0
			for r in roads:
				var ln: PackedVector2Array = (r as Dictionary)["line"]
				var hw := float((r as Dictionary)["hw"])
				for k in ln.size() - 1:
					var q := Geometry2D.get_closest_point_to_segment(Vector2(x, z), ln[k], ln[k + 1])
					trv = maxf(trv, 1.0 - smoothstep(hw * 0.7, hw * 1.6 + 0.5, Vector2(x, z).distance_to(q)))
			var nv := noise.get_noise_2d(x, z) * 0.5 + 0.5
			var pot := clampf((nv - 0.55) * 3.0, 0.0, 1.0) * (0.3 + wet) * 0.6
			ci.set_pixel(i, j, Color(trv, pot, 0.0, 0.9))
			zi.set_pixel(i, j, Color(nv, noise.get_noise_2d(x * 3.0, z * 3.0) * 0.5 + 0.5, 1.0 if nv > 0.7 else 0.0, 0.0))
			pi.set_pixel(i, j, Color(0.9, 0.0, trv, pot))
	ci.generate_mipmaps()
	zi.generate_mipmaps()
	return {"ctrl": ImageTexture.create_from_image(ci), "zone": ImageTexture.create_from_image(zi), "cpu": pi, "rect": rect}

# ---- plan and structures ----------------------------------------------------------------------------

func _s_plan_begin() -> void:
	if _campaign_id != "":
		var camp := GameData.campaign(_campaign_id)
		if not camp.is_empty():
			WorldObstacles.register_extras(_map, camp.get("bases", []), camp.get("start", {}))
	_builder = WorldObstacles.begin_sliced(_map)
	if _builder == null:
		_plan = WorldObstacles.plan(_map)

func _s_plan() -> void:
	if _builder != null:
		var t0 := Time.get_ticks_usec()
		while not _builder.step():
			if Time.get_ticks_usec() - t0 > 4000:
				_again(_s_plan)
				return
		WorldObstacles.store(_map, _builder.result())
		_plan = WorldObstacles.plan(_map)
		_builder = null
	ctx.plan = _plan

func _s_pieces_queue() -> void:
	var steps: Array = []
	var items: Array = _plan.get("items", [])
	# batches per type: scatter of flora and small props, and the authored props without an id that a batch can draw (barrels, crates, carts, haystacks...)
	var groups := {}
	for i in items.size():
		var itd: Dictionary = items[i]
		var k := str(itd.get("kind", ""))
		if k == "prop" and str(itd.get("id", "")) == "" and WorldRegistry.is_batch(str(itd.get("type", ""))):
			var bt := str(itd["type"])
			if not groups.has(bt):
				groups[bt] = []
			(groups[bt] as Array).append(itd["p"])
		elif k == "wall" or k == "landmark" or k == "prop":
			steps.append(_s_item.bind(i))
	# scatter: batches per type (with warm-up steps for flora), everything else as single pieces
	var sc: Array = _plan.get("scatter", [])
	ctx.scatter = []
	for p in sc:
		var pd: Dictionary = p
		var t := str(pd["type"])
		if WorldRegistry.is_batch(t):
			if not groups.has(t):
				groups[t] = []
			(groups[t] as Array).append(pd)
			if WorldRegistry.kit_of(t) == "flora":
				ctx.scatter.append(pd)
		else:
			steps.append(_s_single.bind(pd))
	for t in groups:
		var ty := str(t)
		groups[t] = _thin(ty, groups[t] as Array)
		for v in WorldRegistry.warm_count(ty):
			steps.append(_s_warm.bind(ty, v))
		steps.append(_s_batch.bind(ty, groups[t]))
	steps.append(_s_ways)
	_add_steps(steps)

## Soft scatter (no footprint) that would cost too much to draw is thinned by a fixed stride: the plan (and with it the AI) stays as it is.
const DRAW_CAP := {"reeds": 900, "bush": 900}

func _thin(type: String, list: Array) -> Array:
	var cap := int(DRAW_CAP.get(type, 100000))
	if list.size() <= cap:
		return list
	var out: Array = []
	var stride := float(list.size()) / float(cap)
	var k := 0.0
	while int(k) < list.size():
		out.append(list[int(k)])
		k += stride
	return out

func _s_item(i: int) -> void:
	var it: Dictionary = (_plan["items"] as Array)[i]
	var piece: WorldPiece = null
	if str(it["kind"]) == "wall":
		piece = WorldRegistry.build_wall(it["w"] as Dictionary, ctx)
	else:
		var p: Dictionary = it["p"]
		piece = WorldRegistry.build(str(it["type"]), p, ctx)
		if piece == null:
			push_warning("World: no kit builds type '%s'" % str(it["type"]))
	_adopt(piece, str(it.get("id", "")))

func _s_single(p: Dictionary) -> void:
	_adopt(WorldRegistry.build(str(p["type"]), p, ctx), "")

func _adopt(piece: WorldPiece, id: String) -> void:
	if piece == null:
		return
	_root.add_child(piece)
	if id != "" and not ctx.pieces.has(id):
		ctx.pieces[id] = piece

func _s_warm(type: String, v: int) -> void:
	WorldRegistry.warm(type, v, ctx)

func _s_batch(type: String, placements: Array) -> void:
	var node := WorldRegistry.build_batch(type, placements, ctx)
	if node != null:
		_root.add_child(node)

## Planks over the crossings that the map author drew as `ways` of a water entry (chain walkways, fords): the AI walks there, so the eye must see it.
func _s_ways() -> void:
	var covered: Array = []
	for it in _plan.get("items", []):
		if not (it is Dictionary):
			continue
		var d: Dictionary = it
		var tp := str(d.get("type", ""))
		if not (tp in ["bridge_wood", "bridge_stone", "boat_bridge", "pier", "deck", "link"]):
			continue
		var p: Dictionary = d.get("p", {})
		var prm: Dictionary = p.get("params", {}) if p.get("params", null) is Dictionary else {}
		var pos: Vector2 = d.get("pos", Vector2.ZERO)
		var yaw := float(p.get("yaw", 0.0))
		var ln := float(prm.get("length", 12.0))
		var center := pos
		var half_r := maxf(ln * 0.5, 4.0) + 2.0
		if tp == "pier":
			center = pos + Vector2(sin(yaw), cos(yaw)) * (ln * 0.5)
		elif tp == "boat_bridge" and prm.has("from") and prm.has("to"):
			var fa: Array = prm["from"]
			var ta: Array = prm["to"]
			var p_a := Vector2(float(fa[0]), float(fa[1]))
			var p_b := Vector2(float(ta[0]), float(ta[1]))
			center = (p_a + p_b) * 0.5
			half_r = maxf(p_a.distance_to(p_b) * 0.5, 4.0) + 2.0
		elif tp == "deck" and prm.has("rect"):
			var rc: Array = prm["rect"]
			if rc.size() >= 4:
				var w0 := absf(float(rc[2]) - float(rc[0]))
				var h0 := absf(float(rc[3]) - float(rc[1]))
				half_r = maxf(w0, h0) * 0.5 + 1.5
		covered.append([center, half_r])
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var n := 0
	for e in WorldObstacles.water_list(_map):
		var w: Dictionary = e
		if bool(w.get("shallow", false)):
			continue
		for wy in w.get("ways", []):
			var a: Array = wy
			var p0 := Vector2(float(a[0]), float(a[1]))
			var p1 := Vector2(float(a[2]), float(a[3]))
			var hw := maxf(float(a[4]), 0.4)
			var mid := (p0 + p1) * 0.5
			if not (terrain.is_deep_water(p0.x, p0.y) or terrain.is_deep_water(p1.x, p1.y) or terrain.is_deep_water(mid.x, mid.y)):
				continue
			var skip := false
			for cv in covered:
				if mid.distance_to(cv[0] as Vector2) <= float(cv[1]):
					skip = true
					break
			if skip:
				continue
			n += _deck_strip(st, p0, p1, hw, n)
	if n == 0:
		return
	var mi := MeshInstance3D.new()
	mi.name = "WayDecks"
	mi.mesh = st.commit()
	mi.material_override = WorldTrims.material("wood_plank")
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	_root.add_child(mi)
	_decks = mi

func _deck_strip(st: SurfaceTool, p0: Vector2, p1: Vector2, hw: float, layer_idx := 0) -> int:
	var d := p1 - p0
	var len_m := d.length()
	var top := 0.045 + float(layer_idx % 5) * 0.002
	var bot := -0.12
	var a := p0
	var b := p1
	var v := Vector2(0.0, 1.0)
	if len_m < 0.1:
		a = p0 - Vector2(hw, 0.0)
		b = p0 + Vector2(hw, 0.0)
	else:
		var u := d / len_m
		v = Vector2(-u.y, u.x)
		var ext := hw * 0.5
		a = p0 - u * ext
		b = p1 + u * ext
	var c0 := a + v * hw
	var c1 := a - v * hw
	var c2 := b - v * hw
	var c3 := b + v * hw
	var span := a.distance_to(b)
	_quad(st, Vector3(c0.x, top, c0.y), Vector3(c3.x, top, c3.y), Vector3(c2.x, top, c2.y), Vector3(c1.x, top, c1.y), Vector2(0, 0), Vector2(span, 0), Vector2(span, hw * 2.0), Vector2(0, hw * 2.0))
	_quad(st, Vector3(c1.x, top, c1.y), Vector3(c2.x, top, c2.y), Vector3(c2.x, bot, c2.y), Vector3(c1.x, bot, c1.y), Vector2(0, 0), Vector2(span, 0), Vector2(span, 0.2), Vector2(0, 0.2))
	_quad(st, Vector3(c3.x, top, c3.y), Vector3(c0.x, top, c0.y), Vector3(c0.x, bot, c0.y), Vector3(c3.x, bot, c3.y), Vector2(0, 0), Vector2(span, 0), Vector2(span, 0.2), Vector2(0, 0.2))
	return 1

## Quad a b c d (clockwise seen from the side it faces).
func _quad(st: SurfaceTool, a: Vector3, b: Vector3, c: Vector3, d: Vector3, ua: Vector2, ub: Vector2, uc: Vector2, ud: Vector2) -> void:
	var nrm := (c - a).cross(b - a).normalized()
	for t in [[a, ua], [b, ub], [c, uc], [a, ua], [c, uc], [d, ud]]:
		st.set_normal(nrm)
		st.set_uv(t[1] as Vector2)
		st.add_vertex(t[0] as Vector3)

# ---- modules ------------------------------------------------------------------------------------------

## A module (script path) as a node of the world, or null when the file is missing or does not compile. The world builds without it.
func _module(path: String, node_name: String) -> Node3D:
	if not ResourceLoader.exists(path):
		push_warning("World: module %s is missing, built without it" % path)
		return null
	var scr: Variant = load(path)
	if not (scr is Script) or not (scr as Script).can_instantiate():
		push_warning("World: module %s does not compile, built without it" % path)
		return null
	var o: Variant = (scr as Script).new()
	var n := o as Node3D
	if n == null:
		if o is Node:
			(o as Node).free()
		push_warning("World: module %s is not a Node3D, built without it" % path)
		return null
	n.name = node_name
	add_child(n)
	return n

## The steps a module offers through `fn(ctx) -> Array[Callable]` (none when the module or the function is missing).
func _module_steps(mod: Node, fn: String, into: Array) -> void:
	if mod == null or not mod.has_method(fn):
		return
	var r: Variant = mod.call(fn, ctx)
	if r is Array:
		for c in r as Array:
			if c is Callable:
				into.append(c)

func _s_modules() -> void:
	var steps: Array = []
	# flora: grass, reeds (build_steps) and far scenery (build_scenery)
	flora = _module(MOD_FLORA, "Flora")
	if flora != null:
		if "hero" in flora:
			flora.set("hero", _focus)
		_module_steps(flora, "build_steps", steps)
		_module_steps(flora, "build_scenery", steps)
	# water
	water = _module(MOD_WATER, "Water")
	_module_steps(water, "build_steps", steps)
	# fires, mist, embers
	if fx != null:
		for c in fx.build_steps(ctx):
			steps.append(c)
	steps.append(_s_weather)
	_add_steps(steps)

func _s_weather() -> void:
	weather = _module(MOD_WEATHER, "Weather")
	if weather == null:
		return
	if weather.has_method("setup"):
		weather.call("setup", ctx, env, sun)
	if _pending_weather != "":
		_weather_call(_pending_weather)
		_pending_weather = ""

func _weather_call(kind: String) -> void:
	if weather != null and weather.has_method("set_weather"):
		weather.call("set_weather", kind, false)

func _s_finish() -> void:
	if merge_static and not OS.get_environment("WORLD_DBG").contains("nomerge"):
		_merge_static()
	_cull(_root)

## Static batching (World.merge_static). Only plain static meshes of anonymous small pieces (MERGE_TYPES, no id, not burning) are merged: meshes that are visible,
## triangles only, have a BaseMaterial3D as material_override, no children, no script, no visibility range, default layers and culling margin, and sit under nodes
## without a script (nothing that sways, opens or is animated by code). Meshes of one material, one shadow setting and one MERGE_CELL cell become one mesh.
## Kept as they were: the shadow setting (small meshes keep it off as `_cull_piece` does) and the view distance (the longest reach of the members, plus the cell radius).
## The piece nodes stay (empty or with their lights and fires); pieces with an id, flags and gates keep their own meshes and handlers.
func _merge_static() -> void:
	var groups := {}
	var doomed: Array[Node] = []
	for c in _root.get_children():
		var wp := c as WorldPiece
		if wp == null or wp.piece_id != "" or not MERGE_TYPES.has(wp.piece_type) or wp.burning or wp.broken or wp.get_script() == null:
			continue
		_collect_meshes(wp, wp.transform, groups, doomed)
	for key in groups:
		var g: Dictionary = groups[key]
		var st := SurfaceTool.new()
		for it in g["list"]:
			var mesh: ArrayMesh = (it as Array)[0]
			var xf: Transform3D = (it as Array)[1]
			for si in mesh.get_surface_count():
				st.append_from(mesh, si, xf)
		var mi := MeshInstance3D.new()
		mi.name = "merged_" + str(key)
		mi.mesh = st.commit()
		mi.material_override = g["mat"] as Material
		mi.cast_shadow = int(g["shadow"]) as GeometryInstance3D.ShadowCastingSetting
		var reach := minf(float(g["reach"]) + MERGE_CELL * 0.7, 520.0)
		mi.visibility_range_end = reach
		mi.visibility_range_end_margin = reach * 0.06
		_root.add_child(mi)
	for n in doomed:
		if n.get_parent() != null:
			n.get_parent().remove_child(n)
		n.free()

static func _mergeable(mi: MeshInstance3D) -> bool:
	var mesh := mi.mesh as ArrayMesh
	if mesh == null or mesh.get_surface_count() == 0 or not (mi.material_override is BaseMaterial3D) or mi.material_overlay != null:
		return false
	for si in mesh.get_surface_count():
		if mesh.surface_get_primitive_type(si) != Mesh.PRIMITIVE_TRIANGLES:
			return false
	return mi.visible and mi.get_child_count() == 0 and mi.get_script() == null and mi.visibility_range_end <= 0.0 and mi.visibility_range_begin <= 0.0 \
		and mi.layers == 1 and mi.extra_cull_margin == 0.0 and mi.custom_aabb == AABB() and mi.cast_shadow != GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY

func _collect_meshes(node: Node3D, xf: Transform3D, groups: Dictionary, doomed: Array[Node]) -> void:
	for ch in node.get_children():
		var n3 := ch as Node3D
		if n3 == null:
			continue
		var cx := xf * n3.transform
		var mi := ch as MeshInstance3D
		if mi != null:
			if _mergeable(mi):
				var sv := cx.basis.get_scale().abs()
				var size := mi.mesh.get_aabb().get_longest_axis_size() * maxf(sv.x, maxf(sv.y, sv.z))
				var shadow := int(mi.cast_shadow)
				if size < SMALL_MESH:
					shadow = int(GeometryInstance3D.SHADOW_CASTING_SETTING_OFF)
				var mat := mi.material_override
				var cell := Vector2i(int(floorf(cx.origin.x / MERGE_CELL)), int(floorf(cx.origin.z / MERGE_CELL)))
				var key := "%d_%d_%d_%d" % [mat.get_instance_id(), cell.x, cell.y, shadow]
				if not groups.has(key):
					groups[key] = {"mat": mat, "list": [], "shadow": shadow, "reach": 0.0}
				var gr: Dictionary = groups[key]
				(gr["list"] as Array).append([mi.mesh, cx])
				gr["reach"] = maxf(float(gr["reach"]), piece_reach(size))
				doomed.append(mi)
			continue
		if n3.get_script() != null:
			continue   # code moves or animates this node: its meshes stay as they are
		_collect_meshes(n3, cx, groups, doomed)

## Small things disappear at a distance (visibility ranges), big ones stay: walls, gates, towers and everything above 30 m.
func _cull(node: Node) -> void:
	for c in node.get_children():
		var piece := c as WorldPiece
		if piece != null:
			if piece.piece_type == "wall":
				continue
			_cull_piece(piece)

## View distance of a mesh of this size (m): its longest side x 40, between 60 and 480.
static func piece_reach(size: float) -> float:
	return clampf(size * 40.0, 60.0, 480.0)

func _cull_piece(piece: Node) -> void:
	var sc := 1.0
	var p3 := piece as Node3D
	if p3 != null:
		sc = maxf(p3.scale.x, 0.01)
	var wp := piece as WorldPiece
	var banner := wp != null and wp.piece_type == "banner_pole"
	var stack: Array[Node] = [piece]
	while not stack.is_empty():
		var n: Node = stack.pop_back()
		for c in n.get_children():
			stack.append(c)
		var mi := n as MeshInstance3D
		if mi != null and mi.mesh != null and mi.visibility_range_end <= 0.0:
			var size := mi.mesh.get_aabb().get_longest_axis_size() * sc
			if size < SMALL_MESH:
				mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			var reach := piece_reach(size)
			mi.visibility_range_end = reach
			mi.visibility_range_end_margin = reach * 0.06
			if banner:
				# a banner that comes close to the camera dissolves: it never stands between the camera and the hero
				mi.visibility_range_begin = BANNER_NEAR
				mi.visibility_range_begin_margin = BANNER_NEAR * 0.4
				mi.visibility_range_fade_mode = GeometryInstance3D.VISIBILITY_RANGE_FADE_SELF

## For the loading screen: every distinct material that the built world draws, with one mesh that uses it: [{"material": Material, "mesh": Mesh, "shader": String, "node": String}].
## The engine puts one tiny MeshInstance3D per entry in front of a camera for one frame, so that every shader pipeline compiles before the first battle frame.
## Call it after the build (and after set_bases). Particles count too: their draw pass mesh and material are listed.
func warm_list() -> Array:
	var seen := {}
	var out: Array = []
	var stack: Array[Node] = [self]
	while not stack.is_empty():
		var n: Node = stack.pop_back()
		for c in n.get_children():
			stack.append(c)
		var mesh: Mesh = null
		var override: Material = null
		if n is MeshInstance3D:
			mesh = (n as MeshInstance3D).mesh
			override = (n as MeshInstance3D).material_override
		elif n is MultiMeshInstance3D:
			var mm := (n as MultiMeshInstance3D).multimesh
			mesh = mm.mesh if mm != null else null
			override = (n as MultiMeshInstance3D).material_override
		elif n is GPUParticles3D:
			mesh = (n as GPUParticles3D).draw_pass_1
			override = (n as GPUParticles3D).material_override
		if mesh == null:
			continue
		var mats: Array[Material] = []
		if override != null:
			mats.append(override)
		else:
			for i in mesh.get_surface_count():
				var m := mesh.surface_get_material(i)
				if m != null:
					mats.append(m)
		for m in mats:
			var id := m.get_instance_id()
			if seen.has(id):
				continue
			seen[id] = true
			var sm := m as ShaderMaterial
			out.append({"material": m, "mesh": mesh, "shader": sm.shader.resource_path if sm != null and sm.shader != null else "", "node": str(n.get_path())})
	return out

# ================================================================================================ per frame

func _exit_tree() -> void:
	if terrain != null and WorldTerrain.current == terrain:
		WorldTerrain.current = null

func _process(dt: float) -> void:
	_t += dt
	var vp := get_viewport()
	if vp == null:
		return
	var cam := vp.get_camera_3d()
	if cam != null:
		if cam.far < 2500.0:
			cam.far = 2600.0
		if weather != null and weather.has_method("follow"):
			weather.call("follow", cam.global_position)

## The player (or the camera target) position: the grass bends under it and weather follows.
func set_focus(pos: Vector3) -> void:
	if _focus != null:
		_focus.position = pos

# ================================================================================================ Director events

func height_at(x: float, z: float) -> float:
	return ctx.height(x, z) if ctx != null else 0.0

func open_gate(id: String) -> void:
	var p := _piece(id)
	if p != null:
		p.open()

func close_gate(id: String) -> void:
	var p := _piece(id)
	if p != null:
		p.close()

func ignite(id: String) -> void:
	var p := _piece(id)
	if p != null:
		p.ignite()

func extinguish(id: String) -> void:
	var p := _piece(id)
	if p != null:
		p.extinguish()

## A wall piece or landmark by id, or the nearest one to a position (Vector2).
func break_wall(id_or_pos: Variant) -> void:
	if id_or_pos is Vector2:
		var best: WorldPiece = null
		var bd := 12.0
		for k in ctx.pieces:
			var p := ctx.pieces[k] as WorldPiece
			if p == null or p.piece_type == "wall":
				continue
			var d := Vector2(p.global_position.x, p.global_position.z).distance_to(id_or_pos as Vector2)
			if d < bd:
				bd = d
				best = p
		if best != null:
			best.break_down()
		return
	var pc := _piece(str(id_or_pos))
	if pc != null:
		pc.break_down()

## A wall that starts "down" (map wall `start: "down"`) lies under the ground until now: it grows out in `secs` seconds (KitWalls WallPiece.raise).
## The plan lists its segments under `raises` (and as a gate that is open at the start, see world_obstacles.gd): the nav map switches them on.
## A piece without raise() simply shows at once.
func raise_wall(id: String, secs := 2.5) -> void:
	var p := _piece(id)
	if p == null:
		return
	if p.has_method("raise"):
		p.call("raise", secs)
	else:
		p.visible = true

## Chained fleet (red_cliffs): a deck is "intact", "burning", "burnt" or "sunk"; a link is "intact", "heating" or "cut". The piece (KitSiege DeckPiece / LinkPiece)
## has set_state(state); another kind of piece gets the plain handlers (ignite / extinguish / break_down).
func deck_state(id: String, state: String) -> void:
	_set_piece_state(_piece(id), state)

func link_state(id: String, state: String) -> void:
	_set_piece_state(_piece(id), state)

## Director fire node: {id, state, pos: Vector2, radius}. State burning, burnt, sunk, cut, intact, heating. Without a piece of that id a burning node
## still starts a ground fire at pos.
func fire_node(d: Dictionary) -> void:
	var p := _piece(str(d.get("id", "")))
	var state := str(d.get("state", ""))
	if p == null:
		var pv: Variant = d.get("pos", null)
		if state == "burning" and pv is Vector2:
			start_fire(pv as Vector2, float(d.get("radius", 4.0)))
		return
	_set_piece_state(p, state)

func _set_piece_state(p: WorldPiece, state: String) -> void:
	if p == null:
		return
	if p.has_method("set_state"):
		p.call("set_state", state)
		return
	match state:
		"burning", "heating":
			p.ignite()
		"burnt", "intact":
			p.extinguish()
		"sunk", "cut":
			p.break_down()

func _piece(id: String) -> WorldPiece:
	if ctx == null:
		return null
	return ctx.pieces.get(id, null) as WorldPiece

func start_fire(pos: Vector2, radius: float, opts := {}) -> void:
	if fx != null:
		fx.start_fire(pos, radius, opts)

func stop_fire_id(id: String) -> void:
	if fx != null:
		fx.stop_fire_id(id)

func stop_fire(pos: Vector2, radius: float) -> void:
	if fx != null:
		fx.stop_fire(pos, radius)

## kinds: clear rain snow ash leaves embers fog (fades in 6 s).
func set_weather(kind: String) -> void:
	if weather != null:
		_weather_call(kind)
	else:
		_pending_weather = kind   # the module is late: the kind is applied when it stands

## Director weather / light action: {weather, intensity, wind: Vector2 (dir x speed), ramp, time, sun: {elev, azim, color, energy}, fog: {density, color}, slick}.
## Only the given keys change; changes blend over `ramp` seconds (8 by default).
func set_look(e: Dictionary) -> void:
	if e.has("weather"):
		set_weather(str(e["weather"]))
	if e.has("wind"):
		var wv: Variant = e["wind"]
		if wv is Vector2:
			set_wind(wv as Vector2, (wv as Vector2).length())
		elif wv is Dictionary:
			var wd := wv as Dictionary
			var dv: Variant = wd.get("dir", [0.85, 0.52])
			set_wind(Vector2(float((dv as Array)[0]), float((dv as Array)[1])) if dv is Array else Vector2(0.85, 0.52), float(wd.get("speed", 0.8)))
	var sun_cfg := {}
	var fog_cfg := {}
	if e.has("time"):
		var pre: Dictionary = _time_preset(str(e["time"]))
		sun_cfg = (pre.get("sun", {}) as Dictionary).duplicate()
		fog_cfg = (pre.get("fog", {}) as Dictionary).duplicate()
	if e.get("sun") is Dictionary:
		sun_cfg.merge(e["sun"] as Dictionary, true)
	if e.get("fog") is Dictionary:
		fog_cfg.merge(e["fog"] as Dictionary, true)
	if sun_cfg.is_empty() and fog_cfg.is_empty():
		return
	_blend_look(sun_cfg, fog_cfg, float(e.get("ramp", 8.0)))

static func _time_preset(tname: String) -> Dictionary:
	match tname.to_lower():
		"dawn":
			return {"sun": {"elev": 7.0, "color": "#ffc08a", "energy": 1.6}, "fog": {"density": 0.0022, "color": "#a9a8bc"}}
		"noon":
			return {"sun": {"elev": 58.0, "color": "#fff4e0", "energy": 3.2}, "fog": {"density": 0.0008, "color": "#a4bde0"}}
		"dusk":
			return {"sun": {"elev": 7.0, "color": "#ff9d63", "energy": 1.8}, "fog": {"density": 0.0014, "color": "#54608a"}}
		"night":
			return {"sun": {"elev": 30.0, "color": "#6f86c4", "energy": 0.25}, "fog": {"density": 0.0035, "color": "#1c2640"}}
	return {}

func _blend_look(sun_cfg: Dictionary, fog_cfg: Dictionary, ramp: float) -> void:
	if _tween != null and _tween.is_valid():
		_tween.kill()
	var el0 := rad_to_deg(asin(clampf(ctx.sun_dir.y, -1.0, 1.0)))
	var az0 := rad_to_deg(atan2(ctx.sun_dir.x, ctx.sun_dir.z))
	var az1 := float(sun_cfg.get("azim", az0))
	var fd0 := env.fog_density
	var fd1 := fd0
	if fog_cfg.has("density"):
		fd1 = fog_density_eff(float(fog_cfg["density"]))
	var fc1 := _hex(fog_cfg.get("color", ""), env.fog_light_color)
	if fd1 >= fog_density_eff(0.004):
		fc1 = _tame_warm(fc1)
	var vd0 := env.volumetric_fog_density
	var e0 := sun.light_energy
	var e1 := e0
	if sun_cfg.has("energy"):
		_raw_energy = float(sun_cfg["energy"])
		e1 = lifted_energy(_raw_energy)
	var c1 := _hex(sun_cfg.get("color", ""), sun.light_color)
	var amb := _ambient_for(_raw_energy, c1)
	_look = {
		"el0": el0, "el1": float(sun_cfg.get("elev", el0)), "az0": az0, "daz": wrapf(az1 - az0 + 180.0, 0.0, 360.0) - 180.0,
		"c0": sun.light_color, "c1": c1, "e0": e0, "e1": e1,
		"fd0": _base_fog_dens, "fd1": fd1, "fc0": _base_fog_col, "fc1": fc1,
		"vd0": _base_vol_dens, "vd1": clampf(_base_vol_dens * (fd1 / maxf(_base_fog_dens, 0.00001)), 0.0004, VOL_MAX),
		"am0": env.ambient_light_energy, "am1": float(amb["energy"]), "as0": env.ambient_light_sky_contribution, "as1": float(amb["sky"]),
		"ac0": env.ambient_light_color, "ac1": amb["color"] as Color,
		"ex0": _base_exp, "ex1": float(amb["exposure"]),
	}
	_tween = create_tween()
	_tween.tween_method(_look_apply, 0.0, 1.0, maxf(ramp, 0.1))
	_tween.tween_callback(_look_done)

func _look_apply(k: float) -> void:
	var el := lerpf(float(_look["el0"]), float(_look["el1"]), k)
	_aim_sun(el, float(_look["az0"]) + float(_look["daz"]) * k)
	sun.light_color = (_look["c0"] as Color).lerp(_look["c1"] as Color, k)
	sun.light_energy = lerpf(float(_look["e0"]), float(_look["e1"]), k)
	sun.shadow_enabled = el > 0.5
	_base_fog_dens = lerpf(float(_look["fd0"]), float(_look["fd1"]), k)
	_base_fog_col = (_look["fc0"] as Color).lerp(_look["fc1"] as Color, k)
	_base_vol_dens = lerpf(float(_look["vd0"]), float(_look["vd1"]), k)
	env.ambient_light_energy = lerpf(float(_look["am0"]), float(_look["am1"]), k)
	env.ambient_light_sky_contribution = lerpf(float(_look["as0"]), float(_look["as1"]), k)
	env.ambient_light_color = (_look["ac0"] as Color).lerp(_look["ac1"] as Color, k)
	_base_exp = lerpf(float(_look["ex0"]), float(_look["ex1"]), k)
	apply_color_settings()

func _look_done() -> void:
	apply_color_settings()
	if weather != null and weather.has_method("rebase"):
		weather.call("rebase")

## Applies the player's color style, vibrance, contrast, and brightness live to the scene environment.
func apply_color_settings() -> void:
	if env == null:
		return
	var style_id := String(Profile.setting("color_style"))
	var pre: Dictionary = COLOR_STYLES.get(style_id, COLOR_STYLES["vivid"])
	var vib := float(Profile.setting("color_vibrance"))
	var con := float(Profile.setting("color_contrast"))
	var bri := float(Profile.setting("color_brightness"))
	env.adjustment_enabled = true
	env.adjustment_saturation = clampf(_base_sat * float(pre["sat"]) * vib, 0.5, 2.0)
	env.adjustment_contrast = clampf(_base_contrast * float(pre["con"]) * con, 0.7, 1.5)
	env.adjustment_brightness = clampf(bri, 0.75, 1.35)
	env.tonemap_exposure = _base_exp * float(pre["exp"])
	env.background_energy_multiplier = _base_bg_energy * float(pre["bg"])
	env.fog_density = _base_fog_dens * float(pre["fog"])
	env.volumetric_fog_density = clampf(_base_vol_dens * float(pre["vol"]), 0.0003, VOL_MAX)
	var clean := float(pre["clean"])
	var fcol := _base_fog_col
	var valb := _base_vol_albedo
	if clean > 0.0 and not ctx.night:
		if fcol.s < 0.22:
			fcol = fcol.lerp(Color(0.58, 0.68, 0.86), clean * 0.6)
		if valb.s < 0.18:
			valb = valb.lerp(Color(0.95, 0.90, 0.82), clean)
	env.fog_light_color = fcol
	env.volumetric_fog_albedo = valb
	var glow := smoothstep(0.0015, VOL_MAX, env.volumetric_fog_density)
	env.volumetric_fog_emission = fcol
	env.volumetric_fog_emission_energy = 0.7 * glow

# ---- bases (flags) -------------------------------------------------------------------------------------

## Base flags are 0.75 of the size and at most FLAG_MAX_H tall. They stand on the edge of the base circle, away from the player start (a base that holds the
## start puts its flag behind the hero: away from the nearest enemy base, else away from the map centre), never in the first view.
const FLAG_SCALE := 0.75
const FLAG_MAX_H := 9.0

## The player start of this map (explicit or of the matching campaign), or Vector2.INF.
func _start_pos() -> Vector2:
	var ex := WorldObstacles.campaign_extras(_map)
	var st: Variant = _map.get("start", ex.get("start", {}))
	if st is Dictionary and (st as Dictionary).has("pos"):
		return WorldObstacles._v2((st as Dictionary).get("pos"))
	return Vector2.INF

## Where the flag of a base stands: on the circle edge, on the side away from the start (see above).
static func flag_spot(pos: Vector2, radius: float, start: Vector2, enemies: Array) -> Vector2:
	var dir := Vector2.ZERO
	var holds_start := start != Vector2.INF and start.distance_to(pos) < radius
	if holds_start:
		var best := INF
		for e in enemies:
			var d := pos.distance_to(e as Vector2)
			if d < best and d > 1.0:
				best = d
				dir = pos - (e as Vector2)
		if dir == Vector2.ZERO:
			dir = pos if pos.length() > 1.0 else start
	elif start != Vector2.INF:
		dir = pos - start
	else:
		dir = pos
	if dir.length() < 0.5:
		dir = Vector2(0.0, -1.0)
	return pos + dir.normalized() * maxf(radius - 1.5, 1.5)

## Draws a flag pole at every base (colour of the owner; set_base_owner recolours). Call once after the build.
func set_bases(bases: Array) -> void:
	var start := _start_pos()
	var enemies: Array = []
	for b in bases:
		var eb: Dictionary = b
		if str(eb.get("owner", "")) == "enemy":
			enemies.append(WorldObstacles._v2(eb.get("pos")))
	for b in bases:
		var bd: Dictionary = b
		var id := str(bd.get("id", ""))
		if id == "" or _bases.has(id):
			continue
		var pos := flag_spot(WorldObstacles._v2(bd.get("pos")), float(bd.get("radius", 10.0)), start, enemies)
		var team := _team_of(str(bd.get("owner", "enemy")))
		var p := {"id": "", "type": "banner_pole", "pos": pos, "yaw": 0.0, "scale": FLAG_SCALE, "params": {"team": team, "width": 1.5, "height": minf(4.0, FLAG_MAX_H / FLAG_SCALE)},
			"seed": id.hash() % 9973 + 1, "team": team}
		var piece := WorldRegistry.build("banner_pole", p, ctx)
		if piece == null:
			continue
		piece.name = "flag_" + id
		_root.add_child(piece)
		_cull_piece(piece)
		_bases[id] = piece

func set_base_owner(id: String, team: int) -> void:
	var p: WorldPiece = _bases.get(id, null) as WorldPiece
	if p != null:
		p.set_team(team)

static func _team_of(owner_name: String) -> int:
	match owner_name:
		"player", "ally":
			return 0
		"enemy":
			return 1
	return -1

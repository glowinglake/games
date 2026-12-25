class_name FxProj
extends FxModule
## Projectile views and element hits (docs/FX_CATALOG.md section 2.6).
##
## Engine side (called through Fx): projectile(p, f) -> id once, move(id, at, dir) every frame, end(id, hit).
## The engine moves the projectile. This file only draws it:
##   - a head (a quad with a procedural shader: fx_proj_arrow, fx_proj_add, fx_proj_mix),
##   - a trail (a ribbon with fx_proj_trail, fed with the last positions; the meteor has a second smoke ribbon),
##   - a small light for the big kinds (3 lights shared by all),
##   - an impact at end(id, true) that is different for each kind (GPU bursts, props rings, ribbons arcs, fx.light).
## At most MAX_LIVE projectiles live at once. When all slots are busy, the oldest dying slot goes first, then the oldest live
## slot of the lowest priority (soldier arrows < other projectiles < projectiles of a fighter). A new soldier arrow never
## takes the slot of a better projectile: it is dropped (projectile returns -1, and move/end ignore -1).
## Entry types: proj_<kind> (a self moving visual) and hit_<element> (a cheap burst on a struck target).

const MAX_LIVE := 24
const NPTS := 12                  # points of a trail (point 0 is the head)
const DYING_T := 0.26             # seconds a trail needs to fade after the end
const MAX_AUTO := 48
const S_FREE := 0
const S_LIVE := 1
const S_DYING := 2
const K_ARROW := 0
const K_WAVE := 1
const K_FIREBALL := 2
const K_TORNADO := 3
const K_BOLT := 4
const K_ORB := 5
const K_TALISMAN := 6
const K_BLADE := 7
const K_ICE := 8
const K_WATER := 9
const K_PETALS := 10
const K_DART := 11
const K_METEOR := 12
const K_SPEAR := 13
const K_BOOMERANG := 14
const KINDS: Array[String] = ["arrow", "wave", "fireball", "tornado", "bolt", "orb", "talisman", "blade", "ice", "water", "petals", "dart", "meteor", "spear", "boomerang"]
const ELEMENT_NAMES: Array[String] = ["fire", "ice", "lightning", "wind", "water", "poison", "light", "dark"]

var _spec := {}
var _rng := RandomNumberGenerator.new()

# per slot data
var _head: Array[MeshInstance3D] = []
var _trail: Array[MeshInstance3D] = []
var _mat_arrow: Array[ShaderMaterial] = []
var _mat_add: Array[ShaderMaterial] = []
var _mat_mix: Array[ShaderMaterial] = []
var _mat_trail: Array[ShaderMaterial] = []
var _hist: Array = []             # PackedVector3Array per slot, point 0 = head
var _pts: Array = []              # PackedVector4Array (24 entries) per slot, uploaded to the trail shader
var _ca: Array[Color] = []
var _cb: Array[Color] = []
var _state := PackedInt32Array()
var _serial := PackedInt32Array()
var _order := PackedInt32Array()
var _kind := PackedInt32Array()
var _sh := PackedInt32Array()     # 0 arrow shader, 1 add, 2 mix
var _prio := PackedInt32Array()
var _placed := PackedInt32Array()
var _has_trail := PackedInt32Array()
var _hit_flag := PackedInt32Array()
var _light_of := PackedInt32Array()
var _smoke_of := PackedInt32Array()
var _age := PackedFloat32Array()
var _dying := PackedFloat32Array()
var _drip := PackedFloat32Array()
var _scale := PackedFloat32Array()
var _tstep := PackedFloat32Array()
var _lbase := PackedFloat32Array()
var _pos := PackedVector3Array()
var _dirv := PackedVector3Array()

var _serial_n := 0
var _spawn_n := 0
var _arrows := 0                  # live arrows and darts
var _nh := 0                      # element hits in this frame
var _gain := 1.0
var _rc_a := Color.WHITE
var _rc_b := Color.WHITE
var _rc_explicit := false
var _autos: Array = []

var _lights: Array[OmniLight3D] = []
var _light_user := PackedInt32Array()
var _smoke_nodes: Array[MeshInstance3D] = []
var _smoke_mats: Array[ShaderMaterial] = []
var _smoke_user := PackedInt32Array()

# base dictionaries of the burst pools (every emit sets all keys that a recipe may change)
var _base_spark := {"dir": Vector3.UP, "cone": 0.8, "cone_pow": 1.0, "speed": Vector2(2.0, 6.0), "gravity": Vector3(0.0, -9.0, 0.0), "drag": 1.5,
	"life": Vector2(0.3, 0.6), "psize": Vector2(0.8, 1.2), "count": 8.0, "stagger": 0.0, "radial": 0.0, "disc_r": 0.0, "swirl": 0.0, "turb": 0.0, "tint": Vector3.ONE}
var _base_flash := {"dir": Vector3.UP, "cone": 0.2, "count": 2.0, "life": Vector2(0.1, 0.14), "psize": Vector2(1.0, 1.4), "tint": Vector3.ONE}
var _base_bit := {"dir": Vector3.UP, "cone": 1.0, "speed": Vector2(2.0, 6.0), "gravity": Vector3(0.0, -9.0, 0.0), "drag": 1.0, "life": Vector2(0.4, 0.8),
	"psize": Vector2(0.7, 1.1), "count": 8.0, "stagger": 0.0, "tint": Vector3.ONE, "tint2": Vector3(-1.0, -1.0, -1.0), "turb": 0.0, "swirl": 0.0, "radial": 0.0, "disc_r": 0.0}
var _base_smoke := {"dir": Vector3.UP, "cone": 0.8, "speed": Vector2(0.4, 1.4), "life": Vector2(0.6, 1.0), "psize": Vector2(0.5, 0.9), "count": 4.0,
	"disc_r": 0.1, "radial": 0.4, "stagger": 0.0}

# ------------------------------------------------------------------------------------------------ setup

func setup(fx_: Fx) -> void:
	super.setup(fx_)
	_rng.seed = 4242
	_build_specs()
	_build_slots()
	_build_lights()
	_build_smoke_ribbons()
	_build_pools()

func _def(kname: String, d: Dictionary) -> void:
	_spec[kname] = d

# Keys: r base hit radius (m); sh shader (0 arrow, 1 add, 2 mix); bb billboard mode; ext half size of the head (m); off_d shift along the flight;
# tilt; int glow; col default color; tm trail ribbon mode (-1 none); tw width (m); tl length (m); ti trail glow; tt trail taper; tg glints;
# smoke (second ribbon); le/lr light energy and range; drip (particles along the path); speed/time defaults of the entry type;
# cost of the entry type; ic cost of the impact.
func _build_specs() -> void:
	_def("arrow", {"r": 0.25, "sh": 0, "bb": 1, "ext": Vector2(1.0, 1.0), "off_d": 0.0, "tilt": 0.0, "int": 1.0, "col": "white", "tm": 0, "tw": 0.05, "tl": 3.2, "ti": 0.8,
		"tt": 1.2, "tg": 0.0, "smoke": false, "le": 0.0, "lr": 0.0, "drip": "", "speed": 34.0, "time": 0.7, "cost": 2.0, "ic": 0.6})
	_def("wave", {"r": 1.0, "sh": 1, "bb": 1, "ext": Vector2(1.6, 1.25), "off_d": 0.3, "tilt": 0.55, "int": 1.3, "col": "lightning", "tm": -1, "tw": 0.0, "tl": 0.0, "ti": 1.0,
		"tt": 1.0, "tg": 0.0, "smoke": false, "le": 1.6, "lr": 5.0, "drip": "", "speed": 22.0, "time": 0.5, "cost": 5.0, "ic": 4.0})
	_def("fireball", {"r": 0.5, "sh": 1, "bb": 0, "ext": Vector2(1.25, 1.25), "off_d": 0.0, "tilt": 0.0, "int": 1.5, "col": "fire", "tm": 3, "tw": 0.34, "tl": 3.4, "ti": 1.4,
		"tt": 1.3, "tg": 0.0, "smoke": false, "le": 2.6, "lr": 6.0, "drip": "ember", "speed": 20.0, "time": 0.7, "cost": 7.0, "ic": 6.0})
	_def("tornado", {"r": 0.9, "sh": 2, "bb": 2, "ext": Vector2(0.95, 1.7), "off_d": 0.0, "tilt": 0.0, "int": 1.0, "col": "wind", "tm": -1, "tw": 0.0, "tl": 0.0, "ti": 1.0,
		"tt": 1.0, "tg": 0.0, "smoke": false, "le": 0.0, "lr": 0.0, "drip": "dust", "speed": 9.0, "time": 1.6, "cost": 8.0, "ic": 3.0})
	_def("bolt", {"r": 0.3, "sh": 1, "bb": 1, "ext": Vector2(1.5, 0.55), "off_d": 0.2, "tilt": 0.0, "int": 1.5, "col": "lightning", "tm": -1, "tw": 0.0, "tl": 0.0, "ti": 1.0,
		"tt": 1.0, "tg": 0.0, "smoke": false, "le": 2.4, "lr": 6.0, "drip": "", "speed": 40.0, "time": 0.4, "cost": 5.0, "ic": 4.0})
	_def("orb", {"r": 0.5, "sh": 1, "bb": 0, "ext": Vector2(1.05, 1.05), "off_d": 0.0, "tilt": 0.0, "int": 1.4, "col": "purple", "tm": 8, "tw": 0.3, "tl": 2.2, "ti": 1.0,
		"tt": 1.0, "tg": 0.0, "smoke": false, "le": 1.8, "lr": 5.0, "drip": "", "speed": 16.0, "time": 0.8, "cost": 6.0, "ic": 4.0})
	_def("talisman", {"r": 0.35, "sh": 1, "bb": 1, "ext": Vector2(0.62, 0.36), "off_d": 0.0, "tilt": 0.0, "int": 1.3, "col": "gold", "tm": 7, "tw": 0.12, "tl": 1.6, "ti": 0.8,
		"tt": 1.0, "tg": 0.6, "smoke": false, "le": 1.0, "lr": 3.0, "drip": "gold", "speed": 15.0, "time": 0.8, "cost": 4.0, "ic": 4.0})
	_def("blade", {"r": 0.5, "sh": 1, "bb": 0, "ext": Vector2(0.95, 0.95), "off_d": 0.0, "tilt": 0.0, "int": 1.3, "col": "white", "tm": 4, "tw": 0.22, "tl": 2.2, "ti": 0.7,
		"tt": 1.0, "tg": 0.0, "smoke": false, "le": 0.0, "lr": 0.0, "drip": "", "speed": 18.0, "time": 0.8, "cost": 4.0, "ic": 3.0})
	_def("ice", {"r": 0.4, "sh": 1, "bb": 1, "ext": Vector2(1.1, 0.45), "off_d": 0.0, "tilt": 0.0, "int": 1.2, "col": "ice", "tm": 0, "tw": 0.14, "tl": 2.6, "ti": 1.0,
		"tt": 1.0, "tg": 1.0, "smoke": false, "le": 1.1, "lr": 4.0, "drip": "", "speed": 24.0, "time": 0.6, "cost": 5.0, "ic": 4.0})
	_def("water", {"r": 0.5, "sh": 2, "bb": 0, "ext": Vector2(1.15, 1.15), "off_d": 0.0, "tilt": 0.0, "int": 1.0, "col": "water", "tm": 5, "tw": 0.3, "tl": 2.4, "ti": 1.0,
		"tt": 1.0, "tg": 0.0, "smoke": false, "le": 0.0, "lr": 0.0, "drip": "", "speed": 17.0, "time": 0.7, "cost": 5.0, "ic": 4.0})
	_def("petals", {"r": 0.5, "sh": 1, "bb": 0, "ext": Vector2(1.05, 1.05), "off_d": 0.0, "tilt": 0.0, "int": 1.2, "col": "pink", "tm": 7, "tw": 0.26, "tl": 2.4, "ti": 0.9,
		"tt": 1.0, "tg": 0.8, "smoke": false, "le": 1.0, "lr": 4.0, "drip": "pink", "speed": 14.0, "time": 0.9, "cost": 5.0, "ic": 4.0})
	_def("dart", {"r": 0.15, "sh": 0, "bb": 1, "ext": Vector2(1.0, 1.0), "off_d": 0.0, "tilt": 0.0, "int": 1.0, "col": "white", "tm": -1, "tw": 0.0, "tl": 0.0, "ti": 1.0,
		"tt": 1.0, "tg": 0.0, "smoke": false, "le": 0.0, "lr": 0.0, "drip": "", "speed": 44.0, "time": 0.5, "cost": 1.5, "ic": 0.8})
	_def("meteor", {"r": 1.0, "sh": 2, "bb": 0, "ext": Vector2(2.6, 2.6), "off_d": 0.0, "tilt": 0.0, "int": 1.2, "col": "fire", "tm": 3, "tw": 0.75, "tl": 7.0, "ti": 1.3,
		"tt": 1.8, "tg": 0.0, "smoke": true, "le": 4.5, "lr": 11.0, "drip": "ember", "speed": 24.0, "time": 0.9, "cost": 12.0, "ic": 12.0})
	_def("spear", {"r": 0.3, "sh": 1, "bb": 1, "ext": Vector2(1.9, 0.3), "off_d": 0.0, "tilt": 0.0, "int": 1.2, "col": "white", "tm": 0, "tw": 0.05, "tl": 3.0, "ti": 0.6,
		"tt": 1.2, "tg": 0.0, "smoke": false, "le": 0.0, "lr": 0.0, "drip": "", "speed": 30.0, "time": 0.5, "cost": 3.0, "ic": 3.0})
	_def("boomerang", {"r": 0.8, "sh": 1, "bb": 0, "ext": Vector2(1.3, 1.3), "off_d": 0.0, "tilt": 0.0, "int": 1.3, "col": "gold", "tm": -1, "tw": 0.0, "tl": 0.0, "ti": 1.0,
		"tt": 1.0, "tg": 0.0, "smoke": false, "le": 0.0, "lr": 0.0, "drip": "", "speed": 14.0, "time": 1.0, "cost": 5.0, "ic": 3.0})

func _build_slots() -> void:
	var quad := QuadMesh.new()
	quad.size = Vector2.ONE
	var noise := Fx.noise_fbm()
	var grid := FxRibbons.grid()
	_state.resize(MAX_LIVE)
	_serial.resize(MAX_LIVE)
	_order.resize(MAX_LIVE)
	_kind.resize(MAX_LIVE)
	_sh.resize(MAX_LIVE)
	_prio.resize(MAX_LIVE)
	_placed.resize(MAX_LIVE)
	_has_trail.resize(MAX_LIVE)
	_hit_flag.resize(MAX_LIVE)
	_light_of.resize(MAX_LIVE)
	_smoke_of.resize(MAX_LIVE)
	_age.resize(MAX_LIVE)
	_dying.resize(MAX_LIVE)
	_drip.resize(MAX_LIVE)
	_scale.resize(MAX_LIVE)
	_tstep.resize(MAX_LIVE)
	_lbase.resize(MAX_LIVE)
	_pos.resize(MAX_LIVE)
	_dirv.resize(MAX_LIVE)
	for i in MAX_LIVE:
		_state[i] = S_FREE
		_light_of[i] = -1
		_smoke_of[i] = -1
		_dirv[i] = Vector3.FORWARD
		_scale[i] = 1.0
		_ca.append(Color.WHITE)
		_cb.append(Color.WHITE)
		var h := MeshInstance3D.new()
		h.mesh = quad
		h.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		h.extra_cull_margin = 6.0
		h.visible = false
		fx.add_child(h)
		_head.append(h)
		_mat_arrow.append(fx.sm("fx_proj_arrow"))
		_mat_add.append(fx.sm("fx_proj_add", {"noise": noise}))
		_mat_mix.append(fx.sm("fx_proj_mix", {"noise": noise}))
		var t := MeshInstance3D.new()
		t.mesh = grid
		t.top_level = true
		t.custom_aabb = AABB(Vector3(-300, -60, -300), Vector3(600, 120, 600))
		t.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var tm := fx.sm("fx_proj_trail", {"noise": noise, "t": 0.3, "count": NPTS})
		t.material_override = tm
		t.visible = false
		fx.add_child(t)
		t.global_transform = Transform3D.IDENTITY
		_trail.append(t)
		_mat_trail.append(tm)
		var hp := PackedVector3Array()
		hp.resize(NPTS)
		_hist.append(hp)
		var pp := PackedVector4Array()
		pp.resize(24)
		_pts.append(pp)

func _build_lights() -> void:
	_light_user.resize(3)
	for i in 3:
		var l := OmniLight3D.new()
		l.shadow_enabled = false
		l.light_energy = 0.0
		l.visible = false
		fx.add_child(l)
		_lights.append(l)
		_light_user[i] = -1

func _build_smoke_ribbons() -> void:
	var noise := Fx.noise_fbm()
	var grid := FxRibbons.grid()
	_smoke_user.resize(3)
	for i in 3:
		var t := MeshInstance3D.new()
		t.mesh = grid
		t.top_level = true
		t.custom_aabb = AABB(Vector3(-300, -60, -300), Vector3(600, 120, 600))
		t.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var tm := fx.sm("fx_proj_trailmix", {"noise": noise, "t": 0.3, "count": NPTS, "mode": 10})
		t.material_override = tm
		t.visible = false
		fx.add_child(t)
		t.global_transform = Transform3D.IDENTITY
		_smoke_nodes.append(t)
		_smoke_mats.append(tm)
		_smoke_user[i] = -1

func _build_pools() -> void:
	var noise := Fx.noise_fbm()
	var white := Color(1, 1, 1)
	var grey := Color(0.75, 0.75, 0.75)
	# spark streaks. The color comes from the tint of the burst.
	var m_spark := fx.sm("fx_spark", {"hot": white, "cold": grey, "boost": 3.0, "width": 0.022, "stretch": 0.06, "flicker": 0.3})
	fx.pool_new("pj_spark", 12, 32, 0.95, fx.quad_mesh(m_spark), {"gravity": Vector3(0, -9, 0), "drag": 1.5, "bounce": 0.3})
	var m_ember := fx.sm("fx_spark", {"hot": white, "cold": grey, "boost": 2.6, "width": 0.032, "stretch": 0.02, "min_len": 0.06, "flicker": 0.8})
	fx.pool_new("pj_ember", 8, 44, 1.15, fx.quad_mesh(m_ember), {"gravity": Vector3(0, 1.5, 0), "drag": 1.4})
	var m_streak := fx.sm("fx_spark", {"hot": white, "cold": grey, "boost": 1.6, "width": 0.012, "stretch": 0.09, "min_len": 0.35, "flicker": 0.0})
	fx.pool_new("pj_streak", 6, 20, 0.8, fx.quad_mesh(m_streak), {"gravity": Vector3.ZERO, "drag": 2.5})
	var m_trail := fx.sm("fx_spark", {"hot": white, "cold": grey, "boost": 2.4, "width": 0.026, "stretch": 0.03, "min_len": 0.07, "flicker": 0.7})
	fx.pool_new("pj_trailspark", 10, 6, 0.85, fx.quad_mesh(m_trail), {"gravity": Vector3.ZERO, "drag": 1.5})
	# flashes
	var m_flash := fx.sm("fx_flash", {"hot": white, "edge": grey, "rays": 6.0})
	fx.pool_new("pj_flash", 8, 3, 0.3, fx.quad_mesh(m_flash), {"gravity": Vector3.ZERO, "drag": 4.0, "speed": Vector2(0.0, 0.2)})
	var m_flare := fx.sm("fx_flash", {"hot": white, "edge": grey, "rays": 12.0})
	fx.pool_new("pj_flare", 4, 3, 0.45, fx.quad_mesh(m_flare), {"gravity": Vector3.ZERO, "drag": 3.0, "speed": Vector2(0.0, 0.2)})
	# shaped pieces: shard petal leaf drop bubble lick paper
	_bit_pool("pj_shard", 6, 18, 1.1, 0, 0.14, 8.0, 1.4, {"gravity": Vector3(0, -12, 0), "drag": 0.8})
	_bit_pool("pj_petal", 4, 20, 1.7, 1, 0.16, 5.0, 1.3, {"gravity": Vector3(0, -2.0, 0), "drag": 1.4, "turb": 4.0})
	_bit_pool("pj_leaf", 4, 12, 1.4, 2, 0.15, 6.0, 1.3, {"gravity": Vector3(0, -1.5, 0), "drag": 1.6, "turb": 6.0})
	_bit_pool("pj_drop", 6, 20, 1.0, 3, 0.12, 0.0, 1.5, {"gravity": Vector3(0, -11, 0), "drag": 0.5})
	_bit_pool("pj_bubble", 3, 10, 1.2, 4, 0.12, 0.0, 1.5, {"gravity": Vector3(0, 1.2, 0), "drag": 1.0, "turb": 2.0})
	_bit_pool("pj_lick", 6, 10, 0.75, 5, 0.22, 0.0, 1.5, {"gravity": Vector3(0, 2.0, 0), "drag": 1.8})
	_bit_pool("pj_paper", 3, 12, 1.4, 6, 0.13, 7.0, 1.3, {"gravity": Vector3(0, -1.8, 0), "drag": 1.3, "turb": 5.0})
	# smoke and mist (alpha blend)
	var sd := fx.smoke_material(Color(0.5, 0.2, 0.8), Color(0.05, 0.02, 0.08), 0.75, 1.4)
	fx.pool_new("pj_smoke_dark", 4, 8, 1.3, fx.quad_mesh(sd), {"gravity": Vector3(0, 0.5, 0), "drag": 2.0, "turb": 1.5})
	var sg := fx.smoke_material(Color(0.55, 0.95, 0.25), Color(0.08, 0.28, 0.05), 0.6, 1.2)
	fx.pool_new("pj_smoke_green", 4, 8, 1.3, fx.quad_mesh(sg), {"gravity": Vector3(0, 0.6, 0), "drag": 2.0, "turb": 1.5})
	var sa := fx.smoke_material(Color(0.5, 0.42, 0.36), Color(0.08, 0.07, 0.07), 0.7, 1.4)
	fx.pool_new("pj_smoke_ash", 3, 12, 1.5, fx.quad_mesh(sa), {"gravity": Vector3(0, 0.7, 0), "drag": 1.6, "turb": 1.5})
	var sm := fx.smoke_material(Color(0.85, 0.93, 1.0), Color(0.45, 0.55, 0.7), 0.32, 1.2)
	fx.pool_new("pj_mist", 4, 8, 1.1, fx.quad_mesh(sm), {"gravity": Vector3(0, 0.3, 0), "drag": 2.2, "turb": 1.0})
	# rings
	var rq := QuadMesh.new()
	rq.size = Vector2.ONE
	fx.props.pool("pj_ring", 10, rq, "fx_impact_ring", {"noise": noise})
	fx.ribbons.pool("pj_arc", 12)

func _bit_pool(pname: String, n: int, amount: int, life: float, shape: int, bsize: float, spin: float, gain_: float, defaults: Dictionary) -> void:
	var mat := fx.sm("fx_impact_bit", {"noise": Fx.noise_fbm(), "shape": shape, "size": bsize, "spin": spin, "gain": gain_})
	fx.pool_new(pname, n, amount, life, fx.quad_mesh(mat), defaults)

# ------------------------------------------------------------------------------------------------ register

func register(types: Dictionary, _presets: Dictionary) -> void:
	for kname in KINDS:
		var kk: String = kname
		types["proj_" + kk] = func(e: Dictionary, f: Node3D) -> void: _proj_entry(e, f, kk)
	for el in ELEMENT_NAMES:
		var en: String = el
		types["hit_" + en] = func(e: Dictionary, f: Node3D) -> void: _hit_entry(e, f, en)

# ------------------------------------------------------------------------------------------------ engine API

func projectile(p: Dictionary, f: Node3D) -> int:
	var kname := String(p.get("kind", "orb"))
	var ki := KINDS.find(kname)
	if ki < 0:
		kname = "orb"
		ki = K_ORB
	var sp: Dictionary = _spec[kname]
	var prio := 1
	if f != null:
		prio = 2
	elif ki == K_ARROW:
		prio = 0
	var s := _alloc(prio)
	if s < 0:
		return -1
	var base_r := float(sp["r"])
	var rad := float(p.get("radius", base_r))
	var sc := clampf(rad / base_r, 0.6, 3.0) * float(p.get("size", 1.0))
	_gain = float(p.get("intensity", 1.0))
	_resolve_colors(p, f, sp)
	_serial_n = (_serial_n + 1) & 0xffffff
	_spawn_n = (_spawn_n + 1) & 0xffffff
	_serial[s] = _serial_n
	_order[s] = _spawn_n
	_state[s] = S_LIVE
	_kind[s] = ki
	_sh[s] = int(sp["sh"])
	_prio[s] = prio
	_placed[s] = 0
	_age[s] = 0.0
	_dying[s] = 0.0
	_drip[s] = 0.0
	_scale[s] = sc
	_hit_flag[s] = 0
	_ca[s] = _rc_a
	_cb[s] = _rc_b
	_has_trail[s] = 0
	if ki == K_ARROW or ki == K_DART:
		_arrows += 1
	match int(sp["sh"]):
		0:
			_cfg_arrow(s, ki, sc)
		1:
			_cfg_add(s, sp, ki, sc)
		_:
			_cfg_mix(s, sp, ki, sc)
	_cfg_trail(s, sp, sc, prio)
	_cfg_light(s, sp, prio)
	var id := (_serial_n << 5) | s
	var at0: Variant = p.get("pos")
	if at0 is Vector3:
		var a3: Vector3 = at0
		var d0: Variant = p.get("dir")
		var dd := Vector3.FORWARD
		if d0 is Vector3:
			dd = d0
		_place(s, a3, dd)
	return id

func move(id: int, at: Vector3, d: Vector3) -> void:
	var s := _slot_of(id)
	if s < 0 or _state[s] != S_LIVE:
		return
	_place(s, at, d)

func end(id: int, hit: bool) -> void:
	var s := _slot_of(id)
	if s < 0 or _state[s] != S_LIVE:
		return
	if hit and _placed[s] == 1:
		_impact_at(_kind[s], _pos[s], _dirv[s], _scale[s], _ca[s], _cb[s], _prio[s])
	_leave_live(s)
	_free_light(s)
	if _has_trail[s] == 1 and _placed[s] == 1:
		_state[s] = S_DYING
		_dying[s] = 0.0
		_hit_flag[s] = 1 if hit else 0
		if hit or _sh[s] == 0:
			_head[s].visible = false
	else:
		_release(s)

func tick(dt: float, _real: float) -> void:
	_nh = 0
	var drippers := 0
	for i in MAX_LIVE:
		var st := _state[i]
		if st == S_FREE:
			continue
		if st == S_DYING:
			_tick_dying(i, dt)
			continue
		if _placed[i] == 0:
			continue
		var ki := _kind[i]
		if _sh[i] != 0:
			_age[i] += dt
			var hm: ShaderMaterial = _mat_add[i] if _sh[i] == 1 else _mat_mix[i]
			hm.set_shader_parameter("age", _age[i])
		if _has_trail[i] == 1:
			_trail_upload(i, 1.0)
			_mat_trail[i].set_shader_parameter("age", _age[i])
		var li := _light_of[i]
		if li >= 0:
			var lt := _lights[li]
			lt.global_position = _pos[i] + Vector3(0, 0.1, 0)
			var ramp := minf(_age[i] / 0.12, 1.0)
			var fl := 1.0
			if ki == K_FIREBALL or ki == K_METEOR:
				fl = 0.85 + 0.15 * sin(_age[i] * 47.0 + float(i)) + 0.08 * sin(_age[i] * 83.0)
			lt.light_energy = _lbase[i] * ramp * fl
		var dk := _spec_drip(ki)
		if dk != "" and fx.quality > 0.35 and drippers < 3:
			drippers += 1
			_drip[i] += dt
			if _drip[i] >= (0.2 if dk == "dust" else 0.085):
				_drip[i] = 0.0
				_emit_drip(i, dk)
	_tick_autos(dt)

func clear() -> void:
	for i in MAX_LIVE:
		if _state[i] != S_FREE:
			_release(i)
	_autos.clear()
	_arrows = 0
	for i in _lights.size():
		_lights[i].visible = false
		_lights[i].light_energy = 0.0
		_light_user[i] = -1

# ------------------------------------------------------------------------------------------------ slots

func _slot_of(id: int) -> int:
	if id < 0:
		return -1
	var s := id & 31
	if s >= MAX_LIVE:
		return -1
	if _state[s] == S_FREE or _serial[s] != (id >> 5):
		return -1
	return s

# Picks a slot: a free one, else the oldest dying one, else the oldest live one of the lowest priority.
# Returns -1 when every live slot is better than the new projectile.
func _alloc(prio: int) -> int:
	var best := -1
	var best_score := 1 << 40
	for i in MAX_LIVE:
		var st := _state[i]
		if st == S_FREE:
			return i
		var score := _order[i] - (1 << 30) if st == S_DYING else _prio[i] * 0x1000000 + _order[i]
		if score < best_score:
			best_score = score
			best = i
	if _state[best] == S_LIVE and _prio[best] > prio:
		return -1
	_release(best)
	return best

func _leave_live(s: int) -> void:
	if _state[s] == S_LIVE and (_kind[s] == K_ARROW or _kind[s] == K_DART):
		_arrows = maxi(_arrows - 1, 0)

func _release(s: int) -> void:
	_leave_live(s)
	_free_light(s)
	var sm := _smoke_of[s]
	if sm >= 0:
		_smoke_nodes[sm].visible = false
		_smoke_user[sm] = -1
		_smoke_of[s] = -1
	_head[s].visible = false
	_trail[s].visible = false
	_has_trail[s] = 0
	_state[s] = S_FREE

func _free_light(s: int) -> void:
	var li := _light_of[s]
	if li >= 0:
		_lights[li].visible = false
		_lights[li].light_energy = 0.0
		_light_user[li] = -1
		_light_of[s] = -1

func _resolve_colors(p: Dictionary, f: Node3D, sp: Dictionary) -> void:
	_rc_explicit = false
	var cv: Variant = p.get("color", "")
	var el := String(p.get("element", "none"))
	if cv is Color:
		_rc_a = cv as Color
		_rc_explicit = true
	elif cv is Array:
		_rc_a = fx.col({"color": cv}, "color", f, "fx")
		_rc_explicit = true
	elif String(cv) != "":
		_rc_a = fx.col({"color": String(cv)}, "color", f, "fx")
		_rc_explicit = true
	elif el != "" and el != "none":
		_rc_a = fx.col({"color": el}, "color", f, "fx")
	else:
		_rc_a = fx.col({"color": String(sp["col"])}, "color", f, "fx")
	var c2: Variant = p.get("color2", "")
	if c2 is Color:
		_rc_b = c2 as Color
	elif c2 is Array or (c2 is String and String(c2) != ""):
		_rc_b = fx.col({"color2": c2}, "color2", f, "fx2")
	else:
		_rc_b = _rc_a.lerp(Color.WHITE, 0.55)

func _cfg_arrow(s: int, ki: int, sc: float) -> void:
	var m := _mat_arrow[s]
	var dart := ki == K_DART
	var ln := (0.42 if dart else 0.95) * sc
	var st := (0.5 if dart else 1.1) * sc
	var tip := 0.12 * sc
	m.set_shader_parameter("style", 1 if dart else 0)
	m.set_shader_parameter("len", ln)
	m.set_shader_parameter("wid", (0.007 if dart else 0.013) * maxf(sc, 0.8))
	m.set_shader_parameter("streak", st)
	m.set_shader_parameter("ext", Vector2(ln * 0.5 + (tip + st) * 0.5, 0.12 * sc))
	m.set_shader_parameter("off_d", (tip - st) * 0.5)
	m.set_shader_parameter("shaft_col", Color(0.8, 0.85, 0.9) if dart else Color(0.55, 0.38, 0.2))
	if _rc_explicit:
		m.set_shader_parameter("tip_col", _cb[s])
		m.set_shader_parameter("glow_col", _ca[s])
	else:
		m.set_shader_parameter("tip_col", Color(1.0, 0.95, 0.8))
		m.set_shader_parameter("glow_col", Color(1.0, 0.82, 0.55))
	m.set_shader_parameter("intensity", _gain)
	m.set_shader_parameter("fade", 1.0)
	_head[s].material_override = m

func _cfg_add(s: int, sp: Dictionary, ki: int, sc: float) -> void:
	var m := _mat_add[s]
	var ext: Vector2 = sp["ext"]
	m.set_shader_parameter("kind", ki)
	m.set_shader_parameter("bb", int(sp["bb"]))
	m.set_shader_parameter("ext", ext * sc)
	m.set_shader_parameter("off_d", float(sp["off_d"]) * sc)
	m.set_shader_parameter("off_y", 0.0)
	m.set_shader_parameter("tilt", float(sp["tilt"]))
	m.set_shader_parameter("intensity", float(sp["int"]) * _gain)
	m.set_shader_parameter("seed", _rng.randf() * 20.0)
	m.set_shader_parameter("col_a", _ca[s])
	m.set_shader_parameter("col_b", _cb[s])
	m.set_shader_parameter("age", 0.0)
	m.set_shader_parameter("fade", 1.0)
	_head[s].material_override = m

func _cfg_mix(s: int, sp: Dictionary, ki: int, sc: float) -> void:
	var m := _mat_mix[s]
	var ext: Vector2 = sp["ext"]
	m.set_shader_parameter("kind", ki)
	m.set_shader_parameter("bb", int(sp["bb"]))
	m.set_shader_parameter("ext", ext * sc)
	m.set_shader_parameter("off_d", 0.0)
	m.set_shader_parameter("off_y", ext.y * sc + 0.02 if ki == K_TORNADO else 0.0)
	m.set_shader_parameter("tilt", 0.0)
	m.set_shader_parameter("intensity", float(sp["int"]) * _gain)
	m.set_shader_parameter("seed", _rng.randf() * 20.0)
	m.set_shader_parameter("col_a", _ca[s])
	m.set_shader_parameter("col_b", _cb[s])
	var dark := Color(_ca[s].r * 0.25, _ca[s].g * 0.25, _ca[s].b * 0.25)
	if ki == K_WATER:
		dark = Color(_ca[s].r * 0.3, _ca[s].g * 0.3, _ca[s].b * 0.45)
	elif ki == K_METEOR:
		dark = Color(0.36, 0.26, 0.2)
	m.set_shader_parameter("col_c", dark)
	m.set_shader_parameter("age", 0.0)
	m.set_shader_parameter("fade", 1.0)
	_head[s].material_override = m

func _cfg_trail(s: int, sp: Dictionary, sc: float, prio: int) -> void:
	var tm := int(sp["tm"])
	if tm < 0:
		return
	var ki := _kind[s]
	if ki == K_ARROW and (prio < 2 or _arrows > 10):
		return
	if fx.quality < 0.25 and prio < 2:
		return
	var m := _mat_trail[s]
	var tl := float(sp["tl"]) * sc
	_tstep[s] = maxf(tl / float(NPTS - 1), 0.02)
	m.set_shader_parameter("mode", tm)
	m.set_shader_parameter("width", float(sp["tw"]) * sc)
	m.set_shader_parameter("intensity", float(sp["ti"]) * _gain)
	m.set_shader_parameter("seed", _rng.randf() * 10.0)
	m.set_shader_parameter("col_a", _cb[s])
	m.set_shader_parameter("col_b", _ca[s])
	m.set_shader_parameter("col_c", Color(_ca[s].r * 0.45, _ca[s].g * 0.45, _ca[s].b * 0.45))
	m.set_shader_parameter("taper", float(sp["tt"]))
	m.set_shader_parameter("glint", float(sp["tg"]))
	m.set_shader_parameter("fade", 1.0)
	m.set_shader_parameter("age", 0.0)
	_has_trail[s] = 1
	if bool(sp["smoke"]):
		for i in _smoke_nodes.size():
			if _smoke_user[i] < 0:
				_smoke_user[i] = s
				_smoke_of[s] = i
				var sm := _smoke_mats[i]
				sm.set_shader_parameter("width", float(sp["tw"]) * sc * 1.25)
				sm.set_shader_parameter("intensity", 1.0)
				sm.set_shader_parameter("seed", _rng.randf() * 10.0)
				sm.set_shader_parameter("col_a", Color(0.2, 0.17, 0.15))
				sm.set_shader_parameter("col_b", Color(0.12, 0.1, 0.09))
				sm.set_shader_parameter("col_c", Color(0.06, 0.05, 0.05))
				sm.set_shader_parameter("taper", 0.8)
				sm.set_shader_parameter("fade", 1.0)
				sm.set_shader_parameter("age", 0.0)
				break

func _cfg_light(s: int, sp: Dictionary, prio: int) -> void:
	var le := float(sp["le"])
	if le <= 0.0 or prio < 2 or fx.quality < 0.3:
		return
	for i in _lights.size():
		if _light_user[i] < 0:
			_light_user[i] = s
			_light_of[s] = i
			var lt := _lights[i]
			lt.light_color = _ca[s].lerp(Color.WHITE, 0.2)
			lt.omni_range = float(sp["lr"]) * clampf(_scale[s], 0.8, 1.6)
			_lbase[s] = le * clampf(_scale[s], 0.8, 1.6)
			lt.light_energy = 0.0
			lt.visible = false
			return

func _spec_drip(ki: int) -> String:
	if ki == K_FIREBALL or ki == K_METEOR:
		return "ember"
	if ki == K_TALISMAN:
		return "gold"
	if ki == K_PETALS:
		return "pink"
	if ki == K_TORNADO:
		return "dust"
	return ""

# ------------------------------------------------------------------------------------------------ placing and trails

func _place(s: int, at: Vector3, d: Vector3) -> void:
	var dn := _dirv[s]
	if d.length() > 0.001:
		dn = d.normalized()
	_dirv[s] = dn
	_pos[s] = at
	var hp := at
	if _kind[s] == K_TORNADO:
		hp = Vector3(at.x, 0.02, at.z)
	var zx := dn.cross(Vector3.UP)
	if zx.length() < 0.001:
		zx = Vector3.RIGHT
	zx = zx.normalized()
	var yx := zx.cross(dn)
	var head := _head[s]
	head.global_transform = Transform3D(Basis(dn, yx, zx), hp)
	if _placed[s] == 0:
		_placed[s] = 1
		head.visible = true
		var li := _light_of[s]
		if li >= 0:
			_lights[li].visible = true
		if _has_trail[s] == 1:
			var h: PackedVector3Array = _hist[s]
			for i in NPTS:
				h[i] = at - dn * (0.03 * float(i))
			_hist[s] = h
			_trail[s].visible = true
			var sm := _smoke_of[s]
			if sm >= 0:
				_smoke_nodes[sm].visible = true
	elif _has_trail[s] == 1:
		_hist_push(s, at)

func _hist_push(s: int, at: Vector3) -> void:
	var h: PackedVector3Array = _hist[s]
	var stp := _tstep[s]
	var last := h[1]
	var n := 0
	while n < NPTS and last.distance_to(at) >= stp:
		last = last + (at - last).normalized() * stp
		var i := NPTS - 1
		while i > 1:
			h[i] = h[i - 1]
			i -= 1
		h[1] = last
		n += 1
	h[0] = at
	_hist[s] = h

func _trail_upload(s: int, fadek: float) -> void:
	var h: PackedVector3Array = _hist[s]
	var pp: PackedVector4Array = _pts[s]
	for i in NPTS:
		var u := float(i) / float(NPTS - 1)
		var w := pow(1.0 - u, 0.75) * 0.85 * fadek
		pp[i] = Vector4(h[i].x, h[i].y, h[i].z, w)
	_pts[s] = pp
	_mat_trail[s].set_shader_parameter("pts", pp)
	var sm := _smoke_of[s]
	if sm >= 0:
		_smoke_mats[sm].set_shader_parameter("pts", pp)
		_smoke_mats[sm].set_shader_parameter("age", _age[s])

func _tick_dying(i: int, dt: float) -> void:
	_dying[i] += dt
	var k := _dying[i] / DYING_T
	if k >= 1.0:
		_release(i)
		return
	if _has_trail[i] == 1:
		var h: PackedVector3Array = _hist[i]
		var a := clampf(dt * 9.0, 0.0, 1.0)
		for j in range(1, NPTS):
			h[j] = h[j].lerp(h[0], a)
		_hist[i] = h
		_age[i] += dt
		_trail_upload(i, 1.0 - k)
		var m := _mat_trail[i]
		m.set_shader_parameter("fade", 1.0 - k)
		m.set_shader_parameter("age", _age[i])
		var sm := _smoke_of[i]
		if sm >= 0:
			_smoke_mats[sm].set_shader_parameter("fade", 1.0 - k)
	if _hit_flag[i] == 0 and _sh[i] != 0 and _head[i].visible:
		var hm: ShaderMaterial = _mat_add[i] if _sh[i] == 1 else _mat_mix[i]
		var hf := 1.0 - k * 4.0
		if hf <= 0.0:
			_head[i].visible = false
		else:
			hm.set_shader_parameter("fade", hf)

func _emit_drip(i: int, dk: String) -> void:
	var dn := _dirv[i]
	var at := _pos[i] - dn * 0.25 * _scale[i]
	var tint := _lin(_ca[i], 1.0)
	var o := {"dir": -dn, "cone": 0.9, "speed": Vector2(0.3, 1.6), "count": 3.0, "life": Vector2(0.35, 0.7), "psize": Vector2(0.5, 0.9),
		"gravity": Vector3(0, 0.8, 0), "drag": 1.5, "tint": tint, "stagger": 0.03, "disc_r": 0.12 * _scale[i]}
	var pool := "pj_trailspark"
	if dk == "gold":
		o["gravity"] = Vector3(0, -0.5, 0)
		o["tint"] = _lin(_ca[i].lerp(Color(1, 0.85, 0.35), 0.5), 1.1)
	elif dk == "pink":
		o["gravity"] = Vector3(0, -0.8, 0)
		o["tint"] = _lin(_ca[i].lerp(Color.WHITE, 0.25), 1.0)
	elif dk == "dust":
		fx.step(Vector3(at.x, 0.0, at.z), 1.0)
		return
	elif dk == "ember":
		o["tint"] = _lin(_ca[i].lerp(_cb[i], 0.3), 1.2)
		o["count"] = 3.0 if _kind[i] == K_FIREBALL else 5.0
	fx.emit(pool, at, o)

# ------------------------------------------------------------------------------------------------ helpers

func _lin(c: Color, g: float) -> Vector3:
	var l := c.srgb_to_linear()
	return Vector3(l.r, l.g, l.b) * g

func _n(n: float, q: float) -> float:
	return maxf(1.0, roundf(n * q))

# One burst: the base dictionary of the pool family plus the overrides of the recipe.
func _b(base: Dictionary, pool: String, at: Vector3, o: Dictionary) -> void:
	var d := base.duplicate()
	for k in o:
		d[k] = o[k]
	fx.emit(pool, at, d)

func _ring(at: Vector3, style: int, s0: float, s1: float, time: float, ca: Color, cb: Color, tilt: float) -> void:
	fx.props.add("pj_ring", {"pos": at, "dur": time, "s0": s0, "s1": s1,
		"u": {"style": style, "tilt": tilt, "col_a": ca, "col_b": cb, "seed": _rng.randf() * 10.0, "intensity": 1.2}})

# A short jagged arc of lightning from `at`, going roughly along `dv` with some random turn.
func _arc(at: Vector3, dv: Vector3, length: float, ca: Color) -> void:
	var out := (dv * 0.35 + Vector3(_rng.randf_range(-1.0, 1.0), _rng.randf_range(-0.1, 1.0), _rng.randf_range(-1.0, 1.0))).normalized()
	var side := out.cross(Vector3.UP)
	if side.length() < 0.01:
		side = Vector3.RIGHT
	side = side.normalized()
	var pts := PackedVector4Array()
	for i in 6:
		var u := float(i) / 5.0
		var jit := side * _rng.randf_range(-1.0, 1.0) * length * 0.14 * sin(u * PI) + Vector3.UP * _rng.randf_range(-1.0, 1.0) * length * 0.1 * sin(u * PI)
		var pp := at + out * length * u + jit
		pts.append(Vector4(pp.x, pp.y, pp.z, 1.0 - 0.55 * u))
	fx.ribbons.add("pj_arc", {"mode": 1, "dur": 0.17, "width": 0.07, "intensity": 2.0, "points": pts,
		"col_a": Color(1, 1, 1), "col_b": ca.lerp(Color(0.6, 0.75, 1.0), 0.4), "col_c": Color(ca.r * 0.3, ca.g * 0.3, ca.b * 0.6)})

# ------------------------------------------------------------------------------------------------ impacts of projectiles

func _impact_at(ki: int, at: Vector3, dv: Vector3, sc: float, ca: Color, cb: Color, prio: int) -> void:
	var sp: Dictionary = _spec[KINDS[ki]]
	var q := fx.admit(float(sp["ic"]), prio)
	if q < 0.15 and prio < 2:
		return
	var tc := _lin(ca, 1.0)
	var th := _lin(ca.lerp(cb, 0.6), 1.0)
	var ground := Vector3(at.x, 0.0, at.z)
	match ki:
		K_ARROW:
			if q > 0.5 and _arrows < 12:
				_b(_base_spark, "pj_spark", at, {"dir": (-dv + Vector3.UP * 0.6).normalized(), "cone": 0.9, "speed": Vector2(1.5, 5.0), "count": _n(5.0, q),
					"life": Vector2(0.15, 0.3), "psize": Vector2(0.5, 0.9), "tint": Vector3(1.0, 0.8, 0.45)})
		K_DART:
			if q > 0.5:
				_b(_base_spark, "pj_spark", at, {"dir": (-dv + Vector3.UP * 0.5).normalized(), "cone": 0.8, "speed": Vector2(1.5, 4.0), "count": _n(3.0, q),
					"life": Vector2(0.12, 0.25), "psize": Vector2(0.5, 0.8), "tint": th})
		K_WAVE:
			_b(_base_spark, "pj_spark", at, {"dir": dv, "cone": 1.3, "cone_pow": 0.8, "speed": Vector2(3.0, 11.0), "count": _n(18.0, q), "life": Vector2(0.25, 0.55),
				"psize": Vector2(0.7, 1.3), "tint": tc, "gravity": Vector3(0, -6, 0), "stagger": 0.03})
			_b(_base_flash, "pj_flash", at, {"dir": dv, "psize": Vector2(1.5, 2.1) * sc, "tint": _lin(cb, 2.2)})
			_ring(at, 0, 0.5 * sc, 2.8 * sc, 0.34, ca, cb, 0.0)
			fx.light(at, ca, 3.0, 5.0, 0.18)
		K_FIREBALL:
			_b(_base_bit, "pj_lick", at, {"dir": Vector3.UP, "cone": 1.2, "speed": Vector2(1.0, 3.2), "gravity": Vector3(0, 2.0, 0), "drag": 1.8, "life": Vector2(0.3, 0.5),
				"psize": Vector2(1.0, 1.7) * sc, "count": _n(6.0, q), "tint": _lin(ca, 1.5), "tint2": _lin(ca.lerp(cb, 0.5), 1.7), "disc_r": 0.25 * sc})
			_b(_base_spark, "pj_ember", at, {"dir": Vector3.UP, "cone": 1.4, "speed": Vector2(2.0, 9.0), "gravity": Vector3(0, 1.0, 0), "drag": 1.2, "life": Vector2(0.4, 0.95),
				"psize": Vector2(0.8, 1.5), "count": _n(24.0, q), "tint": _lin(ca.lerp(cb, 0.25), 1.2), "stagger": 0.04, "turb": 3.0})
			_b(_base_flash, "pj_flash", at, {"psize": Vector2(1.6, 2.2) * sc, "tint": _lin(cb, 2.0), "dir": dv})
			_ring(at, 0, 0.6 * sc, 3.6 * sc, 0.4, ca, cb, 0.0)
			fx.light(at, ca, 6.0, 8.0, 0.3)
		K_TORNADO:
			_b(_base_spark, "pj_streak", ground + Vector3(0, 0.15, 0), {"dir": Vector3.UP, "cone": 0.7, "speed": Vector2(3.0, 8.0), "swirl": 18.0, "drag": 2.0,
				"count": _n(16.0, q), "life": Vector2(0.4, 0.7), "psize": Vector2(0.9, 1.4), "tint": tc, "gravity": Vector3(0, 1.5, 0), "disc_r": 0.5 * sc})
			if q > 0.4:
				fx.land(ground, 0.7)
		K_BOLT:
			for _i in (3 if q > 0.5 else 2):
				_arc(at, dv, 1.5 * sc, ca)
			_b(_base_flash, "pj_flash", at, {"dir": dv, "psize": Vector2(1.5, 2.0) * sc, "tint": _lin(ca.lerp(Color.WHITE, 0.3), 2.4)})
			_b(_base_spark, "pj_spark", at, {"dir": Vector3.UP, "cone": 1.4, "speed": Vector2(3.0, 12.0), "count": _n(12.0, q), "life": Vector2(0.15, 0.4),
				"psize": Vector2(0.6, 1.2), "tint": _lin(ca.lerp(Color.WHITE, 0.5), 1.2), "gravity": Vector3(0, -8, 0), "stagger": 0.02})
			fx.light(at, ca, 5.0, 6.0, 0.16)
		K_ORB:
			_ring(at, 0, 0.5 * sc, 3.8 * sc, 0.42, ca, cb, 0.0)
			_b(_base_flash, "pj_flash", at, {"psize": Vector2(1.7, 2.3) * sc, "tint": _lin(cb, 2.2), "dir": dv})
			_b(_base_spark, "pj_spark", at, {"dir": Vector3.UP, "cone": 1.5, "speed": Vector2(0.5, 2.0), "radial": 6.0, "count": _n(20.0, q), "life": Vector2(0.3, 0.6),
				"psize": Vector2(0.7, 1.2), "tint": th, "gravity": Vector3(0, -3, 0), "drag": 2.2})
			fx.light(at, ca, 4.0, 6.0, 0.25)
		K_TALISMAN:
			_b(_base_bit, "pj_paper", at, {"dir": Vector3.UP, "cone": 1.3, "speed": Vector2(1.5, 5.0), "count": _n(8.0, q), "life": Vector2(0.7, 1.2), "psize": Vector2(0.8, 1.2),
				"tint": _lin(ca.lerp(Color(1.0, 0.85, 0.5), 0.5), 1.3), "tint2": Vector3(1.4, 1.2, 0.9), "turb": 5.0})
			_b(_base_spark, "pj_spark", at, {"dir": Vector3.UP, "cone": 1.4, "speed": Vector2(0.8, 3.5), "count": _n(10.0, q), "life": Vector2(0.5, 0.9),
				"psize": Vector2(0.6, 1.1), "tint": _lin(ca.lerp(Color(1.0, 0.85, 0.4), 0.5), 1.1), "gravity": Vector3(0, -0.6, 0), "drag": 1.6})
			_ring(at, 2, 0.5 * sc, 3.0 * sc, 0.5, ca, cb, 0.0)
			_b(_base_flash, "pj_flash", at, {"psize": Vector2(1.2, 1.7) * sc, "tint": _lin(cb, 1.9), "dir": dv})
			fx.light(at, ca, 3.0, 5.0, 0.22)
		K_BLADE:
			_b(_base_spark, "pj_spark", at, {"dir": (-dv + Vector3.UP * 0.4).normalized(), "cone": 1.3, "speed": Vector2(3.0, 12.0), "count": _n(20.0, q), "life": Vector2(0.15, 0.45),
				"psize": Vector2(0.6, 1.2), "tint": Vector3(0.85, 0.95, 1.2), "gravity": Vector3(0, -10, 0), "stagger": 0.02})
			_b(_base_flash, "pj_flash", at, {"psize": Vector2(1.0, 1.4) * sc, "tint": _lin(cb, 2.0), "dir": dv})
		K_ICE:
			_b(_base_bit, "pj_shard", at, {"dir": (dv + Vector3.UP * 0.3).normalized(), "cone": 1.3, "speed": Vector2(3.0, 9.0), "count": _n(14.0, q), "life": Vector2(0.45, 0.95),
				"psize": Vector2(0.6, 1.1) * sc, "tint": _lin(ca, 1.2), "tint2": Vector3(1.4, 1.6, 1.8), "gravity": Vector3(0, -12, 0), "drag": 0.8})
			_b(_base_flash, "pj_flash", at, {"psize": Vector2(1.4, 1.9) * sc, "tint": _lin(ca.lerp(Color.WHITE, 0.4), 2.2), "dir": dv})
			_ring(at, 3, 0.5 * sc, 3.0 * sc, 0.45, ca, cb, 0.0)
			fx.light(at, ca, 2.5, 5.0, 0.18)
		K_WATER:
			_b(_base_bit, "pj_drop", at, {"dir": (dv * 0.3 + Vector3.UP).normalized(), "cone": 1.1, "speed": Vector2(2.5, 7.0), "count": _n(16.0, q), "life": Vector2(0.4, 0.85),
				"psize": Vector2(0.6, 1.1) * sc, "tint": _lin(ca, 1.2), "tint2": Vector3(1.3, 1.5, 1.7), "gravity": Vector3(0, -11, 0), "drag": 0.5})
			_ring(at, 1, 0.4 * sc, 2.8 * sc, 0.42, ca, cb, 0.0)
			if q > 0.4:
				_b(_base_smoke, "pj_mist", at, {"count": _n(4.0, q), "psize": Vector2(0.7, 1.2) * sc, "speed": Vector2(0.5, 1.6), "cone": 1.3})
		K_PETALS:
			_b(_base_bit, "pj_petal", at, {"dir": Vector3.UP, "cone": 1.3, "speed": Vector2(2.0, 6.0), "count": _n(14.0, q), "life": Vector2(0.8, 1.5), "psize": Vector2(0.8, 1.3) * sc,
				"tint": _lin(ca, 1.2), "tint2": _lin(ca.lerp(Color.WHITE, 0.6), 1.3), "gravity": Vector3(0, -2.0, 0), "drag": 1.4, "turb": 4.0})
			_b(_base_flash, "pj_flash", at, {"psize": Vector2(1.5, 2.0) * sc, "tint": _lin(ca.lerp(cb, 0.5), 1.8), "dir": dv})
			_b(_base_spark, "pj_spark", at, {"dir": Vector3.UP, "cone": 1.4, "speed": Vector2(0.8, 3.0), "count": _n(8.0, q), "life": Vector2(0.5, 0.9),
				"psize": Vector2(0.6, 1.0), "tint": _lin(ca.lerp(Color.WHITE, 0.3), 1.0), "gravity": Vector3(0, -0.8, 0), "drag": 1.5})
			fx.light(at, ca, 2.0, 4.0, 0.2)
		K_METEOR:
			fx.slam(ground, 2.4 * sc)
			_b(_base_bit, "pj_lick", at, {"dir": Vector3.UP, "cone": 1.1, "speed": Vector2(2.0, 6.0), "gravity": Vector3(0, 2.5, 0), "drag": 1.6, "life": Vector2(0.4, 0.7),
				"psize": Vector2(1.6, 2.6) * sc, "count": _n(10.0, q), "tint": _lin(ca, 1.5), "tint2": _lin(ca.lerp(cb, 0.5), 1.7), "disc_r": 0.8 * sc})
			_b(_base_spark, "pj_ember", at, {"dir": Vector3.UP, "cone": 1.3, "speed": Vector2(3.0, 13.0), "gravity": Vector3(0, 0.5, 0), "drag": 1.0, "life": Vector2(0.6, 1.05),
				"psize": Vector2(0.9, 1.7), "count": _n(40.0, q), "tint": _lin(ca.lerp(cb, 0.25), 1.2), "stagger": 0.08, "turb": 4.0, "disc_r": 0.6 * sc})
			_b(_base_smoke, "pj_smoke_ash", at, {"dir": Vector3.UP, "cone": 1.0, "speed": Vector2(1.0, 4.0), "life": Vector2(0.9, 1.4), "psize": Vector2(1.6, 2.8) * sc,
				"count": _n(8.0, q), "disc_r": 0.9 * sc, "radial": 1.2})
			_b(_base_flash, "pj_flash", at, {"psize": Vector2(3.4, 4.4) * sc, "tint": _lin(cb, 2.2), "dir": dv})
			_ring(ground + Vector3(0, 0.1, 0), 0, 1.0 * sc, 8.0 * sc, 0.6, ca, cb, 1.0)
			fx.light(at, ca, 10.0, 12.0, 0.45)
		K_SPEAR:
			_b(_base_spark, "pj_spark", at, {"dir": dv, "cone": 0.7, "speed": Vector2(4.0, 14.0), "count": _n(16.0, q), "life": Vector2(0.2, 0.5),
				"psize": Vector2(0.7, 1.3), "tint": Vector3(1.0, 0.92, 0.75), "gravity": Vector3(0, -8, 0), "stagger": 0.02})
			_b(_base_flash, "pj_flash", at, {"psize": Vector2(1.0, 1.5) * sc, "tint": _lin(cb, 2.0), "dir": dv})
		K_BOOMERANG:
			_b(_base_spark, "pj_spark", at, {"dir": (-dv + Vector3.UP * 0.4).normalized(), "cone": 1.5, "speed": Vector2(2.0, 9.0), "count": _n(14.0, q), "life": Vector2(0.25, 0.55),
				"psize": Vector2(0.7, 1.3), "tint": th, "gravity": Vector3(0, -7, 0)})
			_b(_base_flash, "pj_flash", at, {"psize": Vector2(1.3, 1.8) * sc, "tint": _lin(cb, 2.0), "dir": dv})
			_ring(at, 0, 0.5 * sc, 2.2 * sc, 0.3, ca, cb, 0.0)

# ------------------------------------------------------------------------------------------------ entry types

func _proj_entry(e: Dictionary, f: Node3D, kname: String) -> void:
	var sp: Dictionary = _spec[kname]
	var warm := bool(e.get("warm", false))
	var prio := 2 if warm else int(e.get("prio", 1))
	var q := fx.admit(float(sp["cost"]), prio)
	if q < 0.15 and prio < 2:
		return
	if _autos.size() >= MAX_AUTO and not warm:
		return
	var t := dur(e, float(sp["time"]))
	var speed := float(e.get("speed", sp["speed"]))
	if e.has("reach") and t > 0.0:
		speed = float(e["reach"]) / t
	var n := 1
	if e.has("count"):
		n = clampi(int(e["count"]), 1, 7)
	if q < 0.5:
		n = maxi(1, int(float(n) * 0.5))
	var spread := deg_to_rad(float(e.get("spread", 9.0)))
	var start := pos(e, f, "chest")
	var base_dir := dir(e, f)
	var impact := bool(e.get("impact", true))
	var p := {"kind": kname, "radius": float(e.get("radius", sp["r"])), "size": size(e), "intensity": gain(e),
		"color": e.get("color", "fx"), "color2": e.get("color2", "fx2"), "element": String(e.get("element", "none"))}
	for k in n:
		var yaw := (float(k) - float(n - 1) * 0.5) * spread
		var dk := base_dir.rotated(Vector3.UP, yaw)
		var id := projectile(p, f)
		if id < 0:
			continue
		move(id, start, dk)
		if warm:
			# the warm up needs every pipeline drawn once: the impact comes at once, and the head stays for a frame
			_impact_at(KINDS.find(kname), start, dk, 1.0, _ca[id & 31], _cb[id & 31], 2)
			fx.after(0.03, func() -> void: end(id, false))
			continue
		_autos.append({"id": id, "pos": start, "dir": dk, "speed": speed, "left": t, "hit": impact})

func _tick_autos(dt: float) -> void:
	var i := 0
	while i < _autos.size():
		var a: Dictionary = _autos[i]
		var d: Vector3 = a["dir"]
		var p: Vector3 = a["pos"]
		p += d * (float(a["speed"]) * dt)
		a["pos"] = p
		var id := int(a["id"])
		move(id, p, d)
		var left := float(a["left"]) - dt
		a["left"] = left
		if left <= 0.0:
			end(id, bool(a["hit"]))
			_autos.remove_at(i)
		else:
			i += 1

# ------------------------------------------------------------------------------------------------ element hits

func _hit_entry(e: Dictionary, f: Node3D, el: String) -> void:
	var prio := 2 if bool(e.get("warm", false)) else int(e.get("prio", 1))
	var q := fx.admit(3.0, prio)
	if q < 0.15 and prio < 2:
		return
	_nh += 1
	if _nh > 10 and prio < 2:
		return
	var lite := _nh > 5 and prio < 2
	var qq := q * (0.5 if lite else 1.0)
	var at := pos(e, f, "target")
	var dv := dir(e, f)
	var k := 1.4 if bool(e.get("heavy", false)) else 1.0
	k *= size(e)
	var g := gain(e)
	match el:
		"fire":
			_h_fire(at, dv, k, qq, lite, g)
		"ice":
			_h_ice(at, dv, k, qq, lite, g)
		"lightning":
			_h_lightning(at, dv, k, qq, lite, g)
		"wind":
			_h_wind(at, dv, k, qq, lite, g)
		"water":
			_h_water(at, dv, k, qq, lite, g)
		"poison":
			_h_poison(at, dv, k, qq, lite, g)
		"light":
			_h_light(at, dv, k, qq, lite, g)
		_:
			_h_dark(at, dv, k, qq, lite, g)

func _h_fire(at: Vector3, dv: Vector3, k: float, q: float, lite: bool, g: float) -> void:
	_b(_base_spark, "pj_ember", at, {"dir": (dv * 0.4 + Vector3.UP).normalized(), "cone": 1.0, "speed": Vector2(1.5, 6.0) * k, "gravity": Vector3(0, 1.5, 0), "drag": 1.4,
		"life": Vector2(0.35, 0.85), "psize": Vector2(0.8, 1.5), "count": _n(9.0 * k, q), "tint": Vector3(1.0, 0.2, 0.03) * g, "stagger": 0.02, "turb": 3.0})
	if not lite:
		_b(_base_bit, "pj_lick", at, {"dir": Vector3.UP, "cone": 0.5, "speed": Vector2(1.2, 3.0), "gravity": Vector3(0, 2.5, 0), "drag": 2.0, "life": Vector2(0.28, 0.42),
			"psize": Vector2(0.7, 1.1) * k, "count": _n(3.0 * k, q), "tint": Vector3(1.0, 0.3, 0.05) * 1.6 * g, "tint2": Vector3(1.0, 0.1, 0.02) * 1.6 * g, "disc_r": 0.12})

func _h_ice(at: Vector3, dv: Vector3, k: float, q: float, lite: bool, g: float) -> void:
	_b(_base_bit, "pj_shard", at, {"dir": (dv + Vector3.UP * 0.3).normalized(), "cone": 1.2, "speed": Vector2(3.0, 8.0) * k, "gravity": Vector3(0, -12, 0), "drag": 0.8,
		"life": Vector2(0.4, 0.8), "psize": Vector2(0.5, 0.9), "count": _n(9.0 * k, q), "tint": Vector3(0.3, 0.75, 1.1) * g, "tint2": Vector3(1.3, 1.6, 1.8)})
	if not lite:
		_b(_base_flash, "pj_flash", at, {"dir": dv, "psize": Vector2(0.9, 1.2) * k, "tint": Vector3(0.2, 0.7, 1.6) * 2.0 * g})

func _h_lightning(at: Vector3, dv: Vector3, k: float, q: float, lite: bool, g: float) -> void:
	var ca := Color(0.6, 0.75, 1.0)
	_arc(at, dv, 1.1 * k, ca)
	if not lite:
		if q > 0.5:
			_arc(at, dv, 0.9 * k, ca)
		_b(_base_flash, "pj_flash", at, {"dir": dv, "psize": Vector2(1.1, 1.5) * k, "tint": Vector3(0.25, 0.5, 1.6) * 2.0 * g})
		_b(_base_spark, "pj_spark", at, {"dir": Vector3.UP, "cone": 1.4, "speed": Vector2(3.0, 10.0) * k, "count": _n(7.0 * k, q), "life": Vector2(0.12, 0.3),
			"psize": Vector2(0.5, 1.0), "tint": Vector3(0.4, 0.65, 1.3) * g, "gravity": Vector3(0, -8, 0), "stagger": 0.02})

func _h_wind(at: Vector3, dv: Vector3, k: float, q: float, lite: bool, g: float) -> void:
	_b(_base_bit, "pj_leaf", at, {"dir": (dv * 0.5 + Vector3.UP * 0.5).normalized(), "cone": 1.3, "speed": Vector2(2.0, 6.0) * k, "gravity": Vector3(0, -1.5, 0), "drag": 1.6,
		"life": Vector2(0.5, 1.0), "psize": Vector2(0.7, 1.2), "count": _n(6.0 * k, q), "tint": Vector3(0.3, 0.9, 0.35) * g, "tint2": Vector3(1.2, 1.4, 1.2), "turb": 6.0})
	if not lite:
		_b(_base_spark, "pj_streak", at, {"dir": dv, "cone": 0.8, "speed": Vector2(4.0, 9.0) * k, "drag": 2.5, "swirl": 22.0, "gravity": Vector3.ZERO, "life": Vector2(0.2, 0.4),
			"psize": Vector2(0.8, 1.3), "count": _n(5.0 * k, q), "tint": Vector3(0.7, 1.0, 0.8) * g})

func _h_water(at: Vector3, dv: Vector3, k: float, q: float, lite: bool, g: float) -> void:
	_b(_base_bit, "pj_drop", at, {"dir": (dv * 0.3 + Vector3.UP).normalized(), "cone": 1.0, "speed": Vector2(2.5, 6.5) * k, "gravity": Vector3(0, -11, 0), "drag": 0.5,
		"life": Vector2(0.4, 0.8), "psize": Vector2(0.6, 1.1), "count": _n(12.0 * k, q), "tint": Vector3(0.2, 0.55, 1.1) * g, "tint2": Vector3(1.2, 1.5, 1.7)})
	if not lite:
		fx.props.add("pj_ring", {"pos": at, "dur": 0.36, "s0": 0.3 * k, "s1": 1.7 * k,
			"u": {"style": 1, "tilt": 0.0, "col_a": Color(0.3, 0.6, 1.0), "col_b": Color(0.85, 0.95, 1.0), "seed": _rng.randf() * 10.0, "intensity": g}})

func _h_poison(at: Vector3, _dv: Vector3, k: float, q: float, lite: bool, g: float) -> void:
	_b(_base_smoke, "pj_smoke_green", at, {"dir": Vector3.UP, "cone": 0.8, "speed": Vector2(0.3, 1.2), "life": Vector2(0.6, 1.0), "psize": Vector2(0.45, 0.8) * k,
		"count": _n(4.0 * k, q), "disc_r": 0.1, "radial": 0.5})
	if not lite:
		_b(_base_bit, "pj_bubble", at, {"dir": Vector3.UP, "cone": 0.9, "speed": Vector2(0.8, 2.4), "gravity": Vector3(0, 1.2, 0), "drag": 1.0, "life": Vector2(0.5, 0.9),
			"psize": Vector2(0.4, 0.8), "count": _n(6.0 * k, q), "tint": Vector3(0.25, 0.9, 0.08) * g, "turb": 2.0, "disc_r": 0.1})

func _h_light(at: Vector3, dv: Vector3, k: float, q: float, lite: bool, g: float) -> void:
	_b(_base_flash, "pj_flare", at, {"dir": dv, "psize": Vector2(1.3, 1.7) * k, "life": Vector2(0.18, 0.26), "tint": Vector3(1.0, 0.7, 0.2) * 2.2 * g})
	if not lite:
		_b(_base_spark, "pj_spark", at, {"dir": Vector3.UP, "cone": 1.4, "speed": Vector2(1.0, 4.0) * k, "gravity": Vector3(0, -1.0, 0), "drag": 1.8, "life": Vector2(0.35, 0.7),
			"psize": Vector2(0.6, 1.0), "count": _n(8.0 * k, q), "tint": Vector3(1.0, 0.65, 0.15) * g})

func _h_dark(at: Vector3, dv: Vector3, k: float, q: float, lite: bool, g: float) -> void:
	_b(_base_smoke, "pj_smoke_dark", at, {"dir": (dv + Vector3.UP).normalized(), "cone": 1.0, "speed": Vector2(0.5, 2.0), "life": Vector2(0.5, 0.9), "psize": Vector2(0.5, 0.9) * k,
		"count": _n(4.0 * k, q), "disc_r": 0.12, "radial": 0.5})
	if not lite:
		_b(_base_spark, "pj_spark", at, {"dir": Vector3.UP, "cone": 1.3, "speed": Vector2(2.0, 8.0) * k, "gravity": Vector3(0, -6, 0), "life": Vector2(0.3, 0.6),
			"psize": Vector2(0.6, 1.1), "count": _n(10.0 * k, q), "tint": Vector3(0.9, 0.05, 0.18) * g, "stagger": 0.02})

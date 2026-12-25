class_name FxGround
extends FxModule
## Ground and sky effects (docs/FX_CATALOG.md section 2.2): shockwave, quake, crack_line, pillar, tornado, wall, spikes,
## strike, wave, patch, dust. Everything is built in setup(): mesh caches (static), prop pools, burst pools, one ribbon pool.
## Colors: when an entry has no "color", the element of the mode gives its natural colors (fire is orange, ice is cyan ...).
## With "color" (body) and "color2" (core) the entry recolors the effect, for example "color": "fx" for the hero palette.
## Pool and pool slot names start with g_ so that they cannot clash with other families.

const FLAT_Y := 0.05
const PILLAR_MODES := ["fire", "light", "lightning", "water", "wind", "ice", "dark", "poison", "earth", "gold"]
const PILLAR_ADD := [true, true, true, false, true, false, false, false, false, true]   # additive shader or alpha shader
const PILLAR_FLARE := [0.8, 0.8, 0.8, 0.45, 0.4, 0.5, 0.6, 0.5, 0.0, 0.8]       # glow on the ground at the foot
const TORNADO_MODES := ["wind", "fire", "water", "dark", "ice", "sand", "lightning"]
const TORNADO_ADD := [false, true, false, false, false, false, true]
const TORNADO_NAT := ["t_wind", "fire", "water", "t_dark", "t_ice", "sand", "t_lightning"]
const WALL_MODES := ["fire", "light", "wind", "water", "ice", "thorn"]
const SPIKE_MODES := ["ice", "earth", "crystal", "thorn", "lightning"]
const SPIKE_NAT := ["k_ice", "k_earth", "k_crystal", "k_thorn", "k_lightning"]
const PATCH_MODES := ["fire", "frost", "poison", "holy", "dark", "water"]
const PATCH_NAT := ["p_fire", "frost", "p_poison", "p_holy", "p_dark", "water"]
const STRIKE_MODES := ["lightning", "fire", "light", "ice"]
const STRIKE_NAT := ["s_lightning", "s_fire", "s_light", "s_ice"]
const WAVE_MODES := ["water", "lava", "sand", "ice"]
const PATTERNS := ["line", "ring", "field", "cone"]
const SPIKE_COUNT := {"line": 30, "ring": 26, "field": 34, "cone": 31}

# core, body, dark (edge or ground)
const NAT := {
	"fire": [Color("#fff2b0"), Color("#ff7a1f"), Color("#8c1405")],
	"light": [Color("#ffffff"), Color("#ffe9a0"), Color("#c89a40")],
	"lightning": [Color("#ffffff"), Color("#a9c4ff"), Color("#4a58ff")],
	"water": [Color("#eaf4f8"), Color("#4f8fc0"), Color("#143a5c")],
	"wind": [Color("#ffffff"), Color("#b8ffe0"), Color("#6fb0a0")],
	"ice": [Color("#ffffff"), Color("#9fe0ff"), Color("#3a78c0")],
	"dark": [Color("#ff8a8a"), Color("#ff2a2a"), Color("#0a0210")],
	"poison": [Color("#c4d880"), Color("#68902e"), Color("#22380f")],
	"earth": [Color("#d9c3a0"), Color("#8a6a42"), Color("#3a2a1a")],
	"gold": [Color("#fff4c0"), Color("#ffc84a"), Color("#a06010")],
	"sand": [Color("#e8dcc0"), Color("#b49a6c"), Color("#5a4630")],
	"lava": [Color("#ffd060"), Color("#ff5a10"), Color("#2a0c06")],
	"frost": [Color("#ffffff"), Color("#9fe0ff"), Color("#3a78c0")],
	"t_wind": [Color("#ffffff"), Color("#d8e6e0"), Color("#7a8a88")],
	"t_dark": [Color("#d070ff"), Color("#8a20e0"), Color("#0a0210")],
	"t_ice": [Color("#ffffff"), Color("#b8e8ff"), Color("#4a88c8")],
	"t_lightning": [Color("#ffffff"), Color("#8aa8ff"), Color("#201050")],
	"k_ice": [Color("#ffffff"), Color("#8fd8ff"), Color("#2a5fa8")],
	"k_earth": [Color("#c8a878"), Color("#8a6a45"), Color("#2e2016")],
	"k_crystal": [Color("#ffffff"), Color("#8fa0ff"), Color("#2a2a80")],
	"k_thorn": [Color("#d8ff90"), Color("#5a8a30"), Color("#1c2a10")],
	"k_lightning": [Color("#ffffff"), Color("#b0c8ff"), Color("#4060ff")],
	"p_fire": [Color("#fff0a0"), Color("#ff6a10"), Color("#1a0806")],
	"p_poison": [Color("#b4c870"), Color("#557c26"), Color("#1a2e0e")],
	"p_holy": [Color("#ffffff"), Color("#ffe08a"), Color("#000000")],
	"p_dark": [Color("#ff8aff"), Color("#8a20e0"), Color("#06020a")],
	"s_lightning": [Color("#ffffff"), Color("#8aa8ff"), Color("#050508")],
	"s_fire": [Color("#fff0a0"), Color("#ff6a10"), Color("#0a0504")],
	"s_light": [Color("#ffffff"), Color("#ffd870"), Color("#000000")],
	"s_ice": [Color("#ffffff"), Color("#8fdcff"), Color("#2a5a90")],
}

# Every uniform of fx_burst. An emit() call sets all of them, so a slot never keeps values of an earlier use.
const BURST := {"dir": Vector3.UP, "cone": 0.6, "cone_pow": 1.0, "speed": Vector2(3.0, 9.0), "gravity": Vector3(0.0, -9.8, 0.0),
	"drag": 1.0, "life": Vector2(0.3, 0.6), "psize": Vector2(1.0, 1.0), "count": 24.0, "stagger": 0.0, "offset": Vector3.ZERO,
	"ring_r": 0.0, "disc_r": 0.0, "radial": 0.0, "bounce": 0.0, "tumble": 0.0, "turb": 0.0, "grow": 0.0, "tint": Vector3.ONE,
	"tint2": Vector3(-1.0, -1.0, -1.0), "stick": 0.0, "swirl": 0.0, "pull": 0.0}

static var _meshes := {}

var _rng := RandomNumberGenerator.new()
var _tornados: Array[Dictionary] = []
var _waves: Array[Dictionary] = []

# ================================================================ setup

func setup(fx_: Fx) -> void:
	super.setup(fx_)
	_rng.randomize()
	var base := {"noise": Fx.noise_fbm()}
	var sbase := {"noise": Fx.noise_fbm(), "sun_dir": fx.sun_dir()}
	var props := fx.props
	props.pool("g_pillar_a", 8, _mesh("tube"), "fx_pillar", base)
	props.pool("g_pillar_m", 6, _mesh("tube"), "fx_pillar_mix", base)
	props.pool("g_tor_a", 3, _mesh("funnel"), "fx_tornado", base)
	props.pool("g_tor_m", 4, _mesh("funnel"), "fx_tornado_mix", base)
	props.pool("g_wall", 2, _mesh("tongue_line"), "fx_wall", base)
	props.pool("g_flames", 3, _mesh("tongue_field"), "fx_wall", base)
	for pat in PATTERNS:
		props.pool("g_spk_" + String(pat), 3, _mesh("spk_" + String(pat)), "fx_spike", sbase)
	props.pool("g_spk_wall", 2, _mesh("spk_line"), "fx_spike", sbase)
	props.pool("g_spk_frost", 3, _mesh("spk_field"), "fx_spike", sbase)
	props.pool("g_wave", 2, _mesh("wave"), "fx_wavecrest", sbase)
	props.pool("g_patch", 3, _mesh("plane"), "fx_patch", base)
	props.pool("g_blob", 6, _mesh("plane"), "fx_blob", {})
	props.pool("g_flat", 16, _mesh("plane"), "fx_ground", base)
	props.pool("g_dome", 2, _mesh("dome"), "fx_ground_dome", base)
	props.pool("g_quake", 8, _mesh("plane"), "fx_quake", base)
	props.pool("g_scorch", 16, _mesh("plane"), "fx_strike", base)
	fx.ribbons.pool("g_bolt", 16)
	# Burst pools whose pieces live for seconds (sparks, rocks, smoke). The colors come from `tint`.
	var spark_mat := fx.sm("fx_spark", {"hot": Color(1.0, 1.0, 1.0), "cold": Color(0.65, 0.65, 0.65), "width": 0.03, "boost": 2.2, "flicker": 0.3})
	fx.pool_new("g_spark", 8, 48, 6.0, fx.quad_mesh(spark_mat), {"gravity": Vector3(0.0, -6.0, 0.0), "drag": 0.8})
	# Short streaks and flashes. They are my own pools, so that my tints never reach the pools of the core effects.
	var streak_mat := fx.sm("fx_spark", {"hot": Color(1.0, 1.0, 1.0), "cold": Color(0.65, 0.65, 0.65), "width": 0.026, "boost": 2.2, "flicker": 0.35})
	fx.pool_new("g_streak", 12, 40, 2.0, fx.quad_mesh(streak_mat), {"gravity": Vector3(0.0, -14.0, 0.0), "drag": 1.4, "bounce": 0.3})
	var flash_mat := fx.sm("fx_flash", {"hot": Color(1.0, 1.0, 1.0), "edge": Color(0.75, 0.75, 0.75), "rays": 6.0})
	fx.pool_new("g_flash", 8, 3, 0.4, fx.quad_mesh(flash_mat), {"gravity": Vector3.ZERO, "drag": 4.0, "speed": Vector2(0.0, 0.2)})
	var box := BoxMesh.new()
	box.size = Vector3(0.16, 0.1, 0.13)
	box.material = fx.sm("fx_chunk", {"col_a": Color(0.5, 0.5, 0.5), "col_b": Color(0.8, 0.8, 0.8), "col_c": Color(0.35, 0.35, 0.35)})
	fx.pool_new("g_chunk", 12, 28, 6.0, box, {"gravity": Vector3(0.0, -14.0, 0.0), "drag": 0.4, "bounce": 0.3, "tumble": 8.0})
	var puff_mat := fx.smoke_material(Color(0.95, 0.9, 0.85), Color(0.25, 0.22, 0.2), 0.5, 1.2)
	fx.pool_new("g_puff", 12, 40, 6.5, fx.quad_mesh(puff_mat), {"gravity": Vector3(0.0, 0.5, 0.0), "drag": 1.6, "turb": 1.2})

func register(types: Dictionary, presets: Dictionary) -> void:
	types["shockwave"] = _shockwave
	types["quake"] = _quake
	types["crack_line"] = _crack_line
	types["pillar"] = _pillar
	types["tornado"] = _tornado
	types["wall"] = _wall
	types["spikes"] = _spikes
	types["strike"] = _strike
	types["wave"] = _wave
	types["patch"] = _patch
	types["leap_shadow"] = _leap_shadow
	types["dust"] = _dust
	for m in ["ring", "dome", "double", "dust", "pulse"]:
		presets["shock_" + String(m)] = {"type": "shockwave", "mode": m}
	presets["quake"] = {"type": "quake", "mode": "radial"}
	presets["quake_line"] = {"type": "quake", "mode": "line", "dir": "forward"}
	presets["crack_line"] = {"type": "crack_line"}
	for m in PILLAR_MODES:
		presets["pillar_" + String(m)] = {"type": "pillar", "mode": m}
	for m in ["wind", "fire", "water", "dark", "ice", "sand"]:
		presets["tornado_" + String(m)] = {"type": "tornado", "mode": m}
	for m in ["fire", "ice", "wind", "water", "light"]:
		presets["wall_" + String(m)] = {"type": "wall", "mode": m}
	presets["spikes_ice"] = {"type": "spikes", "mode": "ice", "pattern": "cone"}
	presets["spikes_earth"] = {"type": "spikes", "mode": "earth", "pattern": "line"}
	presets["spikes_crystal"] = {"type": "spikes", "mode": "crystal", "pattern": "field", "reach": 5.5}
	presets["spikes_ring"] = {"type": "spikes", "mode": "thorn", "pattern": "ring", "reach": 4.5}
	presets["spikes_line"] = {"type": "spikes", "mode": "lightning", "pattern": "line"}
	for m in STRIKE_MODES:
		presets["strike_" + String(m)] = {"type": "strike", "mode": m}
	for m in ["water", "lava", "sand"]:
		presets["wave_" + String(m)] = {"type": "wave", "mode": m}
	for m in ["fire", "frost", "poison", "holy", "dark"]:
		presets["patch_" + String(m)] = {"type": "patch", "mode": m}
	presets["dust_plume"] = {"type": "dust", "kind": "plume"}
	presets["dust_wave"] = {"type": "dust", "kind": "wave"}

func clear() -> void:
	_tornados.clear()
	_waves.clear()

# ================================================================ per frame: tornados travel and throw debris, waves throw spray

func tick(dt: float, _real: float) -> void:
	var i := 0
	while i < _tornados.size():
		var torn: Dictionary = _tornados[i]
		var age: float = float(torn["age"]) + dt
		torn["age"] = age
		if age >= float(torn["dur"]):
			_tornados.remove_at(i)
			continue
		var p: Vector3 = torn["pos"]
		p += (torn["dir"] as Vector3) * float(torn["speed"]) * dt
		var fo: Variant = torn["fighter"]
		if fo != null and is_instance_valid(fo):
			p = _gp(fx.anchor(fo as Node3D, String(torn["anchor"]))) + (torn["off"] as Vector3)
		torn["pos"] = p
		fx.props.update(int(torn["id"]), {"pos": p})
		var ids: PackedInt32Array = torn["b_ids"]
		var bt: PackedFloat32Array = torn["b_t"]
		for k in ids.size():
			if age - bt[k] < 1.5:
				fx.slot_move(ids[k], p)
		var nx: float = float(torn["next"]) - dt
		if nx <= 0.0 and age < float(torn["dur"]) - 0.5:
			torn["next"] = 0.45
			var born := _debris(torn, p)
			for id in born:
				ids.append(id)
				bt.append(age)
			if ids.size() > 8:
				ids = ids.slice(ids.size() - 8)
				bt = bt.slice(bt.size() - 8)
			torn["b_ids"] = ids
			torn["b_t"] = bt
		else:
			torn["next"] = nx
		i += 1
	i = 0
	while i < _waves.size():
		var wv: Dictionary = _waves[i]
		var wage: float = float(wv["age"]) + dt
		wv["age"] = wage
		if wage >= float(wv["dur"]):
			_waves.remove_at(i)
			continue
		var wn: float = float(wv["next"]) - dt
		if wn <= 0.0:
			wv["next"] = 0.07
			_spray(wv)
		else:
			wv["next"] = wn
		i += 1

# ================================================================ helpers

static func _mesh(key: String) -> Mesh:
	if not _meshes.has(key):
		var m: Mesh
		match key:
			"plane":
				var pm := PlaneMesh.new()
				pm.size = Vector2(2.0, 2.0)
				m = pm
			"dome":
				var sm := SphereMesh.new()
				sm.radius = 1.0
				sm.height = 2.0
				sm.radial_segments = 40
				sm.rings = 20
				m = sm
			"tube":
				m = _tube_mesh(36, 20)
			"funnel":
				m = _tube_mesh(32, 24)
			"tongue_line":
				m = _tongue_mesh(true)
			"tongue_field":
				m = _tongue_mesh(false)
			"wave":
				m = _wave_mesh(36, 16)
			_:
				m = _spike_mesh(key.substr(4))
		_meshes[key] = m
	return _meshes[key]

func _gp(p: Vector3) -> Vector3:
	return Vector3(p.x, 0.0, p.z)

func _flat_dir(e: Dictionary, f: Node3D) -> Vector3:
	var d := dir(e, f)
	d.y = 0.0
	if d.length() < 0.01:
		d = fx.fwd(f)
		d.y = 0.0
	return d.normalized()

func _yaw(d: Vector3) -> float:
	return atan2(d.x, d.z)

func _seed(e: Dictionary) -> float:
	if e.has("seed"):
		return fposmod(float(int(e["seed"])) * 1.7, 50.0)
	return _rng.randf() * 50.0

## Colors [core, body, dark]. Without "color" the natural colors of the element; with it, derived colors.
func _cols(e: Dictionary, f: Node3D, nat: String) -> Array[Color]:
	var n: Array = NAT.get(nat, NAT["fire"])
	var a: Color = n[0]
	var b: Color = n[1]
	var c: Color = n[2]
	if e.has("color"):
		b = col(e, "color", f, "fx")
		c = b.darkened(0.6)
		a = b.lerp(Color.WHITE, 0.65)
	if e.has("color2"):
		a = col(e, "color2", f, "fx2")
	var out: Array[Color] = [a, b, c]
	return out

## Colors for effects without an element: body from "color" and core from "color2", both default to the hero palette.
func _cols_hero(e: Dictionary, f: Node3D) -> Array[Color]:
	var b := col(e, "color", f, "fx")
	var a := col(e, "color2", f, "fx2")
	var out: Array[Color] = [a, b, b.darkened(0.6)]
	return out

func _lin(c: Color, g: float = 1.0) -> Vector3:
	var l := c.srgb_to_linear()
	return Vector3(l.r, l.g, l.b) * g

func _emit(pool: String, at: Vector3, p: Dictionary) -> int:
	var d := BURST.duplicate()
	d.merge(p, true)
	return fx.emit(pool, at, d)

func _budget(e: Dictionary, cost: float) -> float:
	var prio := int(e.get("prio", 1))
	var q := fx.admit(cost, prio)
	if q < 0.15 and prio < 2:
		return -1.0
	return q

func _n(base: float, q: float) -> float:
	return maxf(float(int(round(base * q))), 1.0)

## One flat piece on the ground (fx_ground.gdshader): mode 0 ring, 1 pulse, 2 flare.
func _flat(m: int, p: Vector3, r0: float, r1: float, d: float, a: Color, b: Color, g: float, extra: Dictionary = {}) -> int:
	var u := {"mode": m, "seed": _rng.randf() * 40.0, "intensity": g, "col_a": a, "col_b": b}
	u.merge(extra, true)
	return fx.props.add("g_flat", {"pos": Vector3(p.x, FLAT_Y + 0.004 * float(m), p.z), "dur": d, "s0": Vector3(r0, 1.0, r0),
		"s1": Vector3(r1, 1.0, r1), "u": u})

## A crack decal (fx_quake.gdshader). mode 0 radial (sx = sz = radius), mode 1 fissure along local +z (sx half width, sz half length).
func _crack(m: int, center: Vector3, yaw: float, sx: float, sz: float, life: float, a: Color, b: Color, run: float, glow: float) -> void:
	var u := {"mode": m, "seed": _rng.randf() * 20.0, "life": life, "run_time": run, "glow": glow, "col_a": a, "col_b": b,
		"dims": Vector2(sx * 2.0, sz * 2.0)}
	fx.props.add("g_quake", {"pos": Vector3(center.x, 0.03, center.z), "yaw": yaw, "dur": life, "s0": Vector3(sx, 1.0, sz),
		"s1": Vector3(sx, 1.0, sz), "u": u})

## The dust of the ground effects is earth colored. Only the dust types take `color`; the others take `dust_color`.
func _dust_color(e: Dictionary, f: Node3D, own: bool = false) -> Color:
	var key := "color" if own else "dust_color"
	return col(e, key, f, "earth") if e.has(key) else Color(0.78, 0.6, 0.42)

## A ring of dust that rolls outward (the g_puff pool).
func _dust_ring(p: Vector3, r: float, c: Color, q: float, n: float = 30.0) -> void:
	var k := clampf(r / 5.0, 0.5, 2.0)
	_emit("g_puff", p + Vector3(0.0, 0.12, 0.0), {"dir": Vector3.UP, "cone": 0.2, "count": _n(n, q), "speed": Vector2(0.2, 1.0),
		"life": Vector2(1.0, 1.7), "psize": Vector2(1.5, 2.6) * k, "ring_r": r * 0.2, "radial": r * 2.4, "stagger": 0.06, "drag": 2.1,
		"gravity": Vector3(0.0, 0.45, 0.0), "turb": 1.2, "tint": _lin(c)})

## A star flash (the g_flash pool). The color is the tint.
func _flash(at: Vector3, c: Color, sz: Vector2, life: Vector2 = Vector2(0.1, 0.15)) -> void:
	var capped := Vector2(minf(sz.x, 2.6), minf(sz.y, 3.2))
	_emit("g_flash", at, {"dir": Vector3.UP, "cone": 0.2, "count": 2.0, "life": life, "psize": capped, "gravity": Vector3.ZERO, "drag": 4.0,
		"speed": Vector2(0.0, 0.2), "tint": _lin(c, 1.05)})

func _rocks(p: Vector3, r: float, q: float, n: float = 24.0, up: float = 1.0) -> void:
	var k := clampf(r / 5.0, 0.5, 2.0)
	_emit("g_chunk", p + Vector3(0.0, 0.1, 0.0), {"dir": Vector3.UP, "cone": 1.0 * up + 0.3, "cone_pow": 0.85, "speed": Vector2(2.0, 6.0 + 2.0 * k),
		"count": _n(n, q), "life": Vector2(0.9, 1.5), "psize": Vector2(0.5, 1.4), "disc_r": r * 0.25, "radial": 2.5 * k, "stagger": 0.04,
		"gravity": Vector3(0.0, -24.0, 0.0), "drag": 0.35, "bounce": 0.3, "tumble": 9.0, "tint": _lin(Color(0.4, 0.3, 0.21))})

# ================================================================ shockwave

func _shockwave(e: Dictionary, f: Node3D) -> void:
	var q := _budget(e, 5.0)
	if q < 0.0:
		return
	var mode := String(e.get("mode", "ring"))
	var p := _gp(pos(e, f, "feet"))
	var r := float(e.get("radius", 5.0)) * size(e)
	var d := dur(e, 0.5)
	var cs := _cols_hero(e, f)
	var a := cs[0]
	var b := cs[1]
	var g := gain(e)
	var dust := _dust_color(e, f)
	match mode:
		"dome":
			fx.props.add("g_dome", {"pos": p, "dur": d * 1.3, "s0": Vector3.ONE * r * 0.25, "s1": Vector3(r, r * 0.85, r),
				"u": {"seed": _rng.randf() * 30.0, "intensity": g * 0.52, "col_a": a, "col_b": b}})
			_flat(0, p, r * 0.2, r * 1.05, d, a, b, g * 0.8)
			_flash(p + Vector3(0.0, 0.8, 0.0), a, Vector2(1.6, 2.2) * clampf(r / 5.0, 0.6, 2.0), Vector2(0.12, 0.18))
			_dust_ring(p, r, dust, q, 18.0)
		"double":
			_flat(0, p, r * 0.15, r * 0.85, d, a, b, g)
			fx.after(0.14, _second_ring.bind(p, r, d, a, b, g))
			_dust_ring(p, r, dust, q, 22.0)
		"dust":
			_flat(0, p, r * 0.25, r, d * 1.4, dust.lightened(0.2), dust, g * 0.35, {"thick": 0.3})
			_dust_ring(p, r, dust, q, 40.0)
			_dust_ring(p + Vector3(0.0, 0.25, 0.0), r * 0.7, dust.darkened(0.15), q, 22.0)
			_rocks(p, r * 0.6, q, 10.0, 0.0)
		"pulse":
			_flat(1, p, r, r, d * 2.4, a, b, g)
			_flat(2, p, r * 0.5, r * 0.5, d * 1.2, a, b, g * 0.5)
		_:
			_flat(0, p, r * 0.12, r, d, a, b, g)
			_dust_ring(p, r, dust, q, 16.0)
			_emit("g_streak", p + Vector3(0.0, 0.2, 0.0), {"dir": Vector3.UP, "cone": 1.2, "cone_pow": 0.9, "speed": Vector2(4.0, 12.0), "count": _n(20.0, q),
				"life": Vector2(0.25, 0.6), "psize": Vector2(0.6, 1.2), "stagger": 0.04, "disc_r": r * 0.2, "gravity": Vector3(0.0, -16.0, 0.0),
				"drag": 1.6, "bounce": 0.35, "tint": _lin(a, 1.3)})
	fx.light(p + Vector3(0.0, 1.0, 0.0), b, 5.0 * g, 6.0 + r, 0.2)

func _second_ring(p: Vector3, r: float, d: float, a: Color, b: Color, g: float) -> void:
	_flat(0, p, r * 0.2, r * 1.3, d * 1.2, a, b, g * 0.8)

# ================================================================ quake and crack_line

func _quake(e: Dictionary, f: Node3D) -> void:
	var q := _budget(e, 7.0)
	if q < 0.0:
		return
	var cs := _cols_hero(e, f)
	var a := cs[0]
	var b := cs[1]
	var g := gain(e)
	var p := _gp(pos(e, f, "feet"))
	var life := dur(e, 4.5)
	var dust := _dust_color(e, f)
	if String(e.get("mode", "")) == "line" or e.has("dir"):
		var dv := _flat_dir(e, f)
		var reach := float(e.get("reach", 8.0)) * size(e)
		var wd := float(e.get("width", 1.6)) * size(e)
		var yaw := _yaw(dv)
		_crack(1, p + dv * (reach * 0.5), yaw, wd, reach * 0.5, life, a, b, 0.4, g)
		var steps := 5
		for k in steps:
			var kp := p + dv * (reach * (float(k) + 0.6) / float(steps))
			var dl := float(k) * 0.07
			if dl <= 0.0:
				_line_burst(kp, q, dust)
			else:
				fx.after(dl, _line_burst.bind(kp, q, dust))
		fx.light(p + dv * (reach * 0.4) + Vector3(0.0, 0.6, 0.0), b, 3.0 * g, 8.0, 0.3)
	else:
		var r := float(e.get("radius", 6.0)) * size(e)
		_crack(0, p, _rng.randf() * TAU, r * 1.35, r * 1.35, life, a, b, 0.4, g)
		_flat(0, p, r * 0.12, r * 1.1, 0.55, a.lerp(dust, 0.4), dust, g * 0.7, {"thick": 0.2})
		_dust_ring(p, r, dust, q, 30.0)
		_rocks(p, r, q, 26.0, 1.0)
		_emit("g_streak", p + Vector3(0.0, 0.2, 0.0), {"dir": Vector3.UP, "cone": 1.0, "cone_pow": 0.9, "speed": Vector2(4.0, 12.0), "count": _n(24.0, q),
			"life": Vector2(0.3, 0.7), "psize": Vector2(0.7, 1.3), "stagger": 0.1, "disc_r": r * 0.3, "gravity": Vector3(0.0, -16.0, 0.0),
			"drag": 1.6, "bounce": 0.35, "tint": _lin(a, 1.2)})
		fx.light(p + Vector3(0.0, 0.8, 0.0), b, 4.0 * g, 6.0 + r, 0.3)

func _line_burst(p: Vector3, q: float, dust: Color) -> void:
	_rocks(p, 3.0, q, 10.0, 0.6)
	_emit("g_puff", p + Vector3(0.0, 0.2, 0.0), {"dir": Vector3.UP, "cone": 0.7, "count": _n(6.0, q), "speed": Vector2(1.0, 3.0),
		"life": Vector2(0.8, 1.3), "psize": Vector2(1.0, 1.8), "disc_r": 0.8, "drag": 2.0, "gravity": Vector3(0.0, 0.5, 0.0), "turb": 1.5, "tint": _lin(dust)})

func _crack_line(e: Dictionary, f: Node3D) -> void:
	var q := _budget(e, 4.0)
	if q < 0.0:
		return
	var cs := _cols_hero(e, f)
	var a := cs[0]
	var b := cs[1]
	var g := gain(e)
	var p := _gp(pos(e, f, "feet"))
	var dv := _flat_dir(e, f)
	var reach := float(e.get("reach", 9.0)) * size(e)
	var wd := float(e.get("width", 0.7)) * size(e)
	var life := dur(e, 3.0)
	_crack(1, p + dv * (reach * 0.5), _yaw(dv), wd * 1.6, reach * 0.5, life, a, b, 0.3, g * 1.2)
	# Embers rise from the seam as the crack runs.
	for k in 4:
		var kp := p + dv * (reach * (float(k) + 0.5) / 4.0)
		var dl := 0.05 + float(k) * 0.07
		fx.after(dl, _seam_embers.bind(kp, a, q, life))
	_emit("g_streak", p + Vector3(0.0, 0.2, 0.0), {"dir": Vector3.UP, "cone": 0.9, "speed": Vector2(3.0, 9.0), "count": _n(14.0, q),
		"life": Vector2(0.25, 0.55), "psize": Vector2(0.6, 1.1), "stagger": 0.05, "gravity": Vector3(0.0, -14.0, 0.0), "drag": 1.4, "tint": _lin(a, 1.2)})
	fx.light(p + dv * (reach * 0.3) + Vector3(0.0, 0.5, 0.0), b, 2.5 * g, 6.0, minf(life, 1.5))

func _seam_embers(p: Vector3, c: Color, q: float, life: float) -> void:
	_emit("g_spark", p + Vector3(0.0, 0.1, 0.0), {"dir": Vector3.UP, "cone": 0.5, "speed": Vector2(0.8, 2.5), "count": _n(8.0, q),
		"life": Vector2(0.8, 1.5), "psize": Vector2(0.5, 0.9), "stagger": minf(life * 0.6, 2.4), "disc_r": 1.6, "gravity": Vector3(0.0, 0.6, 0.0),
		"drag": 0.7, "turb": 2.5, "tint": _lin(c, 0.9)})

# ================================================================ pillar

func _pillar(e: Dictionary, f: Node3D) -> void:
	var q := _budget(e, 8.0)
	if q < 0.0:
		return
	var mi := PILLAR_MODES.find(String(e.get("mode", "fire")))
	if mi < 0:
		mi = 0
	var cs := _cols(e, f, String(PILLAR_MODES[mi]))
	var p := _gp(pos(e, f, "target"))
	var r := float(e.get("radius", 1.2)) * size(e)
	var h := float(e.get("height", 9.0)) * size(e)
	var d := dur(e, 1.4)
	var g := gain(e)
	var pool := "g_pillar_a" if PILLAR_ADD[mi] else "g_pillar_m"
	var u := {"mode": mi, "seed": _seed(e), "intensity": g, "dims": Vector2(r, h), "col_a": cs[0], "col_b": cs[1], "col_c": cs[2]}
	var pr := {"pos": p, "yaw": _rng.randf() * TAU, "dur": d, "s0": Vector3(r, h, r), "s1": Vector3(r, h, r), "u": u}
	if bool(e.get("follow", false)) and f != null:
		pr["follow_anchor"] = String(e.get("at", "feet"))
		pr["fighter"] = f
	fx.props.add(pool, pr)
	var flare: float = PILLAR_FLARE[mi]
	if flare > 0.0:
		_flat(2, p, r * 2.6, r * 2.6, d, cs[0], cs[1], g * flare)
		_flat(0, p, r * 0.5, r * 3.4, 0.45, cs[0], cs[1], g * flare * 0.9)
	fx.light(p + Vector3(0.0, 1.5, 0.0), cs[1], 3.5 * g, 6.0 + r * 2.0, minf(d, 1.0))
	var st := minf(d * 0.6, 2.4)
	match mi:
		0:   # fire: sparks rise out of the flames
			_emit("g_spark", p, {"dir": Vector3.UP, "cone": 0.35, "speed": Vector2(4.0, 10.0), "count": _n(30.0, q), "life": Vector2(0.8, 1.6),
				"psize": Vector2(0.7, 1.3), "stagger": st, "disc_r": r * 0.8, "gravity": Vector3(0.0, 2.0, 0.0), "drag": 0.7, "turb": 3.0,
				"tint": _lin(cs[1], 1.3)})
		1:   # light: slow motes
			_emit("g_spark", p, {"dir": Vector3.UP, "cone": 0.5, "speed": Vector2(1.0, 3.5), "count": _n(24.0, q), "life": Vector2(1.2, 2.2),
				"psize": Vector2(0.45, 0.9), "stagger": st, "disc_r": r * 1.1, "gravity": Vector3(0.0, 0.3, 0.0), "drag": 0.4, "turb": 1.0,
				"tint": _lin(cs[0], 1.1)})
		2:   # lightning: cold flash and sparks at the foot
			_flash(p + Vector3(0.0, 0.8, 0.0), cs[0], Vector2(2.2, 3.0), Vector2(0.1, 0.14))
			_emit("g_streak", p + Vector3(0.0, 0.2, 0.0), {"dir": Vector3.UP, "cone": 1.3, "speed": Vector2(4.0, 13.0), "count": _n(24.0, q),
				"life": Vector2(0.15, 0.45), "psize": Vector2(0.6, 1.2), "stagger": minf(d * 0.7, 1.0), "disc_r": r, "gravity": Vector3(0.0, -14.0, 0.0),
				"drag": 1.8, "bounce": 0.3, "tint": _lin(cs[1], 1.5)})
		3:   # water: spray and mist
			_emit("g_spark", p, {"dir": Vector3.UP, "cone": 0.5, "speed": Vector2(5.0, 11.0), "count": _n(26.0, q), "life": Vector2(0.8, 1.4),
				"psize": Vector2(0.5, 0.9), "stagger": st, "disc_r": r * 0.8, "gravity": Vector3(0.0, -12.0, 0.0), "drag": 0.6, "tint": _lin(cs[0], 0.8)})
			_emit("g_puff", p, {"dir": Vector3.UP, "cone": 1.2, "speed": Vector2(1.0, 3.5), "count": _n(10.0, q), "life": Vector2(0.9, 1.4),
				"psize": Vector2(1.2, 2.0), "stagger": st * 0.5, "disc_r": r * 1.2, "drag": 1.6, "tint": _lin(cs[0], 0.85)})
		4:   # wind: dust and leaves turn around the column
			_emit("g_puff", p, {"dir": Vector3.UP, "cone": 0.3, "speed": Vector2(1.0, 4.0), "count": _n(14.0, q), "life": Vector2(1.0, 1.6),
				"psize": Vector2(1.0, 1.8), "stagger": st, "disc_r": r * 1.2, "swirl": 4.2 * r, "pull": 13.0 * r, "drag": 0.9,
				"gravity": Vector3(0.0, 3.5, 0.0), "tint": _lin(cs[0], 0.6)})
		5:   # ice: shards and cold sparks
			_emit("g_chunk", p + Vector3(0.0, 0.2, 0.0), {"dir": Vector3.UP, "cone": 0.9, "speed": Vector2(3.0, 9.0), "count": _n(18.0, q),
				"life": Vector2(1.0, 1.6), "psize": Vector2(0.4, 1.0), "disc_r": r * 1.2, "radial": 2.0, "stagger": 0.05, "tumble": 10.0,
				"tint": _lin(cs[0], 1.0)})
			_emit("g_streak", p + Vector3(0.0, 0.3, 0.0), {"dir": Vector3.UP, "cone": 1.2, "speed": Vector2(3.0, 9.0), "count": _n(20.0, q),
				"life": Vector2(0.2, 0.5), "psize": Vector2(0.6, 1.1), "stagger": 0.1, "disc_r": r, "gravity": Vector3(0.0, -12.0, 0.0), "drag": 1.5,
				"tint": _lin(cs[0], 1.1)})
		6:   # dark: black smoke rolls out
			_emit("g_puff", p, {"dir": Vector3.UP, "cone": 1.0, "speed": Vector2(1.5, 4.5), "count": _n(18.0, q), "life": Vector2(1.2, 2.0),
				"psize": Vector2(1.4, 2.4), "stagger": st, "disc_r": r * 1.2, "drag": 1.3, "gravity": Vector3(0.0, 1.0, 0.0), "turb": 2.0,
				"tint": _lin(cs[2].lerp(Color(0.18, 0.08, 0.22), 0.5), 1.0)})
			_emit("g_spark", p, {"dir": Vector3.UP, "cone": 0.8, "speed": Vector2(2.0, 6.0), "count": _n(14.0, q), "life": Vector2(0.8, 1.4),
				"psize": Vector2(0.5, 1.0), "stagger": st, "disc_r": r, "gravity": Vector3(0.0, 1.0, 0.0), "drag": 0.7, "turb": 2.0,
				"tint": _lin(cs[1], 1.2)})
		7:   # poison: green vapor and bubbles
			_emit("g_puff", p, {"dir": Vector3.UP, "cone": 0.9, "speed": Vector2(1.0, 3.0), "count": _n(16.0, q), "life": Vector2(1.2, 2.0),
				"psize": Vector2(1.2, 2.2), "stagger": st, "disc_r": r * 1.3, "drag": 1.4, "gravity": Vector3(0.0, 0.8, 0.0), "turb": 1.5,
				"tint": _lin(cs[1].lerp(cs[2], 0.3), 0.9)})
			_emit("g_spark", p, {"dir": Vector3.UP, "cone": 0.6, "speed": Vector2(1.5, 4.0), "count": _n(14.0, q), "life": Vector2(0.8, 1.4),
				"psize": Vector2(0.5, 0.9), "stagger": st, "disc_r": r, "gravity": Vector3(0.0, 0.6, 0.0), "drag": 0.7, "tint": _lin(cs[0], 0.9)})
		8:   # earth: rocks fly up, dust rolls out
			_rocks(p, r * 2.4, q, 24.0, 1.0)
			_dust_ring(p, r * 3.0, _dust_color(e, f), q, 22.0)
		_:   # gold: glitter
			_emit("g_spark", p, {"dir": Vector3.UP, "cone": 0.5, "speed": Vector2(1.5, 5.0), "count": _n(30.0, q), "life": Vector2(1.0, 2.0),
				"psize": Vector2(0.5, 1.1), "stagger": st, "disc_r": r * 1.2, "gravity": Vector3(0.0, 0.4, 0.0), "drag": 0.5, "turb": 1.5,
				"tint": _lin(cs[0], 1.2)})

# ================================================================ tornado

func _tornado(e: Dictionary, f: Node3D) -> void:
	var q := _budget(e, 12.0)
	if q < 0.0:
		return
	var mi := TORNADO_MODES.find(String(e.get("mode", "wind")))
	if mi < 0:
		mi = 0
	var cs := _cols(e, f, String(TORNADO_NAT[mi]))
	var p := _gp(pos(e, f, "target"))
	var r := float(e.get("radius", 2.2)) * size(e)
	var h := float(e.get("height", 7.0)) * size(e)
	var d := dur(e, 3.0)
	var g := gain(e)
	var dv := _flat_dir(e, f)
	var drift := float(e.get("drift", 0.0))
	var pool := "g_tor_a" if TORNADO_ADD[mi] else "g_tor_m"
	var u := {"mode": mi, "seed": _seed(e), "intensity": g, "spin": 0.9 + 0.2 * _rng.randf(), "dims": Vector2(r, h),
		"col_a": cs[0], "col_b": cs[1], "col_c": cs[2]}
	var id := fx.props.add(pool, {"pos": p, "yaw": _rng.randf() * TAU, "dur": d, "s0": Vector3(r, h, r), "s1": Vector3(r, h, r), "u": u})
	if mi == 1 or mi == 6:
		_flat(2, p, r * 2.2, r * 2.2, d, cs[0], cs[1], g * 0.5)
	fx.light(p + Vector3(0.0, 2.0, 0.0), cs[1], 3.0 * g, 8.0 + r, minf(d, 2.0))
	var anchor_name := String(e.get("at", "feet"))
	var rec := {"id": id, "pos": p, "dir": dv, "speed": drift, "age": 0.0, "dur": d, "mi": mi, "next": 0.0, "r": r, "h": h,
		"cs": cs, "q": q, "b_ids": PackedInt32Array(), "b_t": PackedFloat32Array(), "fighter": null, "anchor": anchor_name, "off": Vector3.ZERO}
	if bool(e.get("follow", false)) and f != null:
		rec["fighter"] = f
		rec["off"] = p - _gp(fx.anchor(f, anchor_name))
	var first := _debris(rec, p)
	var first_t := PackedFloat32Array()
	first_t.resize(first.size())
	rec["b_ids"] = first
	rec["b_t"] = first_t
	_tornados.append(rec)
	if _tornados.size() > 4:
		_tornados.remove_at(0)

## Debris for one moment of a tornado. Returns the slots that were used, so tick() can pull them along.
func _debris(torn: Dictionary, p: Vector3) -> PackedInt32Array:
	var mi: int = torn["mi"]
	var r: float = torn["r"]
	var q: float = torn["q"]
	var cs: Array[Color] = torn["cs"]
	var ids := PackedInt32Array()
	var common := {"dir": Vector3.UP, "cone": 0.6, "speed": Vector2(0.5, 2.5), "life": Vector2(0.9, 1.5), "disc_r": r * 0.9, "swirl": 4.5 * r,
		"pull": 14.0 * r, "drag": 0.9, "gravity": Vector3(0.0, 4.0, 0.0), "offset": Vector3(0.0, 0.2, 0.0)}
	var pf := {"psize": Vector2(0.6, 1.2), "stagger": 0.4}
	match mi:
		0:   # wind: leaves and pale dust
			ids.append(_emit("g_chunk", p, _merge(common, {"count": _n(8.0, q), "psize": Vector2(0.7, 1.4), "tumble": 7.0, "stagger": 0.4,
				"tint": _lin(Color(0.55, 0.62, 0.3))})))
			ids.append(_emit("g_puff", p, _merge(common, {"count": _n(5.0, q), "psize": Vector2(1.2, 2.2), "stagger": 0.4, "tint": _lin(cs[0], 0.65)})))
		1:   # fire: embers and smoke
			ids.append(_emit("g_spark", p, _merge(common, {"count": _n(16.0, q), "gravity": Vector3(0.0, 5.0, 0.0), "tint": _lin(cs[1], 1.3)}, pf)))
			ids.append(_emit("g_puff", p, _merge(common, {"count": _n(3.0, q), "psize": Vector2(1.4, 2.4), "stagger": 0.4, "tint": _lin(cs[2], 0.5)})))
		2:   # water: drops and spray
			ids.append(_emit("g_spark", p, _merge(common, {"count": _n(16.0, q), "gravity": Vector3(0.0, 2.5, 0.0), "tint": _lin(cs[0], 0.8)}, pf)))
			ids.append(_emit("g_puff", p, _merge(common, {"count": _n(5.0, q), "psize": Vector2(1.2, 2.0), "stagger": 0.4, "tint": _lin(cs[0], 0.85)})))
		3:   # dark: black shards and smoke
			ids.append(_emit("g_chunk", p, _merge(common, {"count": _n(7.0, q), "psize": Vector2(0.8, 1.6), "tumble": 6.0, "stagger": 0.4, "tint": _lin(Color(0.18, 0.1, 0.24))})))
			ids.append(_emit("g_puff", p, _merge(common, {"count": _n(5.0, q), "psize": Vector2(1.4, 2.4), "stagger": 0.4, "tint": _lin(Color(0.16, 0.08, 0.2))})))
		4:   # ice: snow and shards
			ids.append(_emit("g_spark", p, _merge(common, {"count": _n(14.0, q), "gravity": Vector3(0.0, 2.0, 0.0), "tint": _lin(cs[0], 1.0)}, pf)))
			ids.append(_emit("g_chunk", p, _merge(common, {"count": _n(5.0, q), "psize": Vector2(0.5, 1.1), "tumble": 8.0, "stagger": 0.4, "tint": _lin(cs[0], 0.95)})))
		5:   # sand: grit and thick dust
			ids.append(_emit("g_chunk", p, _merge(common, {"count": _n(9.0, q), "psize": Vector2(0.5, 1.2), "tumble": 6.0, "stagger": 0.4, "tint": _lin(cs[1], 0.8)})))
			ids.append(_emit("g_puff", p, _merge(common, {"count": _n(7.0, q), "psize": Vector2(1.4, 2.4), "stagger": 0.4, "tint": _lin(cs[1], 0.85)})))
		_:   # lightning: charged sparks
			ids.append(_emit("g_spark", p, _merge(common, {"count": _n(18.0, q), "gravity": Vector3(0.0, 2.0, 0.0), "tint": _lin(cs[1], 1.2)}, pf)))
	# A ring of dust at the foot.
	_emit("g_puff", p + Vector3(0.0, 0.15, 0.0), {"dir": Vector3.UP, "cone": 0.4, "count": _n(3.0, q), "speed": Vector2(0.5, 1.5), "life": Vector2(0.9, 1.4),
		"psize": Vector2(1.2, 2.0), "ring_r": r * 0.5, "radial": 1.5, "drag": 1.6, "gravity": Vector3(0.0, 0.5, 0.0), "tint": _lin(Color(0.7, 0.55, 0.4), 0.8)})
	if mi == 6 and _rng.randf() < 0.5:
		_flash(p + Vector3(_rng.randf_range(-1.0, 1.0), 2.0 + _rng.randf() * 3.0, _rng.randf_range(-1.0, 1.0)), cs[0], Vector2(1.5, 2.2), Vector2(0.08, 0.12))
	return ids

func _merge(a: Dictionary, b: Dictionary, c: Dictionary = {}) -> Dictionary:
	var d := a.duplicate()
	d.merge(b, true)
	d.merge(c, true)
	return d

# ================================================================ wall

func _wall(e: Dictionary, f: Node3D) -> void:
	var q := _budget(e, 8.0)
	if q < 0.0:
		return
	var mi := WALL_MODES.find(String(e.get("mode", "fire")))
	if mi < 0:
		mi = 0
	var mode := String(WALL_MODES[mi])
	var nat := mode
	if mode == "thorn":
		nat = "k_thorn"
	elif mode == "ice":
		nat = "k_ice"
	var cs := _cols(e, f, nat)
	var p := _gp(pos(e, f, "target"))
	var len_ := float(e.get("length", 9.0)) * size(e)
	var hgt := float(e.get("height", 2.4)) * size(e)
	var d := dur(e, 4.0)
	var g := gain(e)
	var dv := _flat_dir(e, f)
	var yaw := _yaw(dv)
	var side := Vector3(cos(yaw), 0.0, -sin(yaw))     # the line of the wall: the left and right of the fighter
	if mi <= 3:
		var tw := clampf(len_ / 22.0 * 3.2, 1.0, 2.4)
		var u := {"mode": mi, "seed": _seed(e), "intensity": g, "ext": Vector2(len_, 1.0), "size": Vector2(tw, hgt), "col_a": cs[0], "col_b": cs[1], "col_c": cs[2]}
		fx.props.add("g_wall", {"pos": p, "yaw": yaw, "dur": d, "u": u})
	else:
		var sk := 0 if mode == "ice" else 3
		var hs := hgt * 0.95
		var u := {"mode": sk, "seed": _seed(e), "intensity": 1.0, "ext": Vector2(1.2, len_), "spk": Vector2(hs, 0.34 + hgt * 0.1), "show": 1.0, "delay_span": 0.3,
			"hold_end": 0.8, "lean": 0.12, "col_a": cs[0], "col_b": cs[1], "col_c": cs[2]}
		# The line mesh runs along local +z from 0 to 1. A wall needs it along the side of the fighter: turn it a quarter and center it.
		fx.props.add("g_spk_wall", {"pos": p - side * (len_ * 0.5), "yaw": yaw + PI * 0.5, "dur": d, "u": u})
	var st := minf(d * 0.7, 3.0)
	for k in 3:
		var kp := p + side * (len_ * (float(k) - 1.0) / 3.0)
		match mi:
			0:
				_emit("g_spark", kp, {"dir": Vector3.UP, "cone": 0.4, "speed": Vector2(2.0, 6.0), "count": _n(12.0, q), "life": Vector2(0.8, 1.5),
					"psize": Vector2(0.6, 1.1), "stagger": st, "disc_r": len_ * 0.15, "gravity": Vector3(0.0, 1.5, 0.0), "drag": 0.7, "turb": 2.5, "tint": _lin(cs[1], 1.3)})
			1:
				_emit("g_spark", kp, {"dir": Vector3.UP, "cone": 0.5, "speed": Vector2(1.0, 3.0), "count": _n(10.0, q), "life": Vector2(1.2, 2.0),
					"psize": Vector2(0.45, 0.8), "stagger": st, "disc_r": len_ * 0.15, "gravity": Vector3(0.0, 0.3, 0.0), "drag": 0.5, "turb": 1.0, "tint": _lin(cs[0], 1.1)})
			2:
				_emit("g_puff", kp, {"dir": Vector3.UP, "cone": 0.6, "speed": Vector2(1.0, 3.0), "count": _n(5.0, q), "life": Vector2(1.0, 1.6),
					"psize": Vector2(1.2, 2.0), "stagger": st * 0.5, "disc_r": len_ * 0.15, "swirl": 4.0, "drag": 1.2, "gravity": Vector3(0.0, 1.0, 0.0), "tint": _lin(cs[0], 0.6)})
			3:
				_emit("g_spark", kp, {"dir": Vector3.UP, "cone": 0.5, "speed": Vector2(3.0, 7.0), "count": _n(12.0, q), "life": Vector2(0.7, 1.2),
					"psize": Vector2(0.5, 0.9), "stagger": st, "disc_r": len_ * 0.15, "gravity": Vector3(0.0, -12.0, 0.0), "drag": 0.6, "tint": _lin(cs[0], 0.8)})
			_:
				_emit("g_puff", kp + Vector3(0.0, 0.1, 0.0), {"dir": Vector3.UP, "cone": 0.8, "speed": Vector2(0.5, 2.0), "count": _n(4.0, q), "life": Vector2(0.8, 1.2),
					"psize": Vector2(1.0, 1.6), "disc_r": len_ * 0.15, "drag": 1.8, "gravity": Vector3(0.0, 0.5, 0.0), "tint": _lin(cs[1], 0.7)})
	if mi == 0 or mi == 1:
		fx.light(p + Vector3(0.0, hgt * 0.5, 0.0), cs[1], 3.5 * g, 6.0 + len_ * 0.5, minf(d, 2.5))

# ================================================================ spikes

func _spikes(e: Dictionary, f: Node3D) -> void:
	var q := _budget(e, 8.0)
	if q < 0.0:
		return
	var mi := SPIKE_MODES.find(String(e.get("mode", "ice")))
	if mi < 0:
		mi = 0
	var pat := String(e.get("pattern", "line"))
	if not PATTERNS.has(pat):
		pat = "line"
	var cs := _cols(e, f, String(SPIKE_NAT[mi]))
	var p := _gp(pos(e, f, "feet"))
	var reach := float(e.get("reach", 8.0)) * size(e)
	var num := int(e.get("count", 16))
	var d := dur(e, 2.0)
	var g := gain(e)
	var dv := _flat_dir(e, f)
	var hs := clampf(1.5 + reach * 0.15, 1.2, 3.4) * float(e.get("height_scale", 1.0))
	var rs := clampf(0.24 + hs * 0.1, 0.28, 0.62)
	var total: int = SPIKE_COUNT[pat]
	var show := clampf(float(num) / float(total), 0.1, 1.0)
	var ext := Vector2(reach, reach)
	var span := 0.45
	var yaw := _yaw(dv)
	match pat:
		"line":
			ext = Vector2(clampf(reach * 0.3, 1.8, 3.4), reach)
			span = 0.55
			p += dv * 1.0
		"ring":
			span = 0.18
			yaw = _rng.randf() * TAU
		"field":
			yaw = _rng.randf() * TAU
		_:
			span = 0.5
	var u := {"mode": mi, "seed": _seed(e), "intensity": g, "ext": ext, "spk": Vector2(hs, rs), "show": show, "delay_span": span,
		"hold_end": 0.72, "lean": 0.2, "col_a": cs[0], "col_b": cs[1], "col_c": cs[2]}
	fx.props.add("g_spk_" + pat, {"pos": p, "yaw": yaw, "dur": d, "u": u})
	# Dust and splinters where the spikes break the ground.
	var pts := 3 if pat == "ring" or pat == "field" else 4
	for k in pts:
		var kp := p
		match pat:
			"line", "cone":
				kp = p + dv * (reach * (float(k) + 0.5) / float(pts)) * (0.9 if pat == "cone" else 1.0)
			_:
				var a := TAU * float(k) / float(pts) + 0.7
				kp = p + Vector3(cos(a), 0.0, sin(a)) * reach * (0.7 if pat == "ring" else 0.4)
		var dl := float(k) * (0.07 if pat == "line" or pat == "cone" else 0.03)
		if dl <= 0.0:
			_spike_burst(kp, mi, cs, q)
		else:
			fx.after(dl, _spike_burst.bind(kp, mi, cs, q))
	if mi == 4:
		fx.light(p + dv * (reach * 0.3) + Vector3(0.0, 1.0, 0.0), cs[1], 4.0 * g, 8.0, 0.35)

func _spike_burst(p: Vector3, mi: int, cs: Array[Color], q: float) -> void:
	match mi:
		1, 3:   # earth and thorn: rocks and dust
			_rocks(p, 2.5, q, 8.0, 0.6)
			_emit("g_puff", p + Vector3(0.0, 0.15, 0.0), {"dir": Vector3.UP, "cone": 0.8, "count": _n(5.0, q), "speed": Vector2(0.8, 2.5), "life": Vector2(0.8, 1.3),
				"psize": Vector2(1.0, 1.7), "disc_r": 0.8, "drag": 2.0, "gravity": Vector3(0.0, 0.5, 0.0), "turb": 1.5, "tint": _lin(Color(0.7, 0.55, 0.4), 0.8)})
		4:   # lightning: sparks and a flash
			_emit("g_streak", p + Vector3(0.0, 0.3, 0.0), {"dir": Vector3.UP, "cone": 1.2, "speed": Vector2(4.0, 12.0), "count": _n(14.0, q), "life": Vector2(0.12, 0.35),
				"psize": Vector2(0.6, 1.1), "disc_r": 0.8, "gravity": Vector3(0.0, -14.0, 0.0), "drag": 1.6, "tint": _lin(cs[1], 1.5)})
			_flash(p + Vector3(0.0, 0.8, 0.0), cs[0], Vector2(1.4, 2.0), Vector2(0.08, 0.12))
		_:   # ice and crystal: glittering splinters and cold mist
			_emit("g_streak", p + Vector3(0.0, 0.3, 0.0), {"dir": Vector3.UP, "cone": 1.1, "speed": Vector2(3.0, 9.0), "count": _n(12.0, q), "life": Vector2(0.2, 0.5),
				"psize": Vector2(0.6, 1.1), "disc_r": 0.8, "gravity": Vector3(0.0, -12.0, 0.0), "drag": 1.5, "tint": _lin(cs[0], 1.1)})
			_emit("g_puff", p + Vector3(0.0, 0.15, 0.0), {"dir": Vector3.UP, "cone": 0.9, "count": _n(4.0, q), "speed": Vector2(0.6, 2.0), "life": Vector2(0.8, 1.3),
				"psize": Vector2(1.0, 1.6), "disc_r": 0.8, "drag": 2.0, "gravity": Vector3(0.0, 0.4, 0.0), "tint": _lin(cs[0], 0.7)})

# ================================================================ strike

func _strike(e: Dictionary, f: Node3D) -> void:
	var num := int(e.get("count", 6))
	var q := _budget(e, 6.0 + float(num))
	if q < 0.0:
		return
	var mi := STRIKE_MODES.find(String(e.get("mode", "lightning")))
	if mi < 0:
		mi = 0
	var cs := _cols(e, f, String(STRIKE_NAT[mi]))
	var c := pos(e, f, "target")
	var r := float(e.get("radius", 6.0)) * size(e)
	var life := dur(e, 1.0)
	var spread := float(e.get("spread_time", 0.6))
	if e.get("warm", false):
		spread = minf(spread, 0.2)
	var g := gain(e)
	var n := clampi(int(round(float(num) * (0.5 + 0.5 * q))), 1, 16)
	for i in n:
		var a := _rng.randf() * TAU
		var rr := sqrt(_rng.randf()) * r
		var spot := Vector3(c.x + cos(a) * rr, 0.0, c.z + sin(a) * rr)
		if i == 0:
			spot = Vector3(c.x, 0.0, c.z)
		var dl := spread * float(i) / float(maxi(n, 1)) + _rng.randf() * 0.05
		if dl <= 0.0:
			_strike_one(spot, mi, cs, g, life, q)
		else:
			fx.after(dl, _strike_one.bind(spot, mi, cs, g, life, q))

func _strike_one(spot: Vector3, mi: int, cs: Array[Color], g: float, life: float, q: float) -> void:
	var a := cs[0]
	var b := cs[1]
	var c := cs[2]
	var tint := _lin(b, 1.0)
	var u := {"mode": mi, "seed": _rng.randf() * 30.0, "intensity": 1.0, "col_a": a, "col_b": b, "col_c": c}
	var sc := 2.0 + _rng.randf() * 1.0
	var slife := maxf(life * 2.4, 1.2)
	match mi:
		0:   # lightning: a forked bolt from the sky
			var top := spot + Vector3(_rng.randf_range(-3.0, 3.0), 26.0, _rng.randf_range(-3.0, 3.0))
			_bolt(top, spot, a, b, c, 0.34, 0.26 + _rng.randf() * 0.1, g)
			_flash(spot + Vector3(0.0, 0.8, 0.0), a, Vector2(2.4, 3.4))
			_emit("g_streak", spot + Vector3(0.0, 0.2, 0.0), {"dir": Vector3.UP, "cone": 1.3, "speed": Vector2(4.0, 13.0), "count": _n(18.0, q), "life": Vector2(0.15, 0.4),
				"psize": Vector2(0.6, 1.1), "stagger": 0.03, "gravity": Vector3(0.0, -14.0, 0.0), "drag": 1.7, "bounce": 0.3, "tint": tint * 1.5})
			fx.light(spot + Vector3(0.0, 2.0, 0.0), b, 7.0 * g, 9.0, 0.16)
			_scorch(spot, u, sc, slife)
		1:   # fire: a fireball falls and bursts
			var top := spot + Vector3(-9.0, 24.0, -6.0)
			var fall := 0.38
			fx.ribbons.add("g_bolt", {"mode": 3, "dur": fall + 0.3, "width": 0.7, "intensity": 2.0 * g, "col_a": a, "col_b": b, "col_c": c,
				"update": _meteor_pts.bind(top, spot, fall)})
			fx.after(fall, _fire_hit.bind(spot, a, b, c, tint, q, u, sc, slife, g))
		2:   # light: a beam of light drops from the sky
			var top := spot + Vector3(0.0, 30.0, 0.0)
			fx.ribbons.add("g_bolt", {"mode": 7, "dur": 0.55, "width": 1.1, "intensity": 2.0 * g, "col_a": a, "col_b": b, "col_c": c,
				"update": _beam_pts.bind(top, spot, 0.55)})
			_flat(2, spot, 2.6, 2.6, 0.7, a, b, g * 0.8)
			_emit("g_spark", spot, {"dir": Vector3.UP, "cone": 0.4, "speed": Vector2(2.0, 7.0), "count": _n(18.0, q), "life": Vector2(0.8, 1.5),
				"psize": Vector2(0.5, 1.0), "stagger": 0.4, "disc_r": 1.2, "gravity": Vector3(0.0, 0.5, 0.0), "drag": 0.6, "turb": 1.5, "tint": _lin(a, 1.2)})
			_flash(spot + Vector3(0.0, 0.7, 0.0), a, Vector2(2.0, 2.8), Vector2(0.12, 0.18))
			fx.light(spot + Vector3(0.0, 2.5, 0.0), b, 6.0 * g, 10.0, 0.4)
			_scorch(spot, u, sc, slife)
		_:   # ice: a lance of ice falls, shatters, and leaves frost
			var top := spot + Vector3(7.0, 22.0, 4.0)
			var fall := 0.3
			fx.ribbons.add("g_bolt", {"mode": 0, "dur": fall + 0.2, "width": 0.4, "intensity": 2.0 * g, "col_a": a, "col_b": b, "col_c": c,
				"update": _meteor_pts.bind(top, spot, fall)})
			fx.after(fall, _ice_hit.bind(spot, a, b, tint, q, u, sc, slife, g))

func _scorch(spot: Vector3, u: Dictionary, sc: float, slife: float) -> void:
	fx.props.add("g_scorch", {"pos": Vector3(spot.x, 0.035, spot.z), "yaw": _rng.randf() * TAU, "dur": slife, "s0": Vector3(sc, 1.0, sc),
		"s1": Vector3(sc, 1.0, sc), "u": u})

func _fire_hit(spot: Vector3, a: Color, b: Color, _c: Color, tint: Vector3, q: float, u: Dictionary, sc: float, slife: float, g: float) -> void:
	_flash(spot + Vector3(0.0, 0.8, 0.0), a, Vector2(2.6, 3.6), Vector2(0.14, 0.2))
	_emit("g_streak", spot + Vector3(0.0, 0.3, 0.0), {"dir": Vector3.UP, "cone": 1.1, "cone_pow": 0.9, "speed": Vector2(4.0, 13.0), "count": _n(26.0, q),
		"life": Vector2(0.3, 0.8), "psize": Vector2(0.7, 1.4), "stagger": 0.05, "disc_r": 0.6, "gravity": Vector3(0.0, -14.0, 0.0), "drag": 1.4, "bounce": 0.3, "tint": tint})
	_emit("g_puff", spot + Vector3(0.0, 0.3, 0.0), {"dir": Vector3.UP, "cone": 0.9, "count": _n(8.0, q), "speed": Vector2(1.0, 4.0), "life": Vector2(0.7, 1.1),
		"psize": Vector2(1.2, 2.0), "disc_r": 0.8, "drag": 2.2, "gravity": Vector3(0.0, 1.0, 0.0), "turb": 1.5, "tint": _lin(Color(0.45, 0.38, 0.34), 0.9)})
	_flat(0, spot, 0.5, 3.2, 0.4, a, b, g * 0.8)
	fx.light(spot + Vector3(0.0, 1.2, 0.0), b, 8.0 * g, 10.0, 0.3)
	_scorch(spot, u, sc, slife)

func _ice_hit(spot: Vector3, a: Color, b: Color, tint: Vector3, q: float, u: Dictionary, sc: float, slife: float, g: float) -> void:
	_flash(spot + Vector3(0.0, 0.6, 0.0), a, Vector2(2.0, 2.8))
	_emit("g_streak", spot + Vector3(0.0, 0.3, 0.0), {"dir": Vector3.UP, "cone": 1.2, "speed": Vector2(4.0, 12.0), "count": _n(28.0, q), "life": Vector2(0.25, 0.7),
		"psize": Vector2(0.7, 1.3), "stagger": 0.04, "disc_r": 0.5, "gravity": Vector3(0.0, -14.0, 0.0), "drag": 1.3, "bounce": 0.3, "tint": tint})
	_emit("g_chunk", spot + Vector3(0.0, 0.3, 0.0), {"dir": Vector3.UP, "cone": 1.0, "speed": Vector2(3.0, 9.0), "count": _n(10.0, q), "life": Vector2(0.8, 1.4),
		"psize": Vector2(0.5, 1.1), "disc_r": 0.5, "gravity": Vector3(0.0, -18.0, 0.0), "drag": 0.5, "bounce": 0.3, "tumble": 10.0, "tint": _lin(a)})
	_flat(0, spot, 0.5, 2.8, 0.35, a, b, g * 0.7)
	fx.light(spot + Vector3(0.0, 1.0, 0.0), b, 5.0 * g, 8.0, 0.25)
	_scorch(spot, u, sc, slife)

## Points of a falling streak. The head is accelerating, the tail follows.
func _meteor_pts(_id: int, age: float, _k: float, top: Vector3, spot: Vector3, fall: float) -> PackedVector4Array:
	var k := clampf(age / fall, 0.0, 1.0)
	var head := top.lerp(spot, k * k)
	var tail := top.lerp(spot, clampf(k * k - 0.3, 0.0, 1.0))
	var shrink := clampf(1.0 - (age - fall) * 3.5, 0.0, 1.0)
	var pts := PackedVector4Array()
	for j in 6:
		var s := float(j) / 5.0
		var pp := tail.lerp(head, s)
		pts.append(Vector4(pp.x, pp.y, pp.z, lerpf(0.1, 1.0, s) * shrink))
	return pts

## A beam of light from the sky: grows fast, then thins out.
func _beam_pts(_id: int, age: float, _k: float, top: Vector3, spot: Vector3, life: float) -> PackedVector4Array:
	var k := clampf(age / life, 0.0, 1.0)
	var w := sin(k * PI) * (1.0 - 0.4 * k)
	var pts := PackedVector4Array()
	for j in 4:
		var s := float(j) / 3.0
		var pp := top.lerp(spot, s)
		pts.append(Vector4(pp.x, pp.y, pp.z, w * lerpf(0.55, 1.0, s)))
	return pts

func _bolt(top: Vector3, spot: Vector3, a: Color, b: Color, c: Color, width: float, d: float, g: float) -> void:
	var pts := _jag(top, spot, 16, 1.2)
	fx.ribbons.add("g_bolt", {"mode": 1, "dur": d, "width": width, "intensity": 2.4 * g, "col_a": a, "col_b": b, "col_c": c, "points": pts,
		"seed": _rng.randf() * 10.0})
	var k := _rng.randi_range(4, 9)
	var p0 := Vector3(pts[k].x, pts[k].y, pts[k].z)
	var p1 := p0 + Vector3(_rng.randf_range(-5.0, 5.0), -_rng.randf_range(5.0, 11.0), _rng.randf_range(-5.0, 5.0))
	p1.y = maxf(p1.y, 0.2)
	fx.ribbons.add("g_bolt", {"mode": 1, "dur": d * 0.8, "width": width * 0.5, "intensity": 1.8 * g, "col_a": a, "col_b": b, "col_c": c,
		"points": _jag(p0, p1, 9, 0.8), "seed": _rng.randf() * 10.0})

## A jagged line from a to b with n points (at most 24).
func _jag(a: Vector3, b: Vector3, n: int, amp: float) -> PackedVector4Array:
	var pts := PackedVector4Array()
	var d := b - a
	var s1 := d.cross(Vector3.UP)
	if s1.length() < 0.01:
		s1 = Vector3.RIGHT
	s1 = s1.normalized()
	var s2 := d.cross(s1).normalized()
	for i in n:
		var k := float(i) / float(n - 1)
		var pp := a.lerp(b, k)
		if i > 0 and i < n - 1:
			var m := amp * (0.4 + 0.6 * sin(k * PI))
			pp += s1 * _rng.randf_range(-m, m) + s2 * _rng.randf_range(-m, m)
		pts.append(Vector4(pp.x, pp.y, pp.z, lerpf(0.6, 1.0, k)))
	return pts

# ================================================================ wave

func _wave(e: Dictionary, f: Node3D) -> void:
	var q := _budget(e, 8.0)
	if q < 0.0:
		return
	var mi := WAVE_MODES.find(String(e.get("mode", "water")))
	if mi < 0:
		mi = 0
	var cs := _cols(e, f, String(WAVE_MODES[mi]))
	var dv := _flat_dir(e, f)
	var p := _gp(pos(e, f, "feet")) + dv * 1.2
	var reach := float(e.get("reach", 14.0)) * size(e)
	var h := float(e.get("height", 2.2)) * size(e)
	var w := float(e.get("width", 7.0)) * size(e)
	var d := dur(e, 1.4)
	var g := gain(e)
	var depth := clampf(h * 1.4, 2.0, 5.0)
	var u := {"mode": mi, "seed": _seed(e), "intensity": g, "dims": Vector3(w, h, depth), "col_a": cs[0], "col_b": cs[1], "col_c": cs[2]}
	fx.props.add("g_wave", {"pos": p, "to": p + dv * reach, "yaw": _yaw(dv), "dur": d, "ease": "lin", "u": u})
	_waves.append({"pos": p, "dir": dv, "dist": reach, "age": 0.0, "dur": d, "mi": mi, "w": w, "h": h, "cs": cs, "next": 0.0, "q": q})
	if _waves.size() > 3:
		_waves.remove_at(0)
	fx.light(p + dv * (reach * 0.3) + Vector3(0.0, 1.0, 0.0), cs[1], 3.0 * g, 8.0, minf(d, 1.0))

func _spray(wv: Dictionary) -> void:
	var dv: Vector3 = wv["dir"]
	var k := clampf(float(wv["age"]) / float(wv["dur"]), 0.0, 1.0)
	var cp: Vector3 = (wv["pos"] as Vector3) + dv * (float(wv["dist"]) * k)
	var w: float = wv["w"]
	var h: float = wv["h"]
	var cs: Array[Color] = wv["cs"]
	var q: float = wv["q"]
	var perp := Vector3(dv.z, 0.0, -dv.x)
	var at := cp + perp * (_rng.randf_range(-0.45, 0.45) * w) + dv * 0.8 + Vector3(0.0, h * 0.75, 0.0)
	var common := {"dir": (dv + Vector3(0.0, 0.9, 0.0)).normalized(), "cone": 0.7, "speed": Vector2(2.0, 6.0), "life": Vector2(0.5, 0.9)}
	match int(wv["mi"]):
		0:   # water: foam and drops
			_emit("g_puff", at, _merge(common, {"count": _n(3.0, q), "psize": Vector2(1.0, 1.8), "disc_r": 0.6, "drag": 1.6, "gravity": Vector3(0.0, -2.0, 0.0), "tint": _lin(cs[0], 0.85)}))
			_emit("g_streak", at, _merge(common, {"count": _n(8.0, q), "psize": Vector2(0.5, 0.9), "life": Vector2(0.3, 0.6), "gravity": Vector3(0.0, -14.0, 0.0), "drag": 1.2, "tint": _lin(cs[0], 0.9)}))
		1:   # lava: embers and smoke
			_emit("g_streak", at, _merge(common, {"count": _n(8.0, q), "psize": Vector2(0.7, 1.3), "life": Vector2(0.4, 0.8), "gravity": Vector3(0.0, -12.0, 0.0), "drag": 1.0, "tint": _lin(cs[1], 1.3)}))
			_emit("g_puff", at, _merge(common, {"count": _n(2.0, q), "psize": Vector2(1.2, 2.0), "drag": 1.8, "gravity": Vector3(0.0, 1.0, 0.0), "tint": _lin(cs[2].lerp(Color(0.2, 0.2, 0.2), 0.5), 0.6)}))
		2:   # sand: dust and grit
			_emit("g_puff", at, _merge(common, {"count": _n(4.0, q), "psize": Vector2(1.2, 2.2), "disc_r": 0.8, "drag": 1.8, "gravity": Vector3(0.0, 0.3, 0.0), "tint": _lin(cs[1], 0.85)}))
			_emit("g_chunk", at, _merge(common, {"count": _n(3.0, q), "psize": Vector2(0.4, 0.9), "life": Vector2(0.6, 1.0), "gravity": Vector3(0.0, -14.0, 0.0), "drag": 0.6, "tumble": 8.0, "tint": _lin(cs[1], 0.8)}))
		_:   # ice: splinters and snow
			_emit("g_streak", at, _merge(common, {"count": _n(8.0, q), "psize": Vector2(0.6, 1.1), "life": Vector2(0.3, 0.6), "gravity": Vector3(0.0, -12.0, 0.0), "drag": 1.2, "tint": _lin(cs[1], 1.2)}))
			_emit("g_puff", at, _merge(common, {"count": _n(2.0, q), "psize": Vector2(1.0, 1.6), "drag": 1.8, "gravity": Vector3(0.0, 0.2, 0.0), "tint": _lin(cs[0], 0.7)}))

# ================================================================ patch

func _patch(e: Dictionary, f: Node3D) -> void:
	var q := _budget(e, 5.0)
	if q < 0.0:
		return
	var mi := PATCH_MODES.find(String(e.get("mode", "fire")))
	if mi < 0:
		mi = 0
	var cs := _cols(e, f, String(PATCH_NAT[mi]))
	var p := _gp(pos(e, f, "target"))
	var r := float(e.get("radius", 3.0)) * size(e)
	var d := dur(e, 5.0)
	var g := gain(e)
	var sd := _seed(e)
	var u := {"mode": mi, "seed": sd, "intensity": g, "radius": r, "col_a": cs[0], "col_b": cs[1], "col_c": cs[2]}
	var pr := {"pos": Vector3(p.x, 0.035, p.z), "yaw": _rng.randf() * TAU, "dur": d, "s0": Vector3(r, 1.0, r), "s1": Vector3(r, 1.0, r), "u": u}
	if bool(e.get("follow", false)) and f != null:
		pr["follow_anchor"] = "feet"
		pr["fighter"] = f
		pr["follow_off"] = Vector3(0.0, 0.035, 0.0)
	fx.props.add("g_patch", pr)
	var st := minf(d * 0.7, 3.2)
	match mi:
		0:   # fire: tongues of flame stand up on the patch, embers rise
			fx.props.add("g_flames", {"pos": p, "yaw": _rng.randf() * TAU, "dur": d, "u": {"mode": 0, "seed": sd, "intensity": g, "ext": Vector2(r * 0.85, r * 0.85),
				"size": Vector2(clampf(r * 0.4, 0.8, 1.6), clampf(r * 0.55, 1.0, 2.2)), "grow_time": 0.1, "col_a": cs[0], "col_b": cs[1], "col_c": cs[2]}})
			_emit("g_spark", p, {"dir": Vector3.UP, "cone": 0.5, "speed": Vector2(1.5, 5.0), "count": _n(30.0, q), "life": Vector2(0.8, 1.6),
				"psize": Vector2(0.6, 1.2), "stagger": st, "disc_r": r * 0.8, "gravity": Vector3(0.0, 1.5, 0.0), "drag": 0.7, "turb": 3.0, "tint": _lin(cs[1], 1.3)})
			fx.light(p + Vector3(0.0, 0.9, 0.0), cs[1], 3.0 * g, 5.0 + r * 1.5, minf(d, 3.0))
		1:   # frost: ice crystals grow out of the ground
			var hs := clampf(r * 0.32, 0.5, 1.2)
			fx.props.add("g_spk_frost", {"pos": p, "yaw": _rng.randf() * TAU, "dur": d, "u": {"mode": 0, "seed": sd, "intensity": 1.0, "ext": Vector2(r * 0.85, r * 0.85),
				"spk": Vector2(hs, hs * 0.22), "show": 0.8, "delay_span": 0.1, "hold_end": 0.86, "lean": 0.25, "col_a": cs[0], "col_b": cs[1], "col_c": cs[2]}})
			_emit("g_spark", p + Vector3(0.0, 0.3, 0.0), {"dir": Vector3.UP, "cone": 0.8, "speed": Vector2(0.3, 1.2), "count": _n(24.0, q), "life": Vector2(1.0, 1.8),
				"psize": Vector2(0.4, 0.8), "stagger": st, "disc_r": r * 0.9, "gravity": Vector3(0.0, -0.3, 0.0), "drag": 0.5, "turb": 1.0, "tint": _lin(cs[0], 1.1)})
		2:   # poison: green vapor and bubbles
			_emit("g_puff", p + Vector3(0.0, 0.1, 0.0), {"dir": Vector3.UP, "cone": 0.5, "speed": Vector2(0.4, 1.4), "count": _n(18.0, q), "life": Vector2(1.4, 2.2),
				"psize": Vector2(1.2, 2.0), "stagger": st, "disc_r": r * 0.85, "drag": 1.2, "gravity": Vector3(0.0, 0.5, 0.0), "turb": 1.2,
				"tint": _lin(cs[1].lerp(cs[2], 0.35), 0.8)})
			_emit("g_spark", p + Vector3(0.0, 0.1, 0.0), {"dir": Vector3.UP, "cone": 0.5, "speed": Vector2(0.8, 2.5), "count": _n(16.0, q), "life": Vector2(0.8, 1.4),
				"psize": Vector2(0.4, 0.8), "stagger": st, "disc_r": r * 0.8, "gravity": Vector3(0.0, 0.8, 0.0), "drag": 0.6, "tint": _lin(cs[0], 0.9)})
		3:   # holy: motes of light rise
			_emit("g_spark", p, {"dir": Vector3.UP, "cone": 0.4, "speed": Vector2(1.0, 3.5), "count": _n(30.0, q), "life": Vector2(1.2, 2.2),
				"psize": Vector2(0.45, 0.9), "stagger": st, "disc_r": r * 0.9, "gravity": Vector3(0.0, 0.2, 0.0), "drag": 0.5, "turb": 1.0, "tint": _lin(cs[0], 1.2)})
			fx.light(p + Vector3(0.0, 1.0, 0.0), cs[1], 2.5 * g, 5.0 + r * 1.5, minf(d, 3.0))
		4:   # dark: wisps of black smoke and violet sparks
			_emit("g_puff", p + Vector3(0.0, 0.1, 0.0), {"dir": Vector3.UP, "cone": 0.5, "speed": Vector2(0.5, 1.8), "count": _n(18.0, q), "life": Vector2(1.4, 2.2),
				"psize": Vector2(1.2, 2.2), "stagger": st, "disc_r": r * 0.8, "drag": 1.2, "gravity": Vector3(0.0, 0.7, 0.0), "turb": 2.0, "swirl": 3.0, "pull": 1.0,
				"tint": _lin(Color(0.16, 0.08, 0.2), 1.0)})
			_emit("g_spark", p, {"dir": Vector3.UP, "cone": 0.7, "speed": Vector2(1.5, 4.0), "count": _n(14.0, q), "life": Vector2(0.8, 1.4),
				"psize": Vector2(0.45, 0.9), "stagger": st, "disc_r": r * 0.8, "gravity": Vector3(0.0, 0.8, 0.0), "drag": 0.7, "turb": 2.0, "tint": _lin(cs[1], 1.2)})
		_:   # water: little drops jump
			_emit("g_spark", p, {"dir": Vector3.UP, "cone": 0.5, "speed": Vector2(2.0, 5.0), "count": _n(24.0, q), "life": Vector2(0.6, 1.1),
				"psize": Vector2(0.45, 0.9), "stagger": st, "disc_r": r * 0.9, "gravity": Vector3(0.0, -12.0, 0.0), "drag": 0.5, "tint": _lin(cs[0], 0.8)})

# ================================================================ leap shadow

## A dark blob on the ground under a jumping fighter. Keys: radius (2.0 m), time (0.5 s), from (1.25) and to (0.75): the blob shrinks from
## radius*from to radius*to while it fades (a falling body casts a smaller, sharper shadow); alpha (0.55); color (palette key, default
## "trim", darkened); follow (true: stays under the fighter); at (default "feet").
func _leap_shadow(e: Dictionary, f: Node3D) -> void:
	var p := _gp(pos(e, f, "feet"))
	var r := float(e.get("radius", 2.0)) * size(e)
	var d := dur(e, 0.5)
	var c := col(e, "color", f, "trim")
	var dark := Color(c.r * 0.18, c.g * 0.18, c.b * 0.18)
	var u := {"alpha": float(e.get("alpha", 0.55)), "col": dark, "aspect": float(e.get("aspect", 1.0)), "seed": _seed(e)}
	var k0 := float(e.get("from", 1.25))
	var k1 := float(e.get("to", 0.75))
	var pr := {"pos": Vector3(p.x, 0.04, p.z), "yaw": 0.0, "dur": d, "s0": Vector3(r * k0, 1.0, r * k0), "s1": Vector3(r * k1, 1.0, r * k1), "s_ease": "out", "u": u}
	if bool(e.get("follow", false)) and f != null:
		pr["follow_anchor"] = "feet"
		pr["fighter"] = f
		pr["follow_off"] = Vector3(0.0, 0.04, 0.0)
	fx.props.add("g_blob", pr)

# ================================================================ dust

func _dust(e: Dictionary, f: Node3D) -> void:
	var q := _budget(e, 3.0)
	if q < 0.0:
		return
	var kind := String(e.get("kind", "plume"))
	var p := _gp(pos(e, f, "feet"))
	var c := _dust_color(e, f, true)
	var k := size(e)
	match kind:
		"wave":
			var r := float(e.get("radius", 5.0)) * k
			_dust_ring(p, r, c, q, 36.0)
			_flat(0, p, r * 0.25, r, 0.8, c.lightened(0.25), c, gain(e) * 0.3, {"thick": 0.3})
		"burst":
			var r := float(e.get("radius", 3.0)) * k
			_emit("g_puff", p + Vector3(0.0, 0.2, 0.0), {"dir": Vector3.UP, "cone": 1.3, "count": _n(22.0, q), "speed": Vector2(2.0, 7.0), "life": Vector2(0.9, 1.5),
				"psize": Vector2(1.0, 2.0) * k, "disc_r": r * 0.3, "drag": 2.0, "gravity": Vector3(0.0, 0.5, 0.0), "turb": 2.0, "tint": _lin(c)})
			_rocks(p, r, q, 14.0, 0.6)
		_:
			var h := float(e.get("height", 6.0)) * k
			var sp := sqrt(h) * 2.2
			_emit("g_puff", p + Vector3(0.0, 0.2, 0.0), {"dir": Vector3.UP, "cone": 0.28, "count": _n(26.0, q), "speed": Vector2(sp * 0.4, sp), "life": Vector2(1.2, 2.0),
				"psize": Vector2(1.4, 2.6) * k, "disc_r": 0.7 * k, "drag": 1.4, "gravity": Vector3(0.0, 0.8, 0.0), "turb": 2.0, "stagger": 0.25, "tint": _lin(c)})
			_dust_ring(p, 3.0 * k, c, q, 14.0)

# ================================================================ meshes (built once, cached in static vars)

## A tube of radius 1 and height 1. UV.x runs around (seamless), UV.y is 0 at the bottom and 1 at the top.
static func _tube_mesh(seg: int, rows: int) -> ArrayMesh:
	var v := PackedVector3Array()
	var uv := PackedVector2Array()
	var nrm := PackedVector3Array()
	var idx := PackedInt32Array()
	for j in rows + 1:
		var fj := float(j) / float(rows)
		for i in seg + 1:
			var a := float(i) / float(seg) * TAU
			v.append(Vector3(cos(a), fj, sin(a)))
			nrm.append(Vector3(cos(a), 0.0, sin(a)))
			uv.append(Vector2(float(i) / float(seg), fj))
	for j in rows:
		for i in seg:
			var a0 := j * (seg + 1) + i
			var b0 := a0 + seg + 1
			idx.append_array(PackedInt32Array([a0, a0 + 1, b0, a0 + 1, b0 + 1, b0]))
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = v
	arr[Mesh.ARRAY_NORMAL] = nrm
	arr[Mesh.ARRAY_TEX_UV] = uv
	arr[Mesh.ARRAY_INDEX] = idx
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	m.custom_aabb = AABB(Vector3(-1.8, -0.1, -1.8), Vector3(3.6, 1.4, 3.6))
	return m

## A grid for the wave: x across (-0.5 .. 0.5), z along the travel (-0.5 .. 0.5), UV.y 0 at the back. The shader makes the shape.
static func _wave_mesh(cols_: int, rows: int) -> ArrayMesh:
	var v := PackedVector3Array()
	var uv := PackedVector2Array()
	var nrm := PackedVector3Array()
	var idx := PackedInt32Array()
	for j in rows + 1:
		for i in cols_ + 1:
			var u := float(i) / float(cols_)
			var w := float(j) / float(rows)
			v.append(Vector3(u - 0.5, 0.0, w - 0.5))
			nrm.append(Vector3.UP)
			uv.append(Vector2(u, w))
	for j in rows:
		for i in cols_:
			var a0 := j * (cols_ + 1) + i
			var b0 := a0 + cols_ + 1
			idx.append_array(PackedInt32Array([a0, b0, a0 + 1, a0 + 1, b0, b0 + 1]))
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = v
	arr[Mesh.ARRAY_NORMAL] = nrm
	arr[Mesh.ARRAY_TEX_UV] = uv
	arr[Mesh.ARRAY_INDEX] = idx
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	m.custom_aabb = AABB(Vector3(-20.0, -1.0, -8.0), Vector3(40.0, 8.0, 16.0))
	return m

## Upright quads for tongues of flame and beams. Per vertex: UV corner, UV2 foot (unit space), COLOR (width, height, delay, id random).
## line: 22 tongues along x in -0.5 .. 0.5 (z = 0). field: 20 tongues spread over the unit disc.
static func _tongue_mesh(line: bool) -> ArrayMesh:
	var rng := RandomNumberGenerator.new()
	rng.seed = 21 if line else 22
	var n := 22 if line else 20
	var cols_ := 2
	var rows := 7
	var v := PackedVector3Array()
	var uv := PackedVector2Array()
	var uv2 := PackedVector2Array()
	var cl := PackedColorArray()
	var nrm := PackedVector3Array()
	var idx := PackedInt32Array()
	var feet: Array[Vector2] = []
	for k in n:
		if line:
			feet.append(Vector2(((float(k) + 0.5) / float(n) - 0.5) + rng.randf_range(-0.012, 0.012), rng.randf_range(-0.04, 0.04)))
		else:
			var best := Vector2.ZERO
			var best_d := -1.0
			for _try in 14:
				var a := rng.randf() * TAU
				var rr := sqrt(rng.randf())
				var cand := Vector2(cos(a) * rr, sin(a) * rr)
				var md := 9.0
				for o in feet:
					md = minf(md, o.distance_to(cand))
				if md > best_d:
					best_d = md
					best = cand
			feet.append(best)
	for k in n:
		var ft: Vector2 = feet[k]
		var delay := absf(ft.x) * 2.0 if line else ft.length()
		var col_k := Color(rng.randf(), rng.randf(), clampf(delay, 0.0, 1.0), rng.randf())
		var base := v.size()
		for j in rows + 1:
			for i in cols_ + 1:
				v.append(Vector3(ft.x, float(j) / float(rows), ft.y))
				uv.append(Vector2(float(i) / float(cols_), float(j) / float(rows)))
				uv2.append(ft)
				cl.append(col_k)
				nrm.append(Vector3.UP)
		for j in rows:
			for i in cols_:
				var a0 := base + j * (cols_ + 1) + i
				var b0 := a0 + cols_ + 1
				idx.append_array(PackedInt32Array([a0, a0 + 1, b0, a0 + 1, b0 + 1, b0]))
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = v
	arr[Mesh.ARRAY_NORMAL] = nrm
	arr[Mesh.ARRAY_TEX_UV] = uv
	arr[Mesh.ARRAY_TEX_UV2] = uv2
	arr[Mesh.ARRAY_COLOR] = cl
	arr[Mesh.ARRAY_INDEX] = idx
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	m.custom_aabb = AABB(Vector3(-30.0, -1.0, -30.0), Vector3(60.0, 14.0, 60.0))
	return m

## Spike feet for a pattern, in unit space: Vector2(x, z), plus a height bias 0..1 and a start delay 0..1.
static func _spike_feet(pattern: String) -> Array:
	var rng := RandomNumberGenerator.new()
	rng.seed = 11
	var out: Array = []     # [Vector2 foot, float height bias, float delay]
	match pattern:
		"line":
			for row in 10:
				for lane in 3:
					var z := (float(row) + 0.5) / 10.0 + rng.randf_range(-0.03, 0.03)
					var x := (float(lane) - 1.0) * 0.3 + rng.randf_range(-0.08, 0.08)
					out.append([Vector2(x, z), rng.randf(), clampf(z, 0.0, 1.0)])
		"ring":
			for k in 18:
				var a := (float(k) + rng.randf_range(-0.2, 0.2)) / 18.0 * TAU
				out.append([Vector2(cos(a), sin(a)) * rng.randf_range(0.93, 1.03), rng.randf_range(0.5, 1.0), rng.randf()])
			for k in 8:
				var a := (float(k) + 0.5 + rng.randf_range(-0.2, 0.2)) / 8.0 * TAU
				out.append([Vector2(cos(a), sin(a)) * 0.58, rng.randf_range(0.0, 0.6), rng.randf()])
		"field":
			var pts: Array[Vector2] = []
			for k in 34:
				var best := Vector2.ZERO
				var best_d := -1.0
				for _try in 14:
					var a := rng.randf() * TAU
					var rr := sqrt(rng.randf())
					var cand := Vector2(cos(a), sin(a)) * rr
					var md := 9.0
					for o in pts:
						md = minf(md, o.distance_to(cand))
					if md > best_d:
						best_d = md
						best = cand
				pts.append(best)
				out.append([best, rng.randf(), rng.randf()])
		_:
			var counts := [3, 5, 6, 8, 9]
			var dists := [0.18, 0.38, 0.58, 0.78, 0.97]
			for row in 5:
				var cn: int = counts[row]
				for k in cn:
					var a := ((float(k) + 0.5) / float(cn) - 0.5) * 1.24 + rng.randf_range(-0.05, 0.05)
					var dd: float = float(dists[row]) + rng.randf_range(-0.03, 0.03)
					out.append([Vector2(sin(a), cos(a)) * dd, rng.randf(), dd])
	return out

## Spikes of one pattern in one mesh: 12 sides and 6 rows each. Per vertex: UV (angle, height 0..1), UV2 foot, COLOR (height random,
## width random, start delay, rank). The rank (a random order) lets the CPU show only the first `count` spikes. fx_spike.gdshader builds the cone.
static func _spike_mesh(pattern: String) -> ArrayMesh:
	var feet := _spike_feet(pattern)
	var n := feet.size()
	var rng := RandomNumberGenerator.new()
	rng.seed = 12
	var order: Array = range(n)
	for i in range(n - 1, 0, -1):
		var j := rng.randi_range(0, i)
		var tmp: int = order[i]
		order[i] = order[j]
		order[j] = tmp
	var sides := 12
	var rows := 6
	var v := PackedVector3Array()
	var uv := PackedVector2Array()
	var uv2 := PackedVector2Array()
	var cl := PackedColorArray()
	var nrm := PackedVector3Array()
	var idx := PackedInt32Array()
	for k in n:
		var ft: Vector2 = feet[k][0]
		var hb: float = feet[k][1]
		var dl: float = feet[k][2]
		var rank := (float(order[k]) + 0.5) / float(n)
		var col_k := Color(clampf(0.15 + 0.85 * hb, 0.0, 1.0), rng.randf(), clampf(dl, 0.0, 1.0), rank)
		var base := v.size()
		for j in rows + 1:
			for i in sides + 1:
				v.append(Vector3(ft.x, float(j) / float(rows), ft.y))
				uv.append(Vector2(float(i) / float(sides), float(j) / float(rows)))
				uv2.append(ft)
				cl.append(col_k)
				nrm.append(Vector3.UP)
		for j in rows:
			for i in sides:
				var a0 := base + j * (sides + 1) + i
				var b0 := a0 + sides + 1
				idx.append_array(PackedInt32Array([a0, a0 + 1, b0, a0 + 1, b0 + 1, b0]))
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = v
	arr[Mesh.ARRAY_NORMAL] = nrm
	arr[Mesh.ARRAY_TEX_UV] = uv
	arr[Mesh.ARRAY_TEX_UV2] = uv2
	arr[Mesh.ARRAY_COLOR] = cl
	arr[Mesh.ARRAY_INDEX] = idx
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	m.custom_aabb = AABB(Vector3(-30.0, -1.0, -30.0), Vector3(60.0, 10.0, 60.0))
	return m

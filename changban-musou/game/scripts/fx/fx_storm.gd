class_name FxStorm
extends FxModule
## Storms, symbols and sound (docs/FX_CATALOG.md section 2.3): storm, sound_wave, arrow_rain, circle, banner_aura, charge,
## power_up, rune_burst. Every pool is built in setup(). A handler only starts pooled pieces and sets uniforms.
## Pool and prop names start with st_ so that they cannot clash with other families.
##
## Storm pieces are GPU bursts of fx_burst drawn by fx_petal (one pool and one material per kind). The swirl comes from the
## `swirl` and `pull` uniforms of fx_burst: tangential push `swirl`, constant pull to the axis `pull`. With drag d, a piece
## settles on a circle of radius R when swirl = v*d and pull = v*v/R, where v = turns * 2 PI * R (see _swirl_burst).

const MAX_TIME := 5.0          # longest storm and circle (s)
const POOL_LIFE := 5.3         # hide time of a storm slot: MAX_TIME + a little
const SOUND_STYLES := ["drum", "roar", "bell", "qi"]
const SOUND_AT := ["feet", "head", "chest", "chest"]
const ARROW_STYLES := ["arrow", "fire", "ice", "light"]
const CIRCLE_MODES := ["talisman", "bagua", "magic", "seal", "lotus", "sun", "moon", "star"]
const CIRCLE_ACCENT := ["paper", "rune", "rune", "ember", "petal", "ember", "snow", "spark"]

# One entry for each kind of piece.
# id, base, flip, amp, spin, grow, wob: uniforms of fx_petal (piece type, half size in m, flip rate, flip swing, spin, growth, wobble).
# drag, v (climb in heights per piece life; negative = falls), turb, pk (pull factor), ring and disc (start region as a share of the
# radius), life (longest life of a piece, s), slots and amount (pool), c1 and c2 (default colors).
const KIND := {
	"petal": {"id": 0, "base": 0.14, "flip": 6.0, "amp": 0.0, "spin": 1.6, "grow": 0.0, "wob": 0.0,
		"drag": 2.6, "v": 1.0, "turb": 4.0, "pk": 1.0, "ring": 0.72, "disc": 0.28, "life": 2.4, "slots": 3, "amount": 100, "c1": "#ff9ec2", "c2": "#fff0f4"},
	"feather": {"id": 1, "base": 0.26, "flip": 0.0, "amp": 0.9, "spin": 0.5, "grow": 0.0, "wob": 0.0,
		"drag": 2.0, "v": -1.0, "turb": 3.0, "pk": 0.6, "ring": 0.0, "disc": 0.95, "life": 3.0, "slots": 3, "amount": 100, "c1": "#f6f3ec", "c2": "#cfd8e8"},
	"leaf": {"id": 2, "base": 0.15, "flip": 4.0, "amp": 0.0, "spin": 2.2, "grow": 0.0, "wob": 0.0,
		"drag": 2.8, "v": 1.0, "turb": 6.0, "pk": 1.0, "ring": 0.72, "disc": 0.28, "life": 2.6, "slots": 3, "amount": 100, "c1": "#6fae3c", "c2": "#d9a63a"},
	"snow": {"id": 3, "base": 0.06, "flip": 0.0, "amp": 0.0, "spin": 0.0, "grow": 0.0, "wob": 0.0,
		"drag": 1.6, "v": -1.1, "turb": 3.0, "pk": 0.5, "ring": 0.0, "disc": 1.0, "life": 3.0, "slots": 3, "amount": 100, "c1": "#ffffff", "c2": "#cfe6ff"},
	"ember": {"id": 4, "base": 0.075, "flip": 0.0, "amp": 0.0, "spin": 0.0, "grow": 0.0, "wob": 0.0,
		"drag": 1.4, "v": 1.4, "turb": 5.0, "pk": 1.0, "ring": 0.6, "disc": 0.4, "life": 1.8, "slots": 3, "amount": 100, "c1": "#ff7a22", "c2": "#ffc24a"},
	"spark": {"id": 5, "base": 0.04, "flip": 0.0, "amp": 0.0, "spin": 0.0, "grow": 0.0, "wob": 0.0,
		"drag": 1.0, "v": 1.6, "turb": 2.0, "pk": 1.0, "ring": 0.7, "disc": 0.3, "life": 1.0, "slots": 3, "amount": 100, "c1": "#ffd06a", "c2": "#fff4c8"},
	"ash": {"id": 6, "base": 0.05, "flip": 0.0, "amp": 0.0, "spin": 1.0, "grow": 0.0, "wob": 0.0,
		"drag": 1.8, "v": -1.0, "turb": 3.0, "pk": 0.6, "ring": 0.0, "disc": 0.95, "life": 3.0, "slots": 3, "amount": 100, "c1": "#8c8680", "c2": "#4c4844"},
	"paper": {"id": 7, "base": 0.2, "flip": 5.0, "amp": 0.0, "spin": 1.2, "grow": 0.0, "wob": 0.0,
		"drag": 2.4, "v": 0.8, "turb": 5.0, "pk": 1.0, "ring": 0.72, "disc": 0.28, "life": 2.4, "slots": 3, "amount": 100, "c1": "#f0dc98", "c2": "#e6c878"},
	"ink": {"id": 8, "base": 0.14, "flip": 0.0, "amp": 0.0, "spin": 0.0, "grow": 1.4, "wob": 0.0,
		"drag": 2.6, "v": 0.9, "turb": 3.0, "pk": 1.0, "ring": 0.72, "disc": 0.28, "life": 2.0, "slots": 3, "amount": 100, "c1": "#14141c", "c2": "#2c2c3c"},
	"bubble": {"id": 9, "base": 0.13, "flip": 0.0, "amp": 0.0, "spin": 0.0, "grow": 0.0, "wob": 0.07,
		"drag": 1.8, "v": 0.85, "turb": 2.5, "pk": 0.8, "ring": 0.6, "disc": 0.4, "life": 3.0, "slots": 3, "amount": 100, "c1": "#bfe8ff", "c2": "#ffffff"},
	"rune": {"id": 10, "base": 0.22, "flip": 0.0, "amp": 0.0, "spin": 0.6, "grow": 0.0, "wob": 0.0,
		"drag": 2.2, "v": 0.9, "turb": 2.0, "pk": 1.0, "ring": 0.6, "disc": 0.4, "life": 2.0, "slots": 3, "amount": 64, "c1": "#8fd0ff", "c2": "#ffffff"},
	"banner": {"id": -1, "base": 0.3, "flip": 0.0, "amp": 0.0, "spin": 0.0, "grow": 0.0, "wob": 0.0,
		"drag": 2.4, "v": 0.5, "turb": 3.0, "pk": 1.0, "ring": 0.7, "disc": 0.3, "life": 3.0, "slots": 2, "amount": 24, "c1": "#d8332a", "c2": "#ffcf5a"},
}

# Storm presets: kind, colors, and the numbers that suit the kind. The rest comes from the type defaults.
const STORMS := {
	"storm_petal": {"kind": "petal", "color": "#ff9ec2", "color2": "#fff0f4", "swirl": 0.6},
	"storm_feather": {"kind": "feather", "color": "#f6f3ec", "color2": "#cfd8e8", "swirl": 0.35, "height": 4.5, "count": 40},
	"storm_leaf": {"kind": "leaf", "color": "#6fae3c", "color2": "#d9a63a", "swirl": 0.7},
	"storm_snow": {"kind": "snow", "color": "#ffffff", "color2": "#cfe6ff", "swirl": 0.25, "radius": 3.5, "height": 5.0, "count": 80},
	"storm_ember": {"kind": "ember", "color": "#ff7a22", "color2": "#ffc24a", "swirl": 0.9, "radius": 2.4, "height": 4.5, "count": 56},
	"storm_spark": {"kind": "spark", "color": "#ffd06a", "color2": "#fff4c8", "swirl": 1.1, "radius": 2.4, "count": 56},
	"storm_ash": {"kind": "ash", "color": "#8c8680", "color2": "#4c4844", "swirl": 0.3, "height": 5.0, "count": 70},
	"storm_paper": {"kind": "paper", "color": "#f0dc98", "color2": "#e6c878", "swirl": 0.7, "count": 36},
	"storm_ink": {"kind": "ink", "color": "#14141c", "color2": "#2c2c3c", "swirl": 0.5, "count": 36},
	"storm_bubble": {"kind": "bubble", "color": "#bfe8ff", "color2": "#ffffff", "swirl": 0.3, "count": 40},
}

static var _band: ArrayMesh

var _follow: Array = []      # live storms that follow a fighter: {id, f, e, left}


func setup(fx_: Fx) -> void:
	super.setup(fx_)
	_build_storm_pools()
	var tex := Fx.noise_fbm()
	var plane := PlaneMesh.new()
	plane.size = Vector2(2.0, 2.0)
	fx.props.pool("st_sound", 14, plane, "fx_sound", {"noise": tex})
	fx.props.pool("st_circle", 4, plane, "fx_circle", {"noise": tex})
	fx.props.pool("st_band", 4, _tube(), "fx_banner_ring", {"noise": tex, "mode": 0})
	fx.props.pool("st_bring", 2, plane, "fx_banner_ring", {"noise": tex, "mode": 1})
	# Arrows: one pool for each style, drawn by fx_arrow. Dust for the landings.
	for sid in ARROW_STYLES.size():
		var hw := 0.1 if sid == 0 else 0.16
		var am := fx.sm("fx_arrow", {"style": sid, "half_w": hw})
		fx.pool_new("st_arrow_" + str(sid), 3, 96, 4.3, fx.quad_mesh(am, Vector2.ONE), {}, "fx_burst")
	var dust_mat := fx.smoke_material(Color(0.62, 0.48, 0.34), Color(0.18, 0.15, 0.13), 0.42, 1.0)
	fx.pool_new("st_adust", 3, 28, 3.6, fx.quad_mesh(dust_mat, Vector2.ONE), {}, "fx_burst")
	# Charge: pieces that fly in. The path is made by fx_charge, the streak by fx_charge_draw.
	var cm := fx.sm("fx_charge_draw", {})
	fx.pool_new("st_charge", 3, 90, 2.2, fx.quad_mesh(cm, Vector2.ONE), {}, "fx_charge")


func _build_storm_pools() -> void:
	for kname in KIND:
		var K: Dictionary = KIND[kname]
		var mat: ShaderMaterial
		if String(kname) == "banner":
			mat = fx.sm("fx_banner", {"base": float(K.base)})
		else:
			mat = fx.sm("fx_petal", {"kind": int(K.id), "base": float(K.base), "flip_rate": float(K.flip), "flip_amp": float(K.amp),
				"spin_rate": float(K.spin), "grow": float(K.grow), "wobble": float(K.wob)})
		fx.pool_new("st_" + String(kname), int(K.slots), int(K.amount), POOL_LIFE, fx.quad_mesh(mat, Vector2.ONE), {}, "fx_burst")


## An open unit tube (radius 1, height 1, UV.x around, UV.y 0 at the bottom). The prop scale sets radius and height.
static func _tube() -> ArrayMesh:
	if _band == null:
		var seg := 40
		var rows := 4
		var v := PackedVector3Array()
		var uv := PackedVector2Array()
		var nrm := PackedVector3Array()
		var idx := PackedInt32Array()
		for j in rows + 1:
			var fy := float(j) / float(rows)
			for i in seg + 1:
				var a := float(i) / float(seg) * TAU
				v.append(Vector3(cos(a), fy, sin(a)))
				nrm.append(Vector3(cos(a), 0.0, sin(a)))
				uv.append(Vector2(float(i) / float(seg), fy))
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
		_band = m
	return _band


func register(types: Dictionary, presets: Dictionary) -> void:
	types["storm"] = _storm
	types["sound_wave"] = _sound_wave
	types["arrow_rain"] = _arrow_rain
	types["circle"] = _circle
	types["banner_aura"] = _banner_aura
	types["charge"] = _charge
	types["power_up"] = _power_up
	types["rune_burst"] = _rune_burst
	for pname in STORMS:
		var pre: Dictionary = (STORMS[pname] as Dictionary).duplicate()
		pre["type"] = "storm"
		presets[pname] = pre
	presets["sound_drum"] = {"type": "sound_wave", "style": "drum", "color": "#ffb050", "color2": "#fff0c8"}
	presets["sound_roar"] = {"type": "sound_wave", "style": "roar", "color": "#ff6a30", "color2": "#ffe0a0", "radius": 9.0}
	presets["sound_bell"] = {"type": "sound_wave", "style": "bell", "color": "#ffd36a", "color2": "#ffffff", "count": 4}
	presets["sound_qi"] = {"type": "sound_wave", "style": "qi", "color": "#5fe0c0", "color2": "#e8fff8"}
	presets["arrow_rain"] = {"type": "arrow_rain", "style": "arrow", "color": "#ffffff", "color2": "#ffffff"}
	presets["arrow_rain_fire"] = {"type": "arrow_rain", "style": "fire", "color": "#ff7a22", "color2": "#ffe08a"}
	presets["arrow_rain_ice"] = {"type": "arrow_rain", "style": "ice", "color": "#bfe8ff", "color2": "#ffffff"}
	presets["arrow_rain_light"] = {"type": "arrow_rain", "style": "light", "color": "#ffe08a", "color2": "#ffffff"}
	presets["circle_talisman"] = {"type": "circle", "mode": "talisman", "color": "#f2c14e", "color2": "#e8301c"}
	presets["circle_bagua"] = {"type": "circle", "mode": "bagua", "color": "#e8b84a", "color2": "#fff2c0"}
	presets["circle_magic"] = {"type": "circle", "mode": "magic", "color": "#7a6cff", "color2": "#e6dcff"}
	presets["circle_seal"] = {"type": "circle", "mode": "seal", "color": "#d83a2a", "color2": "#ffd070"}
	presets["circle_lotus"] = {"type": "circle", "mode": "lotus", "color": "#ff7aa8", "color2": "#fff0c0"}
	presets["circle_sun"] = {"type": "circle", "mode": "sun", "color": "#ff9a20", "color2": "#fff4c0"}
	presets["circle_moon"] = {"type": "circle", "mode": "moon", "color": "#8fb8ff", "color2": "#ffffff"}
	presets["circle_star"] = {"type": "circle", "mode": "star", "color": "#ffd84a", "color2": "#ffffff"}
	presets["banner_aura"] = {"type": "banner_aura", "color": "#d8332a", "color2": "#ffcf5a"}
	presets["banner_aura_gold"] = {"type": "banner_aura", "color": "#ffc23a", "color2": "#fff1b0"}
	presets["charge"] = {"type": "charge", "color": "#9fc4ff", "color2": "#ffffff"}
	presets["charge_fire"] = {"type": "charge", "color": "#ff7a22", "color2": "#ffe08a"}
	presets["charge_light"] = {"type": "charge", "color": "#ffe9a0", "color2": "#ffffff"}
	presets["power_up"] = {"type": "power_up", "color": "#9fd0ff", "color2": "#ffffff"}
	presets["power_up_gold"] = {"type": "power_up", "color": "#ffc23a", "color2": "#fff1b0"}
	presets["rune_burst"] = {"type": "rune_burst", "color": "#8fd0ff", "color2": "#ffffff"}


func tick(_dt: float, real: float) -> void:
	var i := 0
	while i < _follow.size():
		var s: Dictionary = _follow[i]
		var fn: Variant = s.get("f")
		s["left"] = float(s["left"]) - real
		if float(s["left"]) <= 0.0 or not is_instance_valid(fn):
			_follow.remove_at(i)
			continue
		var ee: Dictionary = s["e"]
		fx.slot_move(int(s["id"]), fx.place(ee, fn as Node3D, String(s["anchor"])), 0.0)
		i += 1


func clear() -> void:
	_follow.clear()


# ---------------------------------------------------------------- helpers

## All uniforms of fx_burst, so a pool slot never keeps a value of an earlier use. `over` replaces some of them.
func _burst_params(over: Dictionary) -> Dictionary:
	var d := {"dir": Vector3.UP, "cone": 0.6, "cone_pow": 1.0, "speed": Vector2(1.0, 3.0), "gravity": Vector3.ZERO, "drag": 1.0,
		"life": Vector2(0.5, 1.0), "psize": Vector2.ONE, "count": 10.0, "stagger": 0.0, "offset": Vector3.ZERO, "ring_r": 0.0,
		"disc_r": 0.0, "radial": 0.0, "bounce": 0.0, "tumble": 0.0, "turb": 0.0, "grow": 0.0, "tint": Vector3.ONE,
		"tint2": Vector3(-1.0, -1.0, -1.0), "stick": 0.0, "swirl": 0.0, "pull": 0.0}
	d.merge(over, true)
	return d


## A color as a tint for particles (they take linear values, not sRGB).
static func _lin(c: Color, g: float) -> Vector3:
	var l := c.srgb_to_linear()
	return Vector3(l.r, l.g, l.b) * g


func _col1(e: Dictionary, f: Node3D, K: Dictionary) -> Color:
	if e.has("color"):
		return col(e, "color", f, "fx")
	return Color(String(K.c1))


func _col2(e: Dictionary, f: Node3D, K: Dictionary) -> Color:
	if e.has("color2"):
		return col(e, "color2", f, "fx2")
	return Color(String(K.c2))


func _add_follow(id: int, f: Node3D, e: Dictionary, secs: float, def_anchor: String = "feet") -> void:
	if id < 0 or f == null:
		return
	var i := 0
	while i < _follow.size():
		if int((_follow[i] as Dictionary)["id"]) == id:
			_follow.remove_at(i)
		else:
			i += 1
	_follow.append({"id": id, "f": f, "e": e, "left": secs, "anchor": def_anchor})


func _flash(p: Vector3, c: Color, k: float) -> void:
	var pool := "flash_c" if c.b > c.r else "flash"
	fx.emit(pool, p, _burst_params({"dir": Vector3.UP, "cone": 0.2, "speed": Vector2(0.0, 0.2), "drag": 4.0, "count": 2.0,
		"life": Vector2(0.12, 0.18), "psize": Vector2(1.4, 1.9) * k}))


# ---------------------------------------------------------------- storm

## One burst of a storm kind at `at`. o: radius, height, time, count, swirl (turns per second), c1, c2, gain, size. Returns the slot id.
## Pieces start on a ring (rising kinds, from the ground) or over the whole disc (falling kinds, from the top).
## Physics (fx_burst, drag d, turns per second s, radius R): v = 2 PI s R, swirl = v d, pull = v v / R (times the kind factor),
## and lift or fall = d * (height / life) * factor. The numbers were tuned with a Python copy of the shader (see docs/reports/fx_storm.md).
func _swirl_burst(kind: String, at: Vector3, o: Dictionary) -> int:
	var K: Dictionary = KIND[kind]
	var R := maxf(float(o.get("radius", 3.0)), 0.3)
	var H := maxf(float(o.get("height", 4.0)), 0.5)
	var T := clampf(float(o.get("time", 3.0)), 0.3, MAX_TIME)
	var n := mini(int(o.get("count", 60)), int(K.amount))
	if n <= 0:
		return -1
	var d := float(K.drag)
	var vt := TAU * float(o.get("swirl", 0.6)) * R
	var life_hi := maxf(minf(float(K.life), T * 0.6), 0.4)
	var life_lo := life_hi * 0.7
	var stag := maxf(T - life_hi, 0.0)
	var vk := float(K.v)
	var falling := vk < 0.0
	var vy := H / (life_hi * 0.85) * absf(vk)
	var gy := -d * vy if falling else d * vy
	var y0 := H if falling else 0.1
	var sz := float(o.get("size", 1.0))
	var g := float(o.get("gain", 1.0))
	var c1: Color = o.get("c1", Color(String(K.c1)))
	var c2: Color = o.get("c2", Color(String(K.c2)))
	var p := _burst_params({"dir": Vector3.DOWN if falling else Vector3.UP, "cone": 0.35, "speed": Vector2(0.1, 0.8),
		"gravity": Vector3(0.0, gy, 0.0), "drag": d, "life": Vector2(life_lo, life_hi), "psize": Vector2(0.75, 1.3) * sz,
		"count": float(n), "stagger": stag, "offset": Vector3(0.0, y0, 0.0), "ring_r": R * float(K.ring), "disc_r": R * float(K.disc),
		"turb": float(K.turb), "tint": _lin(c1, g), "tint2": _lin(c2, g), "swirl": vt * d, "pull": vt * vt / R * float(K.pk)})
	return fx.emit("st_" + kind, at, p)


func _storm(e: Dictionary, f: Node3D) -> void:
	var kind := String(e.get("kind", "petal"))
	if not KIND.has(kind) or kind == "banner":
		kind = "petal"
	var prio := int(e.get("prio", 1))
	var q := fx.admit(8.0, prio)
	if q < 0.15 and prio < 2:
		return
	var K: Dictionary = KIND[kind]
	var s := size(e)
	var o := {"radius": float(e.get("radius", 3.0)) * s, "height": float(e.get("height", 4.0)) * s, "time": dur(e, 3.0),
		"count": cnt(e, 60, q), "swirl": float(e.get("swirl", 0.6)), "c1": _col1(e, f, K), "c2": _col2(e, f, K),
		"gain": gain(e), "size": sqrt(maxf(s, 0.01))}
	var id := _swirl_burst(kind, pos(e, f, "feet"), o)
	if bool(e.get("follow", false)) and f != null:
		_add_follow(id, f, e, float(o["time"]) + 1.0)


# ---------------------------------------------------------------- sound waves

func _sound_wave(e: Dictionary, f: Node3D) -> void:
	var sid := SOUND_STYLES.find(String(e.get("style", "drum")))
	if sid < 0:
		sid = 0
	var prio := int(e.get("prio", 1))
	var q := fx.admit(6.0, prio)
	if q < 0.15 and prio < 2:
		return
	var n := clampi(int(round(float(e.get("count", 3)) * (0.5 + 0.5 * q))), 1, 6)
	if bool(e.get("warm", false)):
		n = 1
	var T := dur(e, 0.9)
	var R := float(e.get("radius", 8.0)) * size(e)
	var p := pos(e, f, String(SOUND_AT[sid]))
	var d := dir(e, f)
	var c1 := col(e, "color", f, "fx")
	var c2 := col(e, "color2", f, "fx2")
	var g := gain(e)
	for i in n:
		var delay := float(i) * T * 0.15
		if delay <= 0.001:
			_sound_ring(sid, p, d, R, T * 0.7, c1, c2, g, i)
		else:
			fx.after(delay, _sound_ring.bind(sid, p, d, R, T * 0.7, c1, c2, g, i))
	if sid == 0:
		# a low ring of dust and a short flash of light, like a drum hit on the ground
		fx.emit("puff", Vector3(p.x, 0.12, p.z), _burst_params({"dir": Vector3.UP, "cone": 0.25, "speed": Vector2(0.1, 0.8),
			"gravity": Vector3(0.0, 0.5, 0.0), "drag": 2.6, "turb": 1.5, "count": 8.0, "life": Vector2(0.5, 0.9),
			"psize": Vector2(0.9, 1.4), "ring_r": 0.6, "radial": R * 0.7}))
		fx.light(p + Vector3(0.0, 0.6, 0.0), c1, 2.4, R * 0.7, 0.2)
	elif sid == 2:
		fx.light(p, c1, 2.0, R * 0.5, 0.2)


## One ring of sound. sid: style (0 drum, 1 roar, 2 bell, 3 qi). dur: life of this ring.
func _sound_ring(sid: int, p: Vector3, d: Vector3, R: float, rd: float, c1: Color, c2: Color, g: float, idx: int) -> void:
	var u := {"style": sid, "col": c1, "col2": c2, "intensity": g * (1.0 - 0.1 * float(idx)), "seed": float(idx) * 1.7 + randf(), "rev": 0.0}
	var sc := R / 0.88    # the ring front sits at 0.88 of the plane radius
	match sid:
		0:
			fx.props.add("st_sound", {"pos": Vector3(p.x, p.y + 0.2, p.z), "dur": rd, "s0": sc * 0.15, "s1": sc, "s_ease": "out", "u": u})
		1:
			var right := Vector3.UP.cross(d)
			if right.length() < 0.01:
				right = Vector3.RIGHT
			right = right.normalized()
			var b := Basis(right, d, right.cross(d))
			fx.props.add("st_sound", {"pos": p, "to": p + d * R * 0.9, "dur": rd, "ease": "out", "basis": b, "s0": sc * 0.1,
				"s1": sc * 0.55, "s_ease": "out", "u": u})
		2:
			fx.props.add("st_sound", {"pos": p, "to": p + Vector3(0.0, 0.4, 0.0), "dur": rd, "ease": "lin", "s0": sc * 0.12, "s1": sc * 0.9,
				"s_ease": "out", "u": u})
		_:
			fx.props.add("st_sound", {"pos": p + Vector3(0.0, -0.8, 0.0), "to": p + Vector3(0.0, 0.5, 0.0), "dur": rd, "ease": "out",
				"s0": sc * 0.1, "s1": sc * 0.7, "s_ease": "out", "u": u})


# ---------------------------------------------------------------- arrow rain

func _arrow_rain(e: Dictionary, f: Node3D) -> void:
	var sid := ARROW_STYLES.find(String(e.get("style", "arrow")))
	if sid < 0:
		sid = 0
	var prio := int(e.get("prio", 1))
	var q := fx.admit(10.0, prio)
	if q < 0.15 and prio < 2:
		return
	var n := mini(cnt(e, 48, q), 96)
	var T := clampf(dur(e, 1.0), 0.3, 3.0)
	var R := float(e.get("radius", 5.0)) * size(e)
	var H := float(e.get("height", 16.0))
	var p := pos(e, f, "target")
	var ground := Vector3(p.x, 0.0, p.z)
	var hd := dir(e, f)
	hd.y = 0.0
	if hd.length() < 0.01:
		hd = fx.fwd(f)
	hd = hd.normalized()
	var slant := 0.22
	var adir := (Vector3.DOWN + hd * slant).normalized()
	var drift := hd * (H * slant * 0.84)   # gravity makes the fall faster, so the arrows drift less
	var c1 := col(e, "color", f, "fx")
	var c2 := col(e, "color2", f, "fx2")
	var g := gain(e)
	var stag := T * 0.8
	fx.emit("st_arrow_" + str(sid), ground, _burst_params({"dir": adir, "cone": 0.045, "speed": Vector2(26.0, 32.0),
		"gravity": Vector3(0.0, -10.0, 0.0), "drag": 0.05, "life": Vector2(1.45, 1.75), "psize": Vector2(0.9, 1.1) * sqrt(maxf(size(e), 0.01)),
		"count": float(n), "stagger": stag, "offset": Vector3(-drift.x, H, -drift.z), "disc_r": R, "tint": _lin(c1, g), "tint2": _lin(c2, g),
		"stick": 1.0}))
	var fall := H / 30.5
	if not bool(e.get("warm", false)):
		fx.after(fall * 0.95, _arrow_land.bind(sid, ground, R, stag, mini(int(float(n) * 0.35), 26), c1, c2, q))


## Dust where the arrows land, and for the fire, ice and light styles a few pieces of the element and a flash of light.
func _arrow_land(sid: int, ground: Vector3, R: float, stag: float, n: int, c1: Color, c2: Color, q: float) -> void:
	if n > 0:
		fx.emit("st_adust", ground + Vector3(0.0, 0.1, 0.0), _burst_params({"dir": Vector3.UP, "cone": 1.0, "speed": Vector2(0.4, 1.6),
			"gravity": Vector3(0.0, 0.4, 0.0), "drag": 2.4, "life": Vector2(0.5, 0.9), "psize": Vector2(0.5, 0.9), "count": float(n),
			"stagger": stag, "disc_r": R, "radial": 0.5, "turb": 1.0}))
	var kinds := ["", "ember", "snow", "spark"]
	var kind := String(kinds[sid])
	if kind != "":
		var o := {"radius": R * 0.7, "height": 2.0, "time": maxf(stag, 0.6) + 0.5, "count": int(round(18.0 * q)), "swirl": 0.2, "c1": c1, "c2": c2,
			"gain": 1.0, "size": 0.8}
		_swirl_burst(kind, ground, o)
	if sid == 1 or sid == 3:
		fx.light(ground + Vector3(0.0, 1.5, 0.0), c1, 2.5, R * 2.0, 0.4)


# ---------------------------------------------------------------- ground symbols

func _circle(e: Dictionary, f: Node3D) -> void:
	var mid := CIRCLE_MODES.find(String(e.get("mode", "magic")))
	if mid < 0:
		mid = 2
	var prio := int(e.get("prio", 1))
	var q := fx.admit(8.0, prio)
	if q < 0.15 and prio < 2:
		return
	var R := float(e.get("radius", 3.2)) * size(e)
	var T := minf(dur(e, 2.5), MAX_TIME)
	var c1 := col(e, "color", f, "fx")
	var c2 := col(e, "color2", f, "fx2")
	var g := pos(e, f, "feet")
	g.y = 0.03
	var u := {"mode": mid, "col": c1, "col2": c2, "spin": float(e.get("spin", 0.5)), "intensity": 1.5 * gain(e), "seed": randf() * 20.0}
	# The symbol is upright for a camera behind the fighter, and it rises a little while it lives.
	fx.props.add("st_circle", {"pos": g, "to": g + Vector3(0.0, 0.3, 0.0), "dur": T, "ease": "inout", "yaw": fx.yaw_of(f) + PI,
		"s0": R * 0.86, "s1": R, "s_ease": "out", "u": u})
	if not bool(e.get("warm", false)):
		fx.light(g + Vector3(0.0, 0.6, 0.0), c1, 2.4, R * 2.0, 0.35)
	if q > 0.4:
		var o := {"radius": R * 0.7, "height": R * 0.9, "time": T, "count": int(round(18.0 * q)), "swirl": 0.35, "c1": c1, "c2": c2,
			"gain": 1.0, "size": 0.8}
		_swirl_burst(String(CIRCLE_ACCENT[mid]), g, o)


# ---------------------------------------------------------------- banner aura, power up

func _banner_aura(e: Dictionary, f: Node3D) -> void:
	var prio := int(e.get("prio", 1))
	var q := fx.admit(10.0, prio)
	if q < 0.15 and prio < 2:
		return
	var R := float(e.get("radius", 5.0)) * size(e)
	var T := minf(dur(e, 6.0), MAX_TIME + 3.0)
	var c1 := col(e, "color", f, "fx")
	var c2 := col(e, "color2", f, "fx2")
	var g := gain(e)
	var p := pos(e, f, "feet")
	p.y = 0.0
	var follow := f != null and bool(e.get("follow", true))
	# flames on the ground
	var ring := {"pos": p + Vector3(0.0, 0.04, 0.0), "dur": T, "s0": R * 0.45, "s1": R, "s_ease": "out", "yaw": randf() * TAU,
		"u": {"mode": 1, "col": c1, "col2": c2, "intensity": 1.2 * g}}
	# rising rings of light around the fighter
	var band := {"pos": p, "dur": T, "s0": Vector3(1.15, 2.7, 1.15), "s1": Vector3(1.15, 2.7, 1.15),
		"u": {"mode": 0, "ring_n": 3.0, "ring_dur": 1.9, "ring_gap": 0.62, "loop_rings": 1.0, "flame": 1.0, "col": c1, "col2": c2, "intensity": 1.2 * g}}
	if follow:
		for pr in [ring, band]:
			var d: Dictionary = pr
			d["follow_anchor"] = "feet"
			d["fighter"] = f
		ring["follow_off"] = Vector3(0.0, 0.04, 0.0)
	fx.props.add("st_bring", ring)
	fx.props.add("st_band", band)
	# small banners and sparks that circle up, in parts of 2.5 s (a storm slot lives at most MAX_TIME)
	var t0 := 0.0
	while t0 < T:
		var part := minf(2.8, T - t0)
		if t0 <= 0.001:
			_banner_pieces(f if follow else null, p, part, c1, c2, q)
		else:
			fx.after(t0, _banner_pieces.bind(f if follow else null, p, part, c1, c2, q))
		t0 += 2.5
	if not bool(e.get("warm", false)):
		fx.light(p + Vector3(0.0, 1.2, 0.0), c1, 3.0, R * 1.2, 0.4)


## Pennants and embers that circle up around a point (or a fighter) for `T` seconds.
func _banner_pieces(f: Variant, p0: Vector3, T: float, c1: Color, c2: Color, q: float) -> void:
	var fn: Node3D = null
	if is_instance_valid(f):
		fn = f as Node3D
	var p := p0
	if fn != null:
		p = fx.anchor(fn, "feet")
	var o := {"radius": 1.9, "height": 3.2, "time": T, "count": int(round(14.0 * q)), "swirl": 0.45, "c1": c1, "c2": c2, "gain": 1.0, "size": 1.0}
	var id := _swirl_burst("banner", p, o)
	var o2 := {"radius": 2.0, "height": 4.0, "time": T, "count": int(round(30.0 * q)), "swirl": 0.8, "c1": c1, "c2": c2, "gain": 1.2, "size": 1.0}
	var id2 := _swirl_burst("ember", p, o2)
	if fn != null:
		_add_follow(id, fn, {"at": "feet"}, T + 1.0)
		_add_follow(id2, fn, {"at": "feet"}, T + 1.0)


func _power_up(e: Dictionary, f: Node3D) -> void:
	var prio := int(e.get("prio", 1))
	var q := fx.admit(5.0, prio)
	if q < 0.15 and prio < 2:
		return
	var T := dur(e, 1.2)
	var c1 := col(e, "color", f, "fx")
	var c2 := col(e, "color2", f, "fx2")
	var g := gain(e)
	var sz := size(e)
	var p := pos(e, f, "feet")
	p.y = 0.0
	var band := {"pos": p, "dur": T, "s0": Vector3(0.9, 2.4, 0.9) * sz, "s1": Vector3(1.2, 2.6, 1.2) * sz,
		"u": {"mode": 0, "ring_n": 3.0, "ring_dur": T * 0.62, "ring_gap": T * 0.16, "loop_rings": 0.0, "flame": 0.0, "col": c1, "col2": c2,
			"intensity": 1.4 * g}}
	if f != null:
		band["follow_anchor"] = "feet"
		band["fighter"] = f
	fx.props.add("st_band", band)
	_sound_ring(3, p + Vector3(0.0, 0.15, 0.0), Vector3.UP, 2.2 * sz, T * 0.6, c1, c2, g, 0)
	var o := {"radius": 0.9 * sz, "height": 2.6 * sz, "time": T, "count": int(round(24.0 * q)), "swirl": 1.2, "c1": c1, "c2": c2, "gain": 1.0, "size": 1.0}
	var id := _swirl_burst("spark", p, o)
	if f != null:
		_add_follow(id, f, {"at": "feet"}, T + 1.0)
	if not bool(e.get("warm", false)):
		fx.light(p + Vector3(0.0, 1.0, 0.0), c1, 3.0, 5.0, 0.25)


# ---------------------------------------------------------------- charge, rune burst

func _charge(e: Dictionary, f: Node3D) -> void:
	var prio := int(e.get("prio", 1))
	var q := fx.admit(5.0, prio)
	if q < 0.15 and prio < 2:
		return
	var T := clampf(dur(e, 0.8), 0.2, 2.0)
	var R := float(e.get("radius", 2.5)) * size(e)
	var n := mini(cnt(e, 40, q), 90)
	var p := pos(e, f, "chest")
	var c1 := col(e, "color", f, "fx")
	var c2 := col(e, "color2", f, "fx2")
	var g := gain(e)
	var id := fx.emit("st_charge", p, {"offset": Vector3.ZERO, "radius": R, "squash": 0.85, "count": float(n), "life": Vector2(T * 0.55, T * 0.8),
		"stagger": T * 0.2, "swirl": 1.6, "psize": Vector2(0.8, 1.3), "tint": _lin(c1, g), "tint2": _lin(c2, g)})
	if bool(e.get("follow", true)) and f != null:
		_add_follow(id, f, e, T + 0.5, "chest")
	# a ring that shrinks to the point, then a flash
	_sound_ring_in(p, R, T, c1, c2, g)
	if not bool(e.get("warm", false)):
		fx.after(T, _charge_end.bind(f, e, c1, size(e)))


func _sound_ring_in(p: Vector3, R: float, T: float, c1: Color, c2: Color, g: float) -> void:
	var u := {"style": 3, "col": c1, "col2": c2, "intensity": g * 0.9, "seed": randf() * 5.0, "rev": 1.0}
	fx.props.add("st_sound", {"pos": p, "dur": T, "s0": R / 0.88 * 1.1, "s1": R * 0.15, "s_ease": "in", "u": u})


func _charge_end(f: Variant, e: Dictionary, c1: Color, k: float) -> void:
	var fn: Node3D = null
	if is_instance_valid(f):
		fn = f as Node3D
	var p := pos(e, fn, "chest")
	_flash(p, c1, k)
	fx.light(p, c1, 4.0, 6.0, 0.15)


func _rune_burst(e: Dictionary, f: Node3D) -> void:
	var prio := int(e.get("prio", 1))
	var q := fx.admit(5.0, prio)
	if q < 0.15 and prio < 2:
		return
	var n := mini(cnt(e, 24, q), 60)
	var sz := size(e)
	var p := pos(e, f, "chest")
	var c1 := col(e, "color", f, "fx")
	var c2 := col(e, "color2", f, "fx2")
	var g := gain(e)
	fx.emit("st_rune", p, _burst_params({"dir": Vector3.UP, "cone": 3.0, "cone_pow": 0.8, "speed": Vector2(3.5, 8.5),
		"gravity": Vector3(0.0, 0.8, 0.0), "drag": 3.0, "life": Vector2(0.9, 1.5), "psize": Vector2(0.7, 1.2) * sqrt(maxf(sz, 0.01)),
		"count": float(n), "stagger": 0.1, "disc_r": 0.2, "turb": 1.5, "tint": _lin(c1, g), "tint2": _lin(c2, g)}))
	_flash(p, c1, sz)
	_sound_ring(3, p, Vector3.UP, 3.0 * sz, 0.6, c1, c2, g, 0)
	if not bool(e.get("warm", false)):
		fx.light(p, c1, 3.0, 6.0, 0.2)

class_name SwordTrail
extends MeshInstance3D
## A smooth sword ribbon. The CPU keeps a short list of blade samples (base and tip).
## The vertex shader joins them with a Catmull-Rom curve, so there is no mesh rebuild.
## Call push() every frame from the owner of the sword.
## Styles (the index is the shader `mode`): 0 blade, 1 heavy, 2 musou, 3 ink, 4 flame, 5 ice, 6 lightning, 7 petals,
## 8 water, 9 wind, 10 dragon, 11 dark, 12 poison, 13 light, 14 spirit.
## Style and colors for one entry of a move: apply_entry(e, palette). clear_style() goes back to the defaults.

const N := 40
const SEG := 160
const ROWS := 8
const NAMES: Array[String] = ["blade", "heavy", "musou", "ink", "flame", "ice", "lightning", "petals", "water", "wind", "dragon", "dark", "poison", "light", "spirit"]
const ALIAS := {"normal": 0, "fire": 4, "frost": 5, "thunder": 6, "electric": 6, "bolt": 6, "sakura": 7, "blossom": 7, "gold": 10, "shadow": 11,
	"holy": 13, "ghost": 14, "toxic": 12}
# life: seconds a sample lives (tail length). w: part of the blade the ribbon covers (0 = hilt, 1 = tip). i: brightness.
# core, mid, tail: HDR colors as the engine reads them (source_color: values above 1 glow). refr: screen refraction.
const STYLES := [
	{"mode": 0, "life": 0.17, "w": Vector2(0.10, 1.18), "i": 0.9, "core": Color(2.8, 3.4, 4.2), "mid": Color(0.7, 1.4, 3.0), "tail": Color(0.12, 0.3, 1.1), "refr": 0.008},
	{"mode": 1, "life": 0.26, "w": Vector2(-0.05, 1.38), "i": 1.0, "core": Color(4.2, 3.6, 2.6), "mid": Color(2.7, 1.6, 0.55), "tail": Color(0.8, 0.3, 0.1), "refr": 0.008},
	{"mode": 2, "life": 0.42, "w": Vector2(-0.35, 1.65), "i": 1.0, "core": Color(4.8, 3.4, 1.7), "mid": Color(3.2, 1.15, 0.25), "tail": Color(1.4, 0.22, 0.05), "refr": 0.008},
	{"mode": 3, "life": 0.34, "w": Vector2(0.0, 1.2), "i": 1.0, "core": Color(2.4, 2.3, 2.0), "mid": Color(0.2, 0.2, 0.22), "tail": Color(0.05, 0.05, 0.06), "refr": 0.004},
	{"mode": 4, "life": 0.30, "w": Vector2(-0.1, 1.35), "i": 0.8, "core": Color(3.6, 2.6, 0.9), "mid": Color(2.4, 0.75, 0.1), "tail": Color(1.0, 0.1, 0.02), "refr": 0.008},
	{"mode": 5, "life": 0.28, "w": Vector2(0.05, 1.25), "i": 0.8, "core": Color(2.6, 3.4, 4.0), "mid": Color(0.7, 1.6, 2.8), "tail": Color(0.2, 0.55, 1.4), "refr": 0.006},
	{"mode": 6, "life": 0.20, "w": Vector2(0.15, 1.25), "i": 1.0, "core": Color(3.6, 3.6, 4.4), "mid": Color(1.4, 1.6, 3.6), "tail": Color(0.5, 0.4, 1.6), "refr": 0.006},
	{"mode": 7, "life": 0.45, "w": Vector2(-0.2, 1.5), "i": 0.8, "core": Color(3.2, 2.4, 2.8), "mid": Color(2.4, 0.9, 1.4), "tail": Color(1.4, 0.4, 0.8), "refr": 0.008},
	{"mode": 8, "life": 0.34, "w": Vector2(-0.1, 1.4), "i": 0.85, "core": Color(2.6, 3.4, 4.0), "mid": Color(0.4, 1.3, 2.8), "tail": Color(0.08, 0.4, 1.4), "refr": 0.022},
	{"mode": 9, "life": 0.38, "w": Vector2(0.05, 1.3), "i": 0.75, "core": Color(3.0, 3.6, 3.2), "mid": Color(1.4, 2.4, 2.0), "tail": Color(0.6, 1.2, 1.0), "refr": 0.004},
	{"mode": 10, "life": 0.34, "w": Vector2(-0.1, 1.4), "i": 0.8, "core": Color(3.6, 3.0, 1.2), "mid": Color(2.4, 1.5, 0.35), "tail": Color(1.2, 0.65, 0.1), "refr": 0.008},
	{"mode": 11, "life": 0.36, "w": Vector2(-0.2, 1.5), "i": 0.9, "core": Color(3.0, 0.25, 0.3), "mid": Color(0.9, 0.2, 1.6), "tail": Color(0.3, 0.06, 0.5), "refr": 0.006},
	{"mode": 12, "life": 0.34, "w": Vector2(-0.05, 1.35), "i": 0.85, "core": Color(2.8, 3.8, 1.2), "mid": Color(0.8, 2.4, 0.4), "tail": Color(0.2, 0.8, 0.15), "refr": 0.008},
	{"mode": 13, "life": 0.24, "w": Vector2(-0.1, 1.45), "i": 0.7, "core": Color(4.0, 3.8, 3.0), "mid": Color(2.8, 2.2, 0.8), "tail": Color(1.4, 0.9, 0.25), "refr": 0.004},
	{"mode": 14, "life": 0.46, "w": Vector2(-0.2, 1.5), "i": 0.6, "core": Color(2.6, 3.4, 4.0), "mid": Color(1.0, 1.8, 2.6), "tail": Color(0.4, 0.8, 1.3), "refr": 0.008},
]

var _pb := PackedVector4Array()
var _pt := PackedVector4Array()
var _n := 0                 # committed samples
var _age := PackedFloat32Array()
var _brk := PackedByteArray()
var _bs: Array[Vector3] = []
var _ts: Array[Vector3] = []
var _since := 0.0
var _clock := 0.0
var _was := false
var _style := 0
var _life := 0.17           # life of the style in use, after the entry's life scale
var _brk_next := false
var _ov := -1               # style set by set_style() or apply_entry(); -1 = follow the style given to push()
var _oc := {}               # color overrides: "core", "mid", "tail"
var _life_mul := 1.0
var _width_mul := 1.0
var _glow_mul := 1.0
var _hold := 0.0            # seconds the ribbon is forced on (Fx `trail` entries)
var _gen := 0               # counts hold() calls, so a late clear_style(gen) cannot kill a newer entry
var _push_style: Variant = 0
var _mat := ShaderMaterial.new()

func _ready() -> void:
	top_level = true
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	global_transform = Transform3D.IDENTITY
	custom_aabb = AABB(Vector3(-300, -60, -300), Vector3(600, 120, 600))
	mesh = _grid()
	_mat.shader = load("res://shaders/fx_trail.gdshader")
	_mat.set_shader_parameter("noise", Fx.noise_fbm())
	_mat.set_shader_parameter("seed", randf() * 10.0)
	material_override = _mat
	_pb.resize(N)
	_pt.resize(N)
	_age.resize(N)
	_brk.resize(N)
	_bs.resize(N)
	_ts.resize(N)
	visible = false
	_apply_style(0)

static func _grid() -> ArrayMesh:
	var v := PackedVector3Array()
	var uv := PackedVector2Array()
	var idx := PackedInt32Array()
	for i in SEG + 1:
		for j in ROWS + 1:
			v.append(Vector3.ZERO)
			uv.append(Vector2(float(i) / SEG, float(j) / ROWS))
	for i in SEG:
		for j in ROWS:
			var a := i * (ROWS + 1) + j
			var b := a + ROWS + 1
			idx.append_array(PackedInt32Array([a, b, a + 1, a + 1, b, b + 1]))
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = v
	arr[Mesh.ARRAY_TEX_UV] = uv
	arr[Mesh.ARRAY_INDEX] = idx
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	m.custom_aabb = AABB(Vector3(-300, -60, -300), Vector3(600, 120, 600))
	return m

# ---------------------------------------------------------------- style API

## Style index from an int (0 blade, 1 heavy, 2 musou, ...) or a name ("flame"). Unknown names give 0.
static func style_index(v: Variant) -> int:
	if v is String or v is StringName:
		var key := String(v)
		var k := NAMES.find(key)
		if k >= 0:
			return k
		return int(ALIAS.get(key, 0))
	return clampi(int(v), 0, NAMES.size() - 1)

## Color from an entry value: a palette key, an element name, "#rrggbb", or [r, g, b]. Returns `def` when it is not known.
static func resolve_color(v: Variant, palette: Dictionary, def: Color) -> Color:
	if v is Color:
		return v
	if v is Array:
		var a: Array = v
		if a.size() >= 3:
			return Color(float(a[0]), float(a[1]), float(a[2]))
		return def
	var s := String(v)
	if s.begins_with("#"):
		return Color(s)
	if palette.has(s):
		var pv: Variant = palette[s]
		if pv is Color:
			return pv
		var ps := String(pv)
		if ps.begins_with("#"):
			return Color(ps)
	if Fx.ELEMENTS.has(s):
		return Fx.ELEMENTS[s]
	return def

## HDR ribbon colors from one body color (0..1) and an optional hot core color.
static func derive(c: Color, core: Variant = null) -> Dictionary:
	var m := maxf(c.r, maxf(c.g, maxf(c.b, 0.001)))
	var n := Color(c.r / m, c.g / m, c.b / m) if m > 1.0 else c
	var cc: Color
	if core is Color:
		var k: Color = core
		var km := maxf(k.r, maxf(k.g, maxf(k.b, 0.001)))
		cc = Color(k.r, k.g, k.b) / km if km > 1.0 else k
	else:
		cc = n.lerp(Color.WHITE, 0.6)
	return {
		"core": Color(cc.r * 4.0, cc.g * 4.0, cc.b * 4.0),
		"mid": Color(3.0 * n.r * n.r, 3.0 * n.g * n.g, 3.0 * n.b * n.b),
		"tail": Color(1.2 * n.r * n.r * n.r, 1.2 * n.g * n.g * n.g, 1.2 * n.b * n.b * n.b),
	}

## Use a style by name (see NAMES) from now on, until clear_style(). The color tints it; the style keeps its pattern.
func set_style(sname: String, color: Color) -> void:
	_ov = style_index(sname)
	_oc = derive(color)
	_refresh()

## One `trail` entry of a move: reads style, color (body), color2 (core), width (1), life (1), glow (1).
## A missing color keeps the style's own colors. This does not turn the ribbon on: push(active) or hold() does that.
func apply_entry(e: Dictionary, palette: Dictionary) -> void:
	_ov = style_index(e.get("style", "blade"))
	_life_mul = clampf(float(e.get("life", 1.0)), 0.3, 3.0)
	_width_mul = clampf(float(e.get("width", 1.0)), 0.3, 3.0)
	_glow_mul = clampf(float(e.get("glow", 1.0)), 0.0, 4.0)
	_oc = {}
	var c1 := _entry_color(e, "color", palette)
	var c2 := _entry_color(e, "color2", palette)
	if c1.a > 0.0 and c2.a > 0.0:
		_oc = derive(c1, c2)
	elif c1.a > 0.0:
		_oc = derive(c1)
	elif c2.a > 0.0:
		_oc = {"core": Color(c2.r * 4.0, c2.g * 4.0, c2.b * 4.0)}
	_refresh()

## A color of the entry, or a transparent color (alpha 0) when the key is missing, empty, or not a known name.
static func _entry_color(e: Dictionary, key: String, palette: Dictionary) -> Color:
	var none := Color(0.0, 0.0, 0.0, 0.0)
	if not e.has(key):
		return none
	var v: Variant = e[key]
	if v is String and String(v) == "":
		return none
	return resolve_color(v, palette, none)

## Own colors (HDR values like the ones in STYLES). They stay until clear_style().
func set_colors(core: Color, mid: Color, tail: Color) -> void:
	_oc = {"core": core, "mid": mid, "tail": tail}
	_refresh()

## Back to the style given to push() and the default colors, width, life and glow.
## With `gen` (the number hold() returned) it does nothing when a newer entry has started since.
func clear_style(gen: int = -1) -> void:
	if gen >= 0 and gen != _gen:
		return
	_ov = -1
	_oc = {}
	_life_mul = 1.0
	_width_mul = 1.0
	_glow_mul = 1.0
	_refresh()

## Forces the ribbon on for `secs` seconds (used by the Fx `trail` entry; the owner of the sword keeps calling push()).
## Returns a number for clear_style(gen).
func hold(secs: float) -> int:
	_hold = maxf(secs, 0.0)
	_gen += 1
	return _gen

func style_name() -> String:
	return NAMES[_style]

func _refresh() -> void:
	# While the ribbon is on, the change shows at once. Otherwise push() applies it when the next swing starts.
	if _was:
		_apply_style(_current_style())

func _current_style() -> int:
	return _ov if _ov >= 0 else style_index(_push_style)

func _apply_style(s: int) -> void:
	_style = s
	var st: Dictionary = STYLES[s]
	var w: Vector2 = st.w
	if not is_equal_approx(_width_mul, 1.0):
		w.x = w.y - (w.y - w.x) * _width_mul
	_life = clampf(float(st.life) * _life_mul, 0.06, 0.55)
	var core: Color = _oc.get("core", st.core)
	var mid: Color = _oc.get("mid", st.mid)
	var tail: Color = _oc.get("tail", st.tail)
	_mat.set_shader_parameter("mode", int(st.mode))
	_mat.set_shader_parameter("life", _life)
	_mat.set_shader_parameter("wrange", w)
	_mat.set_shader_parameter("intensity", float(st.i) * _glow_mul)
	_mat.set_shader_parameter("col_core", core)
	_mat.set_shader_parameter("col_mid", mid)
	_mat.set_shader_parameter("col_tail", tail)
	_mat.set_shader_parameter("refract_amt", float(st.refr))

## base and tip are world positions of the blade. active is true while the blade cuts.
## style: 0 blade, 1 heavy, 2 musou (or any index of NAMES, or a name). A style set by set_style() or apply_entry() wins.
func push(base: Vector3, tip: Vector3, dt: float, active: bool, style: Variant = 0) -> void:
	_clock += dt
	_push_style = style
	if _hold > 0.0:
		_hold -= dt
	var on := active or _hold > 0.0
	var life := _life
	for i in _n:
		_age[i] += dt
	var drop := 0
	while drop < _n and _age[drop] > life:
		drop += 1
	if drop > 0:
		for i in range(drop, _n):
			_bs[i - drop] = _bs[i]
			_ts[i - drop] = _ts[i]
			_age[i - drop] = _age[i]
			_brk[i - drop] = _brk[i]
		_n -= drop
	var live := false
	if on:
		if not _was:
			_apply_style(_current_style())
			life = _life
			_since = 1.0
			if _n > 0:
				_brk_next = true
		live = true
		_since += dt
		if _since >= life / float(N - 6) and _n < N - 1:
			_since = 0.0
			_bs[_n] = base
			_ts[_n] = tip
			_age[_n] = 0.0
			_brk[_n] = 1 if _brk_next else 0
			_brk_next = false
			_n += 1
	_was = on
	var total := _n + (1 if live else 0)
	if total < 2:
		visible = false
		return
	visible = true
	for i in _n:
		_pb[i] = Vector4(_bs[i].x, _bs[i].y, _bs[i].z, _age[i])
		_pt[i] = Vector4(_ts[i].x, _ts[i].y, _ts[i].z, float(_brk[i]))
	if live:
		_pb[_n] = Vector4(base.x, base.y, base.z, 0.0)
		_pt[_n] = Vector4(tip.x, tip.y, tip.z, 0.0)
	_mat.set_shader_parameter("pb", _pb)
	_mat.set_shader_parameter("pt", _pt)
	_mat.set_shader_parameter("count", total)
	_mat.set_shader_parameter("clock", _clock)
	_mat.set_shader_parameter("ramp", clampf(float(total - 2) / 5.0, 0.0, 1.0))

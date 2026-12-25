class_name KitFlora
extends RefCounted
## Plants and rocks kit: trees (pine pine_snow fir cypress broadleaf maple willow bamboo dead burnt), rocks (boulder rock_cluster rock_spire),
## bush, crops (field patch) and reeds (reed bed). Parameters of every type: docs/MAP_KIT.md section 11.
## Meshes are built in GDScript at load by world_flora_gen.gd (8 shapes per tree type, 3 levels of detail), coloured by world_tree.gdshader
## (leaf cards, alpha scissor, back light, wind from the global wind_field) and world_tree_bark.gdshader. Rocks reuse the Poly Haven GLBs.
## Local frame of every type: y = 0 is the ground, trees stand at the origin, crops and reeds are centred on it.

const TYPES := [
	"pine", "pine_snow", "fir", "cypress", "broadleaf", "maple", "willow", "bamboo", "dead", "burnt",
	"boulder", "rock_cluster", "rock_spire", "bush", "crops", "reeds",
]
const TREES := ["pine", "pine_snow", "fir", "cypress", "broadleaf", "maple", "willow", "bamboo", "dead", "burnt"]
const TEX := "res://assets/world/tex/"
const TRIM := "res://assets/world/trim/"
const MODELS := "res://assets/world/models/"
const SH_LEAF := "res://shaders/world_tree.gdshader"
const SH_BARK := "res://shaders/world_tree_bark.gdshader"
const SH_ROCK := "res://shaders/world_tree_rock.gdshader"

## Trunk circle radius at scale 1 (footprint). Bamboo is the clump radius, spire radii come from the layout.
const TRUNK_R := {
	"pine": 0.40, "pine_snow": 0.40, "fir": 0.34, "cypress": 0.30, "broadleaf": 0.52, "maple": 0.42, "willow": 0.58,
	"bamboo": 1.0, "dead": 0.30, "burnt": 0.40,
}

## Look of every tree type. a, b, c = three light colours of the crown (one per tree, by hash of its position), dark = shadow colour,
## bark = trim texture name (assets/world/trim/<bark>_d.jpg), card = leaf card in assets/world/tex.
const STYLE := {
	"pine": {"bark_gain": 2.1, "card": "card_needles.png", "dark": "#0b1b12", "a": "#4f8058", "b": "#41754f", "c": "#5a824a", "bark": "wood_bark", "bark_tint": "#d8c4b0", "transmit": 0.35, "up_bias": 0.35, "shade": 0.62},
	"pine_snow": {"bark_gain": 2.1, "card": "card_needles.png", "dark": "#0b1b12", "a": "#46745a", "b": "#3d6c52", "c": "#4d7656", "bark": "wood_bark", "bark_tint": "#d8c4b0", "transmit": 0.3, "up_bias": 0.45, "shade": 0.55},
	"fir": {"bark_gain": 2.1, "card": "card_needles.png", "dark": "#08160f", "a": "#3a6a4e", "b": "#33604a", "c": "#3f6c4c", "bark": "wood_bark", "bark_tint": "#c8b4a0", "transmit": 0.3, "up_bias": 0.35, "shade": 0.65},
	"cypress": {"bark_gain": 2.1, "card": "card_needles.png", "dark": "#0a1810", "a": "#46683c", "b": "#3c6040", "c": "#4d6c3c", "bark": "wood_bark", "bark_tint": "#c8b4a0", "transmit": 0.3, "up_bias": 0.3, "shade": 0.6},
	"broadleaf": {"bark_gain": 2.1, "card": "card_leaf_broad.png", "dark": "#0e2209", "a": "#7aae34", "b": "#69a23a", "c": "#88b23c", "bark": "wood_bark", "bark_tint": "#e0cdb8", "transmit": 0.55, "up_bias": 0.2, "shade": 0.62},
	"maple": {"bark_gain": 2.1, "card": "card_leaf_maple.png", "dark": "#3a0c06", "a": "#e0361c", "b": "#f08020", "c": "#f2b834", "bark": "wood_bark", "bark_tint": "#e0cdb8", "transmit": 0.65, "up_bias": 0.2, "shade": 0.55},
	"willow": {"bark_gain": 2.1, "card": "card_willow.png", "dark": "#1c2c0a", "a": "#a2b844", "b": "#92ac3c", "c": "#aebc4c", "bark": "wood_bark", "bark_tint": "#c8b8a0", "transmit": 0.6, "up_bias": 0.15, "shade": 0.5},
	"bamboo": {"bark_gain": 1.0, "card": "card_bamboo.png", "dark": "#14280a", "a": "#8cbc3a", "b": "#98c444", "c": "#7eb03a", "bark": "bamboo", "bark_tint": "#9ab04a", "transmit": 0.6, "up_bias": 0.2, "shade": 0.55},
	"dead": {"bark_gain": 1.7, "card": "", "dark": "#000000", "a": "#000000", "b": "#000000", "c": "#000000", "bark": "wood_weathered", "bark_tint": "#a8a29a", "transmit": 0.0, "up_bias": 0.0, "shade": 0.0},
	"burnt": {"bark_gain": 1.0, "card": "", "dark": "#000000", "a": "#000000", "b": "#000000", "c": "#000000", "bark": "charred", "bark_tint": "#ffffff", "transmit": 0.0, "up_bias": 0.0, "shade": 0.0},
	"bush": {"bark_gain": 2.0, "card": "card_leaf_broad.png", "dark": "#0e2209", "a": "#6c9c30", "b": "#5c9034", "c": "#7aa636", "bark": "wood_bark", "bark_tint": "#e0cdb8", "transmit": 0.5, "up_bias": 0.25, "shade": 0.55},
}
## params.color "dry" turns broadleaf, bush and willow into a dry brown-olive crown.
const DRY := {"dark": "#2a2008", "a": "#9a8a3c", "b": "#8a7a34", "c": "#a89a48"}
## Maple crown colours that params.color can force.
const MAPLE_COLORS := {"red": "#e0361c", "orange": "#f08020", "gold": "#f2b834"}

## Rocks: [glb name, child mesh index (-1 = the only mesh), scale at kit scale 1, footprint radius at kit scale 1].
const ROCKS := [
	["namaqualand_boulder_02", -1, 1.0, 1.0],
	["namaqualand_boulder_05", -1, 1.4, 0.85],
	["rock_moss_set_01", 0, 0.55, 0.9],
	["rock_moss_set_01", 1, 0.55, 0.9],
	["rock_moss_set_01", 2, 0.55, 0.6],
	["rock_moss_set_01", 3, 0.55, 0.62],
	["rock_moss_set_01", 4, 0.55, 0.82],
	["rock_moss_set_01", 5, 0.55, 0.78],
]
const POOL_MIXED := [0, 1, 0, 1, 2, 3, 4, 5, 6, 7]
const POOL_PLAIN := [0, 1]
const POOL_MOSS := [2, 3, 4, 5, 6, 7]
const POOL_FAR := [0, 1, 0, 1, 2]
## Scenery rock spires use only these shapes: [variant, height].
const SPIRE_COMBOS := [[0, 10.0], [1, 10.0], [2, 10.0], [3, 10.0], [0, 15.0], [1, 15.0], [2, 15.0], [3, 15.0], [0, 21.0], [1, 21.0], [2, 21.0], [3, 21.0]]

## Level of detail of batches: number of meshes, switch distances to the nearest point of a cell, and the distance where the cell disappears.
const BATCH := {
	"tree": {"lods": 3, "edges": [50.0, 125.0], "far": 420.0},
	"boulder": {"lods": 2, "edges": [55.0], "far": 360.0},
	"rock_spire": {"lods": 2, "edges": [95.0], "far": 520.0},
	"bush": {"lods": 1, "edges": [], "far": 90.0},
	"reeds": {"lods": 2, "edges": [24.0], "far": 70.0},
}

static var _mats: Dictionary = {}
static var _gen_cache: Dictionary = {}
static var _mesh_cache: Dictionary = {}
static var _rock_cache: Dictionary = {}
static var _shader_cache: Dictionary = {}


# ======================================================================= small helpers

static func types() -> PackedStringArray:
	return PackedStringArray(TYPES)


static func has_batch(type: String) -> bool:
	return TREES.has(type) or type == "boulder" or type == "rock_spire" or type == "bush" or type == "reeds"


static func _v2(v: Variant) -> Vector2:
	if v is Vector2:
		return v
	if v is Array:
		var a: Array = v
		if a.size() >= 2:
			return Vector2(float(a[0]), float(a[1]))
	return Vector2.ZERO


static func _pos(p: Dictionary) -> Vector2:
	return _v2(p.get("pos", Vector2.ZERO))


static func _yaw(p: Dictionary) -> float:
	return float(p.get("yaw", 0.0))


static func _sc(p: Dictionary) -> float:
	return float(p.get("scale", 1.0))


static func _prm(p: Dictionary) -> Dictionary:
	var d: Dictionary = p.get("params", {})
	return d


## Seed of a placement: params.seed, then the entry seed, then a hash of the position (never 0).
static func _seed(p: Dictionary) -> int:
	var sd := int(_prm(p).get("seed", p.get("seed", 0)))
	if sd == 0:
		var pos := _pos(p)
		sd = int(absf(pos.x * 31.7 + pos.y * 17.3) * 100.0) + 1
	return sd


## Pseudo random number 0..1 from an integer seed and an index (pure, same in footprint and build).
static func _h(s: int, i: int) -> float:
	# every value stays non-negative: `>>` raises in debug builds for negative operands
	var x: int = ((absi(s) * 73856093) ^ (absi(i) * 19349663) ^ 0x5bd1e995) & 0x7FFFFFFF
	x = ((x ^ (x >> 13)) * 1274126177) & 0x7FFFFFFF
	x = x ^ (x >> 16)
	x = ((x * 2246822519) & 0x7FFFFFFF) ^ (x >> 11)
	return float(x & 0xFFFF) / 65535.0


static func _variant(p: Dictionary, count: int) -> int:
	var prm := _prm(p)
	if prm.has("variant"):
		return posmod(int(prm["variant"]), count)
	return int(_h(_seed(p), 1) * float(count)) % count


## Local point to world, rotated by yaw and scaled exactly as build() does.
static func _w(p: Dictionary, lx: float, lz: float) -> Vector2:
	var yaw := _yaw(p)
	var s := _sc(p)
	var c := cos(yaw)
	var sn := sin(yaw)
	return _pos(p) + Vector2((lx * c + lz * sn) * s, (-lx * sn + lz * c) * s)


static func _circ(p: Dictionary, lx: float, lz: float, r: float) -> Array:
	var w := _w(p, lx, lz)
	return [w.x, w.y, r * _sc(p)]


static func _hgt(ctx: WorldCtx, x: float, z: float) -> float:
	return ctx.height(x, z) if ctx != null else 0.0


static func _snow(ctx: WorldCtx) -> float:
	if ctx == null:
		return 0.0
	var mg: Dictionary = ctx.map.get("ground", {})
	if mg.has("snow"):
		return clampf(float(mg["snow"]), 0.0, 1.0)
	var tg: Dictionary = ctx.theme.get("ground", {})
	return clampf(float(tg.get("snow", 0.0)), 0.0, 1.0)


static func _half(ctx: WorldCtx) -> Vector2:
	return ctx.half if ctx != null else Vector2(100000.0, 100000.0)


static func _grass_cfg(ctx: WorldCtx) -> Dictionary:
	if ctx == null:
		return {}
	var g: Dictionary = ctx.theme.get("grass", {})
	return g


static func _col(hex: String) -> Color:
	return Color(hex)


static func _shader(path: String) -> Shader:
	if _shader_cache.has(path):
		return _shader_cache[path] as Shader
	var sh: Shader = null
	if ResourceLoader.exists(path):
		sh = load(path) as Shader
	_shader_cache[path] = sh
	return sh


static func _tex(path: String) -> Texture2D:
	if path != "" and ResourceLoader.exists(path):
		return load(path) as Texture2D
	return null


static func _new_out() -> Dictionary:
	return {"circles": [], "segments": [], "ways": [], "water": [], "gates": {}, "breaks": {}}


static func _add(out: Dictionary, key: String, item: Array) -> void:
	var a: Array = out[key]
	a.append(item)


# ======================================================================= rocks: layout and footprint

static func _rock_pool(style: String) -> Array:
	if style == "plain":
		return POOL_PLAIN
	if style == "moss":
		return POOL_MOSS
	if style == "far":
		return POOL_FAR
	return POOL_MIXED


static func _rock_index(style: String, u: float) -> int:
	var pool := _rock_pool(style)
	return int(pool[int(u * float(pool.size())) % pool.size()])


## Parts of a cluster: [[dx, dz, yaw, scale, rock index], ...] in local metres at kit scale 1. Pure.
static func _cluster(p: Dictionary) -> Array:
	var sd := _seed(p)
	var prm := _prm(p)
	var n := clampi(int(prm.get("count", 4)), 2, 8)
	var style := str(prm.get("style", "mixed"))
	var spread := float(prm.get("spread", 1.0))
	var out: Array = []
	for k in n:
		var a := _h(sd, 100 + k) * TAU
		var d := 0.0
		var s := 1.0
		if k > 0:
			d = (1.0 + 1.5 * _h(sd, 120 + k)) * spread
			s = 0.42 + 0.4 * _h(sd, 140 + k)
		out.append([cos(a) * d, sin(a) * d, _h(sd, 160 + k) * TAU, s, _rock_index(style, _h(sd, 180 + k))])
	return out


## Height of a spire: params.height (8..25) or one of four steps from the seed (so that a batch needs only a few meshes).
static func _spire_height(p: Dictionary) -> float:
	var steps := [9.0, 13.0, 17.0, 22.0]
	var dflt: float = steps[int(_h(_seed(p), 3) * 4.0) % 4]
	return clampf(float(_prm(p).get("height", dflt)), 8.0, 25.0)


static func footprint(type: String, p: Dictionary) -> Dictionary:
	var out := _new_out()
	var prm := _prm(p)
	if TREES.has(type):
		var r: float = TRUNK_R[type]
		if type == "bamboo":
			r = float(prm.get("radius", r))
		_add(out, "circles", _circ(p, 0.0, 0.0, r))
		return out
	match type:
		"boulder":
			var rock: Array = ROCKS[_rock_index(str(prm.get("style", "mixed")), _h(_seed(p), 2))]
			_add(out, "circles", _circ(p, 0.0, 0.0, float(rock[3])))
		"rock_cluster":
			for part in _cluster(p):
				var pa: Array = part
				var rock: Array = ROCKS[int(pa[4])]
				_add(out, "circles", _circ(p, float(pa[0]), float(pa[1]), float(rock[3]) * float(pa[3])))
		"rock_spire":
			var lay := WorldFloraGen.spire_layout(_variant(p, WorldFloraGen.VARIANTS), _spire_height(p))
			for col in lay:
				var ca: Array = col
				_add(out, "circles", _circ(p, float(ca[0]), float(ca[1]), float(ca[3]) * 0.85))
		_:
			pass
	return out


# ======================================================================= materials

static func _leaf_mat(type: String, color: String, snow: float) -> Material:
	var key := "L|%s|%s|%.2f" % [type, color, snow]
	if _mats.has(key):
		return _mats[key] as Material
	var st: Dictionary = STYLE.get(type, STYLE["broadleaf"])
	var m: Material = null
	var sh := _shader(SH_LEAF)
	var tex := _tex(TEX + str(st["card"]))
	if sh != null and tex != null:
		var sm := ShaderMaterial.new()
		sm.shader = sh
		sm.set_shader_parameter("card", tex)
		sm.set_shader_parameter("tint_dark", _col(str(st["dark"])))
		var la := _col(str(st["a"]))
		var lb := _col(str(st["b"]))
		var lc := _col(str(st["c"]))
		if type == "maple" and MAPLE_COLORS.has(color):
			la = _col(str(MAPLE_COLORS[color]))
			lb = la
			lc = la
		elif color == "dry":
			la = _col(str(DRY["a"]))
			lb = _col(str(DRY["b"]))
			lc = _col(str(DRY["c"]))
			sm.set_shader_parameter("tint_dark", _col(str(DRY["dark"])))
		sm.set_shader_parameter("light_a", la)
		sm.set_shader_parameter("light_b", lb)
		sm.set_shader_parameter("light_c", lc)
		sm.set_shader_parameter("transmit", float(st["transmit"]))
		sm.set_shader_parameter("up_bias", float(st["up_bias"]))
		sm.set_shader_parameter("shade_amount", float(st["shade"]))
		sm.set_shader_parameter("snow", 1.0 if type == "pine_snow" else snow)
		sm.set_shader_parameter("wind_amp", 1.6 if type == "bamboo" else 1.0)
		m = sm
	else:
		var fb := StandardMaterial3D.new()
		fb.albedo_color = _col(str(st["a"]))
		fb.cull_mode = BaseMaterial3D.CULL_DISABLED
		m = fb
	_mats[key] = m
	return m


static func _bark_mat(type: String, ember: float, snow: float) -> Material:
	var key := "B|%s|%.2f|%.2f" % [type, ember, snow]
	if _mats.has(key):
		return _mats[key] as Material
	var st: Dictionary = STYLE.get(type, STYLE["broadleaf"])
	var m: Material = null
	var sh := _shader(SH_BARK)
	if sh != null:
		var sm := ShaderMaterial.new()
		sm.shader = sh
		var tex := _tex(TRIM + str(st["bark"]) + "_d.jpg")
		if tex != null:
			sm.set_shader_parameter("bark", tex)
		else:
			sm.set_shader_parameter("tex_mix", 0.0)
		sm.set_shader_parameter("tint", _col(str(st["bark_tint"])))
		sm.set_shader_parameter("gain", float(st.get("bark_gain", 1.0)))
		sm.set_shader_parameter("ember", ember)
		sm.set_shader_parameter("snow", snow * 0.6)
		if type == "bamboo":
			sm.set_shader_parameter("stem_mode", 1.0)
			sm.set_shader_parameter("tex_mix", 0.0)
			sm.set_shader_parameter("wind_amp", 3.0)
		m = sm
	else:
		var fb := StandardMaterial3D.new()
		fb.albedo_color = _col(str(st["bark_tint"])) * 0.4
		m = fb
	_mats[key] = m
	return m


# ======================================================================= tree meshes

static func _gen(type: String, variant: int, lod: int) -> Dictionary:
	var kind := "pine" if type == "pine_snow" else type
	var key := "%s:%d:%d" % [kind, variant, lod]
	if not _gen_cache.has(key):
		_gen_cache[key] = WorldFloraGen.tree(kind, variant, lod)
	var d: Dictionary = _gen_cache[key]
	return d


static func _has_arrays(arr: Array) -> bool:
	return arr.size() > Mesh.ARRAY_VERTEX and arr[Mesh.ARRAY_VERTEX] != null


## Mesh of one tree shape with materials on its surfaces (bark first, leaves second). Cached by type, variant, level of detail and style.
static func tree_mesh(type: String, variant: int, lod: int, color: String, snow: float, ember: float) -> ArrayMesh:
	var key := "%s|%d|%d|%s|%.2f|%.2f" % [type, variant, lod, color, snow, ember]
	if _mesh_cache.has(key):
		return _mesh_cache[key] as ArrayMesh
	var g := _gen(type, variant, lod)
	var mesh := ArrayMesh.new()
	if g.is_empty():
		_mesh_cache[key] = mesh
		return mesh
	var bark: Array = g.get("bark", [])
	if _has_arrays(bark):
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, bark)
		mesh.surface_set_material(mesh.get_surface_count() - 1, _bark_mat(type, ember, snow))
	var leaf: Array = g.get("leaf", [])
	if _has_arrays(leaf):
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, leaf)
		mesh.surface_set_material(mesh.get_surface_count() - 1, _leaf_mat(type, color, snow))
	_mesh_cache[key] = mesh
	return mesh


static func _ember_of(type: String, prm: Dictionary) -> float:
	if type != "burnt":
		return 0.0
	return 1.0 if bool(prm.get("burning", false)) else 0.55


static func _tree_style(type: String, prm: Dictionary, ctx: WorldCtx) -> Dictionary:
	var snow := float(prm.get("snow", _snow(ctx)))
	if type == "dead" or type == "burnt":
		snow = 0.0
	return {"color": str(prm.get("color", "")), "snow": snow, "ember": _ember_of(type, prm)}


# ======================================================================= rocks: meshes

## GLB meshes of a rock model: Array of {"mesh": Mesh, "mat": Material}. Cached; scenes are instanced once and freed.
static func _glb_meshes(model: String) -> Array:
	if _rock_cache.has(model):
		var c: Array = _rock_cache[model]
		return c
	var list: Array = []
	var path := MODELS + model + ".glb"
	if ResourceLoader.exists(path):
		var scene := load(path) as PackedScene
		if scene != null:
			var root := scene.instantiate()
			_collect_meshes(root, list, 0)
			root.free()
	_rock_cache[model] = list
	return list


static func _collect_meshes(n: Node, list: Array, depth: int) -> void:
	if n is MeshInstance3D:
		var mi := n as MeshInstance3D
		if mi.mesh != null:
			var mat: Material = mi.mesh.surface_get_material(0) if mi.mesh.get_surface_count() > 0 else null
			list.append({"mesh": mi.mesh, "mat": mat})
	if depth > 4:
		return
	for ch in n.get_children():
		_collect_meshes(ch, list, depth + 1)


static func _rock_src(rock_i: int) -> Dictionary:
	var r: Array = ROCKS[clampi(rock_i, 0, ROCKS.size() - 1)]
	var list := _glb_meshes(str(r[0]))
	if list.is_empty():
		return {}
	var idx := clampi(int(r[1]), 0, list.size() - 1) if int(r[1]) >= 0 else 0
	var d: Dictionary = list[idx]
	return d


## Material of a rock with a theme tint and snow dusting (ShaderMaterial when snow > 0, else a tinted copy of the GLB material).
static func _rock_mat(rock_i: int, tint: Color, snow: float) -> Material:
	var key := "R|%d|%s|%.2f" % [rock_i, tint.to_html(false), snow]
	if _mats.has(key):
		return _mats[key] as Material
	var src := _rock_src(rock_i)
	var base: Material = src.get("mat", null)
	var m: Material = null
	if base is BaseMaterial3D:
		var bm := base as BaseMaterial3D
		var sh := _shader(SH_ROCK)
		if snow > 0.02 and sh != null and bm.albedo_texture != null:
			var sm := ShaderMaterial.new()
			sm.shader = sh
			sm.set_shader_parameter("albedo_tex", bm.albedo_texture)
			if bm.normal_texture != null:
				sm.set_shader_parameter("normal_tex", bm.normal_texture)
				sm.set_shader_parameter("use_normal", 1.0)
			else:
				sm.set_shader_parameter("use_normal", 0.0)
			sm.set_shader_parameter("tint", tint)
			sm.set_shader_parameter("snow", snow)
			m = sm
		else:
			var dup := bm.duplicate() as BaseMaterial3D
			dup.albedo_color = Color(bm.albedo_color.r * tint.r, bm.albedo_color.g * tint.g, bm.albedo_color.b * tint.b, 1.0)
			m = dup
	elif base != null:
		m = base
	else:
		var fb := StandardMaterial3D.new()
		fb.albedo_color = Color(0.45, 0.43, 0.4) * tint
		fb.roughness = 0.9
		m = fb
	_mats[key] = m
	return m


static func _rock_tint(prm: Dictionary, ctx: WorldCtx) -> Color:
	if prm.has("tint"):
		return Color(str(prm["tint"]))
	var t := Color(0.82, 0.8, 0.78)
	if ctx != null:
		var g: Dictionary = ctx.theme.get("ground", {})
		if g.has("far_rock"):
			var fr := Color(str(g["far_rock"]))
			var l := maxf(fr.r * 0.3 + fr.g * 0.59 + fr.b * 0.11, 0.05)
			var n := Color(fr.r / l, fr.g / l, fr.b / l)
			t = Color(lerpf(1.0, n.r, 0.45) * 0.85, lerpf(1.0, n.g, 0.45) * 0.85, lerpf(1.0, n.b, 0.45) * 0.85)
	return t


## Near mesh (GLB) of rock number rock_i with its material on surface 0, scaled to kit scale 1.
static func _rock_mesh(rock_i: int) -> Mesh:
	var src := _rock_src(rock_i)
	if src.is_empty():
		return null
	var m: Mesh = src["mesh"]
	return m


static func _blob_mesh(rock_i: int, tint: Color, snow: float) -> ArrayMesh:
	var key := "blob|%d|%s|%.2f" % [rock_i, tint.to_html(false), snow]
	if _mesh_cache.has(key):
		return _mesh_cache[key] as ArrayMesh
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, WorldFloraGen.rock_blob(rock_i, 5, 8))
	mesh.surface_set_material(0, _rock_mat(rock_i, tint, snow))
	_mesh_cache[key] = mesh
	return mesh


static func _spire_mesh(variant: int, lod: int, height: float, tint: Color) -> ArrayMesh:
	var key := "spire|%d|%d|%.1f|%s" % [variant, lod, height, tint.to_html(false)]
	if _mesh_cache.has(key):
		return _mesh_cache[key] as ArrayMesh
	var g := WorldFloraGen.spire(variant, lod, height, tint)
	var mesh := ArrayMesh.new()
	var arr: Array = g["stone"]
	if _has_arrays(arr):
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
		mesh.surface_set_material(0, WorldTrims.material("stone"))
	_mesh_cache[key] = mesh
	return mesh


# ======================================================================= build (one piece)

static func build(type: String, p: Dictionary, ctx: WorldCtx) -> WorldPiece:
	var piece := WorldPiece.new()
	piece.piece_id = str(p.get("id", ""))
	piece.piece_type = type
	piece.team = int(p.get("team", -1))
	piece.name = type if piece.piece_id == "" else piece.piece_id
	if TREES.has(type) or type == "bush":
		_tree(piece, type, p, ctx)
	else:
		match type:
			"boulder":
				_boulder(piece, p, ctx)
			"rock_cluster":
				_rock_cluster(piece, p, ctx)
			"rock_spire":
				_spire(piece, p, ctx)
			"crops":
				_crops(piece, p, ctx)
			"reeds":
				_reeds(piece, p, ctx)
	var pos := _pos(p)
	piece.position = Vector3(pos.x, _hgt(ctx, pos.x, pos.y), pos.y)
	piece.rotation.y = _yaw(p)
	piece.scale = Vector3.ONE * _sc(p)
	return piece


static func _mesh_node(mesh: Mesh, shadows: bool) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	if not shadows:
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return mi


static func _tree(piece: WorldPiece, type: String, p: Dictionary, ctx: WorldCtx) -> void:
	var prm := _prm(p)
	var variant := _variant(p, WorldFloraGen.VARIANTS)
	var stl := _tree_style(type, prm, ctx)
	var mesh := tree_mesh(type, variant, 0, str(stl["color"]), float(stl["snow"]), float(stl["ember"]))
	var mi := _mesh_node(mesh, type != "bush")
	mi.name = "mesh"
	piece.add_child(mi)
	var g := _gen(type, variant, 0)
	var h := float(g.get("height", 6.0)) if not g.is_empty() else 6.0
	if type == "burnt" and bool(prm.get("burning", false)):
		_light_fires(piece, ctx, h, 0.9)
	piece.on_ignite = _ignite.bind(piece, ctx, h)
	piece.on_extinguish = _extinguish.bind(piece)


static func _light_fires(piece: WorldPiece, ctx: WorldCtx, h: float, size: float) -> void:
	if ctx == null or ctx.fx == null or not ctx.fx.has_method("fire_at"):
		return
	var handles: Array = []
	for k in 2:
		var f: Variant = ctx.fx.call("fire_at", piece, Vector3(0.0, h * (0.25 + 0.3 * float(k)), 0.0), size * (1.0 - 0.3 * float(k)))
		if f != null:
			handles.append(f)
	piece.set_meta("fires", handles)


static func _ignite(piece: WorldPiece, ctx: WorldCtx, h: float) -> void:
	_light_fires(piece, ctx, h, 1.6)


static func _extinguish(piece: WorldPiece) -> void:
	var handles: Array = piece.get_meta("fires", [])
	for f in handles:
		if is_instance_valid(f):
			(f as Node).queue_free()
	piece.set_meta("fires", [])


static func _boulder(piece: WorldPiece, p: Dictionary, ctx: WorldCtx) -> void:
	var prm := _prm(p)
	var ri := _rock_index(str(prm.get("style", "mixed")), _h(_seed(p), 2))
	var r: Array = ROCKS[ri]
	var tint := _rock_tint(prm, ctx)
	var snow := float(prm.get("snow", _snow(ctx)))
	var mesh := _rock_mesh(ri)
	if mesh == null:
		return
	var mi := _mesh_node(mesh, true)
	mi.material_override = _rock_mat(ri, tint, snow)
	var k := float(r[2])
	var sd := _seed(p)
	mi.scale = Vector3(k, k * (0.85 + 0.3 * _h(sd, 5)), k)
	mi.rotation = Vector3((_h(sd, 6) - 0.5) * 0.2, _h(sd, 7) * TAU, (_h(sd, 8) - 0.5) * 0.2)
	mi.position = Vector3(0.0, -0.1 * k, 0.0)
	piece.add_child(mi)


static func _rock_cluster(piece: WorldPiece, p: Dictionary, ctx: WorldCtx) -> void:
	var prm := _prm(p)
	var tint := _rock_tint(prm, ctx)
	var snow := float(prm.get("snow", _snow(ctx)))
	var parts := _cluster(p)
	# one surface per source model, so that a cluster can mix boulders and moss rocks
	var sts: Dictionary = {}
	var mats: Dictionary = {}
	for part in parts:
		var pa: Array = part
		var ri := int(pa[4])
		var src := _rock_src(ri)
		if src.is_empty():
			continue
		var mesh: Mesh = src["mesh"]
		var key := str((ROCKS[ri] as Array)[0])
		if not sts.has(key):
			sts[key] = SurfaceTool.new()
			mats[key] = _rock_mat(ri, tint, snow)
		var st: SurfaceTool = sts[key]
		var k := float((ROCKS[ri] as Array)[2]) * float(pa[3])
		var b := Basis(Vector3.UP, float(pa[2])) * Basis.from_scale(Vector3(k, k, k))
		var gy := 0.0
		if ctx != null:
			var wp := _w(p, float(pa[0]), float(pa[1]))
			var o := _pos(p)
			gy = ctx.height(wp.x, wp.y) - ctx.height(o.x, o.y)
		st.append_from(mesh, 0, Transform3D(b, Vector3(float(pa[0]), gy - 0.1 * k, float(pa[1]))))
	var out := ArrayMesh.new()
	for key in sts:
		var st2: SurfaceTool = sts[key]
		st2.commit(out)
		out.surface_set_material(out.get_surface_count() - 1, mats[key] as Material)
	if out.get_surface_count() == 0:
		return
	piece.add_child(_mesh_node(out, true))


static func _spire(piece: WorldPiece, p: Dictionary, ctx: WorldCtx) -> void:
	var prm := _prm(p)
	var tint := _rock_tint(prm, ctx)
	tint = Color(minf(tint.r * 1.25, 1.2), minf(tint.g * 1.25, 1.2), minf(tint.b * 1.25, 1.2), 1.0)
	var mesh := _spire_mesh(_variant(p, WorldFloraGen.VARIANTS), 0, _spire_height(p), tint)
	if mesh.get_surface_count() == 0:
		return
	piece.add_child(_mesh_node(mesh, true))


# ----------------------------------------------------------------------- crops and reeds

static func _crops(piece: WorldPiece, p: Dictionary, ctx: WorldCtx) -> void:
	var prm := _prm(p)
	var sz := _v2(prm.get("size", [20.0, 16.0]))
	sz = Vector2(clampf(sz.x, 3.0, 80.0), clampf(sz.y, 3.0, 80.0))
	var kind := str(prm.get("kind", "wheat"))
	var ki := 0
	var hgt := 0.85
	if kind == "rice":
		ki = 1
		hgt = 0.7
	elif kind == "millet":
		ki = 2
		hgt = 1.2
	var sd := _seed(p)
	var rng := RandomNumberGenerator.new()
	rng.seed = sd
	var row_gap := 0.6
	var in_gap := 0.85
	var xf: Array = []
	var nrow := int(sz.y / row_gap)
	var ncol := int(sz.x / in_gap)
	for r in nrow:
		var lz := -sz.y * 0.5 + (float(r) + 0.5) * row_gap
		for c in ncol:
			var lx := -sz.x * 0.5 + (float(c) + 0.5) * in_gap + rng.randf_range(-0.12, 0.12)
			var lzz := lz + rng.randf_range(-0.1, 0.1)
			var gy := 0.0
			if ctx != null:
				var wp := _w(p, lx, lzz)
				var o := _pos(p)
				gy = ctx.height(wp.x, wp.y) - ctx.height(o.x, o.y)
			var s := rng.randf_range(0.85, 1.2)
			var b := Basis(Vector3.UP, rng.randf_range(-0.12, 0.12)) * Basis.from_scale(Vector3(s, s * rng.randf_range(0.9, 1.1), s))
			xf.append(Transform3D(b, Vector3(lx, gy, lzz)))
	if xf.is_empty():
		return
	var mesh := WorldFlora.card_mesh(1.0, hgt, 2)
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = mesh
	mm.instance_count = xf.size()
	for i in xf.size():
		mm.set_instance_transform(i, xf[i] as Transform3D)
	var mmi := MultiMeshInstance3D.new()
	mmi.multimesh = mm
	mmi.material_override = WorldFlora.crop_material(ki, _grass_cfg(ctx))
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mmi.name = "crops"
	piece.add_child(mmi)


## Reed clumps of one bed, local to the bed centre: Array of Transform3D (x, z around the origin, y = ground relative to the bed).
static func _reed_xforms(p: Dictionary, ctx: WorldCtx, batch := false) -> Array:
	var prm := _prm(p)
	var rad := clampf(float(prm.get("radius", 4.0)), 0.8, 20.0)
	var dens := clampf(float(prm.get("density", 1.1)), 0.1, 4.0)
	var hs := clampf(float(prm.get("hscale", 1.0)), 0.2, 1.5)   # the world sets 0.55 on beds inside the walkable rectangle
	if batch:
		dens *= 0.8
	var n := mini(int(PI * rad * rad * dens), 140 if batch else 320)
	var rng := RandomNumberGenerator.new()
	rng.seed = _seed(p)
	var out: Array = []
	var o := _pos(p)
	var base_y := _hgt(ctx, o.x, o.y)
	for k in n:
		var a := rng.randf() * TAU
		var rr := sqrt(rng.randf()) * rad
		if rng.randf() > lerpf(1.0, 0.3, smoothstep(0.6, 1.0, rr / rad)):
			continue
		var lx := cos(a) * rr
		var lz := sin(a) * rr
		var s := rng.randf_range(0.8, 1.3)
		var b := Basis(Vector3.UP, rng.randf() * TAU) * Basis.from_scale(Vector3(s, s * rng.randf_range(0.85, 1.15) * hs, s))
		var gy := 0.0
		if ctx != null:
			gy = ctx.height(o.x + lx * _sc(p), o.y + lz * _sc(p)) - base_y
		out.append(Transform3D(b, Vector3(lx, gy - 0.02, lz)))
	return out


static func _reeds(piece: WorldPiece, p: Dictionary, ctx: WorldCtx) -> void:
	var xf := _reed_xforms(p, ctx)
	if xf.is_empty():
		return
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = WorldFlora.reed_variant(0)
	mm.instance_count = xf.size()
	for i in xf.size():
		mm.set_instance_transform(i, xf[i] as Transform3D)
	var mmi := MultiMeshInstance3D.new()
	mmi.multimesh = mm
	mmi.material_override = WorldFlora.reed_material(_grass_cfg(ctx), _half(ctx))
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mmi.name = "reeds"
	piece.add_child(mmi)


# ======================================================================= batch (all placements of one type)

## Number of warm-up steps of a type for scenery loading (see warm).
static func warm_count(type: String) -> int:
	if TREES.has(type) or type == "bush":
		return WorldFloraGen.VARIANTS
	if type == "boulder":
		return 3
	if type == "rock_spire":
		return SPIRE_COMBOS.size()
	return 0


## Builds the meshes of one shape ahead of time (all levels of detail), so that a loading step pays for it and not the first frame.
## Trees: shape number v (0..7). Boulder: v = 0..2 loads one GLB. Rock spire: v = index in SPIRE_COMBOS.
static func warm(type: String, v: int, ctx: WorldCtx) -> void:
	if TREES.has(type) or type == "bush":
		var stl := _tree_style(type, {}, ctx)
		for lod in 3:
			tree_mesh(type, v, lod, str(stl["color"]), float(stl["snow"]), float(stl["ember"]))
	elif type == "boulder":
		var tint := _rock_tint({}, ctx)
		var ri := clampi(v, 0, 2)
		_rock_mesh(ri)
		_rock_mat(ri, tint, _snow(ctx))
		_blob_mesh(ri, tint, _snow(ctx))
	elif type == "rock_spire":
		var combo: Array = SPIRE_COMBOS[clampi(v, 0, SPIRE_COMBOS.size() - 1)]
		var t2 := _rock_tint({}, ctx)
		t2 = Color(minf(t2.r * 1.25, 1.2), minf(t2.g * 1.25, 1.2), minf(t2.b * 1.25, 1.2), 1.0)
		_spire_mesh(int(combo[0]), 0, float(combo[1]), t2)
		_spire_mesh(int(combo[0]), 1, float(combo[1]), t2)


## Switches the level of detail of every cell of a batch by the distance of the camera (every 0.2 s, with hysteresis), no engine side ranges.
class FloraBatch extends Node3D:
	var cells: Array = []        ## [{"c": Vector3, "h": float, "nodes": Array of MultiMeshInstance3D or null per lod, "lod": int}]
	var edges := PackedFloat32Array()
	var far := 420.0
	var hysteresis := 5.0
	var _acc := 1.0

	func _ready() -> void:
		refresh()

	func _process(dt: float) -> void:
		_acc += dt
		if _acc < 0.2:
			return
		_acc = 0.0
		refresh()

	func refresh() -> void:
		if not is_inside_tree():
			return
		var cam := get_viewport().get_camera_3d()
		if cam == null:
			return
		var cp := cam.global_position
		for cell in cells:
			var cd: Dictionary = cell
			var c: Vector3 = cd["c"]
			var h: float = cd["h"]
			var dx := maxf(absf(cp.x - c.x) - h, 0.0)
			var dz := maxf(absf(cp.z - c.z) - h, 0.0)
			var d := sqrt(dx * dx + dz * dz)
			var cur: int = cd["lod"]
			var lod := 0
			if d > far:
				lod = -1
			else:
				for k in edges.size():
					var th := edges[k] - hysteresis if cur > k else edges[k] + hysteresis
					if d > th:
						lod += 1
			if lod == cur:
				continue
			cd["lod"] = lod
			var nodes: Array = cd["nodes"]
			for j in nodes.size():
				var nd: Variant = nodes[j]
				if nd != null:
					(nd as Node3D).visible = (j == lod)


## Rotation, lean, scale and position of one instance (world transform). Pure given the placement.
static func _inst_xf(p: Dictionary, ctx: WorldCtx, lean_max: float, sink: float) -> Transform3D:
	var pos := _pos(p)
	var sd := _seed(p)
	var s := _sc(p)
	var b := Basis(Vector3.UP, _yaw(p) + _h(sd, 21) * 0.0)
	if lean_max > 0.0:
		b = b * Basis(Vector3(1.0, 0.0, 0.0), (_h(sd, 22) - 0.5) * 2.0 * lean_max) * Basis(Vector3(0.0, 0.0, 1.0), (_h(sd, 23) - 0.5) * 2.0 * lean_max)
	var sx := s * (1.0 + (_h(sd, 24) - 0.5) * 0.12)
	var sy := s * (1.0 + (_h(sd, 25) - 0.5) * 0.18)
	b = b * Basis.from_scale(Vector3(sx, sy, sx))
	return Transform3D(b, Vector3(pos.x, _hgt(ctx, pos.x, pos.y) - sink * s, pos.y))


static func _multimesh(mesh: Mesh, xforms: Array) -> MultiMesh:
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = mesh
	mm.instance_count = xforms.size()
	for i in xforms.size():
		mm.set_instance_transform(i, xforms[i] as Transform3D)
	return mm


static func _batch_cfg(type: String) -> Dictionary:
	if TREES.has(type):
		var t: Dictionary = BATCH["tree"]
		return t
	var c: Dictionary = BATCH.get(type, BATCH["bush"])
	return c


## One node for ALL placements of one type: MultiMeshes per cell (32 m, or opts.cell) and level of detail, switched by FloraBatch.
## opts: cell (m), far_scale (multiplies the switch and cull distances; scenery uses 1.6), lod_edges (override).
static func build_batch(type: String, placements: Array, ctx: WorldCtx, opts := {}) -> Node3D:
	var root := FloraBatch.new()
	root.name = "flora_" + type
	if placements.is_empty():
		return root
	var cfg := _batch_cfg(type)
	var fs := float(opts.get("far_scale", 1.0))
	var cell := float(opts.get("cell", 32.0))
	var nl := int(cfg["lods"])
	var edges := PackedFloat32Array()
	for e in cfg["edges"]:
		edges.append(float(e) * fs)
	root.edges = edges
	root.far = float(cfg["far"]) * fs
	# group by cell
	var groups: Dictionary = {}
	for pl in placements:
		var p: Dictionary = pl
		var pos := _pos(p)
		var key := Vector2i(int(floor(pos.x / cell)), int(floor(pos.y / cell)))
		if not groups.has(key):
			groups[key] = []
		var lst: Array = groups[key]
		lst.append(p)
	var snow := _snow(ctx)
	for key in groups:
		var k2: Vector2i = key
		var lst: Array = groups[key]
		var cd := {"c": Vector3((float(k2.x) + 0.5) * cell, 0.0, (float(k2.y) + 0.5) * cell), "h": cell * 0.5, "nodes": [], "lod": -2}
		var nodes: Array = cd["nodes"]
		for j in nl:
			nodes.append(null)
		_fill_cell(root, cd, type, lst, ctx, nl, snow, k2)
		root.cells.append(cd)
	return root


static func _group_key(type: String, p: Dictionary, va: int, vb: int) -> String:
	if TREES.has(type) or type == "bush":
		return "v%d" % (va if int(_h(_seed(p), 31) * 2.0) % 2 == 0 else vb)
	if type == "boulder":
		return "r%d" % _rock_index(str(_prm(p).get("style", "mixed")), _h(_seed(p), 2))
	if type == "rock_spire":
		return "s%d_%.1f" % [_variant(p, WorldFloraGen.VARIANTS), _spire_height(p)]
	return "x"


static func _holder(root: Node3D, nodes: Array, lod: int) -> Node3D:
	if nodes[lod] == null:
		var h := Node3D.new()
		h.visible = false
		root.add_child(h)
		nodes[lod] = h
	return nodes[lod] as Node3D


static func _fill_cell(root: Node3D, cd: Dictionary, type: String, lst: Array, ctx: WorldCtx, nl: int, snow: float, k2: Vector2i) -> void:
	var nodes: Array = cd["nodes"]
	if type == "reeds":
		var xf: Array = []
		for pl in lst:
			var p: Dictionary = pl
			var o := _pos(p)
			var y0 := _hgt(ctx, o.x, o.y)
			for t in _reed_xforms(p, ctx, true):
				var tt: Transform3D = t
				xf.append(Transform3D(tt.basis, Vector3(o.x + tt.origin.x * _sc(p), y0 + tt.origin.y, o.y + tt.origin.z * _sc(p))))
		if not xf.is_empty():
			var rmat := WorldFlora.reed_material(_grass_cfg(ctx), _half(ctx))
			for lod in nl:
				var mmi := MultiMeshInstance3D.new()
				mmi.multimesh = _multimesh(WorldFlora.reed_lod(lod), xf)
				mmi.material_override = rmat
				mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
				_holder(root, nodes, lod).add_child(mmi)
		return
	# two tree shapes per cell, picked from the cell hash; rocks group by model, spires by shape and height
	var va := int(_h(k2.x * 7919 + 13, k2.y * 104729 + 7) * float(WorldFloraGen.VARIANTS)) % WorldFloraGen.VARIANTS
	var vb := (va + 3) % WorldFloraGen.VARIANTS
	var groups: Dictionary = {}
	for pl in lst:
		var p: Dictionary = pl
		var gk := _group_key(type, p, va, vb)
		if not groups.has(gk):
			groups[gk] = []
		var ga: Array = groups[gk]
		ga.append(p)
	for gk in groups:
		var group: Array = groups[gk]
		var first: Dictionary = group[0]
		var prm := _prm(first)
		var gks := str(gk)
		var snw := float(prm.get("snow", snow))
		var xforms: Array = []
		for pl in group:
			var p: Dictionary = pl
			if type == "boulder":
				xforms.append(_inst_xf(p, ctx, 0.12, 0.1))
			elif type == "rock_spire":
				xforms.append(_inst_xf(p, ctx, 0.0, 0.4))
			else:
				xforms.append(_inst_xf(p, ctx, 0.035, 0.05))
		for lod in nl:
			var mesh: Mesh = null
			var xf2: Array = xforms
			var mat: Material = null
			if type == "boulder":
				var ri := int(gks.substr(1))
				var tint := _rock_tint(prm, ctx)
				var rk := float((ROCKS[ri] as Array)[2])
				if lod == 0:
					mesh = _rock_mesh(ri)
					mat = _rock_mat(ri, tint, snw)
				else:
					mesh = _blob_mesh(ri, tint, snw)
				xf2 = []
				for x in xforms:
					var xt: Transform3D = x
					xf2.append(Transform3D(xt.basis * Basis.from_scale(Vector3(rk, rk, rk)), xt.origin))
			elif type == "rock_spire":
				var tint2 := _rock_tint(prm, ctx)
				tint2 = Color(minf(tint2.r * 1.25, 1.2), minf(tint2.g * 1.25, 1.2), minf(tint2.b * 1.25, 1.2), 1.0)
				mesh = _spire_mesh(_variant(first, WorldFloraGen.VARIANTS), 0 if lod == 0 else 1, _spire_height(first), tint2)
			else:
				var stl := _tree_style(type, prm, ctx)
				mesh = tree_mesh(type, int(gks.substr(1)), mini(lod, 2), str(stl["color"]), float(stl["snow"]), float(stl["ember"]))
			if mesh == null or (mesh is ArrayMesh and (mesh as ArrayMesh).get_surface_count() == 0):
				continue
			var node := MultiMeshInstance3D.new()
			node.multimesh = _multimesh(mesh, xf2)
			if mat != null:
				node.material_override = mat
			if lod == 0 and type != "bush":
				node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
			else:
				node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			_holder(root, nodes, lod).add_child(node)

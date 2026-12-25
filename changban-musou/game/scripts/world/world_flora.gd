class_name WorldFlora
extends Node3D
## Ground cover and scenery of a map.
##  - Grass cards, tall grass, real-blade clumps and cattail reeds as 16 m MultiMesh chunks. Density comes from the baked map ctx.cpu_map
##    (R grass, G reed band, B road/trample, A puddle), the look from ctx.theme.grass {card, density, tall, reeds, tint}. The plains theme
##    gives exactly the approved Changban look (same meshes, densities, fade distances, wind and hero push).
##  - Scenery: trees and rocks outside the walkable rectangle (theme.scenery), built by KitFlora as batches of MultiMeshes.
## The world calls build_steps(ctx) and build_scenery(ctx), then awaits one frame between the small Callables they return.

const CHUNK := 16.0
const MARGIN := 12.0
const ASSET := "res://assets/world/tex/"
const SH_BLADE := "res://shaders/world_grass.gdshader"
const SH_CARD := "res://shaders/world_grass_card.gdshader"
## Work of one step in candidate points (about 2400 candidates take 8 to 12 ms in GDScript), so the number of steps does not depend on the machine.
## STEP_MAX_USEC is only a safety stop for a slow machine; the last step always finishes what is left.
const STEP_CAND := 2400
const STEP_MAX_USEC := 20000
## Candidates per chunk before the density map thins them: short card, tall card, short blades, tall blades, reeds.
const CAND := {3: 1400, 4: 520, 0: 500, 1: 420, 2: 160}
const VIS_END := {3: 42.0, 4: 54.0, 0: 46.0, 1: 64.0, 2: 66.0}
const KINDS := [3, 4, 0, 1, 2]
## Short grass never drops below this density except in puddles and on paved ground, so trampled mud is not bare.
const GRASS_FLOOR := 0.25
## Density maps coarser than this (m per pixel) are smoothed up to it when loaded, so the 1 m squares of a 256 px map do not show as a pattern.
const MAP_PIXEL := 0.375
## Height caps (m) for the plants of a fight: reeds and tall grass blades 1.2 m, tall grass cards 0.9 m inside the walkable rectangle and 6 m beyond it;
## further out they may grow up to CAP_OUT. The shaders compress heights softly, so nothing passes the cap.
const CAP_IN := 1.2
const CAP_TALL_CARD := 0.9
const CAP_OUT := 2.0
## Theme tints are warmed a little for these cards (the theme colour stays the base): card -> [warm colour, share].
const WARM := {"dry_gold": ["#e0c890", 0.65], "snow_dead": ["#f0e4cc", 0.5]}

## Colours of the real blades per grass card (the plains values are the old shader defaults).
const PALETTE := {
	"straw": {"root": "#120f08", "mid": "#4d4219", "tip": "#9e7f3d", "tall_tip": "#a88a47", "green": "#293812", "green_amount": 0.35, "card_green": 0.4, "short": "card_grass.png", "tall": "card_tall.png"},
	"green": {"root": "#0a1205", "mid": "#1f3a0f", "tip": "#58750b", "tall_tip": "#617f24", "green": "#24480d", "green_amount": 0.15, "card_green": 0.25, "short": "card_grass_green.png", "tall": "card_tall_green.png"},
	"dry_gold": {"root": "#150f07", "mid": "#614a17", "tip": "#cfa244", "tall_tip": "#deb04c", "green": "#33380f", "green_amount": 0.06, "card_green": 0.1, "short": "card_grass_gold.png", "tall": "card_tall_gold.png"},
	"snow_dead": {"root": "#150f09", "mid": "#4d402a", "tip": "#92815a", "tall_tip": "#9e8c62", "green": "#33331f", "green_amount": 0.0, "card_green": 0.0, "short": "card_grass_snow.png", "tall": "card_tall_snow.png"},
}

var hero: Node3D
## 0..1: whitens the tips of grass blades and cards (snow themes). Setting it updates every grass material at once.
var snow := 0.0:
	set = set_snow

var _mats: Array[ShaderMaterial] = []
var _chunks: Array = []          ## [{"mm": MultiMesh, "n": int}] for set_density_scale
var _dscale := 1.0
var _ctx: WorldCtx
var _grass: Dictionary = {}
var _pal: Dictionary = {}
var _data := PackedByteArray()
var _mw := 1
var _mh := 1
var _rect := Rect2(-96.0, -96.0, 192.0, 192.0)
var _ox := 0.0
var _oz := 0.0
var _nx := 1
var _nz := 1
var _cursor := 0
var _total := 0
var _mult := {}
var _meshes := {}
var _material_of := {}
var _scenery_nodes: Array = []

static var _shared: Array[ShaderMaterial] = []
static var _shared_cache: Dictionary = {}
static var _reeds: Array[ArrayMesh] = []
static var _reed_lods: Dictionary = {}


# ======================================================================= meshes (the approved look)

class Blades:
	var v := PackedVector3Array()
	var n := PackedVector3Array()
	var c := PackedColorArray()
	var uv := PackedVector2Array()
	var i := PackedInt32Array()

	func blade(base: Vector3, yaw: float, lean: float, h: float, w: float, rows: int, rnd: float, curl: float) -> void:
		var dir := Vector3(sin(yaw), 0, cos(yaw))
		var side := Vector3(dir.z, 0, -dir.x)
		var k := v.size()
		for r in rows + 1:
			var t := float(r) / rows
			var off := dir * (h * lean * t * t)
			off += side * (curl * t * t * h)
			var p := base + off + Vector3(0, h * t * (1.0 - 0.25 * lean * t), 0)
			var half := w * (1.0 - pow(t, 1.6)) * 0.5
			var tg := (Vector3(dir.x * lean * 2.0 * t, 1.0, dir.z * lean * 2.0 * t)).normalized()
			var nrm := side.cross(tg).normalized()
			for s in 2:
				var sg := -1.0 if s == 0 else 1.0
				v.append(p + side * half * sg)
				n.append(nrm)
				c.append(Color(t, rnd, 0.0, 1.0))
				uv.append(Vector2(0.5 + 0.5 * sg * (1.0 - t), t))
		for r in rows:
			var a := k + r * 2
			i.append_array([a, a + 1, a + 2, a + 1, a + 3, a + 2])

	func build() -> ArrayMesh:
		var arr := []
		arr.resize(Mesh.ARRAY_MAX)
		arr[Mesh.ARRAY_VERTEX] = v
		arr[Mesh.ARRAY_NORMAL] = n
		arr[Mesh.ARRAY_COLOR] = c
		arr[Mesh.ARRAY_TEX_UV] = uv
		arr[Mesh.ARRAY_INDEX] = i
		var m := ArrayMesh.new()
		m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
		return m


static func clump(rng: RandomNumberGenerator, count: int, hmin: float, hmax: float, radius: float, width: float, rows: int, lean_max: float) -> ArrayMesh:
	var b := Blades.new()
	for k in count:
		var a := rng.randf() * TAU
		var rr := sqrt(rng.randf()) * radius
		var base := Vector3(cos(a) * rr, 0, sin(a) * rr)
		# blades lean outward from the clump centre, with some noise
		var yaw := atan2(base.x, base.z) + rng.randf_range(-0.9, 0.9) if rr > 0.02 else rng.randf() * TAU
		var h := rng.randf_range(hmin, hmax)
		b.blade(base, yaw, rng.randf_range(0.1, lean_max) * (0.4 + rr / maxf(radius, 0.01)), h, width * rng.randf_range(0.8, 1.3), rows, rng.randf(), rng.randf_range(-0.15, 0.15))
	return b.build()


## Crossed vertical quads, 3 segments high; COLOR.r = height 0..1, UV maps the card texture.
static func card_mesh(width: float, height: float, quads := 3) -> ArrayMesh:
	var v := PackedVector3Array()
	var n := PackedVector3Array()
	var c := PackedColorArray()
	var uv := PackedVector2Array()
	var idx := PackedInt32Array()
	var rows := 3
	for q in quads:
		var a := q * PI / quads
		var dir := Vector3(cos(a), 0, sin(a))
		var nrm := Vector3(-dir.z, 0, dir.x)
		var k := v.size()
		for r in rows + 1:
			var t := float(r) / rows
			for s in 2:
				var sx := -0.5 + float(s)
				v.append(dir * sx * width + Vector3(0, t * height, 0))
				n.append(nrm)
				c.append(Color(t, 0, 0, 1))
				uv.append(Vector2(float(s), 1.0 - t))
		for r in rows:
			var b := k + r * 2
			idx.append_array([b, b + 1, b + 2, b + 1, b + 3, b + 2])
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = v
	arr[Mesh.ARRAY_NORMAL] = n
	arr[Mesh.ARRAY_COLOR] = c
	arr[Mesh.ARRAY_TEX_UV] = uv
	arr[Mesh.ARRAY_INDEX] = idx
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	return m


## Reed clump: tall wide blades and a few brown cattail heads.
static func reed_mesh(rng: RandomNumberGenerator) -> ArrayMesh:
	var b := Blades.new()
	for k in 9:
		var a := rng.randf() * TAU
		var rr := sqrt(rng.randf()) * 0.22
		b.blade(Vector3(cos(a) * rr, 0, sin(a) * rr), rng.randf() * TAU, rng.randf_range(0.05, 0.3), rng.randf_range(1.1, 1.9), 0.05, 5, rng.randf(), rng.randf_range(-0.1, 0.1))
	# cattail heads: dark thin cylinders on stalks
	for k in 3:
		var a := rng.randf() * TAU
		var rr := rng.randf() * 0.14
		var h := rng.randf_range(1.3, 1.8)
		var base := Vector3(cos(a) * rr, h, sin(a) * rr)
		var stalk := CylinderMesh.new()
		stalk.top_radius = 0.006
		stalk.bottom_radius = 0.01
		stalk.height = h
		stalk.radial_segments = 4
		stalk.rings = 1
		var head := CylinderMesh.new()
		head.top_radius = 0.016
		head.bottom_radius = 0.02
		head.height = 0.2
		head.radial_segments = 6
		head.rings = 1
		for pair in [[stalk, Vector3(base.x, h * 0.5, base.z), 0.6], [head, base + Vector3(0, 0.05, 0), 0.0]]:
			var arrs: Array = pair[0].get_mesh_arrays()
			var av: PackedVector3Array = arrs[Mesh.ARRAY_VERTEX]
			var an: PackedVector3Array = arrs[Mesh.ARRAY_NORMAL]
			for q in av.size():
				var vv: Vector3 = av[q] + pair[1]
				var t := clampf(vv.y / (h + 0.2), 0.0, 1.0)
				b.v.append(vv)
				b.n.append(an[q])
				# colour channel b = 1 marks the cattail head (the shader turns it brown)
				b.c.append(Color(t, 0.5, 0.0 if pair[2] > 0.5 else 1.0, 1.0))
				b.uv.append(Vector2(0.5, t))
			var kb: int = b.v.size() - (arrs[Mesh.ARRAY_VERTEX] as PackedVector3Array).size()
			for q in arrs[Mesh.ARRAY_INDEX]:
				b.i.append(kb + q)
	return b.build()


## Two reed clump shapes, shared by the kit (reeds, crops) and the scenery. Variant 0 is the clump of the plains look.
static func reed_variant(i: int) -> ArrayMesh:
	if _reeds.is_empty():
		var rng := RandomNumberGenerator.new()
		rng.seed = 9091
		for k in 2:
			_reeds.append(reed_mesh(rng))
	return _reeds[clampi(i, 0, _reeds.size() - 1)]


## Cheap reed clumps for the batches of reed beds (no cattail heads): level 0 = 5 blades x 3 rows (30 triangles), level 1 = 3 blades x 2 rows (12).
static func reed_lod(level: int) -> ArrayMesh:
	var key := clampi(level, 0, 1)
	if _reed_lods.has(key):
		return _reed_lods[key] as ArrayMesh
	var rng := RandomNumberGenerator.new()
	rng.seed = 9101 + key
	var b := Blades.new()
	var nb := 5 if key == 0 else 3
	var rows := 3 if key == 0 else 2
	for k in nb:
		var a := rng.randf() * TAU
		var rr := sqrt(rng.randf()) * 0.2
		b.blade(Vector3(cos(a) * rr, 0, sin(a) * rr), rng.randf() * TAU, rng.randf_range(0.05, 0.3), rng.randf_range(1.1, 1.9), 0.08, rows, rng.randf(), rng.randf_range(-0.1, 0.1))
	var m := b.build()
	_reed_lods[key] = m
	return m


# ======================================================================= materials

static func _shader(path: String) -> Shader:
	if ResourceLoader.exists(path):
		return load(path) as Shader
	return null


static func _tex(path: String) -> Texture2D:
	if ResourceLoader.exists(path):
		return load(path) as Texture2D
	return null


static func _palette(card: String) -> Dictionary:
	var d: Dictionary = PALETTE.get(card, PALETTE["straw"])
	return d


static func _tint_of(grass: Dictionary) -> Color:
	var t := Color(str(grass.get("tint", "#ffffff")))
	var card := str(grass.get("card", "straw"))
	if WARM.has(card):
		# shift the hue toward a warm colour but keep the brightness of the theme tint (a grey cast goes, a dense golden tint stays golden)
		var w: Array = WARM[card]
		var t2 := t.lerp(Color(str(w[0])), float(w[1]))
		var l0 := t.r * 0.3 + t.g * 0.59 + t.b * 0.11
		var l1 := maxf(t2.r * 0.3 + t2.g * 0.59 + t2.b * 0.11, 0.01)
		if l1 < l0:
			var k := l0 / l1
			t2 = Color(minf(t2.r * k, 1.3), minf(t2.g * k, 1.3), minf(t2.b * k, 1.3), 1.0)
		t = t2
	return t


static func _cap(m: ShaderMaterial, half: Vector2, cap_in: float, cap_out: float) -> ShaderMaterial:
	m.set_shader_parameter("play_half", half)
	m.set_shader_parameter("cap_in", cap_in)
	m.set_shader_parameter("cap_out", cap_out)
	m.set_shader_parameter("near_min", 0.35)
	return m


static func _blade_material(kind: String, grass: Dictionary) -> ShaderMaterial:
	var pal := _palette(str(grass.get("card", "straw")))
	var m := ShaderMaterial.new()
	m.shader = _shader(SH_BLADE)
	m.set_shader_parameter("tint", _tint_of(grass))
	if kind == "reed":
		m.set_shader_parameter("fade_start", 34.0)
		m.set_shader_parameter("fade_end", 58.0)
		m.set_shader_parameter("wind", 0.18)
		m.set_shader_parameter("root_col", Color(0.05, 0.05, 0.02))
		m.set_shader_parameter("mid_col", Color(0.20, 0.20, 0.07))
		m.set_shader_parameter("tip_col", Color(0.46, 0.40, 0.17))
		m.set_shader_parameter("green_amount", 0.6)
		return m
	m.set_shader_parameter("root_col", Color(str(pal["root"])))
	m.set_shader_parameter("mid_col", Color(str(pal["mid"])))
	m.set_shader_parameter("green_col", Color(str(pal["green"])))
	m.set_shader_parameter("green_amount", float(pal["green_amount"]))
	if kind == "tall":
		m.set_shader_parameter("fade_start", 30.0)
		m.set_shader_parameter("fade_end", 52.0)
		m.set_shader_parameter("wind", 0.3)
		m.set_shader_parameter("tip_col", Color(str(pal["tall_tip"])))
	else:
		m.set_shader_parameter("tip_col", Color(str(pal["tip"])))
	return m


static func _card_material(tex_name: String, cfg: Dictionary, grass: Dictionary) -> ShaderMaterial:
	var pal := _palette(str(grass.get("card", "straw")))
	var m := ShaderMaterial.new()
	m.shader = _shader(SH_CARD)
	var tex := _tex(ASSET + tex_name)
	if tex == null:
		tex = _tex(ASSET + "card_grass.png")
	m.set_shader_parameter("card", tex)
	m.set_shader_parameter("tint", _tint_of(grass))
	m.set_shader_parameter("green_amount", float(pal["card_green"]))
	for k in cfg:
		m.set_shader_parameter(k, cfg[k])
	return m


static func _remember(key: String, m: ShaderMaterial) -> ShaderMaterial:
	_shared_cache[key] = m
	_shared.append(m)
	return m


## Reed material for the kit and the scenery (registered, so hero push and snow reach it). half = the walkable half size: reeds stay under 1.2 m
## inside it and 6 m beyond, up to 2 m further out.
static func reed_material(grass: Dictionary, half := Vector2(100000.0, 100000.0)) -> ShaderMaterial:
	var key := "reed|%s|%s|%s" % [str(grass.get("card", "")), str(grass.get("tint", "")), str(half)]
	if _shared_cache.has(key):
		return _shared_cache[key] as ShaderMaterial
	return _remember(key, _cap(_blade_material("reed", grass), half, CAP_IN, CAP_OUT))


## Crop card material: kind 0 wheat, 1 rice, 2 millet are three tiles of card_crops.png.
static func crop_material(kind: int, _cfg: Dictionary) -> ShaderMaterial:
	var key := "crop|%d" % kind
	if _shared_cache.has(key):
		return _shared_cache[key] as ShaderMaterial
	var m := ShaderMaterial.new()
	m.shader = _shader(SH_CARD)
	m.set_shader_parameter("card", _tex(ASSET + "card_crops.png"))
	m.set_shader_parameter("uv_scl", Vector2(1.0 / 3.0, 1.0))
	m.set_shader_parameter("uv_off", Vector2(float(clampi(kind, 0, 2)) / 3.0, 0.0))
	m.set_shader_parameter("green_amount", 0.0)
	m.set_shader_parameter("fade_start", 36.0)
	m.set_shader_parameter("fade_end", 62.0)
	m.set_shader_parameter("wind", 0.32)
	return _remember(key, m)


# ======================================================================= grass chunks

func set_snow(v: float) -> void:
	snow = clampf(v, 0.0, 1.0)
	for m in _mats:
		m.set_shader_parameter("snow", snow)
	for m2 in _shared:
		m2.set_shader_parameter("snow", snow)


## 0..1 of the density of the theme: a quality setting. Takes effect at once (a random subset of every chunk is drawn).
func set_density_scale(f: float) -> void:
	_dscale = clampf(f, 0.0, 1.0)
	for c in _chunks:
		var cd: Dictionary = c
		var mm: MultiMesh = cd["mm"]
		var n: int = cd["n"]
		mm.visible_instance_count = -1 if _dscale >= 0.999 else int(ceil(float(n) * _dscale))


func _mat(m: ShaderMaterial) -> ShaderMaterial:
	m.set_shader_parameter("snow", snow)
	_mats.append(m)
	return m


func _sample(x: float, z: float) -> Color:
	var px := clampi(int((x - _rect.position.x) / _rect.size.x * float(_mw)), 0, _mw - 1)
	var pz := clampi(int((z - _rect.position.y) / _rect.size.y * float(_mh)), 0, _mh - 1)
	var i := (pz * _mw + px) * 4
	return Color(float(_data[i]) / 255.0, float(_data[i + 1]) / 255.0, float(_data[i + 2]) / 255.0, float(_data[i + 3]) / 255.0)


func _load_map(ctx: WorldCtx) -> void:
	var img: Image = null
	var cm: Variant = ctx.get("cpu_map")
	if cm is Image:
		img = cm
	var cr: Variant = ctx.get("cpu_rect")
	if cr is Rect2:
		_rect = cr
	if img == null:
		var tex := _tex(ASSET + "ground_cpu.png")
		if tex != null:
			img = tex.get_image()
		_rect = Rect2(-96.0, -96.0, 192.0, 192.0)
	if img == null:
		img = Image.create(2, 2, false, Image.FORMAT_RGBA8)
	img = img.duplicate() as Image
	if img.is_compressed():
		img.decompress()
	if img.get_format() != Image.FORMAT_RGBA8:
		img.convert(Image.FORMAT_RGBA8)
	if _rect.size.x / float(img.get_width()) > MAP_PIXEL * 1.2:
		var nw := mini(1024, int(ceil(_rect.size.x / MAP_PIXEL)))
		var nh := mini(1024, int(ceil(_rect.size.y / MAP_PIXEL)))
		img.resize(nw, nh, Image.INTERPOLATE_BILINEAR)
	_mw = img.get_width()
	_mh = img.get_height()
	_data = img.get_data()


## One chunk of one kind: kind 3 short cards, 4 tall cards, 0 short blades, 1 tall blades, 2 reeds. Same rules as the old code.
func _chunk_buffer(cx: float, cz: float, kind: int, rng: RandomNumberGenerator) -> PackedFloat32Array:
	var buf := PackedFloat32Array()
	var mult: float = _mult[kind]
	var cmax := maxf(mult, 1.0)
	var cand := int(float(CAND[kind]) * cmax)
	var pk := mult / cmax
	# Cards and blades: one candidate per cell of a jittered grid (cells of 0.4 m, the position random inside the cell). Coverage is even, with
	# no clumps and gaps of pure random points and no visible lattice. Reeds stay purely random.
	var strat := kind != 2
	var g := maxi(1, int(ceil(sqrt(float(cand)))))
	var total := g * g if strat else cand
	pk *= float(cand) / float(total)
	for q in total:
		var x: float
		var z: float
		if strat:
			x = cx + (float(q % g) + rng.randf()) / float(g) * CHUNK
			z = cz + (float(floori(float(q) / float(g))) + rng.randf()) / float(g) * CHUNK
		else:
			x = cx + rng.randf() * CHUNK
			z = cz + rng.randf() * CHUNK
		var d := _sample(x, z)
		var r2 := x * x + z * z
		var p := 0.0
		var s := 1.0
		# density of short grass: the map value, but at least GRASS_FLOOR outside puddles and paving
		var dr := maxf(d.r, GRASS_FLOOR * (1.0 - smoothstep(0.4, 0.8, d.a)) * (1.0 - smoothstep(0.85, 1.0, d.b)))
		match kind:
			0:
				p = dr
				s = rng.randf_range(0.8, 1.35) * (0.55 + 0.6 * dr)
			3:
				p = pow(dr, 0.7)
				s = rng.randf_range(0.75, 1.3) * (0.55 + 0.55 * dr)
			4:
				p = d.r * smoothstep(14.0, 40.0, sqrt(r2)) + d.g * 0.4
				s = rng.randf_range(0.8, 1.3)
			1:
				p = d.r * smoothstep(20.0, 46.0, sqrt(r2)) + d.g * 0.5
				s = rng.randf_range(0.8, 1.3)
			2:
				p = smoothstep(0.1, 0.5, d.g) * (1.0 - smoothstep(0.5, 0.9, d.a)) * (1.0 - smoothstep(0.2, 0.5, d.b))
				s = rng.randf_range(0.8, 1.3)
		if rng.randf() > p * pk:
			continue
		var y := _ctx.height(x, z)
		var th := rng.randf() * TAU
		var c := cos(th) * s
		var sn := sin(th) * s
		buf.append_array([c, 0.0, sn, x, 0.0, s, 0.0, y - 0.02, -sn, 0.0, c, z])
	return buf


func _spawn(mesh: Mesh, mat: Material, buf: PackedFloat32Array, vis_end: float) -> void:
	var cnt := floori(float(buf.size()) / 12.0)
	if cnt == 0:
		return
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = mesh
	mm.instance_count = cnt
	mm.buffer = buf
	if _dscale < 0.999:
		mm.visible_instance_count = int(ceil(float(cnt) * _dscale))
	var mi := MultiMeshInstance3D.new()
	mi.multimesh = mm
	mi.material_override = mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.visibility_range_end = vis_end
	add_child(mi)
	_chunks.append({"mm": mm, "n": cnt})


## Does this chunk possibly get any instance of this kind? (samples the map on a 6 x 6 grid)
func _chunk_has(cx: float, cz: float, kind: int) -> bool:
	for a in 6:
		for b in 6:
			var d := _sample(cx + (float(a) + 0.5) * CHUNK / 6.0, cz + (float(b) + 0.5) * CHUNK / 6.0)
			match kind:
				3, 0:
					if d.r > 0.012 or d.a < 0.6:
						return true
				4, 1:
					if d.r > 0.012 or d.g > 0.02:
						return true
				2:
					if d.g > 0.1 and d.a < 0.95 and d.b < 0.9:
						return true
	return false


func _step_init(ctx: WorldCtx) -> void:
	_ctx = ctx
	_grass = (ctx.theme.get("grass", {}) as Dictionary).duplicate()
	var card := str(_grass.get("card", "straw"))
	if card != "none" and not PALETTE.has(card):
		card = "straw"
	_grass["card"] = card
	_pal = _palette(card)
	_mult = {
		3: float(_grass.get("density", 1.0)), 0: float(_grass.get("density", 1.0)),
		4: float(_grass.get("tall", 1.0)), 1: float(_grass.get("tall", 1.0)),
		2: float(_grass.get("reeds", 1.0)),
	}
	if snow <= 0.0:
		var g: Dictionary = ctx.theme.get("ground", {})
		var mg: Dictionary = ctx.map.get("ground", {})
		var sv := float(mg.get("snow", g.get("snow", 0.0)))
		if sv > 0.0:
			snow = sv
	_load_map(ctx)
	var rng := RandomNumberGenerator.new()
	rng.seed = 77
	# the same shapes, in the same order, as the old code (plains look)
	var short_m := clump(rng, 7, 0.22, 0.5, 0.16, 0.028, 3, 0.55)
	var short_m2 := clump(rng, 6, 0.3, 0.62, 0.14, 0.03, 3, 0.4)
	var tall_m := clump(rng, 7, 0.65, 1.05, 0.18, 0.03, 4, 0.35)
	var reed_m := reed_mesh(rng)
	_meshes = {"short": short_m, "short2": short_m2, "tall": tall_m, "reed": reed_m, "card_g": card_mesh(0.95, 0.5), "card_t": card_mesh(0.9, 0.95)}
	var half := ctx.half
	_material_of = {
		0: _mat(_blade_material("short", _grass)),
		1: _mat(_cap(_blade_material("tall", _grass), half, CAP_IN, CAP_OUT)),
		2: _mat(_cap(_blade_material("reed", _grass), half, CAP_IN, CAP_OUT)),
		3: _mat(_card_material(str(_pal["short"]), {}, _grass)),
		4: _mat(_cap(_card_material(str(_pal["tall"]), {"fade_start": 28.0, "fade_end": 50.0, "wind": 0.36}, _grass), half, CAP_TALL_CARD, CAP_OUT)),
	}
	_nx = int(ceil((ctx.half.x + MARGIN) * 2.0 / CHUNK))
	_nz = int(ceil((ctx.half.y + MARGIN) * 2.0 / CHUNK))
	_ox = -float(_nx) * CHUNK * 0.5
	_oz = -float(_nz) * CHUNK * 0.5
	_cursor = 0
	_total = 0 if card == "none" else _nx * _nz * KINDS.size()


func _do_job(ix: int, iz: int, kind: int, rng: RandomNumberGenerator) -> void:
	var cx := _ox + float(ix) * CHUNK
	var cz := _oz + float(iz) * CHUNK
	rng.seed = (ix * 73856093) ^ (iz * 19349663) ^ (kind * 83492791) ^ 7717
	var buf := _chunk_buffer(cx, cz, kind, rng)
	var mesh: Mesh
	match kind:
		3:
			mesh = _meshes["card_g"]
		4:
			mesh = _meshes["card_t"]
		0:
			mesh = _meshes["short"] if (ix + iz) % 2 == 0 else _meshes["short2"]
		1:
			mesh = _meshes["tall"]
		_:
			mesh = _meshes["reed"]
	_spawn(mesh, _material_of[kind] as Material, buf, float(VIS_END[kind]))


## Candidate points of one job (the density multiplier of the theme adds candidates above 1).
func _job_cost(kind: int) -> int:
	return int(float(CAND[kind]) * maxf(float(_mult.get(kind, 1.0)), 1.0))


## Walks the chunks (x, z, kind) until STEP_CAND candidates are spent; chunks that cannot get an instance cost nothing. The last step finishes all that is left.
func _pump(last: bool) -> void:
	if _ctx == null:
		return
	var t0 := Time.get_ticks_usec()
	var rng := RandomNumberGenerator.new()
	var spent := 0
	while _cursor < _total:
		var k := _cursor
		_cursor += 1
		var kind: int = KINDS[k % KINDS.size()]
		var cell := floori(float(k) / float(KINDS.size()))
		var ix := floori(float(cell) / float(_nz))
		var iz := cell % _nz
		if float(_mult[kind]) > 0.0 and _chunk_has(_ox + float(ix) * CHUNK, _oz + float(iz) * CHUNK, kind):
			_do_job(ix, iz, kind, rng)
			spent += _job_cost(kind)
		if not last and (spent >= STEP_CAND or Time.get_ticks_usec() - t0 > STEP_MAX_USEC):
			break


## Old entry point for tools and the old World: the plains theme on the old 160 x 160 m area, all steps in one go.
func build() -> void:
	var ctx := WorldCtx.new()
	ctx.terrain = WorldTerrain.new()
	ctx.half = Vector2(68.0, 68.0)
	var f := FileAccess.open("res://assets/world/themes.json", FileAccess.READ)
	if f != null:
		var all: Variant = JSON.parse_string(f.get_as_text())
		if all is Dictionary:
			var themes: Dictionary = all
			var plains: Dictionary = themes.get("plains", {})
			ctx.theme = plains
	for st in build_steps(ctx):
		st.call()


## Small steps (each about 10 ms) that build the ground cover; await a frame between them.
func build_steps(ctx: WorldCtx) -> Array[Callable]:
	var steps: Array[Callable] = []
	steps.append(_step_init.bind(ctx))
	var chunks: float = ceil((ctx.half.x + MARGIN) * 2.0 / CHUNK) * ceil((ctx.half.y + MARGIN) * 2.0 / CHUNK)
	var g: Dictionary = ctx.theme.get("grass", {})
	if str(g.get("card", "straw")) == "none":
		return steps
	var total := 0.0
	var mults := {3: float(g.get("density", 1.0)), 0: float(g.get("density", 1.0)), 4: float(g.get("tall", 1.0)), 1: float(g.get("tall", 1.0)), 2: float(g.get("reeds", 1.0))}
	for kind in KINDS:
		var m: float = mults[kind]
		if m > 0.0:
			total += chunks * float(CAND[kind]) * maxf(m, 1.0)
	var n := maxi(1, int(ceil(total / float(STEP_CAND))))
	for k in n:
		steps.append(_pump.bind(k == n - 1))
	return steps


# ======================================================================= scenery

## Theme scenery outside the walkable rectangle. Entries: {kind, per_km2, band: [near, far]} (band = distance outside the rectangle edge).
## Positions come from a seeded RNG per 64 m cell; y = ctx.height (hills, ridges, terrain features). Returns small steps like build_steps.
func build_scenery(ctx: WorldCtx) -> Array[Callable]:
	var steps: Array[Callable] = []
	var list: Array = ctx.theme.get("scenery", [])
	var mscen: Array = ctx.map.get("scenery", [])
	if not mscen.is_empty():
		list = mscen
	var k := 0
	for e in list:
		var entry: Dictionary = e
		var kind := str(entry.get("kind", ""))
		if not KitFlora.has_batch(kind):
			continue
		var holder: Array = [[]]
		steps.append(_scenery_place.bind(ctx, entry, k, holder))
		for v in KitFlora.warm_count(kind):
			steps.append(_scenery_warm.bind(ctx, kind, v))
		steps.append(_scenery_build.bind(ctx, kind, holder))
		k += 1
	return steps


func _scenery_place(ctx: WorldCtx, entry: Dictionary, index: int, holder: Array) -> void:
	var kind := str(entry.get("kind", ""))
	var dens := float(entry.get("per_km2", 100.0)) * _scenery_scale()
	var band: Array = entry.get("band", [10.0, 200.0])
	var near := float(band[0])
	var far := float(band[1])
	var hx := ctx.half.x
	var hz := ctx.half.y
	var cell := 64.0
	var x0 := -hx - far
	var z0 := -hz - far
	var nx := int(ceil((hx + far) * 2.0 / cell))
	var nz := int(ceil((hz + far) * 2.0 / cell))
	var rng := RandomNumberGenerator.new()
	var out: Array = []
	var tree_like := KitFlora.TREES.has(kind) or kind == "bush"
	var per_cell := dens * cell * cell / 1000000.0
	for ix in nx:
		for iz in nz:
			var cx := x0 + float(ix) * cell
			var cz := z0 + float(iz) * cell
			# quick reject: the whole cell is inside the rectangle or beyond the band
			var dmin := _out_dist(cx + cell * 0.5, cz + cell * 0.5, hx, hz) - cell * 0.72
			var dmax := _out_dist(cx + cell * 0.5, cz + cell * 0.5, hx, hz) + cell * 0.72
			if dmax < near or dmin > far:
				continue
			rng.seed = (ix * 73856093) ^ (iz * 19349663) ^ (index * 83492791) ^ 4242 ^ int(ctx.map.get("seed", 7))
			var n := int(per_cell)
			if rng.randf() < per_cell - float(n):
				n += 1
			for q in n:
				var x := cx + rng.randf() * cell
				var z := cz + rng.randf() * cell
				var d := _out_dist(x, z, hx, hz)
				if d < near or d > far:
					continue
				var y := ctx.height(x, z)
				if tree_like:
					if y > 190.0:
						continue
					var sl := absf(ctx.height(x + 2.5, z) - y) + absf(ctx.height(x, z + 2.5) - y)
					if sl > 3.4:
						continue
				var sc := rng.randf_range(0.8, 1.3)
				var prm := {}
				match kind:
					"boulder":
						sc = rng.randf_range(0.9, 2.2)
						prm = {"style": "far"}
					"rock_spire":
						sc = rng.randf_range(0.8, 1.7)
						var combo: Array = KitFlora.SPIRE_COMBOS[rng.randi() % KitFlora.SPIRE_COMBOS.size()]
						prm = {"variant": int(combo[0]), "height": float(combo[1])}
					"reeds":
						sc = 1.0
						prm = {"radius": rng.randf_range(1.8, 3.2)}
				out.append({"id": "", "type": kind, "pos": Vector2(x, z), "yaw": rng.randf() * TAU, "scale": sc, "params": prm, "seed": rng.randi() % 99991 + 1, "team": -1})
	holder[0] = out


func _scenery_scale() -> float:
	return 1.0


## Distance of a point outside the walkable rectangle (0 inside).
static func _out_dist(x: float, z: float, hx: float, hz: float) -> float:
	var dx := maxf(absf(x) - hx, 0.0)
	var dz := maxf(absf(z) - hz, 0.0)
	return sqrt(dx * dx + dz * dz)


func _scenery_warm(ctx: WorldCtx, kind: String, variant: int) -> void:
	KitFlora.warm(kind, variant, ctx)


func _scenery_build(ctx: WorldCtx, kind: String, holder: Array) -> void:
	var pl: Array = holder[0]
	if pl.is_empty():
		return
	var node := KitFlora.build_batch(kind, pl, ctx, {"cell": 64.0, "far_scale": 1.7})
	add_child(node)
	_scenery_nodes.append(node)
	holder[0] = []


func _process(_dt: float) -> void:
	if hero:
		var hp := hero.global_position
		for m in _mats:
			m.set_shader_parameter("hero_pos", hp)
		for m2 in _shared:
			m2.set_shader_parameter("hero_pos", hp)

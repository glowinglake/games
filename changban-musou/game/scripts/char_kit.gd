class_name CharKit
extends RefCounted
## Loads character meshes and builds their materials and skeletons.

const DIR := "res://assets/char/"
static var _cache := {}

## A texture of assets/char/tex. Works with or without Godot import (MeshBin.texture).
static func tex(name: String) -> Texture2D:
	return MeshBin.texture("char/tex/" + name)

static func bones() -> Array:
	if not _cache.has("bones"):
		_cache["bones"] = JSON.parse_string(FileAccess.get_file_as_string(DIR + "bones.json"))
	return _cache["bones"]

static func rest(i: int) -> Transform3D:
	return rest_of(bones()[i])

## Rest transform of one entry of a "bones" list (legacy bones.json or a cbm2 header).
static func rest_of(b: Dictionary) -> Transform3D:
	var m: Array = b.basis
	return Transform3D(Basis(Vector3(m[0], m[1], m[2]), Vector3(m[3], m[4], m[5]), Vector3(m[6], m[7], m[8])), Vector3(b.pos[0], b.pos[1], b.pos[2]))

## Offset from the parent when every joint is at zero, so arms hang straight down.
static func neutral_offset(i: int) -> Vector3:
	var p: int = bones()[i].parent
	return rest(i).origin if p < 0 else rest(p).basis.inverse() * (rest(i).origin - rest(p).origin)

## Skeleton3D for a bones list (default: the legacy hero). Bone poses start at the neutral pose.
static func skeleton(list: Array = []) -> Skeleton3D:
	var b: Array = list if not list.is_empty() else bones()
	var s := Skeleton3D.new()
	var rests: Array[Transform3D] = []
	for i in b.size():
		rests.append(rest_of(b[i]))
	for i in b.size():
		s.add_bone(b[i].name)
		var p: int = int(b[i].parent)
		if p >= 0:
			s.set_bone_parent(i, p)
		var off := rests[i].origin if p < 0 else rests[p].basis.inverse() * (rests[i].origin - rests[p].origin)
		s.set_bone_rest(i, Transform3D(Basis(), off))
		s.set_bone_pose_position(i, off)
	return s

static func skin(list: Array = []) -> Skin:
	var b: Array = list if not list.is_empty() else bones()
	var k := Skin.new()
	for i in b.size():
		k.add_bind(i, rest_of(b[i]).affine_inverse())
	return k

static func pick(set_name: String) -> Dictionary:
	# name: [color, normal, orm, uv scale, tint, extra uniforms]
	var lam := ["lamellar_col.png", "lamellar_nrm.png", "lamellar_orm.png"]
	var sca := ["scale_col.png", "scale_nrm.png", "scale_orm.png"]
	var stl := ["steel_col.png", "steel_nrm.png", "steel_orm.png"]
	var trm := ["trim_col.png", "trim_nrm.png", "trim_orm.png"]
	var lea := ["brown_leather_Diffuse.jpg", "brown_leather_nor_gl.jpg", "brown_leather_arm.jpg"]
	var lin := ["rough_linen_Diffuse.jpg", "rough_linen_nor_gl.jpg", "rough_linen_arm.jpg"]
	var jac := ["quatrefoil_jacquard_fabric_Diffuse.jpg", "quatrefoil_jacquard_fabric_nor_gl.jpg", "quatrefoil_jacquard_fabric_arm.jpg"]
	var L := Vector2(1.0 / 0.24, 1.0 / 0.235)
	if set_name == "hero":
		var silver := Color(1.12, 1.17, 1.26)
		var gold := Color(1.75, 1.12, 0.42)
		var white := Color(0.98, 0.97, 0.93)
		var blue := Color(0.10, 0.23, 0.50)
		return {
			"plate_main": [sca, Vector2(1.0 / 0.24, 1.0 / 0.24), silver, {"gray": 0.85, "rough_mul": 0.72, "dirt": 0.22}],
			"plate_skirt": [lam, L, silver, {"gray": 0.85, "rough_mul": 0.75, "has_cord": 1.0, "cord_tint": Color(0.05, 0.16, 0.42), "dirt": 0.4}],
			"plate_arm": [lam, L * 1.1, silver, {"gray": 0.85, "rough_mul": 0.72, "has_cord": 1.0, "cord_tint": Color(0.05, 0.16, 0.42), "dirt": 0.2}],
			"steel": [stl, Vector2(4, 4), Color(1.45, 1.5, 1.6), {"gray": 0.8, "rough_mul": 0.7, "nrm_depth": 0.45, "dirt": 0.25}],
			"mirror": [stl, Vector2(5, 5), Color(1.7, 1.72, 1.78), {"gray": 0.95, "rough_mul": 0.35, "nrm_depth": 0.25, "dirt": 0.08}],
			"trim": [trm, Vector2(9, 9), gold, {"rough_mul": 0.75, "nrm_depth": 0.8, "dirt": 0.2}],
			"leather": [lea, Vector2(3, 3), Color(0.55, 0.5, 0.5), {"dirt": 0.3}],
			"boot": [lea, Vector2(3, 3), Color(0.4, 0.36, 0.36), {"dirt": 0.8}],
			"boot2": [lea, Vector2(3, 3), Color(0.4, 0.36, 0.36), {"dirt": 0.7}],
			"sash": [jac, Vector2(6, 6), blue, {"gray": 1.0, "cloth": 1.0, "metal_mul": 0.0, "dirt": 0.15}],
			"cape": [jac, Vector2(4, 4), Color(0.88, 0.87, 0.84), {"gray": 1.0, "cloth": 1.0, "metal_mul": 0.0, "dirt": 0.7}],
			"tassel": [lin, Vector2(20, 20), Color(0.5, 0.04, 0.03), {"gray": 1.0, "cloth": 1.0, "metal_mul": 0.0, "dirt": 0.0}],
			"blade": [stl, Vector2(5, 5), Color(1.6, 1.65, 1.75), {"gray": 0.95, "rough_mul": 0.42, "nrm_depth": 0.18, "dirt": 0.0}],
			"cord": [lin, Vector2(20, 20), blue, {"gray": 1.0, "metal_mul": 0.0, "dirt": 0.1}],
			"scarf": [lin, Vector2(5, 5), blue * 1.2, {"gray": 1.0, "cloth": 1.0, "metal_mul": 0.0, "dirt": 0.1}],
			"brocade": [jac, Vector2(5, 5), blue * 1.1, {"sway": 0.8, "gray": 1.0, "cloth": 1.0, "metal_mul": 0.0, "dirt": 0.5}],
			"robe": [jac, Vector2(4, 4), white, {"sway": 0.8, "gray": 1.0, "cloth": 1.0, "metal_mul": 0.0, "dirt": 0.75}],
			"sleeve": [lin, Vector2(5, 5), white, {"gray": 1.0, "cloth": 1.0, "metal_mul": 0.0, "dirt": 0.3, "fold": "hero_body_normal.png"}],
			"trousers": [lin, Vector2(5, 5), white * 0.85, {"gray": 1.0, "cloth": 1.0, "metal_mul": 0.0, "dirt": 0.9, "fold": "hero_body_normal.png"}],
		}
	var iron := Color(0.62, 0.62, 0.66)
	var navy := Color(0.085, 0.115, 0.215)
	var red := Color(0.42, 0.035, 0.03)
	return {
		"plate_main": [lam, L, iron, {"gray": 0.25, "rough_mul": 1.0, "has_cord": 1.0, "cord_tint": Color(0.33, 0.03, 0.025), "dirt": 0.55}],
		"plate_skirt": [lam, L, iron * 0.9, {"gray": 0.25, "has_cord": 1.0, "cord_tint": Color(0.33, 0.03, 0.025), "dirt": 0.7}],
		"plate_arm": [lam, L * 1.1, iron, {"gray": 0.25, "has_cord": 1.0, "cord_tint": Color(0.33, 0.03, 0.025), "dirt": 0.5}],
		"steel": [stl, Vector2(4, 4), Color(0.72, 0.72, 0.76), {"gray": 0.2, "nrm_depth": 0.55, "dirt": 0.4}],
		"blade": [stl, Vector2(6, 6), Color(1.3, 1.3, 1.35), {"gray": 0.7, "rough_mul": 0.6, "nrm_depth": 0.3, "dirt": 0.1}],
		"trim": [trm, Vector2(9, 9), Color(0.52, 0.36, 0.19), {"rough_mul": 1.15, "nrm_depth": 0.8, "dirt": 0.45}],
		"leather": [lea, Vector2(3, 3), Color(0.5, 0.42, 0.38), {"dirt": 0.5}],
		"boot": [lea, Vector2(3, 3), Color(0.4, 0.34, 0.3), {"dirt": 1.0}],
		"boot2": [lea, Vector2(3, 3), Color(0.4, 0.34, 0.3), {"dirt": 0.9}],
		"scarf": [lin, Vector2(5, 5), red, {"gray": 1.0, "cloth": 1.0, "metal_mul": 0.0, "dirt": 0.3}],
		"plume": [lin, Vector2(20, 20), red * 1.1, {"gray": 1.0, "cloth": 1.0, "metal_mul": 0.0, "dirt": 0.1}],
		"cloak": [lin, Vector2(4, 4), Color(0.30, 0.045, 0.035) if set_name == "sa" else Color(0.10, 0.13, 0.22), {"sway": 1.0, "gray": 1.0, "cloth": 1.0, "metal_mul": 0.0, "dirt": 0.8}],
		"robe": [lin, Vector2(5, 5), navy, {"sway": 0.85, "gray": 1.0, "cloth": 1.0, "metal_mul": 0.0, "dirt": 0.85}],
		"sleeve": [lin, Vector2(5, 5), navy, {"gray": 1.0, "cloth": 1.0, "metal_mul": 0.0, "dirt": 0.4, "fold": set_name + "_body_normal.png"}],
		"trousers": [lin, Vector2(5, 5), navy * 0.8, {"gray": 1.0, "cloth": 1.0, "metal_mul": 0.0, "dirt": 1.0, "fold": set_name + "_body_normal.png"}],
		"wood": [lea, Vector2(2, 12), Color(0.55, 0.36, 0.22), {"dirt": 0.2}],
	}

static func noise() -> Texture2D:
	if not _cache.has("noise"):
		var n := FastNoiseLite.new()
		n.frequency = 0.02
		n.fractal_octaves = 5
		var t := NoiseTexture2D.new()
		t.seamless = true
		t.noise = n
		t.generate_mipmaps = true
		_cache["noise"] = t
	return _cache["noise"]

## Fills a ShaderMaterial for one surface. set_name: "hero", "sa", or "sb".
static func material(surface: String, set_name: String, shader := "res://shaders/char.gdshader") -> ShaderMaterial:
	var m := ShaderMaterial.new()
	if surface.begins_with("hair"):
		m.shader = load("res://shaders/hair.gdshader")
		m.set_shader_parameter("t_col", tex("hero_hair.png"))
		m.set_shader_parameter("solid", 1.0 if surface == "hair_solid" else 0.0)
		return m
	m.shader = load(shader)
	m.set_shader_parameter("t_dirt", noise())
	if surface in ["face", "skin"]:
		var part := "_head" if surface == "face" else "_body"
		m.set_shader_parameter("t_col", tex(set_name + part + "_color.png"))
		m.set_shader_parameter("t_nrm", tex(set_name + part + "_normal.png"))
		for k in {"use_uv1": 1.0, "skin": 1.0, "metal_mul": 0.0, "rough_mul": 0.52, "dirt": 0.0 if set_name == "hero" else 0.4}:
			m.set_shader_parameter(k, {"use_uv1": 1.0, "skin": 1.0, "metal_mul": 0.0, "rough_mul": 0.52, "dirt": 0.0 if set_name == "hero" else 0.4}[k])
		m.set_shader_parameter("tint", Color(0.86, 0.76, 0.71) if set_name == "hero" else Color(0.72, 0.6, 0.54))
		return m
	var d: Array = pick(set_name)[surface]
	m.set_shader_parameter("t_col", tex(d[0][0]))
	m.set_shader_parameter("t_nrm", tex(d[0][1]))
	m.set_shader_parameter("t_orm", tex(d[0][2]))
	m.set_shader_parameter("uv_scale", d[1])
	m.set_shader_parameter("tint", d[2])
	for k in d[3]:
		if k == "fold":
			m.set_shader_parameter("t_fold", tex(d[3][k]))
			m.set_shader_parameter("fold_depth", 1.3)
		else:
			m.set_shader_parameter(k, d[3][k])
	return m

## The hero's cloak: outer cloth, lining, and embroidered border.
static func cape_material() -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = load("res://shaders/cape.gdshader")
	m.set_shader_parameter("t_col", tex("quatrefoil_jacquard_fabric_Diffuse.jpg"))
	m.set_shader_parameter("t_nrm", tex("quatrefoil_jacquard_fabric_nor_gl.jpg"))
	m.set_shader_parameter("t_trim", tex("trim_col.png"))
	m.set_shader_parameter("t_trim_n", tex("trim_nrm.png"))
	m.set_shader_parameter("t_dirt", noise())
	return m

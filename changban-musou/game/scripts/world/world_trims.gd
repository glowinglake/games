class_name WorldTrims
extends RefCounted
## Materials for the building kits. ONE ORMMaterial3D per trim id, cached. Textures are in assets/world/trim/ (made by tools/world/pack_trims.py):
##   <id>_d.jpg albedo, <id>_n.jpg normal (OpenGL), <id>_m.jpg ORM (R occlusion, G roughness, B metal). 1024 px, seamless, 1 UV unit = 1 metre of surface.
## Kit meshes may carry a vertex colour attribute (Col = baked AO) that multiplies the albedo. Everything goes through load("res://...") so the import system is used.
## Unknown ids give a plain grey StandardMaterial3D, never null.

const DIR := "res://assets/world/trim/"

static var IDS := PackedStringArray([
	"roof_tile", "roof_tile_dark", "wall_rammed", "wall_brick", "wall_plaster", "stone", "stone_dark", "stone_paving",
	"wood_dark", "wood_red", "wood_plank", "wood_bark", "wood_weathered", "cloth_canvas", "cloth_red", "cloth_blue", "cloth_black",
	"iron", "bronze", "gold", "rope", "thatch", "charred", "leather", "sail", "hull", "bamboo",
])
static var EMISSIVE := PackedStringArray(["lantern_paper", "ember"])
## thin cloth and straw are seen from both sides: no back face culling and a little light that comes through
static var DOUBLE_SIDED := PackedStringArray(["cloth_canvas", "cloth_red", "cloth_blue", "cloth_black", "sail", "thatch"])
## used only when a texture file is missing, so that nothing turns white
const FALLBACK := {
	"roof_tile": Color(0.28, 0.29, 0.31), "roof_tile_dark": Color(0.14, 0.14, 0.16), "wall_rammed": Color(0.47, 0.37, 0.22),
	"wall_brick": Color(0.30, 0.31, 0.34), "wall_plaster": Color(0.72, 0.69, 0.60), "stone": Color(0.42, 0.42, 0.42),
	"stone_dark": Color(0.2, 0.2, 0.21), "stone_paving": Color(0.5, 0.5, 0.49), "wood_dark": Color(0.14, 0.11, 0.08),
	"wood_red": Color(0.40, 0.07, 0.05), "wood_plank": Color(0.33, 0.26, 0.19), "wood_bark": Color(0.26, 0.17, 0.12),
	"wood_weathered": Color(0.36, 0.35, 0.32), "cloth_canvas": Color(0.72, 0.62, 0.42), "cloth_red": Color(0.5, 0.075, 0.06),
	"cloth_blue": Color(0.085, 0.17, 0.34), "cloth_black": Color(0.075, 0.074, 0.08), "iron": Color(0.2, 0.2, 0.22),
	"bronze": Color(0.4, 0.29, 0.16), "gold": Color(1.0, 0.77, 0.34), "rope": Color(0.45, 0.38, 0.26), "thatch": Color(0.55, 0.42, 0.2),
	"charred": Color(0.05, 0.045, 0.04), "leather": Color(0.3, 0.17, 0.12), "sail": Color(0.68, 0.58, 0.38),
	"hull": Color(0.16, 0.12, 0.09), "bamboo": Color(0.58, 0.5, 0.3),
}

static var _cache: Dictionary = {}


static func ids() -> PackedStringArray:
	var out := PackedStringArray()
	out.append_array(IDS)
	out.append_array(EMISSIVE)
	return out


static func has(id: String) -> bool:
	return IDS.has(id) or EMISSIVE.has(id)


static func material(id: String) -> Material:
	if _cache.has(id):
		return _cache[id] as Material
	var m: Material
	if id == "lantern_paper":
		m = _lantern_paper()
	elif id == "ember":
		m = _ember()
	elif IDS.has(id):
		m = _trim(id)
	else:
		m = _unknown()
	_cache[id] = m
	return m


static func clear_cache() -> void:
	_cache.clear()


static func _tex(path: String) -> Texture2D:
	return load(path) as Texture2D


static func _trim(id: String) -> Material:
	var m := ORMMaterial3D.new()
	var albedo := _tex(DIR + id + "_d.jpg")
	var nor := _tex(DIR + id + "_n.jpg")
	var orm := _tex(DIR + id + "_m.jpg")
	m.albedo_texture = albedo
	if albedo == null:
		var fb: Color = FALLBACK.get(id, Color(0.5, 0.5, 0.5))
		m.albedo_color = fb
	if nor != null:
		m.normal_enabled = true
		m.normal_texture = nor
		m.normal_scale = 1.0
	if orm != null:
		m.orm_texture = orm        # roughness from G and metal from B; metal trims (iron, bronze, gold) are metallic through this texture
		m.ao_enabled = true        # occlusion from R
		m.ao_light_affect = 0.0
	else:
		m.roughness = 0.8
	m.uv1_scale = Vector3(1, 1, 1)
	m.vertex_color_use_as_albedo = true   # kit attribute Col (baked AO) multiplies the albedo
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	if DOUBLE_SIDED.has(id):
		m.cull_mode = BaseMaterial3D.CULL_DISABLED
		m.backlight_enabled = true
		m.backlight = Color(0.35, 0.33, 0.30)
	else:
		m.cull_mode = BaseMaterial3D.CULL_BACK
	return m


static func _lantern_paper() -> Material:
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(0.96, 0.80, 0.52)
	m.roughness = 0.9
	m.emission_enabled = true
	m.emission = Color(1.0, 0.62, 0.26)
	m.emission_energy_multiplier = 2.0
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	m.vertex_color_use_as_albedo = true
	return m


static func _ember() -> Material:
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(0.12, 0.035, 0.01)
	m.roughness = 0.8
	m.emission_enabled = true
	m.emission = Color(1.0, 0.36, 0.06)
	m.emission_energy_multiplier = 4.0
	m.vertex_color_use_as_albedo = true
	return m


static func _unknown() -> Material:
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(0.55, 0.55, 0.55)
	m.roughness = 0.9
	m.vertex_color_use_as_albedo = true
	return m

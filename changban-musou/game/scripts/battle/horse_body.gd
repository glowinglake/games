class_name HorseBody
extends Node3D
## Procedural animated view for the Han Dynasty warhorse (assets/mounts/warhorse.bin/.json).
## Customizes coat, mane, barding, saddlecloth, and metal tint per hero (e.g. Red Hare for Lu Bu / Guan Yu,
## White Steed for Zhao Yun / Liu Bei / Ma Chao, Black Charger for Cao Cao / Zhang Fei / Zhang Liao).

const MESH_PATH := "res://assets/mounts/warhorse"
const SADDLE_Y := 1.56

# Hero-specific famous steeds (coat, mane, barding, cloth, metal)
const HERO_PALETTES := {
	"lu_bu": {"coat": Color(1.0, 0.34, 0.20), "mane": Color(0.18, 0.05, 0.04), "barding": Color(1.22, 0.96, 0.44), "cloth": Color(0.68, 0.08, 0.09), "metal": Color(1.45, 1.12, 0.48)},
	"guan_yu": {"coat": Color(1.0, 0.34, 0.20), "mane": Color(0.18, 0.05, 0.04), "barding": Color(1.18, 0.94, 0.46), "cloth": Color(0.16, 0.44, 0.30), "metal": Color(1.42, 1.12, 0.48)},
	"zhao_yun": {"coat": Color(1.12, 1.10, 1.06), "mane": Color(0.76, 0.75, 0.72), "barding": Color(1.12, 1.16, 1.24), "cloth": Color(0.14, 0.30, 0.56), "metal": Color(1.38, 1.10, 0.50)},
	"liu_bei": {"coat": Color(1.12, 1.10, 1.06), "mane": Color(0.64, 0.60, 0.55), "barding": Color(1.12, 0.98, 0.62), "cloth": Color(0.18, 0.42, 0.28), "metal": Color(1.36, 1.06, 0.48)},
	"ma_chao": {"coat": Color(1.12, 1.10, 1.06), "mane": Color(0.78, 0.77, 0.74), "barding": Color(1.16, 1.18, 1.26), "cloth": Color(0.20, 0.46, 0.34), "metal": Color(1.38, 1.12, 0.52)},
	"cao_cao": {"coat": Color(0.28, 0.26, 0.28), "mane": Color(0.08, 0.07, 0.08), "barding": Color(0.78, 0.72, 0.58), "cloth": Color(0.16, 0.24, 0.56), "metal": Color(1.32, 1.02, 0.46)},
	"zhang_fei": {"coat": Color(0.28, 0.26, 0.28), "mane": Color(0.08, 0.07, 0.08), "barding": Color(0.62, 0.64, 0.70), "cloth": Color(0.58, 0.14, 0.14), "metal": Color(1.24, 0.96, 0.44)},
	"zhang_liao": {"coat": Color(0.28, 0.26, 0.28), "mane": Color(0.08, 0.07, 0.08), "barding": Color(0.72, 0.74, 0.82), "cloth": Color(0.18, 0.28, 0.60), "metal": Color(1.30, 1.02, 0.48)},
}
const KINGDOM_CLOTH := {
	"shu": Color(0.18, 0.44, 0.28),
	"wei": Color(0.18, 0.26, 0.58),
	"wu": Color(0.68, 0.14, 0.12),
	"other": Color(0.58, 0.42, 0.16),
}

var _sk: Skeleton3D = null
var _mi: MeshInstance3D = null
var _bones: Array = []
var _id := {}
var _par := PackedInt32Array()
var _rest_off: Array[Vector3] = []
var _mats: Dictionary = {}
var _t := 0.0
var _rear_t := 0.0
var _built := false

func setup(hero_id: String, kingdom: String) -> void:
	if _built:
		return
	var head := MeshBin.header(MESH_PATH)
	_bones = head.get("bones", [])
	var mesh := MeshBin.load_mesh(MESH_PATH)
	_sk = CharKit.skeleton(_bones)
	add_child(_sk)
	_mi = MeshInstance3D.new()
	_mi.mesh = mesh
	var ms := MeshBin.materials(MESH_PATH, mesh)
	for i in ms.size():
		_mi.set_surface_override_material(i, ms[i])
		var sn := mesh.surface_get_name(i)
		_mats[sn] = ms[i]
	_sk.add_child(_mi)
	_mi.skin = CharKit.skin(_bones)
	_mi.skeleton = NodePath("..")
	_mi.extra_cull_margin = 4.0

	var rests: Array[Transform3D] = []
	for i in _bones.size():
		var bd: Dictionary = _bones[i]
		_id[String(bd["name"])] = i
		var p := int(bd["parent"])
		_par.append(p)
		rests.append(CharKit.rest_of(bd))
	for i in _bones.size():
		var p := _par[i]
		_rest_off.append(rests[i].origin if p < 0 else rests[p].basis.inverse() * (rests[i].origin - rests[p].origin))

	_apply_palette(hero_id, kingdom)
	_built = true

func _apply_palette(hero_id: String, kingdom: String) -> void:
	var pal: Dictionary = HERO_PALETTES.get(hero_id, {})
	if pal.is_empty():
		var cloth: Color = KINGDOM_CLOTH.get(kingdom, KINGDOM_CLOTH["other"])
		var coat := Color(0.86, 0.54, 0.34) if kingdom == "shu" else (Color(0.68, 0.44, 0.30) if kingdom == "wei" else Color(0.94, 0.46, 0.28))
		pal = {"coat": coat, "mane": Color(0.11, 0.08, 0.07), "barding": Color(0.88, 0.72, 0.44), "cloth": cloth, "metal": Color(1.28, 1.00, 0.48)}
	for k in pal:
		if _mats.has(k):
			(_mats[k] as ShaderMaterial).set_shader_parameter("tint", pal[k])

func trigger_rear() -> void:
	_rear_t = 0.55

func saddle_local_y() -> float:
	return SADDLE_Y

func _rot(bname: String, rx: float, ry := 0.0, rz := 0.0, off := Vector3.ZERO) -> void:
	if _sk == null or not _id.has(bname):
		return
	var i: int = _id[bname]
	_sk.set_bone_pose_position(i, _rest_off[i] + off)
	_sk.set_bone_pose_rotation(i, Basis.from_euler(Vector3(rx, ry, rz)).get_rotation_quaternion())

func tick(dt: float, s: Dictionary) -> void:
	if not _built or _sk == null:
		return
	_t += dt
	var spd := float(s.get("speed", 0.0))
	var phase := float(s.get("phase", 0.0))
	var air := bool(s.get("airborne", false))
	var lean := clampf(float(s.get("turn_lean", 0.0)), -0.35, 0.35)
	_rear_t = maxf(0.0, _rear_t - dt)
	var rear := sin(clampf(_rear_t / 0.55, 0.0, 1.0) * PI) if _rear_t > 0.0 else 0.0
	var g := clampf(spd / 9.5, 0.0, 1.0)

	# Breathing & body motion
	var breath := sin(_t * 2.2) * 0.012
	var pitch := -0.22 * rear + (sin(phase) * 0.075 * g if not air else -0.10)
	var bounce := (absf(sin(phase)) * 0.095 - 0.03) * g if not air else 0.0
	_rot("root", 0.0, 0.0, lean * 0.55)
	_rot("pelvis", pitch * 0.7, 0.0, 0.0, Vector3(0.0, bounce + breath * 0.5, 0.0))
	_rot("spine", pitch * 0.35, 0.0, 0.0, Vector3(0.0, breath * 0.4, 0.0))
	_rot("chest", -pitch * 0.25, 0.0, 0.0)
	_rot("neck", -0.06 * sin(_t * 1.4) + 0.20 * g + cos(phase) * 0.14 * g - 0.35 * rear)
	_rot("head", 0.05 * sin(_t * 1.4 + 0.6) - 0.16 * g - cos(phase) * 0.10 * g + 0.22 * rear, sin(_t * 0.7) * 0.05 * (1.0 - g))
	_rot("tail_0", 0.42 * g + 0.10 * sin(_t * 2.8), sin(_t * 1.9) * 0.22 * (1.0 - g * 0.5))
	_rot("tail_1", 0.32 * g + 0.08 * sin(_t * 3.1 + 0.8), sin(_t * 1.9 + 0.7) * 0.25 * (1.0 - g * 0.5))

	if air:
		_rot("fl_u", -0.95); _rot("fl_l", 0.85); _rot("fl_h", 0.25)
		_rot("fr_u", -0.88); _rot("fr_l", 0.80); _rot("fr_h", 0.22)
		_rot("bl_u", 0.65); _rot("bl_l", -0.25); _rot("bl_h", 0.15)
		_rot("br_u", 0.60); _rot("br_l", -0.22); _rot("br_h", 0.15)
		return
	if rear > 0.05:
		_rot("fl_u", -0.85 * rear); _rot("fl_l", 0.75 * rear); _rot("fl_h", 0.25 * rear)
		_rot("fr_u", -0.78 * rear); _rot("fr_l", 0.70 * rear); _rot("fr_h", 0.25 * rear)
		_rot("bl_u", 0.18 * rear); _rot("bl_l", 0.0); _rot("bl_h", 0.0)
		_rot("br_u", 0.18 * rear); _rot("br_l", 0.0); _rot("br_h", 0.0)
		return

	# Rotary 4-beat gallop / trot leg cycle
	if g < 0.03:
		for nm in ["fl_u", "fl_l", "fl_h", "fr_u", "fr_l", "fr_h", "bl_u", "bl_l", "bl_h", "br_u", "br_l", "br_h"]:
			_rot(nm, 0.0)
		return
	var amp := lerpf(0.32, 0.78, g)
	var phs := {"fl": phase + 0.0, "fr": phase + 0.55, "bl": phase + PI * 0.92, "br": phase + PI * 1.15}
	for leg in ["fl", "fr", "bl", "br"]:
		var p: float = phs[leg]
		var s1 := sin(p)
		var c1 := cos(p)
		var lift := maxf(0.0, c1)
		if leg.begins_with("f"):
			_rot(leg + "_u", -s1 * amp)
			_rot(leg + "_l", lift * 0.85 * g + 0.12 * g)
			_rot(leg + "_h", -lift * 0.25 * g)
		else:
			_rot(leg + "_u", s1 * amp * 0.95)
			_rot(leg + "_l", -lift * 0.75 * g)
			_rot(leg + "_h", lift * 0.28 * g)

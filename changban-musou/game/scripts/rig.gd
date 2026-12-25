class_name Rig
extends RefCounted
## Solves a full body pose. Input: joint angles (degrees) and optional hand or foot targets.
## Output: one global transform for each bone, in root space (feet on y = 0, facing +Z).
## The math is the same as tools/preview/rigpy.py (the numpy port). Change both together.

const ANKLE := 0.102
## Bone numbers. The 22 bones, their names and their order never change (docs/factory/FORMAT.md).
const PELVIS := 0
const SPINE1 := 1
const SPINE2 := 2
const CHEST := 3
const NECK := 4
const HEAD := 5
const CLAV_L := 6
const UA_L := 7
const LA_L := 8
const HAND_L := 9
const CLAV_R := 10
const UA_R := 11
const LA_R := 12
const HAND_R := 13
const UL_L := 14
const LL_L := 15
const FOOT_L := 16
const TOE_L := 17
const UL_R := 18
const LL_R := 19
const FOOT_R := 20
const TOE_R := 21
# Joint keys of the left and right limbs: grip, upper arm, lower arm, hand, elbow pole, foot target, thigh, shin, foot rotation, toe.
const KL := ["grip_l", "ua_l", "la_l", "hand_l", "pole_l", "foot_l", "ul_l", "ll_l", "foot_rot_l", "toe_l"]
const KR := ["grip_r", "ua_r", "la_r", "hand_r", "pole_r", "foot_r", "ul_r", "ll_r", "foot_rot_r", "toe_r"]

var offs: Array[Vector3] = []
var par := PackedInt32Array()
var rest: Array[Transform3D] = []
var rest_inv: Array[Transform3D] = []
var id := {}
var g: Array[Transform3D] = []
var ankle := ANKLE
var scale := 1.0              # IK targets of the hero json are authored for body scale 1 and multiplied by this

## bones: the "bones" list of a cbm2 header (hero meshes keep their own proportions). Empty: the legacy hero skeleton (assets/char/bones.json).
func _init(bones: Array = [], ankle_ := ANKLE, scale_ := 1.0) -> void:
	var b: Array = bones if not bones.is_empty() else CharKit.bones()
	ankle = ankle_
	scale = scale_
	for i in b.size():
		rest.append(CharKit.rest_of(b[i]))
	for i in b.size():
		var p: int = int(b[i].parent)
		offs.append(rest[i].origin if p < 0 else rest[p].basis.inverse() * (rest[i].origin - rest[p].origin))
		par.append(p)
		rest_inv.append(rest[i].affine_inverse())
		id[b[i].name] = i
		g.append(Transform3D())

static func eul(v: Vector3) -> Basis:
	return Basis.from_euler(v * PI / 180.0)

## Basis with -Y along d and Z as near as possible to ref.
static func limb(d: Vector3, ref: Vector3) -> Basis:
	var yy := -d.normalized()
	var z := ref - yy * ref.dot(yy)
	z = z.normalized() if z.length() > 0.0001 else yy.cross(Vector3.RIGHT).normalized()
	return Basis(yy.cross(z), yy, z)

func _child(i: int, b: Basis) -> void:
	g[i] = g[par[i]] * Transform3D(b, offs[i])

func _two_bone(iu: int, il: int, ie: int, target: Vector3, pole: Vector3, sgn: float) -> void:
	var a := g[par[iu]] * offs[iu]
	var l1 := offs[il].length()
	var l2 := offs[ie].length()
	var d := target - a
	var l := clampf(d.length(), absf(l1 - l2) + 0.02, (l1 + l2) * 0.998)
	d = d.normalized()
	var ca := clampf((l1 * l1 + l * l - l2 * l2) / (2.0 * l1 * l), -1.0, 1.0)
	var pp := pole - d * pole.dot(d)
	pp = pp.normalized() if pp.length() > 0.0001 else Vector3.UP
	var k := a + (d * ca + pp * sqrt(1.0 - ca * ca)) * l1
	var e := a + d * l
	g[iu] = Transform3D(limb(k - a, pp * sgn), a)
	g[il] = Transform3D(limb(e - k, pp * sgn), k)
	g[ie].origin = e

## Pelvis, spine, neck and head.
func _trunk(p: Dictionary) -> void:
	g[PELVIS] = Transform3D(eul(p.get("pelvis_rot", Vector3.ZERO)), offs[0] + p.get("pelvis", Vector3.ZERO))
	var sp: Vector3 = p.get("spine", Vector3.ZERO)
	_child(SPINE1, eul(sp * 0.28))
	_child(SPINE2, eul(sp * 0.36))
	_child(CHEST, eul(sp * 0.36))
	var hd: Vector3 = p.get("head", Vector3.ZERO)
	_child(NECK, eul(hd * 0.4))
	_child(HEAD, eul(hd * 0.6))

## Canonical closed-palm grip offset in hand bone space, scaled to the hero's body size.
func palm_offset(side: String) -> Vector3:
	var sg := -1.0 if side == "r" else 1.0
	return Vector3(-sg * 0.024 * scale, -0.070 * scale, 0.002 * scale)

func arm_length(left: bool) -> float:
	var il := LA_L if left else LA_R
	var ie := HAND_L if left else HAND_R
	return offs[il].length() + offs[ie].length()

func shoulder_pos(left: bool) -> Vector3:
	var iu := UA_L if left else UA_R
	return g[par[iu]] * offs[iu]

func solve_trunk(p: Dictionary) -> void:
	_trunk(p)

func solve_arm(left: bool, p: Dictionary) -> void:
	_arm(left, p)

func solve_leg(left: bool, p: Dictionary) -> void:
	_leg(left, p)

func _arm(left: bool, p: Dictionary) -> void:
	var k: Array = KL if left else KR
	var sg := 1.0 if left else -1.0
	var ic := CLAV_L if left else CLAV_R
	var iu := UA_L if left else UA_R
	var il := LA_L if left else LA_R
	var ih := HAND_L if left else HAND_R
	if p.has(k[0]):
		# grip: palm target in root space. aim: direction of the held shaft.
		var aim: Vector3 = p.get("aim", Vector3(0, 0, 1)).normalized()
		var tgt: Vector3 = p[k[0]]
		_child(ic, eul(Vector3(0, -sg * clampf(tgt.z * 26.0, -8, 18), sg * clampf(tgt.y * 40.0, -4, 14))))
		var fwd := Vector3(0, -0.6, 0.6)
		var pole: Vector3 = p.get(k[4], Vector3(sg * 0.7, -0.8, -0.5))
		var po := palm_offset("l" if left else "r")
		for n in 3:
			var yy := -(fwd - aim * fwd.dot(aim)).normalized()
			var hb := Basis(yy.cross(aim), yy, aim)
			var wrist := tgt - hb * po
			_two_bone(iu, il, ih, wrist, pole, -1.0)
			fwd = -g[il].basis.y
			g[ih] = Transform3D(hb, g[ih].origin)
	else:
		var ua: Vector3 = p.get(k[1], Vector3.ZERO)
		# The shoulder rises when the arm goes above horizontal.
		var rise := clampf((-ua.x - 70.0) / 110.0, 0.0, 1.0)
		_child(ic, eul(Vector3(0, -sg * rise * 6.0, sg * rise * 24.0)))
		_child(iu, eul(ua))
		_child(il, eul(p.get(k[2], Vector3.ZERO)))
		_child(ih, eul(p.get(k[3], Vector3.ZERO)))

func _leg(left: bool, p: Dictionary) -> void:
	var k: Array = KL if left else KR
	var sg := 1.0 if left else -1.0
	var iu := UL_L if left else UL_R
	var il := LL_L if left else LL_R
	var ie := FOOT_L if left else FOOT_R
	if p.has(k[5]):
		_two_bone(iu, il, ie, p[k[5]], g[PELVIS].basis * Vector3(sg * 0.16, 0, 1), 1.0)
		var fr: Vector3 = p.get(k[8], Vector3.ZERO)
		g[ie].basis = eul(fr + Vector3(0, sg * 9.0, 0))
	else:
		_child(iu, eul(p.get(k[6], Vector3.ZERO)))
		_child(il, eul(p.get(k[7], Vector3.ZERO)))
		_child(ie, Basis())
		# Turn the foot toward flat when the leg is not kicking far back.
		var e := g[ie].basis.get_euler()
		g[ie].basis = Basis.from_euler(Vector3(e.x * p.get("foot_follow", 0.25), e.y, e.z * 0.2))
	_child(TOE_L if left else TOE_R, eul(p.get(k[9], Vector3.ZERO)))

func solve(p: Dictionary) -> void:
	_trunk(p)
	_arm(true, p)
	_arm(false, p)
	_leg(true, p)
	_leg(false, p)

## Pelvis and legs only (enough to measure where the feet are).
func solve_legs(p: Dictionary) -> void:
	g[PELVIS] = Transform3D(eul(p.get("pelvis_rot", Vector3.ZERO)), offs[0] + p.get("pelvis", Vector3.ZERO))
	_leg(true, p)
	_leg(false, p)

## Moves the whole body so that the lower foot stands on the ground.
func ground() -> float:
	var low := minf(_low("l"), _low("r"))
	for i in g.size():
		g[i].origin.y -= low
	return low

## Height of the lowest point of both feet (call after solve or solve_legs).
func low() -> float:
	return minf(_low("l"), _low("r"))

func _low(s: String) -> float:
	var f := g[FOOT_L if s == "l" else FOOT_R]
	return minf(f.origin.y - ankle, (f * Vector3(0, -ankle, 0.15)).y)

## Sets the pose of a Skeleton3D from g (bone poses are relative to the parent).
func apply(sk: Skeleton3D) -> void:
	for i in g.size():
		var l := g[i] if par[i] < 0 else g[par[i]].affine_inverse() * g[i]
		sk.set_bone_pose_position(i, l.origin)
		sk.set_bone_pose_rotation(i, l.basis.get_rotation_quaternion())

## Transform of a bone in root space.
func bone(name: String) -> Transform3D:
	return g[id[name]]

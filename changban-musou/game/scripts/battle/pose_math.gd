class_name PoseMath
extends RefCounted
## Pose math without nodes (docs/factory/POSE.md). Same numbers as tools/preview/rigpy.py. Static functions only, so gdsim can run it.
##   joints(keys, t, base)  key frames of a move -> joint values at time t
##   mix(a, b, f)           blend of two joint sets, with IK weights
##   solve(rig, j, opts)    joints -> bone transforms (grounding, run cycle, IK)
##   clip / clip_pose       captured motions of data/motions
## Joint values are Vector3 (degrees) or float (reach, pull). Move data holds arrays: they are converted on the fly.

const FK_JOINTS := ["spine", "head", "ua_r", "la_r", "ua_l", "la_l", "ul_r", "ll_r", "ul_l", "ll_l", "sword", "sword_l", "hand_r", "hand_l",
	"pelvis_rot", "toe_l", "toe_r", "pull", "wlen", "open"]
const IK_JOINTS := ["grip_r", "grip_l", "aim", "reach", "pole_r", "pole_l", "foot_l", "foot_r", "foot_rot_l", "foot_rot_r"]
const SCALAR_JOINTS := ["reach", "pull", "wlen", "open"]      # wlen: weapon length scale along the shaft (1 = full, rest value 1); open: parasol canopy 0..1 (rest value 0.5)
const CLIP_JOINTS := ["pelvis_rot", "spine", "head", "ua_l", "la_l", "hand_l", "ua_r", "la_r", "hand_r", "ul_l", "ll_l", "ul_r", "ll_r"]

## The legacy hero values (hero.gd). The hero json guard_pose, run_pose and idle_pose override single joints.
const GUARD := {"spine": Vector3(8, -12, 0), "head": Vector3(-4, 10, 0),
	"ua_r": Vector3(-28, 0, -14), "la_r": Vector3(-62, 0, 0), "sword": Vector3(62, 0, 0),
	"ua_l": Vector3(-22, 0, 16), "la_l": Vector3(-68, 0, 0),
	"ul_r": Vector3(12, 0, -5), "ll_r": Vector3(18, 0, 0), "ul_l": Vector3(-24, 0, 5), "ll_l": Vector3(26, 0, 0)}
const DODGE := {"spine": Vector3(35, 0, 0), "ul_l": Vector3(-70, 0, 5), "ll_l": Vector3(80, 0, 0), "ul_r": Vector3(20, 0, -5), "ll_r": Vector3(70, 0, 0)}
const DEAD := {"spine": Vector3(45, 0, 0), "head": Vector3(30, 0, 0), "ul_l": Vector3(-80, 0, 5), "ll_l": Vector3(95, 0, 0),
	"ul_r": Vector3(0, 0, -5), "ll_r": Vector3(95, 0, 0)}
const DEFAULTS := {"guard": GUARD, "dodge": DODGE, "dead": DEAD}
const RUN := 6.6                      # hero.gd RUN: gait scale

static var _clips := {}
static var _warned := {}

# ---------------------------------------------------------------------------------------------- values

## Array [x, y, z] / Vector3 -> Vector3, number -> float.
static func val(x: Variant) -> Variant:
	if x is Vector3 or x is float:
		return x
	if x is Array:
		var a: Array = x
		return Vector3(float(a[0]), float(a[1]), float(a[2]))
	return float(x) if x is int else 0.0    # never a script error for a wrong value in a hero file

## A pose dictionary of json arrays -> Vector3 and float values.
static func vec_dict(d: Dictionary) -> Dictionary:
	var out := {}
	for k in d:
		out[k] = val(d[k])
	return out

static func is_ik(name: String) -> bool:
	return IK_JOINTS.has(name)

## A copy without IK joints (procedural reaction poses are FK).
static func without_ik(d: Dictionary) -> Dictionary:
	var out := {}
	for k in d:
		if not IK_JOINTS.has(k):
			out[k] = d[k]
	return out

static func lerp_val(a: Variant, b: Variant, f: float) -> Variant:
	if a is Vector3 and b is Vector3:
		return (a as Vector3).lerp(b, f)
	return lerpf(float(a), float(b), f)

static func _zero(name: String) -> Variant:
	if name == "wlen":
		return 1.0
	if name == "open":
		return 0.5
	return 0.0 if SCALAR_JOINTS.has(name) else Vector3.ZERO

# ---------------------------------------------------------------------------------------------- interpolation

## Blend of two joint dictionaries (Vector3 / float values). Returns {"j": joints, "ik": {name: weight}}.
## A joint missing on both sides is missing in the result. IK joints: weight 1 when both have it, f when only b has it, 1 - f when only a has it.
static func mix(a: Dictionary, b: Dictionary, f: float) -> Dictionary:
	var out := {}
	var ik := {}
	for name in FK_JOINTS:
		var ha: bool = a.has(name)
		var hb: bool = b.has(name)
		if ha and hb:
			out[name] = lerp_val(a[name], b[name], f)
		elif ha:
			out[name] = a[name]
		elif hb:
			out[name] = b[name]
	for name in IK_JOINTS:
		var ha2: bool = a.has(name)
		var hb2: bool = b.has(name)
		if not (ha2 or hb2):
			continue
		var wa: Variant = a[name] if ha2 else b[name]
		var wb: Variant = b[name] if hb2 else a[name]
		if ha2 and hb2:
			out[name] = lerp_val(wa, wb, f)
			ik[name] = 1.0
		elif hb2:
			out[name] = wb
			ik[name] = f
		else:
			out[name] = wa
			ik[name] = 1.0 - f
	return {"j": out, "ik": ik}

## Joints of a move at time t. keys: the move "keys" array. base: guard_pose (a joint missing in a key takes the base value).
## Returns {"j": {joint: Vector3 | float}, "spin": degrees, "lift": metres, "ik": {name: weight}}.
static func joints(keys: Array, t: float, base: Dictionary) -> Dictionary:
	var n := keys.size()
	if n == 0:
		return {"j": vec_dict(base), "spin": 0.0, "lift": 0.0, "ik": {}}
	var i := 0
	for k in n:
		if float((keys[k] as Dictionary)["t"]) <= t:
			i = k
	i = mini(i, maxi(n - 2, 0))
	var i2 := mini(i + 1, n - 1)
	var ka: Dictionary = keys[i]
	var kb: Dictionary = keys[i2]
	var f := 0.0
	if i2 != i:
		f = clampf((t - float(ka["t"])) / maxf(float(kb["t"]) - float(ka["t"]), 0.000001), 0.0, 1.0)
	var fs := f * f * (3.0 - 2.0 * f)
	var pa: Dictionary = ka.get("pose", {})
	var pb: Dictionary = kb.get("pose", {})
	var ia: Dictionary = ka.get("ik", {})
	var ib: Dictionary = kb.get("ik", {})
	var out := {}
	var ik := {}
	for name in FK_JOINTS:
		var ha: bool = pa.has(name) or base.has(name)
		var hb: bool = pb.has(name) or base.has(name)
		if not (ha or hb):
			continue
		var va: Variant = val(pa[name]) if pa.has(name) else (val(base[name]) if base.has(name) else _zero(name))
		var vb: Variant = val(pb[name]) if pb.has(name) else (val(base[name]) if base.has(name) else _zero(name))
		out[name] = lerp_val(va, vb, fs)
	for name in IK_JOINTS:
		var ha2: bool = pa.has(name) or ia.has(name) or base.has(name)
		var hb2: bool = pb.has(name) or ib.has(name) or base.has(name)
		if not (ha2 or hb2):
			continue
		var va2: Variant = _pick(pa, ia, base, name)
		var vb2: Variant = _pick(pb, ib, base, name)
		if va2 == null:
			va2 = _zero(name)
		if vb2 == null:
			vb2 = _zero(name)
		if ha2 and hb2:
			out[name] = lerp_val(va2, vb2, fs)
			ik[name] = 1.0
		elif hb2:
			out[name] = vb2
			ik[name] = fs
		else:
			out[name] = va2
			ik[name] = 1.0 - fs
	return {"j": out, "spin": lerpf(float(ka.get("spin", 0.0)), float(kb.get("spin", 0.0)), f), "lift": lerpf(float(ka.get("lift", 0.0)), float(kb.get("lift", 0.0)), fs), "ik": ik}

static func _pick(pose: Dictionary, ik: Dictionary, base: Dictionary, name: String) -> Variant:
	if pose.has(name):
		return val(pose[name])
	if ik.has(name):
		return val(ik[name])
	if base.has(name):
		return val(base[name])
	return null

## Foot targets of a run cycle (same as CrowdAnim.steps). k = cycle phase 0..1.
static func steps(p: Dictionary, k: float, stride: float, lift: float, width: float, dir := Vector3(0, 0, 1), duty := 0.6) -> void:
	for s in ["l", "r"]:
		var q := fposmod(k + (0.0 if s == "l" else 0.5), 1.0)
		var sg := 1.0 if s == "l" else -1.0
		var z := 0.0
		var y := 0.0
		var pitch := 0.0
		if q < duty:
			z = lerpf(0.5, -0.5, q / duty)
			pitch = lerpf(-14.0, 0.0, clampf(q / 0.12, 0, 1)) + 34.0 * smoothstep(0.72, 1.0, q / duty)
			y = 0.07 * smoothstep(0.75, 1.0, q / duty)
		else:
			var u := (q - duty) / (1.0 - duty)
			z = lerpf(-0.5, 0.5, u * u * (3.0 - 2.0 * u))
			y = sin(u * PI) * lift + 0.07 * (1.0 - u)
			pitch = lerpf(48.0, -14.0, smoothstep(0.0, 0.85, u))
		p["foot_" + s] = Vector3(sg * width, 0.102 + y, 0) + dir * z * stride
		p["foot_rot_" + s] = Vector3(pitch * absf(dir.z), 0, 0)

# ---------------------------------------------------------------------------------------------- solve

static func wrist_of(sword: Vector3) -> float:
	return clampf(sword.x * 0.45, -20.0, 40.0)

## Joint dictionary -> Rig.solve parameters (hero.gd _pose).
static func fk_params(j: Dictionary) -> Dictionary:
	var sp: Vector3 = j.get("spine", Vector3.ZERO)
	var sw: Vector3 = j.get("sword", Vector3.ZERO)
	var wr := wrist_of(sw)
	var d := {"pelvis_rot": Vector3(sp.x * 0.16, sp.y * 0.30, 0.0) + j.get("pelvis_rot", Vector3.ZERO),
		"spine": Vector3(sp.x * 0.84, sp.y * 0.70, sp.z), "head": j.get("head", Vector3.ZERO),
		"ua_r": j.get("ua_r", Vector3.ZERO), "la_r": j.get("la_r", Vector3.ZERO), "hand_r": Vector3(wr, 0.0, 0.0) + j.get("hand_r", Vector3.ZERO),
		"ua_l": j.get("ua_l", Vector3.ZERO), "la_l": j.get("la_l", Vector3.ZERO),
		"ul_r": j.get("ul_r", Vector3.ZERO), "ll_r": j.get("ll_r", Vector3.ZERO), "ul_l": j.get("ul_l", Vector3.ZERO), "ll_l": j.get("ll_l", Vector3.ZERO),
		"toe_l": j.get("toe_l", Vector3.ZERO), "toe_r": j.get("toe_r", Vector3.ZERO)}
	if j.has("sword_l"):
		d["hand_l"] = Vector3(wrist_of(j["sword_l"]), 0.0, 0.0) + j.get("hand_l", Vector3.ZERO)
	else:
		d["hand_l"] = Vector3(8.0, 0.0, 0.0) + j.get("hand_l", Vector3.ZERO)
	return d

## Transform of a weapon mesh in root space (origin = the palm grip, shaft +Z). side "r" or "l".
## ik_w: bool (backward compatible) or float 0..1 blending smoothly from FK blade angle to IK shaft alignment.
static func weapon_transform(rig: Rig, j: Dictionary, side: String, ik_w: Variant = false) -> Transform3D:
	var w := (1.0 if bool(ik_w) else 0.0) if typeof(ik_w) == TYPE_BOOL else clampf(float(ik_w), 0.0, 1.0)
	var hand := rig.g[Rig.HAND_R if side == "r" else Rig.HAND_L]
	var off := rig.palm_offset(side)
	if w >= 0.999:
		return hand * Transform3D(Basis(), off)
	var sw: Vector3 = j.get("sword" if side == "r" else "sword_l", Vector3.ZERO)
	var fk_b := Rig.eul(Vector3(sw.x - wrist_of(sw), 0.0, sw.z))
	if w <= 0.001:
		return hand * Transform3D(fk_b, off)
	return hand * Transform3D(Basis(fk_b.get_rotation_quaternion().slerp(Quaternion.IDENTITY, w)), off)

## Fills rig.g. j: joints (Vector3 / float). opts: ik {name: weight} (missing = 1), lift (m), grounded (bool), hold (0..1, overrides the ground
## hold of lift and grounded), gait 0..1, phase (rad), scale (IK targets are multiplied by it, default rig.scale),
## pelvis (Vector3 offset from a clip) with pelvis_w (0..1).
static func solve(rig: Rig, j: Dictionary, opts: Dictionary = {}) -> void:
	var scale: float = float(opts.get("scale", rig.scale))
	var ikw: Dictionary = opts.get("ik", {})
	var lift := float(opts.get("lift", 0.0))
	var air := not bool(opts.get("grounded", true))
	var d := fk_params(j)
	rig.solve_legs(d)
	var hold: float = float(opts["hold"]) if opts.has("hold") else (0.0 if air else 1.0 - clampf(lift / 0.35, 0.0, 1.0))
	var low := rig.low()
	d["pelvis"] = Vector3(0, -low * hold + maxf(lift, 0.0), 0)
	if opts.has("pelvis"):
		# A captured clip gives the pelvis offset itself (added to the neutral pelvis); pelvis_w blends it with the grounded pelvis.
		d["pelvis"] = (d["pelvis"] as Vector3).lerp((opts["pelvis"] as Vector3) * scale, float(opts.get("pelvis_w", 1.0)))
	# Run cycle overlay (hero.gd _pose).
	var gait := float(opts.get("gait", 0.0))
	if gait > 0.01:
		var w := float(opts.get("phase", 0.0))
		var st := {}
		steps(st, w / TAU, 1.45, 0.34, 0.07, Vector3(0, 0, 1), 0.36)
		var bob := -0.07 + cos(w * 2.0 + 0.7) * 0.045
		d["pelvis"] = (d["pelvis"] as Vector3).lerp(Vector3(sin(w) * 0.012, bob, 0.02), gait)
		d["pelvis_rot"] = (d["pelvis_rot"] as Vector3).lerp(Vector3(13, cos(w) * 15.0, sin(w) * 4.0), gait)
		d["spine"] = (d["spine"] as Vector3).lerp(Vector3(14, -cos(w) * 22.0, 0), gait)
		d["head"] = (d["head"] as Vector3).lerp(Vector3(-20, cos(w) * 7.0, 0), gait)
		for sd in ["l", "r"]:
			var f: Transform3D = rig.g[Rig.FOOT_L if sd == "l" else Rig.FOOT_R]
			d["foot_" + sd] = (f.origin - Vector3(0, low * hold, 0)).lerp(st["foot_" + sd], gait)
			d["foot_rot_" + sd] = Vector3(rad_to_deg(f.basis.get_euler().x) * (1.0 - gait) + (st["foot_rot_" + sd] as Vector3).x * gait, 0, 0)
	# IK: lerp(FK result, target, weight) per limb.
	var has_ik := false
	for name in IK_JOINTS:
		if j.has(name):
			has_ik = true
			break
	if has_ik:
		var full := true
		for name in ikw:
			if float(ikw[name]) < 0.999:
				full = false
				break
		var fk_palm_l := Vector3.ZERO
		var fk_palm_r := Vector3.ZERO
		var fk_aim := Vector3(0, 0, 1)
		var fk_foot_l := Transform3D()
		var fk_foot_r := Transform3D()
		if not full:
			rig.solve(d)       # FK with the grounded pelvis: the reference the IK weights blend from
			fk_palm_l = rig.g[Rig.HAND_L] * rig.palm_offset("l")
			fk_palm_r = rig.g[Rig.HAND_R] * rig.palm_offset("r")
			fk_aim = weapon_transform(rig, j, "r", false).basis.z.normalized()
			fk_foot_l = rig.g[Rig.FOOT_L]
			fk_foot_r = rig.g[Rig.FOOT_R]
		var aim := Vector3.ZERO
		var has_aim := false
		if j.has("aim"):
			var ja: Vector3 = (j["aim"] as Vector3).normalized()
			aim = fk_aim.lerp(ja, float(ikw.get("aim", 1.0))).normalized() if not full else ja
			has_aim = true
		elif j.has("grip_r") or j.has("grip_l"):
			aim = Vector3(0, 0, 1)
			has_aim = true
		var g_r := Vector3.ZERO
		var g_l := Vector3.ZERO
		var has_gr := j.has("grip_r")
		var has_gl := j.has("grip_l")
		var has_reach := j.has("reach") and has_gr
		if has_gr:
			g_r = (j["grip_r"] as Vector3) * scale
			d["grip_r"] = fk_palm_r.lerp(g_r, float(ikw.get("grip_r", 1.0))) if not full else g_r
		if has_gl and not has_reach:
			g_l = (j["grip_l"] as Vector3) * scale
			d["grip_l"] = fk_palm_l.lerp(g_l, float(ikw.get("grip_l", 1.0))) if not full else g_l
		elif has_reach:
			var tgt_r := g_r + (aim if has_aim else fk_aim) * float(j["reach"]) * scale
			var w_reach := minf(float(ikw.get("reach", 1.0)), float(ikw.get("grip_r", 1.0)))
			if has_gl:
				var w_gl := float(ikw.get("grip_l", 1.0))
				var p_gl := (j["grip_l"] as Vector3) * scale
				var blend_t := w_reach / maxf(w_gl + w_reach, 0.0001)
				d["grip_l"] = fk_palm_l.lerp(p_gl.lerp(tgt_r, blend_t), maxf(w_gl, w_reach))
			else:
				d["grip_l"] = fk_palm_l.lerp(tgt_r, w_reach) if not full else tgt_r
		if has_aim and (d.has("grip_r") or d.has("grip_l")):
			d["aim"] = aim
		for sd in ["l", "r"]:
			if j.has("pole_" + sd):
				d["pole_" + sd] = j["pole_" + sd]
			if j.has("foot_" + sd):
				var ft: Vector3 = (j["foot_" + sd] as Vector3) * scale
				var wf := float(ikw.get("foot_" + sd, 1.0))
				var ff: Transform3D = fk_foot_l if sd == "l" else fk_foot_r
				if full:
					d["foot_" + sd] = ft
					d["foot_rot_" + sd] = j.get("foot_rot_" + sd, Vector3.ZERO)
				else:
					d["foot_" + sd] = ff.origin.lerp(ft, wf)
					var fk_rot := Vector3(rad_to_deg(ff.basis.get_euler().x), 0.0, 0.0)
					var wr := float(ikw.get("foot_rot_" + sd, wf)) if j.has("foot_rot_" + sd) else wf
					d["foot_rot_" + sd] = fk_rot.lerp(j.get("foot_rot_" + sd, Vector3.ZERO), wr)
		# Shaft-lock + reachable-sphere clamp for two-handed reach holds: left hand stays on the solved right palm's shaft!
		if has_reach and d.has("grip_r") and d.has("aim"):
			rig.solve_trunk(d)
			rig.solve_arm(false, d)
			var actual_pr := rig.g[Rig.HAND_R] * rig.palm_offset("r")
			var a_dir := (d["aim"] as Vector3).normalized()
			var want_t := float(j["reach"]) * scale
			var sh_l := rig.shoulder_pos(true)
			var max_r := rig.arm_length(true) * 0.96
			var m := actual_pr - sh_l
			var b := m.dot(a_dir)
			var c_val := m.dot(m) - max_r * max_r
			var disc := b * b - c_val
			var best_pt := actual_pr + a_dir * want_t
			if best_pt.distance_to(sh_l) > max_r:
				if disc >= 0.0:
					var sq := sqrt(disc)
					var t_min := -b - sq
					var t_max := -b + sq
					var t_clamped := clampf(want_t, t_min, t_max)
					best_pt = actual_pr + a_dir * t_clamped
				else:
					var closest := actual_pr + a_dir * (-b)
					var dir_c := closest - sh_l
					best_pt = sh_l + (dir_c.normalized() if dir_c.length() > 0.0001 else Vector3.FORWARD) * max_r
			var wl := minf(float(ikw.get("reach", 1.0)), float(ikw.get("grip_r", 1.0)))
			var base_l := (d["grip_l"] as Vector3) if has_gl else fk_palm_l
			d["grip_l"] = base_l.lerp(best_pt, wl) if (has_gl or not full) else best_pt
			rig.solve_arm(true, d)
			rig.solve_leg(true, d)
			rig.solve_leg(false, d)
			return
	rig.solve(d)

# ---------------------------------------------------------------------------------------------- motion clips (data/motions)

## A clip of data/motions/<name>.json with its arrays converted for fast sampling, or {} (one warning) when it does not exist.
static func clip(cname: String) -> Dictionary:
	if _clips.has(cname):
		return _clips[cname]
	var path := "res://data/motions/%s.json" % cname
	var out := {}
	if FileAccess.file_exists(path):
		var raw: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
		if raw is Dictionary:
			var c: Dictionary = raw
			var js := {}
			for name in (c["j"] as Dictionary):
				js[name] = _v3s(c["j"][name])
			var ik := {}
			if c.has("foot_l") and c.has("foot_r"):
				ik = {"foot_l": _v3s(c["foot_l"]), "foot_r": _v3s(c["foot_r"]),
					"foot_rot_l": _v3s(c.get("foot_rot_l", [])), "foot_rot_r": _v3s(c.get("foot_rot_r", []))}
			out = {"name": cname, "n": int(c["n"]), "fps": float(c.get("fps", 30.0)), "loop": bool(c.get("loop", false)), "dur": float(c.get("dur", 0.0)),
				"j": js, "pelvis": _v3s(c.get("pelvis", [])), "ik": ik, "yaw": PackedFloat32Array(c.get("yaw", [])),
				"travel": _v2s(c.get("travel", [])), "contact_l": c.get("contact_l", []), "contact_r": c.get("contact_r", [])}
	elif not _warned.has(cname):
		_warned[cname] = true
		push_warning("PoseMath: missing motion clip %s" % path)
	_clips[cname] = out
	return out

static func _v3s(a: Array) -> PackedVector3Array:
	var out := PackedVector3Array()
	out.resize(a.size())
	for i in a.size():
		var v: Array = a[i]
		out[i] = Vector3(float(v[0]), float(v[1]), float(v[2]))
	return out

static func _v2s(a: Array) -> PackedVector2Array:
	var out := PackedVector2Array()
	out.resize(a.size())
	for i in a.size():
		var v: Array = a[i]
		out[i] = Vector2(float(v[0]), float(v[1]))
	return out

## Mean of every joint over the clip (the clip's own posture), for taking only the motion around it.
static func clip_mean(c: Dictionary) -> Dictionary:
	if c.has("mean"):
		return c["mean"]
	var m := {}
	var js: Dictionary = c["j"]
	for name in js:
		var arr: PackedVector3Array = js[name]
		var sum := Vector3.ZERO
		for v in arr:
			sum += v
		m[name] = sum / maxf(float(arr.size()), 1.0)
	c["mean"] = m
	return m

static func clip_length(c: Dictionary) -> float:
	if c.is_empty():
		return 0.0
	return float(c["dur"]) if float(c["dur"]) > 0.0 else float(int(c["n"]) - 1) / float(c["fps"])

## The pose of a clip at time t (seconds). Looping clips wrap, others hold the last frame.
## Returns {"j": {joint: Vector3}, "pelvis": Vector3, "ik": {foot_l, foot_r, foot_rot_l, foot_rot_r}, "yaw": degrees, "travel": Vector2 (x left, z forward, metres), "done": bool}.
static func clip_pose(c: Dictionary, t: float) -> Dictionary:
	var n: int = int(c["n"])
	var fr := t * float(c["fps"])
	var looped := bool(c["loop"])
	var i0 := 0
	var i1 := 0
	var f := 0.0
	var done := false
	if looped:
		fr = fposmod(fr, float(n))
		i0 = int(fr) % n
		i1 = (i0 + 1) % n
		f = fr - floorf(fr)
	else:
		if fr >= float(n - 1):
			i0 = n - 1
			i1 = n - 1
			done = true
		else:
			i0 = maxi(int(fr), 0)
			i1 = i0 + 1
			f = clampf(fr - float(i0), 0.0, 1.0)
	var j := {}
	var js: Dictionary = c["j"]
	for name in js:
		var arr: PackedVector3Array = js[name]
		j[name] = arr[i0].lerp(arr[i1], f)
	var pel := Vector3.ZERO
	var pa: PackedVector3Array = c["pelvis"]
	if pa.size() > i1:
		pel = pa[i0].lerp(pa[i1], f)
	var ikd := {}
	var ik: Dictionary = c["ik"]
	if not ik.is_empty():
		for name in ik:
			var arr2: PackedVector3Array = ik[name]
			if arr2.size() > i1:
				ikd[name] = arr2[i0].lerp(arr2[i1], f)
	var yaw := 0.0
	var ya: PackedFloat32Array = c["yaw"]
	if ya.size() > i1:
		yaw = lerpf(ya[i0], ya[i1], f)
	var tr := Vector2.ZERO
	var ta: PackedVector2Array = c["travel"]
	if ta.size() > i1:
		tr = ta[i0].lerp(ta[i1], f)
	return {"j": j, "pelvis": pel, "ik": ikd, "yaw": yaw, "travel": tr, "done": done}

class_name CrowdView
extends Node3D
## Draws every soldier of a CrowdSim with GPU skinning. Each sim group (team, look, kind) gets three detail levels and a shadow set.
## The view only reads the sim arrays (ai.md section 7). The animation comes from CrowdAnim: pick() chooses the clip, this class keeps the clip time,
## the cross fade, the cloth lag and the buffers. One buffer write per instance, typed arrays, no allocation in the soldier loop.

const BLEND := 0.14                        # seconds of cross fade between two clips
const LOD_NEAR := 8.5                      # metres: full detail up to here, mid detail up to LOD_MID, far detail beyond
const LOD_MID := 17.0
const LOD_SUFFIX := ["", "_mid", "_far"]
const KIND_NAMES := ["spear", "sword", "archer", "captain"]    # CrowdSim.K order
const MAX_MMI := 60                        # budget of MultiMeshInstance3D nodes: groups x 3 detail levels, then shadow sets for the biggest groups
const IMPACT_TIME := 0.5                   # seconds a block impact can play after the shield was hit
const USE_SIM_PITCH := false               # false: falls and tumbles are baked into the clips, the instance only turns by yaw
const MESH_DIR := "res://assets/soldier/"  # <prefix>_<kind>[_mid|_far].bin from the factory (MeshBin); the legacy .res meshes are the fallback
const RIM_STRENGTH := 0.55                 # team_rim alpha: how strong the team colour is on the rim and the shoulder band

## Army looks, indexed by the sim's look number. mesh: file prefix of the factory's soldier meshes. set: CharKit material set.
## legacy: the present assets/char mesh used when the factory mesh does not exist. accent: team colour override (null: TEAM_ACCENT of the team).
const ARMY_DIR := "res://assets/armies/"   # <look>_<kind>[_mid|_far].bin from tools/blend/army_factory.py: own materials in the header (docs/factory/ARMIES.md)
const LOOKS := [
	{"mesh": "shu", "army": true, "set": "sa", "legacy": "soldier_a", "accent": null, "rim": 0.08},
	{"mesh": "wei", "army": true, "set": "sb", "legacy": "soldier_b", "accent": null, "rim": 0.08},
	{"mesh": "wu", "army": true, "set": "sa", "legacy": "soldier_a", "accent": null, "rim": 0.08},
	{"mesh": "other", "army": true, "set": "sb", "legacy": "soldier_b", "accent": null, "rim": 0.08},
	{"mesh": "yellow", "army": true, "set": "sa", "legacy": "soldier_a", "accent": null, "rim": 0.08},
]
## Team 0 is the player side (cold blue), team 1 the enemy (hot orange red): readable from 40 m whatever the look.
const TEAM_ACCENT := [Color(0.18, 0.60, 1.0), Color(1.0, 0.28, 0.12)]

const S_BLOCK := CrowdSim.S.BLOCK
const S_AIR := CrowdSim.S.AIR
const S_DOWN := CrowdSim.S.DOWN
const S_GETUP := CrowdSim.S.GETUP
const S_DEAD := CrowdSim.S.DEAD

var anim: CrowdAnim
var _slots: Array[PackedInt32Array] = []    # per group
var _sets: Array = []                       # per group: [MultiMesh x 3]
var _bufs: Array = []                       # per group: [PackedFloat32Array x 3]
var _shadow: Array = []                     # per group: [MultiMesh x 2] or []
var _shown := PackedInt32Array()            # per group and level: instance count of the last frame
var _mats: Array[ShaderMaterial] = []
var _mesh_cache := {}
var _clip := PackedInt32Array()             # per slot: clip id of the last frame, -1 before the slot was drawn
var _row := PackedFloat32Array()
var _prev := PackedFloat32Array()
var _mix := PackedFloat32Array()
var _ph := PackedFloat32Array()             # gait or loop phase in cycles
var _st := PackedInt32Array()               # state of the last frame
var _pst := PackedInt32Array()              # state before that
var _imp := PackedFloat32Array()            # seconds since a shield impact, -1 none
var _fl := PackedFloat32Array()             # flash of the last frame
var _lag := PackedFloat32Array()            # xyz trailing motion, w cloth freedom
var _lagv := PackedVector3Array()
var _lag_img: Image
var _lag_tex: ImageTexture

func setup(sim: CrowdSim) -> void:
	anim = CrowdAnim.new()
	var n := sim.n
	_lag.resize(n * 4)
	_lagv.resize(n)
	_lag_img = Image.create_empty(n, 1, false, Image.FORMAT_RGBAF)
	_lag_tex = ImageTexture.create_from_image(_lag_img)
	_clip.resize(n)
	_clip.fill(-1)
	_st.resize(n)
	_pst.resize(n)
	_imp.resize(n)
	_imp.fill(-1.0)
	for a in [_row, _prev, _mix, _ph, _fl]:
		a.resize(n)
	_mix.fill(1.0)
	# Shadow sets go to the biggest groups first, as far as the node budget allows.
	var order: Array[int] = []
	for gi in sim.groups.size():
		order.append(gi)
	order.sort_custom(func(a: int, b: int) -> bool: return sim.groups[a]["slots"].size() > sim.groups[b]["slots"].size())
	var budget := MAX_MMI - sim.groups.size() * 3
	var with_shadow := {}
	for gi in order:
		if budget >= 2:
			with_shadow[gi] = true
			budget -= 2
	for gi in sim.groups.size():
		if sim.groups[gi]["slots"].size() > 0:
			_make_group(sim.groups[gi], with_shadow.has(gi))
	_shown.resize(_slots.size() * 3)

func _accent(team: int, cfg: Dictionary) -> Color:
	var c: Color = cfg["accent"] if cfg["accent"] != null else TEAM_ACCENT[clampi(team, 0, 1)]
	return Color(c.r, c.g, c.b, float(cfg.get("rim", RIM_STRENGTH)))      # the army meshes carry their own colours: a weak rim only

## The mesh of a look, kind and detail level. The factory's .bin first, then the legacy resource.
func _mesh(cfg: Dictionary, kind: int, lod: int) -> ArrayMesh:
	var base := _base(cfg, kind, lod)
	var key := base
	if not _mesh_cache.has(key):
		if FileAccess.file_exists(base + ".bin"):
			_mesh_cache[key] = MeshBin.load_mesh(base, true)
		else:
			_mesh_cache[key] = load("res://assets/char/%s%s.res" % [cfg["legacy"], LOD_SUFFIX[lod]])
	return _mesh_cache[key]

## Path (without extension) of the factory mesh of a look: the army folder first, then the older soldier folder.
func _base(cfg: Dictionary, kind: int, lod: int) -> String:
	var fname := "%s_%s%s" % [cfg["mesh"], KIND_NAMES[kind], LOD_SUFFIX[lod]]
	if cfg.get("army", false) and FileAccess.file_exists(ARMY_DIR + fname + ".bin"):
		return ARMY_DIR + fname
	return MESH_DIR + fname

func _make_group(g: Dictionary, shadow: bool) -> void:
	var cfg: Dictionary = LOOKS[int(g["look"]) % LOOKS.size()]
	var kind: int = clampi(int(g["kind"]), 0, 3)
	var slots: PackedInt32Array = g["slots"]
	var accent := _accent(int(g["team"]), cfg)
	var mats := {}
	var row: Array[MultiMesh] = []
	var bufs := []
	for lod in 3:
		var mesh := _mesh(cfg, kind, lod).duplicate() as ArrayMesh
		var descs: Dictionary = MeshBin.header(_base(cfg, kind, lod)).get("materials", {})      # {} for the older meshes
		var shader_path := "res://shaders/crowd.gdshader" if lod == 0 else "res://shaders/crowd_far.gdshader"
		for i in mesh.get_surface_count():
			var sn := mesh.surface_get_name(i)
			var nm := sn + ("" if lod == 0 else "_far")
			if not mats.has(nm):
				var m: ShaderMaterial = MeshBin.make_material(descs[sn], sn, shader_path) if descs.has(sn) else CharKit.material(sn, cfg["set"], shader_path)
				m.set_shader_parameter("t_bones", anim.texture)
				m.set_shader_parameter("t_lag", _lag_tex)
				m.set_shader_parameter("team_rim", accent)
				mats[nm] = m
				_mats.append(m)
			mesh.surface_set_material(i, mats[nm])
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.use_custom_data = true
		mm.mesh = mesh
		mm.instance_count = slots.size()
		mm.visible_instance_count = 0
		mm.custom_aabb = AABB(Vector3(-170, -3, -170), Vector3(340, 20, 340))
		var mi := MultiMeshInstance3D.new()
		mi.multimesh = mm
		if lod < 2:
			# Shadows come from the lightest mesh.
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(mi)
		row.append(mm)
		var b := PackedFloat32Array()
		b.resize(slots.size() * 16)
		bufs.append(b)
	var sh: Array[MultiMesh] = []
	if shadow:
		for lod in 2:
			var sm := MultiMesh.new()
			sm.transform_format = MultiMesh.TRANSFORM_3D
			sm.use_custom_data = true
			sm.mesh = row[2].mesh
			sm.instance_count = slots.size()
			sm.visible_instance_count = 0
			sm.custom_aabb = row[2].custom_aabb
			var si := MultiMeshInstance3D.new()
			si.multimesh = sm
			si.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY
			add_child(si)
			sh.append(sm)
	_slots.append(slots)
	_sets.append(row)
	_bufs.append(bufs)
	_shadow.append(sh)

## focus: the hero's position (near soldiers dissolve when they hide it from the camera).
func sync(sim: CrowdSim, focus := Vector3.ZERO, dt := 0.016) -> void:
	for m in _mats:
		m.set_shader_parameter("hero_pos", focus + Vector3(0, 1.1, 0))
	var cam := get_viewport().get_camera_3d()
	var cp := Vector2(cam.global_position.x, cam.global_position.z) if cam else Vector2.ZERO
	var dtc := minf(dt, 0.03)
	for gi in _slots.size():
		var bufs: Array = _bufs[gi]
		var b0: PackedFloat32Array = bufs[0]
		var b1: PackedFloat32Array = bufs[1]
		var b2: PackedFloat32Array = bufs[2]
		var n0 := 0
		var n1 := 0
		var n2 := 0
		for i in _slots[gi]:
			if sim.active[i] == 0:
				_clip[i] = -1
				continue
			var st: int = sim.state[i]
			var vel := Vector2(sim.vx[i], sim.vz[i])
			var yaw := sim.yaw[i]
			var cy := cos(yaw)
			var sy := sin(yaw)
			# A damped spring makes the cloth trail, then swing past when the man stops.
			var l := i * 4
			var want := Vector3(vel.x, sim.vy[i] * 0.7 if st == S_AIR else 0.0, vel.y).limit_length(8.0)
			var now := Vector3(_lag[l], _lag[l + 1], _lag[l + 2])
			_lagv[i] += ((want - now) * 70.0 - _lagv[i] * 7.5) * dtc
			now += _lagv[i] * dtc
			_lag[l] = now.x
			_lag[l + 1] = now.y
			_lag[l + 2] = now.z
			_lag[l + 3] = 0.25 if st >= S_DOWN and st <= S_DEAD else 1.0
			# Block impact: a new flash while the shield is up.
			var fl := sim.flash[i]
			if st == S_BLOCK and fl > _fl[i] + 0.25:
				_imp[i] = 0.0
			elif _imp[i] >= 0.0:
				_imp[i] += dtc
				if _imp[i] > IMPACT_TIME:
					_imp[i] = -1.0
			_fl[i] = fl
			if st != _st[i]:
				_pst[i] = _st[i]
				_st[i] = st
			# Clip and clip time.
			var first := _clip[i] < 0
			if first:
				_ph[i] = sim.seed_v[i]
				_imp[i] = -1.0
				_fl[i] = fl
				_pst[i] = st
				_st[i] = st
			anim.impact = _imp[i]
			anim.lying = st == S_DEAD and (_pst[i] == S_AIR or _pst[i] == S_DOWN or _pst[i] == S_GETUP)
			anim.pick(sim.kind[i], st, sim.act[i], sim.timer[i], sim.dur[i], vel.x * sy + vel.y * cy, vel.x * cy - vel.y * sy, _clip[i])
			var id := anim.out_clip
			var t := anim.out_t
			if anim.out_mode == 1:
				_ph[i] = fposmod(_ph[i] + anim.out_dir * maxf(vel.length(), anim.out_min_speed) * dtc / anim.out_cycle, 1.0)
				t = _ph[i] * anim.length_id(id)
			elif anim.out_mode == 2:
				_ph[i] = fposmod(_ph[i] + dtc / anim.length_id(id), 1.0)
				t = _ph[i] * anim.length_id(id)
			if id != _clip[i]:
				if first:
					_mix[i] = 1.0
				else:
					_prev[i] = _row[i]
					_mix[i] = 0.0
				_clip[i] = id
			_mix[i] = minf(1.0, _mix[i] + dtc / BLEND)
			_row[i] = anim.row_id(id, t)
			# Detail level and buffer slot.
			var dist := cp.distance_to(Vector2(sim.px[i], sim.pz[i]))
			var b: PackedFloat32Array
			var o: int
			if dist < LOD_NEAR:
				b = b0
				o = n0 * 16
				n0 += 1
			elif dist < LOD_MID:
				b = b1
				o = n1 * 16
				n1 += 1
			else:
				b = b2
				o = n2 * 16
				n2 += 1
			if USE_SIM_PITCH:
				sim.write_transform(i, b, o)
			else:
				var s := 0.95 + sim.seed_v[i] * 0.09
				var p := Vector2(sim.px[i], sim.pz[i])
				b[o] = cy * s
				b[o + 1] = 0.0
				b[o + 2] = sy * s
				b[o + 3] = p.x
				b[o + 4] = 0.0
				b[o + 5] = s
				b[o + 6] = 0.0
				b[o + 7] = sim.y[i]
				b[o + 8] = -sy * s
				b[o + 9] = 0.0
				b[o + 10] = cy * s
				b[o + 11] = p.y
			b[o + 12] = _row[i]
			b[o + 13] = _prev[i]
			b[o + 14] = i + _mix[i] * 0.9
			b[o + 15] = sim.seed_v[i] * 0.98 + 2.0 * floorf(fl * 15.0)
		_commit(gi, n0, n1, n2)
	_lag_img.set_data(sim.n, 1, false, Image.FORMAT_RGBAF, _lag.to_byte_array())
	_lag_tex.update(_lag_img)

## Hands the buffers of one group to its MultiMeshes. A level that was empty and stays empty is not touched.
func _commit(gi: int, n0: int, n1: int, n2: int) -> void:
	var sets: Array = _sets[gi]
	var bufs: Array = _bufs[gi]
	var sh: Array = _shadow[gi]
	var counts := [n0, n1, n2]
	for lod in 3:
		var n: int = counts[lod]
		if n == 0 and _shown[gi * 3 + lod] == 0:
			continue
		_shown[gi * 3 + lod] = n
		var mm: MultiMesh = sets[lod]
		mm.buffer = bufs[lod]
		mm.visible_instance_count = n
		if lod < 2 and sh.size() == 2:
			var sm: MultiMesh = sh[lod]
			sm.buffer = bufs[lod]
			sm.visible_instance_count = n

class_name FighterBody
extends Node3D
## The view of one fighter (INTERFACES.md section 6): skinned mesh, rig, weapons, cloth, sword trails and poses. Fighter only
## writes the state dictionary `s` each frame and calls tick(); nothing here changes the game.
## Mesh: assets/heroes/<id>.bin (cbm2). Without it the legacy hero mesh is used, tinted with the hero palette, so the game always runs.
## Poses: move keys of the hero json (PoseMath.joints), procedural poses (hero.gd) and captured clips (data/motions) for falls and reactions.
## Cost control: level of detail 0 (near) to 3 (not on screen) changes solver rate, cloth grid and lights.

const HERO_DIR := "res://assets/heroes/"
const WEAPON_DIR := "res://assets/weapons/"
const LEGACY_HERO := "res://assets/char/hero.res"
const LEGACY_SWORD := "res://assets/char/sword.res"
# Level of detail. Distance limits to the camera for levels 0 and 1; at most RANK_LIMIT bodies (nearest first) may use level 0 / level 1, the rest is level 2.
# Level 3 = not on screen. Cape grid (columns, rows), cloth solver step and iterations, and how often the pose is solved, per level 0, 1, 2.
const RIM_STRENGTH := 0.12                # faint team-colour rim on the player body, so that the hero reads in a crowd
const CAPE_PAD := [0.13, 0.17]            # extra radius (m) of the thigh and shin capsules for the cape: a coarse grid lets a leg pass between two points
const LOD_DIST := [14.0, 35.0]
const RANK_LIMIT := [2, 6]
const CAPE_GRID := [[7, 9], [5, 7], [4, 5]]
const CLOTH_STEP := [1.0 / 32.0, 1.0 / 32.0, 1.0 / 21.0]    # the cape of level 0 is drawn interpolated, so it looks like 60 Hz
const CLOTH_ITER := [3, 2, 2]
const POSE_STRIDE := [1, 2, 3]
const GLOW_COLORS := [Color(0.55, 0.75, 1.0), Color(1.0, 0.68, 0.32), Color(1.0, 0.5, 0.16)]   # hero.gd light colors per trail style
const GLOW_ENERGY := [2.2, 4.5, 6.0]
const STATUS_GLOW := {"burn": Color(1.0, 0.35, 0.05, 0.40), "freeze": Color(0.5, 0.8, 1.0, 0.55), "shock": Color(0.7, 0.8, 1.0, 0.45),
	"poison": Color(0.3, 0.9, 0.2, 0.30), "slow": Color(0.3, 0.4, 0.9, 0.25), "atk_up": Color(0.9, 0.2, 0.1, 0.18), "haste": Color(0.9, 0.9, 0.3, 0.15)}
const HIT_CLIPS := {"f": "hit_f", "b": "hit_b", "l": "hit_l", "r": "hit_r"}
const USE_CLIP_LOCO := true               # run and walk: legs, pelvis and feet from the captured cycle, arms and weapon hold from the hero
const USE_CLIP_DODGE := true              # dodge: captured low dash
const DEATH_CLIPS := ["death_1", "death_2", "death_3", "death_4", "death_5", "death_6", "death_7", "death_8"]

var hero := {}
var weapon := {}
var tier := 0
var legacy := false                       # true: the legacy hero mesh stands in for a missing hero mesh
var palette := {}
var stance := "one"
var lod := 0                              # 0 near, 1 middle, 2 far, 3 not on screen
var _dist := 0.0                          # distance to the camera (set by the ranking)
var _rank := 0                            # 0 = nearest body
var _ghost_frame := -1
var _ghost: Mesh = null

var _built := false
var _body := Node3D.new()                 # turns with the move's spin
var _sk: Skeleton3D
var _mi: MeshInstance3D
var _rig: Rig
var _bones: Array = []
var _head := {}                           # cbm2 header of the hero mesh ({} for legacy)
var _mats: Array[ShaderMaterial] = []
var _sway: Array[ShaderMaterial] = []     # body materials that sway in the wind (shader cloth)
var _sway_w: Array[ShaderMaterial] = []   # the same for weapon materials (banner and pennant cloth is part of the weapon mesh)
var _wp: Array[Dictionary] = []           # weapons: node, side, head, mats, roles, tint0, base, tip, trail
var _trails: Array = []
var _glow := OmniLight3D.new()
var _cl: Array[Dictionary] = []           # cloth entries
var _height := 1.0                        # body scale of the legacy mesh (hero.height)
var _csc := 1.0                           # size factor of cloth and collision capsules
var _guard := {}                          # full poses (Vector3 values)
var _idle := {}
var _run_over := {}
var _cur := {}                            # smoothed joints (FK and IK values) given to PoseMath.solve
var _ikw := {}                            # smoothed IK weights
var _tj := {}                             # target joints of this frame
var _tik := {}                            # target IK weights of this frame
var _tspin := 0.0
var _tlift := 0.0
var _rate := 14.0
var _tclip := {}                          # clip pose when a clip drives the frame (else empty)
var _pel_w := 0.0                         # how much the clip pelvis is used (smoothed)
var _spin := 0.0
var _lift := 0.0
var _ground := 1.0
var _gait := 0.0
var _opts := {}
var _mode := "free"
var _was_mounted := false
var _mode_var := 0
var _clip_name := ""
var _skipped := 0.0
var _off := 0
var _lod_t := 0.0
var _last_pos := Vector3.ZERO
var _last_gpos := Vector3.ZERO
var _lag := Vector3.ZERO
var _lagv := Vector3.ZERO
var _fx_glow := Vector4.ZERO
var _flash := -1.0
var _trail_was := false
var _glow_e := 0.0
var _fade := 1.0
var _first := true
var _run_speed := 6.6
var _walk_cyc := 0.0
var _dt := 0.0166

# ---------------------------------------------------------------------------------------------- build

## Preload, step 1 (call in prepare, no waiting needed): worker threads read the mesh files and decode the textures of these heroes and weapons.
## Entries are ids (String) or hero / weapon dictionaries (then weapon states such as the parasol meshes are included).
static func prewarm(heroes: Array, weapons: Array = []) -> void:
	var paths: Array = []
	for h in heroes:
		var hid := String((h as Dictionary).get("id", "") if h is Dictionary else h)
		if hid != "" and MeshBin.exists(HERO_DIR + hid):
			paths.append(HERO_DIR + hid)
	for w in weapons:
		var wid := String((w as Dictionary).get("id", "") if w is Dictionary else w)
		if wid == "":
			continue
		var wp := WEAPON_DIR + wid
		var extra: Array = [wp, wp + "_l"]
		if w is Dictionary:
			for sn in ((w as Dictionary).get("model", {}) as Dictionary).get("states", {}):
				extra.append(wp + "_" + String(sn))
		for q in extra:
			if MeshBin.exists(String(q)):
				paths.append(q)
	MeshBin.prewarm(paths)

## Preload, step 2: builds one body from the main thread (mesh, materials, cloth, trail, tier meshes) so that setup() of the real fighters only finds caches.
## The body must be in the tree and drawn for two frames to compile its shaders (keep it under the loading screen); the caller frees it afterwards.
static func warm(parent: Node, hero_: Dictionary, weapon_: Dictionary, tier_: int = 2) -> FighterBody:
	var b := FighterBody.new()
	b.setup(hero_, weapon_, tier_)
	parent.add_child(b)
	b.tick(0.016, {"mode": "free"})
	return b

func setup(hero_: Dictionary, weapon_: Dictionary, tier_: int) -> void:
	hero = hero_
	weapon = weapon_
	tier = clampi(tier_, 0, 3)
	palette = hero.get("palette", {})
	stance = String(hero.get("stance", weapon.get("grip", "one")))
	_height = float(hero.get("height", 1.0))
	_run_speed = float((hero.get("stats", {}) as Dictionary).get("speed", 6.6))
	_off = randi() % 4
	_mode_var = randi()
	add_child(_body)
	var hid := String(hero.get("id", ""))
	if hid != "" and MeshBin.exists(HERO_DIR + hid):
		_build_mesh(HERO_DIR + hid)
	else:
		_build_legacy()
	_rig = Rig.new(_bones, _rig_ankle, _rig_scale)
	_build_poses()
	_carry = hero.get("carry", weapon.get("carry", {}))
	_carry_modes = (_carry as Dictionary).get("modes", ["free"])
	_build_weapons()
	_apply_tier()
	for k in PoseMath.FK_JOINTS:
		_cur[k] = _fill_value(k)
	for k in _guard:
		if not PoseMath.IK_JOINTS.has(k):
			_cur[k] = _guard[k]
	_has_left = false
	for w in _wp:
		if String(w["side"]) == "l":
			_has_left = true
	_collect_weapon_sway()
	if not _has_left:
		_cur.erase("sword_l")
	_built = true

var _carry := {}                          # {"socket": "back_mount", "modes": ["free", "win"]}: the weapon rests on a socket of the hero mesh in these modes
var _carry_modes: Array = []
var _has_left := false                    # a weapon in the left hand: the joint sword_l is then used (default: mirror of sword)
var _rig_ankle := 0.102
var _rig_scale := 1.0

func _build_mesh(path: String) -> void:
	_head = MeshBin.header(path)
	_bones = _head.get("bones", [])
	var body: Dictionary = _head.get("body", {})
	_rig_ankle = float(body.get("ankle", 0.102))
	_rig_scale = float(body.get("scale", 1.0))
	_csc = float(body.get("height", 1.82)) / 1.87
	var mesh := MeshBin.load_mesh(path)
	_sk = CharKit.skeleton(_bones)
	_body.add_child(_sk)
	_mi = MeshInstance3D.new()
	_mi.mesh = mesh
	var ms := MeshBin.materials(path, mesh)
	for i in ms.size():
		_mi.set_surface_override_material(i, ms[i])
		_mats.append(ms[i])
		if _param(ms[i], "sway") > 0.0:
			_sway.append(ms[i])
	_sk.add_child(_mi)
	_mi.skin = CharKit.skin(_bones)
	_mi.skeleton = NodePath("..")
	_mi.extra_cull_margin = 4.5

func _build_legacy() -> void:
	legacy = true
	_bones = []
	_rig_scale = 1.0
	_csc = _height
	_body.scale = Vector3.ONE * _height
	_sk = CharKit.skeleton()
	_body.add_child(_sk)
	_mi = MeshInstance3D.new()
	var am: ArrayMesh = load(LEGACY_HERO)
	_mi.mesh = am
	for i in am.get_surface_count():
		var sn := am.surface_get_name(i)
		var mat := CharKit.material(sn, "hero")
		_tint_legacy(mat, sn)
		_mats.append(mat)
		_mi.set_surface_override_material(i, mat)
		if _param(mat, "sway") > 0.0:
			_sway.append(mat)
	_sk.add_child(_mi)
	_mi.skin = CharKit.skin()
	_mi.skeleton = NodePath("..")
	_mi.extra_cull_margin = 4.5

## A float shader parameter that was set on the material, else 0 (get_shader_parameter gives null for an unset one).
static func _param(m: ShaderMaterial, pname: String) -> float:
	var v: Variant = m.get_shader_parameter(pname)
	return float(v) if v != null else 0.0

## The legacy hero is white and blue. The palette of the hero gives the cloth, the lacing, the metal and the trim their colors.
func _tint_legacy(m: ShaderMaterial, sn: String) -> void:
	if palette.is_empty() or m.shader == null:
		return
	var main := GameData.color("main", palette)
	var accent := GameData.color("accent", palette)
	var metal := GameData.color("metal", palette)
	var trim := GameData.color("trim", palette)
	match sn:
		"robe", "sleeve", "scarf":
			m.set_shader_parameter("tint", Color(main.r, main.g, main.b, 1.0))
		"trousers":
			m.set_shader_parameter("tint", Color(main.r * 0.85, main.g * 0.85, main.b * 0.85, 1.0))
		"sash", "cord", "brocade", "tassel":
			m.set_shader_parameter("tint", Color(accent.r * 1.1, accent.g * 1.1, accent.b * 1.1, 1.0))
		"plate_main", "plate_arm", "plate_skirt":
			m.set_shader_parameter("tint", Color(metal.r * 1.1, metal.g * 1.1, metal.b * 1.1, 1.0))
			m.set_shader_parameter("cord_tint", accent)
		"steel", "mirror":
			m.set_shader_parameter("tint", Color(metal.r * 1.4, metal.g * 1.4, metal.b * 1.4, 1.0))
		"trim":
			m.set_shader_parameter("tint", Color(trim.r * 2.1, trim.g * 2.1, trim.b * 2.1, 1.0))

func _build_poses() -> void:
	_guard = PoseMath.vec_dict(PoseMath.GUARD)
	_guard.merge(PoseMath.vec_dict(hero.get("guard_pose", {})), true)
	_idle = _guard.duplicate()
	_idle.merge(PoseMath.vec_dict(hero.get("idle_pose", {})), true)
	_run_over = PoseMath.vec_dict(hero.get("run_pose", {}))

## Value a joint takes when no pose names it.
func _fill_value(name: String) -> Variant:
	if name == "wlen":
		return 1.0
	if name == "open":
		return 0.5
	if name == "sword_l" and _has_left:
		var sw: Vector3 = _cur.get("sword", _guard.get("sword", Vector3(62, 0, 0)))
		return Vector3(sw.x, 0, -sw.z)
	return 0.0 if PoseMath.SCALAR_JOINTS.has(name) else Vector3.ZERO

# ---------------------------------------------------------------------------------------------- weapons

func _build_weapons() -> void:
	var wid := String(weapon.get("id", hero.get("weapon", "")))
	var kind := String(weapon.get("type", ""))
	var dual := bool(weapon.get("dual", false))
	var path := WEAPON_DIR + wid
	var on_left := stance == "bow" or kind == "bow" or String(weapon.get("hand", "r")) == "l"
	if stance == "fist" and not MeshBin.exists(path):
		return          # bare hands: no stand-in sword
	var main := _load_weapon(path, "l" if on_left else "r", false)
	_wp.append(main)
	if dual:
		var lp := path + "_l"
		_wp.append(_load_weapon(lp if MeshBin.exists(lp) else path, "l", not MeshBin.exists(lp)))

## One weapon: mesh, materials, trail points. Without a mesh file the legacy sword stands in.
func _load_weapon(path: String, side: String, mirror: bool) -> Dictionary:
	var w := {"side": side, "path": path, "mirror": mirror}
	var node := MeshInstance3D.new()
	var head := {}
	var mats: Array[ShaderMaterial] = []
	if path != WEAPON_DIR and MeshBin.exists(path):
		head = MeshBin.header(path)
		var mesh := _tier_mesh(path, head)
		node.mesh = mesh
		mats = MeshBin.materials(path, mesh)
	else:
		var sm: ArrayMesh = load(LEGACY_SWORD)
		node.mesh = sm
		for i in sm.get_surface_count():
			mats.append(CharKit.material(sm.surface_get_name(i), "hero"))
		head = {"tips": {"base": [0.0, 0.0, 0.55], "tip": [0.0, 0.0, 1.22]}, "legacy": true,
			"tier_roles": {"blade": "tint"},
			"cloth": [{"kind": "tassel", "bone": "", "pins": [[0.0, 0.0, -0.148]], "len": 0.22, "width": [0.012, 0.035], "material": "tassel"}]}
	for i in mats.size():
		node.set_surface_override_material(i, mats[i])
	_body.add_child(node)
	var tips: Dictionary = head.get("tips", {})
	w["node"] = node
	w["head"] = head
	w["mats"] = mats
	w["base"] = MeshBin.v3(tips.get("base", null), Vector3(0, 0, 0.55))
	w["tip"] = MeshBin.v3(tips.get("tip", null), Vector3(0, 0, 1.22))
	var tint0: Array = []
	var roles: Array = []
	var rl: Dictionary = head.get("tier_roles", {})
	for i in mats.size():
		var sn: String = (node.mesh as ArrayMesh).surface_get_name(i)
		roles.append(String(rl.get(sn, "none")))
		var t: Variant = mats[i].get_shader_parameter("tint")
		tint0.append(t if t is Color else Color.WHITE)
	w["roles"] = roles
	w["tint0"] = tint0
	# Weapons with states (parasol: closed, half, open): extra meshes <id>_<state> when the factory wrote them. The pose scalar `open` picks one.
	var model: Dictionary = weapon.get("model", {})
	var states: Dictionary = model.get("states", {})
	if not states.is_empty():
		var list: Array = []
		for sn in states:
			var sp := path + "_" + String(sn)
			if MeshBin.exists(sp):
				var smesh := MeshBin.load_mesh(sp)
				list.append({"value": float(states[sn]), "mesh": smesh, "mats": MeshBin.materials(sp, smesh), "name": String(sn)})
		if not list.is_empty():
			list.append({"value": float(model.get("open", 0.5)), "mesh": node.mesh, "mats": mats, "name": "base"})
			w["states"] = list
			w["state"] = "base"
	return w

static var _tier_cache := {}

## The mesh of a weapon for the current tier: surfaces listed in tier_min are left out on low tiers.
func _tier_mesh(path: String, head: Dictionary) -> ArrayMesh:
	var full := MeshBin.load_mesh(path)
	var tmin: Dictionary = head.get("tier_min", {})
	if tmin.is_empty():
		return full
	var key := "%s#%d" % [path, tier]
	if _tier_cache.has(key):
		return _tier_cache[key]
	var m := ArrayMesh.new()
	for i in full.get_surface_count():
		var sn := full.surface_get_name(i)
		if tmin.has(sn) and tier < int(tmin[sn]):
			continue
		m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, full.surface_get_arrays(i))
		m.surface_set_name(m.get_surface_count() - 1, sn)
	_tier_cache[key] = m
	return m

func _collect_weapon_sway() -> void:
	_sway_w.clear()
	for w in _wp:
		for m in (w["mats"] as Array):
			if _param(m as ShaderMaterial, "sway") > 0.0:
				_sway_w.append(m as ShaderMaterial)

func set_tier(i: int) -> void:
	tier = clampi(i, 0, 3)
	if not _built:
		return
	for w in _wp:
		var head: Dictionary = w["head"]
		if not (head.get("tier_min", {}) as Dictionary).is_empty():
			var node: MeshInstance3D = w["node"]
			var mesh := _tier_mesh(String(w["path"]), head)
			node.mesh = mesh
			var mats: Array[ShaderMaterial] = MeshBin.materials(String(w["path"]), mesh)
			for k in mats.size():
				node.set_surface_override_material(k, mats[k])
			w["mats"] = mats
			var roles: Array = []
			var tint0: Array = []
			var rl: Dictionary = head.get("tier_roles", {})
			for k in mats.size():
				roles.append(String(rl.get(mesh.surface_get_name(k), "none")))
				var t: Variant = mats[k].get_shader_parameter("tint")
				tint0.append(t if t is Color else Color.WHITE)
			w["roles"] = roles
			w["tint0"] = tint0
	_collect_weapon_sway()
	_apply_tier()

## Tier tint on the blade roles and tier glow on the glow roles.
func _apply_tier() -> void:
	var tiers: Array = weapon.get("tiers", [])
	if tiers.is_empty():
		return
	var td: Dictionary = tiers[mini(tier, tiers.size() - 1)]
	var tc := Color(String(td.get("tint", "#ffffff")))
	var glow := float(td.get("glow", 0.0))
	var tmax := maxf(tc.r, maxf(tc.g, maxf(tc.b, 0.001)))
	for w in _wp:
		var mats: Array = w["mats"]
		var roles: Array = w["roles"]
		var tint0: Array = w["tint0"]
		for i in mats.size():
			var m: ShaderMaterial = mats[i]
			var base: Color = tint0[i]
			var bmax := maxf(base.r, maxf(base.g, maxf(base.b, 0.001)))
			match String(roles[i]):
				"tint":
					m.set_shader_parameter("tint", Color(tc.r / tmax * bmax, tc.g / tmax * bmax, tc.b / tmax * bmax, 1.0))
				"glow":
					m.set_shader_parameter("tint", Color(tc.r, tc.g, tc.b, 1.0))
					m.set_shader_parameter("emission", Vector4(tc.r, tc.g, tc.b, glow * 3.0))

# ---------------------------------------------------------------------------------------------- ready: trails, light, cloth

func _ready() -> void:
	if not _built:
		return
	for w in _wp:
		var tr := SwordTrail.new()
		add_child(tr)
		w["trail"] = tr
		_trails.append(tr)
	_glow.light_energy = 0.0
	_glow.omni_range = 5.0
	_glow.light_volumetric_fog_energy = 0.4
	_glow.shadow_enabled = false
	_glow.visible = false
	add_child(_glow)
	_glow.top_level = true
	_build_cloth()
	_apply_cloth_lod(0, 0)
	_bodies.append(self)

func _build_cloth() -> void:
	if legacy:
		_legacy_cloth()
	else:
		for e in _head.get("cloth", []):
			_add_body_cloth(e)
	for wi in _wp.size():
		var w: Dictionary = _wp[wi]
		var head: Dictionary = w["head"]
		for e in head.get("cloth", []):
			_add_weapon_cloth(e, wi)

func _add_body_cloth(e: Dictionary) -> void:
	var bname := String(e.get("bone", "chest"))
	var bi: int = _rig.id.get(bname, Rig.CHEST)
	var pins: Array = e.get("pins", [])
	if pins.is_empty():
		return
	var local := PackedVector3Array()
	var inv: Transform3D = _rig.rest_inv[bi]
	for p in pins:
		local.append(inv * MeshBin.v3(p))
	var descs: Dictionary = _head.get("materials", {})
	var desc: Dictionary = descs.get(String(e.get("material", "")), {"shader": "char", "tint": [0.5, 0.5, 0.5]})
	var top_h: float = (_rig.rest[bi] * local[0]).y
	_add_cloth(e, "body", bi, local, desc, null, top_h)

func _add_weapon_cloth(e: Dictionary, wi: int) -> void:
	var pins: Array = e.get("pins", [])
	if pins.is_empty() or String(e.get("kind", "")) in ["pennant", "banner"]:
		return          # the sheet of a pennant or banner is a surface of the weapon mesh (sway in the shader), only tassels are simulated
	var local := PackedVector3Array()
	for p in pins:
		local.append(MeshBin.v3(p))
	var w: Dictionary = _wp[wi]
	var head: Dictionary = w["head"]
	var mat: Material = null
	var desc: Dictionary = (head.get("materials", {}) as Dictionary).get(String(e.get("material", "")), {})
	if head.get("legacy", false):
		mat = CharKit.material("tassel", "hero")
	_add_cloth(e, "w%d" % wi, -1, local, desc, mat, 1.2)

func _add_cloth(e: Dictionary, space: String, bone: int, local: PackedVector3Array, desc: Dictionary, mat_in: Material, top_h: float) -> void:
	var kind := String(e.get("kind", "ribbon"))
	var gpu := bool(e.get("gpu", false)) and kind == "cape"
	var width: Array = e.get("width", [0.1, 0.1])
	var wt := float(width[0]) * _csc
	var wb := float(width[width.size() - 1]) * _csc
	var length := float(e.get("len", 0.5)) * _csc
	var cols: int = CAPE_GRID[0][0] if gpu else clampi(local.size(), 2, 6)
	if not gpu and local.size() == 1:
		cols = 2
	var rows: int = CAPE_GRID[0][1] if gpu else clampi(int(ceilf(length / 0.08)) + 1, 4, 7)
	var mat: Material = mat_in
	if mat == null:
		var d := desc.duplicate()
		if gpu:
			d["shader"] = "cape"
			if not d.has("lining") and d.has("cord_tint"):
				d["lining"] = d["cord_tint"]
		else:
			d["sway"] = 0.0
			d["shader"] = "char"
		mat = MeshBin.make_material(d, String(e.get("material", "")))
	var sim := ClothSim.new()
	sim.setup(cols, rows, wt, wb, length, mat, top_h)
	if gpu:
		sim.use_gpu(110, 60)
		(mat as ShaderMaterial).set_shader_parameter("size", Vector2(maxf(wt, wb), length))
	var defaults := {"cape": [0.988, 9.8, 4.2, 3, 1.0], "ribbon": [0.985, 5.0, 0.0, 3, 0.8], "tassel": [0.985, 8.0, 0.0, 3, 1.0],
		"skirt_panel": [0.985, 9.0, 0.0, 3, 0.5]}
	var df: Array = defaults.get(kind, defaults["ribbon"])
	sim.drag = float(e.get("drag", df[0]))
	sim.weight = float(e.get("weight", df[1]))
	sim.air = float(e.get("air", df[2])) if gpu else float(df[2])
	sim.iterations = int(df[3])
	if gpu and kind == "cape":
		sim.proj_from = 2    # hips and legs (the capsule list of _update_cloth: torso, shoulders, hips, then four leg capsules)
	add_child(sim)
	var ent := {"sim": sim, "kind": kind, "space": space, "bone": bone, "local": local, "wind_k": float(df[4]), "gpu": gpu, "cols": cols, "rows": rows,
		"air": sim.air, "iter": sim.iterations, "col": 0}
	_cl.append(ent)

## The cloth of the legacy hero (hero.gd): cape, two sash tails at the neck, two hip tails.
func _legacy_cloth() -> void:
	var cape := ClothSim.new()
	cape.setup(CAPE_GRID[0][0], CAPE_GRID[0][1], 0.66 * _csc, 1.62 * _csc, 1.20 * _csc, CharKit.cape_material())
	cape.proj_from = 2       # hips and legs (the capsule list of _update_cloth: torso, shoulders, hips, then four leg capsules)
	cape.use_gpu(110, 60)
	cape.drag = 0.988
	cape.weight = 9.8
	cape.air = 4.2
	cape.iterations = CLOTH_ITER[0]
	add_child(cape)
	var pins := PackedVector3Array()
	for i in 11:
		var u := i / 5.0 - 1.0
		pins.append(Vector3(-sin(u * 1.25) * 0.225, 0.128 - absf(u) * 0.022, -cos(u * 1.25) * 0.178 + 0.004))
	_cl.append({"sim": cape, "kind": "cape", "space": "body", "bone": Rig.CHEST, "local": pins, "wind_k": 1.0, "gpu": true, "cols": CAPE_GRID[0][0], "rows": CAPE_GRID[0][1], "air": 4.2, "iter": CLOTH_ITER[0], "col": 0})
	for i in 2:
		var tail := ClothSim.new()
		tail.setup(2, 6, 0.03 * _csc, 0.045 * _csc, (0.58 - i * 0.09) * _csc, CharKit.material("sash", "hero"), 1.7)
		tail.weight = 5.0
		add_child(tail)
		var o := 0.012 if i == 0 else -0.012
		_cl.append({"sim": tail, "kind": "ribbon", "space": "body", "bone": Rig.HEAD, "local": PackedVector3Array([Vector3(o + 0.012, 0.180, -0.108), Vector3(o - 0.012, 0.172, -0.110)]),
			"wind_k": 0.8, "gpu": false, "cols": 2, "rows": 6, "air": 0.0, "iter": 3, "col": 0})
	for i in 2:
		var tail2 := ClothSim.new()
		tail2.setup(3, 6, 0.05 * _csc, 0.085 * _csc, (0.52 + i * 0.1) * _csc, CharKit.material("sash", "hero"), 1.0)
		add_child(tail2)
		var x := 0.155 + i * 0.03
		var lp := PackedVector3Array()
		for k in 3:
			lp.append(Vector3(x + (k - 1) * 0.022, 0.125, 0.150 - (k - 1) * 0.018 - i * 0.03))
		_cl.append({"sim": tail2, "kind": "skirt_panel", "space": "body", "bone": Rig.PELVIS, "local": lp, "wind_k": 0.6, "gpu": false, "cols": 3, "rows": 6, "air": 0.0, "iter": 3, "col": 0})

# ---------------------------------------------------------------------------------------------- tick

## Microseconds spent per part, summed over all bodies since the last `FighterBody.timing.clear()`:
## view (pose() turning the engine view into the state), fx (level of detail, fade, materials, rim), pose (state + blend), ik (solve), skin (bones to the skeleton + weapon placement), trail, cloth;
## counters: calls (tick calls), solved (ticks that solved the pose). Costs about 1 us per part; `timing_on = false` stops it.
static var timing := {}
static var timing_on := true

static func _lap(key: String, t0: int) -> int:
	if not timing_on:
		return 0
	var t1 := Time.get_ticks_usec()
	timing[key] = int(timing.get(key, 0)) + t1 - t0
	return t1

static func _count(key: String) -> void:
	if timing_on:
		timing[key] = int(timing.get(key, 0)) + 1

func tick(dt: float, s: Dictionary) -> void:
	if not _built:
		return
	if not global_position.is_finite():
		return
	var t := Time.get_ticks_usec()
	_count("calls")
	_update_lod(dt)
	_fade_out(float(s.get("fade", 1.0)))
	_materials_fx(s)
	_skipped += dt
	t = _lap("fx", t)
	if lod >= 3 and not _first:
		return
	var stride: int = POSE_STRIDE[mini(lod, 2)]
	if stride > 1 and not _first and (Engine.get_process_frames() + _off) % stride != 0:
		_update_trail(dt, s)
		_lap("trail", t)
		return
	_count("solved")
	var de := minf(_skipped, 0.25)
	_skipped = 0.0
	_dt = de
	var mode := String(s.get("mode", "free"))
	var is_mounted := bool(s.get("mounted", false))
	var eff_mode := "mounted" if (is_mounted and mode in ["free", "guard", "move", "dodge", "air", "react", "stun"]) else mode
	var mount_changed := is_mounted != _was_mounted
	if mount_changed:
		_was_mounted = is_mounted
		_last_pos = global_position
		_last_gpos = global_position
		_lag = Vector3.ZERO
		_lagv = Vector3.ZERO
		for ent in _cl:
			var sm_r: ClothSim = ent["sim"]
			if is_instance_valid(sm_r):
				sm_r.reset()
	if eff_mode != _mode:
		_mode = eff_mode
		_mode_var = randi()
		_clip_name = ""
	_tj = {}
	_tik = {}
	_tclip = {}
	_tspin = 0.0
	_tlift = 0.0
	_rate = 14.0
	if eff_mode == "mounted":
		_st_mounted(s, mode)
	else:
		_state(mode, s, de)
	_blend(eff_mode, s, de)
	if mount_changed:
		_lift = _tlift
		_ground = 0.0 if is_mounted else 1.0
	t = _lap("pose", t)
	_solve(eff_mode, s, de)
	t = _lap("ik", t)
	_rig.apply(_sk)
	_place_weapons()
	t = _lap("skin", t)
	_update_trail(dt, s)
	t = _lap("trail", t)
	_update_cloth(de)
	_lap("cloth", t)
	_first = false

func _fade_out(fade: float) -> void:
	if is_equal_approx(fade, _fade):
		return
	_fade = fade
	_body.position.y = -(1.0 - fade) * 0.9
	visible = fade > 0.02

# ---------------------------------------------------------------------------------------------- level of detail

func _update_lod(dt: float) -> void:
	_lod_t -= dt
	if _lod_t > 0.0:
		return
	_lod_t = 0.15 + randf() * 0.1
	var nl := 0
	if is_inside_tree():
		_rank_all()
		var cam := get_viewport().get_camera_3d()
		if cam != null:
			nl = 0 if _dist < LOD_DIST[0] else (1 if _dist < LOD_DIST[1] else 2)
			nl = maxi(nl, 0 if _rank < RANK_LIMIT[0] else (1 if _rank < RANK_LIMIT[1] else 2))
			if _dist > 14.0 and not cam.is_position_in_frustum(global_position + Vector3(0, 1.0 * _csc, 0)):
				nl = 3
	if nl != lod:
		_set_lod(nl)

## Bodies that are alive in the tree, nearest to the camera first: only the nearest ones get the expensive levels of detail.
static var _bodies: Array = []
static var _rank_stamp := -100.0

static func _rank_all() -> void:
	var now := Time.get_ticks_msec() * 0.001
	if now - _rank_stamp < 0.2:
		return
	_rank_stamp = now
	var live: Array = []
	for b in _bodies:
		if is_instance_valid(b) and (b as Node).is_inside_tree():
			live.append(b)
	_bodies = live
	if live.is_empty():
		return
	var cam := (live[0] as Node).get_viewport().get_camera_3d()
	for b in live:
		(b as FighterBody)._dist = 0.0 if cam == null else cam.global_position.distance_to((b as Node3D).global_position)
	live.sort_custom(func(a: Variant, c: Variant) -> bool: return (a as FighterBody)._dist < (c as FighterBody)._dist)
	for i in live.size():
		(live[i] as FighterBody)._rank = i

func _enter_tree() -> void:
	if _built and not _bodies.has(self):
		_bodies.append(self)

func _exit_tree() -> void:
	_bodies.erase(self)

## Resets transform, fade, LOD, lag, and cloth state when a body is taken from the prebuild pool and attached to a fighter.
func reset_for_spawn() -> void:
	position = Vector3.ZERO
	rotation = Vector3.ZERO
	scale = Vector3.ONE
	visible = true
	_body.position = Vector3.ZERO
	_body.rotation = Vector3.ZERO
	_body.scale = Vector3.ONE * _height if legacy else Vector3.ONE
	_fade = 1.0
	_first = true
	lod = 0
	_lod_t = 0.0
	_skipped = 0.0
	_dist = 0.0
	_rank = 0
	_last_pos = Vector3.ZERO
	_last_gpos = Vector3.ZERO
	_lag = Vector3.ZERO
	_lagv = Vector3.ZERO
	_mode = "free"
	_was_mounted = false
	_clip_name = ""
	_trail_was = false
	_glow.visible = false
	_glow_e = 0.0
	_flash = -1.0
	if _mi != null:
		_mi.visible = true
	for ent in _cl:
		var sim: ClothSim = ent["sim"]
		if is_instance_valid(sim):
			sim.reset()
	_apply_cloth_lod(0, 0)

func _set_lod(nl: int) -> void:
	var old := lod
	lod = nl
	_apply_cloth_lod(nl, old)
	_glow.visible = false
	if old >= 3:
		_first = true

func _apply_cloth_lod(nl: int, old: int) -> void:
	var lv := mini(nl, 2)
	for ent in _cl:
		var sim: ClothSim = ent["sim"]
		var kind: String = ent["kind"]
		# Small cloth (ribbons, tassels) is only drawn near. The cape and the skirt panels stay.
		sim.visible = nl < 3 and (nl < 2 or kind == "cape" or kind == "skirt_panel")
		var cols: int = ent["cols"]
		var rows: int = ent["rows"]
		if bool(ent["gpu"]):
			sim.resize(CAPE_GRID[lv][0], CAPE_GRID[lv][1])
		else:
			sim.resize(cols, rows if lv == 0 else (maxi(3, (rows + 1) / 2) if lv == 1 else 3))
		sim.STEP = CLOTH_STEP[lv]
		sim.interp = lv == 0 and bool(ent["gpu"])
		sim.max_steps = 2
		sim.iterations = CLOTH_ITER[lv]
		sim.air = float(ent["air"]) if lv < 2 else 0.0
		if old >= 3 and nl < 3:
			sim.reset()

# ---------------------------------------------------------------------------------------------- state -> pose targets

func _st_mounted(s: Dictionary, raw_mode: String) -> void:
	var spd := float(s.get("speed", 0.0))
	var r := clampf(spd / 12.8, 0.0, 1.0)
	var ph := float(s.get("phase", 0.0))
	var bob := sin(ph) * 5.0 * r
	var pose := PoseMath.without_ik(_guard)
	# Legs astride the warhorse barrel
	pose["ul_l"] = Vector3(-44.0, 0.0, 28.0)
	pose["ll_l"] = Vector3(58.0, 0.0, 0.0)
	pose["ul_r"] = Vector3(-44.0, 0.0, -28.0)
	pose["ll_r"] = Vector3(58.0, 0.0, 0.0)
	pose["pelvis_rot"] = Vector3(6.0 + 10.0 * r, 0.0, 0.0)
	pose["spine"] = Vector3(8.0 + 14.0 * r + bob * 0.4, 0.0, 0.0)
	if raw_mode == "react":
		pose["spine"] = (pose["spine"] as Vector3) + Vector3(-14.0, 10.0, 0.0)
	pose["head"] = Vector3(-6.0 - 8.0 * r, 0.0, 0.0)
	# Left arm holds reins
	pose["ua_l"] = Vector3(-36.0, 14.0, 16.0)
	pose["la_l"] = Vector3(-64.0, 0.0, 0.0)
	if raw_mode == "move":
		var mid := String(s.get("move_id", ""))
		var moves: Dictionary = hero.get("moves", {})
		if moves.has(mid):
			var mr := PoseMath.joints((moves[mid] as Dictionary).get("keys", []), float(s.get("move_t", 0.0)), _guard)
			var mj: Dictionary = mr["j"]
			for k in ["ua_r", "la_r", "hand_r", "sword", "spine"]:
				if mj.has(k):
					pose[k] = mj[k]
			if _has_left or String(hero.get("stance", "")) in ["two", "dual", "bow", "fist"]:
				for k in ["ua_l", "la_l", "hand_l", "sword_l"]:
					if mj.has(k):
						pose[k] = mj[k]
			_tspin = 0.0
	else:
		pose["ua_r"] = Vector3(-24.0 + bob * 0.5, -10.0, -18.0)
		pose["la_r"] = Vector3(-52.0, 0.0, 0.0)
		pose["sword"] = Vector3(66.0, 0.0, 0.0)
	_tj = pose
	_tik = {}
	var sy := float(s.get("saddle_y", 1.56))
	_tlift = maxf(0.0, sy + 0.14 - (_rig.offs[0].y if _rig != null and _rig.offs.size() > 0 else 0.95))
	_rate = 22.0

func _state(mode: String, s: Dictionary, dt: float) -> void:
	match mode:
		"move":
			_st_move(s)
		"guard":
			_st_guard(s)
		"react":
			_st_react(s)
		"stun":
			var tt := float(s.get("t", 0.0))
			if String(s.get("kind", "")) == "break" and tt < 0.9:
				_st_clip("guard_break", tt, s, 26.0)
			else:
				_st_clip("stun_loop", maxf(tt - (0.9 if String(s.get("kind", "")) == "break" else 0.0), 0.0), s, 26.0)
		"dodge":
			_st_dodge(s)
		"air":
			_st_air(s)
		"launch":
			_st_launch(s)
		"down":
			_st_down(s)
		"getup":
			_st_getup(s)
		"dead":
			_st_dead(s)
		"win":
			_st_win(s)
		"intro":
			_st_intro(s)
		_:
			_st_free(s)

func _st_free(s: Dictionary) -> void:
	var rs := maxf(float(s.get("run_speed", 6.6)), 0.1)
	var r := clampf(float(s.get("speed", 0.0)) / rs, 0.0, 1.0)
	var ph := float(s.get("phase", 0.0))
	var sn := sin(ph)
	var cs := cos(ph)
	var run := {"spine": Vector3(20, sn * 14, 0), "head": Vector3(-14, -sn * 10, 0),
		"ua_r": Vector3(22 + cs * 26, 0, -24), "la_r": Vector3(-48 + cs * 14, 0, 0), "sword": Vector3(112, 0, 0),
		"ua_l": Vector3(-cs * 46, 0, 12), "la_l": Vector3(-82 - cs * 14, 0, 0),
		"ul_l": Vector3(-18 - sn * 50, 0, 2), "ll_l": Vector3(42 - cs * 42, 0, 0),
		"ul_r": Vector3(-18 + sn * 50, 0, -2), "ll_r": Vector3(42 + cs * 42, 0, 0)}
	run.merge(_run_over, true)
	var m := PoseMath.mix(_idle, run, r)
	_tj = m["j"]
	_tik = m["ik"]
	var sp: Vector3 = _tj["spine"]
	_tj["spine"] = sp + Vector3(sn * 1.5 * (1.0 - r), 0, 0)
	_rate = 14.0
	if USE_CLIP_LOCO and bool(s.get("grounded", true)) and float(s.get("speed", 0.0)) > 0.4:
		_loco_clip(s)

## Walk and run from the captured cycles. The clip gives legs, pelvis, feet and the swing of spine and head; the hero keeps the lean and the arms
## (weapon hold). Run is locked to the gait phase of Fighter, walk has its own phase from the distance walked (stride 1.54 m).
func _loco_clip(s: Dictionary) -> void:
	var spd := float(s.get("speed", 0.0))
	var cname := "walk" if spd < 3.2 else "run"
	var c := PoseMath.clip(cname)
	if c.is_empty():
		return
	var dur := PoseMath.clip_length(c)
	var cyc := 0.0
	if cname == "run":
		cyc = fposmod(float(s.get("phase", 0.0)) / TAU, 1.0)
	else:
		_walk_cyc = fposmod(_walk_cyc + spd * _dt / 1.54, 1.0)
		cyc = _walk_cyc
	var cp := PoseMath.clip_pose(c, cyc * dur)
	var cj: Dictionary = cp["j"]
	# Pelvis, spine and head are one chain in the capture (walk: pelvis -29, spine +44): take all of it, arms stay from the hero pose.
	for k in ["ul_l", "ll_l", "ul_r", "ll_r", "pelvis_rot", "spine", "head"]:
		if cj.has(k):
			_tj[k] = cj[k]
	var ikd: Dictionary = cp["ik"]
	for k in ikd:
		_tj[k] = ikd[k]
		_tik[k] = 1.0
	_tclip = cp
	_rate = 18.0

func _st_move(s: Dictionary) -> void:
	var mid := String(s.get("move_id", ""))
	var moves: Dictionary = hero.get("moves", {})
	if not moves.has(mid):
		_tj = PoseMath.vec_dict(_guard)
		return
	var mv: Dictionary = moves[mid]
	var r := PoseMath.joints(mv.get("keys", []), float(s.get("move_t", 0.0)), _guard)
	_tj = r["j"]
	_tik = r["ik"]
	_tspin = float(r["spin"])
	_tlift = float(r["lift"])
	_rate = 45.0

func _st_guard(s: Dictionary) -> void:
	var b := float(s.get("block_t", 0.0))
	var ph := float(s.get("phase", 0.0))
	var st := sin(ph) * clampf(float(s.get("speed", 0.0)) / 1.9, 0.0, 1.0) * 16.0
	var pose: Dictionary
	if stance in ["two", "staff", "caster", "bow"] and not _wp.is_empty():
		# Two-handed weapon across the body.
		pose = PoseMath.without_ik(_guard)
		pose.merge({"spine": Vector3(14 - b * 14, -22, 0), "head": Vector3(-6, 20, 0),
			"grip_r": Vector3(-0.12, 1.22 + b * 0.04, 0.30), "aim": Vector3(0.96, 0.22, 0.10), "reach": 0.55,
			"ul_l": Vector3(-42 - st, 0, 7), "ll_l": Vector3(48, 0, 0), "ul_r": Vector3(18 + st, 0, -8), "ll_r": Vector3(38, 0, 0)}, true)
		if stance == "bow":
			pose.erase("reach")
			pose.erase("grip_r")
			pose["grip_l"] = Vector3(0.10, 1.25, 0.34)
			pose["aim"] = Vector3(0.1, 1.0, 0.1)
	else:
		pose = PoseMath.without_ik(_guard)
		pose.merge({"spine": Vector3(14 - b * 20, -22, 0), "head": Vector3(-6, 20, 0),
			"ua_r": Vector3(-62 + b * 16, 32, 0), "la_r": Vector3(-78, 0, 0), "sword": Vector3(40, 0, 62),
			"ua_l": Vector3(-68 + b * 16, -22, 0), "la_l": Vector3(-72, 0, 0),
			"ul_l": Vector3(-42 - st, 0, 7), "ll_l": Vector3(48, 0, 0), "ul_r": Vector3(18 + st, 0, -8), "ll_r": Vector3(38, 0, 0)}, true)
	_tj = pose
	for k in pose:
		if PoseMath.IK_JOINTS.has(k):
			_tik[k] = 1.0
	_tlift = -0.13 - b * 0.05
	_rate = 26.0

func _st_react(s: Dictionary) -> void:
	var rv: Vector2 = s.get("react", Vector2(0, 1))
	var t := float(s.get("t", 0.0))
	# rv.y > 0: the blow came from the front.
	var cname := ""
	if absf(rv.x) > absf(rv.y) * 1.2:
		cname = "hit_r" if rv.x > 0.0 else "hit_l"
	else:
		cname = "hit_f" if rv.y >= 0.0 else "hit_b"
	var c := PoseMath.clip(cname)
	if c.is_empty():
		_st_react_manual(s)
		return
	_st_clip(cname, t, s, 34.0)
	if cname == "hit_f":
		# The captured front flinch is weak (12 degrees): add the lean of hero.gd's reaction so that a hit is always readable.
		var k := smoothstep(0.0, 1.0, clampf(1.0 - (t - 0.06) / 0.34, 0.0, 1.0))
		var fb := rv.y
		var side := float(s.get("react_side", 1.0))
		_tj["spine"] = (_tj["spine"] as Vector3) + Vector3(-22.0 * fb, 16.0 * side, 0.0) * k
		_tj["head"] = (_tj["head"] as Vector3) + Vector3(-16.0 * fb, -10.0 * side, 0.0) * k

## hero.gd reaction: snap away from the hit, stagger, recover.
func _st_react_manual(s: Dictionary) -> void:
	var rv: Vector2 = s.get("react", Vector2(0, 1))
	var side := float(s.get("react_side", 1.0))
	var dur := maxf(float(s.get("dur", 0.42)), 0.1)
	var t := float(s.get("t", 0.0))
	var k := sin(clampf(t / dur, 0.0, 1.0) * PI) if t > 0.1 else 1.0
	var fb := rv.y
	var lr := -rv.x
	var g := PoseMath.without_ik(_guard)
	g["spine"] = (g["spine"] as Vector3) + Vector3(-34 * fb, 26 * side, 24 * lr) * k
	g["head"] = (g["head"] as Vector3) + Vector3(-26 * fb, -18 * side, 16 * lr) * k
	g["ua_l"] = (g["ua_l"] as Vector3).lerp(Vector3(-45, 0, 62), k)
	g["la_l"] = (g["la_l"] as Vector3).lerp(Vector3(-40, 0, 0), k)
	g["ua_r"] = (g["ua_r"] as Vector3).lerp(Vector3(-15, 0, -58), k)
	g["la_r"] = (g["la_r"] as Vector3).lerp(Vector3(-50, 0, 0), k)
	g["ul_r"] = (g["ul_r"] as Vector3).lerp(Vector3(34 * fb, 0, -10), k)
	g["ll_r"] = (g["ll_r"] as Vector3).lerp(Vector3(30, 0, 0), k)
	g["ul_l"] = (g["ul_l"] as Vector3).lerp(Vector3(-34 * fb, 0, 8), k)
	g["ll_l"] = (g["ll_l"] as Vector3).lerp(Vector3(42, 0, 0), k)
	_tj = g
	_tlift = -0.1 * k
	_rate = 34.0

func _st_dodge(s: Dictionary) -> void:
	var dur := maxf(float(s.get("dur", 0.42)), 0.1)
	if USE_CLIP_DODGE:
		var dc := PoseMath.clip("dodge_f")
		if not dc.is_empty():
			_st_clip("dodge_f", float(s.get("t", 0.0)) * PoseMath.clip_length(dc) / dur, s, 24.0)
			return
	var k := clampf(float(s.get("t", 0.0)) / dur, 0.0, 1.0)
	var g := PoseMath.without_ik(_guard)
	g.merge(PoseMath.DODGE, true)
	_tj = g
	_tspin = k * 360.0
	_tlift = -0.3 + sin(k * PI) * 0.25
	_rate = 14.0

func _st_air(s: Dictionary) -> void:
	var up := clampf(float(s.get("vy", 0.0)) / 8.0, -1.0, 1.0)
	var g := PoseMath.without_ik(_guard)
	g.merge({"spine": Vector3(12 - up * 10, -10, 0), "ua_l": Vector3(-40 - up * 40, 0, 40), "la_l": Vector3(-40, 0, 0),
		"ua_r": Vector3(-20, 0, -45), "la_r": Vector3(-45, 0, 0),
		"ul_l": Vector3(-62 - up * 12, 0, 5), "ll_l": Vector3(82 + up * 10, 0, 0), "ul_r": Vector3(10 + up * 12, 0, -5), "ll_r": Vector3(48, 0, 0)}, true)
	_tj = g
	_rate = 14.0

func _st_launch(s: Dictionary) -> void:
	var t := float(s.get("t", 0.0))
	if t < 0.97:
		_st_clip("knockback", t, s, 22.0)
	else:
		_st_clip("air_fall", t - 0.97, s, 14.0)

func _st_down(s: Dictionary) -> void:
	var rv: Vector2 = s.get("react", Vector2(0, 1))
	var cname := "knockdown_back"
	if absf(rv.x) > absf(rv.y) * 1.5:
		cname = "knockdown_side"
	elif rv.y < 0.0:
		cname = "knockdown_front"
	_st_clip(cname, float(s.get("t", 0.0)), s, 16.0)

func _st_getup(s: Dictionary) -> void:
	var cname := "getup_back"
	if _mode_var % 3 == 1:
		cname = "getup_roll"
	var c := PoseMath.clip(cname)
	var dur := float(s.get("dur", 0.0))
	var t := float(s.get("t", 0.0))
	if not c.is_empty() and dur > 0.05:
		t = t * PoseMath.clip_length(c) / dur
	_st_clip(cname, t, s, 18.0)

func _st_dead(s: Dictionary) -> void:
	var cname: String = DEATH_CLIPS[_mode_var % DEATH_CLIPS.size()]
	if PoseMath.clip(cname).is_empty():
		var g := PoseMath.without_ik(_guard)
		g.merge(PoseMath.DEAD, true)
		_tj = g
		_tlift = -0.45
		_rate = 5.0
		return
	_st_clip(cname, float(s.get("t", 0.0)), s, 14.0)

func _st_win(s: Dictionary) -> void:
	var cname := "victory_%d" % (1 + _mode_var % 4)
	var c := PoseMath.clip(cname)
	if c.is_empty():
		_st_free(s)
		return
	_st_clip(cname, float(s.get("t", 0.0)), s, 14.0)

func _st_intro(s: Dictionary) -> void:
	var cname := "taunt_%d" % (1 + _mode_var % 4)
	var c := PoseMath.clip(cname)
	if c.is_empty():
		_st_free(s)
		return
	_st_clip(cname, float(s.get("t", 0.0)), s, 14.0)

## A captured clip drives the body. Arms and legs come from the clip, the weapon keeps its grip angle from the guard pose.
func _st_clip(cname: String, t: float, s: Dictionary, rate: float) -> void:
	var c := PoseMath.clip(cname)
	if c.is_empty():
		_st_free(s)
		return
	_clip_name = cname
	var cp := PoseMath.clip_pose(c, t)
	var j: Dictionary = {}
	var base := PoseMath.without_ik(_guard)
	for k in base:
		j[k] = base[k]
	var cj: Dictionary = cp["j"]
	for k in cj:
		j[k] = cj[k]
	var sw: Vector3 = base.get("sword", Vector3(62, 0, 0))
	var wr := PoseMath.wrist_of(sw)
	if j.has("hand_r"):
		j["hand_r"] = (j["hand_r"] as Vector3) - Vector3(wr, 0, 0)
	if j.has("hand_l"):
		j["hand_l"] = (j["hand_l"] as Vector3) - Vector3(8, 0, 0)
	_tj = j
	var ikd: Dictionary = cp["ik"]
	for k in ikd:
		_tj[k] = ikd[k]
		_tik[k] = 1.0
	_tclip = cp
	_rate = rate

# ---------------------------------------------------------------------------------------------- smoothing and solve

func _blend(mode: String, s: Dictionary, dt: float) -> void:
	# Joints that no pose names take their rest value.
	for name in PoseMath.FK_JOINTS:
		if name == "sword_l" and not _has_left:
			continue
		if not _tj.has(name):
			_tj[name] = _fill_value(name)
	var w := 1.0 if _first else 1.0 - exp(-_rate * dt)
	for name in PoseMath.FK_JOINTS:
		if name == "sword_l" and not _has_left:
			continue
		var t: Variant = _tj[name]
		var c: Variant = _cur.get(name, t)
		if name == "pelvis_rot":
			var cv: Vector3 = c
			var tv: Vector3 = t
			# Take the same angle as the target within half a turn, so a flip that ends at 360 does not unroll.
			cv = Vector3(cv.x - 360.0 * roundf((cv.x - tv.x) / 360.0), cv.y - 360.0 * roundf((cv.y - tv.y) / 360.0), cv.z - 360.0 * roundf((cv.z - tv.z) / 360.0))
			c = cv
		_cur[name] = PoseMath.lerp_val(c, t, w)
	for name in PoseMath.IK_JOINTS:
		var has_t: bool = _tj.has(name)
		var tw: float = float(_tik.get(name, 1.0)) if has_t else 0.0
		var cw: float = float(_ikw.get(name, 0.0))
		if has_t:
			if cw < 0.002 or not _cur.has(name):
				_cur[name] = _tj[name]
			else:
				_cur[name] = PoseMath.lerp_val(_cur[name], _tj[name], w)
		var nw := lerpf(cw, tw, w)
		if nw < 0.004 and tw == 0.0:
			_ikw.erase(name)
			_cur.erase(name)
		else:
			_ikw[name] = nw
	# whole body spin and lift
	var spinning := mode == "move" or mode == "dodge"
	if spinning:
		_spin = _tspin
	else:
		_spin = wrapf(_spin, -180.0, 180.0) * exp(-16.0 * dt)
	_lift = lerpf(_lift, _tlift, w)
	var cw2 := 1.0 if not _tclip.is_empty() else 0.0
	_pel_w = lerpf(_pel_w, cw2, w)

func _solve(mode: String, s: Dictionary, dt: float) -> void:
	var grounded := bool(s.get("grounded", true))
	var want := 0.0
	if mode == "free" and grounded and _tclip.is_empty():
		want = clampf((float(s.get("speed", 0.0)) - 0.4) / 2.2, 0.0, 1.0)
	_gait = lerpf(_gait, want, 1.0 - exp(-16.0 * dt))
	var hold := 0.0 if not grounded else 1.0 - clampf(_lift / 0.35, 0.0, 1.0)
	if mode == "dead" or mode == "down" or mode == "getup" or not _tclip.is_empty():
		hold = 1.0 if grounded else hold
	if mode == "mounted":
		hold = 0.0
	_ground = lerpf(_ground, hold, 1.0 - exp(-30.0 * dt))
	_opts["ik"] = _ikw
	_opts["lift"] = _lift
	_opts["hold"] = _ground
	_opts["gait"] = _gait
	_opts["phase"] = float(s.get("phase", 0.0))
	_opts["grounded"] = grounded
	if _pel_w > 0.01 and not _tclip.is_empty():
		_opts["pelvis"] = _tclip["pelvis"]
		_opts["pelvis_w"] = _pel_w
	else:
		_opts.erase("pelvis")
	_body.rotation.y = deg_to_rad(_spin)
	var tr: Vector2 = _tclip["travel"] if not _tclip.is_empty() else Vector2.ZERO
	var yaw_c: float = float(_tclip["yaw"]) if not _tclip.is_empty() else 0.0
	if mode == "down" or mode == "dead" or mode == "getup":
		_body.position = Vector3(tr.x, _body.position.y, tr.y)
		_body.rotation.y += deg_to_rad(yaw_c)
	elif mode == "mounted":
		_body.position = Vector3(0.0, 0.0, -0.04)
	else:
		_body.position = Vector3(0, _body.position.y, 0)
	PoseMath.solve(_rig, _cur, _opts)

# ---------------------------------------------------------------------------------------------- weapons, trails, glow

func _place_weapons() -> void:
	var stowed := false
	var sk := {}
	if not _carry.is_empty() and _carry_modes.has(_mode):
		sk = MeshBin.socket(_head, String(_carry.get("socket", "back_mount")))
		stowed = not sk.is_empty()
	for w in _wp:
		var node := w["node"] as MeshInstance3D
		if w.has("states"):
			_pick_state(w)
		if stowed:
			node.transform = _socket_transform(sk, w)
			continue
		var side: String = w["side"]
		var ik_w := float(_ikw.get("grip_" + side, 1.0)) if _cur.has("grip_" + side) else (float(_ikw.get("reach", 0.0)) if (side == "l" and _cur.has("reach") and not _cur.has("grip_r")) else 0.0)
		var xf := PoseMath.weapon_transform(_rig, _cur, side, ik_w)
		# Two-handed shaft lock: keep the shaft passing straight through both closed palms when both hands grip it.
		if side == "r" and _cur.has("reach") and float(_ikw.get("reach", 0.0)) > 0.7 and float(_ikw.get("grip_r", 0.0)) > 0.7:
			var p_r := _rig.g[Rig.HAND_R] * _rig.palm_offset("r")
			var p_l := _rig.g[Rig.HAND_L] * _rig.palm_offset("l")
			var span := p_l - p_r
			if span.length() > 0.12:
				var sgn := -1.0 if float(_cur["reach"]) < 0.0 else 1.0
				var z_dir := span.normalized() * sgn
				var up_ref := xf.basis.y
				if absf(up_ref.dot(z_dir)) > 0.96:
					up_ref = xf.basis.x
				var x_dir := up_ref.cross(z_dir).normalized()
				var y_dir := z_dir.cross(x_dir).normalized()
				xf = Transform3D(Basis(x_dir, y_dir, z_dir), p_r)
		var wl := float(_cur.get("wlen", 1.0))
		if wl < 0.999 or bool(w["mirror"]):
			# wlen: the weapon is shortened along its shaft, from the palm. mirror: the left twin of a dual pair.
			xf = xf * Transform3D(Basis.from_scale(Vector3(-1.0 if bool(w["mirror"]) else 1.0, 1.0, maxf(wl, 0.05))), Vector3.ZERO)
		node.transform = xf

## Weapon with states: the mesh whose value is nearest to the pose scalar `open` (a little hysteresis, so it does not flicker).
func _pick_state(w: Dictionary) -> void:
	var o := float(_cur.get("open", 0.5))
	var best: Dictionary = {}
	var bd := 9.0
	for st in (w["states"] as Array):
		var d := absf(float(st["value"]) - o)
		if String(st["name"]) == String(w["state"]):
			d -= 0.08
		if d < bd:
			bd = d
			best = st
	if String(best["name"]) == String(w["state"]):
		return
	w["state"] = String(best["name"])
	var node := w["node"] as MeshInstance3D
	node.mesh = best["mesh"]
	var mats: Array = best["mats"]
	for i in mats.size():
		node.set_surface_override_material(i, mats[i])
	w["mats"] = mats
	var rl: Dictionary = (w["head"] as Dictionary).get("tier_roles", {})
	var roles: Array = []
	var tint0: Array = []
	for i in mats.size():
		roles.append(String(rl.get((best["mesh"] as ArrayMesh).surface_get_name(i), "none")))
		var t: Variant = (mats[i] as ShaderMaterial).get_shader_parameter("tint")
		tint0.append(t if t is Color else Color.WHITE)
	w["roles"] = roles
	w["tint0"] = tint0
	_apply_tier()
	_collect_weapon_sway()

## Weapon transform (body space) when it rests on a socket {"pos", "dir", "bone"} of the hero mesh: the shaft (+Z) lies along dir, the middle of the weapon is at pos.
func _socket_transform(sk: Dictionary, w: Dictionary) -> Transform3D:
	var bone: String = sk.get("bone", "")
	var bi: int = _rig.id.get(bone, Rig.CHEST)
	var d: Vector3 = (sk["dir"] as Vector3).normalized()
	var up := Vector3.UP if absf(d.y) < 0.95 else Vector3.FORWARD
	var x := up.cross(d).normalized()
	var b := Basis(x, d.cross(x).normalized(), d)
	var head: Dictionary = w["head"]
	var bb: Array = head.get("aabb", [0, 0, 0, 0, 0, 0.5])
	var mid := (float(bb[2]) + float(bb[5])) * 0.5
	if String(_carry.get("anchor", "middle")) == "grip":
		mid = 0.0
	var rest_pos: Vector3 = (sk["pos"] as Vector3) * float(_head.get("socket_unit", 1.0)) - d * mid
	var local: Transform3D = _rig.rest_inv[bi] * Transform3D(b, rest_pos)
	return _rig.g[bi] * local

func _update_trail(dt: float, s: Dictionary) -> void:
	if _wp.is_empty() or not _wp[0].has("trail"):
		return
	var tr: Dictionary = s.get("trail", {})
	var on := bool(tr.get("on", false))
	var style: Variant = tr.get("style", "blade")
	var entry: Dictionary = tr.get("entry", {})
	var si := SwordTrail.style_index(style)
	for w in _wp:
		var node: MeshInstance3D = w["node"]
		var st: SwordTrail = w["trail"]
		var xf := node.global_transform
		var b := xf * (w["base"] as Vector3)
		var t := xf * (w["tip"] as Vector3)
		if on and not _trail_was:
			_trail_start(st, entry, si)
		st.push(b, t, dt, on, style)
	_trail_was = on
	if on and lod < 2:
		var wn: MeshInstance3D = _wp[0]["node"]
		var tipw := wn.global_transform * (_wp[0]["tip"] as Vector3)
		var gi := clampi(si, 0, 2)
		_glow.visible = true
		_glow.global_position = tipw
		_glow.light_color = GLOW_COLORS[gi]
		_glow_e = lerpf(_glow_e, GLOW_ENERGY[gi], 1.0 - exp(-24.0 * dt))
		_glow.light_energy = _glow_e
	elif _glow.visible:
		_glow_e = lerpf(_glow_e, 0.0, 1.0 - exp(-24.0 * dt))
		_glow.light_energy = _glow_e
		if _glow_e < 0.05:
			_glow.visible = false

func _trail_start(st: SwordTrail, entry: Dictionary, si: int) -> void:
	if not entry.is_empty():
		st.apply_entry(entry, palette)
	elif si == 0 and palette.has("fx"):
		var core2: Variant = GameData.color("fx2", palette) if palette.has("fx2") else null
		var cols := SwordTrail.derive(GameData.color("fx", palette), core2)
		st.set_colors(cols["core"], cols["mid"], cols["tail"])
	else:
		st.clear_style()

var _rim_key := 0                         # 0 = no rim, else 1 + team of the player body

func _materials_fx(s: Dictionary) -> void:
	var fl := float(s.get("flash", 0.0))
	var glow := Vector4.ZERO
	var ag := float(s.get("armor_glow", 0.0))
	if ag > 0.01:
		glow = Vector4(1.0, 0.72, 0.25, 0.5 * ag)
	var sts: Dictionary = s.get("statuses", {})
	if not sts.is_empty():
		for k in STATUS_GLOW:
			if sts.has(k):
				var c: Color = STATUS_GLOW[k]
				if c.a > glow.w:
					glow = Vector4(c.r, c.g, c.b, c.a)
	var rage := int(s.get("rage", 0))
	if rage > 0 and glow.w < 0.10 * rage:
		glow = Vector4(0.95, 0.12, 0.05, 0.10 * rage)
	if bool(s.get("musou", false)) and glow.w < 0.22:
		glow = Vector4(1.0, 0.72, 0.28, 0.22)
	var tele := float(s.get("tele", 0.0))
	var wglow := Vector4(1.0, 0.85, 0.6, 1.2 * tele) if tele > 0.01 else glow
	var rim_key := (1 + int(s.get("team", 0))) if bool(s.get("player", false)) else 0
	if rim_key != _rim_key:
		_rim_key = rim_key
		var rim := Vector4.ZERO
		if rim_key > 0:
			var tc := Profile.team_color(rim_key - 1)
			rim = Vector4(tc.r, tc.g, tc.b, RIM_STRENGTH)
		for m in _mats:
			m.set_shader_parameter("rim_col", rim)
	if absf(fl - _flash) > 0.004:
		_flash = fl
		for m in _mats:
			m.set_shader_parameter("flash", fl)
	if not glow.is_equal_approx(_fx_glow):
		_fx_glow = glow
		for m in _mats:
			m.set_shader_parameter("fx_glow", glow)
	for w in _wp:
		var cur: Vector4 = w.get("glow", Vector4.ZERO)
		if not cur.is_equal_approx(wglow):
			w["glow"] = wglow
			for m in (w["mats"] as Array):
				(m as ShaderMaterial).set_shader_parameter("fx_glow", wglow)

# ---------------------------------------------------------------------------------------------- cloth

func _bone_world(i: int) -> Transform3D:
	return _body.global_transform * _rig.g[i]

func _update_cloth(dt: float) -> void:
	if lod >= 3:
		return
	if not _sway.is_empty() or not _sway_w.is_empty():
		var vel := (global_position - _last_pos) / maxf(dt, 0.004)
		_last_pos = global_position
		_lagv += ((vel.limit_length(8.0) - _lag) * 70.0 - _lagv * 8.0) * minf(dt, 0.03)
		_lag += _lagv * minf(dt, 0.03)
		for m in _sway:
			m.set_shader_parameter("lag", _lag)
		for m in _sway_w:
			m.set_shader_parameter("lag", _lag)
	if _cl.is_empty():
		return
	var any := false
	var any_due := false
	var need_caps := false
	for ent in _cl:
		var sm: ClothSim = ent["sim"]
		var d := sm.visible and sm.due(dt)
		ent["due"] = d
		any_due = any_due or d
		need_caps = need_caps or d or (sm.visible and sm.interp)
		if sm.visible and not d and not sm.interp:
			sm.skip(dt)       # time passes, the solver runs at its own rate
		any = any or d or (sm.visible and sm.interp)
	if not any:
		return
	var wind := World.wind()
	if global_position.distance_to(_last_gpos) > 1.4:
		for ent in _cl:
			var sm_jump: ClothSim = ent["sim"]
			if is_instance_valid(sm_jump):
				sm_jump.reset()
		_last_gpos = global_position
	var vel2 := (global_position - _last_gpos) / maxf(dt, 0.004)
	_last_gpos = global_position
	var core: Array = _NO_CAPS
	var legs: Array = _NO_CAPS
	var cape_legs: Array = _NO_CAPS
	if need_caps:
		core = _capsules()
		if lod == 0:
			legs = _leg_capsules(0.0, 0.0)
		if lod <= 1:
			cape_legs = _leg_capsules(CAPE_PAD[0], CAPE_PAD[1])
	var xf_body := _body.global_transform
	for ent in _cl:
		var sim: ClothSim = ent["sim"]
		if not sim.visible or not (sim.interp or bool(ent["due"])):
			continue
		var local: PackedVector3Array = ent["local"]
		var xf: Transform3D
		var space: String = ent["space"]
		var pins := PackedVector3Array()
		if space == "body":
			xf = xf_body * _rig.g[int(ent["bone"])]
			for p in local:
				pins.append(xf * p)
		else:
			var wn: MeshInstance3D = _wp[int(space.substr(1))]["node"]
			xf = wn.global_transform
			if local.size() == 1:
				var off := xf.basis.x.normalized() * 0.006 * _csc
				pins = PackedVector3Array([xf * local[0] + off, xf * local[0] - off])
			else:
				for p in local:
					pins.append(xf * p)
		var kind: String = ent["kind"]
		if bool(ent["gpu"]):
			(sim.material_override as ShaderMaterial).set_shader_parameter("flow", (wind - vel2).length())
		var use_caps: Array = core
		if kind == "ribbon" or kind == "tassel":
			use_caps = _NO_CAPS
		elif kind == "skirt_panel" and lod == 0:
			use_caps = core + legs
		elif kind == "cape":
			use_caps = core + cape_legs
		sim.step(dt, pins, use_caps, wind * float(ent["wind_k"]))

const _NO_CAPS := []

## The three body capsules that push the cloth away (hero.gd _cloth): torso, shoulders, pelvis down to the knees.
func _capsules() -> Array:
	var k := _csc
	var chest := _bone_world(Rig.CHEST)
	var pel := _bone_world(Rig.PELVIS)
	var knees := (_bone_world(Rig.LL_L).origin + _bone_world(Rig.LL_R).origin) * 0.5
	return [[pel.origin + pel.basis.y * 0.02 * k, chest * Vector3(0, 0.06, 0), 0.240 * k], [chest * Vector3(-0.17, 0.08, 0), chest * Vector3(0.17, 0.08, 0), 0.125 * k],
		[pel.origin - pel.basis.y * 0.02 * k, pel.origin.lerp(knees, 0.80), 0.325 * k]]

## Thigh and shin capsules. The cape gets them padded (CAPE_PAD): its points are a coarse grid, a leg may stand between two of them.
func _leg_capsules(pad_thigh: float, pad_shin: float) -> Array:
	var k := _csc
	var caps: Array = []
	for sd in [[Rig.UL_L, Rig.LL_L, Rig.FOOT_L], [Rig.UL_R, Rig.LL_R, Rig.FOOT_R]]:
		caps.append([_bone_world(sd[0]).origin, _bone_world(sd[1]).origin, (0.17 + pad_thigh) * k])
		caps.append([_bone_world(sd[1]).origin, _bone_world(sd[2]).origin, (0.10 + pad_shin) * k])
	return caps

# ---------------------------------------------------------------------------------------------- engine view dictionary

var _s := {"mode": "free", "t": 0.0, "dur": 0.0, "speed": 0.0, "run_speed": 6.6, "phase": 0.0, "vy": 0.0, "grounded": true, "move_id": "", "move_t": 0.0,
	"react": Vector2(0, 1), "react_side": 1.0, "kind": "", "block_t": 0.0, "dodge_dir": Vector3(0, 0, 1), "trail": {}, "flash": 0.0, "statuses": {},
	"armor_glow": 0.0, "tele": 0.0, "fade": 1.0, "win": false, "rage": 0, "musou": false, "player": false, "team": 0, "mounted": false, "saddle_y": 1.56}
var _pmode := ""
var _scripted_t := 0.0

## Called by Fighter every frame (the view dictionary of Fighter._update_view). It is turned into the state dictionary of tick().
func pose(v: Dictionary, dt: float) -> void:
	var t0 := Time.get_ticks_usec()
	var s := _s
	var mode := String(v.get("mode", "free"))
	if mode != _pmode:
		_pmode = mode
		_scripted_t = 0.0
	_scripted_t += dt
	s["mode"] = mode
	s["dur"] = 0.0
	s["t"] = 0.0
	s["kind"] = ""
	match mode:
		"move":
			s["move_id"] = String(v.get("move", ""))
			s["move_t"] = float(v.get("t", 0.0))
			s["t"] = float(v.get("t", 0.0))
		"react", "launch":
			s["t"] = maxf(float(v.get("react", 0.0)), 0.0)
		"stun":
			s["t"] = maxf(float(v.get("react", 0.0)), 0.0)
			s["kind"] = String(v.get("react_kind", "stun"))
		"dodge":
			s["t"] = maxf(float(v.get("dodge", 0.0)), 0.0)
			s["dur"] = float(v.get("dodge_dur", 0.42))
		"down":
			s["t"] = maxf(float(v.get("down", 0.0)), 0.0)
		"getup":
			s["t"] = maxf(float(v.get("getup", 0.0)), 0.0)
			s["dur"] = 0.5
		"dead":
			s["t"] = float(v.get("dead_t", 0.0))
		"win", "intro":
			s["t"] = _scripted_t
	s["speed"] = float(v.get("speed", 0.0))
	s["run_speed"] = _run_speed
	s["phase"] = float(v.get("phase", 0.0))
	s["vy"] = float(v.get("vy", 0.0))
	s["grounded"] = bool(v.get("grounded", true))
	s["react"] = v.get("react_dir", Vector2(0, 1))
	s["react_side"] = float(v.get("react_side", 1.0))
	s["block_t"] = float(v.get("block", 0.0))
	s["dodge_dir"] = v.get("dodge_dir", Vector3(0, 0, 1))
	s["trail"] = v.get("trail_info", {})
	s["flash"] = float(v.get("flash", 0.0))
	s["statuses"] = v.get("statuses", {})
	s["armor_glow"] = float(v.get("armor_glow", 0.0))
	s["tele"] = float(v.get("tele", 0.0))
	s["fade"] = float(v.get("fade", 1.0))
	s["win"] = bool(v.get("win", false))
	s["rage"] = int(v.get("rage", 0))
	s["musou"] = bool(v.get("musou", false))
	s["player"] = bool(v.get("player", false))
	s["team"] = int(v.get("team", 0))
	s["mounted"] = bool(v.get("mounted", false))
	s["saddle_y"] = float(v.get("saddle_y", 1.56))
	_lap("view", t0)
	tick(dt, s)

# ---------------------------------------------------------------------------------------------- queries

## World position of the tip of the (right hand) weapon, its base (the blade root), the right hand and the chest.
func tip() -> Vector3:
	if _wp.is_empty():
		return chest()
	var w: Dictionary = _wp[0]
	return (w["node"] as MeshInstance3D).global_transform * (w["tip"] as Vector3)

func base() -> Vector3:
	if _wp.is_empty():
		return chest()
	var w: Dictionary = _wp[0]
	return (w["node"] as MeshInstance3D).global_transform * (w["base"] as Vector3)

func hand() -> Vector3:
	if _rig == null:
		return global_position + Vector3(0, 1.1, 0)
	return _bone_world(Rig.HAND_R if stance != "bow" else Rig.HAND_L).origin

func chest() -> Vector3:
	if _rig == null:
		return global_position + Vector3(0, 1.25, 0)
	return _bone_world(Rig.CHEST).origin

## World position of the tip / base of weapon i (0 = main weapon, 1 = the second one of a dual pair).
func weapon_tip(i: int = 0) -> Vector3:
	if i >= _wp.size():
		return tip()
	var w: Dictionary = _wp[i]
	return (w["node"] as MeshInstance3D).global_transform * (w["tip"] as Vector3)

func weapon_base(i: int = 0) -> Vector3:
	if i >= _wp.size():
		return base()
	var w: Dictionary = _wp[i]
	return (w["node"] as MeshInstance3D).global_transform * (w["base"] as Vector3)

## World position of a hand: side "r" or "l".
func hand_pos(side: String = "r") -> Vector3:
	if _rig == null:
		return global_position + Vector3(0, 1.1, 0)
	return _bone_world(Rig.HAND_L if side == "l" else Rig.HAND_R).origin

## A static copy of the body in its present pose, for the afterimage effect (skinned on the CPU, so it is kept for the frame and given back
## when asked again). Null when the skeleton is not registered with the renderer (not in the tree, headless) or there is no mesh.
func fx_ghost_mesh() -> Mesh:
	if _mi == null or not _built or not _mi.is_inside_tree() or _mi.skin == null:
		return null
	if DisplayServer.get_name() == "headless" or RenderingServer.get_current_rendering_driver_name() == "dummy" or _mi.get_node_or_null(_mi.skeleton) == null:
		return null
	var fr := Engine.get_process_frames()
	if fr != _ghost_frame:
		_ghost_frame = fr
		_ghost = _mi.bake_mesh_from_current_skeleton_pose()
	return _ghost

## SwordTrail nodes: [0] right hand weapon, [1] left hand weapon (docs/FX_CATALOG.md).
func fx_trails() -> Array:
	return _trails

## World position of a bone by name (head, hand_l, foot_r ...). Falls back to the chest.
func bone_pos(bname: String) -> Vector3:
	if _rig == null or not _rig.id.has(bname):
		return chest()
	return _bone_world(int(_rig.id[bname])).origin

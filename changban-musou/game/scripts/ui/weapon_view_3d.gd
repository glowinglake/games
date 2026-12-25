class_name WeaponView3D
extends SubViewportContainer
## Live 3D view of one weapon for WeaponScreen. The mesh assets/weapons/<hero id> (and <hero id>_l for a pair) floats over a soft floor
## glow, rolls slowly about its shaft and sways a little. The tier sets the tint of the blade, the metal look, the glow of the inlays,
## a halo, a rim light and drifting light motes (tier 3 is the richest). The camera distance is fitted to the bounds of the mesh, so a
## 4 m polearm and a 0.3 m claw both fill the view. Materials come from MeshBin and the tier is applied like FighterBody._apply_tier.
## Nothing here throws: show_weapon() returns false and sets last_error when the data, the mesh or the 3D classes are missing.
## The screen loads this script by its path and keeps its drawn medallion when the view fails.

const WEAPON_DIR := "res://assets/weapons/"
const FOV := 26.0                      # vertical field of view in degrees
const FILL := 0.88                     # share of the view that the weapon may fill (before the correction for the sway)
const SWAY := 0.26                     # the weapon swings this far (radians) about the vertical axis, to and fro
const ELEV := 0.21                     # camera height above the floor plane, radians
const ROLL := 0.55                     # radians per second about the shaft
const TILTS := [0.17, 0.28, 0.39, 0.5] # slopes of the shaft that the fit may choose, radians
const MOTES := [0, 8, 18, 34]          # light motes for each tier
const DIM_FLOOR := 0.28                # tint left on a fully dimmed (locked) weapon

## Why the last show_weapon() failed. The screen prints it once as a warning.
var last_error := ""
## Folder of the weapon meshes. Tests point it at an empty folder to check the fallback.
var weapon_dir := WEAPON_DIR

var _vp: SubViewport = null
var _cam: Camera3D = null
var _rig: Node3D = null                # sways and bobs; holds the slots
var _rim: OmniLight3D = null
var _halo: MeshInstance3D = null
var _floor: MeshInstance3D = null
var _motes: GPUParticles3D = null
var _mote_mat: ParticleProcessMaterial = null
var _mote_quad: QuadMesh = null
var _slots: Array[Node3D] = []
var _spins: Array[Node3D] = []
var _items: Array[Dictionary] = []     # per weapon: node, path, head, mats, roles, tint0, metal0, rough0, key, len, zc, rad, mirror
var _tilts: Array[float] = []
var _id := ""
var _weapon := {}
var _tier := 0
var _dim := 0.0                        # wanted dimming 0..1 (a locked tier)
var _dim_now := 0.0                    # the dimming on show, it follows _dim smoothly
var _flash := 0.0
var _t := 0.0
var _need := 1.0                       # visible height in metres that the camera shows at the weapon
var _box := Vector2.ONE                # width and height of everything on show, metres
var _depth := 0.1
var _fit_size := Vector2.ZERO
static var _dot: Texture2D = null

func _init() -> void:
	stretch = true
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	focus_mode = Control.FOCUS_NONE

## Shows the weapon of this hero at this tier. Returns false (and sets last_error) when it cannot.
func show_weapon(hero_id: String, tier: int) -> bool:
	last_error = ""
	if _id == hero_id and not _items.is_empty():
		set_tier(tier)
		return true
	_clear()
	var hero := GameData.hero(hero_id)
	var weapon := GameData.weapon(String(hero.get("weapon", hero_id)))
	if weapon.is_empty():
		weapon = GameData.weapon(hero_id)
	if weapon.is_empty():
		last_error = "no weapon data for " + hero_id
		return false
	var path := weapon_dir + String(weapon.get("id", hero.get("weapon", hero_id)))
	if not _has_mesh(path):
		path = weapon_dir + hero_id
	if not _has_mesh(path):
		last_error = "no weapon mesh for " + hero_id
		return false
	if not ClassDB.class_exists("GPUParticles3D") or not ClassDB.class_exists("ParticleProcessMaterial"):
		last_error = "this engine cannot draw the 3D view"
		return false
	_weapon = weapon
	_tier = clampi(tier, 0, 3)
	_ensure_scene()
	var main := _make_item(path, false)
	if main.is_empty():
		last_error = "the weapon mesh of %s is broken" % hero_id
		_clear()
		return false
	_items.append(main)
	if bool(weapon.get("dual", false)):
		var lp := path + "_l"
		var left := _make_item(lp if _has_mesh(lp) else path, not _has_mesh(lp))
		if not left.is_empty():
			_items.append(left)
	for it in _items:
		var slot := Node3D.new()
		var spin := Node3D.new()
		_rig.add_child(slot)
		slot.add_child(spin)
		spin.add_child(it["node"] as Node3D)
		_slots.append(slot)
		_spins.append(spin)
	_id = hero_id
	_flash = 0.0
	_t = 0.0
	_dim_now = _dim
	_refit()
	_paint_tier()
	set_process(true)
	return true

## Changes the tier at once: new tint, glow and motes, and a short flash.
func set_tier(tier: int) -> void:
	var t := clampi(tier, 0, 3)
	if t == _tier:
		return
	_tier = t
	_flash = 1.0
	if _items.is_empty():
		return
	for it in _items:
		_build_mesh(it)
	_paint_tier()

## 0 = full light, 1 = dark. A locked tier is dimmed. The change is smooth.
func set_dim(amount: float) -> void:
	_dim = clampf(amount, 0.0, 1.0)

## Frees the 3D content and the node itself. The screen calls it when it closes or opens another hero.
func free_view() -> void:
	_clear()
	set_process(false)
	if get_parent() != null:
		get_parent().remove_child(self)
	queue_free()

# ---------------------------------------------------------------- scene

static func _has_mesh(path: String) -> bool:
	return FileAccess.file_exists(path + ".bin") and FileAccess.file_exists(path + ".json")

static func _soft_dot() -> Texture2D:
	if _dot == null:
		var g := Gradient.new()
		g.colors = PackedColorArray([Color(1, 1, 1, 1), Color(1, 1, 1, 0.3), Color(1, 1, 1, 0)])
		g.offsets = PackedFloat32Array([0.0, 0.45, 1.0])
		var tx := GradientTexture2D.new()
		tx.gradient = g
		tx.fill = GradientTexture2D.FILL_RADIAL
		tx.fill_from = Vector2(0.5, 0.5)
		tx.fill_to = Vector2(0.5, 0.0)
		_dot = tx
	return _dot

## The sprite material of the halo, the floor glow and the motes: soft dot, no light, alpha.
static func _sprite_mat(vertex_color: bool) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	m.albedo_texture = _soft_dot()
	m.vertex_color_use_as_albedo = vertex_color
	if vertex_color:
		m.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
		m.billboard_keep_scale = true
	return m

func _glow_quad(flat: bool) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var q := QuadMesh.new()
	q.size = Vector2.ONE
	if flat:
		q.orientation = PlaneMesh.FACE_Y
	mi.mesh = q
	mi.material_override = _sprite_mat(false)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_vp.add_child(mi)
	return mi

func _ensure_scene() -> void:
	if _vp != null:
		return
	_vp = SubViewport.new()
	_vp.own_world_3d = true
	_vp.transparent_bg = true
	_vp.msaa_3d = Viewport.MSAA_4X
	_vp.handle_input_locally = false
	_vp.render_target_update_mode = SubViewport.UPDATE_WHEN_PARENT_VISIBLE
	_vp.size = Vector2i(maxi(int(size.x), 2), maxi(int(size.y), 2))
	add_child(_vp)
	var env := Environment.new()
	env.background_mode = Environment.BG_CLEAR_COLOR
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.55, 0.52, 0.6)
	env.ambient_light_energy = 0.5
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	var sky := Sky.new()
	var sm := ProceduralSkyMaterial.new()
	sm.sky_top_color = Color(0.42, 0.5, 0.65)
	sm.sky_horizon_color = Color(0.85, 0.74, 0.6)
	sm.ground_horizon_color = Color(0.55, 0.45, 0.36)
	sm.ground_bottom_color = Color(0.12, 0.09, 0.07)
	sky.sky_material = sm
	sky.radiance_size = Sky.RADIANCE_SIZE_64
	env.sky = sky
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	_cam = Camera3D.new()
	_cam.fov = FOV
	_cam.environment = env
	_vp.add_child(_cam)
	var key := DirectionalLight3D.new()
	key.light_color = Color(1.0, 0.93, 0.82)
	key.light_energy = 1.7
	key.rotation_degrees = Vector3(-34.0, 28.0, 0.0)
	_vp.add_child(key)
	var fill := DirectionalLight3D.new()
	fill.light_color = Color(0.6, 0.7, 1.0)
	fill.light_energy = 0.45
	fill.rotation_degrees = Vector3(-10.0, -62.0, 0.0)
	_vp.add_child(fill)
	_rim = OmniLight3D.new()
	_vp.add_child(_rim)
	_halo = _glow_quad(false)
	_floor = _glow_quad(true)
	_rig = Node3D.new()
	_vp.add_child(_rig)
	_mote_mat = ParticleProcessMaterial.new()
	_mote_mat.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	_mote_mat.direction = Vector3(0.0, 1.0, 0.0)
	_mote_mat.spread = 50.0
	_mote_mat.gravity = Vector3.ZERO
	_mote_mat.scale_min = 0.5
	_mote_mat.scale_max = 1.5
	var fade := Gradient.new()
	fade.colors = PackedColorArray([Color(1, 1, 1, 0), Color(1, 1, 1, 1), Color(1, 1, 1, 1), Color(1, 1, 1, 0)])
	fade.offsets = PackedFloat32Array([0.0, 0.25, 0.75, 1.0])
	var ramp := GradientTexture1D.new()
	ramp.gradient = fade
	_mote_mat.color_ramp = ramp
	_mote_quad = QuadMesh.new()
	_mote_quad.material = _sprite_mat(true)
	_motes = GPUParticles3D.new()
	_motes.process_material = _mote_mat
	_motes.draw_pass_1 = _mote_quad
	_motes.lifetime = 5.0
	_motes.preprocess = 5.0
	_motes.fixed_fps = 30
	_motes.local_coords = true
	_motes.emitting = false
	_vp.add_child(_motes)

func _clear() -> void:
	for s in _slots:
		if is_instance_valid(s):
			s.queue_free()
	_slots.clear()
	_spins.clear()
	_items.clear()
	_tilts.clear()
	_id = ""
	if _motes != null:
		_motes.emitting = false
	set_process(false)

# ---------------------------------------------------------------- weapon meshes and materials

## One weapon: node, materials and the numbers of its bounds. {} when the mesh is missing or broken.
func _make_item(path: String, mirror: bool) -> Dictionary:
	var head := MeshBin.header(path)
	var bb: Array = head.get("aabb", [])
	if bb.size() < 6:
		return {}
	var ex := maxf(absf(float(bb[0])), absf(float(bb[3])))
	var ey := maxf(absf(float(bb[1])), absf(float(bb[4])))
	var it := {"path": path, "head": head, "node": MeshInstance3D.new(), "mirror": mirror, "key": "", "mats": [], "roles": [], "tint0": [],
		"metal0": [], "rough0": [], "len": float(bb[5]) - float(bb[2]), "zc": (float(bb[2]) + float(bb[5])) * 0.5, "rad": sqrt(ex * ex + ey * ey)}
	if not _build_mesh(it):
		(it["node"] as Node).free()
		return {}
	var node := it["node"] as MeshInstance3D
	node.position = Vector3(0.0, 0.0, -float(it["zc"]))
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	if mirror:
		node.scale = Vector3(-1.0, 1.0, 1.0)
	return it

## Gives the node the mesh for the tier (surfaces of tier_min that are not yet earned are left out) and fresh materials.
func _build_mesh(it: Dictionary) -> bool:
	var path := String(it["path"])
	var head: Dictionary = it["head"]
	var full := MeshBin.load_mesh(path)
	if not MeshBin.is_real(full):
		return false
	var tmin: Dictionary = head.get("tier_min", {})
	var key := ""
	for i in full.get_surface_count():
		var sn := full.surface_get_name(i)
		if not (tmin.has(sn) and _tier < int(tmin[sn])):
			key += sn + ","
	if key == String(it["key"]):
		return true
	it["key"] = key
	var mesh := full
	if not tmin.is_empty():
		mesh = ArrayMesh.new()
		for i in full.get_surface_count():
			var sn2 := full.surface_get_name(i)
			if tmin.has(sn2) and _tier < int(tmin[sn2]):
				continue
			mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, full.surface_get_arrays(i))
			mesh.surface_set_name(mesh.get_surface_count() - 1, sn2)
	var node := it["node"] as MeshInstance3D
	node.mesh = mesh
	var mats := MeshBin.materials(path, mesh)
	var rl: Dictionary = head.get("tier_roles", {})
	var roles: Array = []
	var tint0: Array = []
	var metal0: Array = []
	var rough0: Array = []
	for i in mats.size():
		node.set_surface_override_material(i, mats[i])
		roles.append(String(rl.get(mesh.surface_get_name(i), "none")))
		var tv: Variant = mats[i].get_shader_parameter("tint")
		tint0.append(tv if tv is Color else Color.WHITE)
		var mv: Variant = mats[i].get_shader_parameter("metal_mul")
		metal0.append(float(mv) if mv != null else 1.0)
		var rv: Variant = mats[i].get_shader_parameter("rough_mul")
		rough0.append(float(rv) if rv != null else 1.0)
	it["mats"] = mats
	it["roles"] = roles
	it["tint0"] = tint0
	it["metal0"] = metal0
	it["rough0"] = rough0
	return true

func _tier_data() -> Dictionary:
	var tiers: Array = _weapon.get("tiers", [])
	if tiers.is_empty():
		return {}
	var td: Variant = tiers[mini(_tier, tiers.size() - 1)]
	return td as Dictionary if td is Dictionary else {}

func _tint() -> Color:
	return GameData.color(String(_tier_data().get("tint", "#c8d0dc")))

func _glow() -> float:
	return clampf(float(_tier_data().get("glow", 0.0)), 0.0, 1.5)

## Tier tint on the blade roles, tier glow on the glow roles (as FighterBody._apply_tier), a metal look that grows with the tier, a soft
## tint over the whole weapon, the dimming of a locked tier and the flash. Lights, halo, floor glow and motes follow the same numbers.
func _paint_tier() -> void:
	var tc := _tint()
	var glow := _glow()
	var lit := 1.0 - _dim_now
	var k := float(_tier) / 3.0
	var tmax := maxf(tc.r, maxf(tc.g, maxf(tc.b, 0.001)))
	var veil := lerpf(1.0, DIM_FLOOR, _dim_now)
	var fx := Vector4(tc.r, tc.g, tc.b, (0.03 + 0.30 * glow) * lit + 0.9 * _flash)
	for it in _items:
		var mats: Array = it["mats"]
		var roles: Array = it["roles"]
		var tint0: Array = it["tint0"]
		for i in mats.size():
			var m: ShaderMaterial = mats[i]
			var base: Color = tint0[i]
			var bmax := maxf(base.r, maxf(base.g, maxf(base.b, 0.001)))
			var col := base
			match String(roles[i]):
				"tint":
					col = Color(tc.r / tmax * bmax, tc.g / tmax * bmax, tc.b / tmax * bmax, 1.0)
					m.set_shader_parameter("metal_mul", float((it["metal0"] as Array)[i]) * (0.8 + 0.4 * k))
					m.set_shader_parameter("rough_mul", float((it["rough0"] as Array)[i]) * (1.3 - 0.5 * k))
				"glow":
					col = Color(tc.r, tc.g, tc.b, 1.0)
					m.set_shader_parameter("emission", Vector4(tc.r, tc.g, tc.b, glow * 3.0 * lit))
			m.set_shader_parameter("tint", Color(col.r * veil, col.g * veil, col.b * veil, 1.0))
			m.set_shader_parameter("fx_glow", fx)
	_rim.light_color = tc.lightened(0.35)
	_rim.light_energy = (1.5 + 4.0 * glow) * lit * (1.0 + 2.0 * _flash) * _need
	var halo := _halo.material_override as StandardMaterial3D
	halo.albedo_color = Color(tc.r, tc.g, tc.b, (0.04 + 0.34 * glow + 0.3 * _flash) * lit)
	var flo := _floor.material_override as StandardMaterial3D
	flo.albedo_color = Color(tc.r, tc.g, tc.b, (0.10 + 0.55 * glow + 0.3 * _flash) * lit)
	_mote_mat.color = Color(tc.r * 0.5 + 0.5, tc.g * 0.5 + 0.5, tc.b * 0.5 + 0.5, 0.9)
	var n: int = MOTES[_tier] if _dim_now < 0.5 else 0
	if _motes.amount != maxi(n, 1):
		_motes.amount = maxi(n, 1)
	_motes.emitting = n > 0

# ---------------------------------------------------------------- framing

## Visible height (metres) that a box of w x h needs at this view shape.
static func _need_for(w: float, h: float, asp: float) -> float:
	return maxf(h, w / asp) / FILL

## Sets the slope of every shaft, the place of every slot, the camera and the light distances from the bounds of the meshes and the shape of
## the view. A bound of a rolling shaft is a circle about it (the largest x and y of the box), so no roll angle can leave the view.
func _refit() -> void:
	_fit_size = size
	var vp_p := _vp.get_parent()
	if not (vp_p is SubViewportContainer and (vp_p as SubViewportContainer).stretch):
		_vp.size = Vector2i(maxi(int(size.x), 2), maxi(int(size.y), 2))
	var asp := maxf(size.x, 8.0) / maxf(size.y, 8.0)
	var len_w := 0.0
	var rad := 0.0
	for it in _items:
		len_w = maxf(len_w, float(it["len"]))
		rad = maxf(rad, float(it["rad"]))
	var n := _items.size()
	var fn := float(maxi(n, 1))
	var offs: Array[float] = []
	_tilts.clear()
	if n > 1 and len_w >= 0.6:
		# crossed: one shaft up, one down, both about the same centre
		var th := 0.34
		_tilts.append(th)
		_tilts.append(-th)
		offs.append(0.0)
		offs.append(0.0)
		_box = Vector2(len_w * cos(th) + 2.0 * rad, len_w * sin(th) + 2.0 * rad)
	else:
		var best := 1.0e9
		for th in TILTS:
			best = minf(best, _need_for(len_w * cos(float(th)) + 2.0 * rad, len_w * sin(float(th)) + 2.0 * rad, asp / fn))
		var pick := float(TILTS[0])
		for th in TILTS:
			var w1 := len_w * cos(float(th)) + 2.0 * rad
			if _need_for(w1, len_w * sin(float(th)) + 2.0 * rad, asp / fn) <= best * 1.12:
				pick = float(th)
		var wi := len_w * cos(pick) + 2.0 * rad
		for k in n:
			_tilts.append(pick)
			offs.append((float(k) - float(n - 1) * 0.5) * (wi + 0.04 * maxf(len_w, 0.3)))
		_box = Vector2(wi * n + 0.04 * maxf(len_w, 0.3) * (n - 1), len_w * sin(pick) + 2.0 * rad)
	_depth = rad
	# The end that swings toward the camera comes closer and looks bigger: make room for that.
	var need0 := _need_for(_box.x, _box.y, asp)
	var d0 := need0 / (2.0 * tan(deg_to_rad(FOV) * 0.5)) + _depth
	_need = need0 / maxf(1.0 - (0.5 * _box.x * sin(SWAY) + _depth) / d0, 0.5)
	for k in _slots.size():
		_slots[k].basis = Basis(Vector3.BACK, _tilts[k]) * Basis(Vector3.UP, PI * 0.5)
		_slots[k].position = Vector3(offs[k], 0.0, 0.0)
	var d := _need / (2.0 * tan(deg_to_rad(FOV) * 0.5)) + _depth
	var cp := Vector3(0.0, d * sin(ELEV), d * cos(ELEV))
	_cam.look_at_from_position(cp, Vector3.ZERO, Vector3.UP)     # its parent is the SubViewport, so no tree is needed
	_rim.omni_range = 5.0 * _need
	_rim.position = Vector3(-1.1 * _need, 0.8 * _need, -0.9 * _need)
	_halo.scale = Vector3(_box.x * 0.8 + 0.5 * _need, _box.y * 1.5 + 0.7 * _need, 1.0)
	_halo.position = Vector3(0.0, 0.0, -_depth - 0.1 * _need)
	_floor.scale = Vector3(_box.x * 1.1 + 0.4 * _need, 1.0, _box.x * 0.5 + 0.3 * _need)
	_floor.position = Vector3(0.0, -0.5 * _box.y - 0.06 * _need, 0.0)
	_mote_quad.size = Vector2.ONE * 0.03 * _need
	_mote_mat.emission_box_extents = Vector3(_box.x * 0.5, _box.y * 0.5 + 0.1 * _need, _depth + 0.05)
	_mote_mat.initial_velocity_min = 0.03 * _need
	_mote_mat.initial_velocity_max = 0.09 * _need
	_motes.visibility_aabb = AABB(Vector3(-_box.x, -_need, -_need), Vector3(2.0 * _box.x, 2.0 * _need, 2.0 * _need))

# ---------------------------------------------------------------- frame

func _process(dt: float) -> void:
	if _items.is_empty() or _cam == null:
		return
	var step := minf(dt, 0.05)
	_t += step
	if size != _fit_size:
		_refit()
		_paint_tier()
	for k in _spins.size():
		_spins[k].rotation.z = ROLL * _t * (1.0 if k == 0 else -1.0)
	_rig.rotation.y = SWAY * sin(_t * 0.6)
	_rig.position.y = 0.014 * _need * sin(_t * 1.1)
	var a := _t * 0.5
	_rim.position = Vector3(-1.1 * _need * cos(a), 0.8 * _need, -0.9 * _need * (0.7 + 0.3 * sin(a)))
	var changed := false
	if absf(_dim - _dim_now) > 0.002:
		_dim_now = lerpf(_dim_now, _dim, minf(step * 9.0, 1.0))
		changed = true
	elif _dim_now != _dim:
		_dim_now = _dim
		changed = true
	if _flash > 0.0:
		_flash = maxf(0.0, _flash - step * 3.2)
		changed = true
	if changed:
		_paint_tier()

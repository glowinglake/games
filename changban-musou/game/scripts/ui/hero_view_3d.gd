class_name HeroView3D
extends SubViewportContainer
## Live 3D view of one hero for HeroScreen: the FighterBody of the hero (hero, weapon, tier) stands on a bronze disc, lit by a warm key light
## and a rim light in the kingdom color, and turns slowly in its idle stand. HeroScreen builds this node only when the player switches the
## view to 3D, and frees it when the view goes off or the screen closes (the SubViewport and its own World3D go with it).
## The body is driven like Fighter drives it: setup(hero, weapon, tier) once, add it to the tree (it is a child at the origin, facing +Z at
## yaw 0), then every frame pose(v, dt) with ONE persistent view dictionary: mode "free", speed 0, feet on the ground and a gait phase that
## advances at the idle rate of Fighter (2.2 rad/s), so that the body breathes. The pivot node turns, as Fighter.rotation.y would.
## Nothing here can throw: show_hero() returns false and sets last_error when the body class or the data is missing. The screen keeps the picture then.
## The body class is loaded from its path, so a missing or broken fighter_body.gd cannot break this script or the screen.
## The body is built when the focus has rested for BUILD_DELAY, so that holding an arrow key over the roster does not build 30 bodies.

const BODY_PATH := "res://scripts/battle/fighter_body.gd"
const TURN_SPEED := 0.45
const FOV := 30.0                  # vertical field of view in degrees
const FILL := 0.92                 # share of the view height that the hero may fill
const BODY_M := 1.82               # height in metres of a hero whose data says height 1.0
const BUILD_DELAY := 0.12
const IDLE_RATE := 2.2             # gait phase speed of Fighter when it stands still

## Why the last show_hero() failed. The screen prints it once as a warning.
var last_error := ""
## Path of the body script. Tests point it at a missing file to check the fallback.
var body_path := BODY_PATH

var _vp: SubViewport = null
var _cam: Camera3D = null
var _pivot: Node3D = null
var _body: Node3D = null
var _pend: Node3D = null           # a body object that waits for setup() (the focus may still move on)
var _rim: OmniLight3D = null
var _ring_mat: StandardMaterial3D = null
var _view := {"mode": "free", "speed": 0.0, "grounded": true, "phase": 0.0, "player": false, "team": 0}
var _hero := {}
var _weapon := {}
var _hero_id := ""
var _tier := -1
var _wait := 0.0
var _age := 0
var _fit_size := Vector2.ZERO
var _yaw := 0.4
var _phase := 0.0

func _init() -> void:
	stretch = true
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	focus_mode = Control.FOCUS_NONE
	_build_scene()

func _build_scene() -> void:
	_vp = SubViewport.new()
	_vp.own_world_3d = true
	_vp.transparent_bg = true
	_vp.msaa_3d = Viewport.MSAA_4X
	_vp.handle_input_locally = false
	_vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	add_child(_vp)
	var env := Environment.new()
	env.background_mode = Environment.BG_CLEAR_COLOR
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.56, 0.53, 0.62)
	env.ambient_light_energy = 0.6
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	_cam = Camera3D.new()
	_cam.fov = FOV
	_cam.environment = env
	_vp.add_child(_cam)
	_frame(1.82 + 0.12)
	var key := DirectionalLight3D.new()
	key.light_color = Color(1.0, 0.93, 0.82)
	key.light_energy = 1.5
	key.shadow_enabled = true
	key.rotation_degrees = Vector3(-38.0, 32.0, 0.0)
	_vp.add_child(key)
	_rim = OmniLight3D.new()
	_rim.light_color = Color(0.6, 0.7, 1.0)
	_rim.light_energy = 3.0
	_rim.omni_range = 8.0
	_rim.position = Vector3(-1.9, 1.9, -2.3)
	_vp.add_child(_rim)
	var disc := MeshInstance3D.new()
	var cyl := CylinderMesh.new()
	cyl.top_radius = 0.95
	cyl.bottom_radius = 1.0
	cyl.height = 0.08
	cyl.radial_segments = 48
	cyl.rings = 1
	disc.mesh = cyl
	var dm := StandardMaterial3D.new()
	dm.albedo_color = Color(0.17, 0.11, 0.065)
	dm.metallic = 0.7
	dm.roughness = 0.42
	disc.material_override = dm
	disc.position = Vector3(0.0, -0.04, 0.0)
	_vp.add_child(disc)
	var ring := MeshInstance3D.new()
	var tor := TorusMesh.new()
	tor.inner_radius = 0.88
	tor.outer_radius = 0.95
	tor.rings = 48
	tor.ring_segments = 8
	ring.mesh = tor
	_ring_mat = StandardMaterial3D.new()
	_ring_mat.albedo_color = Color(0.9, 0.7, 0.35)
	_ring_mat.emission_enabled = true
	_ring_mat.emission = Color(0.9, 0.7, 0.35)
	_ring_mat.emission_energy_multiplier = 1.4
	ring.material_override = _ring_mat
	ring.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	ring.position = Vector3(0.0, 0.02, 0.0)
	_vp.add_child(ring)
	_pivot = Node3D.new()
	_pivot.rotation = Vector3(0.0, _yaw, 0.0)
	_vp.add_child(_pivot)

## Puts the camera where the figure from the floor (a little below 0) to `top` metres fills the view height, and where the width of a hero
## (about 0.84 of its height with the weapon) fits the width of the view. The camera stays in the near level of detail of FighterBody
## (under 14 m, and the chest is always in the frustum, so the "not on screen" level 3 that stops the pose never starts).
func _frame(top: float) -> void:
	_fit_size = size
	var h := maxf(top - 0.12, 1.0)
	var asp := maxf(size.x, 8.0) / maxf(size.y, 8.0)
	var vis := maxf((top + 0.1) / FILL, 0.84 * h / (0.95 * asp))
	var d := vis * 0.5 / tan(deg_to_rad(FOV) * 0.5)
	var cy := (top - 0.1) * 0.5
	var cp := Vector3(0.0, cy + d * 0.08, d)
	_cam.look_at_from_position(cp, Vector3(0.0, cy, 0.0), Vector3.UP)

## Shows this hero with the weapon at this tier. Returns false (and sets last_error) when it cannot.
func show_hero(id: String, tier: int) -> bool:
	last_error = ""
	var t := clampi(tier, 0, 3)
	if id == _hero_id and (_body != null or _pend != null):
		_tier = t
		if _body != null and _body.has_method("set_tier"):
			_body.call("set_tier", t)
		return true
	_clear_body()
	var hero := GameData.hero(id).duplicate()
	if hero.is_empty():
		last_error = "no data for the hero " + id
		return false
	hero["id"] = id
	if not ResourceLoader.exists(body_path):
		last_error = "fighter_body.gd is missing"
		return false
	var scr: Variant = load(body_path)
	if scr == null:
		last_error = "fighter_body.gd did not load"
		return false
	var b: Variant = scr.new()
	if b == null or not (b is Node3D) or not (b as Object).has_method("setup") or not (b as Object).has_method("pose"):
		last_error = "FighterBody has no setup() or pose()"
		return false
	var weapon := GameData.weapon(String(hero.get("weapon", id)))
	if weapon.is_empty():
		weapon = GameData.weapon(id)
	_hero = hero
	_weapon = weapon
	_pend = b as Node3D
	_hero_id = id
	_tier = t
	_wait = BUILD_DELAY
	var kc := UiStyle.kingdom_color(String(hero.get("kingdom", GameData.kingdom_of(id))))
	_rim.light_color = kc.lightened(0.35)
	_ring_mat.albedo_color = kc.darkened(0.2)
	_ring_mat.emission = kc
	return true

## The body now: setup(), then into the tree at the origin.
func _build() -> void:
	_body = _pend
	_pend = null
	_body.call("setup", _hero, _weapon, _tier)
	_pivot.add_child(_body)
	_age = 0
	_phase = 0.0
	_frame(float(_hero.get("height", 1.0)) * BODY_M + 0.12)

## Frees the body and the pending body object. The view stays (empty) for the next hero.
func _clear_body() -> void:
	if _pend != null:
		_pend.free()
		_pend = null
	if _body != null:
		if is_instance_valid(_body):
			_pivot.remove_child(_body)
			_body.queue_free()
		_body = null
	_hero_id = ""
	_tier = -1

func _exit_tree() -> void:
	_clear_body()

## Frees the body and the node. HeroScreen calls it when the 3D view goes off.
func free_view() -> void:
	_clear_body()
	set_process(false)
	if get_parent() != null:
		get_parent().remove_child(self)
	queue_free()

func _process(dt: float) -> void:
	var step := minf(dt, 0.05)
	if _pend != null:
		_wait -= step
		if _wait <= 0.0:
			_build()
		return
	if _body == null or not is_instance_valid(_body):
		return
	_yaw += step * TURN_SPEED
	_pivot.rotation = Vector3(0.0, _yaw, 0.0)
	_phase = fmod(_phase + step * IDLE_RATE, TAU)
	_view["phase"] = _phase
	_body.call("pose", _view, step)
	_age += 1
	if _age == 2:
		_refit_to_weapon()
	elif size != _fit_size:
		_frame(_top())

## Top of the figure in metres: the head, or the weapon tip when it stands higher (but not more than a fifth above the head: the tip of a
## 4 m spear leaves the view, the hero stays big).
func _top() -> float:
	var h := float(_hero.get("height", 1.0)) * BODY_M
	var top := h + 0.12
	if _age >= 2 and _body != null and _body.has_method("weapon_tip"):
		var tip: Variant = _body.call("weapon_tip", 0)
		if tip is Vector3:
			top = clampf((tip as Vector3).y + 0.1, top, h * 1.2)
	return top

func _refit_to_weapon() -> void:
	_frame(_top())

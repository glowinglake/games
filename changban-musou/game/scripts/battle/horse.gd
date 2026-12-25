class_name Horse
extends Node3D
## Player's warhorse simulation node (mount/dismount, summon auto-gallop, idle, smooth sync with rider).

const MOUNT_DIST := 4.8
const SUMMON_SPEED := 13.5
const GALLOP_SPEED := 12.8
const SPUR_SPEED := 15.8
const JUMP_VEL := 8.8
const TRAMPLE_SPEED := 7.2
const TRAMPLE_RADIUS := 1.45
const SADDLE_Y := 1.56

var hero_id := "zhao_yun"
var kingdom := "shu"
var yaw := 0.0
var speed := 0.0
var vy := 0.0
var gait := 0.0
var turn_lean := 0.0
var mounted_by: Fighter = null
var summoning := false
var summon_t := 0.0
var body: HorseBody = null
var nav: NavMap = null

var _prev_yaw := 0.0

func setup(hero_id_: String, kingdom_: String, pos: Vector3, yaw_: float, nav_: NavMap) -> void:
	hero_id = hero_id_
	kingdom = kingdom_
	position = Vector3(pos.x, 0.0, pos.z)
	yaw = yaw_
	_prev_yaw = yaw_
	nav = nav_
	if nav != null:
		var cp := nav.clamp_pos(Vector2(position.x, position.z), 0.75)
		position.x = cp.x
		position.z = cp.y
	rotation.y = yaw

func pos2() -> Vector2:
	return Vector2(position.x, position.z)

func build_body() -> void:
	if body != null:
		return
	body = HorseBody.new()
	body.setup(hero_id, kingdom)
	add_child(body)

func summon(owner: Fighter) -> void:
	if owner == null or not owner.alive() or mounted_by == owner:
		return
	summoning = true
	summon_t = 0.0
	if body != null:
		body.trigger_rear()

func tick(dt: float, owner: Fighter) -> void:
	if mounted_by != null and is_instance_valid(mounted_by):
		summoning = false
		position = mounted_by.position
		var dyaw := wrapf(mounted_by.yaw - _prev_yaw, -PI, PI)
		_prev_yaw = mounted_by.yaw
		yaw = mounted_by.yaw
		speed = mounted_by.speed
		vy = mounted_by.vy
		turn_lean = lerpf(turn_lean, clampf(dyaw / maxf(dt, 0.008) * 0.08, -0.35, 0.35), 1.0 - exp(-10.0 * dt))
		gait = fmod(gait + dt * maxf(speed * 1.15, 0.0), TAU)
	elif summoning and owner != null and owner.alive():
		summon_t += dt
		var to := owner.pos2() - pos2()
		var dist := to.length()
		if dist <= 3.2 or summon_t >= 3.5:
			if dist > 4.5:
				var back := Vector2(-sin(owner.yaw), -cos(owner.yaw))
				var sp := owner.pos2() + back * 2.2
				if nav != null:
					sp = nav.clamp_pos(sp, 0.75)
				position = Vector3(sp.x, 0.0, sp.y)
			summoning = false
			speed = 0.0
			if owner.alive() and owner.hp > 0.0 and not owner.in_musou():
				owner.force_mount()
		else:
			var dir := to / dist
			var want_yaw := atan2(dir.x, dir.y)
			yaw += wrapf(want_yaw - yaw, -PI, PI) * minf(1.0, dt * 8.0)
			_prev_yaw = yaw
			speed = SUMMON_SPEED
			var step := dir * (SUMMON_SPEED * dt)
			position.x += step.x
			position.z += step.y
			position.y = 0.0
			if nav != null:
				var cp := nav.clamp_pos(pos2(), 0.75)
				position.x = cp.x
				position.z = cp.y
			turn_lean = lerpf(turn_lean, 0.0, 1.0 - exp(-8.0 * dt))
			gait = fmod(gait + dt * speed * 1.15, TAU)
	else:
		speed = lerpf(speed, 0.0, 1.0 - exp(-10.0 * dt))
		turn_lean = lerpf(turn_lean, 0.0, 1.0 - exp(-8.0 * dt))
		position.y = maxf(0.0, position.y)
		if speed > 0.2:
			gait = fmod(gait + dt * speed * 1.15, TAU)
	rotation.y = yaw
	if body != null:
		body.tick(dt, {"speed": speed, "phase": gait, "airborne": position.y > 0.15, "turn_lean": turn_lean})

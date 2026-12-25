class_name CameraRig extends Node3D
## Battle camera: follow, mouse and stick look, lock-on, obstacle pull-in, officer intro shot, musou finisher shot.
## The rig and all fighters share one parent with an identity transform. update() gets the hero's FEET position
## as `focus`; the rig adds the chest offset itself. Time only comes from the `dt` arguments.

const FOCUS_RATE := 11.0
const POS_RATE := 20.0
const FOV_RATE := 6.0
const PUNCH_RATE := 9.0
const SHAKE_DECAY := 2.4
const FOV_NORMAL := 62.0
const FOV_MUSOU := 70.0
const DIST_NORMAL := 6.2      # pulled back for a wider battlefield view (hero smaller on screen)
const DIST_MUSOU := 7.8
const CAM_SIDE := 0.35
const CAM_UP := 0.24
const ZOOM_MIN := -1.8
const ZOOM_MAX := 2.8
const ZOOM_STEP := 0.45
const CAM_MIN_Y := 0.35
const PITCH_MIN := -1.0
const PITCH_MAX := 0.25
const MOUSE_X := 0.0032
const MOUSE_Y := 0.0026
const STICK_X := 2.6
const STICK_Y := 1.6
const RECENTER_RATE := 9.0
const RECENTER_DONE := 0.01
const STOP_MIN_DT := 0.004

const LOCK_YAW_RATE := 6.0
const LOCK_PITCH := -0.34
const LOCK_PITCH_RATE := 4.0
const LOCK_BLEND_RATE := 5.0
const LOCK_FOCUS_W := 0.22
const LOCK_PAUSE := 0.8
const LOCK_MIN_DIST := 0.5

const AVOID_MIN := 1.3
const AVOID_IN_RATE := 30.0
const AVOID_OUT_RATE := 3.0
const AVOID_RAISE := 0.6
const AVOID_RAISE_FROM := 3.0
const AVOID_STEPS := 6
const CAM_MARGIN := 1.1             # the camera keeps this distance from obstacles of the nav map

const INTRO_IN := 0.25
const INTRO_OUT := 0.35
const INTRO_DIST := 3.4
const INTRO_SIDE_DEG := 28.0
const INTRO_HEIGHT := 1.65
const INTRO_LOOK := 1.55
const INTRO_FOV := 42.0
const CUT_DIST := 16.0              # shot of a ground point: distance, height, field of view
const CUT_UP := 6.0
const CUT_FOV := 58.0

const FIN_IN := 0.12
const FIN_OUT := 0.35
const FIN_PITCH := -0.12
const FIN_DIST := 4.3
const FIN_ORBIT_DEG := 30.0
const FIN_RAISE := 0.25
const FIN_FOV := 52.0
const FIN_PUNCH := 6.0

var yaw: float = PI
var pitch: float = -0.40
var cam: Camera3D
var sens_x := 1.0
var sens_y := 1.0
var invert_x := false
var invert_y := false
var shake_mul := 1.0

var _nav: NavMap = null
var _t := 0.0
var _snap_next := true
var _focus := Vector3.ZERO
var _pos := Vector3.ZERO
var _fov := FOV_NORMAL
var _shake := 0.0
var _punch := 0.0
var _avoid := 1.0
var _zoom := 0.0
var _zoom_goal := 0.0
var _recenter_to := NAN
var _since_manual := 99.0
var _lock_w := 0.0
var _lock_extra := 0.0
var _lock_focus := Vector3.ZERO
var _n_pos := Vector3.ZERO
var _n_basis := Basis.IDENTITY

var _intro_f: Fighter = null
var _intro_t := 0.0
var _intro_secs := 0.0
var _intro_w := 0.0
var _intro_pos := Vector3.ZERO
var _intro_look := Vector3.ZERO
var _cut := false                 # the intro shot looks at a ground point (cut) and not at a fighter

var _fin_f: Fighter = null
var _fin_t := 0.0
var _fin_secs := 0.0
var _fin_w := 0.0
var _fin_yaw0 := 0.0
var _fin_focus := Vector3.ZERO
var _held_yaw := 0.0
var _held_pitch := 0.0

func _init() -> void:
	cam = Camera3D.new()
	cam.name = "cam"
	cam.fov = FOV_NORMAL
	cam.far = 2600.0      # the mountains are far away
	add_child(cam)

func _ready() -> void:
	cam.current = true

# ---- pure math (static, no engine state) ----

## Fraction of a per-frame blend for an exponential rate.
static func ease_rate(rate: float, dt: float) -> float:
	return 1.0 - exp(-rate * dt)

## During hit-stop the caller may scale dt toward zero; keep a small floor so smoothing and shake keep running.
static func step_dt(dt: float, stopped: bool) -> float:
	return maxf(dt, STOP_MIN_DT) if stopped else dt

## The point the camera looks at, from the hero's feet position.
static func focus_point(p: Vector3) -> Vector3:
	return p * Vector3(1.0, 0.6, 1.0) + Vector3(0.0, 1.55, 0.0)

## Camera offset from the focus point for a pitch, yaw and distance.
static func orbit_offset(ang_x: float, ang_y: float, dist: float) -> Vector3:
	return Basis.from_euler(Vector3(ang_x, ang_y, 0.0)) * Vector3(CAM_SIDE, CAM_UP, dist)

## Camera yaw that looks along the ground vector d (target minus player).
static func lock_yaw(d: Vector2) -> float:
	return atan2(-d.x, -d.y)

## Extra camera distance for a lock-on target at ground distance d.
static func lock_extra(d: float) -> float:
	return clampf((d - 4.0) * 0.25, 0.0, 3.0)

## Change of (yaw, pitch) in radians for a mouse delta; a negative sens inverts the axis.
static func look_delta(dx: float, dy: float, sx: float, sy: float) -> Vector2:
	return Vector2(-dx * MOUSE_X * sx, -dy * MOUSE_Y * sy)

## Change of (yaw, pitch) in radians for a stick or arrow-key value over dt.
static func stick_delta(v: Vector2, dt: float, sx: float, sy: float) -> Vector2:
	return Vector2(-v.x * STICK_X * dt * sx, -v.y * STICK_Y * dt * sy)

## The camera may stand at b when the line from a is clear and b keeps CAM_MARGIN metres from walls and big pieces.
static func _spot_ok(nav, a: Vector2, b: Vector2) -> bool:
	return nav.line_clear(a, b) and nav.is_free(b, CAM_MARGIN)

## Largest fraction of a..b that is clear (6 bisection steps), never below min_frac. 1.0 when all clear or no nav.
static func clear_fraction(nav, a: Vector2, b: Vector2, min_frac: float) -> float:
	if nav == null:
		return 1.0
	if _spot_ok(nav, a, b):
		return 1.0
	var lo := 0.0
	var hi := 1.0
	for _i in range(AVOID_STEPS):
		var mid := (lo + hi) * 0.5
		if _spot_ok(nav, a, a.lerp(b, mid)):
			lo = mid
		else:
			hi = mid
	return clampf(maxf(lo, min_frac), 0.0, 1.0)

## Pull in fast (rate 30), push out slowly (rate 3).
static func smooth_avoid(cur: float, goal: float, dt: float) -> float:
	var rate := AVOID_IN_RATE if goal < cur else AVOID_OUT_RATE
	return lerpf(cur, goal, ease_rate(rate, dt))

## Extra camera height (up to 0.6 m) when an obstacle holds the camera closer than 3 m (h = ground distance).
static func avoid_raise(h: float, frac: float) -> float:
	var close := clampf((AVOID_RAISE_FROM - h) / (AVOID_RAISE_FROM - AVOID_MIN), 0.0, 1.0)
	var pulled := clampf((1.0 - frac) * 8.0, 0.0, 1.0)
	return AVOID_RAISE * close * pulled

## Blend weight 0..1 of a timed shot at time t (smooth fade in and fade out inside secs).
static func shot_weight(t: float, secs: float, fade_in: float, fade_out: float) -> float:
	if t <= 0.0 or t >= secs:
		return 0.0
	var w_in := clampf(t / maxf(fade_in, 0.0001), 0.0, 1.0)
	var w_out := clampf((secs - t) / maxf(fade_out, 0.0001), 0.0, 1.0)
	return smoothstep(0.0, 1.0, minf(w_in, w_out))

## Intro camera position: 3.4 m in front of the officer, turned 28 degrees to the side, at head height.
static func intro_pos(fpos: Vector3, fwd: Vector2) -> Vector3:
	var dir := fwd
	if dir.length() < 0.001:
		dir = Vector2(0.0, 1.0)
	var d := dir.normalized().rotated(deg_to_rad(INTRO_SIDE_DEG)) * INTRO_DIST
	return Vector3(fpos.x + d.x, fpos.y + INTRO_HEIGHT, fpos.z + d.y)

## Finisher camera yaw: starts at yaw0 and swings 30 degrees over the shot (progress 0..1).
static func finisher_yaw(yaw0: float, progress: float) -> float:
	return yaw0 + deg_to_rad(FIN_ORBIT_DEG) * clampf(progress, 0.0, 1.0)

# ---- public API ----

## Stores the navigation map used for obstacle pull-in (null is allowed).
func setup(core_nav) -> void:
	_nav = core_nav

## Mouse delta in pixels.
func look(dx: float, dy: float) -> void:
	if dx == 0.0 and dy == 0.0:
		return
	_since_manual = 0.0
	_recenter_to = NAN
	var d := look_delta(dx, dy, _sx(), _sy())
	_turn(d.x, d.y)

## Right stick or arrow keys, value -1..1 per axis, applied over dt.
func stick(v: Vector2, dt: float) -> void:
	if v == Vector2.ZERO:
		return
	_since_manual = 0.0
	if v.x != 0.0:
		_recenter_to = NAN
	var d := stick_delta(v, dt, _sx(), _sy())
	_turn(d.x, d.y)

## Ease the camera yaw to yaw_target (hero yaw + PI looks where the hero faces).
func recenter(yaw_target: float) -> void:
	_recenter_to = yaw_target

## Adjust camera distance relative to the default zoom level (negative zooms in, positive zooms out).
func zoom(steps: float) -> void:
	_zoom_goal = clampf(_zoom_goal + steps * ZOOM_STEP, ZOOM_MIN, ZOOM_MAX)

## Call every frame. state keys: musou bool, lock Fighter or null, player Fighter or null, stopped bool.
func update(dt: float, focus: Vector3, state: Dictionary) -> void:
	dt = step_dt(dt, bool(state.get("stopped", false)))
	var musou := bool(state.get("musou", false))
	var lock := _fighter_of(state, "lock")
	if lock != null and not lock.alive():
		lock = null
	_t += dt
	_since_manual += dt
	_tick_shots(dt)
	_ease_recenter(dt)
	_ease_lock(dt, focus, _fighter_of(state, "player"), lock)
	_follow(dt, focus)
	var pf := _fighter_of(state, "player")
	var is_m := pf != null and pf.mounted
	var m_spd := pf.speed if is_m else 0.0
	_place(dt, musou, is_m, m_spd)
	_compose(dt)
	_snap_next = false

func shake(a: float) -> void:
	_shake = maxf(_shake, clampf(a, 0.0, 1.0) * shake_mul)

## Zoom kick in degrees (the field of view narrows, then recovers).
func punch(deg: float) -> void:
	_punch = maxf(_punch, deg)

## Shot of an officer's upper body for secs seconds. Yaw and pitch are not changed.
func intro(f: Fighter, secs: float) -> void:
	if not is_instance_valid(f) or secs <= 0.0:
		return
	_intro_f = f
	_cut = false
	_intro_t = 0.0
	_intro_secs = secs
	_refresh_intro()

## Shot of a ground point for secs seconds (Director "camera" with pos). The camera stands 16 m away on the side of the hero.
func cut(pos: Vector3, secs: float) -> void:
	if secs <= 0.0:
		return
	var away := Vector3(_focus.x - pos.x, 0.0, _focus.z - pos.z)
	away = away.normalized() if away.length() > 0.1 else Vector3(0.0, 0.0, 1.0)
	var want := pos + away * CUT_DIST
	var frac := clear_fraction(_nav, Vector2(pos.x, pos.z), Vector2(want.x, want.z), 0.25)
	_intro_pos = pos + (want - pos) * frac + Vector3(0.0, CUT_UP, 0.0)
	_intro_look = pos + Vector3(0.0, 1.5, 0.0)
	_intro_f = null
	_cut = true
	_intro_t = 0.0
	_intro_secs = secs

## Low dramatic shot around the hero for secs seconds; look input is held back until it ends.
func finisher(f: Fighter, secs: float) -> void:
	if secs <= 0.0:
		return
	_fin_f = f
	_fin_t = 0.0
	_fin_secs = secs
	_fin_yaw0 = yaw
	_fin_focus = _focus + Vector3(0.0, FIN_RAISE, 0.0)
	punch(FIN_PUNCH)

## Keys: cam_sens_x cam_sens_y (0.3..2.0), invert_x invert_y (bool), shake (0..1). Missing keys keep their value.
func apply_settings(s: Dictionary) -> void:
	sens_x = clampf(float(s.get("cam_sens_x", sens_x)), 0.3, 2.0)
	sens_y = clampf(float(s.get("cam_sens_y", sens_y)), 0.3, 2.0)
	invert_x = bool(s.get("invert_x", invert_x))
	invert_y = bool(s.get("invert_y", invert_y))
	shake_mul = clampf(float(s.get("shake", shake_mul)), 0.0, 1.0)

## Ground direction the camera looks along.
func forward2() -> Vector2:
	return Vector2(-sin(yaw), -cos(yaw))

func position2() -> Vector2:
	return Vector2(cam.position.x, cam.position.z)

## True while an intro or finisher shot plays.
func is_busy() -> bool:
	return _intro_secs > 0.0 or _fin_secs > 0.0

## Jump to the target on the next update without smoothing (first frame, teleports).
func snap() -> void:
	_snap_next = true

# ---- input helpers ----

func _sx() -> float:
	return -sens_x if invert_x else sens_x

func _sy() -> float:
	return -sens_y if invert_y else sens_y

## Apply a yaw and pitch change; during a finisher shot it is stored and applied when the hold ends.
func _turn(dyaw: float, dpitch: float) -> void:
	if _fin_holding():
		_held_yaw += dyaw
		_held_pitch += dpitch
		return
	yaw += dyaw
	pitch = clampf(pitch + dpitch, PITCH_MIN, PITCH_MAX)

func _flush_held() -> void:
	if _held_yaw == 0.0 and _held_pitch == 0.0:
		return
	yaw += _held_yaw
	pitch = clampf(pitch + _held_pitch, PITCH_MIN, PITCH_MAX)
	_held_yaw = 0.0
	_held_pitch = 0.0

# ---- per-frame steps ----

func _fighter_of(state: Dictionary, key: String) -> Fighter:
	var v: Variant = state.get(key, null)
	if not is_instance_valid(v):
		return null
	return v as Fighter

func _fin_holding() -> bool:
	return _fin_secs > 0.0 and _fin_t < _fin_secs - FIN_OUT

func _can_auto_turn() -> bool:
	return _since_manual > LOCK_PAUSE and is_nan(_recenter_to) and not _fin_holding()

func _tick_shots(dt: float) -> void:
	_intro_w = 0.0
	if _intro_secs > 0.0:
		_intro_t += dt
		if not _cut and not is_instance_valid(_intro_f):
			_intro_t = maxf(_intro_t, _intro_secs - INTRO_OUT)
		if _intro_t >= _intro_secs:
			_intro_f = null
			_cut = false
			_intro_secs = 0.0
			_intro_t = 0.0
		else:
			_intro_w = shot_weight(_intro_t, _intro_secs, INTRO_IN, INTRO_OUT)
	_fin_w = 0.0
	if _fin_secs > 0.0:
		_fin_t += dt
		if _fin_t >= _fin_secs:
			_fin_f = null
			_fin_secs = 0.0
			_fin_t = 0.0
		else:
			_fin_w = shot_weight(_fin_t, _fin_secs, FIN_IN, FIN_OUT)
	if not _fin_holding():
		_flush_held()

func _ease_recenter(dt: float) -> void:
	if is_nan(_recenter_to) or _fin_holding():
		return
	yaw = lerp_angle(yaw, _recenter_to, ease_rate(RECENTER_RATE, dt))
	if absf(angle_difference(yaw, _recenter_to)) < RECENTER_DONE:
		_recenter_to = NAN

func _ease_lock(dt: float, focus: Vector3, player: Fighter, lock: Fighter) -> void:
	var on := lock != null
	var goal_extra := 0.0
	if on:
		var origin := Vector2(focus.x, focus.z)
		if player != null:
			origin = player.pos2()
		var d := lock.pos2() - origin
		goal_extra = lock_extra(d.length())
		_lock_focus = focus_point(lock.position)
		if _can_auto_turn():
			pitch = lerpf(pitch, LOCK_PITCH, ease_rate(LOCK_PITCH_RATE, dt))
			if d.length() > LOCK_MIN_DIST:
				yaw = lerp_angle(yaw, lock_yaw(d), ease_rate(LOCK_YAW_RATE, dt))
	var blend := ease_rate(LOCK_BLEND_RATE, dt)
	_lock_w = lerpf(_lock_w, 1.0 if on else 0.0, blend)
	_lock_extra = lerpf(_lock_extra, goal_extra, blend)

func _follow(dt: float, focus: Vector3) -> void:
	var goal := focus_point(focus).lerp(_lock_focus, LOCK_FOCUS_W * _lock_w)
	if _snap_next:
		_focus = goal
	else:
		_focus = _focus.lerp(goal, ease_rate(FOCUS_RATE, dt))

## Fraction of the focus-to-camera line that is free of obstacles (1.0 = all clear).
func _clear_goal(want: Vector3) -> float:
	if _nav == null:
		return 1.0
	var a := Vector2(_focus.x, _focus.z)
	var b := Vector2(want.x, want.z)
	var span := a.distance_to(b)
	if span <= AVOID_MIN:
		return 1.0
	return clear_fraction(_nav, a, b, AVOID_MIN / span)

## The normal view: smoothed camera position and basis, with obstacle pull-in, plus the eased field of view.
func _place(dt: float, musou: bool, mounted := false, m_spd := 0.0) -> void:
	_n_basis = Basis.from_euler(Vector3(pitch, yaw, 0.0))
	if _snap_next:
		_zoom = _zoom_goal
	else:
		_zoom = lerpf(_zoom, _zoom_goal, ease_rate(POS_RATE, dt))
	var m_add := 1.45 if mounted else 0.0
	var dist := maxf(2.6, (DIST_MUSOU if musou else DIST_NORMAL) + _zoom + m_add + _lock_extra)
	var up := CAM_UP + (0.52 if mounted else 0.0)
	var want := _focus + _n_basis * Vector3(CAM_SIDE, up, dist)
	want.y = maxf(want.y, CAM_MIN_Y)
	var goal := _clear_goal(want)
	var fov_goal := (FOV_MUSOU if musou else FOV_NORMAL) + (4.0 * clampf(m_spd / 12.8, 0.0, 1.0) if mounted else 0.0)
	if _snap_next:
		_pos = want
		_avoid = goal
		_fov = fov_goal
	else:
		_pos = _pos.lerp(want, ease_rate(POS_RATE, dt))
		_avoid = smooth_avoid(_avoid, goal, dt)
		_fov = lerpf(_fov, fov_goal, ease_rate(FOV_RATE, dt))
	var off := _pos - _focus
	var h := Vector2(off.x, off.z).length() * _avoid
	_n_pos = _focus + off * _avoid
	_n_pos.y = maxf(_n_pos.y + avoid_raise(h, _avoid), CAM_MIN_Y)

func _refresh_intro() -> void:
	if _cut or not is_instance_valid(_intro_f):
		return
	_intro_pos = intro_pos(_intro_f.position, _intro_f.forward2())
	_intro_look = _intro_f.position + Vector3(0.0, INTRO_LOOK, 0.0)
	if _intro_f.body != null:
		_intro_look = _intro_f.body.chest()

func _refresh_fin(dt: float) -> void:
	var goal := _focus + Vector3(0.0, FIN_RAISE, 0.0)
	if is_instance_valid(_fin_f):
		goal = focus_point(_fin_f.position) + Vector3(0.0, FIN_RAISE, 0.0)
	_fin_focus = _fin_focus.lerp(goal, ease_rate(FOCUS_RATE, dt))

## Blend the shots into the normal view, then add shake and the field of view kick.
func _compose(dt: float) -> void:
	var p := _n_pos
	var b := _n_basis
	var fov := _fov
	if _intro_w > 0.0:
		_refresh_intro()
		p = p.lerp(_intro_pos, _intro_w)
		b = b.slerp(Basis.looking_at(_intro_look - _intro_pos, Vector3.UP), _intro_w)
		fov = lerpf(fov, CUT_FOV if _cut else INTRO_FOV, _intro_w)
	if _fin_w > 0.0:
		_refresh_fin(dt)
		var fyaw := finisher_yaw(_fin_yaw0, _fin_t / _fin_secs)
		var fp := _fin_focus + orbit_offset(FIN_PITCH, fyaw, FIN_DIST)
		fp.y = maxf(fp.y, CAM_MIN_Y)
		p = p.lerp(fp, _fin_w)
		b = b.slerp(Basis.from_euler(Vector3(FIN_PITCH, fyaw, 0.0)), _fin_w)
		fov = lerpf(fov, FIN_FOV, _fin_w)
	_shake = maxf(0.0, _shake - dt * SHAKE_DECAY)
	var s := _shake * _shake * 0.22
	var n := Vector3(sin(_t * 71.0), sin(_t * 83.0 + 1.0), sin(_t * 67.0 + 2.0)) * s
	cam.basis = b * Basis.from_euler(n * 0.12)
	cam.position = p + b * n
	_punch *= exp(-PUNCH_RATE * dt)
	cam.fov = clampf(fov - _punch, 10.0, 120.0)

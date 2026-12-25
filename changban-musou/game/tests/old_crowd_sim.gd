class_name OldCrowdSim
extends RefCounted
## Simulates every soldier in flat arrays. No nodes, so 300+ soldiers stay cheap.

enum S {ADVANCE, CIRCLE, CHARGE, WINDUP, STRIKE, RECOVER, HIT, AIR, DOWN, GETUP, DEAD}

const MAX_ATTACKERS := 3
const HP := 40.0
const REACH := 2.0
const WINDUP_T := 0.6
const STRIKE_T := 0.28
const GRAVITY := 20.0
const GRID := 128
const HALF := 64.0

var n := 0
var pos := PackedVector2Array()
var vel := PackedVector2Array()
var y := PackedFloat32Array()
var vy := PackedFloat32Array()
var yaw := PackedFloat32Array()
var pitch := PackedFloat32Array()
var hp := PackedFloat32Array()
var state := PackedInt32Array()
var timer := PackedFloat32Array()
var cooldown := PackedFloat32Array()
var ring := PackedFloat32Array()
var seed_v := PackedFloat32Array()
var phase := PackedFloat32Array()
var flash := PackedFloat32Array()
var kos := 0
var attackers := 0
var rng := RandomNumberGenerator.new()
var _head := PackedInt32Array()
var _next := PackedInt32Array()
var _frame := 0

func _init(count: int, seed_value: int = 1) -> void:
	n = count
	rng.seed = seed_value
	for a in [pos, vel]:
		a.resize(n)
	for a in [y, vy, yaw, pitch, hp, timer, cooldown, ring, seed_v, phase, flash]:
		a.resize(n)
	state.resize(n)
	_next.resize(n)
	_head.resize(GRID * GRID)
	for i in n:
		seed_v[i] = rng.randf()
		ring[i] = 3.0 + 9.5 * sqrt(rng.randf())
		_spawn(i, Vector2.ZERO, 9.0, 26.0)

func _spawn(i: int, center: Vector2, rmin: float, rmax: float) -> void:
	var a := rng.randf() * TAU
	pos[i] = (center + Vector2(cos(a), sin(a)) * rng.randf_range(rmin, rmax)).clampf(-HALF + 2.0, HALF - 2.0)
	vel[i] = Vector2.ZERO
	y[i] = 0.0
	vy[i] = 0.0
	pitch[i] = 0.0
	hp[i] = HP
	state[i] = S.ADVANCE
	timer[i] = 0.0
	flash[i] = 0.0
	cooldown[i] = rng.randf_range(0.5, 5.0)
	var to := center - pos[i]
	yaw[i] = atan2(to.x, to.y)

func _cell(p: Vector2) -> int:
	return clampi(int(p.x + HALF), 0, GRID - 1) + clampi(int(p.y + HALF), 0, GRID - 1) * GRID

func _build_grid() -> void:
	_head.fill(-1)
	for i in n:
		if state[i] == S.DEAD or state[i] == S.AIR:
			continue
		var c := _cell(pos[i])
		_next[i] = _head[c]
		_head[c] = i

func _separate(i: int) -> Vector2:
	var p := pos[i]
	var push := Vector2.ZERO
	var cx := clampi(int(p.x + HALF), 1, GRID - 2)
	var cy := clampi(int(p.y + HALF), 1, GRID - 2)
	for gy in range(cy - 1, cy + 2):
		for gx in range(cx - 1, cx + 2):
			var j := _head[gx + gy * GRID]
			while j != -1:
				if j != i:
					var d := p - pos[j]
					var l2 := d.length_squared()
					if l2 < 0.81:
						var l := sqrt(l2)
						push += (d / l if l > 0.001 else Vector2(0.7, 0.7)) * (0.9 - l)
				j = _next[j]
	return push

## Advances all soldiers. Returns the positions of soldiers whose strike reached the hero.
func step(dt: float, hero: Vector2, hero_alive: bool) -> PackedVector2Array:
	var landed := PackedVector2Array()
	if dt <= 0.0:
		return landed
	_frame += 1
	_build_grid()
	attackers = 0
	for i in n:
		if state[i] >= S.CHARGE and state[i] <= S.STRIKE:
			attackers += 1
	for i in n:
		var st := state[i]
		timer[i] += dt
		flash[i] = maxf(0.0, flash[i] - dt * 7.0)
		var to := hero - pos[i]
		var d := to.length()
		var dir := to / d if d > 0.001 else Vector2(0, 1)
		var want := Vector2.ZERO
		var grounded := true
		match st:
			S.ADVANCE, S.CIRCLE:
				cooldown[i] -= dt
				if d > ring[i] + 0.7:
					want = dir * (3.6 if d > ring[i] + 4.0 else 1.9)
					state[i] = S.ADVANCE
				elif d < ring[i] - 1.2:
					want = -dir * 1.1
					state[i] = S.CIRCLE
				else:
					want = dir.orthogonal() * (0.45 if seed_v[i] > 0.5 else -0.45)
					state[i] = S.CIRCLE
				if hero_alive and cooldown[i] <= 0.0 and d < 6.5 and attackers < MAX_ATTACKERS:
					attackers += 1
					_enter(i, S.CHARGE)
			S.CHARGE:
				want = dir * 4.4
				if d < REACH - 0.3:
					_enter(i, S.WINDUP)
				elif timer[i] > 2.5 or not hero_alive:
					_rest(i)
			S.WINDUP:
				if timer[i] > WINDUP_T:
					_enter(i, S.STRIKE)
					if hero_alive and d < REACH + 0.35:
						landed.append(pos[i])
			S.STRIKE:
				if timer[i] > STRIKE_T:
					_enter(i, S.RECOVER)
			S.RECOVER:
				if timer[i] > 0.6:
					_rest(i)
			S.HIT:
				vel[i] = vel[i] * exp(-5.0 * dt)
				want = vel[i]
				pitch[i] = lerpf(pitch[i], -0.08, 1.0 - exp(-20.0 * dt))
				if timer[i] > 0.5:
					_rest(i)
			S.AIR:
				grounded = false
				vy[i] -= GRAVITY * dt
				y[i] += vy[i] * dt
				pos[i] += vel[i] * dt
				pitch[i] = lerpf(pitch[i], -PI * 0.5, 1.0 - exp(-6.0 * dt))
				if y[i] <= 0.0 and vy[i] < 0.0:
					y[i] = 0.0
					vy[i] = 0.0
					_enter(i, S.DEAD if hp[i] <= 0.0 else S.DOWN)
			S.DOWN:
				grounded = false
				vel[i] = vel[i] * exp(-6.0 * dt)
				pos[i] += vel[i] * dt
				pitch[i] = lerpf(pitch[i], -PI * 0.5, 1.0 - exp(-20.0 * dt))
				if timer[i] > 0.8:
					_enter(i, S.GETUP)
			S.GETUP:
				grounded = false
				pitch[i] = lerpf(pitch[i], 0.0, 1.0 - exp(-7.0 * dt))
				if timer[i] > 0.55:
					_rest(i)
			S.DEAD:
				grounded = false
				vel[i] = vel[i] * exp(-6.0 * dt)
				pos[i] += vel[i] * dt
				pitch[i] = lerpf(pitch[i], -PI * 0.5, 1.0 - exp(-20.0 * dt))
				if timer[i] > 2.2:
					_spawn(i, hero, 22.0, 30.0)
					continue
		if grounded:
			if st != S.HIT:
				pitch[i] = lerpf(pitch[i], 0.0, 1.0 - exp(-12.0 * dt))
				yaw[i] = lerp_angle(yaw[i], atan2(dir.x, dir.y), 1.0 - exp(-8.0 * dt))
				vel[i] = vel[i].lerp(want, 1.0 - exp(-8.0 * dt))
			pos[i] += vel[i] * dt
			# Half of the soldiers solve overlap in each frame.
			if (i + _frame) & 1 == 0:
				pos[i] += _separate(i) * 0.5
			if hero_alive:
				var off := pos[i] - hero
				var od := off.length()
				if od < 0.8:
					pos[i] = hero + (off / od if od > 0.001 else Vector2(0, 1)) * 0.8
			var sp := vel[i].length()
			var cycle := 2.86 if sp > 2.6 else (1.2 if sp > 0.75 else 0.46)
			phase[i] = fmod(phase[i] + TAU * dt * (sp / cycle if sp > 0.25 else 0.4), TAU)
		pos[i] = pos[i].clampf(-HALF + 1.0, HALF - 1.0)
	return landed

func _enter(i: int, s: int) -> void:
	state[i] = s
	timer[i] = 0.0

func _rest(i: int) -> void:
	_enter(i, S.ADVANCE)
	cooldown[i] = rng.randf_range(1.5, 5.0)

## Applies one attack hit. Returns the 3D positions of the soldiers it struck.
func apply_hit(origin: Vector2, forward: Vector2, a: Dictionary) -> PackedVector3Array:
	var out := PackedVector3Array()
	var cos_arc := cos(deg_to_rad(a.arc))
	var hits_ground: bool = a.get("ground", false)
	for i in n:
		var st := state[i]
		if hp[i] <= 0.0 or st == S.DEAD or y[i] > 3.2:
			continue
		if (st == S.DOWN or st == S.GETUP) and not hits_ground:
			continue
		var off := pos[i] - origin
		var d := off.length()
		if d > a.range + 0.3:
			continue
		var dir := off / d if d > 0.001 else forward
		if a.arc < 179.0 and d > 0.9 and dir.dot(forward) < cos_arc:
			continue
		hp[i] -= a.dmg
		flash[i] = 1.0
		vel[i] = dir * a.knock * rng.randf_range(0.8, 1.2)
		yaw[i] = atan2(-dir.x, -dir.y)
		var up: float = a.launch
		if hp[i] <= 0.0:
			kos += 1
			up = maxf(up, 4.0)
			vel[i] += dir * 2.0
		if up > 0.0 or st == S.AIR:
			vy[i] = maxf(up, 3.0) * rng.randf_range(0.85, 1.15)
			y[i] = maxf(y[i], 0.05)
			_enter(i, S.AIR)
		else:
			_enter(i, S.HIT)
		out.append(Vector3(pos[i].x, y[i] + 1.1, pos[i].y))
	return out

## Writes the 12 transform floats of soldier i into a MultiMesh buffer.
func write_transform(i: int, b: PackedFloat32Array, o: int) -> void:
	var cy := cos(yaw[i])
	var sy := sin(yaw[i])
	var cp := cos(pitch[i])
	var sp := sin(pitch[i])
	var s := 0.95 + seed_v[i] * 0.09
	# Basis = rotation around Y, then pitch around X.
	b[o] = cy * s
	b[o + 1] = sy * sp * s
	b[o + 2] = sy * cp * s
	b[o + 3] = pos[i].x
	b[o + 4] = 0.0
	b[o + 5] = cp * s
	b[o + 6] = -sp * s
	b[o + 7] = y[i] - sp * 0.16
	b[o + 8] = -sy * s
	b[o + 9] = cy * sp * s
	b[o + 10] = cy * cp * s
	b[o + 11] = pos[i].y

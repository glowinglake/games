class_name BattleBot
extends RefCounted
## Autoplay bot for tests and the harness (tests/autoplay.gd, cfg "bot": true). Pure logic on a BattleCore: it fights through
## BattleCore.player_input and Fighter.press like a player: runs at the nearest enemy, chains light and heavy attacks, guards or
## dodges when an officer winds up, casts musou with a full bar near a crowd, walks to the next base when nobody is near.

const PLAN := ["light", "light", "light", "light", "heavy", "light", "light", "heavy", "light", "light", "light", "heavy"]

var core: BattleCore = null
var immortal := false           # keeps hp above 40 % (long soak runs and screenshots)
var used := {}                  # move id -> times started (for reports)
var rng := RandomNumberGenerator.new()

var _t := 0.0
var _next_attack := 1.0
var _step := 0
var _dodge_cd := 0.0
var _guard_until := 0.0
var _musou_until := 0.0
var _jump_cd := 4.0
var _last_move := ""
var _goal_cache: Variant = null
var _goal_t := -9.0
var _last_pos := Vector2.ZERO
var _stuck_t := 0.0
var _detour_t := 0.0
var _detour := Vector2.ZERO

func setup(c: BattleCore, seed_ := 1) -> void:
	core = c
	rng.seed = seed_

## One frame: decides and applies the input. Returns the move vector it gave (world space) for the camera.
func think(dt: float) -> Vector3:
	var p := core.player
	if p == null or not p.alive():
		return Vector3.ZERO
	_t += dt
	_dodge_cd = maxf(0.0, _dodge_cd - dt)
	_jump_cd = maxf(0.0, _jump_cd - dt)
	if immortal and p.hp < p.hp_max * 0.4:
		p.hp = p.hp_max * 0.4
	if p.moves.cur != _last_move:
		_last_move = p.moves.cur
		if _last_move != "":
			used[_last_move] = int(used.get(_last_move, 0)) + 1
	var me := p.pos2()
	var foe := _nearest_officer(me, 16.0)
	var target := Vector2.ZERO
	var has_target := false
	var close := 99.0
	if foe != null:
		target = foe.pos2()
		has_target = true
		close = 2.6
	else:
		var si := core.sim.nearest_soldier(1, me, 30.0)
		if si >= 0:
			target = core.sim.pos_of(si)
			has_target = true
			close = 1.9
	var move := Vector3.ZERO
	var to := target - me
	if has_target:
		if to.length() > close:
			move = Vector3(to.x, 0.0, to.y).normalized()
	else:
		var goal := _goal()
		var gt := goal - me
		if gt.length() > 2.5:
			var dir := core.nav.dir_to(me, goal)
			if dir.length() < 0.1:
				dir = gt.normalized()
			move = Vector3(dir.x, 0.0, dir.y)
	# never stand in fire, and walk sideways for a moment when stuck (3 s without moving)
	for z in core.hazards:
		var c: Vector2 = z["pos"]
		if c.distance_to(me) < float(z["radius"]) + 1.0:
			var out := (me - c).normalized()
			move = Vector3(out.x, 0.0, out.y)
	if move.length() > 0.5 and me.distance_to(_last_pos) < 0.02:
		_stuck_t += dt
	else:
		_stuck_t = 0.0
	_last_pos = me
	if _stuck_t > 3.0 and _detour_t <= 0.0:
		_detour_t = 1.5
		_detour = Vector2(move.z, -move.x) * (1.0 if rng.randf() < 0.5 else -1.0)
		_stuck_t = 0.0
	if _detour_t > 0.0:
		_detour_t -= dt
		move = Vector3(_detour.x, 0.0, _detour.y)
	var guard := _t < _guard_until
	# an officer that winds up near the player: dodge first, else guard
	if foe != null and to.length() < 6.5 and (foe.tele_left > 0.0 or foe.phase == "attack" or foe.phase == "musou"):
		if _dodge_cd <= 0.0 and rng.randf() < 0.6:
			p.press("dodge")
			_dodge_cd = 1.1
		elif _guard_until < _t:
			_guard_until = _t + 0.5
			guard = true
	var musou_held := _t < _musou_until
	if p.gauge >= 100.0 and not p.in_musou() and (core.sim.count_in_circle(1, me, 9.0) >= 4 or (foe != null and to.length() < 7.0)):
		p.press("musou")
		_musou_until = _t + 2.4
		musou_held = true
	if has_target and to.length() < close + 1.3 and _t >= _next_attack and not guard and not p.in_musou():
		p.press(str(PLAN[_step % PLAN.size()]))
		_step += 1
		_next_attack = _t + (0.2 if _step % PLAN.size() != 0 else 0.7)
	if _jump_cd <= 0.0 and rng.randf() < 0.01 and not has_target:
		p.press("jump")
		_jump_cd = 5.0
	core.player_input(move, guard, musou_held)
	return move

func _nearest_officer(me: Vector2, r: float) -> Fighter:
	var best: Fighter = null
	var bd := r
	for f in core.fighters:
		if f.team == core.player.team or not f.alive() or f.protect:
			continue
		var d := f.pos2().distance_to(me)
		if d < bd:
			bd = d
			best = f
	return best

## Where to go when nobody is near: the place of the next open objective (main ones first), else the first base the player
## side does not own, else the middle of the map. Kept for half a second.
func _goal() -> Vector2:
	if _t - _goal_t < 0.5 and _goal_cache != null:
		return _goal_cache
	_goal_t = _t
	var goal: Variant = null
	if core.director != null:
		var st: Dictionary = core.director.hud_state()
		for o in st.get("objectives", []):
			if bool(o["done"]) or bool(o["failed"]) or o["pos"] == null:
				continue
			goal = o["pos"]
			if bool(o["main"]):
				break
		if goal == null:
			for b in core.director.bases:
				if str(b["owner"]) != "player":
					goal = b["pos"]
					break
	_goal_cache = goal if goal != null else Vector2.ZERO
	return _goal_cache

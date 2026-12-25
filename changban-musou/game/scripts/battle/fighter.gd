class_name Fighter
extends Node3D
## One hero or officer, player or AI (ARCHITECTURE 7, docs/INTERFACES.md 5).
## All logic lives here and runs with body == null (gdsim). It never calls Fx, Sfx or Hud: it writes events
## (take_events) that BattleCore turns into effects. The feel comes from the present hero.gd.

signal defeated(f: Fighter)
signal strike_started(f: Fighter, move_id: String)
signal took_hit(f: Fighter, amount: float, result: String)

enum St {FREE, MOVE, DODGE, REACT, STUN, LAUNCH, DOWN, GETUP, DEAD}

# Numbers that come from hero.gd and main.gd
const GRAVITY := 21.0
const JUMP_V := 8.2
const DODGE_T := 0.42
const DODGE_SPEED := 11.0
const GUARD_SPEED := 1.9
const GRACE_T := 0.45          # player: no damage for this time after a reaction
const BLOCK_T := 0.22
const MUSOU_DRAIN := 20.0
const MUSOU_START := 100.0
const MUSOU_MOVE_SPEED := 9.2
const AIR_HIT_Y := 0.9         # above this height a jumping hero ignores ground strikes (soldiers)
# Numbers for the new rules
const BUFFER_T := 0.3
const REACT_CANCEL := 0.22
const GUARD_CANCEL := 0.30
const STUN_CANCEL := 0.55
const LAUNCH_CANCEL := 0.30
const LAUNCH_MIN := 5.0
const JUGGLE_MAX := 5
const AIR_MAX := 2.5
const DOWN_T := 0.6
const GETUP_T := 0.5
const PERFECT_T := 0.15
const FLINCH_IMMUNE := 0.35
const CHAIN_WINDOW := 2.5
const CHAIN_ARMOR := 1.2
const STATUS_OF := {"fire": "burn", "ice": "freeze", "lightning": "shock", "poison": "poison", "water": "slow"}
const ELEMENT_SKILLS := ["fire", "ice", "lightning", "wind", "poison"]
const EMPTY := {}
static var pose_us := 0        # microseconds spent in FighterBody.pose since the harness reset it (profile)
static var _body_pool := {}    # "hero:tier" -> Array of prebuilt FighterBody nodes

# Contract fields
var data: Dictionary = {}
var weapon: Dictionary = {}
var tier := 0
var team := 0
var hp := 100.0
var hp_max := 100.0
var gauge := 0.0
var yaw := 0.0
var player := false
var officer_id := ""
# More fields (INTERFACES 5)
var level := 1.0
var hero_id := ""
var display_name := ""
var moves := MoveSet.new()
var body: Node3D = null        # FighterBody (factory); every call goes through call() so that its API may grow
var nav: NavMap = null
var boss := false
var kind := ""
var phase := "idle"
var move_id := ""
var move_t := 0.0
var move_dur := 0.0
var guarding := false
var face_dir := Vector2.ZERO
var lock_target: Fighter = null
var statuses := {}
var guard_hp := 100.0
var radius := 0.45
var vy := 0.0
var speed := 0.0
var run_speed := 6.6
var dmg_in := 1.0
var tele_scale := 1.0
var tele_left := 0.0
var element := "none"
var skill := "none"
var scripted := ""             # Battle sets "win" or "intro" for a pose
var heavy_held := false        # the heavy key is held (Battle sets it for the player; moves with `charge` read it)
var hp_floor := 0.0            # fraction of hp_max: damage cannot take hp below it (Director officer_set)
var shield := false            # no damage at all, block spark (Director officer_set)
var protect := false           # cannot be targeted while away (Director retreat / officer_set)
var dmg_out := 1.0             # outgoing damage multiplier (Director buff)
var speed_mult := 1.0          # run speed multiplier (Director buff)
var reach_mult := 1.0          # hit reach multiplier (Director buff)
const HERO_HP_MAX := 180.0     # upper limit of `stats.hp` of a hero file (Lu Bu has 180, most heroes 80..130)
var defeat_style := ""         # campaign officer `defeat_style`: "withdraw" = the officer is not killed in the story, he leaves (presentation only)
var body_id := ""              # mesh and look of the body when it is not the hero of `hero_id` (generic officers); "" = hero_id
var held_by: Fighter = null    # hit `grab`: the fighter that holds this one in front of itself (null = free)
var _held_t := 0.0
var boss_cap := Vector2.ZERO   # (per hit, per musou hit) as fractions of hp_max: a hit of an officer or boss cannot take more (BattleCore sets it on the player)
var boss_phase := -1           # index of the boss phase now (hero `boss.phases`), -1 = no boss block
var _boss: Dictionary = {}     # hero `boss` block (optional, enemy-only officers)
var _phase_speed := 1.0
var _openings: Array = []      # boss.openings: windows of a move with armor off and dmg_taken
var _unbl: Array = []          # boss.unblockable: move ids whose hits ignore the guard
var _double: Dictionary = {}   # phase `double`: move id -> {count, gap}; strikes of that move repeat
var _echo: Array = []
var _echoing := false
var _sum_cd := {}              # boss.summon: move id -> seconds until the next call
var _sum_prev_t := -1.0
var _sum_starts := -1
var rage_level := 0            # 0..2 from hero.rage and hp, read by the body (red glow)
var lod_level := -1            # body level of detail last set by Battle
var mounted := false           # true when riding player's warhorse
var mount_horse: Horse = null  # assigned warhorse (usually player's steed)
var _mount_hint_t := 0.0
var _trample_cd := 0.0
var _hoof_step := -1
var _spur_t := 0.0
var rng := RandomNumberGenerator.new()
var events: Array = []
var state: int = St.FREE
var st_t := 0.0                # time in the present state
var st_dur := 0.0              # planned length of the state (0 = open)
var grace_t := 0.0
var fade := 1.0
var dead_t := 0.0
var stun_kind := ""
var juggle_n := 0
var uid := 0                   # unique number, set by BattleCore

var _stat_atk := 1.0
var _stat_def := 1.0
var _gauge_gain := 1.0
var _tier_atk := 1.0
var _tier_reach := 1.0
var _tier_speed := 1.0
var _weapon_element := "none"
var _cmd_move := Vector3.ZERO
var _cmd_guard := false
var _cmd_musou := false
var _inbox: Array[String] = []
var _inbox_age: Array[float] = []
var _vel := Vector3.ZERO       # velocity for the present state (m/s)
var _push := Vector3.ZERO      # decaying push from hits and blocks
var _dodge_dir := Vector3.FORWARD
var _since_dodge := 9.0
var _sprint_t := 0.0
var _guard_t := 0.0
var _guard_regen_t := 0.0
var _hurt_t := 0.0
var _block_t := 0.0
var _react_local := Vector2.ZERO
var _react_side := 1.0
var _flinch_immune_t := 0.0
var _chain_armor_t := 0.0
var _react_log: Array[float] = []
var _boss_hits: Array[Dictionary] = []
var _clock := 0.0
var _inv_t := 0.0
var _launch_air_t := 0.0
var _launch_immune := false
var _gait := 0.0
var _step_i := 0
var _tele_total := 0.0
var _musou_active := false
var _burn_dps := 0.0
var _poison_stacks := 0
var _status_immune := {}
var _dot_acc := 0.0
var _dot_report := 0.0
var _perfect_cd := 0.0
var _pull_left := 0.0
var _pull_dir := Vector2.ZERO
var walk_mult := 1.0           # walk speed factor set by the Director (officer_set speed)
var duel_out := 1.0            # duel with bare stats: damage dealt / taken factors (BattleCore sets them)
var duel_in := 1.0
var _counter_cd := 0.0
var _counter_mult := 1.0
var _counter_starts := -1
var _view := {}                # state dictionary for FighterBody.pose (docs/INTERFACES.md section 6), reused every frame
var _armor_glow := 0.0

## Loads the hero and weapon data. level is a stat scale (1.0 .. 1.6), not a level number.
func setup(hero_id_: String, weapon_tier: int, team_: int, lvl := 1.0) -> void:
	hero_id = hero_id_
	data = GameData.hero(hero_id_)
	weapon = GameData.weapon(str(data.get("weapon", hero_id_)))
	team = team_
	level = lvl
	tier = clampi(weapon_tier, 0, 3)
	var st: Dictionary = data.get("stats", {})
	run_speed = float(st.get("speed", 6.6))
	_stat_atk = float(st.get("atk", 1.0))
	_stat_def = maxf(float(st.get("def", 1.0)), 0.2)
	_gauge_gain = float(st.get("musou", 1.0))
	hp_max = minf(float(st.get("hp", 100.0)), HERO_HP_MAX) * lvl      # hua_xiong 450, yan_liang 500 and yuan_shao 600 made unkillable bosses
	hp = hp_max
	radius = float(data.get("radius", 0.45 * float(data.get("height", 1.0))))
	element = str(data.get("element", "none"))
	display_name = str(data.get("name", hero_id_))
	moves = MoveSet.new()
	moves.setup(data)
	_apply_tier()
	guard_hp = 100.0
	var bb: Variant = data.get("boss", null)
	if bb is Dictionary and not (bb as Dictionary).get("phases", []).is_empty():
		_boss = bb as Dictionary
		_openings = (_boss.get("openings", []) as Array)
		_unbl = (_boss.get("unblockable", []) as Array)

func _apply_tier() -> void:
	var tiers: Array = weapon.get("tiers", [])
	var td: Dictionary = tiers[tier] if tier < tiers.size() else {}
	_tier_atk = float(td.get("atk", 1.0))
	_tier_reach = float(td.get("reach", 1.0))
	_tier_speed = float(td.get("speed", 1.0))
	skill = str(td.get("skill", "none"))
	var el := str(td.get("element", "none"))
	if el == "none":
		el = element
	if el == "none" and skill in ELEMENT_SKILLS:
		el = skill
	_weapon_element = el
	if skill == "range":
		_tier_reach *= 1.15
	moves.time_scale = _time_scale()

func _time_scale() -> float:
	var s := _tier_speed * _phase_speed
	if skill == "attack_speed":
		s *= 1.12
	if statuses.has("haste"):
		s *= 1.2
	return s

## Changes the weapon tier at run time (shop, pickup).
func set_tier(i: int) -> void:
	tier = clampi(i, 0, 3)
	_apply_tier()
	if body != null and body.has_method("set_tier"):
		body.call("set_tier", tier)

## Creates the visible body (or takes one that prebuild_body made during loading). Battle calls it; tests skip it.
func build_body() -> void:
	var key := "%s:%s:%d" % [hero_id, body_id, tier]
	var pool: Array = _body_pool.get(key, [])
	if not pool.is_empty():
		body = pool.pop_back()
	else:
		body = FighterBody.new()
		body.call("setup", body_data(data, body_id), weapon, tier)
	body.position = Vector3.ZERO
	body.rotation = Vector3.ZERO
	body.scale = Vector3.ONE
	body.visible = true
	if body.has_method("reset_for_spawn"):
		body.call("reset_for_spawn")
	add_child(body)

## Data for FighterBody: the hero data (moves, stance, weapon) with the look of the body `body_id` (id = mesh, palette,
## appearance, height). Generic officers use bodies `officer_<kingdom>_<type>` while their moves come from a donor hero.
static func body_data(donor: Dictionary, body_id_: String) -> Dictionary:
	if body_id_ == "":
		return donor
	var b := GameData.hero(body_id_)
	if b.is_empty():
		return donor
	var d := donor.duplicate()
	for k in ["id", "palette", "appearance", "height", "gender", "kingdom"]:
		if b.has(k):
			d[k] = b[k]
	return d

## Builds a body ahead of time (officers that arrive by event: their first frame must not stall the game).
static func prebuild_body(hero_id_: String, tier_: int, body_id_ := "") -> void:
	var d := GameData.hero(hero_id_)
	if d.is_empty():
		return
	var key := "%s:%s:%d" % [hero_id_, body_id_, clampi(tier_, 0, 3)]
	var b := FighterBody.new()
	b.call("setup", body_data(d, body_id_), GameData.weapon(str(d.get("weapon", hero_id_))), clampi(tier_, 0, 3))
	var pool: Array = _body_pool.get(key, [])
	pool.append(b)
	_body_pool[key] = pool

## Puts every prebuilt body under `parent` (side by side from `at`) and poses it once, so that its shaders compile while it is drawn.
static func show_pool(parent: Node3D, at: Vector3) -> Array:
	var out: Array = []
	var n := 0
	for key in _body_pool:
		for b in _body_pool[key]:
			if is_instance_valid(b) and (b as Node).get_parent() == null:
				parent.add_child(b)
				(b as Node3D).position = at + Vector3(0.45 * float(n % 8) - 1.6, 0.0, -0.3 * float(floori(float(n) / 8.0)))
				b.call("tick", 0.016, {"mode": "free"})
				out.append(b)
				n += 1
	return out

## Takes the bodies of show_pool away again (they stay in the pool for the officers that arrive later).
static func hide_pool(list: Array) -> void:
	for b in list:
		if is_instance_valid(b):
			if (b as Node).get_parent() != null:
				(b as Node).get_parent().remove_child(b)
			(b as Node3D).position = Vector3.ZERO
			(b as Node3D).rotation = Vector3.ZERO
			(b as Node3D).scale = Vector3.ONE
			(b as Node3D).visible = true
			if b.has_method("reset_for_spawn"):
				b.call("reset_for_spawn")

## Frees the bodies that nobody used (end of the battle).
static func clear_body_pool() -> void:
	for key in _body_pool:
		for b in _body_pool[key]:
			if is_instance_valid(b):
				(b as Node).free()
	_body_pool.clear()

func scale_hp(m: float) -> void:
	hp_max *= m
	hp *= m

func heal(x: float) -> void:
	if not alive() or x <= 0.0:
		return
	hp = minf(hp_max, hp + x)
	events.append({"type": "heal", "amount": x})

## Called by BattleCore after a hit of this fighter landed: musou gauge, lifesteal, heal on KO.
func on_dealt(h: Dictionary, soldiers: int, fighters: int, kos: int, officer_kos: int) -> void:
	add_gauge(0.55 * float(soldiers) + 1.2 * float(fighters))
	var dealt := float(h.get("dmg", 0.0)) * float(soldiers + fighters)
	if skill == "lifesteal" and dealt > 0.0:
		heal(dealt * 0.04)
	if skill == "heal_on_ko" and (kos > 0 or officer_kos > 0):
		heal(1.5 * float(kos) + 6.0 * float(officer_kos))

## Musou gauge gain. No gain during a musou cast.
func add_gauge(x: float) -> void:
	if moves.cur == "MU" or moves.cur == "MF":
		return
	var g := _gauge_gain * (1.5 if skill == "musou_gain" else 1.0)
	gauge = clampf(gauge + x * g, 0.0, 100.0)

func grant_invulnerable(secs: float) -> void:
	_inv_t = maxf(_inv_t, secs)

# ---- effects anchors (docs/FX_CATALOG.md section 3) -----------------------------------------------

## World position of root feet chest head hand_r hand_l tip base target. Uses the body when it exists.
func fx_anchor(aname: String) -> Vector3:
	if body != null:
		var v: Variant = null
		match aname:
			"chest", "head":
				v = body.call("bone_pos", aname) if body.has_method("bone_pos") else null
			"tip":
				v = body.call("weapon_tip", 0) if body.has_method("weapon_tip") else null
			"base":
				v = body.call("weapon_base", 0) if body.has_method("weapon_base") else null
			"hand_r", "hand_l":
				v = body.call("hand_pos", aname.substr(5)) if body.has_method("hand_pos") else null
		if v is Vector3:
			return v
	var h := float(data.get("height", 1.0))
	match aname:
		"chest", "hand_r", "hand_l", "base":
			return position + Vector3(0.0, 1.25 * h, 0.0)
		"head":
			return position + Vector3(0.0, 1.7 * h, 0.0)
		"tip":
			return position + Vector3(sin(yaw), 1.1 * h, cos(yaw)) * 1.2
		"target":
			return position + Vector3(sin(yaw) * 3.0, 1.2 * h, cos(yaw) * 3.0)
	return position

## SwordTrail nodes of the body ([0] right hand weapon, [1] left); empty without a body.
func fx_trails() -> Array:
	if body != null and body.has_method("fx_trails"):
		return body.call("fx_trails")
	return []

func fx_ghost_mesh() -> Mesh:
	if body != null and body.has_method("fx_ghost_mesh"):
		return body.call("fx_ghost_mesh")
	return null

# ---- queries -------------------------------------------------------------------------------------

func pos2() -> Vector2:
	return Vector2(position.x, position.z)

func forward2() -> Vector2:
	return Vector2(sin(yaw), cos(yaw))

func vel2() -> Vector2:
	return Vector2(_vel.x + _push.x, _vel.z + _push.z)

func alive() -> bool:
	return hp > 0.0 and state != St.DEAD

func airborne() -> bool:
	return position.y > 0.0 or vy > 0.0      # a fall that ends in 0..0.01 m must still land (never stuck in LAUNCH)

func can_act() -> bool:
	return alive() and (state == St.FREE or state == St.MOVE)

func invulnerable() -> bool:
	if _inv_t > 0.0 or state == St.GETUP:
		return true
	if state == St.DODGE:
		return st_t < (0.34 if player else 0.26)
	if state == St.MOVE and moves.cur != "" and moves.hold_left <= 0.0:
		var iw: Array = moves.move(moves.cur)["invuln"]
		if iw.size() == 2 and moves.t >= float(iw[0]) and moves.t <= float(iw[1]):
			return true
	return player and (moves.cur == "MU" or moves.cur == "MF")

func in_musou() -> bool:
	return moves.cur == "MU" or moves.cur == "MF"

## Seconds until the fighter is free again (not in a move, reaction or knockdown). 0 if free.
func recover_left() -> float:
	match state:
		St.MOVE:
			return moves.time_left()
		St.DODGE, St.REACT, St.STUN:
			return maxf(0.0, st_dur - st_t)
		St.LAUNCH:
			var up := maxf(vy, 0.0)
			var land := (vy + sqrt(vy * vy + 2.0 * GRAVITY * maxf(position.y, 0.0))) / GRAVITY
			return maxf(land, up / GRAVITY) + DOWN_T + GETUP_T
		St.DOWN:
			return maxf(0.0, st_dur - st_t) + GETUP_T
		St.GETUP:
			return maxf(0.0, st_dur - st_t)
		St.DEAD:
			return 99.0
	return 0.0

## (time of the first hit, time of the last hit) in move seconds of the running move, else (-1, -1).
func strike_window() -> Vector2:
	if state != St.MOVE or moves.cur == "":
		return Vector2(-1.0, -1.0)
	var m: Dictionary = moves.move(moves.cur)
	return Vector2(float(m["first_hit"]), float(m["last_hit"]))

## Real seconds until the next hit of the running move; INF when there is none.
func next_hit_in() -> float:
	if state != St.MOVE or moves.cur == "":
		return INF
	var best := INF
	for h in moves.move(moves.cur)["hits"]:
		if float(h["t"]) > moves.t:
			best = minf(best, (float(h["t"]) - moves.t) / maxf(moves.time_scale, 0.05))
	return best + moves.hold_left if best != INF else INF

## Summary of a move with the weapon applied: reach scaled, times in real seconds.
func move_info(id: String) -> Dictionary:
	var i: Dictionary = moves.info(id).duplicate()
	if i.is_empty():
		return i
	var ts := maxf(moves.time_scale, 0.05)
	i["reach"] = float(i["reach"]) * _tier_reach
	for k in ["dur", "cancel", "first_hit", "last_hit"]:
		i[k] = float(i[k]) / ts
	i["dmg"] = float(i["dmg"]) * _atk_total()
	i["dist"] = float(i["dist"]) * _tier_reach
	return i

func face_toward(p: Vector2) -> void:
	if state == St.FREE or (state == St.MOVE and moves.hold_left > 0.0):
		var d := p - pos2()
		if d.length() > 0.01:
			yaw = atan2(d.x, d.y)

func _atk_total() -> float:
	var m := _stat_atk * level * _tier_atk * dmg_out * duel_out * _rage()
	if statuses.has("atk_up"):
		m *= 1.3
	if statuses.has("rage"):
		m *= 1.2
	return m

## Outgoing damage multiplier of hero.rage {"steps": [[hp fraction, multiplier], ...]} (the last step that applies wins).
## Also sets rage_level 0..2 for the body.
func _rage() -> float:
	var r: Variant = data.get("rage", null)
	if not (r is Dictionary):
		return 1.0
	var m := 1.0
	var lvl := 0
	var f := hp / maxf(hp_max, 1.0)
	var steps: Array = (r as Dictionary).get("steps", [])
	for i in steps.size():
		var s: Array = steps[i]
		if f < float(s[0]):
			m = float(s[1])
			lvl = mini(i + 1, 2)
	rage_level = lvl
	return m

func _def_total() -> float:
	var m := _stat_def * level
	if statuses.has("def_up"):
		m *= 1.35
	if skill == "armor":
		m /= 0.85
	return m

func take_events() -> Array:
	var out := events
	events = []
	return out

# ---- input ---------------------------------------------------------------------------------------

## Every frame: desired movement in world space (length <= 1), guard held, musou held.
func command(move: Vector3, guard: bool, musou_held: bool) -> void:
	_cmd_move = Vector3(move.x, 0.0, move.z).limit_length(1.0)
	_cmd_guard = guard
	_cmd_musou = musou_held

## "light", "heavy", "jump", "dodge", "musou". Kept in a short buffer and used in tick().
func press(kind_: String) -> void:
	if _inbox.size() >= 6:
		_inbox.remove_at(0)
		_inbox_age.remove_at(0)
	_inbox.append(kind_)
	_inbox_age.append(0.0)

## Soft push (fighters against each other). Never into a wall.
func push(d: Vector2) -> void:
	position.x += d.x
	position.z += d.y
	if nav != null:
		var q := nav.clamp_pos(pos2(), radius)
		position.x = q.x
		position.z = q.y

func _drain_inbox(dt: float) -> void:
	var i := 0
	var attack_wait := false      # an attack press that cannot be used yet holds back the later attack presses (order is kept)
	while i < _inbox.size():
		_inbox_age[i] += dt
		var is_attack := _inbox[i] == "light" or _inbox[i] == "heavy"
		var used := false
		if not (is_attack and attack_wait):
			used = _try_press(_inbox[i])
			if is_attack and not used:
				attack_wait = true
		if used or _inbox_age[i] > BUFFER_T:
			_inbox.remove_at(i)
			_inbox_age.remove_at(i)
			if not alive():
				return
		else:
			i += 1

func _try_press(k: String) -> bool:
	match k:
		"light", "heavy":
			return _try_attack(k)
		"jump":
			return _try_jump()
		"dodge":
			return _try_dodge()
		"musou":
			return _try_musou()
	return true

func _try_attack(k: String) -> bool:
	if state == St.MOVE:
		if in_musou():
			return true
		if airborne():
			return _start_move("", k, true)
		if moves.queued == k or moves.next_id(k) == "":
			return false         # nothing to queue now: the press waits in the buffer (a third quick press is not lost)
		moves.press(k)
		return true
	if state == St.DODGE:
		if st_t >= 0.10 and moves.has("DA") and moves.is_allowed("DA"):
			return _start_move("DA", k, false)
		return false
	if state != St.FREE:
		return false
	if airborne():
		return _start_move("", k, true)
	if _since_dodge < 0.25 and moves.has("DA") and moves.is_allowed("DA"):
		return _start_move("DA", k, false)
	if k == "heavy" and bool(data.get("da_run", false)) and _sprint_t >= 0.7 and moves.has("DA") and moves.is_allowed("DA"):
		return _start_move("DA", k, false)
	return _start_move("", k, false)

## Starts a move: id given = that move, else the ground or air move for the press kind. False when nothing started.
func _start_move(id: String, k: String, air: bool) -> bool:
	if id == "DA" and state == St.DODGE:
		_inv_t = maxf(_inv_t, 0.10)       # the dash cut keeps the invulnerability of the dodge for a moment
	var prev := moves.cur
	var n0 := moves.starts
	var ev: Array = []
	if id != "":
		ev = moves.start(id, moves.hold_for(id, false))
	elif air:
		ev = moves.press_air(k)
	else:
		ev = moves.press(k)
	if moves.starts == n0:
		return false
	if prev != "" and prev != moves.cur:
		events.append({"type": "move_end", "move": prev})
	return _begin_move(ev)

## Starts a move at once from any state (tools and tests: the autoplay harness plays every move of the hero this way).
## Air moves start 2.2 m up; MU needs the full bar and is started like a musou press. Returns false when nothing started.
func play_move(id: String) -> bool:
	if not moves.has(id) or not alive():
		return false
	if state == St.MOVE:
		_end_move()
	state = St.FREE
	st_t = 0.0
	if id == "MU":
		gauge = 100.0
		return _try_musou()
	if id == "JL" or id == "JH":
		position.y = maxf(position.y, 2.2)
		vy = 0.0
	return _begin_move(moves.start(id, 0.0))

func _try_jump() -> bool:
	if state == St.MOVE:
		if not moves.in_recovery() or in_musou() or airborne():
			return false
		_end_move()
	elif state != St.FREE:
		return false
	if airborne():
		return true
	guarding = false
	vy = Horse.JUMP_VEL if mounted else JUMP_V
	events.append({"type": "jump"})
	return true

func _try_dodge() -> bool:
	if state == St.FREE:
		if airborne():
			return true
	elif state == St.MOVE:
		if in_musou():
			return true
		_end_move()
	elif state == St.REACT:
		if st_t < REACT_CANCEL:
			return false
	elif state == St.STUN:
		if st_t < STUN_CANCEL or stun_kind == "freeze":
			return false
	elif state == St.LAUNCH:
		if st_t < LAUNCH_CANCEL:
			return false
		_air_recover()
		return true
	elif state == St.DOWN:
		return false
	elif state != St.GETUP:
		return true
	guarding = false
	stun_kind = ""
	_dodge_dir = _cmd_move if _cmd_move.length() > 0.1 else Vector3(sin(yaw), 0.0, cos(yaw))
	_dodge_dir = _dodge_dir.normalized()
	yaw = atan2(_dodge_dir.x, _dodge_dir.z)
	state = St.DODGE
	st_t = 0.0
	st_dur = DODGE_T
	events.append({"type": "dodge", "dir": _dodge_dir})
	return true

func _try_musou() -> bool:
	if not alive() or gauge < MUSOU_START or in_musou() or not moves.has("MU") or not moves.is_allowed("MU"):
		return true
	if state == St.LAUNCH or state == St.DOWN or state == St.DEAD:
		return false
	if state == St.REACT and st_t < REACT_CANCEL:
		return false
	if state == St.STUN and (st_t < STUN_CANCEL or stun_kind == "freeze"):
		return false
	if state == St.MOVE:
		_end_move()
	if mounted:
		dismount(false)
	guarding = false
	_cmd_musou = true
	_vel = Vector3.ZERO
	_musou_active = true
	events.append({"type": "musou_start"})
	var ev := moves.musou_begin(moves.hold_for("MU", false))
	return _begin_move(ev)

func _air_recover() -> void:
	state = St.FREE
	st_t = 0.0
	vy = minf(vy, -3.0)
	_inv_t = 0.3
	_launch_immune = true
	events.append({"type": "recover"})

# ---- moves ---------------------------------------------------------------------------------------

## Starts the state MOVE from the events of MoveSet.press/start. Returns false when nothing started.
func _begin_move(ev: Array) -> bool:
	if ev.is_empty() and moves.cur == "":
		return false
	state = St.MOVE
	st_t = 0.0
	guarding = false
	_face_for_move()
	strike_started.emit(self, moves.cur)
	events.append({"type": "move_start", "move": moves.cur})
	if moves.cur == "MF":
		events.append({"type": "musou_finisher"})
	_handle_events(ev)
	return true

func _end_move() -> void:
	if moves.cur != "":
		var id := moves.cur
		moves.stop()
		events.append({"type": "move_end", "move": id})
		if id == "MU" or id == "MF":
			_musou_end()
	state = St.FREE
	st_t = 0.0
	tele_left = 0.0

func _musou_end() -> void:
	if _musou_active:
		_musou_active = false
		events.append({"type": "musou_end"})

## Turns toward the lock-on target, the AI facing, or the stick when a new attack starts (the turn rule).
func _face_for_move() -> void:
	if mounted and _vel.length() > 1.2:
		return
	if player:
		var to_target := _lock_dir()
		if to_target != Vector2.ZERO and (_cmd_move.length() < 0.2 or Vector2(_cmd_move.x, _cmd_move.z).normalized().dot(to_target) > -0.2):
			yaw = atan2(to_target.x, to_target.y)
		elif _cmd_move.length() > 0.2:
			yaw = atan2(_cmd_move.x, _cmd_move.z)
	elif face_dir != Vector2.ZERO:
		yaw = atan2(face_dir.x, face_dir.y)

func _lock_dir() -> Vector2:
	if lock_target == null or not lock_target.alive():
		return Vector2.ZERO
	var d := lock_target.pos2() - pos2()
	if d.length() < 0.1 or d.length() > 14.0:
		return Vector2.ZERO
	return d.normalized()

func _tele_kind(id: String) -> String:
	if id == "MU" or id == "MF":
		return "musou"
	var i := moves.info(id)
	if i.is_empty():
		return "light"
	if bool(i["gbreak"]) or _unbl.has(id):
		return "unblockable"
	return "heavy" if bool(i["heavy"]) else "light"

func _handle_events(ev: Array) -> void:
	for e in ev:
		match str(e["type"]):
			"hit":
				_emit_hit(e)
				_queue_echo(e)
			"fx":
				events.append({"type": "fx", "e": e["e"]})
			"sfx":
				events.append({"type": "sfx", "e": e["e"]})
			"freeze":
				events.append({"type": "freeze", "dur": e["dur"], "fx": e["fx"]})
			"proj":
				_spawn_proj(e["p"], str(e.get("move", moves.cur)))
				_queue_echo(e)
			"telegraph":
				_tele_total = float(e["time"])
				tele_left = _tele_total
				events.append({"type": "telegraph", "move": e["move"], "time": e["time"], "kind": _tele_kind(str(e["move"]))})
			"chain":
				_on_chain(e)
			"end":
				var id := str(e["move"])
				events.append({"type": "move_end", "move": id})
				if id == "MU" or id == "MF":
					_musou_end()
				if state == St.MOVE:
					state = St.FREE
					st_t = 0.0

# ---- hit `grab` / `throw` -----------------------------------------------------------------------------

## Held by `by` for `secs`: stunned, stands 1.2 m in front of the holder and faces it, until the time is over, the holder stops
## its move or dies, a `throw` hit of the holder lands, or the victim leaves the stun (the player dodges out after STUN_CANCEL).
func hold(by: Fighter, secs: float) -> void:
	if not alive() or by == null or by == self:
		return
	held_by = by
	_held_t = secs
	_enter_stun(secs, "grab")

## Stops all motion (a teleport by the Director must not carry the old speed, push or pull along).
func reset_motion() -> void:
	_vel = Vector3.ZERO
	_push = Vector3.ZERO
	_pull_left = 0.0
	vy = 0.0
	position.y = 0.0
	if held_by != null:
		release_hold()

func release_hold() -> void:
	held_by = null
	_held_t = 0.0
	if state == St.STUN and stun_kind == "grab":
		st_dur = st_t

func _tick_hold(dt: float) -> void:
	if held_by == null:
		return
	_held_t -= dt
	if not is_instance_valid(held_by) or not held_by.alive() or held_by.state != St.MOVE or _held_t <= 0.0 or state != St.STUN or stun_kind != "grab":
		release_hold()
		return
	var want := held_by.pos2() + held_by.forward2() * 1.2
	var k := 1.0 - exp(-24.0 * dt)
	position.x = lerpf(position.x, want.x, k)
	position.z = lerpf(position.z, want.y, k)
	var face := held_by.pos2() - pos2()
	if face.length() > 0.05:
		yaw = lerp_angle(yaw, atan2(face.x, face.y), 1.0 - exp(-14.0 * dt))

# ---- boss block (hero `boss`: phases, unblockable, openings, summon) -------------------------------------

## BattleCore.spawn_officer calls this once: from now the phases of the `boss` block rule the moves of this officer.
## The phase dictionary now ({} without a boss block or before start_boss): `hp` (fraction where it starts), `moves` (ids the AI may start), `speed`, `mu_loops`.
func start_boss() -> void:
	if not _boss.is_empty() and not player and boss_phase < 0:
		_set_phase(0, false)

func boss_info() -> Dictionary:
	if boss_phase < 0:
		return {}
	return (_boss["phases"] as Array)[boss_phase]

## Phase `i`: reachable moves, move and walk speed, musou loop count, doubled strikes.
func _set_phase(i: int, announce: bool) -> void:
	var ph: Dictionary = (_boss["phases"] as Array)[i]
	boss_phase = i
	var allowed := {}
	for id in ph.get("moves", []):
		allowed[str(id)] = true
	moves.allowed = allowed
	moves.mu_loop_cap = int(ph.get("mu_loops", 0))
	_phase_speed = maxf(0.3, float(ph.get("speed", 1.0)))
	_double = ph.get("double", {}) as Dictionary
	if announce:
		events.append({"type": "boss_phase", "index": i, "hp": hp / maxf(hp_max, 1.0)})

func _opening_now() -> Dictionary:
	if _openings.is_empty() or state != St.MOVE or moves.cur == "":
		return {}
	for o in _openings:
		if str(o["move"]) == moves.cur and moves.t >= float(o["from"]) and moves.t <= float(o["to"]):
			return o
	return {}

## Phase by hp, summon calls at their move time, repeated strikes of `double`.
func _tick_boss(dt: float) -> void:
	if boss_phase < 0 or player or not alive():
		return
	var frac := hp / maxf(hp_max, 1.0)
	var phases: Array = _boss["phases"]
	var want := 0
	for i in phases.size():
		if frac <= float(phases[i].get("hp", 1.0)) + 0.0001:
			want = i
	if want != boss_phase:
		_set_phase(want, want > boss_phase)
	for k in _sum_cd.keys():
		_sum_cd[k] = maxf(0.0, float(_sum_cd[k]) - dt)
	var sm: Dictionary = _boss.get("summon", {})
	if state == St.MOVE and sm.has(moves.cur) and moves.hold_left <= 0.0:
		var s: Dictionary = sm[moves.cur]
		if _sum_starts != moves.starts:
			_sum_starts = moves.starts
			_sum_prev_t = -1.0
		if _sum_prev_t < float(s.get("t", 0.0)) and moves.t >= float(s.get("t", 0.0)) and float(_sum_cd.get(moves.cur, 0.0)) <= 0.0:
			_sum_cd[moves.cur] = float(s.get("cooldown", 12.0))
			events.append({"type": "summon", "unit": str(s.get("unit", "")), "count": int(s.get("count", 4)), "max_alive": int(s.get("max_alive", 8)), "move": moves.cur})
		_sum_prev_t = moves.t
	var i := 0
	while i < _echo.size():
		_echo[i]["t"] = float(_echo[i]["t"]) - dt
		if float(_echo[i]["t"]) <= 0.0:
			var en: Dictionary = _echo[i]
			_echo.remove_at(i)
			if state == St.MOVE and moves.starts == int(en["starts"]):
				_echoing = true
				_handle_events([en["e"]])
				_echoing = false
			continue
		i += 1

## Phase `double` {move: {count, gap}}: the strike events of that move repeat `count - 1` times, `gap` seconds apart.
func _queue_echo(e: Dictionary) -> void:
	if _echoing or _double.is_empty():
		return
	var d: Variant = _double.get(str(e.get("move", moves.cur)), null)
	if not (d is Dictionary):
		return
	for n in range(1, int((d as Dictionary).get("count", 2))):
		_echo.append({"t": float((d as Dictionary).get("gap", 0.5)) * n, "e": e, "starts": moves.starts})

func _on_chain(e: Dictionary) -> void:
	var to := str(e["move"])
	events.append({"type": "move_end", "move": e["from"]})
	events.append({"type": "move_start", "move": to})
	strike_started.emit(self, to)
	if to == "MF":
		events.append({"type": "musou_finisher"})
	else:
		_face_for_move()

func _emit_hit(e: Dictionary) -> void:
	var id := str(e["move"])
	var h := _make_hit(e["h"], id)
	if bool(h.get("grab", false)):           # hit `grab`: the victim is held until the `throw` hit of the move, else until its last hit
		var hl: Array = moves.move(id)["hits"]
		var i0 := int(e["index"])
		var t0 := float(hl[i0]["t"])
		var t1 := t0
		for k in range(i0 + 1, hl.size()):
			t1 = float(hl[k]["t"])
			if bool(hl[k].get("throw", false)):
				break
		h["hold"] = maxf(0.3, (t1 - t0) / maxf(moves.time_scale, 0.05) + 0.12)
	var fwd := forward2()
	if float(h.get("yaw", 0.0)) != 0.0:      # hit `yaw` (deg, positive = toward the left) turns the shape around the attacker
		fwd = fwd.rotated(-deg_to_rad(float(h["yaw"])))
	events.append({"type": "hit", "h": h, "origin": pos2(), "forward": fwd, "move": id, "index": e["index"], "last": e["last"]})
	if skill == "wave_on_h4" and id == "H4":
		_spawn_proj({"t": 0.0, "kind": "wave", "speed": 16.0, "life": 0.6, "radius": 0.9, "count": 1, "spread": 0.0, "pierce": true,
			"dmg": float(e["h"]["dmg"]) * 0.6, "knock": 4.0, "launch": 0.0, "homing": 0.0, "color": "fx"}, id)

func _make_hit(raw: Dictionary, id: String) -> Dictionary:
	var h := raw.duplicate()
	var heavy := id.begins_with("H") or float(raw["dmg"]) >= 30.0
	var mult := _atk_total()
	var crit := false
	if skill == "critical_ko" and rng.randf() < 0.12:
		crit = true
		mult *= 1.8
	var rm := _tier_reach * reach_mult
	if _counter_starts == moves.starts:      # the hit of a guard counter
		mult *= _counter_mult
	h["dmg"] = float(raw["dmg"]) * mult
	h["range"] = float(raw["range"]) * rm
	h["from"] = float(raw["from"]) * rm
	h["offset"] = float(raw["offset"]) * rm
	var el := str(raw.get("element", _weapon_element))
	h["element"] = el
	if el == "wind":
		h["knock"] = float(raw["knock"]) * 1.3
	var gb := float(raw["break"])
	if skill == "guard_break" and heavy:
		gb += 30.0
	h["break"] = gb
	h["gbreak"] = gb
	h["guard_break"] = gb >= 100.0
	h["heavy"] = heavy
	h["musou"] = id == "MU" or id == "MF"
	h["unblockable"] = bool(raw.get("unblockable", false)) or _unbl.has(id)
	h["crit"] = crit
	h["team"] = team
	h["move"] = id
	h["src"] = self
	h["status"] = _roll_status(raw, el, id, heavy)
	return h

func _roll_status(raw: Dictionary, el: String, id: String, heavy: bool) -> String:
	if str(raw.get("status", "")) != "":
		return str(raw["status"])
	if not STATUS_OF.has(el):
		return ""
	var chance := 0.2
	if id == "MU" or id == "MF":
		chance = 0.8
	elif heavy:
		chance = 0.45
	if not (skill in ELEMENT_SKILLS):
		chance *= 0.5
	return str(STATUS_OF[el]) if rng.randf() < chance else ""

func _spawn_proj(p: Dictionary, id: String) -> void:
	var q := p.duplicate()
	var off: Array = p.get("offset", [0.0, 1.2, 0.9])
	var local := Vector3(float(off[0]), float(off[1]), float(off[2]))
	var f2 := forward2().rotated(-deg_to_rad(float(p.get("yaw", 0.0))))
	var right := Vector2(f2.y, -f2.x)
	var origin := Vector3(position.x + right.x * local.x + f2.x * local.z, position.y + local.y, position.z + right.y * local.x + f2.y * local.z)
	var raw := {"dmg": float(p.get("dmg", 10.0)), "knock": float(p.get("knock", 3.0)), "launch": float(p.get("launch", 0.0)),
		"stun": float(p.get("stun", 0.4)), "stop": float(p.get("stop", 0.02)), "break": float(p.get("break", 0.0)), "range": 0.5,
		"from": 0.0, "offset": 0.0, "shape": "circle", "arc": 180.0, "width": 1.0, "inner": 0.0, "ground": false,
		"element": p.get("element", _weapon_element), "status": p.get("status", "")}
	var h := _make_hit(raw, id)
	h["range"] = float(p.get("radius", 0.6))
	h["offset"] = 0.0
	q["color"] = str(p.get("color", "fx"))
	events.append({"type": "proj", "p": q, "origin": origin, "dir": f2, "h": h})

# ---- hits taken ----------------------------------------------------------------------------------

## Resolves a hit on this fighter. Returns "", "block", "armor", "hit", "launch" or "break".
func take_hit(h: Dictionary, from: Vector2, src: Node) -> String:
	if not alive() or invulnerable():
		if state == St.DODGE and alive() and (src != null or str(h.get("kind", "")) != "") and _perfect_cd <= 0.0 and float(h.get("dmg", 0.0)) > 0.0:
			_perfect_cd = 0.5
			events.append({"type": "perfect_dodge"})
		return ""
	if player and grace_t > 0.0:
		return ""
	if position.y > AIR_HIT_Y and state != St.LAUNCH and src == null and not (str(h.get("kind", "")) in ["arrow", "volley"]):
		return ""
	if state == St.DOWN and not bool(h.get("ground", false)):
		return ""
	var to := from - pos2()
	to = to.normalized() if to.length() > 0.001 else -forward2()
	if held_by != null and bool(h.get("throw", false)) and h.get("src", null) == held_by:
		release_hold()                     # the throw hit of the holder: the victim is free and flies with the knock of the hit
	if float(h.get("pull", 0.0)) > 0.0 and float(h.get("knock", 0.0)) < 0.0:
		h = h.duplicate()                  # `pull` draws the victim in; a negative knock must not add to it (soldiers read the knock only)
		h["knock"] = 0.0
	var dmg := float(h.get("dmg", 0.0)) * dmg_in * duel_in / _def_total()
	var op := _opening_now()
	if not op.is_empty():                  # boss opening: the weak window of a move
		dmg *= float(op.get("dmg_taken", 1.0))
	var bcap_key := ""
	var bcap_uid := -1
	if boss_cap != Vector2.ZERO and h.get("src", null) is Fighter and not (h["src"] as Fighter).player:
		var bsrc: Fighter = h["src"] as Fighter
		dmg = minf(dmg, (boss_cap.y if bool(h.get("musou", false)) else boss_cap.x) * hp_max)
		var bcap_lim: float = maxf(boss_cap.y, 0.60 * dmg_in / 0.85) * hp_max
		bcap_uid = bsrc.uid
		bcap_key = "%d:%d" % [bsrc.uid, bsrc.moves.starts]
		var win_sum := 0.0
		var hi := _boss_hits.size() - 1
		while hi >= 0:
			var rec: Dictionary = _boss_hits[hi]
			if _clock - float(rec["t"]) > 1.5:
				_boss_hits.remove_at(hi)
			elif int(rec["uid"]) == bcap_uid or str(rec["key"]) == bcap_key:
				win_sum += float(rec["dmg"])
			hi -= 1
		dmg = minf(dmg, maxf(0.0, bcap_lim - win_sum))
	var gb := maxf(float(h.get("break", 0.0)), float(h.get("gbreak", 0.0)))
	if bool(h.get("guard_break", false)):
		gb = maxf(gb, 100.0)
	if shield:                    # Director officer_set shield: no damage at all, a spark
		_armor_glow = 1.0
		return "armor"
	if guarding and state == St.FREE and to.dot(forward2()) > -0.1 and not bool(h.get("unblockable", false)):
		return _block(h, dmg, to, gb)
	if statuses.has("freeze"):
		dmg *= 1.4
		_remove_status("freeze")
		if state == St.STUN and stun_kind == "freeze":
			st_dur = st_t
	if bcap_key != "" and dmg > 0.0:
		_boss_hits.append({"t": _clock, "uid": bcap_uid, "key": bcap_key, "dmg": dmg})
	hp = maxf(minf(hp, hp_max * hp_floor), hp - dmg) if hp_floor > 0.0 else maxf(0.0, hp - dmg)
	_hurt_t = 0.25
	add_gauge(2.0)
	var launch := float(h.get("launch", 0.0))
	var stun := float(h.get("stun", 0.4))
	if hp <= 0.0:
		_die(h, to)
		took_hit.emit(self, dmg, "hit")
		return "launch" if launch >= LAUNCH_MIN else "hit"
	var st_id := str(h.get("status", ""))
	var result := ""
	if st_id != "":
		apply_status(st_id, _status_time(st_id), 1.0)
	if state == St.STUN and (stun_kind == "freeze" or stun_kind == "shock") and st_t < 0.01:
		result = "hit"      # the status already stunned the fighter
	else:
		result = _interrupt(h, to, launch, stun, gb)
	if float(h.get("pull", 0.0)) > 0.0 and (result == "hit" or result == "launch" or result == "break"):
		var gap := pos2().distance_to(from)          # hit `pull`: moved toward the origin, ending 1 m in front of it at the least
		_pull_left = minf(float(h["pull"]), maxf(0.0, gap - 1.0))
		_pull_dir = to
	took_hit.emit(self, dmg, result)
	return result

func _status_time(id: String) -> float:
	match id:
		"burn":
			return 4.0
		"poison":
			return 8.0
		"freeze":
			return 1.2
		"shock":
			return 0.4
		"slow":
			return 3.0
	return 3.0

## Armor level now: 0 none, 1 holds against ordinary hits, 2 holds against everything.
func _armor_now(h: Dictionary) -> int:
	var op := _opening_now()
	if not op.is_empty() and not bool(op.get("armor", false)):
		return 0                          # boss opening: no armor at all, also in musou
	var a := 0
	if state == St.MOVE and moves.cur != "" and moves.hold_left <= 0.0:
		a = int(moves.move(moves.cur)["armor"])
		var aw: Array = moves.move(moves.cur)["armor_win"]
		if aw.size() == 2 and (moves.t < float(aw[0]) or moves.t > float(aw[1])):
			a = 0                 # armor_win: armor only inside the window
		if in_musou():
			a = 2
		if moves.charging and moves.charge_stage >= int((moves.move(moves.cur)["charge"] as Dictionary)["armor_stage"]):
			a = 2
	if skill == "armor" and float(h.get("dmg", 0.0)) < 17.0:
		a = maxi(a, 1)
	if _chain_armor_t > 0.0:
		a = maxi(a, 1)
	if not player and _flinch_immune_t > 0.0:
		a = maxi(a, 1)
	if boss and float(h.get("stun", 0.4)) < 0.6 and float(h.get("launch", 0.0)) < LAUNCH_MIN:
		a = maxi(a, 1)
	if statuses.has("armor"):
		a = maxi(a, 1)
	return a

func _interrupt(h: Dictionary, to: Vector2, launch: float, stun: float, gb: float) -> String:
	var a := _armor_now(h)
	if state == St.LAUNCH:
		return _juggle(h, to, launch)
	if a >= 2 or (a == 1 and launch < 8.0 and stun < 1.0 and gb < 20.0):
		_armor_glow = 1.0
		return "armor"
	if state == St.DOWN:
		return "hit"
	if stun <= 0.0 and launch < LAUNCH_MIN and gb < 1.0:
		return "hit"     # damage only (fire, poison clouds): no reaction
	if launch >= LAUNCH_MIN and not _launch_immune:
		_enter_launch(launch, float(h.get("knock", 3.0)), to)
		return "launch"
	if bool(h.get("musou", false)) and gb >= 20.0:
		_enter_stun(0.9, "break")
		return "break"
	_enter_react(h, to, stun)
	return "hit"

func _block(_h: Dictionary, dmg: float, to: Vector2, gb: float) -> String:
	_block_t = BLOCK_T
	_push = Vector3(-to.x, 0.0, -to.y) * 2.6
	var perfect := _guard_t < PERFECT_T
	if gb >= 100.0:
		guard_hp = 0.0
	elif not perfect:
		guard_hp -= dmg * 1.5 + 4.0 + gb
	_guard_regen_t = 1.0
	if perfect:
		add_gauge(6.0)
		events.append({"type": "perfect"})
	else:
		add_gauge(3.0)
	if guard_hp <= 0.0:
		guard_hp = 0.0
		_enter_stun(0.9, "break")
		events.append({"type": "guard_break"})
		took_hit.emit(self, 0.0, "break")
		return "break"
	_guard_counter()
	took_hit.emit(self, 0.0, "block")
	return "block"

## Hero `guard_counter` {"move","from","dmg","cooldown"}: a blocked blow (not a guard break) starts that move at move time `from`,
## with dmg x `dmg`; then the fighter is free again.
func _guard_counter() -> void:
	var gc: Variant = data.get("guard_counter", null)
	if not (gc is Dictionary) or _counter_cd > 0.0 or state != St.FREE:
		return
	var id := str((gc as Dictionary).get("move", "H1"))
	if not moves.has(id):
		return
	_counter_cd = float((gc as Dictionary).get("cooldown", 1.5))
	_counter_mult = float((gc as Dictionary).get("dmg", 0.8))
	guarding = false
	var ev: Array = moves.start(id)
	moves.t = float((gc as Dictionary).get("from", 0.0))
	_counter_starts = moves.starts
	_begin_move(ev)

func _enter_react(h: Dictionary, to: Vector2, stun: float) -> void:
	var dur := clampf(stun, 0.2, 0.7)
	if player:
		dur = minf(dur, 0.5)
	# A hit inside a running reaction never extends it for the player (never locked: at most 0.5 s per reaction).
	var again := player and state == St.REACT
	if not again:
		_react_log.append(_clock)
		while _react_log.size() > 0 and _clock - _react_log[0] > CHAIN_WINDOW:
			_react_log.remove_at(0)
		if _react_log.size() >= 3:
			_chain_armor_t = CHAIN_ARMOR
			_react_log.clear()
		_cancel_for_hit()
		state = St.REACT
		st_t = 0.0
		st_dur = dur
	else:
		st_dur = maxf(st_dur, dur)
	_react_side = -_react_side
	_push = Vector3(-to.x, 0.0, -to.y) * _knock_speed(float(h.get("knock", 3.0)) * 1.4, 3.0, 7.0)
	# Hit direction in hero space: y > 0 means the hit came from the front.
	_react_local = Vector2(to.dot(Vector2(cos(yaw), -sin(yaw))), to.dot(forward2()))

## Push speed from a knock value, limited to lo..hi. A negative knock pulls toward the hit origin (the sign stays); 0 pushes nothing.
static func _knock_speed(k: float, lo: float, hi: float) -> float:
	if k == 0.0:
		return 0.0
	return clampf(k, lo, hi) if k > 0.0 else clampf(k, -hi, -lo)

func _enter_stun(dur: float, kind_: String) -> void:
	_cancel_for_hit()
	state = St.STUN
	st_t = 0.0
	st_dur = dur
	stun_kind = kind_
	_vel = Vector3.ZERO

func _enter_launch(power: float, knock: float, to: Vector2) -> void:
	_cancel_for_hit()
	state = St.LAUNCH
	st_t = 0.0
	st_dur = 0.0
	juggle_n = 1
	_launch_air_t = 0.0
	_launch_immune = false
	vy = power
	_vel = Vector3(-to.x, 0.0, -to.y) * _knock_speed(knock, 0.0, 12.0) * 0.9
	events.append({"type": "launched"})

func _juggle(h: Dictionary, to: Vector2, launch: float) -> String:
	juggle_n += 1
	_vel += Vector3(-to.x, 0.0, -to.y) * float(h.get("knock", 3.0)) * 0.3
	if juggle_n > JUGGLE_MAX or _launch_air_t > AIR_MAX:
		_launch_immune = true
		return "hit"
	var lift := maxf(launch, 2.5) * pow(0.8, float(juggle_n - 1))
	vy = maxf(vy, maxf(lift, 3.0))
	return "launch" if launch >= LAUNCH_MIN else "hit"

func _cancel_for_hit() -> void:
	if moves.cur != "":
		var id := moves.cur
		moves.stop()
		events.append({"type": "move_end", "move": id})
		if id == "MU" or id == "MF":
			_musou_end()
	guarding = false
	tele_left = 0.0

## Ends whatever the fighter does and makes it free (a scripted scene: the Director duel starts).
func cancel_for_scene() -> void:
	_cancel_for_hit()
	state = St.FREE
	st_t = 0.0
	vy = 0.0
	_vel = Vector3.ZERO
	_push = Vector3.ZERO

func _die(h: Dictionary, to: Vector2) -> void:
	_cancel_for_hit()
	state = St.DEAD
	st_t = 0.0
	dead_t = 0.0
	guarding = false
	var launch := float(h.get("launch", 0.0))
	_vel = Vector3(-to.x, 0.0, -to.y) * _knock_speed(float(h.get("knock", 3.0)), 2.0, 12.0) * 0.9
	if launch >= LAUNCH_MIN:
		vy = launch * 0.8
	events.append({"type": "defeat"})
	defeated.emit(self)

# ---- statuses ------------------------------------------------------------------------------------

func apply_status(id: String, secs: float, power := 1.0) -> bool:
	if not alive() or float(_status_immune.get(id, 0.0)) > 0.0:
		return false
	var had := statuses.has(id)
	match id:
		"burn":
			statuses["burn"] = maxf(float(statuses.get("burn", 0.0)), secs)
			_burn_dps = maxf(_burn_dps, 3.0 * power)
		"poison":
			statuses["poison"] = maxf(float(statuses.get("poison", 0.0)), secs)
			_poison_stacks = mini(3, _poison_stacks + 1)
		"freeze":
			var t_f := minf(secs, 0.7) if player else secs
			statuses["freeze"] = t_f
			_status_immune["freeze"] = t_f + 3.0
			if state != St.DEAD and not in_musou():
				_enter_stun(t_f, "freeze")
		"shock":
			var t_s := 0.3 if player else secs
			_status_immune["shock"] = t_s + 1.5
			if not in_musou() and state != St.DEAD and _armor_now({}) < 1:
				_enter_stun(t_s, "shock")
			events.append({"type": "chain_shock", "pos": pos2(), "dmg": 3.0 * power})
			return true
		_:
			statuses[id] = maxf(float(statuses.get(id, 0.0)), secs)
	if not had:
		events.append({"type": "status", "id": id, "on": true})
	return true

func _remove_status(id: String) -> void:
	if statuses.has(id):
		statuses.erase(id)
		events.append({"type": "status", "id": id, "on": false})
	if id == "burn":
		_burn_dps = 0.0
	elif id == "poison":
		_poison_stacks = 0

func _tick_statuses(dt: float) -> void:
	if statuses.is_empty() and _status_immune.is_empty():
		return
	for id in statuses.keys():
		var left: float = statuses[id]
		if left <= 0.0:
			continue
		left -= dt
		if left <= 0.0:
			_remove_status(str(id))
			if id == "freeze":
				statuses["slow"] = 2.0
				events.append({"type": "status", "id": "slow", "on": true})
		else:
			statuses[id] = left
	for id in _status_immune.keys():
		_status_immune[id] = float(_status_immune[id]) - dt
		if float(_status_immune[id]) <= 0.0:
			_status_immune.erase(id)
	var dot := 0.0
	if statuses.has("burn"):
		dot += _burn_dps * dt
	if statuses.has("poison"):
		dot += 1.5 * float(_poison_stacks) * dt
	dot *= dmg_in / _def_total()
	if statuses.has("regen") and alive():
		hp = minf(hp_max, hp + hp_max * 0.02 * dt)
	if dot > 0.0 and alive() and not invulnerable():
		hp = maxf(minf(hp, hp_max * hp_floor), hp - dot) if hp_floor > 0.0 else maxf(0.0, hp - dot)
		_dot_acc += dot
		_dot_report += dt
		if _dot_report >= 0.5:
			events.append({"type": "dot", "id": "burn" if statuses.has("burn") else "poison", "amount": _dot_acc})
			took_hit.emit(self, _dot_acc, "dot")      # damage_taken and the Director count it (half-second packets)
			_dot_acc = 0.0
			_dot_report = 0.0
		if hp <= 0.0:
			_die({"knock": 2.0, "launch": 0.0}, forward2())

func _speed_mult() -> float:
	var m := 1.0
	if statuses.has("slow"):
		m *= 0.65
	if statuses.has("speed_up"):
		m *= 1.25
	return m * speed_mult * walk_mult * _phase_speed

# ---- tick ----------------------------------------------------------------------------------------

func tick(dt: float) -> void:
	if dt <= 0.0:
		return
	_clock += dt
	moves.tele_scale = 0.0 if player else tele_scale
	moves.time_scale = _time_scale()
	moves.heavy_held = heavy_held and player
	_timers(dt)
	_tick_statuses(dt)
	if alive():
		if scripted == "":
			_drain_inbox(dt)
		match state:
			St.FREE:
				_tick_free(dt)
			St.MOVE:
				_tick_move(dt)
			St.DODGE:
				_tick_dodge(dt)
			St.REACT:
				_tick_react(dt)
			St.STUN:
				_tick_stun(dt)
			St.LAUNCH:
				_tick_launch(dt)
			St.DOWN:
				_tick_down(dt)
			St.GETUP:
				_tick_getup(dt)
	else:
		_tick_dead(dt)
	_tick_boss(dt)
	_tick_hold(dt)
	_integrate(dt)
	_locomotion(dt)
	_update_view(dt)

func _timers(dt: float) -> void:
	_hurt_t = maxf(0.0, _hurt_t - dt)
	_trample_cd = maxf(0.0, _trample_cd - dt)
	_spur_t = maxf(0.0, _spur_t - dt)
	_mount_hint_t = maxf(0.0, _mount_hint_t - dt)
	_block_t = maxf(0.0, _block_t - dt)
	grace_t = maxf(0.0, grace_t - dt)
	_inv_t = maxf(0.0, _inv_t - dt)
	_flinch_immune_t = maxf(0.0, _flinch_immune_t - dt)
	_chain_armor_t = maxf(0.0, _chain_armor_t - dt)
	_perfect_cd = maxf(0.0, _perfect_cd - dt)
	_counter_cd = maxf(0.0, _counter_cd - dt)
	_since_dodge += dt
	_armor_glow = maxf(0.0, _armor_glow - dt * 4.0)
	_guard_regen_t = maxf(0.0, _guard_regen_t - dt)
	if _guard_regen_t <= 0.0 and guard_hp < 100.0:
		guard_hp = minf(100.0, guard_hp + (10.0 if guarding else 18.0) * dt)
	_push = _push * exp(-9.0 * dt)
	st_t += dt

func _decay_air_vel(dt: float) -> void:
	_vel = _vel * exp(-1.5 * dt)

func _tick_mounted_drive(dt: float, sm: float) -> void:
	var m := _cmd_move
	if m.length() > 0.1 and scripted == "":
		var top := Horse.GALLOP_SPEED * sm
		_vel = _vel.lerp(m * top, 1.0 - exp(-9.0 * dt))
		if face_dir != Vector2.ZERO:
			yaw = lerp_angle(yaw, atan2(face_dir.x, face_dir.y), 1.0 - exp(-12.0 * dt))
		else:
			yaw = lerp_angle(yaw, atan2(m.x, m.z), 1.0 - exp(-8.0 * dt))
		if speed >= Horse.TRAMPLE_SPEED and not airborne() and _trample_cd <= 0.0:
			_trample_cd = 0.18
			var h_tr := {"dmg": 12.0 * _atk_total(), "knock": 6.5, "launch": 0.0, "shape": "circle", "radius": Horse.TRAMPLE_RADIUS,
				"heavy": false, "element": "none", "stop": 0.01}
			events.append({"type": "hit", "h": h_tr, "origin": pos2() + forward2() * 0.65, "forward": forward2()})
		if speed >= 5.5 and not airborne():
			var hs := int(_gait / PI)
			if hs != _hoof_step:
				_hoof_step = hs
				events.append({"type": "sfx", "e": {"key": "horse_gallop", "db": -6.0}})
				events.append({"type": "step", "speed": speed / Horse.GALLOP_SPEED})
	else:
		_vel = _vel.lerp(Vector3.ZERO, 1.0 - exp(-10.0 * dt))
		if face_dir != Vector2.ZERO and scripted == "":
			yaw = lerp_angle(yaw, atan2(face_dir.x, face_dir.y), 1.0 - exp(-12.0 * dt))

func _tick_free(dt: float) -> void:
	var m := _cmd_move
	guarding = _cmd_guard and not airborne() and scripted == ""
	if guarding:
		_guard_t += dt
	else:
		_guard_t = 0.0
	_sprint_t = _sprint_t + dt if (not guarding and not airborne() and speed > run_speed * 0.9) else 0.0
	var sm := _speed_mult()
	if guarding:
		_vel = m * GUARD_SPEED * sm
		var look := _lock_dir()
		if look == Vector2.ZERO and face_dir != Vector2.ZERO:
			look = face_dir.normalized()          # AI officers turn to their opponent while guarding
		if look != Vector2.ZERO:
			yaw = lerp_angle(yaw, atan2(look.x, look.y), 1.0 - exp(-10.0 * dt))
	elif mounted and scripted == "":
		_tick_mounted_drive(dt, sm)
	elif m.length() > 0.1 and scripted == "":
		var top := run_speed * sm
		_vel = m * top
		if face_dir != Vector2.ZERO:
			yaw = lerp_angle(yaw, atan2(face_dir.x, face_dir.y), 1.0 - exp(-12.0 * dt))
		else:
			yaw = lerp_angle(yaw, atan2(m.x, m.z), 1.0 - exp(-14.0 * dt))
	else:
		_vel = Vector3.ZERO
		if face_dir != Vector2.ZERO and scripted == "":
			yaw = lerp_angle(yaw, atan2(face_dir.x, face_dir.y), 1.0 - exp(-12.0 * dt))

func _tick_move(dt: float) -> void:
	var id := moves.cur
	if id == "":
		state = St.FREE
		return
	var m: Dictionary = moves.move(id)
	var holding := moves.hold_left > 0.0
	# The musou key and the bar
	if id == "MU":
		moves.mu_hold = _cmd_musou
		if not holding:
			gauge = maxf(0.0, gauge - MUSOU_DRAIN * dt)
		if gauge <= 0.0:
			moves.mu_hold = false
	# Guard cancels a move in its recovery (not musou)
	if _cmd_guard and not in_musou() and not airborne() and (moves.in_recovery() or moves.charging) and scripted == "":
		_end_move()        # guard also ends a charge in progress
		return
	var sm := _speed_mult()
	var ts := moves.time_scale
	if mounted and not in_musou() and scripted == "":
		tele_left = moves.hold_left if holding else 0.0
		_tick_mounted_drive(dt, sm)
	elif holding:
		_vel = Vector3.ZERO
		tele_left = moves.hold_left
		if face_dir != Vector2.ZERO:
			var want := atan2(face_dir.x, face_dir.y)
			yaw = rotate_toward(yaw, want, 4.0 * dt)
	else:
		tele_left = 0.0
		if id == "MU":
			if _cmd_move.length() > 0.1:
				var mu_spd := (maxf(MUSOU_MOVE_SPEED, maxf(run_speed * 1.38, float(m["lunge"]) * 1.45)) if player else maxf(float(m["lunge"]), run_speed * 1.15)) * sm
				_vel = _cmd_move * mu_spd
				yaw = lerp_angle(yaw, atan2(_cmd_move.x, _cmd_move.z), 1.0 - exp(-10.0 * dt))
			else:
				var drift := minf(float(m["lunge"]), 3.5) * sm
				_vel = Vector3(sin(yaw), 0.0, cos(yaw)) * drift
		elif moves.charging:
			_vel = _cmd_move * float((m["charge"] as Dictionary)["walk"]) * sm     # walks slowly while the charge is held
		elif bool(m["steer"]):
			_vel = _cmd_move * float(m["lunge"]) * ts * sm
		else:
			var lunge_v := _lunge_speed(m, ts * sm)
			var ldir := Vector2(sin(yaw), cos(yaw))
			if float(m["lunge_yaw"]) != 0.0:
				ldir = ldir.rotated(-deg_to_rad(float(m["lunge_yaw"])))
			_vel = Vector3(ldir.x, 0.0, ldir.y) * lunge_v
			if bool(m["turn"]) and moves.t < float(m["last_hit"]):
				var want_dir := Vector2(_cmd_move.x, _cmd_move.z)
				if face_dir != Vector2.ZERO:
					want_dir = face_dir
				if want_dir.length() > 0.2:
					yaw = rotate_toward(yaw, atan2(want_dir.x, want_dir.y), 7.0 * dt)
	_handle_events(moves.advance(dt))
	if moves.cur == "" and state == St.MOVE:
		state = St.FREE
		st_t = 0.0

## Lunge speed now (m/s, signed): lunge_path segments, else lunge inside the lunge_t windows, else lunge until the last hit.
func _lunge_speed(m: Dictionary, k: float) -> float:
	var path: Array = m["lunge_path"]
	if not path.is_empty():
		for s in path:
			if moves.t >= float(s[0]) and moves.t < float(s[1]):
				return float(s[2]) * k
		return 0.0
	var wins: Array = m["lunge_t"]
	if not wins.is_empty():
		for w in wins:
			if moves.t >= float(w[0]) and moves.t < float(w[1]):
				return float(m["lunge"]) * k
		return 0.0
	return float(m["lunge"]) * k if moves.t < float(m["last_hit"]) else 0.0

## Toggle mounting/dismounting the assigned warhorse (key C). Summons the horse if far away.
func mount_toggle() -> void:
	if not alive() or mount_horse == null or in_musou():
		return
	if mounted:
		dismount(false)
		return
	var dist := pos2().distance_to(mount_horse.pos2())
	if dist <= Horse.MOUNT_DIST:
		force_mount()
	else:
		mount_horse.summon(self)
		events.append({"type": "sfx", "e": {"key": "horse_neigh", "db": -2.0}})
		events.append({"type": "mount_msg", "text": "Summoning warhorse...", "text_cn": "呼喚戰馬中…"})

func force_mount() -> void:
	if not alive() or mount_horse == null or mounted:
		return
	if state == St.MOVE:
		_end_move()
	mounted = true
	guarding = false
	mount_horse.mounted_by = self
	mount_horse.summoning = false
	position = Vector3(mount_horse.position.x, 0.0, mount_horse.position.z)
	yaw = mount_horse.yaw
	_mount_hint_t = 3.0
	if mount_horse.body != null:
		mount_horse.body.trigger_rear()
	events.append({"type": "sfx", "e": {"key": "horse_neigh", "db": -2.0}})
	events.append({"type": "dodge", "dir": Vector3(sin(yaw), 0.0, cos(yaw))})

func dismount(forced := false) -> void:
	if not mounted:
		return
	mounted = false
	_spur_t = 0.0
	if mount_horse != null:
		mount_horse.mounted_by = null
		mount_horse.position = Vector3(position.x, 0.0, position.z)
		mount_horse.yaw = yaw
		var left := Vector2(-cos(yaw), sin(yaw))
		var land := pos2() + left * 1.25
		if nav != null:
			land = nav.clamp_pos(land, radius)
		position.x = land.x
		position.z = land.y
	if not forced:
		events.append({"type": "sfx", "e": {"key": "horse_snort", "db": -3.0}})
		events.append({"type": "dodge", "dir": Vector3(sin(yaw), 0.0, cos(yaw))})

func _tick_dodge(_dt: float) -> void:
	var k := st_t / DODGE_T
	var spd := (Horse.SPUR_SPEED if mounted else DODGE_SPEED) * _speed_mult() * (1.0 - k * 0.55)
	_vel = _dodge_dir * spd
	if st_t >= DODGE_T:
		state = St.FREE
		st_t = 0.0
		_since_dodge = 0.0
		_vel = _dodge_dir * (Horse.GALLOP_SPEED * 0.85) if mounted else Vector3.ZERO

func _tick_react(_dt: float) -> void:
	_vel = Vector3.ZERO
	if st_t >= GUARD_CANCEL and _cmd_guard and scripted == "":
		_finish_react()
		return
	if st_t >= st_dur:
		_finish_react()

func _finish_react() -> void:
	state = St.FREE
	st_t = 0.0
	if player:
		grace_t = GRACE_T
	else:
		_flinch_immune_t = FLINCH_IMMUNE

func _tick_stun(_dt: float) -> void:
	_vel = Vector3.ZERO
	if st_t >= st_dur:
		state = St.FREE
		st_t = 0.0
		if stun_kind == "break":
			guard_hp = 40.0
		if player:
			grace_t = 0.3
		else:
			_flinch_immune_t = FLINCH_IMMUNE
		stun_kind = ""

func _tick_launch(dt: float) -> void:
	_launch_air_t += dt
	_decay_air_vel(dt)

func _tick_down(_dt: float) -> void:
	_vel = Vector3.ZERO
	if st_t >= st_dur:
		state = St.GETUP
		st_t = 0.0
		st_dur = GETUP_T
		events.append({"type": "getup"})

func _tick_getup(_dt: float) -> void:
	_vel = Vector3.ZERO
	if st_t >= st_dur:
		state = St.FREE
		st_t = 0.0
		_flinch_immune_t = FLINCH_IMMUNE

func _tick_dead(dt: float) -> void:
	state = St.DEAD
	dead_t += dt
	_decay_air_vel(dt)
	if dead_t > 2.5:
		fade = clampf(1.0 - (dead_t - 2.5) / 1.5, 0.0, 1.0)

## True when a defeated officer may be removed from the battle.
func removable() -> bool:
	return state == St.DEAD and dead_t > 4.0

# ---- physics -------------------------------------------------------------------------------------

func _integrate(dt: float) -> void:
	var m: Dictionary = moves.move(moves.cur) if moves.cur != "" else EMPTY
	if airborne():
		if state == St.MOVE and not m.is_empty() and float(m["hang"]) > 0.0:
			# The falling slam waits for the raised pose, then drops fast.
			if moves.t < float(m["hang"]):
				vy = maxf(vy, 0.6)
			elif float(m["dive"]) > 0.0:
				vy = minf(vy, -float(m["dive"]))
		var fall := vy
		vy -= GRAVITY * dt
		position.y += vy * dt
		if position.y <= 0.0 and vy < 0.0:
			position.y = 0.0
			vy = 0.0
			_land(-fall, m)
	elif vy < 0.0:
		vy = 0.0
	var v := _vel + _push
	if state == St.DEAD or state == St.LAUNCH:
		v = _vel
	if _pull_left > 0.0:
		var ps := minf(_pull_left, 14.0 * dt)
		position.x += _pull_dir.x * ps
		position.z += _pull_dir.y * ps
		_pull_left -= ps
	position.x += v.x * dt
	position.z += v.z * dt
	if nav != null:
		var p := nav.clamp_pos(pos2(), radius)
		position.x = p.x
		position.z = p.y
	else:
		position.x = clampf(position.x, -60.0, 60.0)
		position.z = clampf(position.z, -60.0, 60.0)
	if not position.is_finite():
		position = Vector3.ZERO
	if not is_finite(yaw):
		yaw = 0.0
	rotation.y = yaw

func _land(impact: float, m: Dictionary) -> void:
	if state == St.LAUNCH:
		if hp > 0.0:
			state = St.DOWN
			st_t = 0.0
			st_dur = DOWN_T * (0.75 if player else 1.0)
			_launch_immune = false
			juggle_n = 0
			events.append({"type": "knockdown"})
		events.append({"type": "land", "power": clampf(impact / 10.0, 0.3, 1.5)})
		return
	if state == St.MOVE and not m.is_empty() and bool(m["end_on_land"]):
		_end_move()
	_launch_immune = false
	juggle_n = 0
	events.append({"type": "land", "power": clampf(impact / 12.0, 0.2, 1.0)})

func _locomotion(dt: float) -> void:
	var moving := state == St.FREE or state == St.DODGE or state == St.REACT or (mounted and state == St.MOVE) or (state == St.MOVE and moves.cur == "MU")
	var target := _vel.length() if moving else 0.0
	speed = lerpf(speed, target, 1.0 - exp(-12.0 * dt))
	if (state == St.FREE or (mounted and state == St.MOVE)) and not airborne():
		var r := clampf(speed / run_speed, 0.0, 1.0)
		if guarding:
			_gait = fmod(_gait + dt * speed * 3.0, TAU)
		else:
			_gait = fmod(_gait + dt * (2.2 if r < 0.06 else TAU * speed / 4.03), TAU)
		var foot := int(_gait / PI)
		if foot != _step_i and speed > 3.0 and not guarding and not mounted:
			events.append({"type": "step", "speed": speed / run_speed})
		_step_i = foot
	_update_phase()

func _update_phase() -> void:
	move_id = moves.cur
	move_t = moves.t
	move_dur = float(moves.move(moves.cur)["dur"]) if moves.cur != "" else 0.0
	match state:
		St.MOVE:
			phase = "musou" if in_musou() else "attack"
		St.DODGE:
			phase = "dodge"
		St.REACT, St.STUN, St.LAUNCH:
			phase = "hit"
		St.DOWN:
			phase = "down"
		St.GETUP:
			phase = "getup"
		St.DEAD:
			phase = "dead"
		_:
			if airborne():
				phase = "air"
			elif guarding:
				phase = "guard"
			elif speed > 1.0:
				phase = "run"
			else:
				phase = "idle"

# ---- view ----------------------------------------------------------------------------------------

func _mode() -> String:
	if scripted != "" and state == St.FREE:
		return scripted
	match state:
		St.MOVE:
			return "move"
		St.DODGE:
			return "dodge"
		St.REACT:
			return "react"
		St.STUN:
			return "stun"
		St.LAUNCH:
			return "launch"
		St.DOWN:
			return "down"
		St.GETUP:
			return "getup"
		St.DEAD:
			return "dead"
	if airborne():
		return "air"
	return "guard" if guarding else "free"

func _update_view(dt: float) -> void:
	if body == null:
		return
	var v := _view
	v["mode"] = _mode()
	v["move"] = moves.cur
	v["t"] = moves.t
	v["move_dur"] = move_dur
	v["speed"] = speed
	v["run_speed"] = run_speed
	v["vel"] = Vector3(_vel.x + _push.x, 0.0, _vel.z + _push.z)
	v["airborne"] = airborne()
	v["grounded"] = not airborne()
	v["vy"] = vy
	v["phase"] = _gait
	v["guard"] = guarding
	v["block"] = _block_t / BLOCK_T
	v["dodge"] = st_t if state == St.DODGE else -1.0
	v["dodge_dur"] = DODGE_T
	v["dodge_dir"] = _dodge_dir
	var rk := ""
	match state:
		St.REACT:
			rk = "hit"
		St.STUN:
			rk = "break" if stun_kind == "break" else "stun"
		St.LAUNCH:
			rk = "launch"
	v["react"] = st_t if rk != "" else -1.0
	v["react_kind"] = rk
	v["react_dir"] = Vector2(-_react_local.x, _react_local.y)     # x: the attacker is on the physical right (-X at yaw 0)
	v["react_side"] = _react_side
	v["down"] = st_t if state == St.DOWN else -1.0
	v["getup"] = st_t if state == St.GETUP else -1.0
	v["dead"] = state == St.DEAD
	v["dead_t"] = dead_t
	v["hurt"] = clampf(_hurt_t / 0.25, 0.0, 1.0)
	v["flash"] = _hurt_t * 0.9
	var trl := moves.trail()
	v["trail"] = str(trl["style"]) if bool(trl["on"]) else ""
	v["trail_info"] = trl
	v["musou"] = in_musou() or _musou_active
	if data.has("rage"):
		_rage()
	v["rage"] = rage_level
	v["face"] = "rage" if (rage_level > 0 or in_musou()) else ("pain" if state == St.REACT else "")
	v["statuses"] = statuses
	v["armor_glow"] = _armor_glow
	v["tele"] = clampf(tele_left / _tele_total, 0.0, 1.0) if tele_left > 0.0 and _tele_total > 0.0 else 0.0
	if mounted and (state == St.LAUNCH or state == St.DOWN or state == St.DEAD):
		dismount(true)
	if alive():
		fade = 1.0
	v["fade"] = fade
	v["mounted"] = mounted
	v["saddle_y"] = Horse.SADDLE_Y if mounted else 0.0
	v["win"] = scripted == "win"
	v["scripted"] = scripted
	v["player"] = player
	v["team"] = team
	var us := Time.get_ticks_usec()
	body.call("pose", v, dt)
	pose_us += Time.get_ticks_usec() - us

class_name CrowdAnim
extends RefCounted
## Soldier animation clips for three weapon families, baked into one bone texture.
##   spear  SPEAR kind: both hands on the shaft (grip_r, aim, reach).
##   blade  SWORD kind: one-hand sword right, shield on the LEFT forearm. blade_cap_* is the CAPTAIN (bigger blade, free left hand).
##   bow    ARCHER kind: bow in the left hand (grip_l, aim = bow axis), the right hand draws (grip_r).
## Clip names are <family>_<action>. Clips without a weapon in use (falls, get up, panic) are shared and baked once as any_<action>.
## A clip is a list of key poses (KEYS) or a gait cycle (GAIT). A pose is a Dictionary of Rig.solve keys. Texture rows are sampled at
## RATE frames per second of the clip and the vertex shader blends two neighbour rows, so a clip needs few rows.
## The sim gives state, kind, act, timer, dur and velocity; pick() chooses the clip and the clip time (ai.md section 7).

enum A {IDLE, WALK, RUN, SIDE_L, SIDE_R, ENGAGE, ENGAGE_F, ENGAGE_B, ENGAGE_L, ENGAGE_R, HIT_F, HIT_B, HIT_L, HIT_R, STAGGER, CHEER_0, CHEER_1,
	PANIC, SHIELD_WALK, SHIELD_RAISE, SHIELD_HOLD, SHIELD_IMPACT, CROUCH, CHARGE, DRAW, HOLD, SHOOT, RECOIL, VDRAW, VHOLD, VSHOOT, VRECOIL,
	AIR0, AIR1, AIR2, AIR3, DOWN0, DOWN1, DOWN2, DOWN3, GETUP0, GETUP1, DEATH0, DEATH1, DEATH2, DEATH3, ATK}
## Same order as A (ATK is followed by 3 clips per attack act: windup, strike, recover).
const ACTION_NAMES := ["idle", "walk", "run", "side_l", "side_r", "engage", "engage_f", "engage_b", "engage_l", "engage_r", "hit_f", "hit_b", "hit_l", "hit_r",
	"stagger", "cheer_0", "cheer_1", "panic", "shield_walk", "shield_raise", "shield_hold", "shield_impact", "crouch", "charge", "draw", "hold", "shoot",
	"recoil", "volley_draw", "volley_hold", "volley_shoot", "volley_recoil", "air_0", "air_1", "air_2", "air_3", "down_0", "down_1", "down_2", "down_3",
	"getup_0", "getup_1", "death_0", "death_1", "death_2", "death_3"]
const MAX_ATTACKS := 5
const NA := A.ATK + MAX_ATTACKS * 3         # actions per style in the lookup table
## Style index: 0 spear, 1 blade (sword and shield), 2 captain, 3 bow. KIND_STYLE maps CrowdSim.K (SPEAR, SWORD, ARCHER, CAPTAIN) to it.
const STYLES := ["spear", "blade", "cap", "bow"]
const PREFIX := ["spear_", "blade_", "blade_cap_", "bow_"]
const KIND_STYLE := [0, 1, 3, 2]
## Attack acts of each style, in the order of the sim's act numbers.
const ATTACKS := [["thrust", "sweep"], ["cut_r", "cut_l", "over", "bash"], ["cut_r", "over", "lunge", "spin", "cmd"], []]
const PHASES := ["windup", "strike", "recover"]

## name: [length in seconds, loops]
const CLIPS := {
	"spear_idle": [2.6, true], "spear_walk": [1.0, true], "spear_run": [0.62, true], "spear_side_l": [1.0, true], "spear_side_r": [1.0, true],
	"spear_engage": [1.6, true], "spear_engage_f": [0.9, true], "spear_engage_b": [0.9, true], "spear_engage_l": [0.9, true], "spear_engage_r": [0.9, true],
	"spear_thrust_windup": [0.6, false], "spear_thrust_strike": [0.28, false], "spear_thrust_recover": [0.6, false],
	"spear_sweep_windup": [0.6, false], "spear_sweep_strike": [0.32, false], "spear_sweep_recover": [0.6, false],
	"spear_hit_f": [0.5, false], "spear_hit_b": [0.5, false], "spear_hit_l": [0.5, false], "spear_hit_r": [0.5, false], "spear_stagger": [1.2, false],
	"spear_cheer_0": [1.4, true], "spear_cheer_1": [1.0, true],
	"blade_idle": [2.8, true], "blade_walk": [1.0, true], "blade_run": [0.62, true], "blade_side_l": [1.0, true], "blade_side_r": [1.0, true],
	"blade_engage": [1.6, true], "blade_engage_f": [0.9, true], "blade_engage_b": [0.9, true], "blade_engage_l": [0.9, true], "blade_engage_r": [0.9, true],
	"blade_cut_r_windup": [0.6, false], "blade_cut_r_strike": [0.26, false], "blade_cut_r_recover": [0.6, false],
	"blade_cut_l_windup": [0.6, false], "blade_cut_l_strike": [0.26, false], "blade_cut_l_recover": [0.6, false],
	"blade_over_windup": [0.65, false], "blade_over_strike": [0.24, false], "blade_over_recover": [0.65, false],
	"blade_bash_windup": [0.5, false], "blade_bash_strike": [0.22, false], "blade_bash_recover": [0.55, false],
	"blade_shield_walk": [1.1, true], "blade_shield_raise": [0.3, false], "blade_shield_hold": [1.4, true], "blade_shield_impact": [0.3, false],
	"blade_hit_f": [0.5, false], "blade_hit_b": [0.5, false], "blade_hit_l": [0.5, false], "blade_hit_r": [0.5, false], "blade_stagger": [1.2, false],
	"blade_cheer_0": [1.4, true], "blade_cheer_1": [1.0, true],
	"blade_cap_idle": [3.2, true], "blade_cap_walk": [1.0, true], "blade_cap_run": [0.62, true], "blade_cap_side_l": [1.0, true], "blade_cap_side_r": [1.0, true],
	"blade_cap_engage": [1.8, true], "blade_cap_engage_f": [0.9, true], "blade_cap_engage_b": [0.9, true], "blade_cap_engage_l": [0.9, true],
	"blade_cap_engage_r": [0.9, true], "blade_cap_charge": [0.62, true],
	"blade_cap_cut_r_windup": [0.7, false], "blade_cap_cut_r_strike": [0.3, false], "blade_cap_cut_r_recover": [0.7, false],
	"blade_cap_over_windup": [0.75, false], "blade_cap_over_strike": [0.3, false], "blade_cap_over_recover": [0.75, false],
	"blade_cap_lunge_windup": [0.7, false], "blade_cap_lunge_strike": [0.26, false], "blade_cap_lunge_recover": [0.7, false],
	"blade_cap_spin_windup": [0.7, false], "blade_cap_spin_strike": [0.5, false], "blade_cap_spin_recover": [0.8, false],
	"blade_cap_cmd_windup": [0.8, false], "blade_cap_cmd_strike": [1.0, false], "blade_cap_cmd_recover": [0.7, false],
	"bow_idle": [3.0, true], "bow_walk": [1.0, true], "bow_run": [0.62, true], "bow_side_l": [1.0, true], "bow_side_r": [1.0, true],
	"bow_engage": [1.8, true], "bow_engage_f": [0.9, true], "bow_engage_b": [0.9, true], "bow_engage_l": [0.9, true], "bow_engage_r": [0.9, true],
	"bow_crouch": [1.0, true],
	"bow_draw": [0.9, false], "bow_hold": [1.2, true], "bow_shoot": [0.22, false], "bow_recoil": [0.5, false],
	"bow_volley_draw": [1.1, false], "bow_volley_hold": [1.2, true], "bow_volley_shoot": [0.22, false], "bow_volley_recoil": [0.55, false],
	"bow_hit_f": [0.5, false], "bow_hit_b": [0.5, false], "bow_hit_l": [0.5, false], "bow_hit_r": [0.5, false], "bow_stagger": [1.1, false],
	"bow_cheer_0": [1.4, true], "bow_cheer_1": [1.0, true],
	"any_air_0": [1.0, false], "any_air_1": [1.0, false], "any_air_2": [1.0, false], "any_air_3": [1.0, false],
	"any_down_0": [2.0, true], "any_down_1": [2.0, true], "any_down_2": [2.0, true], "any_down_3": [2.0, true],
	"any_getup_0": [1.3, false], "any_getup_1": [1.3, false],
	"any_death_0": [1.3, false], "any_death_1": [1.3, false], "any_death_2": [1.5, false], "any_death_3": [1.5, false],
	"any_panic": [0.62, true]}
## Frames per second of the baked rows. The first matching entry wins: the full action name, then a suffix.
const RATE := {"strike": 48.0, "shoot": 48.0, "shield_impact": 48.0, "run": 26.0, "charge": 26.0, "panic": 26.0, "walk": 20.0, "side_l": 20.0, "side_r": 20.0,
	"crouch": 20.0, "idle": 12.0, "engage": 10.0, "engage_f": 10.0, "engage_b": 10.0, "engage_l": 10.0, "engage_r": 10.0, "hold": 12.0, "volley_hold": 12.0,
	"cheer_0": 12.0, "cheer_1": 12.0, "shield_hold": 12.0, "shield_walk": 18.0, "down_0": 6.0, "down_1": 6.0, "down_2": 6.0, "down_3": 6.0}
const RATE_DEFAULT := 24.0
## Clips that all families share (falls, lying, get up, panic). Their names are any_<action>.
const SHARED := ["air_0", "air_1", "air_2", "air_3", "down_0", "down_1", "down_2", "down_3", "getup_0", "getup_1", "death_0", "death_1", "death_2", "death_3", "panic"]

## Sim states and kinds (ai.md section 7), as constants so that the match below is resolved when the script loads.
const ST_IDLE := CrowdSim.S.IDLE
const ST_MOVE := CrowdSim.S.MOVE
const ST_ENGAGE := CrowdSim.S.ENGAGE
const ST_WINDUP := CrowdSim.S.WINDUP
const ST_STRIKE := CrowdSim.S.STRIKE
const ST_RECOVER := CrowdSim.S.RECOVER
const ST_BLOCK := CrowdSim.S.BLOCK
const ST_DRAW := CrowdSim.S.DRAW
const ST_SHOOT := CrowdSim.S.SHOOT
const ST_HIT := CrowdSim.S.HIT
const ST_STAGGER := CrowdSim.S.STAGGER
const ST_AIR := CrowdSim.S.AIR
const ST_DOWN := CrowdSim.S.DOWN
const ST_GETUP := CrowdSim.S.GETUP
const ST_DEAD := CrowdSim.S.DEAD
const ST_PANIC := CrowdSim.S.PANIC
const ST_CHEER := CrowdSim.S.CHEER

## Speed bands in m/s for the clip choice. Walk, run and the small combat steps are driven by travelled distance (see GAIT stride and duty).
const V_STILL := 0.18
const V_WALK := 0.75
const V_RUN := 2.6
const V_ENGAGE := 1.3
const DIR_COS := 0.62                       # heading within about 52 degrees of forward or back is forward or back, else it is a side step
const PANIC_MIN_SPEED := 1.6

# ------------------------------------------------------------------------------------------------------------------- state
var texture: ImageTexture
var rows := 0                               # texture height
var rig := Rig.new()
var names: Array[String] = []               # clip name of each clip id
var _ids := {}                              # name -> id
var _start := PackedInt32Array()            # first texture row
var _frames := PackedInt32Array()           # frames (rows - 1)
var _len := PackedFloat32Array()            # seconds
var _loop := PackedByteArray()
var _scale := PackedFloat32Array()          # rows per second
var _cycle := PackedFloat32Array()          # metres per cycle of a gait clip, else 0
var _lut := PackedInt32Array()              # style * NA + action -> clip id, -1 when the style has no such clip
## Output of pick(): clip id, how to advance the clip time, clip time in seconds, travel direction, metres per cycle, minimum speed.
## out_mode 0: out_t is the time. 1: gait driven by the distance walked (cycles = distance / out_cycle). 2: free loop, one cycle per clip length.
var out_clip := 0
var out_mode := 0
var out_t := 0.0
var out_dir := 1.0
var out_cycle := 1.0
var out_min_speed := 0.0
## Inputs of pick() that the view sets for each soldier: seconds since a shield took a hit (-1 none), and true when the soldier fell from a lying state.
var impact := -1.0
var lying := false

func _init(bake := true) -> void:
	var total := 0
	for c in CLIPS:
		var id := names.size()
		names.append(c)
		_ids[c] = id
		var l: float = CLIPS[c][0]
		var n := maxi(2, int(roundf(l * rate_of(c))))
		_start.append(total)
		_frames.append(n)
		_len.append(l)
		_loop.append(1 if CLIPS[c][1] else 0)
		_scale.append(float(n) / l)
		var gait: Dictionary = GAIT.get(split(c)[1], {})
		_cycle.append(float(gait["stride"]) / float(gait["duty"]) if gait.has("duty") else 0.0)
		total += n + 1
	rows = total
	assert(rows <= 8192)
	_build_lut()
	if bake:
		_bake()

## Style index (0..3, 4 = shared) and action of a clip name.
static func split(c: String) -> Array:
	for s in [2, 1, 0, 3]:
		if c.begins_with(PREFIX[s]):
			return [s, c.substr(PREFIX[s].length())]
	return [4, c.substr(4)]

static func rate_of(c: String) -> float:
	var act: String = split(c)[1]
	if RATE.has(act):
		return RATE[act]
	for key in ["strike", "shoot"]:
		if act.ends_with(key):
			return RATE[key]
	return RATE_DEFAULT

func _build_lut() -> void:
	_lut.resize(4 * NA)
	_lut.fill(-1)
	for s in 4:
		for a in A.ATK:
			_lut[s * NA + a] = _find(s, ACTION_NAMES[a])
		var atk: Array = ATTACKS[s]
		for j in atk.size():
			for ph in 3:
				_lut[s * NA + A.ATK + j * 3 + ph] = _find(s, "%s_%s" % [atk[j], PHASES[ph]])

func _find(s: int, action: String) -> int:
	for nm in [PREFIX[s] + action, "blade_" + action if s == 2 else "", "any_" + action]:
		if _ids.has(nm):
			return _ids[nm]
	return -1

# --------------------------------------------------------------------------------------------------------------- lookup
## Clip id of a name. Shared clips answer to any family prefix (spear_death_0 is any_death_0), captain clips to blade_ when they have none of their own.
func id_of(c: String) -> int:
	if _ids.has(c):
		return _ids[c]
	for s in 4:
		if c.begins_with(PREFIX[s]):
			var a := c.substr(PREFIX[s].length())
			var id := _find(s, a)
			if id >= 0:
				return id
	return -1

func has(c: String) -> bool:
	return id_of(c) >= 0

func length(c: String) -> float:
	return _len[id_of(c)]

## Texture row of a clip at time t (seconds). Looping clips wrap, others hold the last pose. The row is fractional: the shader blends two rows.
func row(c: String, t: float) -> float:
	return row_id(id_of(c), t)

func row_id(id: int, t: float) -> float:
	var l := _len[id]
	t = fposmod(t, l) if _loop[id] == 1 else clampf(t, 0.0, l)
	return minf(float(_start[id]) + t * _scale[id], float(_start[id] + _frames[id]))

func length_id(id: int) -> float:
	return _len[id]

func loops_id(id: int) -> bool:
	return _loop[id] == 1

func cycle_id(id: int) -> float:
	return _cycle[id]

## Last texture row of a clip (rows start .. last).
func last_row_id(id: int) -> int:
	return _start[id] + _frames[id]

func first_row_id(id: int) -> int:
	return _start[id]

# ------------------------------------------------------------------------------------------------------ sim state to clip
func _clip(s: int, a: int) -> int:
	var id := _lut[s * NA + a]
	if id < 0:
		id = _lut[s * NA + A.ENGAGE]
	return id

func _scaled(id: int, timer: float, dur: float) -> float:
	return clampf(timer / dur, 0.0, 1.0) * _len[id] if dur > 0.0001 else timer

## Chooses the clip of soldier state st. fwd and lat are the velocity along the facing and to the left of it (m/s), prev is the clip of the last frame.
## Sets out_clip, out_mode, out_t, out_dir, out_cycle and out_min_speed. Never allocates.
func pick(kind: int, st: int, act: int, timer: float, dur: float, fwd: float, lat: float, prev: int) -> void:
	var s: int = KIND_STYLE[clampi(kind, 0, 3)]
	var id := -1
	out_mode = 0
	out_t = timer
	out_dir = 1.0
	out_cycle = 1.0
	out_min_speed = 0.0
	match st:
		ST_MOVE:
			id = _move(s, act, fwd, lat, prev, false)
		ST_ENGAGE:
			id = _move(s, act, fwd, lat, prev, true)
		ST_WINDUP, ST_STRIKE, ST_RECOVER:
			var ph: int = st - ST_WINDUP
			if s == 3:
				var bow := A.DRAW if ph == 0 else (A.SHOOT if ph == 1 else A.RECOIL)
				id = _clip(s, bow + (A.VDRAW - A.DRAW if act == 1 else 0))
			else:
				id = _clip(s, A.ATK + clampi(act, 0, ATTACKS[s].size() - 1) * 3 + ph)
			out_t = _scaled(id, timer, dur)
		ST_BLOCK:
			if s == 1 and _lut[s * NA + A.SHIELD_HOLD] >= 0:
				var raise := _lut[s * NA + A.SHIELD_RAISE]
				if impact >= 0.0 and impact < _len[_lut[s * NA + A.SHIELD_IMPACT]]:
					id = _lut[s * NA + A.SHIELD_IMPACT]
					out_t = impact
				elif timer < _len[raise]:
					id = raise
				else:
					id = _lut[s * NA + A.SHIELD_HOLD]
					out_mode = 2
			else:
				id = _clip(s, A.ENGAGE)
				out_mode = 2
		ST_DRAW:
			id = _clip(s, A.VDRAW if act == 1 else A.DRAW)
			if s != 3:
				out_mode = 2
			elif dur <= 0.0001 or dur > _len[id] * 1.3:
				# A long aim: draw at the natural speed, then hold.
				if timer > _len[id]:
					id = _clip(s, A.VHOLD if act == 1 else A.HOLD)
					out_mode = 2
			else:
				out_t = _scaled(id, timer, dur)
		ST_SHOOT:
			id = _clip(s, A.VSHOOT if act == 1 else A.SHOOT)
			out_t = _scaled(id, timer, dur)
		ST_HIT:
			id = _clip(s, A.STAGGER if act >= 4 else A.HIT_F + clampi(act, 0, 3))
			out_t = _scaled(id, timer, dur)
		ST_STAGGER:
			id = _clip(s, A.STAGGER)
			out_t = _scaled(id, timer, dur)
		ST_AIR:
			id = _clip(s, A.AIR0 + (act & 3))
			out_t = _scaled(id, timer, dur)
		ST_DOWN:
			id = _clip(s, A.DOWN0 + (act & 3))
			out_mode = 2
		ST_GETUP:
			id = _clip(s, A.GETUP1 if act == 1 else A.GETUP0)
			out_t = _scaled(id, timer, dur)
		ST_DEAD:
			id = _clip(s, A.DEATH0 + (act & 3))
			out_t = _len[id] if lying else timer
		ST_PANIC:
			id = _clip(s, A.PANIC)
			out_mode = 1
			out_cycle = _cycle[id]
			out_min_speed = PANIC_MIN_SPEED
		ST_CHEER:
			id = _clip(s, A.CHEER_1 if act == 1 else A.CHEER_0)
			out_mode = 2
		_:
			id = _clip(s, A.IDLE)
			out_mode = 2
	out_clip = id

## Locomotion: idle, walk, run, side steps, small combat steps. Walk and run turn backwards when the soldier walks backwards.
func _move(s: int, act: int, fwd: float, lat: float, prev: int, engage: bool) -> int:
	var sp := sqrt(fwd * fwd + lat * lat)
	var base := s * NA
	var id := -1
	out_mode = 2
	if sp < V_STILL:
		return _clip(s, A.ENGAGE if engage else A.IDLE)
	# Direction of travel: 0 forward, 1 back, 2 left, 3 right.
	var d := 0
	if fwd < -DIR_COS * sp:
		d = 1
	elif fwd <= DIR_COS * sp:
		d = 2 if lat > 0.0 else 3
	out_mode = 1
	out_dir = -1.0 if d == 1 else 1.0
	if act == 1 and s == 1:
		id = _lut[base + A.SHIELD_WALK]
	elif act == 2 and s == 3:
		id = _lut[base + A.CROUCH]
	elif sp < (V_ENGAGE if engage else V_WALK):
		id = _clip(s, A.ENGAGE_F + d)
	elif d == 2 or d == 3:
		id = _clip(s, A.SIDE_L + d - 2)
	else:
		var run := _lut[base + A.CHARGE] if act == 3 else -1
		if run < 0:
			run = _clip(s, A.RUN)
		var up := V_RUN - 0.2 if prev == run else V_RUN + 0.1
		id = run if sp > up and d == 0 else _clip(s, A.WALK)
	if id < 0:
		id = _clip(s, A.WALK)
	out_cycle = _cycle[id]
	if out_cycle <= 0.0:
		out_mode = 2
	return id

# -------------------------------------------------------------------------------------------------------------- baking
func _bake() -> void:
	var nb := rig.g.size()
	var data := PackedFloat32Array()
	data.resize(rows * nb * 12)
	var o := 0
	for id in names.size():
		var ctx := _context(names[id])
		for f in _frames[id] + 1:
			var p := _pose_of(ctx, float(f) / float(_frames[id]))
			_hands(p)
			rig.solve(p)
			for i in nb:
				var m := rig.g[i] * rig.rest_inv[i]
				var b := m.basis
				var t := m.origin
				data[o] = b.x.x
				data[o + 1] = b.y.x
				data[o + 2] = b.z.x
				data[o + 3] = t.x
				data[o + 4] = b.x.y
				data[o + 5] = b.y.y
				data[o + 6] = b.z.y
				data[o + 7] = t.y
				data[o + 8] = b.x.z
				data[o + 9] = b.y.z
				data[o + 10] = b.z.z
				data[o + 11] = t.z
				o += 12
	texture = ImageTexture.create_from_image(Image.create_from_data(nb * 3, rows, false, Image.FORMAT_RGBAF, data.to_byte_array()))

## What a clip needs to make a pose: [style, action, gait table or {}, carry pose or {}, resolved key list or []].
func _context(clip: String) -> Array:
	var sp := split(clip)
	var style: String = STYLE_KEYS[sp[0]]
	var act: String = sp[1]
	var gait: Dictionary = GAIT.get(act, {})
	if gait.size() > 0:
		return [style, act, gait, _named(style, [gait.get("carry", act)]), []]
	return [style, act, gait, {}, _resolve(style, KEYS[style][act])]

## The joint and IK keys of a clip at normalized time k (0..1), before the left hand is derived (see _hands) and before Rig.solve.
func _pose_of(ctx: Array, k: float) -> Dictionary:
	var gait: Dictionary = ctx[2]
	if gait.size() > 0:
		var p: Dictionary = ctx[3].duplicate()
		_gait(p, gait, k)
		return p
	var q := _sample(ctx[4], k)
	if ctx[1] == "spin_strike":
		_spin(q, 360.0 * smoothstep(0.1, 0.9, k))
	return q

## The pose of a clip at time t (seconds) as Rig.solve takes it, with the left hand placed. For tools and tests (pose dumps for the preview).
func pose_at(clip: String, t: float) -> Dictionary:
	var id := id_of(clip)
	var p := _pose_of(_context(names[id]), clampf(t / _len[id], 0.0, 1.0))
	_hands(p)
	return p

## The left hand of the spear holds the shaft in front of the right hand (reach), or goes free (free = 1, grip_l is the target).
func _hands(p: Dictionary) -> void:
	if p.has("reach"):
		var aim: Vector3 = p["aim"]
		var gl: Vector3 = p["grip_r"] + aim.normalized() * float(p["reach"])
		if p.has("free"):
			gl = gl.lerp(p["grip_l"], float(p["free"]))
			p.erase("free")
		p["grip_l"] = gl
		p.erase("reach")

# ------------------------------------------------------------------------------------------------------ pose building
static func _ease(f: float, kind: int) -> float:
	match kind:
		1:
			return 1.0 - pow(1.0 - f, 3.0)            # fast start, soft end (blows)
		2:
			return f * f * f                          # soft start, fast end
		3:
			return f
	return f * f * (3.0 - 2.0 * f)

static func _mix(a: Dictionary, b: Dictionary, f: float) -> Dictionary:
	var r := {}
	for key in a:
		r[key] = lerp(a[key], b.get(key, a[key]), f)
	for key in b:
		if not r.has(key):
			r[key] = b[key]
	return r

## A pose by name: the style's stance with the named parts merged over it. ref is one name or an Array of names; names come from POSES[style], then POSES.body.
static func _named(style: String, ref: Variant) -> Dictionary:
	var r: Dictionary = POSES[style]["stance"].duplicate()
	var list: Array = ref if ref is Array else [ref]
	for nm in list:
		if POSES[style].has(nm):
			r.merge(POSES[style][nm], true)
		elif POSES["body"].has(nm):
			r.merge(POSES["body"][nm], true)
		else:
			push_error("CrowdAnim: no pose " + str(nm) + " for " + style)
	return r

## Key list of a clip with the pose names resolved: [[k, pose, ease], ...].
static func _resolve(style: String, keys: Array) -> Array:
	var out := []
	for key in keys:
		out.append([float(key[0]), _named(style, key[1]), int(key[2]) if key.size() > 2 else 0])
	return out

static func _sample(keys: Array, k: float) -> Dictionary:
	var n := keys.size()
	var i := 0
	while i < n - 2 and k >= float(keys[i + 1][0]):
		i += 1
	var a: Array = keys[i]
	var b: Array = keys[mini(i + 1, n - 1)]
	var t0: float = a[0]
	var t1: float = b[0]
	var f := clampf((k - t0) / (t1 - t0), 0.0, 1.0) if t1 > t0 + 0.00001 else 1.0
	if f <= 0.0:
		return a[1].duplicate()
	return _mix(a[1], b[1], _ease(f, b[2]))

## Turns the whole body and every target in root space around the vertical axis (spin sweep).
static func _spin(p: Dictionary, deg: float) -> void:
	var a := deg_to_rad(deg)
	for key in ["grip_r", "grip_l", "aim", "foot_l", "foot_r", "pole_l", "pole_r"]:
		if p.has(key):
			var v: Vector3 = p[key]
			p[key] = v.rotated(Vector3.UP, a)
	var pr: Vector3 = p["pelvis_rot"]
	p["pelvis_rot"] = pr + Vector3(0.0, deg, 0.0)
	for key in ["foot_rot_l", "foot_rot_r"]:
		var fr: Vector3 = p[key]
		p[key] = fr + Vector3(0.0, deg, 0.0)
	var pel: Vector3 = p["pelvis"]
	p["pelvis"] = pel + Vector3(0.0, 0.05 * sin(deg_to_rad(deg) * 0.5), 0.0)

## Walking feet. The feet swing along dir (a unit vector in the ground plane) around the centres +-width. Stance feet slide back by stride, the swing foot lifts.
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

## Small steps that keep the stance: each foot moves around its own stance position.
static func shuffle(p: Dictionary, k: float, stride: float, lift: float, dir: Vector3, duty: float) -> void:
	for s in ["l", "r"]:
		var q := fposmod(k + (0.0 if s == "l" else 0.5), 1.0)
		var z := 0.0
		var y := 0.0
		if q < duty:
			z = lerpf(0.5, -0.5, q / duty)
		else:
			var u := (q - duty) / (1.0 - duty)
			z = lerpf(-0.5, 0.5, u * u * (3.0 - 2.0 * u))
			y = sin(u * PI) * lift
		var foot: Vector3 = p["foot_" + s]
		p["foot_" + s] = foot + dir * z * stride + Vector3(0, y, 0)

func _gait(p: Dictionary, g: Dictionary, k: float) -> void:
	var w := k * TAU
	var kind: String = g.get("kind", "step")
	if kind == "idle":
		_idle(p, w, g)
		return
	if kind == "engage":
		_engage(p, w, g)
		return
	var pel: Vector3 = p["pelvis"]
	var sway: float = g.get("sway", 0.0)
	p["pelvis"] = pel + Vector3(sin(w) * sway, cos(w * 2.0 + float(g.get("ph", 0.0))) * float(g.get("bob", 0.0)), 0.0)
	var pr: Vector3 = p["pelvis_rot"]
	p["pelvis_rot"] = pr + Vector3(0.0, cos(w) * float(g.get("twist", 0.0)), sin(w) * float(g.get("roll", 0.0)))
	var sp: Vector3 = p["spine"]
	p["spine"] = sp + Vector3(0.0, -cos(w) * float(g.get("counter", 0.0)), 0.0)
	var hd: Vector3 = g.get("hand", Vector3.ZERO)
	for key in ["grip_r", "grip_l"]:
		if p.has(key):
			var v: Vector3 = p[key]
			p[key] = v + Vector3(0.0, cos(w * 2.0) * hd.y, -cos(w) * hd.z)
	var arm: float = g.get("arm", 0.0)
	if p.has("ua_l"):
		var ul: Vector3 = p["ua_l"]
		var ur: Vector3 = p["ua_r"]
		p["ua_l"] = ul + Vector3(cos(w) * arm, 0.0, 0.0)
		p["ua_r"] = ur - Vector3(cos(w) * arm, 0.0, 0.0)
	var dir: Vector3 = g.get("dir", Vector3(0, 0, 1))
	if kind == "shuffle":
		shuffle(p, k, g["stride"], g["lift"], dir, g["duty"])
	else:
		steps(p, k, g["stride"], g["lift"], g["width"], dir, g["duty"])

## Standing but alive: weight shifts from foot to foot, the chest breathes, hands and head drift.
func _idle(p: Dictionary, w: float, g: Dictionary) -> void:
	var a: float = g.get("amp", 1.0)
	var pel: Vector3 = p["pelvis"]
	p["pelvis"] = pel + Vector3(sin(w) * 0.022 * a, sin(w * 2.0) * 0.006 * a, 0.0)
	var pr: Vector3 = p["pelvis_rot"]
	p["pelvis_rot"] = pr + Vector3(0.0, sin(w + 0.4) * 2.5 * a, sin(w) * 1.5 * a)
	var sp: Vector3 = p["spine"]
	p["spine"] = sp + Vector3(sin(w * 2.0) * 1.6 * a, sin(w) * 2.0 * a, -sin(w) * 1.5 * a)
	var hd: Vector3 = p["head"]
	p["head"] = hd + Vector3(sin(w * 2.0 + 1.0) * 2.0 * a, sin(w + 0.6) * 6.0 * a, 0.0)
	var am: Vector3 = p["aim"]
	p["aim"] = am + Vector3(sin(w) * 0.03 * a, cos(w) * 0.03 * a, 0.0)
	for key in ["grip_r", "grip_l"]:
		if key == "grip_r" or not p.has("reach"):
			var v: Vector3 = p[key]
			p[key] = v + Vector3(sin(w) * 0.012 * a, sin(w * 2.0 + 1.0) * 0.012 * a, sin(w + 0.5) * 0.01 * a)
	# The unloaded foot lifts a little as the weight shifts away from it.
	for s in ["l", "r"]:
		var sg := 1.0 if s == "l" else -1.0
		var foot: Vector3 = p["foot_" + s]
		p["foot_" + s] = foot + Vector3(0.0, maxf(0.0, -sin(w) * sg) * 0.012 * a, 0.0)

## Combat stance in place: knees bob, the front foot taps, the weapon feints.
func _engage(p: Dictionary, w: float, g: Dictionary) -> void:
	var a: float = g.get("amp", 1.0)
	var pel: Vector3 = p["pelvis"]
	p["pelvis"] = pel + Vector3(sin(w) * 0.025 * a, sin(w * 2.0) * 0.016 * a - 0.012 * a, 0.0)
	var pr: Vector3 = p["pelvis_rot"]
	p["pelvis_rot"] = pr + Vector3(0.0, sin(w) * 4.0 * a, 0.0)
	var sp: Vector3 = p["spine"]
	p["spine"] = sp + Vector3(sin(w * 2.0) * 2.5 * a, -sin(w) * 3.0 * a, 0.0)
	var hd: Vector3 = p["head"]
	p["head"] = hd + Vector3(0.0, sin(w + 0.5) * 4.0 * a, 0.0)
	for key in ["grip_r", "grip_l"]:
		if key == "grip_r" or not p.has("reach"):
			var v: Vector3 = p[key]
			p[key] = v + Vector3(sin(w * 2.0) * 0.02 * a, sin(w * 2.0 + 0.8) * 0.03 * a, sin(w * 2.0 + 1.6) * 0.05 * a)
	var fl: Vector3 = p["foot_l"]
	p["foot_l"] = fl + Vector3(0.0, maxf(0.0, sin(w * 2.0)) * 0.03 * a, sin(w * 2.0) * 0.03 * a)
	var fr: Vector3 = p["foot_r"]
	p["foot_r"] = fr + Vector3(0.0, maxf(0.0, -sin(w * 2.0)) * 0.015 * a, 0.0)

# ----------------------------------------------------------------------------------------------------------------- data
const STYLE_KEYS := ["spear", "blade", "cap", "bow", "any"]
## Gait clips. kind step: both feet swing around +-width (walk, run, side steps). kind shuffle: small steps that keep the stance.
## stride / duty = metres walked in one cycle. sway, bob, roll, twist, counter, hand, arm: how the body and the hands move with each step.
const GAIT := {
	"idle": {"kind": "idle", "carry": "stance"}, "engage": {"kind": "engage", "carry": "engage"},
	"walk": {"stride": 0.72, "lift": 0.10, "width": 0.095, "duty": 0.6, "sway": 0.022, "bob": 0.018, "roll": 2.5, "twist": 7.0, "counter": 9.0, "hand": Vector3(0, 0.012, 0.03)},
	"run": {"stride": 1.2, "lift": 0.26, "width": 0.075, "duty": 0.42, "bob": 0.035, "ph": 0.6, "roll": 3.0, "twist": 12.0, "counter": 16.0, "hand": Vector3(0, 0.025, 0.05)},
	"side_l": {"carry": "walk", "stride": 0.54, "lift": 0.07, "width": 0.30, "duty": 0.6, "dir": Vector3(1, 0, 0), "bob": 0.012, "roll": 2.0},
	"side_r": {"carry": "walk", "stride": 0.54, "lift": 0.07, "width": 0.30, "duty": 0.6, "dir": Vector3(-1, 0, 0), "bob": 0.012, "roll": 2.0},
	"engage_f": {"kind": "shuffle", "carry": "engage", "stride": 0.30, "lift": 0.05, "duty": 0.55, "dir": Vector3(0, 0, 1), "bob": 0.012, "ph": 0.5},
	"engage_b": {"kind": "shuffle", "carry": "engage", "stride": 0.30, "lift": 0.05, "duty": 0.55, "dir": Vector3(0, 0, -1), "bob": 0.012, "ph": 0.5},
	"engage_l": {"kind": "shuffle", "carry": "engage", "stride": 0.30, "lift": 0.05, "duty": 0.55, "dir": Vector3(1, 0, 0), "bob": 0.012, "ph": 0.5},
	"engage_r": {"kind": "shuffle", "carry": "engage", "stride": 0.30, "lift": 0.05, "duty": 0.55, "dir": Vector3(-1, 0, 0), "bob": 0.012, "ph": 0.5},
	"shield_walk": {"stride": 0.30, "lift": 0.04, "width": 0.13, "duty": 0.55, "bob": 0.010, "roll": 1.5, "twist": 3.0, "counter": 3.0},
	"crouch": {"stride": 0.50, "lift": 0.07, "width": 0.11, "duty": 0.6, "bob": 0.014, "roll": 2.0, "twist": 4.0, "counter": 4.0},
	"charge": {"stride": 1.2, "lift": 0.26, "width": 0.075, "duty": 0.42, "bob": 0.035, "ph": 0.6, "roll": 3.0, "twist": 8.0, "counter": 8.0, "hand": Vector3(0, 0.02, 0.02)},
	"panic": {"stride": 1.2, "lift": 0.26, "width": 0.09, "duty": 0.42, "bob": 0.035, "ph": 0.6, "roll": 5.0, "twist": 10.0, "counter": 12.0, "arm": 16.0}}

const POSES := {
	"spear": {
		"stance": {"pelvis": Vector3(0, -0.065, -0.02), "pelvis_rot": Vector3(4, -34, 0), "spine": Vector3(12, 4, 0), "head": Vector3(-8, 34, 0),
			"grip_r": Vector3(-0.23, 1.03, -0.02), "aim": Vector3(0.10, 0.16, 1.0), "reach": 0.52, "grip_l": Vector3(0.50, 1.20, 0.18), "free": 0.0,
			"foot_l": Vector3(0.10, 0.102, 0.26), "foot_r": Vector3(-0.16, 0.102, -0.24), "foot_rot_l": Vector3.ZERO, "foot_rot_r": Vector3(0, -38, 0)},
		"engage": {},
		"walk": {"pelvis": Vector3(0, -0.055, 0), "pelvis_rot": Vector3(5, -14, 0), "spine": Vector3(8, 2, 0), "head": Vector3(-8, 14, 0),
			"grip_r": Vector3(-0.25, 1.05, 0.02), "aim": Vector3(0.12, 0.42, 1), "reach": 0.44},
		"run": {"pelvis": Vector3(0, -0.085, 0.03), "pelvis_rot": Vector3(12, -10, 0), "spine": Vector3(16, 2, 0), "head": Vector3(-20, 10, 0),
			"grip_r": Vector3(-0.25, 1.06, 0.04), "aim": Vector3(0.10, 0.12, 1), "reach": 0.46},
		"t_back": {"pelvis": Vector3(0, -0.12, -0.10), "pelvis_rot": Vector3(0, -58, 0), "spine": Vector3(4, -20, 0), "head": Vector3(-4, 62, 0),
			"grip_r": Vector3(-0.27, 1.12, -0.36), "aim": Vector3(0.10, 0.05, 1), "reach": 0.62},
		"t_hit": {"pelvis": Vector3(0, -0.17, 0.24), "pelvis_rot": Vector3(14, 12, 0), "spine": Vector3(20, 30, 0), "head": Vector3(-24, -26, 0),
			"grip_r": Vector3(-0.10, 1.10, 0.66), "aim": Vector3(0, 0.03, 1), "reach": 0.16, "foot_l": Vector3(0.10, 0.102, 0.56),
			"foot_r": Vector3(-0.16, 0.13, -0.34), "foot_rot_r": Vector3(24, -30, 0)},
		"s_back": {"pelvis": Vector3(0, -0.22, -0.06), "pelvis_rot": Vector3(6, -78, 0), "spine": Vector3(14, -25, 0), "head": Vector3(-4, 80, 0),
			"grip_r": Vector3(-0.42, 0.90, -0.22), "aim": Vector3(-0.62, -0.30, 0.72), "reach": 0.34, "foot_l": Vector3(0.20, 0.102, 0.30),
			"foot_r": Vector3(-0.28, 0.102, -0.30), "foot_rot_r": Vector3(0, -62, 0)},
		"s_hit": {"pelvis": Vector3(0, -0.26, 0.14), "pelvis_rot": Vector3(8, 28, 0), "spine": Vector3(18, 35, 0), "head": Vector3(-8, -48, 0),
			"grip_r": Vector3(-0.04, 0.86, 0.34), "aim": Vector3(0.82, -0.28, 0.50), "reach": 0.34, "foot_l": Vector3(0.22, 0.102, 0.54),
			"foot_r": Vector3(-0.22, 0.102, -0.34), "foot_rot_r": Vector3(0, -20, 0)},
		"recoil": {"grip_r": Vector3(-0.40, 1.12, 0.10), "aim": Vector3(0.75, 0.9, 0.6), "grip_l": Vector3(0.50, 1.20, 0.18), "free": 1.0},
		"recoil_b": {"grip_r": Vector3(-0.30, 1.22, -0.05), "aim": Vector3(0.3, 0.9, 0.5), "grip_l": Vector3(0.45, 1.25, 0.05), "free": 1.0},
		"stagger_arms": {"grip_r": Vector3(-0.50, 1.35, 0.0), "aim": Vector3(-0.2, 0.9, 0.5), "grip_l": Vector3(0.55, 1.30, 0.10), "free": 1.0},
		"cheer_a": {"pelvis": Vector3(0, -0.04, 0), "pelvis_rot": Vector3(0, -12, 0), "spine": Vector3(-6, 0, 0), "head": Vector3(-14, 12, 0),
			"grip_r": Vector3(-0.22, 1.92, 0.08), "aim": Vector3(0.05, 1, 0.12), "grip_l": Vector3(0.30, 1.80, 0.05), "free": 1.0,
			"foot_l": Vector3(0.12, 0.102, 0.16), "foot_r": Vector3(-0.14, 0.102, -0.14), "foot_rot_r": Vector3(0, -12, 0)},
		"cheer_b": {"pelvis": Vector3(0, -0.10, 0), "pelvis_rot": Vector3(0, 6, 0), "spine": Vector3(-12, 4, 0), "head": Vector3(-20, -8, 0),
			"grip_r": Vector3(-0.22, 2.08, 0.04), "aim": Vector3(-0.05, 1, 0.05), "grip_l": Vector3(0.34, 1.92, 0.02), "free": 1.0,
			"foot_l": Vector3(0.12, 0.102, 0.16), "foot_r": Vector3(-0.14, 0.102, -0.14), "foot_rot_r": Vector3(0, -12, 0)},
		"shout_a": {"pelvis": Vector3(0, -0.06, 0), "pelvis_rot": Vector3(-6, 0, 0), "spine": Vector3(-14, 0, 0), "head": Vector3(-24, 0, 0),
			"grip_r": Vector3(-0.34, 1.70, 0.05), "aim": Vector3(0.2, 1, 0.3), "grip_l": Vector3(0.34, 1.70, 0.05), "free": 1.0,
			"foot_l": Vector3(0.14, 0.102, 0.14), "foot_r": Vector3(-0.14, 0.102, -0.14), "foot_rot_r": Vector3.ZERO},
		"shout_b": {"pelvis": Vector3(0, -0.12, 0), "pelvis_rot": Vector3(6, 0, 0), "spine": Vector3(10, 0, 0), "head": Vector3(10, 0, 0),
			"grip_r": Vector3(-0.30, 1.40, 0.20), "aim": Vector3(0.1, 0.8, 0.6), "grip_l": Vector3(0.30, 1.40, 0.20), "free": 1.0,
			"foot_l": Vector3(0.14, 0.102, 0.14), "foot_r": Vector3(-0.14, 0.102, -0.14), "foot_rot_r": Vector3.ZERO}},
	"blade": {
		"stance": {"pelvis": Vector3(0, -0.07, -0.02), "pelvis_rot": Vector3(3, -30, 0), "spine": Vector3(9, 4, 0), "head": Vector3(-6, 30, 0),
			"grip_r": Vector3(-0.22, 1.08, 0.16), "aim": Vector3(0.03, 0.55, 0.83), "grip_l": Vector3(0.10, 1.16, 0.34), "pole_l": Vector3(0.6, -0.9, -0.2),
			"pole_r": Vector3(-0.7, -0.8, -0.5),
			"foot_l": Vector3(0.11, 0.102, 0.28), "foot_r": Vector3(-0.17, 0.102, -0.22), "foot_rot_l": Vector3.ZERO, "foot_rot_r": Vector3(0, -34, 0)},
		"engage": {},
		"walk": {"pelvis": Vector3(0, -0.05, 0), "pelvis_rot": Vector3(4, -14, 0), "spine": Vector3(7, 2, 0), "head": Vector3(-6, 14, 0),
			"grip_r": Vector3(-0.24, 1.06, 0.12), "aim": Vector3(0.03, 0.5, 0.86), "grip_l": Vector3(0.12, 1.12, 0.30)},
		"run": {"pelvis": Vector3(0, -0.08, 0.03), "pelvis_rot": Vector3(10, -10, 0), "spine": Vector3(14, 2, 0), "head": Vector3(-16, 10, 0),
			"grip_r": Vector3(-0.25, 1.04, 0.10), "aim": Vector3(0.03, 0.35, 0.9), "grip_l": Vector3(0.14, 1.10, 0.28)},
		"shield_walk": {"pelvis": Vector3(0, -0.13, 0), "pelvis_rot": Vector3(5, -24, 0), "spine": Vector3(11, 3, 0), "head": Vector3(-8, 24, 0),
			"grip_r": Vector3(-0.26, 1.12, 0.00), "aim": Vector3(-0.05, 0.6, 0.8), "grip_l": Vector3(0.08, 1.44, 0.46),
			"foot_l": Vector3(0.0, 0.102, 0.0), "foot_r": Vector3(0.0, 0.102, 0.0)},
		"cr_back": {"pelvis": Vector3(0, -0.12, -0.08), "pelvis_rot": Vector3(0, -62, 0), "spine": Vector3(4, -18, 0), "head": Vector3(-4, 60, 0),
			"grip_r": Vector3(-0.46, 1.42, -0.12), "aim": Vector3(-0.30, 0.80, -0.52), "grip_l": Vector3(0.12, 1.12, 0.30),
			"foot_l": Vector3(0.14, 0.102, 0.30), "foot_r": Vector3(-0.22, 0.102, -0.26), "foot_rot_r": Vector3(0, -60, 0)},
		"cr_hit": {"pelvis": Vector3(0, -0.17, 0.20), "pelvis_rot": Vector3(6, 28, 0), "spine": Vector3(14, 20, 0), "head": Vector3(-14, -34, 0),
			"grip_r": Vector3(0.12, 1.20, 0.58), "aim": Vector3(0.70, -0.15, 0.70), "grip_l": Vector3(0.16, 1.06, 0.30),
			"foot_l": Vector3(0.12, 0.102, 0.58), "foot_r": Vector3(-0.18, 0.12, -0.32), "foot_rot_r": Vector3(20, -30, 0)},
		"cl_back": {"pelvis": Vector3(0, -0.10, 0.0), "pelvis_rot": Vector3(2, 12, 0), "spine": Vector3(6, 36, 0), "head": Vector3(-4, -40, 0),
			"grip_r": Vector3(0.20, 1.30, 0.30), "aim": Vector3(0.80, 0.40, 0.40), "grip_l": Vector3(0.22, 1.10, 0.20),
			"foot_l": Vector3(0.14, 0.102, 0.26), "foot_r": Vector3(-0.17, 0.102, -0.22), "foot_rot_r": Vector3(0, -20, 0)},
		"cl_hit": {"pelvis": Vector3(0, -0.15, 0.16), "pelvis_rot": Vector3(6, -70, 0), "spine": Vector3(12, -26, 0), "head": Vector3(-10, 66, 0),
			"grip_r": Vector3(-0.56, 1.12, 0.36), "aim": Vector3(-0.85, -0.10, 0.50), "grip_l": Vector3(0.18, 1.14, 0.34),
			"foot_l": Vector3(0.14, 0.102, 0.50), "foot_r": Vector3(-0.22, 0.102, -0.28), "foot_rot_r": Vector3(0, -60, 0)},
		"ov_back": {"pelvis": Vector3(0, -0.04, -0.12), "pelvis_rot": Vector3(-8, -22, 0), "spine": Vector3(-14, -5, 0), "head": Vector3(10, 22, 0),
			"grip_r": Vector3(-0.16, 1.84, -0.02), "aim": Vector3(0.0, 0.82, -0.57), "grip_l": Vector3(0.20, 1.12, 0.34),
			"foot_l": Vector3(0.12, 0.102, 0.26), "foot_r": Vector3(-0.18, 0.102, -0.26), "foot_rot_r": Vector3(0, -34, 0)},
		"ov_hit": {"pelvis": Vector3(0, -0.22, 0.22), "pelvis_rot": Vector3(14, -5, 0), "spine": Vector3(30, 5, 0), "head": Vector3(-26, 10, 0),
			"grip_r": Vector3(-0.14, 1.12, 0.66), "aim": Vector3(0.0, -0.45, 0.89), "grip_l": Vector3(0.12, 1.00, 0.40),
			"foot_l": Vector3(0.10, 0.102, 0.62), "foot_r": Vector3(-0.18, 0.102, -0.34), "foot_rot_r": Vector3(0, -34, 0)},
		"bs_back": {"pelvis": Vector3(0, -0.12, -0.10), "pelvis_rot": Vector3(2, -6, 0), "spine": Vector3(8, -6, 0), "head": Vector3(-6, 8, 0),
			"grip_r": Vector3(-0.26, 1.04, 0.0), "aim": Vector3(-0.05, 0.60, 0.80), "grip_l": Vector3(0.30, 1.16, 0.0),
			"foot_l": Vector3(0.14, 0.102, 0.22), "foot_r": Vector3(-0.17, 0.102, -0.26), "foot_rot_r": Vector3(0, -20, 0)},
		"bs_hit": {"pelvis": Vector3(0, -0.15, 0.22), "pelvis_rot": Vector3(8, -44, 0), "spine": Vector3(14, 6, 0), "head": Vector3(-12, 40, 0),
			"grip_r": Vector3(-0.30, 1.10, -0.06), "aim": Vector3(-0.10, 0.50, 0.85), "grip_l": Vector3(0.16, 1.20, 0.78),
			"foot_l": Vector3(0.12, 0.102, 0.58), "foot_r": Vector3(-0.17, 0.102, -0.26), "foot_rot_r": Vector3(0, -34, 0)},
		"sh_up": {"pelvis": Vector3(0, -0.14, 0), "pelvis_rot": Vector3(4, -26, 0), "spine": Vector3(14, 4, 0), "head": Vector3(-10, 26, 0),
			"grip_r": Vector3(-0.28, 1.12, -0.04), "aim": Vector3(-0.05, 0.50, 0.85), "grip_l": Vector3(0.08, 1.46, 0.48)},
		"sh_imp": {"pelvis": Vector3(0, -0.13, -0.10), "pelvis_rot": Vector3(2, -26, 0), "spine": Vector3(4, 4, 0), "head": Vector3(-2, 26, 0),
			"grip_r": Vector3(-0.30, 1.12, -0.10), "aim": Vector3(-0.05, 0.50, 0.85), "grip_l": Vector3(0.08, 1.42, 0.36)},
		"recoil": {"grip_r": Vector3(-0.40, 1.34, -0.05), "aim": Vector3(-0.3, 0.9, -0.2), "grip_l": Vector3(0.20, 1.12, 0.30)},
		"recoil_b": {"grip_r": Vector3(-0.30, 1.20, -0.10), "aim": Vector3(-0.1, 0.8, 0.2), "grip_l": Vector3(0.40, 1.18, 0.10)},
		"stagger_arms": {"grip_r": Vector3(-0.45, 1.40, 0.0), "aim": Vector3(-0.4, 0.8, 0.2), "grip_l": Vector3(0.58, 1.22, 0.05)},
		"cheer_a": {"pelvis": Vector3(0, -0.04, 0), "pelvis_rot": Vector3(0, -12, 0), "spine": Vector3(-6, 0, 0), "head": Vector3(-14, 12, 0),
			"grip_r": Vector3(-0.22, 1.90, 0.06), "aim": Vector3(0.05, 1, 0.12), "grip_l": Vector3(0.20, 1.45, 0.34),
			"foot_l": Vector3(0.12, 0.102, 0.16), "foot_r": Vector3(-0.14, 0.102, -0.14), "foot_rot_r": Vector3(0, -12, 0)},
		"cheer_b": {"pelvis": Vector3(0, -0.10, 0), "pelvis_rot": Vector3(0, 6, 0), "spine": Vector3(-12, 4, 0), "head": Vector3(-20, -8, 0),
			"grip_r": Vector3(-0.22, 2.02, 0.04), "aim": Vector3(-0.05, 1, 0.05), "grip_l": Vector3(0.22, 1.55, 0.34),
			"foot_l": Vector3(0.12, 0.102, 0.16), "foot_r": Vector3(-0.14, 0.102, -0.14), "foot_rot_r": Vector3(0, -12, 0)},
		"shout_a": {"pelvis": Vector3(0, -0.06, 0), "pelvis_rot": Vector3(-6, 0, 0), "spine": Vector3(-14, 0, 0), "head": Vector3(-24, 0, 0),
			"grip_r": Vector3(-0.32, 1.72, 0.05), "aim": Vector3(0.2, 1, 0.3), "grip_l": Vector3(0.30, 1.62, 0.20),
			"foot_l": Vector3(0.14, 0.102, 0.14), "foot_r": Vector3(-0.14, 0.102, -0.14), "foot_rot_r": Vector3.ZERO},
		"shout_b": {"pelvis": Vector3(0, -0.12, 0), "pelvis_rot": Vector3(6, 0, 0), "spine": Vector3(10, 0, 0), "head": Vector3(10, 0, 0),
			"grip_r": Vector3(-0.30, 1.40, 0.20), "aim": Vector3(0.1, 0.8, 0.6), "grip_l": Vector3(0.28, 1.30, 0.30),
			"foot_l": Vector3(0.14, 0.102, 0.14), "foot_r": Vector3(-0.14, 0.102, -0.14), "foot_rot_r": Vector3.ZERO}},
	"cap": {
		"stance": {"pelvis": Vector3(0, -0.05, -0.02), "pelvis_rot": Vector3(2, -26, 0), "spine": Vector3(6, 4, 0), "head": Vector3(-4, 26, 0),
			"grip_r": Vector3(-0.24, 1.12, 0.18), "aim": Vector3(0.05, 0.50, 0.86), "grip_l": Vector3(0.34, 0.98, 0.10), "pole_l": Vector3(0.7, -0.8, -0.5),
			"pole_r": Vector3(-0.7, -0.8, -0.5),
			"foot_l": Vector3(0.14, 0.102, 0.26), "foot_r": Vector3(-0.19, 0.102, -0.22), "foot_rot_l": Vector3.ZERO, "foot_rot_r": Vector3(0, -30, 0)},
		"engage": {},
		"walk": {"pelvis": Vector3(0, -0.04, 0), "pelvis_rot": Vector3(3, -12, 0), "spine": Vector3(5, 2, 0), "head": Vector3(-4, 12, 0),
			"grip_r": Vector3(-0.26, 1.10, 0.14), "aim": Vector3(0.05, 0.45, 0.88), "grip_l": Vector3(0.30, 0.96, 0.05)},
		"run": {"pelvis": Vector3(0, -0.08, 0.03), "pelvis_rot": Vector3(10, -10, 0), "spine": Vector3(14, 2, 0), "head": Vector3(-16, 10, 0),
			"grip_r": Vector3(-0.27, 1.08, 0.12), "aim": Vector3(0.05, 0.35, 0.9), "grip_l": Vector3(0.30, 0.98, 0.0)},
		"charge": {"pelvis": Vector3(0, -0.10, 0.05), "pelvis_rot": Vector3(14, -8, 0), "spine": Vector3(20, 2, 0), "head": Vector3(-24, 8, 0),
			"grip_r": Vector3(-0.30, 1.0, -0.22), "aim": Vector3(-0.10, 0.25, -0.95), "grip_l": Vector3(0.32, 1.05, 0.20)},
		"c_back": {"pelvis": Vector3(0, -0.16, -0.10), "pelvis_rot": Vector3(0, -80, 0), "spine": Vector3(6, -24, 0), "head": Vector3(-6, 82, 0),
			"grip_r": Vector3(-0.55, 1.50, -0.20), "aim": Vector3(-0.50, 0.70, -0.50), "grip_l": Vector3(0.30, 1.30, 0.20),
			"foot_l": Vector3(0.16, 0.102, 0.34), "foot_r": Vector3(-0.26, 0.102, -0.30), "foot_rot_r": Vector3(0, -70, 0)},
		"c_hit": {"pelvis": Vector3(0, -0.20, 0.24), "pelvis_rot": Vector3(8, 40, 0), "spine": Vector3(16, 24, 0), "head": Vector3(-16, -50, 0),
			"grip_r": Vector3(0.18, 1.24, 0.62), "aim": Vector3(0.82, -0.12, 0.55), "grip_l": Vector3(-0.30, 1.00, 0.30),
			"foot_l": Vector3(0.14, 0.102, 0.64), "foot_r": Vector3(-0.20, 0.12, -0.36), "foot_rot_r": Vector3(20, -20, 0)},
		"o_back": {"pelvis": Vector3(0, -0.02, -0.14), "pelvis_rot": Vector3(-10, -22, 0), "spine": Vector3(-18, -6, 0), "head": Vector3(12, 22, 0),
			"grip_r": Vector3(-0.16, 1.92, -0.08), "aim": Vector3(0.0, 0.75, -0.66), "grip_l": Vector3(0.34, 1.50, 0.10),
			"foot_l": Vector3(0.14, 0.102, 0.24), "foot_r": Vector3(-0.20, 0.102, -0.28), "foot_rot_r": Vector3(0, -30, 0)},
		"o_hit": {"pelvis": Vector3(0, -0.26, 0.26), "pelvis_rot": Vector3(16, -6, 0), "spine": Vector3(34, 6, 0), "head": Vector3(-30, 10, 0),
			"grip_r": Vector3(-0.14, 1.10, 0.74), "aim": Vector3(0.0, -0.55, 0.83), "grip_l": Vector3(0.22, 1.00, 0.40),
			"foot_l": Vector3(0.12, 0.102, 0.70), "foot_r": Vector3(-0.20, 0.102, -0.36), "foot_rot_r": Vector3(0, -30, 0)},
		"l_back": {"pelvis": Vector3(0, -0.30, -0.16), "pelvis_rot": Vector3(2, -44, 0), "spine": Vector3(10, -12, 0), "head": Vector3(-6, 44, 0),
			"grip_r": Vector3(-0.30, 1.08, -0.26), "aim": Vector3(-0.08, 0.10, 0.99), "grip_l": Vector3(0.36, 1.10, 0.10),
			"foot_l": Vector3(0.16, 0.102, 0.30), "foot_r": Vector3(-0.22, 0.102, -0.36), "foot_rot_r": Vector3(0, -50, 0)},
		"l_hit": {"pelvis": Vector3(0, -0.30, 0.28), "pelvis_rot": Vector3(10, -4, 0), "spine": Vector3(22, 6, 0), "head": Vector3(-20, 2, 0),
			"grip_r": Vector3(-0.08, 1.16, 0.84), "aim": Vector3(0.02, 0.02, 1.0), "grip_l": Vector3(0.44, 1.00, -0.06),
			"foot_l": Vector3(0.16, 0.102, 0.72), "foot_r": Vector3(-0.22, 0.102, -0.36), "foot_rot_r": Vector3(0, -14, 0)},
		"m_up": {"pelvis": Vector3(0, -0.02, 0), "pelvis_rot": Vector3(-4, -8, 0), "spine": Vector3(-8, 0, 0), "head": Vector3(-6, 8, 0),
			"grip_r": Vector3(-0.20, 1.96, 0.06), "aim": Vector3(0.0, 1.0, 0.05), "grip_l": Vector3(0.34, 1.10, 0.20),
			"foot_l": Vector3(0.16, 0.102, 0.20), "foot_r": Vector3(-0.20, 0.102, -0.18), "foot_rot_r": Vector3(0, -16, 0)},
		"m_call": {"pelvis": Vector3(0, -0.06, 0.04), "pelvis_rot": Vector3(2, 4, 0), "spine": Vector3(10, 4, 0), "head": Vector3(-10, -2, 0),
			"grip_r": Vector3(-0.16, 1.80, 0.34), "aim": Vector3(0.0, 0.55, 0.83), "grip_l": Vector3(0.40, 1.40, 0.42),
			"foot_l": Vector3(0.16, 0.102, 0.30), "foot_r": Vector3(-0.20, 0.102, -0.20), "foot_rot_r": Vector3(0, -16, 0)},
		"recoil": {"grip_r": Vector3(-0.40, 1.34, -0.05), "aim": Vector3(-0.3, 0.9, -0.2), "grip_l": Vector3(0.40, 1.15, 0.0)}},
	"bow": {
		"stance": {"pelvis": Vector3(0, -0.04, 0), "pelvis_rot": Vector3(0, -60, 0), "spine": Vector3(4, 4, 0), "head": Vector3(-4, 58, 0),
			"grip_l": Vector3(0.30, 1.00, 0.22), "aim": Vector3(0.08, 0.45, 0.89), "pole_l": Vector3(0.7, -0.8, -0.5),
			"grip_r": Vector3(-0.26, 0.98, 0.02), "pole_r": Vector3(-0.7, -0.8, -0.5),
			"foot_l": Vector3(0.12, 0.102, 0.22), "foot_r": Vector3(-0.14, 0.102, -0.20), "foot_rot_l": Vector3.ZERO, "foot_rot_r": Vector3.ZERO},
		"engage": {},
		"walk": {"pelvis": Vector3(0, -0.04, 0), "pelvis_rot": Vector3(3, -20, 0), "spine": Vector3(6, 2, 0), "head": Vector3(-6, 20, 0),
			"grip_l": Vector3(0.30, 1.00, 0.22), "aim": Vector3(0.08, 0.45, 0.89), "grip_r": Vector3(-0.26, 0.98, 0.02)},
		"run": {"pelvis": Vector3(0, -0.08, 0.03), "pelvis_rot": Vector3(10, -12, 0), "spine": Vector3(14, 2, 0), "head": Vector3(-16, 10, 0),
			"grip_l": Vector3(0.28, 1.02, 0.24), "aim": Vector3(0.05, 0.40, 0.90), "grip_r": Vector3(-0.27, 1.02, 0.06)},
		"crouch": {"pelvis": Vector3(0, -0.30, 0.02), "pelvis_rot": Vector3(10, -34, 0), "spine": Vector3(26, 4, 0), "head": Vector3(-24, 32, 0),
			"grip_l": Vector3(0.30, 0.90, 0.30), "aim": Vector3(0.08, 0.40, 0.90), "grip_r": Vector3(-0.26, 0.92, 0.10)},
		"dr_a": {"pelvis_rot": Vector3(0, -84, 0), "spine": Vector3(2, 2, 0), "head": Vector3(-3, 82, 0),
			"grip_l": Vector3(0.02, 1.42, 0.54), "aim": Vector3(0.02, 1, 0.05), "pole_l": Vector3(0.5, -0.9, -0.3),
			"grip_r": Vector3(-0.10, 1.40, 0.14), "pole_r": Vector3(-0.3, -0.3, -1.0)},
		"dr_full": {"pelvis_rot": Vector3(0, -86, 0), "spine": Vector3(2, 4, 0), "head": Vector3(-3, 84, 0),
			"grip_l": Vector3(0.02, 1.46, 0.62), "aim": Vector3(0.02, 1, 0.04), "pole_l": Vector3(0.5, -0.9, -0.3),
			"grip_r": Vector3(-0.07, 1.52, 0.08), "pole_r": Vector3(-0.3, 0.0, -1.0)},
		"dr_rel": {"pelvis_rot": Vector3(0, -85, 0), "spine": Vector3(2, 3, 0), "head": Vector3(-3, 83, 0),
			"grip_l": Vector3(0.02, 1.47, 0.64), "aim": Vector3(0.02, 1, 0.04), "pole_l": Vector3(0.5, -0.9, -0.3),
			"grip_r": Vector3(-0.07, 1.44, -0.16), "pole_r": Vector3(-0.3, 0.2, -1.0)},
		"dr_nock": {"pelvis_rot": Vector3(0, -70, 0), "spine": Vector3(4, 4, 0), "head": Vector3(-4, 68, 0),
			"grip_l": Vector3(0.20, 1.10, 0.40), "aim": Vector3(0.05, 0.6, 0.8), "pole_l": Vector3(0.6, -0.8, -0.4),
			"grip_r": Vector3(-0.22, 1.20, -0.26), "pole_r": Vector3(-0.5, -0.5, -0.6)},
		"vd_a": {"pelvis": Vector3(0, -0.06, -0.06), "pelvis_rot": Vector3(0, -84, 0), "spine": Vector3(-14, 4, 0), "head": Vector3(-16, 82, 0),
			"grip_l": Vector3(0.04, 1.86, 0.42), "aim": Vector3(0.02, 0.64, -0.77), "pole_l": Vector3(0.5, -0.9, -0.3),
			"grip_r": Vector3(-0.10, 1.62, 0.06), "pole_r": Vector3(-0.3, -0.3, -1.0)},
		"vd_full": {"pelvis": Vector3(0, -0.08, -0.08), "pelvis_rot": Vector3(0, -86, 0), "spine": Vector3(-20, 4, 0), "head": Vector3(-22, 84, 0),
			"grip_l": Vector3(0.04, 1.94, 0.46), "aim": Vector3(0.02, 0.64, -0.77), "pole_l": Vector3(0.5, -0.9, -0.3),
			"grip_r": Vector3(-0.07, 1.62, 0.0), "pole_r": Vector3(-0.3, 0.0, -1.0)},
		"vd_rel": {"pelvis": Vector3(0, -0.08, -0.06), "pelvis_rot": Vector3(0, -85, 0), "spine": Vector3(-18, 4, 0), "head": Vector3(-20, 83, 0),
			"grip_l": Vector3(0.04, 1.96, 0.48), "aim": Vector3(0.02, 0.64, -0.77), "pole_l": Vector3(0.5, -0.9, -0.3),
			"grip_r": Vector3(-0.07, 1.58, -0.22), "pole_r": Vector3(-0.3, 0.2, -1.0)},
		"recoil": {"grip_l": Vector3(0.30, 1.10, 0.28), "aim": Vector3(0.08, 0.5, 0.86), "grip_r": Vector3(-0.26, 0.98, 0.0), "pole_r": Vector3(-0.7, -0.8, -0.5)},
		"recoil_b": {"grip_l": Vector3(0.40, 1.20, 0.10), "aim": Vector3(0.2, 0.8, 0.5), "grip_r": Vector3(-0.35, 1.25, 0.0)},
		"stagger_arms": {"grip_l": Vector3(0.55, 1.25, 0.05), "aim": Vector3(0.5, 0.7, 0.4), "grip_r": Vector3(-0.50, 1.30, 0.0)},
		"cheer_a": {"pelvis": Vector3(0, -0.04, 0), "pelvis_rot": Vector3(0, -10, 0), "spine": Vector3(-6, 0, 0), "head": Vector3(-14, 10, 0),
			"grip_l": Vector3(0.28, 1.90, 0.06), "aim": Vector3(0.1, 1, 0.1), "grip_r": Vector3(-0.30, 1.50, 0.20),
			"foot_l": Vector3(0.12, 0.102, 0.16), "foot_r": Vector3(-0.14, 0.102, -0.14)},
		"cheer_b": {"pelvis": Vector3(0, -0.10, 0), "pelvis_rot": Vector3(0, 6, 0), "spine": Vector3(-12, 4, 0), "head": Vector3(-20, -8, 0),
			"grip_l": Vector3(0.28, 2.04, 0.04), "aim": Vector3(-0.05, 1, 0.05), "grip_r": Vector3(-0.30, 1.62, 0.20),
			"foot_l": Vector3(0.12, 0.102, 0.16), "foot_r": Vector3(-0.14, 0.102, -0.14)},
		"shout_a": {"pelvis": Vector3(0, -0.06, 0), "pelvis_rot": Vector3(-6, 0, 0), "spine": Vector3(-14, 0, 0), "head": Vector3(-24, 0, 0),
			"grip_l": Vector3(0.30, 1.74, 0.10), "aim": Vector3(0.2, 1, 0.3), "grip_r": Vector3(-0.30, 1.72, 0.05),
			"foot_l": Vector3(0.14, 0.102, 0.14), "foot_r": Vector3(-0.14, 0.102, -0.14)},
		"shout_b": {"pelvis": Vector3(0, -0.12, 0), "pelvis_rot": Vector3(6, 0, 0), "spine": Vector3(10, 0, 0), "head": Vector3(10, 0, 0),
			"grip_l": Vector3(0.30, 1.40, 0.24), "aim": Vector3(0.1, 0.8, 0.6), "grip_r": Vector3(-0.30, 1.40, 0.20),
			"foot_l": Vector3(0.14, 0.102, 0.14), "foot_r": Vector3(-0.14, 0.102, -0.14)}},
	## Shared limp bodies: no IK, so these also serve the clips of every family (falls, lying, get up, panic).
	"any": {
		"stance": {"pelvis": Vector3(0, -0.03, 0), "pelvis_rot": Vector3.ZERO, "spine": Vector3(4, 0, 0), "head": Vector3.ZERO,
			"ua_r": Vector3(-6, 0, -10), "la_r": Vector3(-18, 0, 0), "hand_r": Vector3.ZERO, "ua_l": Vector3(-6, 0, 10), "la_l": Vector3(-18, 0, 0), "hand_l": Vector3.ZERO,
			"ul_r": Vector3(0, 0, -2), "ll_r": Vector3(6, 0, 0), "ul_l": Vector3(0, 0, 2), "ll_l": Vector3(6, 0, 0)},
		"panic": {"pelvis": Vector3(0, -0.07, 0.03), "pelvis_rot": Vector3(10, 0, 0), "spine": Vector3(8, 0, 0), "head": Vector3(-16, 0, 0),
			"ua_r": Vector3(-150, 0, -22), "la_r": Vector3(-30, 0, 0), "ua_l": Vector3(-150, 0, 22), "la_l": Vector3(-30, 0, 0)},
		"lying_up": {"pelvis": Vector3(0, -0.75, 0.0), "pelvis_rot": Vector3(-90, 0, 0), "spine": Vector3(-4, 0, 0), "head": Vector3(-6, 12, 0),
			"ua_r": Vector3(0, 0, -26), "la_r": Vector3(-12, 0, 0), "ua_l": Vector3(0, 0, 26), "la_l": Vector3(-12, 0, 0),
			"ul_r": Vector3(-8, 0, -8), "ll_r": Vector3(10, 0, 0), "ul_l": Vector3(-8, 0, 8), "ll_l": Vector3(10, 0, 0)},
		"lying_dn": {"pelvis": Vector3(0, -0.75, 0.0), "pelvis_rot": Vector3(90, 0, 0), "spine": Vector3(-4, 0, 0), "head": Vector3(-6, 70, 0),
			"ua_r": Vector3(-2, -5, -34), "la_r": Vector3(-26, 0, 0), "ua_l": Vector3(-4, 5, 35), "la_l": Vector3(-22, 0, 0),
			"ul_r": Vector3(4, 0, -8), "ll_r": Vector3(14, 0, 0), "ul_l": Vector3(4, 0, 8), "ll_l": Vector3(14, 0, 0)},
		"lying_side": {"pelvis": Vector3(0, -0.68, 0.0), "pelvis_rot": Vector3(0, -90, 78), "spine": Vector3(14, 0, 0), "head": Vector3(10, 0, 0),
			"ua_r": Vector3(-42, 2, -3), "la_r": Vector3(-70, 0, 0), "ua_l": Vector3(-20, 0, 20), "la_l": Vector3(-50, 0, 0),
			"ul_r": Vector3(-50, 4, 12), "ll_r": Vector3(66, 0, 0), "ul_l": Vector3(-30, 0, 4), "ll_l": Vector3(50, 0, 0)},
		"lying_twist": {"pelvis": Vector3(0, -0.75, 0.0), "pelvis_rot": Vector3(-90, 0, 0), "spine": Vector3(2, 16, 0), "head": Vector3(0, -30, 0),
			"ua_r": Vector3(-60, 0, -50), "la_r": Vector3(-30, 0, 0), "ua_l": Vector3(0, -15, 41), "la_l": Vector3(-60, 0, 0),
			"ul_r": Vector3(-30, 0, -12), "ll_r": Vector3(40, 0, 0), "ul_l": Vector3(-6, 0, 14), "ll_l": Vector3(8, 0, 0)},
		"spin_end": {"pelvis_rot": Vector3(-90, 360, 0)},
		# Falls: hit, buckle, drop.
		"d_hit_b": {"pelvis": Vector3(0, -0.08, -0.10), "pelvis_rot": Vector3(-14, 0, 0), "spine": Vector3(-26, 0, 0), "head": Vector3(-22, 0, 0),
			"ua_r": Vector3(-50, 0, -55), "la_r": Vector3(-30, 0, 0), "ua_l": Vector3(-50, 0, 55), "la_l": Vector3(-30, 0, 0),
			"ul_r": Vector3(-6, 0, -4), "ll_r": Vector3(14, 0, 0), "ul_l": Vector3(8, 0, 4), "ll_l": Vector3(24, 0, 0)},
		"d_hit_f": {"pelvis": Vector3(0, -0.10, 0.08), "pelvis_rot": Vector3(14, 0, 0), "spine": Vector3(30, 0, 0), "head": Vector3(10, 0, 0),
			"ua_r": Vector3(-30, 0, -30), "la_r": Vector3(-90, 0, 0), "ua_l": Vector3(-30, 0, 30), "la_l": Vector3(-90, 0, 0),
			"ul_r": Vector3(-10, 0, -3), "ll_r": Vector3(20, 0, 0), "ul_l": Vector3(-10, 0, 3), "ll_l": Vector3(20, 0, 0)},
		"d_buckle_b": {"pelvis": Vector3(0, -0.17, -0.10), "pelvis_rot": Vector3(-30, 0, 0), "spine": Vector3(-10, 0, 0), "head": Vector3(-10, 0, 0),
			"ua_r": Vector3(-40, 0, -70), "la_r": Vector3(-20, 0, 0), "ua_l": Vector3(-40, 0, 70), "la_l": Vector3(-20, 0, 0),
			"ul_r": Vector3(-40, 0, -6), "ll_r": Vector3(70, 0, 0), "ul_l": Vector3(-30, 0, 6), "ll_l": Vector3(60, 0, 0)},
		"d_fall_b": {"pelvis": Vector3(0, -0.58, -0.05), "pelvis_rot": Vector3(-68, 0, 0), "spine": Vector3(-4, 0, 0), "head": Vector3(-8, 0, 0),
			"ua_r": Vector3(-10, 0, -50), "la_r": Vector3(-20, 0, 0), "ua_l": Vector3(-10, 0, 50), "la_l": Vector3(-20, 0, 0),
			"ul_r": Vector3(-20, 0, -8), "ll_r": Vector3(30, 0, 0), "ul_l": Vector3(-20, 0, 8), "ll_l": Vector3(30, 0, 0)},
		"d_kneel": {"pelvis": Vector3(0, -0.35, 0.04), "pelvis_rot": Vector3(8, 0, 0), "spine": Vector3(22, 0, 0), "head": Vector3(8, 0, 0),
			"ua_r": Vector3(-20, 0, -14), "la_r": Vector3(-60, 0, 0), "ua_l": Vector3(-20, 0, 14), "la_l": Vector3(-60, 0, 0),
			"ul_r": Vector3(-6, 0, -4), "ll_r": Vector3(92, 0, 0), "ul_l": Vector3(-6, 0, 4), "ll_l": Vector3(92, 0, 0)},
		"d_fall_f": {"pelvis": Vector3(0, -0.66, 0.10), "pelvis_rot": Vector3(62, 0, 0), "spine": Vector3(-6, 0, 0), "head": Vector3(-10, 40, 0),
			"ua_r": Vector3(-50, 0, -30), "la_r": Vector3(-40, 0, 0), "ua_l": Vector3(-50, 0, 30), "la_l": Vector3(-40, 0, 0),
			"ul_r": Vector3(10, 0, -6), "ll_r": Vector3(25, 0, 0), "ul_l": Vector3(10, 0, 6), "ll_l": Vector3(25, 0, 0)},
		"d_sag": {"pelvis": Vector3(0, -0.2, 0.0), "pelvis_rot": Vector3(6, -40, 40), "spine": Vector3(20, 0, 10), "head": Vector3(10, 0, 0),
			"ua_r": Vector3(-30, 0, -10), "la_r": Vector3(-50, 0, 0), "ua_l": Vector3(10, 0, 30), "la_l": Vector3(-30, 0, 0),
			"ul_r": Vector3(-30, 0, -6), "ll_r": Vector3(80, 0, 0), "ul_l": Vector3(-20, 0, 6), "ll_l": Vector3(70, 0, 0)},
		"d_spin_a": {"pelvis": Vector3(0, -0.12, 0.0), "pelvis_rot": Vector3(-16, 150, 0), "spine": Vector3(-10, 0, 0), "head": Vector3(-12, 0, 0),
			"ua_r": Vector3(-30, 0, -80), "la_r": Vector3(-20, 0, 0), "ua_l": Vector3(-30, 0, 80), "la_l": Vector3(-20, 0, 0),
			"ul_r": Vector3(-10, 0, -6), "ll_r": Vector3(30, 0, 0), "ul_l": Vector3(10, 0, 6), "ll_l": Vector3(40, 0, 0)},
		"d_spin_b": {"pelvis": Vector3(0, -0.25, 0.0), "pelvis_rot": Vector3(-44, 280, 0), "spine": Vector3(-6, 0, 0), "head": Vector3(-10, 0, 0),
			"ua_r": Vector3(-20, 0, -70), "la_r": Vector3(-20, 0, 0), "ua_l": Vector3(-20, 0, 70), "la_l": Vector3(-20, 0, 0),
			"ul_r": Vector3(-30, 0, -8), "ll_r": Vector3(50, 0, 0), "ul_l": Vector3(-20, 0, 8), "ll_l": Vector3(40, 0, 0)},
		"d_spin_c": {"pelvis": Vector3(0, -0.68, 0.0), "pelvis_rot": Vector3(-78, 340, 0), "spine": Vector3(-2, 8, 0), "head": Vector3(-4, -20, 0),
			"ua_r": Vector3(-40, 0, -50), "la_r": Vector3(-30, 0, 0), "ua_l": Vector3(0, -10, 41), "la_l": Vector3(-50, 0, 0),
			"ul_r": Vector3(-30, 0, -12), "ll_r": Vector3(40, 0, 0), "ul_l": Vector3(-6, 0, 14), "ll_l": Vector3(8, 0, 0)},
		# Air: the body turns toward its lying pose while it flies.
		"a_back": {"pelvis": Vector3(0, -0.20, -0.05), "pelvis_rot": Vector3(-52, 0, 0), "spine": Vector3(-18, 0, 0), "head": Vector3(-20, 0, 0),
			"ua_r": Vector3(-130, 0, -40), "la_r": Vector3(-20, 0, 0), "ua_l": Vector3(-130, 0, 40), "la_l": Vector3(-20, 0, 0),
			"ul_r": Vector3(-40, 0, -8), "ll_r": Vector3(40, 0, 0), "ul_l": Vector3(-20, 0, 8), "ll_l": Vector3(20, 0, 0)},
		"a_front": {"pelvis": Vector3(0, -0.20, 0.05), "pelvis_rot": Vector3(48, 0, 0), "spine": Vector3(10, 0, 0), "head": Vector3(-30, 0, 0),
			"ua_r": Vector3(-150, 0, -30), "la_r": Vector3(-20, 0, 0), "ua_l": Vector3(-150, 0, 30), "la_l": Vector3(-20, 0, 0),
			"ul_r": Vector3(20, 0, -8), "ll_r": Vector3(60, 0, 0), "ul_l": Vector3(10, 0, 8), "ll_l": Vector3(70, 0, 0)},
		"a_side": {"pelvis": Vector3(0, -0.20, 0.0), "pelvis_rot": Vector3(-20, -50, 50), "spine": Vector3(10, 0, 20), "head": Vector3(0, 0, 10),
			"ua_r": Vector3(-90, 0, -60), "la_r": Vector3(-40, 0, 0), "ua_l": Vector3(-60, 0, 70), "la_l": Vector3(-30, 0, 0),
			"ul_r": Vector3(-50, 0, -8), "ll_r": Vector3(70, 0, 0), "ul_l": Vector3(-10, 0, 8), "ll_l": Vector3(30, 0, 0)},
		"a_spin": {"pelvis": Vector3(0, -0.22, 0.0), "pelvis_rot": Vector3(-40, 200, 0), "spine": Vector3(-6, 0, 0), "head": Vector3(-10, 0, 0),
			"ua_r": Vector3(-110, 0, -60), "la_r": Vector3(-20, 0, 0), "ua_l": Vector3(-110, 0, 60), "la_l": Vector3(-20, 0, 0),
			"ul_r": Vector3(-30, 0, -8), "ll_r": Vector3(50, 0, 0), "ul_l": Vector3(-10, 0, 8), "ll_l": Vector3(30, 0, 0)},
		# Get up: sit, squat, rise; or hands and knees, kneel, rise.
		"g_sit": {"pelvis": Vector3(0, -0.77, 0.0), "pelvis_rot": Vector3(0, 0, 0), "spine": Vector3(8, 0, 0), "head": Vector3(0, 0, 0),
			"ua_r": Vector3(40, 0, -16), "la_r": Vector3(-10, 0, 0), "ua_l": Vector3(40, 0, 16), "la_l": Vector3(-10, 0, 0),
			"ul_r": Vector3(-88, 0, -6), "ll_r": Vector3(4, 0, 0), "ul_l": Vector3(-88, 0, 6), "ll_l": Vector3(4, 0, 0)},
		"g_squat": {"pelvis": Vector3(0, -0.49, 0.05), "pelvis_rot": Vector3(0, 0, 0), "spine": Vector3(30, 0, 0), "head": Vector3(-14, 0, 0),
			"ua_r": Vector3(-40, 0, -18), "la_r": Vector3(-50, 0, 0), "ua_l": Vector3(-40, 0, 18), "la_l": Vector3(-50, 0, 0),
			"ul_r": Vector3(-105, 0, -8), "ll_r": Vector3(130, 0, 0), "ul_l": Vector3(-105, 0, 8), "ll_l": Vector3(130, 0, 0)},
		"g_rise": {"pelvis": Vector3(0, -0.15, 0.02), "pelvis_rot": Vector3(0, 0, 0), "spine": Vector3(24, 0, 0), "head": Vector3(-14, 0, 0),
			"ua_r": Vector3(-24, 0, -16), "la_r": Vector3(-40, 0, 0), "ua_l": Vector3(-24, 0, 16), "la_l": Vector3(-40, 0, 0),
			"ul_r": Vector3(-56, 0, -6), "ll_r": Vector3(70, 0, 0), "ul_l": Vector3(-56, 0, 6), "ll_l": Vector3(70, 0, 0)},
		"g_fours": {"pelvis": Vector3(0, -0.28, 0.0), "pelvis_rot": Vector3(75, 0, 0), "spine": Vector3(-12, 0, 0), "head": Vector3(-25, 0, 0),
			"ua_r": Vector3(-75, 0, -10), "la_r": Vector3(-5, 0, 0), "ua_l": Vector3(-75, 0, 10), "la_l": Vector3(-5, 0, 0),
			"ul_r": Vector3(-75, 0, -4), "ll_r": Vector3(85, 0, 0), "ul_l": Vector3(-75, 0, 4), "ll_l": Vector3(85, 0, 0)}},
	## Bodies shared by all styles (names looked up after the style's own poses). Only body keys, so the style keeps its hands on the weapon.
	"body": {
		"hit_f": {"pelvis": Vector3(0, -0.13, -0.16), "pelvis_rot": Vector3(-10, -20, 6), "spine": Vector3(-34, 22, 14), "head": Vector3(-26, -20, 10),
			"foot_l": Vector3(0.14, 0.102, 0.16), "foot_r": Vector3(-0.2, 0.102, -0.42)},
		"hit_b": {"pelvis": Vector3(0, -0.13, 0.16), "pelvis_rot": Vector3(10, -20, 6), "spine": Vector3(34, 22, 14), "head": Vector3(26, -20, 10),
			"foot_l": Vector3(0.14, 0.102, -0.16), "foot_r": Vector3(-0.2, 0.102, 0.42)},
		"hit_l": {"pelvis": Vector3(-0.14, -0.12, 0), "pelvis_rot": Vector3(0, -10, -12), "spine": Vector3(6, 10, -24), "head": Vector3(0, -10, -18),
			"foot_l": Vector3(0.05, 0.102, 0.15), "foot_r": Vector3(-0.34, 0.102, -0.20)},
		"hit_r": {"pelvis": Vector3(0.14, -0.12, 0), "pelvis_rot": Vector3(0, -10, 12), "spine": Vector3(6, 10, 24), "head": Vector3(0, -10, 18),
			"foot_l": Vector3(0.34, 0.102, 0.30), "foot_r": Vector3(-0.05, 0.102, -0.25)},
		"stg_a": {"pelvis": Vector3(0, -0.10, -0.18), "pelvis_rot": Vector3(-6, -10, 0), "spine": Vector3(-26, 10, 8), "head": Vector3(-12, -6, 0),
			"foot_l": Vector3(0.08, 0.25, -0.05), "foot_r": Vector3(-0.18, 0.102, -0.50)},
		"stg_b": {"pelvis": Vector3(0, -0.20, -0.10), "pelvis_rot": Vector3(8, -30, 0), "spine": Vector3(30, 8, 0), "head": Vector3(-14, 26, 0),
			"foot_l": Vector3(0.16, 0.102, 0.10), "foot_r": Vector3(-0.18, 0.102, -0.40)}}}

## Key lists: [normalized time, pose name or names, ease]. Ease 0 smoothstep, 1 fast start, 2 fast end, 3 linear.
const KEYS := {
	"spear": {
		"thrust_windup": [[0.0, "stance"], [0.7, "t_back"], [1.0, "t_back"]],
		"thrust_strike": [[0.0, "t_back"], [0.31, "t_hit", 1], [1.0, "t_hit"]],
		"thrust_recover": [[0.0, "t_hit"], [0.15, "t_hit"], [1.0, "stance"]],
		"sweep_windup": [[0.0, "stance"], [0.75, "s_back"], [1.0, "s_back"]],
		"sweep_strike": [[0.0, "s_back"], [0.45, "s_hit", 1], [1.0, "s_hit"]],
		"sweep_recover": [[0.0, "s_hit"], [0.2, "s_hit"], [1.0, "stance"]],
		"hit_f": [[0.0, "stance"], [0.12, ["hit_f", "recoil"]], [0.45, ["hit_f", "recoil"]], [1.0, "stance"]],
		"hit_b": [[0.0, "stance"], [0.12, ["hit_b", "recoil_b"]], [0.45, ["hit_b", "recoil_b"]], [1.0, "stance"]],
		"hit_l": [[0.0, "stance"], [0.12, ["hit_l", "recoil"]], [0.45, ["hit_l", "recoil"]], [1.0, "stance"]],
		"hit_r": [[0.0, "stance"], [0.12, ["hit_r", "recoil"]], [0.45, ["hit_r", "recoil"]], [1.0, "stance"]],
		"stagger": [[0.0, "stance"], [0.10, ["hit_f", "stagger_arms"]], [0.38, ["stg_a", "stagger_arms"]], [0.68, ["stg_b", "recoil_b"]], [1.0, "stance"]],
		"cheer_0": [[0.0, "cheer_a"], [0.5, "cheer_b"], [1.0, "cheer_a"]],
		"cheer_1": [[0.0, "shout_a"], [0.5, "shout_b"], [1.0, "shout_a"]]},
	"blade": {
		"cut_r_windup": [[0.0, "stance"], [0.75, "cr_back"], [1.0, "cr_back"]],
		"cut_r_strike": [[0.0, "cr_back"], [0.4, "cr_hit", 1], [1.0, "cr_hit"]],
		"cut_r_recover": [[0.0, "cr_hit"], [0.15, "cr_hit"], [1.0, "stance"]],
		"cut_l_windup": [[0.0, "stance"], [0.75, "cl_back"], [1.0, "cl_back"]],
		"cut_l_strike": [[0.0, "cl_back"], [0.4, "cl_hit", 1], [1.0, "cl_hit"]],
		"cut_l_recover": [[0.0, "cl_hit"], [0.15, "cl_hit"], [1.0, "stance"]],
		"over_windup": [[0.0, "stance"], [0.75, "ov_back"], [1.0, "ov_back"]],
		"over_strike": [[0.0, "ov_back"], [0.4, "ov_hit", 1], [1.0, "ov_hit"]],
		"over_recover": [[0.0, "ov_hit"], [0.18, "ov_hit"], [1.0, "stance"]],
		"bash_windup": [[0.0, "stance"], [0.75, "bs_back"], [1.0, "bs_back"]],
		"bash_strike": [[0.0, "bs_back"], [0.4, "bs_hit", 1], [1.0, "bs_hit"]],
		"bash_recover": [[0.0, "bs_hit"], [0.2, "bs_hit"], [1.0, "stance"]],
		"shield_raise": [[0.0, "stance"], [1.0, "sh_up"]],
		"shield_hold": [[0.0, "sh_up"], [0.5, ["sh_up", "sh_imp"]], [1.0, "sh_up"]],
		"shield_impact": [[0.0, "sh_up"], [0.2, "sh_imp", 1], [1.0, "sh_up"]],
		"hit_f": [[0.0, "stance"], [0.12, ["hit_f", "recoil"]], [0.45, ["hit_f", "recoil"]], [1.0, "stance"]],
		"hit_b": [[0.0, "stance"], [0.12, ["hit_b", "recoil_b"]], [0.45, ["hit_b", "recoil_b"]], [1.0, "stance"]],
		"hit_l": [[0.0, "stance"], [0.12, ["hit_l", "recoil"]], [0.45, ["hit_l", "recoil"]], [1.0, "stance"]],
		"hit_r": [[0.0, "stance"], [0.12, ["hit_r", "recoil"]], [0.45, ["hit_r", "recoil"]], [1.0, "stance"]],
		"stagger": [[0.0, "stance"], [0.10, ["hit_f", "stagger_arms"]], [0.38, ["stg_a", "stagger_arms"]], [0.68, ["stg_b", "recoil_b"]], [1.0, "stance"]],
		"cheer_0": [[0.0, "cheer_a"], [0.5, "cheer_b"], [1.0, "cheer_a"]],
		"cheer_1": [[0.0, "shout_a"], [0.5, "shout_b"], [1.0, "shout_a"]]},
	"cap": {
		"cut_r_windup": [[0.0, "stance"], [0.75, "c_back"], [1.0, "c_back"]],
		"cut_r_strike": [[0.0, "c_back"], [0.4, "c_hit", 1], [1.0, "c_hit"]],
		"cut_r_recover": [[0.0, "c_hit"], [0.15, "c_hit"], [1.0, "stance"]],
		"over_windup": [[0.0, "stance"], [0.75, "o_back"], [1.0, "o_back"]],
		"over_strike": [[0.0, "o_back"], [0.4, "o_hit", 1], [1.0, "o_hit"]],
		"over_recover": [[0.0, "o_hit"], [0.18, "o_hit"], [1.0, "stance"]],
		"lunge_windup": [[0.0, "stance"], [0.75, "l_back"], [1.0, "l_back"]],
		"lunge_strike": [[0.0, "l_back"], [0.35, "l_hit", 1], [1.0, "l_hit"]],
		"lunge_recover": [[0.0, "l_hit"], [0.2, "l_hit"], [1.0, "stance"]],
		"spin_windup": [[0.0, "stance"], [0.75, "c_back"], [1.0, "c_back"]],
		"spin_strike": [[0.0, "c_back"], [0.2, "c_back"], [0.5, "c_back"], [1.0, "c_hit"]],
		"spin_recover": [[0.0, "c_hit"], [0.2, "c_hit"], [1.0, "stance"]],
		"cmd_windup": [[0.0, "stance"], [0.8, "m_up"], [1.0, "m_up"]],
		"cmd_strike": [[0.0, "m_up"], [0.35, "m_call", 1], [0.7, "m_call"], [1.0, "m_up"]],
		"cmd_recover": [[0.0, "m_up"], [0.2, "m_up"], [1.0, "stance"]]},
	"bow": {
		"draw": [[0.0, "stance"], [0.35, "dr_nock"], [0.8, "dr_full"], [1.0, "dr_full"]],
		"hold": [[0.0, "dr_full"], [0.5, ["dr_full", "dr_a"]], [1.0, "dr_full"]],
		"shoot": [[0.0, "dr_full"], [0.35, "dr_rel", 1], [1.0, "dr_rel"]],
		"recoil": [[0.0, "dr_rel"], [0.3, "recoil_b"], [1.0, "stance"]],
		"volley_draw": [[0.0, "stance"], [0.35, "dr_nock"], [0.8, "vd_full"], [1.0, "vd_full"]],
		"volley_hold": [[0.0, "vd_full"], [0.5, ["vd_full", "vd_a"]], [1.0, "vd_full"]],
		"volley_shoot": [[0.0, "vd_full"], [0.35, "vd_rel", 1], [1.0, "vd_rel"]],
		"volley_recoil": [[0.0, "vd_rel"], [0.3, "recoil_b"], [1.0, "stance"]],
		"hit_f": [[0.0, "stance"], [0.12, ["hit_f", "recoil"]], [0.45, ["hit_f", "recoil"]], [1.0, "stance"]],
		"hit_b": [[0.0, "stance"], [0.12, ["hit_b", "recoil_b"]], [0.45, ["hit_b", "recoil_b"]], [1.0, "stance"]],
		"hit_l": [[0.0, "stance"], [0.12, ["hit_l", "recoil"]], [0.45, ["hit_l", "recoil"]], [1.0, "stance"]],
		"hit_r": [[0.0, "stance"], [0.12, ["hit_r", "recoil"]], [0.45, ["hit_r", "recoil"]], [1.0, "stance"]],
		"stagger": [[0.0, "stance"], [0.10, ["hit_f", "stagger_arms"]], [0.38, ["stg_a", "stagger_arms"]], [0.68, ["stg_b", "recoil_b"]], [1.0, "stance"]],
		"cheer_0": [[0.0, "cheer_a"], [0.5, "cheer_b"], [1.0, "cheer_a"]],
		"cheer_1": [[0.0, "shout_a"], [0.5, "shout_b"], [1.0, "shout_a"]]},
	"any": {
		"air_0": [[0.0, "stance"], [0.15, "d_hit_b"], [0.6, "a_back"], [1.0, "lying_up"]],
		"air_1": [[0.0, "stance"], [0.15, "d_hit_f"], [0.6, "a_front"], [1.0, "lying_dn"]],
		"air_2": [[0.0, "stance"], [0.15, "d_hit_b"], [0.6, "a_side"], [1.0, "lying_side"]],
		"air_3": [[0.0, "stance"], [0.15, "d_hit_b"], [0.55, "a_spin"], [1.0, ["lying_twist", "spin_end"]]],
		"down_0": [[0.0, "lying_up"], [0.5, "lying_up"], [1.0, "lying_up"]],
		"down_1": [[0.0, "lying_dn"], [0.5, "lying_dn"], [1.0, "lying_dn"]],
		"down_2": [[0.0, "lying_side"], [0.5, "lying_side"], [1.0, "lying_side"]],
		"down_3": [[0.0, "lying_twist"], [0.5, "lying_twist"], [1.0, "lying_twist"]],
		"getup_0": [[0.0, "lying_up"], [0.22, "g_sit"], [0.5, "g_squat"], [0.75, "g_rise"], [1.0, "stance"]],
		"getup_1": [[0.0, "lying_dn"], [0.3, "g_fours"], [0.55, "d_kneel"], [0.8, "g_rise"], [1.0, "stance"]],
		"death_0": [[0.0, "stance"], [0.18, "d_hit_b"], [0.5, "d_buckle_b"], [0.78, "d_fall_b"], [1.0, "lying_up"]],
		"death_1": [[0.0, "stance"], [0.2, "d_hit_f"], [0.5, "d_kneel"], [0.8, "d_fall_f"], [1.0, "lying_dn"]],
		"death_2": [[0.0, "stance"], [0.22, "d_hit_f"], [0.5, "d_kneel"], [0.78, "d_sag"], [1.0, "lying_side"]],
		"death_3": [[0.0, "stance"], [0.15, "d_hit_b"], [0.4, "d_spin_a"], [0.65, "d_spin_b"], [0.85, "d_spin_c"], [1.0, ["lying_twist", "spin_end"]]]}}

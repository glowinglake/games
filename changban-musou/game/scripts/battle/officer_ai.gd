class_name OfficerAI
extends RefCounted
## Officer and hero AI for enemy and allied heroes (design notes: docs/reports/officer_ai.md).
## It drives a Fighter only through f.command(move, guard, musou_held), f.press(kind) and f.face_dir.
## The fighter and the battle are duck typed (the real Fighter and the gdsim mock both work).
## Six personalities (duelist, charger, guardian, ranger, tactician, coward) x four difficulties.
## Rhythm: every frame (ring buffer of the opponent, reaction, burst executor, movement smoothing),
## 9 Hz staggered by officer index (target choice, mode, plan choice).

const RING := 64                 # frames of history of the threat (>= 1 s at 60 Hz)
const SAMPLE_DT := 0.0165        # history sample period (never faster than 60 Hz)
const DECIDE_DT := 0.11          # decision period (9 Hz)
const HEAL_RATE := 0.025         # of hp_max per second at a friendly base
const RALLY_RATE := 0.0125       # of hp_max per second at a rally point (no base owned)
const HEAL_STOP := 0.85          # stop healing at this hp share
const CALL_CD := 20.0
const CALL_COUNT := 12
const GAUGE_FULL := 100.0
const BODY_R := 0.4              # body radius added to a move's reach
const MAX_CONSEC := 3            # never more than 3 attack presses in a row

const PHASES := {"idle": 0, "run": 1, "attack": 2, "guard": 3, "dodge": 4, "hit": 5, "down": 6, "getup": 7, "air": 8, "musou": 9, "dead": 10}
const PH_IDLE := 0
const PH_RUN := 1
const PH_ATTACK := 2
const PH_GUARD := 3
const PH_DODGE := 4
const PH_HIT := 5
const PH_DOWN := 6
const PH_GETUP := 7
const PH_AIR := 8
const PH_MUSOU := 9
const PH_DEAD := 10

const MODE_NAMES := ["approach", "strafe", "attack", "guard", "dodge", "retreat", "heal", "hunt", "kite", "punish", "reset", "hold", "musou", "flee", "wander", "stun"]
const M_APPROACH := 0
const M_STRAFE := 1
const M_ATTACK := 2
const M_GUARD := 3
const M_DODGE := 4
const M_RETREAT := 5
const M_HEAL := 6
const M_HUNT := 7
const M_KITE := 8
const M_PUNISH := 9
const M_RESET := 10
const M_HOLD := 11
const M_MUSOU := 12
const M_FLEE := 13
const M_WANDER := 14
const M_STUN := 15

const ST_FIGHT := 0
const ST_RETREAT := 1
const ST_HEAL := 2

const O_NONE := 0
const O_RETREAT := 1
const O_HOLD := 2
const O_ESCORT := 3
const O_ATTACK := 4
const ORDER_NAMES := ["none", "retreat", "hold", "escort", "attack"]

const K_DUELIST := 0
const K_CHARGER := 1
const K_GUARDIAN := 2
const K_RANGER := 3
const K_TACTICIAN := 4
const K_COWARD := 5

## Personality table. react: shift of the reaction time (s). gap: multiplier of the attack interval. pref: preferred
## distance as a fraction of the reach of the preferred move. slack: half width of the spacing band (m).
## guard / dodge / counter: base chance to guard, to dodge, to punish an attack that was seen. cmin / cmax: presses in a burst
## (never more than 3). retreat: hp share below which it runs to heal. musou: weight of the musou use. mistake: weight
## of the difficulty mistake rate. smin / smax: strafe direction switch time (s). stance: chance to hold a guard stance.
## call: chance per decision tick to call troops when the situation fits. walk: strafe speed share.
## w_*: weights of the combo plan score (damage, quick wind-up, reach, armor, lunge, heavy ending, projectile, guard break).
const PROFILES := {
	"duelist": {"kid": 0, "react": -0.02, "gap": 1.0, "pref": 0.95, "slack": 0.35, "guard": 0.50, "dodge": 0.35, "counter": 0.85,
		"cmin": 2, "cmax": 3, "retreat": 0.25, "musou": 0.6, "mistake": 0.7, "smin": 1.0, "smax": 2.5, "stance": 0.35,
		"call": 0.0, "walk": 0.62, "aggro": 45.0, "w_dmg": 0.05, "w_fast": 3.0, "w_reach": 0.6, "w_armor": 0.3, "w_lunge": 0.0,
		"w_heavy": 0.3, "w_proj": 0.0, "w_brk": 1.5},
	"charger": {"kid": 1, "react": 0.04, "gap": 0.55, "pref": 0.55, "slack": 0.8, "guard": 0.10, "dodge": 0.25, "counter": 0.20,
		"cmin": 3, "cmax": 3, "retreat": 0.10, "musou": 1.0, "mistake": 1.2, "smin": 1.0, "smax": 1.6, "stance": 0.0,
		"call": 0.0, "walk": 0.8, "aggro": 100000.0, "w_dmg": 0.06, "w_fast": 0.0, "w_reach": 0.2, "w_armor": 2.5, "w_lunge": 2.5,
		"w_heavy": 3.0, "w_proj": 0.0, "w_brk": 1.0},
	"guardian": {"kid": 2, "react": -0.01, "gap": 1.5, "pref": 0.75, "slack": 0.5, "guard": 0.85, "dodge": 0.10, "counter": 0.90,
		"cmin": 1, "cmax": 2, "retreat": 0.30, "musou": 0.6, "mistake": 0.8, "smin": 1.5, "smax": 2.5, "stance": 0.7,
		"call": 0.08, "walk": 0.45, "aggro": 30.0, "w_dmg": 0.06, "w_fast": 0.0, "w_reach": 0.3, "w_armor": 1.0, "w_lunge": 0.0,
		"w_heavy": 2.0, "w_proj": 0.0, "w_brk": 2.5},
	"ranger": {"kid": 3, "react": 0.0, "gap": 1.1, "pref": 0.62, "slack": 0.9, "guard": 0.25, "dodge": 0.55, "counter": 0.15,
		"cmin": 1, "cmax": 2, "retreat": 0.30, "musou": 1.0, "mistake": 1.0, "smin": 1.0, "smax": 1.8, "stance": 0.1,
		"call": 0.0, "walk": 0.7, "aggro": 45.0, "w_dmg": 0.04, "w_fast": 1.0, "w_reach": 0.4, "w_armor": 0.0, "w_lunge": 0.0,
		"w_heavy": 0.0, "w_proj": 4.0, "w_brk": 0.5},
	"tactician": {"kid": 4, "react": 0.02, "gap": 1.4, "pref": 0.8, "slack": 0.6, "guard": 0.40, "dodge": 0.30, "counter": 0.40,
		"cmin": 1, "cmax": 2, "retreat": 0.40, "musou": 0.5, "mistake": 1.0, "smin": 1.5, "smax": 2.5, "stance": 0.2,
		"call": 0.5, "walk": 0.55, "aggro": 50.0, "w_dmg": 0.05, "w_fast": 1.5, "w_reach": 0.4, "w_armor": 0.5, "w_lunge": 0.0,
		"w_heavy": 0.5, "w_proj": 1.0, "w_brk": 1.0},
	"coward": {"kid": 5, "react": -0.03, "gap": 1.7, "pref": 0.9, "slack": 0.5, "guard": 0.35, "dodge": 0.65, "counter": 0.30,
		"cmin": 1, "cmax": 2, "retreat": 0.60, "musou": 0.4, "mistake": 0.9, "smin": 1.0, "smax": 1.5, "stance": 0.15,
		"call": 0.05, "walk": 0.7, "aggro": 40.0, "w_dmg": 0.03, "w_fast": 3.0, "w_reach": 0.5, "w_armor": 0.0, "w_lunge": 0.0,
		"w_heavy": 0.0, "w_proj": 1.0, "w_brk": 0.5},
}

## Difficulty table. lo / hi: reaction time range (s). mistake: chance to drop a reaction. gap_lo / gap_hi: attack interval (s).
## cmax: longest burst. musou / dodge / guard / punish: multipliers on the personality chances. spd: approach speed share.
## brk_lo / brk_hi: break after a burst (s, 0.4 to 1.0 by the rules).
const DIFFS := {
	"easy": {"lo": 0.50, "hi": 0.70, "mistake": 0.38, "gap_lo": 3.0, "gap_hi": 5.0, "cmax": 2, "musou": 0.35, "dodge": 0.35,
		"guard": 0.45, "punish": 0.15, "spd": 0.82, "brk_lo": 0.8, "brk_hi": 1.0},
	"normal": {"lo": 0.32, "hi": 0.48, "mistake": 0.22, "gap_lo": 1.8, "gap_hi": 3.2, "cmax": 2, "musou": 0.6, "dodge": 0.55,
		"guard": 0.65, "punish": 0.40, "spd": 0.92, "brk_lo": 0.6, "brk_hi": 0.9},
	"hard": {"lo": 0.20, "hi": 0.32, "mistake": 0.10, "gap_lo": 1.0, "gap_hi": 1.9, "cmax": 3, "musou": 0.85, "dodge": 0.8,
		"guard": 0.85, "punish": 0.70, "spd": 1.0, "brk_lo": 0.5, "brk_hi": 0.8},
	"nightmare": {"lo": 0.12, "hi": 0.20, "mistake": 0.03, "gap_lo": 0.45, "gap_hi": 1.0, "cmax": 3, "musou": 1.0, "dodge": 1.0,
		"guard": 1.0, "punish": 0.95, "spd": 1.0, "brk_lo": 0.4, "brk_hi": 0.6},
}

# ---------------------------------------------------------------- public telemetry (tests, debug HUD)
var kname := "duelist"
var ord := 0                     # active order (O_*), see order()
var dname := "normal"
var mode := 0                    # effective mode of this frame (M_*)
var mode_time: Array = []        # seconds per mode (index = M_*)
var n_attacks := 0               # light / heavy presses
var n_bursts := 0                # bursts started
var n_guards := 0                # guard reactions started
var n_dodges := 0                # dodge presses
var n_retreats := 0
var n_musou := 0
var n_calls := 0
var n_punish := 0                # punish windows opened
var n_missed := 0                # reactions dropped by the mistake roll
var n_decide := 0                # decision ticks (9 Hz)
var n_retarget := 0              # changes of the fighter target
var last_decide := 0.0           # time of the last decision tick
var n_notice := 0                # attacks of the opponent that it noticed
var react_sum := 0.0             # sum of the age of the picture at the moment of a notice (= reaction delay)
var react_n := 0
var max_consec := 0              # longest run of attack presses without a break (must stay <= 3)
var log_on := false              # tests switch it on: notice_log gets [time, age, action (0 none, 1 guard, 2 dodge, -1 missed), action time]
var notice_log: Array = []

# ---------------------------------------------------------------- state
var me = null                    # Fighter
var bt = null                    # Battle
var _rng := RandomNumberGenerator.new()
var _now := 0.0
var _idx := 0
var _kid := 0

# profile and difficulty numbers
var _walk := 0.6
var _run := 1.0
var _slack := 0.4
var _aggro := 45.0
var _guard_w := 0.5
var _dodge_w := 0.3
var _counter_w := 0.5
var _punish_w := 0.4
var _stance_p := 0.3
var _mistake := 0.2
var _musou_p := 0.5
var _call_p := 0.0
var _ret_hp := 0.25
var _cmin := 1
var _cmax := 2
var _gap_lo := 1.0
var _gap_hi := 2.0
var _brk_lo := 0.5
var _brk_hi := 0.8
var _react_lo := 0.3
var _react_hi := 0.4
var _smin := 1.0
var _smax := 2.0
var _w_dmg := 0.05
var _w_fast := 1.0
var _w_reach := 0.5
var _w_armor := 0.0
var _w_lunge := 0.0
var _w_heavy := 0.0
var _w_proj := 0.0
var _w_brk := 1.0
var _gap_mul := 1.0
var _tele := 1.0                 # wind-up hold factor of the fighter (Fighter.tele_scale)

# own move tables
var _mv := {}                    # id -> analysed move
var _plans: Array = []           # combo plans through the light / heavy graph
var _pref_reach := 2.8
var _pref_d := 2.5
var _prange := 0.0               # longest projectile range of a plan (0 = no projectile move)
var _kite_d := 6.0
var _mu_reach := 4.5
var _mu_far := 0.0               # projectile range of MU (ranger musou from range)
var _opp_cache := {}
var _opp_key := ""

# home, anchor, bases
var _home := Vector2.ZERO
var _anchor := Vector2.ZERO
var _anchor_f = null
var _leash := 0.0
var _anchor_set := false         # the battle bound the anchor by hold_position() or guard_ally()
var _ord_until := 0.0            # end of the order (0 = until replaced)
var _ord_pos := Vector2.ZERO
var _ord_r := 6.0
var _ord_f = null
var _sv_anchor := Vector2.ZERO   # anchor of the personality, restored when a hold or escort order ends
var _sv_leash := 0.0
var _sv_anchor_f = null
var _heal_pos := Vector2.ZERO
var _heal_r := 4.0
var _heal_base := false

# target
var _tgt = null
var _tkind := 0                  # 0 none, 1 fighter, 2 soldier
var _tsol := -1
var _tpos := Vector2.ZERO
var _tdist := 99.0
var _tdir := Vector2.ZERO
var _threat = null
var _near_f := 0
var _rot_t := 5.0
var _rot_pen := false
var _lock_f = null               # target chosen by the rotation, kept until _lock_until
var _lock_until := 0.0
var _opp_n_me := 0               # opposing soldiers around me
var _ally_n_t := 0               # own soldiers around the target
var _ally_n_me := 0              # own soldiers around me
var _cnt_tick := 0
var _t_hp_r := 1.0

# history of the threat (ring buffer) and the delayed picture
var _rb_t: Array = []
var _rb_ph: Array = []
var _rb_mid: Array = []
var _rb_mt: Array = []
var _rb_rec: Array = []
var _rb_gd: Array = []
var _rb_d: Array = []
var _rb_fw: Array = []
var _rb_sx: Array = []
var _rb_sy: Array = []
var _rb_total := 0
var _vi := -1                    # absolute index of the last entry that the AI has seen
var _view_t := 0.0
var _last_push := -1.0
var _epoch := 0.0
var _react_cur := 0.35
var _react_next := 0.0
var _o_ok := false
var _o_ph := 0
var _o_mid := ""
var _o_mt := 0.0
var _o_rec := 0.0
var _o_gd := false
var _o_att := false
var _o_recovering := false

# reactions
var _guard_from := 0.0
var _guard_until := 0.0
var _dodge_at := -1.0
var _dodge_arc := 60.0
var _dodge_side := 1.0
var _punish_at := 0.0
var _punish_until := 0.0
var _hold_atk_until := 0.0
var _stance_until := 0.0
var _stance_next := 0.0

# attack bursts
var _atk_armed := false
var _plan_i := -1
var _n_want := 2
var _burst_active := false
var _burst_i := 0
var _was_att := false
var _press_t := 0.0
var _consec := 0
var _break_until := 0.0
var _break_len := 0.5
var _break_wait := false         # the break starts when the running move ends
var _next_burst_t := 1.0

# musou
var _mu_roll := 0
var _mu_roll_t := 0.0
var _mu_ready_t := 0.0
var _mu_want := false
var _mu_state := 0
var _mu_start := 0.0
var _mu_release := 0.0

# life cycle (fight / retreat / heal)
var _st := 0
var _no_ret_until := 0.0
var _camp_t := 0.0
var _heal_switch_until := 0.0
var _life_t0 := 0.0              # time when the present run for healing began
var _call_ready := 4.0

# movement
var _mode := 1
var _goal := Vector2.ZERO
var _spd := 0.7
var _pref := 2.5
var _sdir := 1.0
var _sdir_until := 0.0
var _mv_cur := Vector2.ZERO
var _pdir := Vector2.ZERO
var _use_path := false
var _cornered := false
var _kite_dir := Vector2.ZERO
var _melee_until := 0.0
var _still_t := 0.0
var _kick_until := 0.0
var _kick_dir := Vector2.ZERO
var _wander_until := 0.0
var _decide_t := 0.0
var _use_goal_for_approach := false
var _plan_hold := 0.0


# ================================================================ setup

func setup(f, kind: String, battle) -> void:
	me = f
	bt = battle
	kname = kind if PROFILES.has(kind) else "duelist"
	var dn: String = str(battle.difficulty)
	dname = dn if DIFFS.has(dn) else "normal"
	var pr: Dictionary = PROFILES[kname]
	var df: Dictionary = DIFFS[dname]
	_kid = int(pr["kid"])
	var fl: Array = battle.fighters
	_idx = maxi(fl.find(f), 0)
	var key: String = str(f.officer_id) + ":" + kname + ":" + str(_idx)
	_rng.seed = key.hash()
	# profile
	_walk = float(pr["walk"])
	_slack = float(pr["slack"])
	_aggro = float(pr["aggro"])
	_guard_w = float(pr["guard"])
	_dodge_w = float(pr["dodge"])
	_counter_w = float(pr["counter"])
	_stance_p = float(pr["stance"])
	_musou_p = float(pr["musou"])
	_call_p = float(pr["call"])
	_ret_hp = float(pr["retreat"])
	_cmin = int(pr["cmin"])
	_cmax = int(pr["cmax"])
	_smin = float(pr["smin"])
	_smax = float(pr["smax"])
	_w_dmg = float(pr["w_dmg"])
	_w_fast = float(pr["w_fast"])
	_w_reach = float(pr["w_reach"])
	_w_armor = float(pr["w_armor"])
	_w_lunge = float(pr["w_lunge"])
	_w_heavy = float(pr["w_heavy"])
	_w_proj = float(pr["w_proj"])
	_w_brk = float(pr["w_brk"])
	_gap_mul = float(pr["gap"])
	# difficulty
	_react_lo = float(df["lo"]) + float(pr["react"])
	_react_hi = float(df["hi"]) + float(pr["react"])
	_mistake = clampf(float(df["mistake"]) * float(pr["mistake"]), 0.0, 0.9)
	_gap_lo = float(df["gap_lo"])
	_gap_hi = float(df["gap_hi"])
	_brk_lo = float(df["brk_lo"])
	_brk_hi = float(df["brk_hi"])
	_cmax = mini(_cmax, int(df["cmax"]))
	_cmin = mini(_cmin, _cmax)
	_guard_w *= float(df["guard"])
	_dodge_w *= float(df["dodge"])
	_punish_w = float(df["punish"])
	_counter_w *= float(df["punish"])
	_musou_p *= float(df["musou"])
	_run = float(df["spd"])
	# the fighter
	_tele = float(f.tele_scale)
	_home = f.pos2()
	_anchor = _home
	_build_tables()
	_find_anchor()
	# history arrays
	_rb_t.clear()
	_rb_ph.clear()
	_rb_mid.clear()
	_rb_mt.clear()
	_rb_rec.clear()
	_rb_gd.clear()
	_rb_d.clear()
	_rb_fw.clear()
	_rb_sx.clear()
	_rb_sy.clear()
	for i in range(RING):
		_rb_t.append(0.0)
		_rb_ph.append(0)
		_rb_mid.append("")
		_rb_mt.append(0.0)
		_rb_rec.append(0.0)
		_rb_gd.append(false)
		_rb_d.append(0.0)
		_rb_fw.append(0.0)
		_rb_sx.append(-1.0)
		_rb_sy.append(-1.0)
	mode_time.clear()
	for i in range(MODE_NAMES.size()):
		mode_time.append(0.0)
	_react_cur = _sample_react()
	_decide_t = float(_idx % 6) / 6.0 * DECIDE_DT + 0.005
	_next_burst_t = _rng.randf_range(0.3, maxf(0.6, _gap_hi * 0.5))
	_sdir = 1.0 if _rng.randf() < 0.5 else -1.0
	_sdir_until = _rng.randf_range(_smin, _smax)
	_n_want = _rng.randi_range(_cmin, _cmax)
	_pref = _pref_d
	_call_ready = _rng.randf_range(2.0, 8.0)


## Optional: bind the leash of a guardian to a point (a base or an ally).
func hold_position(p: Vector2, leash_r: float) -> void:
	_anchor = p
	_anchor_f = null
	_leash = leash_r
	_anchor_set = true


## Optional: bind the leash of a guardian to a moving ally.
func guard_ally(ally, leash_r: float) -> void:
	_anchor_f = ally
	_leash = leash_r
	_anchor_set = true


func plan_summary() -> Array:
	var out: Array = []
	for i in range(_plans.size()):
		var p: Dictionary = _plans[i]
		var ids: Array = p["ids"]
		var line := ""
		for j in range(ids.size()):
			line += ("" if j == 0 else ">") + str(ids[j])
		out.append(line + " dmg " + str(snappedf(float(p["dmg"]), 0.1)) + " t1 " + str(snappedf(float(p["t1"]), 0.01)) + " reach " + str(snappedf(float(p["reach"]), 0.1)))
	return out


func pref_distance() -> float:
	return _pref_d


func clock() -> float:
	return _now


## Order from the Director or Battle. kind: "retreat" (info: pos, radius; run there and heal, default the nearest owned base),
## "hold" (pos, radius: stay in the circle, default here and 7 m), "escort" (target: a Fighter, radius: stay around it, default the player and 8 m),
## "attack" (target: a Fighter, or pos: go there and fight what is near), "none" (clear). info.time = seconds (default 20, 0 = until replaced).
## Hurt officers still retreat to heal during hold, escort and attack. One order at a time; a new one replaces the old one.
func order(kind: String, info: Dictionary = {}) -> void:
	_clear_order()
	if not _ok(me) or not me.alive():
		return
	var pos: Vector2 = me.pos2()
	var secs: float = float(info.get("time", 20.0))
	_ord_until = _now + secs if secs > 0.0 else 0.0
	_ord_f = info.get("target", null)
	if kind == "retreat":
		ord = O_RETREAT
		if info.has("pos"):
			_ord_pos = _to2(info["pos"])
			_ord_r = float(info.get("radius", 5.0))
			_heal_base = true
		else:
			_pick_heal_spot(pos, Vector2.ZERO, false)
			_ord_pos = _heal_pos
			_ord_r = _heal_r
		n_retreats += 1
		_atk_armed = false
	elif kind == "hold" or kind == "escort":
		ord = O_HOLD if kind == "hold" else O_ESCORT
		_sv_anchor = _anchor
		_sv_leash = _leash
		_sv_anchor_f = _anchor_f
		if kind == "hold":
			_ord_r = float(info.get("radius", 7.0))
			_anchor = _to2(info["pos"]) if info.has("pos") else pos
			_anchor_f = null
		else:
			_ord_r = float(info.get("radius", 8.0))
			if not _ok(_ord_f):
				_ord_f = bt.player
			_anchor_f = _ord_f
			_anchor = pos
		_leash = _ord_r
	elif kind == "attack":
		ord = O_ATTACK
		if info.has("pos"):
			_ord_pos = _to2(info["pos"])
		elif _ok(_ord_f):
			_ord_pos = _ord_f.pos2()
		else:
			ord = O_NONE


func _clear_order() -> void:
	if ord == O_HOLD or ord == O_ESCORT:
		_anchor = _sv_anchor
		_leash = _sv_leash
		_anchor_f = _sv_anchor_f
	elif ord == O_RETREAT and _st != ST_FIGHT:
		_st = ST_FIGHT
	ord = O_NONE
	_ord_f = null
	_ord_until = 0.0


func _leashed() -> bool:
	if ord == O_ATTACK:
		return false
	return _kid == K_GUARDIAN or ord == O_HOLD or ord == O_ESCORT


## Runs at 9 Hz before the life cycle: expiry, and the retreat order (moves the officer by itself). True when it does.
func _step_order(pos: Vector2) -> bool:
	if ord == O_NONE:
		return false
	if _ord_until > 0.0 and _now >= _ord_until:
		_clear_order()
		return false
	if ord == O_ATTACK and _ok(_ord_f) and not _ord_f.alive():
		_clear_order()
		return false
	if ord == O_ESCORT and not (_ok(_anchor_f) and _anchor_f.alive()):
		_clear_order()
		return false
	if ord != O_RETREAT:
		return false
	_atk_armed = false
	_use_goal_for_approach = true
	_goal = _ord_pos
	if pos.distance_to(_ord_pos) > maxf(_ord_r * 0.6, 2.0):
		_st = ST_RETREAT
		_mode = M_RETREAT
		_spd = 1.0
	else:
		_st = ST_HEAL
		_heal_pos = _ord_pos
		_heal_r = _ord_r
		_mode = M_HEAL
		_spd = 0.4
	return true


## True while the officer holds a guard stance on its own (not a reaction to an attack).
func in_stance() -> bool:
	return _now < _stance_until


func _build_tables() -> void:
	_mv.clear()
	var moves: Dictionary = me.data.get("moves", {})
	for id in moves:
		_mv[str(id)] = _analyze_move(str(id), moves[id])
	_build_plans()
	# preferred reach from the plan that the personality likes best in a neutral situation
	var best := _best_plan_neutral()
	if best >= 0:
		var p: Dictionary = _plans[best]
		_pref_reach = float(p["reach"])
	else:
		_pref_reach = 2.8
	_prange = 0.0
	for i in range(_plans.size()):
		var q: Dictionary = _plans[i]
		if bool(q["proj"]):
			_prange = maxf(_prange, float(q["prange"]))
	_pref_d = float(PROFILES[kname]["pref"]) * _pref_reach
	if _kid == K_RANGER:
		if _prange > 0.0:
			_pref_d = clampf(float(PROFILES[kname]["pref"]) * _prange, 7.0, 13.0)
			_kite_d = 6.0
		else:
			_pref_d = 0.9 * _pref_reach
			_kite_d = 0.5 * _pref_d
	elif _kid == K_COWARD:
		_pref_d = 0.9 * _pref_reach
	_mu_reach = 4.5
	_mu_far = 0.0
	if _mv.has("MU"):
		var mu: Dictionary = _mv["MU"]
		_mu_reach = maxf(float(mu["reach_l"]), 2.0)
		_mu_far = float(mu["prange"])


## Reads one move of the hero JSON (ARCHITECTURE 4.1) into the numbers that the AI needs.
func _analyze_move(id: String, m: Dictionary) -> Dictionary:
	var hits: Array = m.get("hits", [])
	var projs: Array = m.get("projectiles", [])
	var dur: float = float(m.get("dur", 0.5))
	var cancel: float = float(m.get("cancel", dur * 0.6))
	var lunge: float = float(m.get("lunge", 0.0))
	var t1 := 99.0
	var tl := 0.0
	var reach := 0.0
	var rmin := 99.0
	var arc := 0.0
	var dmg := 0.0
	var brk := false
	var ground := false
	var launch := 0.0
	var prange := 0.0
	var hts: Array = []
	for i in range(hits.size()):
		var h: Dictionary = hits[i]
		var t: float = float(h.get("t", 0.2))
		hts.append(t)
		t1 = minf(t1, t)
		tl = maxf(tl, t)
		var shape: String = str(h.get("shape", "arc"))
		var rg: float = float(h.get("range", 2.5))
		var r: float = rg
		var a: float = float(h.get("arc", 60.0))
		var rm := 0.0
		if shape == "circle":
			r = rg + absf(float(h.get("offset", 0.0)))
			a = 180.0
		elif shape == "line":
			a = clampf(rad_to_deg(atan2(float(h.get("width", 1.0)) * 0.5 + BODY_R, maxf(rg, 0.5))), 8.0, 45.0)
		elif shape == "ring":
			a = 180.0
			rm = float(h.get("inner", 0.0))
		elif shape == "cone_far":
			rm = float(h.get("from", 0.0))
		reach = maxf(reach, r)
		rmin = minf(rmin, rm)
		arc = maxf(arc, a)
		dmg += float(h.get("dmg", 0.0))
		if float(h.get("break", 0.0)) > 0.0:
			brk = true
		if bool(h.get("ground", false)):
			ground = true
		launch = maxf(launch, float(h.get("launch", 0.0)))
	for i in range(projs.size()):
		var p: Dictionary = projs[i]
		var pt: float = float(p.get("t", 0.2))
		t1 = minf(t1, pt)
		tl = maxf(tl, pt)
		dmg += float(p.get("dmg", 0.0)) * float(maxi(int(p.get("count", 1)), 1))
		prange = maxf(prange, float(p.get("speed", 20.0)) * float(p.get("life", 0.8)))
	var proj: bool = projs.size() > 0
	if hits.is_empty():
		if proj:
			reach = prange * 0.9
			arc = 15.0
		else:
			reach = 0.0
			dmg = 0.0
			t1 = dur * 0.4
			tl = t1
		rmin = 0.0
	if rmin > 90.0:
		rmin = 0.0
	if t1 > 90.0:
		t1 = dur * 0.4
	var armor_v = m.get("armor", false)
	var armored: bool = false
	if armor_v is bool:
		armored = armor_v
	else:
		armored = int(armor_v) > 0
	var reach_l: float = reach + lunge * minf(t1, 0.5) * 0.9
	var heavy: bool = id.begins_with("H") or id == "MU" or id == "MF"
	for i in range(hits.size()):
		var hh: Dictionary = hits[i]
		if float(hh.get("dmg", 0.0)) >= 30.0:
			heavy = true
	var hold: float = float(m.get("tele", -1.0))
	if hold < 0.0:
		hold = 0.45 if heavy else 0.30
	return {"hold": hold, "dur": dur, "cancel": cancel, "lunge": lunge, "t1": t1, "tl": tl, "reach": reach, "reach_l": reach_l,
		"rmin": rmin, "arc": arc, "dmg": dmg, "brk": brk, "ground": ground, "launch": launch, "proj": proj,
		"prange": prange, "armor": armored, "hts": hts, "light": str(m.get("light", "")), "heavy": str(m.get("heavy", "")),
		"rec_end": maxf(0.0, dur - tl)}


func _build_plans() -> void:
	_plans.clear()
	var kinds := ["light", "heavy"]
	for a in range(2):
		var id1: String = "L1" if a == 0 else "H1"
		if not _mv.has(id1):
			continue
		_add_plan([kinds[a]], [id1])
		var m1: Dictionary = _mv[id1]
		for b in range(2):
			var id2: String = str(m1[kinds[b]])
			if id2 == "" or not _mv.has(id2):
				continue
			_add_plan([kinds[a], kinds[b]], [id1, id2])
			var m2: Dictionary = _mv[id2]
			for c in range(2):
				var id3: String = str(m2[kinds[c]])
				if id3 == "" or not _mv.has(id3):
					continue
				_add_plan([kinds[a], kinds[b], kinds[c]], [id1, id2, id3])


func _add_plan(seq: Array, ids: Array) -> void:
	var first: Dictionary = _mv[ids[0]]
	var last: Dictionary = _mv[ids[ids.size() - 1]]
	var dmg := 0.0
	var dur := 0.0
	var brk := false
	var ground := false
	var launch := 0.0
	var armor: bool = bool(first["armor"])
	for i in range(ids.size()):
		var m: Dictionary = _mv[ids[i]]
		dmg += float(m["dmg"])
		dur += float(m["cancel"]) if i < ids.size() - 1 else float(m["dur"])
		brk = brk or bool(m["brk"])
		ground = ground or bool(m["ground"])
		launch = maxf(launch, float(m["launch"]))
	var reach_l: float = float(first["reach_l"])
	if bool(first["proj"]):
		reach_l = maxf(reach_l, float(first["prange"]) * 0.85)
	var t1h: float = float(first["t1"]) + float(first["hold"]) * _tele
	_plans.append({"seq": seq, "ids": ids, "n": ids.size(), "dmg": dmg, "dur": dur, "t1": first["t1"], "t1h": t1h, "reach": first["reach"],
		"reach_l": reach_l, "rmin": first["rmin"], "arc": first["arc"], "lunge": first["lunge"], "armor": armor,
		"proj": first["proj"], "prange": first["prange"], "brk": brk, "ground": ground, "launch": launch,
		"heavy_first": seq[0] == "heavy", "end_heavy": seq[seq.size() - 1] == "heavy", "rec": last["rec_end"]})


## Index of the plan with the best neutral score (used for the preferred spacing).
func _best_plan_neutral() -> int:
	var best := -1
	var best_s := -1000000.0
	for i in range(_plans.size()):
		var p: Dictionary = _plans[i]
		var s: float = _score_plan(p, float(p["reach"]) * 0.9, -1.0, false, false, false, 0.0)
		if int(p["n"]) >= _cmin and int(p["n"]) <= _cmax:
			s += 3.0
		if s > best_s:
			best_s = s
			best = i
	return best


func _find_anchor() -> void:
	if _anchor_set or ord == O_HOLD or ord == O_ESCORT:
		return
	_anchor = _home
	_leash = 0.0
	_anchor_f = null
	if _kid != K_GUARDIAN:
		return
	_leash = 14.0
	var on_base := false
	var dr = bt.director
	if dr != null:
		var best_d := 60.0
		var bases: Array = dr.bases
		for i in range(bases.size()):
			var b: Dictionary = bases[i]
			if not _owned(b):
				continue
			var bp: Vector2 = _to2(b["pos"])
			var d: float = bp.distance_to(_home)
			if d < best_d:
				best_d = d
				_anchor = bp
				_leash = float(b.get("radius", 8.0)) + 9.0
				on_base = true
	if not on_base:
		# no base near: an ally officer near the spawn
		var fl: Array = bt.fighters
		for i in range(fl.size()):
			var o = fl[i]
			if o != me and o.team == me.team and o.alive() and o.pos2().distance_to(_home) < 20.0:
				_anchor_f = o
				break


# ================================================================ small helpers

## True when the reference points to a live object (a Fighter that Battle freed must not be called).
func _ok(o) -> bool:
	return o != null and is_instance_valid(o)


func _to2(v) -> Vector2:
	if v is Vector2:
		return v
	if v is Vector3:
		return Vector2(v.x, v.z)
	if v is Array:
		return Vector2(float(v[0]), float(v[1]))
	return Vector2.ZERO


func _owned(b: Dictionary) -> bool:
	var o = b.get("owner", -1)
	if o is int or o is float:
		return int(o) == int(me.team)
	var s: String = str(o)
	if me.team == 1:
		return s == "enemy"
	return s == "player" or s == "ally" or s == "allied"


func _phase_code(ph: String) -> int:
	return int(PHASES.get(ph, 0))


func _sample_react() -> float:
	var r: float = _rng.randf_range(_react_lo, _react_hi)
	return maxf(r, 0.10)


func _nav_blocked(pos: Vector2, v: Vector2, dist: float) -> bool:
	var nav = bt.nav
	if nav == null:
		return false
	var p2: Vector2 = pos + v * dist
	var c: Vector2 = nav.clamp_pos(p2, 0.5)
	return c.distance_to(p2) > 0.35


func _tally(dt: float, m: int) -> void:
	mode = m
	mode_time[m] = float(mode_time[m]) + dt


# ================================================================ per frame

func think(dt: float) -> void:
	if not _ok(me) or dt <= 0.0:
		return
	if not me.alive():
		_now += dt
		me.command(Vector3.ZERO, false, false)
		_atk_armed = false
		_burst_active = false
		_consec = 0
		_mu_state = 0
		return
	_now += dt
	var pos: Vector2 = me.pos2()
	_refresh_target(pos)
	_ring_push(pos)
	_ring_advance(pos)
	_decide_t -= dt
	if _decide_t <= 0.0:
		_decide_t += DECIDE_DT * _rng.randf_range(0.9, 1.1)
		if _decide_t < -DECIDE_DT:
			_decide_t = 0.0
		_decide(pos)
	_act(pos, dt)


func _refresh_target(pos: Vector2) -> void:
	if _tkind == 1:
		if not _ok(_tgt) or not _tgt.alive():
			_tkind = 0
			_tgt = null
		else:
			_tpos = _tgt.pos2()
	elif _tkind == 2:
		var sim = bt.sim
		if sim == null or int(sim.active[_tsol]) == 0:
			_tkind = 0
			_tsol = -1
		else:
			_tpos = sim.pos_of(_tsol)
	if _tkind != 0:
		var off: Vector2 = _tpos - pos
		_tdist = off.length()
		_tdir = off / maxf(_tdist, 0.001)
	else:
		_tdist = 99.0


# ---------------------------------------------------------------- history of the threat and the delayed picture

func _ring_push(pos: Vector2) -> void:
	var th = _threat
	if th == null:
		_o_ok = false
		return
	if not _ok(th):
		_threat = null
		_o_ok = false
		return
	if _now - _last_push < SAMPLE_DT:
		return
	if not th.alive():
		_threat = null
		_o_ok = false
		return
	_last_push = _now
	var k: int = _rb_total % RING
	var tp: Vector2 = th.pos2()
	var to_me: Vector2 = pos - tp
	var dd: float = to_me.length()
	var sw: Vector2 = th.strike_window()
	_rb_t[k] = _now
	_rb_ph[k] = _phase_code(th.phase)
	_rb_mid[k] = th.move_id
	_rb_mt[k] = th.move_t
	_rb_rec[k] = th.recover_left()
	_rb_gd[k] = th.guarding
	_rb_d[k] = dd
	_rb_fw[k] = th.forward2().dot(to_me / maxf(dd, 0.01))
	_rb_sx[k] = sw.x
	_rb_sy[k] = sw.y
	_rb_total += 1


func _ring_advance(pos: Vector2) -> void:
	if _rb_total == 0 or _threat == null:
		return
	var view_t: float = maxf(_now - _react_cur, _view_t)
	_view_t = view_t
	var lo: int = _rb_total - RING
	if _vi < lo - 1:
		_vi = lo - 1
	while _vi + 1 < _rb_total:
		var k: int = (_vi + 1) % RING
		if float(_rb_t[k]) > view_t:
			break
		_vi += 1
		_observe(k, pos)


func _observe(k: int, pos: Vector2) -> void:
	var tk: float = _rb_t[k]
	if tk < _epoch:
		return
	var ph: int = _rb_ph[k]
	var rec: float = _rb_rec[k]
	_o_ok = true
	if (ph == PH_IDLE or ph == PH_RUN or ph == PH_GUARD) and rec <= 0.3:
		# fast path: nothing happens (the usual frame)
		_o_ph = ph
		_o_rec = rec
		_o_gd = bool(_rb_gd[k])
		_o_att = false
		_o_recovering = false
		return
	var mid: String = _rb_mid[k]
	var mt: float = _rb_mt[k]
	var sx: float = _rb_sx[k]
	var sy: float = _rb_sy[k]
	var age: float = _now - tk
	var att: bool = ph == PH_ATTACK or ph == PH_MUSOU
	var started: bool = att and (not _o_att or mid != _o_mid or mt < _o_mt - 0.04)
	var recovering: bool = false
	if rec > 0.3:
		if ph == PH_ATTACK:
			recovering = sy >= 0.0 and mt >= sy
		elif ph == PH_HIT or ph == PH_DODGE or ph == PH_DOWN or ph == PH_GETUP:
			recovering = true
	var rec_edge: bool = recovering and not _o_recovering
	var dodge_edge: bool = ph == PH_DODGE and _o_ph != PH_DODGE
	_o_ph = ph
	_o_mid = mid
	_o_mt = mt
	_o_rec = rec
	_o_gd = bool(_rb_gd[k])
	_o_att = att
	_o_recovering = recovering
	if started:
		_on_attack_seen(pos, mid, mt, age, sx, sy, rec, float(_rb_fw[k]))
	if rec_edge:
		_on_recover_seen(pos, rec, age)
	if dodge_edge:
		_on_dodge_seen(age)


## The opponent started an attack, as the AI sees it now (the picture is `age` seconds old).
func _on_attack_seen(pos: Vector2, mid: String, mt: float, age: float, sx: float, sy: float, rec: float, fw: float) -> void:
	n_notice += 1
	react_sum += age
	react_n += 1
	_react_next = 0.0
	var th = _threat
	if th == null:
		return
	var m: Dictionary = _opp_move(mid)
	var dist: float = pos.distance_to(th.pos2())
	var proj: bool = bool(m["proj"])
	var reach: float = float(m["reach_l"]) + BODY_R + 0.6
	if proj:
		reach = maxf(reach, float(m["prange"]) * 0.9)
	if dist > reach:
		return
	if not proj and float(m["arc"]) < 100.0 and fw < 0.3:
		return
	# time until the next hit, from now (negative: it is already over)
	var first: float = sx if sx >= 0.0 else float(m["t1"])
	var last: float = sy if sy >= 0.0 else float(m["tl"])
	var nxt: float = first
	if mt > first - 0.02:
		nxt = last
	var hold_left: float = maxf(0.0, rec - (float(m["dur"]) - mt))
	var th_hit: float = hold_left + (nxt - mt) - age
	var th_last: float = hold_left + (last - mt) - age
	# too late for this blow: expect the follow-up of the chain (light link) and answer that one
	if th_hit < 0.06:
		var link: String = str(m["light"])
		var chain_start: float = (float(m["cancel"]) - mt) - age
		if link != "" and chain_start > -0.05 and (rec - age) > 0.05 and _rng.randf() < 0.8:
			var nm: Dictionary = _opp_move(link)
			th_hit = maxf(chain_start, 0.0) + float(nm["t1"])
			th_last = maxf(chain_start, 0.0) + float(nm["tl"])
	if _rng.randf() < _mistake:
		n_missed += 1
		if log_on:
			notice_log.append([_now, age, -1, 0.0])
		return
	# choose the answer
	var w_d: float = _dodge_w
	var w_g: float = _guard_w
	var slow: bool = first >= 0.3
	if slow:
		w_d *= 1.4
	if bool(m["brk"]) or (bool(m["armor"]) and float(m["dmg"]) > 28.0):
		w_g *= 0.5
		w_d *= 1.3
	if _st == ST_RETREAT:
		w_g *= 0.2
	var w_n: float = 0.15 + (0.35 if _kid == K_CHARGER else 0.0)
	var roll: float = _rng.randf() * (w_d + w_g + w_n)
	var local_arc: float = float(m["arc"])
	var act := 0
	var act_t := 0.0
	if roll < w_d:
		if th_hit > 0.05:
			var lead: float = 0.10 + _rng.randf() * 0.05
			_dodge_at = _now + maxf(0.0, th_hit - lead)
			_dodge_arc = local_arc
			_dodge_side = 1.0 if _rng.randf() < 0.5 else -1.0
			act = 2
			act_t = _dodge_at
		elif th_last > 0.1 and _rng.randf() < 0.6:
			_start_guard(th_last)
			act = 1
			act_t = _guard_from
	elif roll < w_d + w_g:
		if th_last > -0.05:
			_start_guard(th_last)
			act = 1
			act_t = _guard_from
	if log_on:
		notice_log.append([_now, age, act, act_t])
	# counter: plan to hit the recovery
	if _rng.randf() < _counter_w:
		_punish_at = _now + maxf(0.0, th_last) + 0.04
		_punish_until = _now + maxf(0.15, rec - age) - 0.05
		if _punish_until > _punish_at + 0.1:
			n_punish += 1
		else:
			_punish_until = 0.0


func _start_guard(th_last: float) -> void:
	var motor: float = _rng.randf_range(0.02, 0.06)
	var hold: float = maxf(0.2, th_last + 0.25 + _rng.randf() * 0.2)
	if _now >= _guard_until:
		_guard_from = _now + motor
		n_guards += 1
	_guard_until = maxf(_guard_until, _now + motor + hold)


func _on_recover_seen(pos: Vector2, rec: float, age: float) -> void:
	if _tkind != 1 or _threat != _tgt:
		return
	var est: float = rec - age
	if est < 0.12:
		return
	if pos.distance_to(_tpos) > _pref_reach + 3.5:
		return
	if _rng.randf() < _punish_w:
		_punish_at = _now
		_punish_until = maxf(_punish_until, _now + est)
		n_punish += 1


func _on_dodge_seen(age: float) -> void:
	# the duelist reads the dodge: it holds the attack and hits the end of it
	_hold_atk_until = _now + maxf(0.0, 0.40 - age)
	_atk_armed = false
	if _kid == K_DUELIST and _rng.randf() < 0.6 + 0.3 * _punish_w:
		_punish_at = _hold_atk_until
		_punish_until = _punish_at + 0.45
		n_punish += 1


func _opp_move(mid: String) -> Dictionary:
	var key: String = _opp_key + "/" + mid
	if _opp_cache.has(key):
		return _opp_cache[key]
	var th = _threat
	var out: Dictionary = {}
	if th != null:
		var moves: Dictionary = th.data.get("moves", {})
		if moves.has(mid):
			out = _analyze_move(mid, moves[mid])
	if out.is_empty():
		out = _analyze_move("L1", {"dur": 0.6, "cancel": 0.35, "hits": [{"t": 0.25, "range": 3.0, "arc": 70.0, "dmg": 12.0}]})
	_opp_cache[key] = out
	return out


# ================================================================ decisions (9 Hz)

func _decide(pos: Vector2) -> void:
	n_decide += 1
	last_decide = _now
	if n_decide == 1:
		_find_anchor()
	var hp_r: float = me.hp / maxf(me.hp_max, 1.0)
	if _now >= _react_next:
		_react_cur = _sample_react()
		_react_next = _now + _rng.randf_range(1.5, 3.0)
	_pick_target(pos)
	_count_near(pos)
	_update_strafe(pos)
	_maybe_call(pos, hp_r)
	_maybe_musou()
	if _step_order(pos):
		_path_update(pos)
		return
	if _step_life(pos, hp_r):
		_path_update(pos)
		return
	if _tkind == 1:
		_fight_fighter(pos, hp_r)
	elif _tkind == 2:
		_fight_soldier(pos)
	else:
		_idle_behaviour(pos)
	_maybe_stance()
	_path_update(pos)


func _set_threat(o) -> void:
	if o == _threat:
		return
	_threat = o
	_epoch = _now
	_o_ok = false
	_o_att = false
	_o_ph = 0
	_o_rec = 0.0
	_o_recovering = false
	_vi = _rb_total - 1
	if o != null:
		_opp_key = str(o.data.get("id", "?"))


func _pick_target(pos: Vector2) -> void:
	var fl: Array = bt.fighters
	var cur = _tgt if _tkind == 1 else null
	var best = null
	var best_s := 1000000.0
	var best_d := 1000000.0
	var near_n := 0
	var thr = null
	var thr_d := 9.0
	# rotation: with two or more opposing fighters near, it changes target every 4 to 7 s
	if _near_f >= 2:
		_rot_t -= DECIDE_DT
		_rot_pen = _rot_t <= 0.0
		if _rot_pen:
			_rot_t = _rng.randf_range(4.0, 7.0)
	else:
		_rot_pen = false
		_rot_t = maxf(_rot_t, 3.0)
	for i in range(fl.size()):
		var o = fl[i]
		if not _ok(o) or o == me or o.team == me.team or not o.alive():
			continue
		var op: Vector2 = o.pos2()
		var d: float = pos.distance_to(op)
		if d < 12.0:
			near_n += 1
		if d < thr_d:
			thr_d = d
			thr = o
		if d > _aggro:
			continue
		var s: float = d
		if o.player:
			s -= 30.0 if _kid == K_CHARGER else 0.0
		elif str(o.officer_id) != "" and d < 14.0:
			s -= 6.0
		if _kid == K_TACTICIAN and o.recover_left() > 0.3:
			s -= 5.0
		elif _kid == K_COWARD:
			s -= (1.0 - o.hp / maxf(o.hp_max, 1.0)) * 8.0
		elif _leashed() and op.distance_to(_anchor_pos()) > _leash + 10.0:
			s += 25.0
		if o == cur:
			s -= 7.0
			if _rot_pen:
				s += 40.0
		if s < best_s:
			best_s = s
			best = o
			best_d = d
	_near_f = near_n
	# a target chosen by the rotation is kept for 4 to 7 s
	if _rot_pen and best != null and best != cur:
		_lock_f = best
		_lock_until = _now + _rng.randf_range(4.0, 7.0)
	elif _now < _lock_until and _ok(_lock_f) and _lock_f.alive() and pos.distance_to(_lock_f.pos2()) <= _aggro:
		best = _lock_f
		best_d = pos.distance_to(_lock_f.pos2())
	# an attack order names the target
	if ord == O_ATTACK and _ok(_ord_f) and _ord_f.alive():
		best = _ord_f
		best_d = pos.distance_to(_ord_f.pos2())
	# the punish window pulls the target to the attacker
	if _now < _punish_until and _ok(_threat) and _threat.alive() and best != null and best != _threat:
		best = _threat
		best_d = pos.distance_to(_threat.pos2())
	var sim = bt.sim
	if best != null and (best_d <= 16.0 or sim == null or ord == O_ATTACK):
		if best != cur:
			n_retarget += 1
		_tgt = best
		_tkind = 1
	elif sim != null and _soldier_ok():
		var si: int = sim.nearest_soldier(1 - me.team, pos, 12.0)
		if si >= 0:
			_tkind = 2
			_tsol = si
			_tgt = null
			_tpos = sim.pos_of(si)
		elif best != null:
			_tgt = best
			_tkind = 1
		else:
			_tgt = null
			_tkind = 0
	elif best != null:
		_tgt = best
		_tkind = 1
	else:
		_tgt = null
		_tkind = 0
	if _tkind == 1:
		_tpos = _tgt.pos2()
		_t_hp_r = _tgt.hp / maxf(_tgt.hp_max, 1.0)
		_tdist = pos.distance_to(_tpos)
		_tdir = (_tpos - pos) / maxf(_tdist, 0.001)
	var nthr = thr
	if _tkind == 1 and _tdist < 12.0:
		nthr = _tgt
	_set_threat(nthr)


func _soldier_ok() -> bool:
	if _kid == K_CHARGER or _kid == K_COWARD or _kid == K_TACTICIAN:
		return false
	return _st == ST_FIGHT


func _anchor_pos() -> Vector2:
	if _ok(_anchor_f) and _anchor_f.alive():
		return _anchor_f.pos2()
	return _anchor


func _count_near(pos: Vector2) -> void:
	var sim = bt.sim
	if sim == null:
		return
	_cnt_tick += 1
	if _cnt_tick % 2 == 1:
		return
	_opp_n_me = int(sim.count_in_circle(1 - me.team, pos, 4.5))
	_ally_n_me = int(sim.count_in_circle(me.team, pos, 6.0))
	if _tkind != 0:
		_ally_n_t = int(sim.count_in_circle(me.team, _tpos, 4.0))
	else:
		_ally_n_t = 0


func _update_strafe(pos: Vector2) -> void:
	if _now < _sdir_until:
		return
	_sdir_until = _now + _rng.randf_range(_smin, _smax)
	if _rng.randf() < 0.85:
		_sdir = -_sdir
	if _kid == K_TACTICIAN and _tkind == 1:
		# flank on the side where more of its own soldiers are
		var sim = bt.sim
		if sim != null:
			var side: Vector2 = _tdir.orthogonal()
			var n_pos: int = int(sim.count_in_circle(me.team, _tpos + side * 5.0, 5.0))
			var n_neg: int = int(sim.count_in_circle(me.team, _tpos - side * 5.0, 5.0))
			if n_pos != n_neg:
				_sdir = 1.0 if n_pos > n_neg else -1.0
	if _tkind != 0 and _nav_blocked(pos, _tdir.orthogonal() * _sdir, 1.8):
		_sdir = -_sdir


func _target_busy() -> bool:
	if _tkind != 1:
		return false
	if _o_ok and _o_recovering:
		return true
	return _ally_n_t >= 3


## Life cycle: retreat to heal, heal, come back. Returns true when it moves the officer by itself.
func _step_life(pos: Vector2, hp_r: float) -> bool:
	if _st != ST_FIGHT and hp_r >= HEAL_STOP:
		_st = ST_FIGHT
	if _st == ST_FIGHT:
		if hp_r < _ret_hp and _now >= _no_ret_until:
			_st = ST_RETREAT
			n_retreats += 1
			_life_t0 = _now
			_pick_heal_spot(pos, Vector2.ZERO, false)
			_atk_armed = false
		else:
			return false
	# hunted for too long without a chance to heal: it turns and fights
	if _st != ST_FIGHT and _now - _life_t0 > 16.0 and _tkind == 1 and _tdist < 6.0:
		_st = ST_FIGHT
		_no_ret_until = _now + 12.0
		return false
	if _st == ST_RETREAT:
		var dd: float = pos.distance_to(_heal_pos)
		if dd <= maxf(_heal_r * 0.6, 2.0):
			_st = ST_HEAL
			_camp_t = 0.0
		else:
			_mode = M_FLEE if (_kid == K_COWARD and hp_r < 0.3) else M_RETREAT
			_goal = _heal_pos
			_spd = 1.0
			return true
	if _st == ST_HEAL:
		if hp_r >= HEAL_STOP:
			_st = ST_FIGHT
			return false
		if _tkind == 1 and _tdist < 5.0:
			_camp_t += DECIDE_DT
		else:
			_camp_t = 0.0
		if _camp_t > 1.5:
			_camp_t = 0.0
			if hp_r > 0.4:
				_st = ST_FIGHT
				_no_ret_until = _now + 8.0
				return false
			if _now >= _heal_switch_until:
				_heal_switch_until = _now + 3.0
				_pick_heal_spot(pos, _tpos, true)
				_st = ST_RETREAT
				_atk_armed = false
				_mode = M_RETREAT
				_goal = _heal_pos
				_spd = 1.0
				return true
		_mode = M_HEAL
		_goal = _heal_pos
		_spd = 0.4
		return true
	return false


func _pick_heal_spot(pos: Vector2, avoid: Vector2, use_avoid: bool) -> void:
	var best_d := 1000000.0
	var found := false
	var dr = bt.director
	if dr != null:
		var bases: Array = dr.bases
		for i in range(bases.size()):
			var b: Dictionary = bases[i]
			if not _owned(b):
				continue
			var bp: Vector2 = _to2(b["pos"])
			if use_avoid and bp.distance_to(avoid) < 10.0:
				continue
			var d: float = bp.distance_to(pos)
			if d < best_d:
				best_d = d
				_heal_pos = bp
				_heal_r = float(b.get("radius", 6.0))
				_heal_base = true
				found = true
	if not found:
		_heal_pos = _home
		_heal_r = 4.0
		_heal_base = false


func _maybe_call(pos: Vector2, hp_r: float) -> void:
	if _call_p <= 0.0 or _now < _call_ready or _tkind != 1:
		return
	var sim = bt.sim
	if sim == null:
		return
	var ok := false
	if _kid == K_TACTICIAN:
		ok = _tdist < 32.0
	elif _kid == K_GUARDIAN:
		ok = _tpos.distance_to(_anchor_pos()) < _leash + 14.0
	elif _kid == K_COWARD:
		ok = _tdist < 14.0 and (hp_r < 0.85 or _st != ST_FIGHT)
	if ok and _rng.randf() < _call_p:
		sim.notify("call", {"team": me.team, "pos": pos, "count": CALL_COUNT, "target": _tgt})
		_call_ready = _now + CALL_CD
		n_calls += 1


func _maybe_musou() -> void:
	if _mu_state != 0 or not _mv.has("MU"):
		return
	_mu_want = false
	if me.gauge < GAUGE_FULL - 0.01:
		_mu_roll = 0
		return
	if _mu_roll == 0 or (_mu_roll < 0 and _now - _mu_roll_t > 12.0):
		_mu_roll = 1 if _rng.randf() < _musou_p else -1
		_mu_roll_t = _now
		_mu_ready_t = _now + _rng.randf_range(0.3, 2.5)
	if _mu_roll < 0 or _now < _mu_ready_t:
		return
	if _st != ST_FIGHT:
		return
	var crowd: int = _opp_n_me
	if _tkind == 1 and _tdist < 5.0:
		crowd += 1
	var in_range := false
	if _tkind == 1:
		if _kid == K_RANGER and _mu_far > 0.0:
			in_range = _tdist >= 3.5 and _tdist <= minf(_mu_far * 0.9, 16.0)
		else:
			in_range = _tdist <= _mu_reach + BODY_R - 0.3
	elif _tkind == 2:
		in_range = _tdist <= _mu_reach * 0.7 and _opp_n_me >= 2
	_mu_want = crowd >= 3 or in_range


# ---------------------------------------------------------------- fighting a fighter

func _fight_fighter(pos: Vector2, hp_r: float) -> void:
	var d: float = _tdist
	var busy: bool = _target_busy()
	var punish: bool = _now >= _punish_at and _now < _punish_until
	var mode_i: int = M_STRAFE
	var spd: float = _walk
	var pref: float = _pref_d
	var attack_ok: bool = true
	var in_break: bool = _now < _break_until
	var goal := Vector2.ZERO
	var use_goal := false
	var kite_d: float = 0.0
	# --- personality gates
	if _leashed():
		var ap: Vector2 = _anchor_pos()
		var t_in: bool = _tpos.distance_to(ap) <= _leash + 2.0
		if pos.distance_to(ap) > _leash:
			attack_ok = false
			mode_i = M_APPROACH
			goal = ap
			use_goal = true
			spd = 1.0
		elif not t_in:
			attack_ok = false
			mode_i = M_HOLD
			goal = ap + (_tpos - ap).normalized() * minf(_leash * 0.7, maxf(_leash - 3.0, 2.0))
			use_goal = true
			spd = 0.7
	elif _kid == K_RANGER:
		kite_d = _kite_d
	elif _kid == K_TACTICIAN:
		var engage: bool = busy or _ally_n_t >= 2 or (hp_r < 0.9 and d < 4.0 and _ally_n_me >= 2)
		if not engage:
			attack_ok = false
			var sp: Vector2 = _front_soldier()
			if d < 6.5:
				mode_i = M_KITE
				spd = 1.0
			else:
				mode_i = M_HOLD
				if sp != Vector2.INF:
					goal = sp + (sp - _tpos).normalized() * 4.5
				else:
					goal = _tpos - _tdir * 11.0
				use_goal = true
				spd = 0.8
	elif _kid == K_COWARD:
		var adv: bool = busy or (hp_r > _t_hp_r + 0.1 and hp_r > 0.7) or _ally_n_me >= 3
		if not adv:
			attack_ok = false
			pref = maxf(pref, 7.5)
			kite_d = 6.0
			# falls back to its own soldiers: with three of them around it has the advantage
			var cp: Vector2 = _near_soldier(pos)
			if d >= 6.0:
				mode_i = M_HOLD
				if cp != Vector2.INF:
					goal = cp + (cp - _tpos).normalized() * 2.0
				else:
					goal = _home
				use_goal = true
				spd = 0.9
	# --- spacing
	var band_hi: float = pref + _slack
	var band_lo: float = pref - _slack
	_cornered = false
	if mode_i == M_STRAFE:
		if kite_d > 0.0 and d < kite_d:
			_cornered = _pick_kite_dir(pos)
			if _cornered and _kid == K_RANGER:
				_melee_until = _now + 2.5
			elif not _cornered:
				mode_i = M_KITE
				spd = 1.0
		if mode_i == M_STRAFE:
			if d > band_hi + 0.5:
				mode_i = M_APPROACH
				spd = _run
			elif d < band_lo - 0.3 and _kid != K_CHARGER:
				mode_i = M_RESET
				spd = 0.8
	var melee: bool = _kid != K_RANGER or _now < _melee_until or _prange <= 0.0
	# --- break after a burst: reset the spacing
	if in_break and mode_i == M_STRAFE:
		mode_i = M_RESET if _kid != K_CHARGER else M_STRAFE
		spd = 0.8
	# --- attack
	_atk_armed = false
	var gap_ok: bool = _now >= _next_burst_t
	if punish:
		gap_ok = true
		attack_ok = true
		mode_i = M_PUNISH
		spd = 1.0
		use_goal = false
	var arm_d: float = band_hi + 0.8
	if _kid == K_CHARGER:
		arm_d = 9.0
	elif _kid == K_RANGER and not melee:
		arm_d = maxf(arm_d, _prange * 0.85)
	if punish:
		arm_d = 12.0
	if not melee and d < kite_d:
		arm_d = 0.0
	if attack_ok and gap_ok and d <= arm_d and _burst_idle() and _now >= _hold_atk_until and _now >= _guard_until and _mu_state == 0:
		var window: float = -1.0
		if punish:
			window = maxf(0.1, _punish_until - _now)
		var pi: int = _choose_plan(d, window, melee)
		if pi >= 0:
			_plan_i = pi
			_atk_armed = true
			var p: Dictionary = _plans[pi]
			var need: float = float(p["reach_l"]) + BODY_R - 0.3
			if d > need and mode_i != M_KITE:
				if punish:
					mode_i = M_PUNISH
				elif _kid == K_CHARGER and d > 8.0:
					mode_i = M_HUNT
				else:
					mode_i = M_APPROACH
				spd = _run
				use_goal = false
			elif d < float(p["rmin"]) - 0.1:
				mode_i = M_RESET
				spd = 0.8
	_mode = mode_i
	_spd = spd
	_pref = pref
	_goal = goal
	_use_goal_for_approach = use_goal


## Direction away from the target that is not blocked: the best of 8 directions by (away, toward home) that is free
## 3.5 m ahead. It turns along walls and out of corners. True when no direction is free (cornered).
func _pick_kite_dir(pos: Vector2) -> bool:
	var base: Vector2 = -_tdir
	var to_home: Vector2 = (_home - pos).normalized()
	var best := -1000.0
	var found := false
	for i in range(8):
		var v: Vector2 = base.rotated(deg_to_rad(45.0 * float(i)))
		if i > 4:
			v = base.rotated(deg_to_rad(-45.0 * float(8 - i)))
		var sc: float = v.dot(base) + 0.45 * v.dot(to_home) + 0.1 * v.dot(_tdir.orthogonal() * _sdir)
		if sc > best and not _nav_blocked(pos, v, 3.5):
			best = sc
			_kite_dir = v
			found = true
	if not found:
		_kite_dir = base
	return not found or _kite_dir.dot(base) < -0.2


func _near_soldier(pos: Vector2) -> Vector2:
	var sim = bt.sim
	if sim == null:
		return Vector2.INF
	var si: int = sim.nearest_soldier(me.team, pos, 60.0)
	if si < 0:
		return Vector2.INF
	return sim.pos_of(si)


func _front_soldier() -> Vector2:
	var sim = bt.sim
	if sim == null or _tkind != 1:
		return Vector2.INF
	var si: int = sim.nearest_soldier(me.team, _tpos, 24.0)
	if si < 0:
		return Vector2.INF
	return sim.pos_of(si)


func _burst_idle() -> bool:
	return (not _burst_active) and _consec == 0 and _now >= _break_until


# ---------------------------------------------------------------- fighting soldiers

func _fight_soldier(pos: Vector2) -> void:
	var d: float = _tdist
	var pi: int = _choose_plan(d, -1.0, true)
	_atk_armed = false
	_pref = _pref_d
	_mode = M_STRAFE
	_spd = _walk
	if pi < 0:
		_mode = M_APPROACH
		_spd = _run
		return
	var p: Dictionary = _plans[pi]
	var rl: float = float(p["reach_l"])
	var want_d: float = minf(rl * 0.8, _pref_d)
	if _kid == K_RANGER and _prange > 0.0:
		want_d = _pref_d * 0.7
	_pref = want_d
	if d > rl + BODY_R - 0.3:
		_mode = M_APPROACH
		_spd = _run
	if _leashed() and pos.distance_to(_anchor_pos()) > _leash:
		_mode = M_APPROACH
		_goal = _anchor_pos()
		_spd = 1.0
		_use_goal_for_approach = true
		return
	_use_goal_for_approach = false
	if _burst_idle() and _now >= _next_burst_t - 0.5 and _now >= _guard_until:
		_plan_i = pi
		_atk_armed = true


# ---------------------------------------------------------------- nothing to fight

func _idle_behaviour(pos: Vector2) -> void:
	_atk_armed = false
	_use_goal_for_approach = true
	var pl = bt.player
	if ord == O_ATTACK and not _ok(_ord_f):
		# attack order with a position: go there, then fight what is near
		if pos.distance_to(_ord_pos) > 4.0:
			_mode = M_HUNT
			_goal = _ord_pos
			_spd = _run
		else:
			_wander(pos, _ord_pos, 5.0)
		return
	if _leashed() and ord != O_NONE:
		var oa: Vector2 = _anchor_pos()
		if pos.distance_to(oa) > _leash * 0.8:
			_mode = M_APPROACH
			_goal = oa
			_spd = _run
		else:
			_wander(pos, oa, maxf(_leash * 0.5, 3.0))
		return
	if me.team == 0 and _ok(pl) and pl != me and pl.alive():
		# allied officer: stay with the player
		var pp: Vector2 = pl.pos2()
		var ang: float = float(_idx) * 1.7
		var spot: Vector2 = pp + Vector2.from_angle(ang) * 7.0
		if pos.distance_to(spot) > 5.0:
			_mode = M_APPROACH
			_goal = spot
			_spd = _run
		else:
			_wander(pos, spot, 4.0)
		return
	if _kid == K_GUARDIAN:
		var ap: Vector2 = _anchor_pos()
		if pos.distance_to(ap) > _leash * 0.8:
			_mode = M_APPROACH
			_goal = ap
			_spd = 0.9
		else:
			_wander(pos, ap, maxf(_leash * 0.5, 3.0))
		return
	if me.team == 1 and _ok(pl) and pl.alive() and pl != me:
		# an enemy officer is never idle: it moves toward the player
		var pp2: Vector2 = pl.pos2()
		if pos.distance_to(pp2) < 90.0:
			_mode = M_HUNT if _kid == K_CHARGER else M_APPROACH
			_goal = pp2
			_spd = _run * (1.0 if _kid == K_CHARGER else 0.6)
			return
	_wander(pos, _home, 8.0)


func _wander(pos: Vector2, centre: Vector2, radius: float) -> void:
	_mode = M_WANDER
	_spd = 0.45
	if _now >= _wander_until or pos.distance_to(_goal) < 1.2:
		_wander_until = _now + _rng.randf_range(2.0, 4.0)
		_goal = centre + Vector2.from_angle(_rng.randf_range(0.0, TAU)) * _rng.randf_range(radius * 0.3, radius)
	_use_goal_for_approach = true


func _maybe_stance() -> void:
	if _now < _stance_until or _now < _stance_next or _burst_active or _atk_armed:
		return
	if _tkind != 1 or _tdist > 5.5 or _stance_p <= 0.0:
		_stance_next = _now + 0.3
		return
	if _rng.randf() < _stance_p * _guard_w * 2.0:
		_stance_until = _now + _rng.randf_range(0.6, 1.4)
		_stance_next = _stance_until + _rng.randf_range(0.4, 1.0)
	else:
		_stance_next = _now + 0.4


func _path_update(pos: Vector2) -> void:
	var nav = bt.nav
	_use_path = false
	if nav == null:
		return
	var m: int = _mode
	var goal := Vector2.ZERO
	if m == M_APPROACH or m == M_HUNT or m == M_PUNISH:
		if _tkind != 0 and not _use_goal_for_approach:
			goal = _tpos
		else:
			goal = _goal
	elif m == M_RETREAT or m == M_FLEE or m == M_HOLD or m == M_WANDER:
		goal = _goal
	else:
		return
	if pos.distance_to(goal) > 7.0:
		_pdir = nav.dir_to(pos, goal)
		_use_path = _pdir.length() > 0.1


# ---------------------------------------------------------------- combo plans

func _choose_plan(d: float, window: float, melee: bool) -> int:
	var gd: bool = _o_ok and _o_gd and _tkind == 1
	var down: bool = false
	var air: bool = false
	if _tkind == 1:
		var tph: String = _tgt.phase
		down = tph == "down"
		air = tph == "air"
	var crowd: float = 0.0
	if _tkind == 2:
		crowd = 1.0
	var best := -1
	var best_s := -1000000.0
	for i in range(_plans.size()):
		var p: Dictionary = _plans[i]
		var n: int = p["n"]
		if n > _n_want and window < 0.0:
			continue
		if window >= 0.0 and n > 2:
			continue
		if not melee and not bool(p["proj"]):
			continue
		if melee and _kid == K_RANGER and bool(p["proj"]) and _prange > 0.0 and _now < _melee_until:
			continue
		var s: float = _score_plan(p, d, window, gd, down, air, crowd)
		if n == _n_want:
			s += 4.0
		if i == _plan_i and _now < _plan_hold:
			s += 3.0
		s += _rng.randf() * 2.5
		if s > best_s:
			best_s = s
			best = i
	if best_s < -25.0:
		if not melee:
			return _choose_plan(d, window, true)
		return -1
	if best != _plan_i or _now >= _plan_hold:
		_plan_hold = _now + 1.2
	return best


func _score_plan(p: Dictionary, d: float, window: float, gd: bool, down: bool, air: bool, crowd: float) -> float:
	var s: float = 0.0
	var rl: float = float(p["reach_l"])
	if d > rl + BODY_R:
		s -= 12.0 + (d - rl)
	if d < float(p["rmin"]) - 0.1:
		s -= 12.0
	s += float(p["dmg"]) * _w_dmg
	s -= float(p["t1h"]) * _w_fast * 3.0
	s += float(p["reach"]) * _w_reach
	if bool(p["armor"]):
		s += _w_armor
	if float(p["lunge"]) > 0.0 and d > float(p["reach"]):
		s += _w_lunge
	if bool(p["end_heavy"]):
		s += _w_heavy
	if bool(p["proj"]) and d > float(p["reach"]) + 1.0:
		s += _w_proj
	if window >= 0.0:
		if float(p["t1h"]) > window:
			s -= 15.0
		if _kid == K_GUARDIAN and bool(p["heavy_first"]) and float(p["t1h"]) <= window:
			s += 3.0
	if gd:
		if bool(p["brk"]):
			s += _w_brk * 2.0
		s += 2.0 if bool(p["heavy_first"]) else -1.0
	if down:
		s += 6.0 if bool(p["ground"]) else -30.0
	if air:
		s += 2.0 if (float(p["launch"]) > 0.0 or bool(p["ground"])) else -30.0
	if crowd > 0.0:
		s += float(p["arc"]) * 0.02
	return s


# ================================================================ per frame action

func _act(pos: Vector2, dt: float) -> void:
	var ph: String = me.phase
	var attacking: bool = ph == "attack"
	var in_mu: bool = ph == "musou"
	var press := ""
	var guard := false
	var held := false
	var want := Vector2.ZERO
	var tally: int = _mode
	var locked: bool = ph == "hit" or ph == "down" or ph == "getup" or ph == "dead" or ph == "air"
	if _break_wait:
		# the break of 0.4 to 1.0 s counts from the end of the move that is still running
		if attacking:
			_break_until = _now + _break_len
			_next_burst_t = maxf(_next_burst_t, _break_until)
		else:
			_break_wait = false
	# healing at the spot
	if _st == ST_HEAL and me.hp < me.hp_max * (HEAL_STOP + 0.01) and pos.distance_to(_heal_pos) <= _heal_r + 1.0:
		var rate: float = HEAL_RATE if _heal_base else RALLY_RATE
		me.hp = minf(me.hp_max, me.hp + rate * me.hp_max * dt)
	if locked and not in_mu:
		if _burst_active:
			_end_burst()
		_dodge_at = -1.0
		_mv_cur = Vector2.ZERO
		me.command(Vector3.ZERO, false, false)
		_tally(dt, M_STUN)
		return
	# ---- musou
	if _mu_state == 0 and _mu_want and not attacking and ph != "dodge" and _now >= _guard_until:
		_mu_want = false
		_mu_state = 1
		_mu_start = _now
		_mu_release = _now + _rng.randf_range(1.0, 2.2)
		press = "musou"
		n_musou += 1
		_end_burst()
		_mu_roll = 0
		_mu_roll_t = _now
	if _mu_state != 0:
		held = _now < _mu_release
		if ph == "musou":
			_mu_state = 2
		elif _mu_state == 2 or (_mu_state == 1 and _now - _mu_start > 0.4):
			_mu_state = 0
			held = false
	if (_mu_state != 0 and ph == "musou") or press == "musou":
		var steer: Vector2 = _tdir * 0.5 if _tkind != 0 else Vector2.ZERO
		_mv_cur = _mv_cur.move_toward(steer, 10.0 * dt)
		me.face_dir = _tdir if _tkind != 0 else Vector2.ZERO
		me.command(Vector3(_mv_cur.x, 0.0, _mv_cur.y), false, held)
		if press != "":
			me.press(press)
		_tally(dt, M_MUSOU)
		return
	# ---- dodge
	var dodging: bool = ph == "dodge"
	if _dodge_at >= 0.0 and _now >= _dodge_at:
		_dodge_at = -1.0
		if not dodging and _mu_state == 0:
			want = _dodge_vec(pos)
			press = "dodge"
			n_dodges += 1
			_guard_until = 0.0
			_atk_armed = false
			if _burst_active:
				_end_burst()
	# ---- attack
	if press == "":
		var k: String = _next_press(attacking)
		if k != "":
			press = k
	# ---- guard
	var g_react: bool = _now >= _guard_from and _now < _guard_until
	var stance_on: bool = _now < _stance_until
	if press == "" and not (attacking and not _in_recovery()):
		guard = g_react or stance_on
	if g_react:
		tally = M_GUARD
	elif stance_on and press == "":
		tally = M_GUARD
	# ---- movement
	if press == "dodge":
		_mv_cur = want
		tally = M_DODGE
	else:
		if attacking or press == "light" or press == "heavy":
			want = _tdir * 0.25 if _tkind != 0 else Vector2.ZERO
		else:
			want = _compute_move(pos)
			if guard:
				want *= 0.45
		# idle watchdog: it never stands still when it is free to move
		var spd_now: float = me.vel2().length()
		if not guard and not attacking and not dodging and spd_now < 0.4 and press == "":
			_still_t += dt
		else:
			_still_t = 0.0
		if _still_t > 0.45:
			_still_t = 0.0
			_kick_until = _now + 0.7
			var side: Vector2 = _tdir.orthogonal() * _sdir if _tkind != 0 else Vector2.from_angle(_rng.randf_range(0.0, TAU))
			_kick_dir = side
		if _now < _kick_until and not attacking and press == "":
			want = _kick_dir * 0.8
		_mv_cur = _mv_cur.move_toward(want, 9.0 * dt)
	# ---- facing
	if _tkind != 0 and _mode != M_FLEE and _mode != M_RETREAT:
		me.face_dir = _tdir
	elif _mode == M_FLEE or _mode == M_RETREAT:
		me.face_dir = Vector2.ZERO
	else:
		me.face_dir = Vector2.ZERO
	# ---- classify the frame
	if attacking or press == "light" or press == "heavy":
		tally = M_ATTACK
	elif dodging or press == "dodge":
		tally = M_DODGE
	elif tally != M_GUARD:
		tally = _mode
	me.command(Vector3(_mv_cur.x, 0.0, _mv_cur.y), guard, held)
	if press != "":
		me.press(press)
	_tally(dt, tally)


func _in_recovery() -> bool:
	var sw: Vector2 = me.strike_window()
	return sw.y >= 0.0 and me.move_t >= sw.y


func _dodge_vec(pos: Vector2) -> Vector2:
	var th = _threat
	var away: Vector2 = -_tdir
	if th != null:
		var off: Vector2 = th.pos2() - pos
		if off.length() > 0.01:
			away = -off.normalized()
	var side: Vector2 = away.orthogonal() * _dodge_side
	var v: Vector2
	if _dodge_arc < 120.0:
		v = side * 0.85 + away * 0.45
	else:
		v = away * 1.0 + side * 0.3
	v = v.normalized()
	if _nav_blocked(pos, v, 3.0):
		v = (-side * 0.85 + away * 0.45).normalized()
		if _nav_blocked(pos, v, 3.0):
			v = away
	return v


## Burst executor: returns "light", "heavy" or "".
func _next_press(attacking: bool) -> String:
	if _burst_active:
		var plan: Dictionary = _plans[_plan_i]
		if attacking:
			_was_att = true
			var cur: Dictionary = {}
			if _mv.has(me.move_id):
				cur = _mv[me.move_id]
			if _burst_i < int(plan["n"]) and not cur.is_empty():
				var ids: Array = plan["ids"]
				if me.move_id == str(ids[_burst_i - 1]) and me.move_t >= float(cur["cancel"]) - 0.12 and me.move_t > 0.0:
					if _chain_ok(plan):
						var seq: Array = plan["seq"]
						var k: String = str(seq[_burst_i])
						_burst_i += 1
						_consec += 1
						n_attacks += 1
						max_consec = maxi(max_consec, _consec)
						return k
					else:
						_end_burst()
		else:
			if _was_att or _now - _press_t > 0.35:
				_end_burst()
		return ""
	if not _atk_armed or _plan_i < 0 or _consec != 0 or _now < _break_until or _mu_state != 0:
		return ""
	var ph: String = me.phase
	if not (ph == "idle" or ph == "run" or ph == "guard"):
		return ""
	if _now < _guard_until or _now < _hold_atk_until or _dodge_at >= 0.0:
		return ""
	var p2: Dictionary = _plans[_plan_i]
	var d: float = _tdist
	var rl: float = float(p2["reach_l"])
	if _tkind == 0 or d > rl + BODY_R - 0.1 or d < float(p2["rmin"]) - 0.1:
		return ""
	if not _target_hittable(p2):
		return ""
	var arc: float = float(p2["arc"])
	if arc < 150.0:
		var fwd: Vector2 = me.forward2()
		var lim: float = cos(deg_to_rad(minf(arc * 0.7, 40.0)))
		if fwd.dot(_tdir) < lim:
			return ""
	_burst_active = true
	_burst_i = 1
	_was_att = false
	_press_t = _now
	_consec = 1
	_atk_armed = false
	_stance_until = 0.0
	n_attacks += 1
	n_bursts += 1
	max_consec = maxi(max_consec, _consec)
	_n_want = _rng.randi_range(_cmin, _cmax)
	var seq0: Array = p2["seq"]
	return str(seq0[0])


func _chain_ok(plan: Dictionary) -> bool:
	if _tkind == 0:
		return false
	if _now < _guard_until or _dodge_at >= 0.0:
		return false
	var ids: Array = plan["ids"]
	var nm: Dictionary = _mv[str(ids[_burst_i])]
	var nreach: float = float(nm["reach_l"])
	if _tdist > nreach + BODY_R + 0.5:
		return false
	return _target_hittable(plan)


## The target must be reachable: never attacks an invulnerable opponent, a downed one without a ground move, and so on.
func _target_hittable(plan: Dictionary) -> bool:
	if _tkind == 2:
		return true
	if _tgt == null or not _tgt.alive() or _tgt.invulnerable():
		return false
	var tph: String = _tgt.phase
	if tph == "down":
		return bool(plan["ground"])
	if tph == "air":
		return float(plan["launch"]) > 0.0 or bool(plan["ground"])
	if tph == "dead":
		return false
	return true


func _end_burst() -> void:
	_burst_active = false
	_burst_i = 0
	_consec = 0
	var brk: float = _rng.randf_range(_brk_lo, _brk_hi)
	_break_len = brk
	_break_until = _now + brk
	var gap: float = _rng.randf_range(_gap_lo, _gap_hi) * _gap_mul
	_next_burst_t = _now + maxf(brk, gap)
	_break_wait = me.phase == "attack"
	_atk_armed = false


## Movement wish of the present mode (world space, length <= 1).
func _compute_move(pos: Vector2) -> Vector2:
	var m: int = _mode
	var v := Vector2.ZERO
	var has_t: bool = _tkind != 0
	if m == M_HEAL:
		var off: Vector2 = pos - _heal_pos
		var r: float = maxf(minf(_heal_r * 0.4, 2.0), 0.8)
		if off.length() > r + 0.5:
			v = (-off).normalized() * 0.5
		else:
			v = off.orthogonal().normalized() * 0.35 * _sdir + (-off) * 0.1
		return v.limit_length(0.5)
	if m == M_APPROACH or m == M_HUNT or m == M_PUNISH or m == M_RETREAT or m == M_FLEE or m == M_HOLD or m == M_WANDER:
		var g: Vector2 = _goal
		if has_t and not _use_goal_for_approach and (m == M_APPROACH or m == M_HUNT or m == M_PUNISH):
			g = _tpos
		var off2: Vector2 = g - pos
		var dd: float = off2.length()
		var dir: Vector2 = off2 / maxf(dd, 0.001)
		if _use_path:
			dir = _pdir
		var sp: float = _spd
		if (m == M_HOLD or m == M_WANDER or m == M_APPROACH) and dd < 2.0 and not has_t:
			sp *= clampf(dd / 2.0, 0.3, 1.0)
		if m == M_HOLD and dd < 1.2:
			# at the hold point: sway sideways, face the target
			if has_t:
				return _tdir.orthogonal() * _sdir * 0.35
			return Vector2.ZERO
		v = dir * sp
		return _leash_limit(pos, v)
	if not has_t:
		return Vector2.ZERO
	if m == M_KITE:
		return _leash_limit(pos, _kite_dir)
	# strafe and reset: orbit the target and hold the preferred distance
	var radial: float = clampf((_tdist - _pref) * 0.9, -1.0, 1.0)
	if m == M_RESET:
		radial = clampf((_tdist - (_pref + 0.8)) * 0.9, -1.0, 1.0)
	var tang: float = _walk if m == M_STRAFE else _walk * 0.7
	v = _tdir * radial + _tdir.orthogonal() * (_sdir * tang)
	if m == M_RESET:
		v *= 0.9
	return _leash_limit(pos, v.limit_length(1.0))


func _leash_limit(pos: Vector2, v: Vector2) -> Vector2:
	if _leash <= 0.0 or not _leashed():
		return v
	var off: Vector2 = pos - _anchor_pos()
	var dd: float = off.length()
	if dd > _leash - 0.5 and v.dot(off) > 0.0:
		var n: Vector2 = off / maxf(dd, 0.001)
		return v - n * v.dot(n)
	return v

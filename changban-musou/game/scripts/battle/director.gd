class_name Director
extends RefCounted
## Director: objectives, events, bases, morale, reinforcements and pacing. Logic only, no nodes.
## Contract: docs/ARCHITECTURE.md section 6 (campaign data), docs/reports/ai.md section 6, docs/reports/director.md.
## `battle` is duck typed (BattleCore or a mock). Required members: player, fighters, sim, difficulty, time.
## Optional members: nav (NavMap with is_free(p, r), for spawn checks), kos, damage_taken.
## The Director never blocks: every job runs on its own timer (objectives and bases each 0.25 s, reinforcements
## and morale each 1 s, pacing each frame). Commands for Battle are collected and returned by drain().

const K_CAPTAIN := 3
const DIFF_MULT := {"easy": 0.7, "normal": 1.0, "hard": 1.25, "nightmare": 1.5}
const DIFF_REWARD := {"easy": 0.8, "normal": 1.0, "hard": 1.2, "nightmare": 1.5}
const OBJ_STEP := 0.25
const BASE_STEP := 0.25
const REINF_STEP := 1.0
const STATS_STEP := 1.0
const CAPTURE_TIME := 4.0
const LOSE_BASE_TIME := 6.0
const CAPTAIN_SCAN := 1.6
const RAMP := 0
const PEAK := 1
const REST := 2
const PHASE_NAMES := ["ramp", "peak", "rest"]
const KO_TARGET := 90.0
const KO_HIGH := 120.0
const BUDGET_FACTOR := 2.5
const ALIVE_CAP := 340
const SPAWN_MIN_DIST := 45.0
const NEAR_RADIUS := 40.0
const ROUT := 0.25
const BOLD := 0.8
const DONE_SHOW := 3.0
const FREE_TIME_LIMIT := 1200.0    # s: the time limit of a free battle
const REACH_WHO_FALLBACK := 180.0   # s: a reach objective that waits for an officer completes by itself after this time
const PEAK_MESSAGES := ["The enemy presses forward!", "Fresh enemy troops charge in!", "A new wave comes. Hold the line!"]
const PEAK_MESSAGES_CN := ["敵軍發起猛攻！", "敵方援軍湧至！", "新一波敵軍來襲，守住防線！"]

# ---- state for the HUD and for Battle (read only) ----
var state := "playing"          # playing | victory | defeat
var reason := ""
var objectives: Array = []      # [{id, text, done, main, progress, count, active, failed, label, pos, have}]
var bases: Array = []           # [{id, name, pos, radius, owner "enemy|player|neutral", progress, captain_alive, capture, contested}]
var morale: Array = [1.0, 1.0]  # [player side, enemy side], copy of sim.morale
var time_left := -1.0           # seconds, -1 if no countdown
var time_kind := ""             # "lose" | "survive" | "defend" | ""
var pace_phase := "ramp"        # ramp | peak | rest
var pressure := 0.5
var intensity := 0.0
var ko_rate := 0.0              # KO per minute, rolling 60 s
var kos := 0
var damage_taken := 0.0
var waves_spawned := 0
var wave_soldiers := 0
var warnings: Array = []        # data problems found in the campaign (never fatal)
var tick_last_us := 0         # cost of the last tick() in microseconds, with the max and the total/count for averages
var tick_max_us := 0
var part_max_us := {}           # slowest run of each part of tick(): delayed, objectives, bases, pacing, reinforce, stats
var spawn_max_us := 0           # the slowest sim.spawn_wave call (microseconds) and its soldier count
var spawn_max_n := 0
var tick_total_us := 0
var tick_n := 0
var _tok_ready := false
var _tok_hero: Dictionary = {}
var _free_late: Array = []
var _free_clear: Array = []
var free_mode := false          # cfg.mode "free": a synthetic campaign without story (see _free_campaign)
var fallbacks_used: Array = []  # objective ids that were completed by their timed fallback (fallback_after)

# ---- private ----
var _battle = null
var _sim = null
var _nav = null
var _camp: Dictionary = {}
var _cmds: Array = []
var _obj: Array = []
var _ev: Array = []
var _bases: Array = []
var _lose: Array = []
var _timers: Array = []
var _officers: Dictionary = {}
var _dead: Dictionary = {}
var _spawned_ids: Dictionary = {}
var _foff: Dictionary = {}
var _areas: Dictionary = {}
var _entered: Dictionary = {}
var _said: Dictionary = {}
var _pending: Array = []
var _officers_down := 0
var _mix: Dictionary = {}
var _half := Vector2(100.0, 80.0)
var _diff := 1.0
var _diff_name := "normal"
var _rs := 1
var _now_t := 0.0
var _ppos := Vector2.ZERO
var _palive := true
var _hp_ratio := 1.0
var _hurt := false
var _last_supply := -100.0         # time of the last field ration (heal at a rest)
var _hp_max := 100.0
var _acc_obj := OBJ_STEP
var _acc_base := 0.125
var _acc_reinf := 0.5
var _acc_stats := 0.75
var _enemy0 := 0
var _ally0 := 0
var _budget_total := 0
var _enemy_spawned := 0
var _spawn_pt := Vector2.ZERO
var _prev_count: Array = [0, 0]
var _spawned_since: Array = [0, 0]
var _death_hist: Array = [[], []]
var _loss10: Array = [0, 0]
var _m_state: Array = ["normal", "normal"]
var _m_loss_t: Array = [-100.0, -100.0]
var _rout_t: Array = [0.0, 0.0]
var _ko_times: Array = []
var _phase := RAMP
var _phase_t := 0.0
var _phase_len := 25.0
var _rest_end_t := -100.0
var _adj := 1.3
var _wave_cd := 6.0
var _last_peak_msg := -100.0
var _peak_msg_i := 0
var _last_int_t := -10.0
var _last_int_v := -1.0
var _density := 0.0
var _last_say_t := -10.0
var _target_pressure := 0.5
var _delayed: Array = []
var _vic_t0 := -1.0
var _wind := Vector2.ZERO
var _slick := 0.0
var _skipped: Dictionary = {}
var _shields: Dictionary = {}
var _first_tick := true
var _hints: Dictionary = {}
var _alert := 0.0
var _res_on := false
var _res_n := 0
var _res_max := 0
var _res_cap := 80
var _res_batch := 8
var _res_every := 3.0
var _res_at: Array = []
var _res_acc := 0.0
var _ally_mix: Dictionary = {}
var _carry: Dictionary = {}
var _buffs: Dictionary = {}
var _duel: Dictionary = {}
var _retreating: Dictionary = {}
var _returns: Array = []
var _away: Dictionary = {}
var _ally_rule: Dictionary = {}
var _base_gate: Dictionary = {}
var _start_pos := Vector2.ZERO
var _fnodes: Dictionary = {}
var _st_cfg := false
var _st_on := false
var _st_dis := false
var _st_stage := 0
var _st: Dictionary = {}
var _st_last := -100.0
var _cps: Dictionary = {}
var _fcfg: Dictionary = {}
var _flinks: Array = []
var _ffields: Dictionary = {}
var _fpend: Array = []


# =====================================================================
# public API
# =====================================================================

func setup(campaign_in: Dictionary, battle) -> void:
	var campaign: Dictionary = campaign_in
	_battle = battle
	var cfg0: Variant = _opt(battle, "cfg", {})
	if cfg0 is Dictionary and str((cfg0 as Dictionary).get("mode", "")) == "free":
		free_mode = true
		campaign = _free_campaign(campaign_in)
	_camp = campaign
	_sim = battle.sim
	_nav = _opt(battle, "nav", null)
	_diff_name = str(battle.difficulty)
	_diff = float(DIFF_MULT.get(_diff_name, 1.0))
	var map: Dictionary = campaign.get("map", {})
	var sz: Array = map.get("size", [200, 160])
	_half = Vector2(float(sz[0]) * 0.5, float(sz[1]) * 0.5)
	_rs = (int(map.get("seed", 1)) * 7919 + 104729) & 0x7fffffff
	var sol: Dictionary = campaign.get("soldiers", {})
	_enemy0 = int(sol.get("enemy", 0))
	_ally0 = int(sol.get("ally", 0))
	_mix = sol.get("mix", {"spear": 0.6, "sword": 0.25, "archer": 0.1, "captain": 0.05})
	_budget_total = roundi(BUDGET_FACTOR * float(_enemy0) * _diff)
	_ally_mix = sol.get("ally_mix", _mix)
	var res0: int = int(sol.get("ally_reserve", 0))
	if res0 > 0:
		_res_on = true
		_res_n = res0
		_res_max = res0
		_res_cap = int(sol.get("reserve_field", 80))
		_res_batch = int(sol.get("reserve_batch", 8))
		_res_every = maxf(0.5, float(sol.get("reserve_every", 3.0)))
		_res_at = _ids(sol.get("reserve_at", []))
	var arule: Variant = campaign.get("ally_rule", null)
	if arule is Dictionary:
		_ally_rule = {"retreat_at": float((arule as Dictionary).get("retreat_at", 0.25)),
			"return_after": float((arule as Dictionary).get("return_after", 20.0)),
			"heal_to": float((arule as Dictionary).get("heal_to", 0.7))}
	var st0: Variant = campaign.get("start", null)
	if st0 is Dictionary:
		_start_pos = _v2((st0 as Dictionary).get("pos", [0, 0]))
	_hp_max = maxf(1.0, float(_opt(battle.player, "hp_max", 100.0)))
	for od in campaign.get("officers", []):
		if od is Dictionary:
			_register_officer(od)
	_build_bases(campaign.get("bases", []))
	_build_areas(map)
	for od in campaign.get("objectives", []):
		if od is Dictionary:
			_add_objective(od)
	for ed in campaign.get("events", []):
		if ed is Dictionary:
			_add_event(ed)
	_build_lose(campaign.get("lose", []))
	_compute_base_gate()
	_build_fire(campaign.get("fire", null))
	var stc: Variant = campaign.get("stealth", null)
	if stc is Dictionary:
		_st = stc
		_st_cfg = true
		_st_on = bool(_st.get("start", false))
		_st_dis = _st_on
	_check_data()
	_read_player()
	_update_activation(true)
	_push_bases()
	_prev_count = [int(_sim.count(0)), int(_sim.count(1))]
	_read_morale()
	for t in range(2):
		_m_state[t] = _morale_band(float(morale[t]), "normal")
	_start_phase(RAMP)
	pressure = 0.5
	_sim.set_pressure(pressure)
	_refresh_hud()


## One Director step. tick_us / tick_max_us / tick_last_us are the cost of this function (microseconds) for tools and tests.
func tick(dt: float) -> void:
	var t0: int = Time.get_ticks_usec()
	_tick(dt)
	tick_last_us = Time.get_ticks_usec() - t0
	tick_total_us += tick_last_us
	tick_n += 1
	tick_max_us = maxi(tick_max_us, tick_last_us)


func _tick(dt: float) -> void:
	if state != "playing" or _battle == null or _sim == null:
		return
	_now_t = float(_battle.time)
	var t0: int = Time.get_ticks_usec()
	_tick_delayed()
	_part("delayed", t0)
	_acc_obj += dt
	if _acc_obj >= OBJ_STEP:
		var s: float = _acc_obj
		_acc_obj = 0.0
		var t1: int = Time.get_ticks_usec()
		_tick_objectives(s)
		_part("objectives", t1)
		if state != "playing":
			return
	_acc_base += dt
	if _acc_base >= BASE_STEP:
		var s2: float = _acc_base
		_acc_base = 0.0
		var t2: int = Time.get_ticks_usec()
		_tick_bases(s2)
		_part("bases", t2)
		if state != "playing":
			return
	var t3: int = Time.get_ticks_usec()
	_tick_pacing(dt)
	_part("pacing", t3)
	_acc_reinf += dt
	if _acc_reinf >= REINF_STEP:
		var s3: float = _acc_reinf
		_acc_reinf = 0.0
		var t4: int = Time.get_ticks_usec()
		_tick_reinforce(s3)
		_part("reinforce", t4)
	_acc_stats += dt
	if _acc_stats >= STATS_STEP:
		var s4: float = _acc_stats
		_acc_stats = 0.0
		var t5: int = Time.get_ticks_usec()
		_tick_stats(s4)
		_part("stats", t5)


## Keeps the slowest run of each part of tick() (microseconds), for tools: `part_max_us`.
func _part(name: String, t0: int) -> void:
	var us: int = Time.get_ticks_usec() - t0
	if us > int(part_max_us.get(name, 0)):
		part_max_us[name] = us


func notify(event: String, info: Dictionary) -> void:
	if state != "playing":
		return
	if event == "kill":
		var team: int = int(info.get("team", 1))
		if team == 1:
			_add_kills(int(info.get("n", 1)))
			if _st_cfg and _st_on:
				var seen: bool = int(_sim.count_in_circle(1, _ppos, _st_num("seen_radius", 14.0))) >= 2
				_stealth_add((_st_num("kill_seen", 4.0) if seen else _st_num("kill", 1.0)) * float(info.get("n", 1)))
	elif event == "ko_count":
		var n: int = int(info.get("n", 0))
		if n > kos:
			_add_kills(n - kos)
	elif event == "officer_dead":
		var id: String = str(info.get("id", ""))
		var tm: int = _team_from(id, info)
		_officer_down(id, tm, bool(info.get("boss", false)))
	elif event == "fighter_dead":
		var f = info.get("f", null)
		if f != null and is_instance_valid(f):
			if bool(f.player):
				_read_player()
				_palive = false
				_check_lose()
			else:
				_officer_down(str(f.officer_id), int(f.team), bool(_opt(f, "boss", false)))
	elif event == "player_dead":
		_palive = false
		_check_lose()
	elif event == "player_hit":
		damage_taken += float(info.get("amount", 0.0))
		_carry_hit(float(info.get("amount", 0.0)))
	elif event == "musou":
		_stealth_add(_st_num("musou", 30.0))
	elif event == "enter":
		var area: String = str(info.get("area", ""))
		if area != "":
			_entered[area] = true
			_fire_trigger("enter", {"area": area})


func drain() -> Array:
	var out: Array = _cmds
	_cmds = []
	return out


func result(stats: Dictionary) -> Dictionary:
	var victory: bool = bool(stats.get("victory", state == "victory"))
	var par: Dictionary = _camp.get("par", {})
	var rew: Dictionary = _camp.get("rewards", {})
	var k: float = float(stats.get("kos", kos))
	var tm: float = float(stats.get("time", _now_t))
	var dmg: float = float(stats.get("damage_taken", damage_taken))
	var off: int = int(stats.get("officers", _officers_down))
	var par_t: float = maxf(1.0, float(par.get("time", 600.0)))
	var par_k: float = maxf(1.0, float(par.get("kos", maxf(1.0, 0.8 * float(_enemy0)))))
	var score: float = 0.45 * minf(1.3, k / par_k) + 0.35 * minf(1.3, par_t / maxf(tm, 1.0))
	score += 0.2 * (1.0 - minf(1.0, dmg / (5.0 * _hp_max)))
	var rank := "C"
	var rmul := 0.8
	if not victory:
		rank = "C"
		rmul = 0.25
	elif score >= 1.05:
		rank = "S"
		rmul = 1.5
	elif score >= 0.85:
		rank = "A"
		rmul = 1.25
	elif score >= 0.65:
		rank = "B"
		rmul = 1.0
	var dbonus: float = float(DIFF_REWARD.get(_diff_name, 1.0))
	if not victory:
		dbonus = 1.0
	var xp: int = int(float(rew.get("xp", 0)) * rmul * dbonus) + (off * 10 if victory else 0)
	var gold: int = int(float(rew.get("gold", 0)) * rmul * dbonus) + (int(k * 0.5) if victory else 0)
	var done: Dictionary = {}
	for o in _obj:
		done[str(o["id"])] = bool(o["done"])
	var why: String = reason
	if why == "":
		why = "objectives" if victory else ("player_dead" if not _palive else "defeat")
	return {"victory": victory, "rank": rank, "xp": xp, "gold": gold, "objectives": done,
		"reason": why, "drops": [], "score": score, "reserve_left": _res_n}


func hud_state() -> Dictionary:
	var objs: Array = []
	for o in _obj:
		if not bool(o["active"]):
			continue
		var fin: bool = bool(o["done"]) or bool(o["failed"])
		if fin and _now_t - float(o["done_t"]) > DONE_SHOW:
			continue
		objs.append({"id": o["id"], "text": o["text"], "text_cn": o.get("text_cn", ""), "main": o["main"], "done": o["done"],
			"failed": o["failed"], "progress": o["progress"], "label": o["label"], "pos": o["pos"],
			"hint_radius": o["hint_r"]})
	var bs: Array = []
	for b in _bases:
		if not bool(b["active"]):
			continue
		var own: String = str(b["owner"])
		bs.append({"id": b["id"], "name": b["name"], "name_cn": b.get("name_cn", ""), "pos": b["pos"], "radius": b["radius"],
			"owner": "ally" if own == "player" else own, "capture": _capture_of(b), "contested": b["contested"],
			"build": b["build_p"], "attacked": b["att"], "lost_left": _lost_left(b)})
	var ch: Variant = null
	for o in _obj:
		if bool(o["active"]) and not bool(o["done"]) and not bool(o["failed"]) and o["pos"] != null:
			ch = {"text": o["text"], "text_cn": o.get("text_cn", ""), "dist": _ppos.distance_to(o["pos"] as Vector2)}
			if bool(o["main"]):
				break
	var tms: Array = []
	for t in _timers:
		if bool(t["show"]):
			tms.append({"id": t["id"], "text": t["text"], "text_cn": t.get("text_cn", ""), "left": maxf(0.0, float(t["deadline"]) - _now_t)})
	var cy: Variant = null
	if not _carry.is_empty():
		cy = {"id": _carry["id"], "name": _carry["name"], "name_cn": _carry.get("name_cn", ""), "hp": _carry["hp"], "hp_max": _carry["hp_max"]}
	var rs: Variant = null
	if _res_on:
		rs = {"n": _res_n, "max": _res_max}
	var bf: Array = []
	for nm in _buffs.keys():
		var bb: Dictionary = _buffs[nm]
		bf.append({"name": nm, "left": maxf(0.0, float(bb["until"]) - _now_t), "flag": bb["flag"]})
	var al: Variant = null
	if _st_cfg:
		al = {"on": _st_on, "disguised": _st_dis, "value": _alert, "stage": _st_stage}
	var fnl: Array = []
	for fid in _fnodes.keys():
		var fnd: Dictionary = _fnodes[fid]
		fnl.append({"id": fid, "group": fnd["group"], "state": fnd["state"], "pos": fnd["pos"], "radius": fnd["radius"]})
	var dl: Variant = null
	if not _duel.is_empty():
		dl = {"a": _duel["a"], "b": _duel["b"], "left": maxf(0.0, float(_duel["t0"]) + float(_duel["time"]) - _now_t)}
	return {"objectives": objs, "bases": bs, "morale_ally": float(morale[0]), "morale_enemy": float(morale[1]),
		"time_left": time_left, "chase": ch, "timers": tms, "carry": cy, "reserve": rs, "buffs": bf, "alert": al,
		"wind": _wind, "fire_nodes": fnl, "duel": dl}


# =====================================================================
# setup helpers
# =====================================================================

func _opt(obj: Variant, key: String, default: Variant) -> Variant:
	if obj == null:
		return default
	if obj is Dictionary:
		return (obj as Dictionary).get(key, default)
	if key in obj:
		return obj.get(key)
	return default


func _warn(text: String) -> void:
	warnings.append(text)


func _rnd() -> float:
	_rs = (_rs * 1103515245 + 12345) & 0x7fffffff
	return float(_rs) / 2147483648.0


func _rr(a: float, b: float) -> float:
	return a + (b - a) * _rnd()


func _v2(a: Variant) -> Vector2:
	if a is Vector2:
		return a as Vector2
	if a is Array and (a as Array).size() >= 2:
		var arr: Array = a
		return Vector2(float(arr[0]), float(arr[1]))
	return Vector2.ZERO


func _ids(a: Variant) -> Array:
	var out: Array = []
	if a is String:
		if a != "":
			out.append(a)
	elif a is Array:
		for x in (a as Array):
			out.append(str(x))
	return out


func _id_match(spec: Variant, id: String) -> bool:
	if spec == null:
		return true
	if spec is String:
		return spec == "" or spec == "*" or spec == id
	if spec is Array:
		return (spec as Array).has(id)
	return false


func _team_of(d: Dictionary) -> int:
	var t: Variant = d.get("team", "enemy")
	if t is String:
		var s: String = (t as String).to_lower()
		if s == "player" or s == "ally" or s == "0":
			return 0
		return 1
	return int(t)


func _team_from(id: String, info: Dictionary) -> int:
	if info.has("team"):
		return int(info["team"])
	if _officers.has(id):
		return _team_of(_officers[id])
	return 1


func _norm_owner(s: String) -> String:
	var l: String = s.to_lower()
	if l == "player" or l == "ally" or l == "0":
		return "player"
	if l == "neutral" or l == "-1":
		return "neutral"
	return "enemy"


func _owner_int(own: String) -> int:
	if own == "player":
		return 0
	if own == "enemy":
		return 1
	return -1


## Free battle: the same map, bases, soldiers and officers, no story. Enemy officers all stand on the map from the start (without shield or hp_floor),
## the objectives are "defeat the officers", then "defeat the commander" (boss officers), endless waves until then (budget off), the only lose
## rules are player death and FREE_TIME_LIMIT. An ally officer that is the hero of the player does not appear.
func _free_campaign(c: Dictionary) -> Dictionary:
	var out: Dictionary = {}
	for k in ["id", "title", "map", "start", "soldiers", "bases", "kingdom", "enemy_kingdom", "difficulty", "par", "rewards", "default_heroes", "geo"]:
		if not c.has(k):
			continue
		var v: Variant = c[k]
		if v is Dictionary:
			out[k] = (v as Dictionary).duplicate(true)
		elif v is Array:
			out[k] = (v as Array).duplicate(true)
		else:
			out[k] = v
	var hid: String = _player_hero_id()
	var offs: Array = []
	var foes: Array = []
	var bosses: Array = []
	for od in c.get("officers", []):
		if not (od is Dictionary):
			continue
		var o: Dictionary = (od as Dictionary).duplicate(true)
		if _team_of(o) == 1:
			# BattleCore spawns the officers that start on the map from its own copy of the campaign (with the story shield and hp_floor):
			# the first tick clears those (_free_clear) and spawns the ones that arrived by event (_free_late)
			if str(o.get("arrive", "start")) == "event":
				_free_late.append(str(o.get("id", "")))
			else:
				_free_clear.append(str(o.get("id", "")))
			o["arrive"] = "start"
			for k in ["hp_floor", "min_hp_pct", "shield", "protect", "goal"]:
				o.erase(k)
			if bool(o.get("boss", false)):
				bosses.append(str(o.get("id", "")))
			else:
				foes.append(str(o.get("id", "")))
		else:
			if str(o.get("arrive", "start")) != "start":
				continue
			if hid != "" and o.get("hero", null) != null and str(o["hero"]) == hid:
				continue
		offs.append(o)
	out["officers"] = offs
	var objs: Array = []
	if foes.size() > 0:
		objs.append({"id": "free_officers", "text": "Defeat the enemy officers", "text_cn": "擊破敵方武將", "type": "defeat", "target": foes, "main": true, "after": []})
	if bosses.size() > 0:
		objs.append({"id": "free_commander", "text": "Defeat the enemy commander", "text_cn": "擊破敵軍主將", "type": "defeat", "target": bosses, "main": true,
			"after": ["free_officers"] if foes.size() > 0 else []})
	if objs.is_empty():
		var n: int = int((c.get("soldiers", {}) as Dictionary).get("enemy", 100))
		objs.append({"id": "free_kos", "text": "Defeat the enemy", "text_cn": "擊破敵軍", "type": "kos", "count": maxi(40, n), "main": true, "after": []})
	out["objectives"] = objs
	out["events"] = []
	out["lose"] = [{"type": "player_dead"}, {"type": "timer", "time": FREE_TIME_LIMIT}]
	return out


func _register_officer(d: Dictionary) -> void:
	var id: String = str(d.get("id", ""))
	if id == "":
		return
	_officers[id] = d


func _build_bases(list: Variant) -> void:
	if not (list is Array):
		return
	for bd in (list as Array):
		if not (bd is Dictionary):
			continue
		var d: Dictionary = bd
		var id: String = str(d.get("id", ""))
		if id == "":
			_warn("base without id")
			continue
		var own: String = _norm_owner(str(d.get("owner", "enemy")))
		var cap: bool = bool(d.get("captain", false))
		var b: Dictionary = {"id": id, "name": str(d.get("name", id)), "name_cn": str(d.get("name_cn", "")), "pos": _v2(d.get("pos", [0, 0])),
			"radius": float(d.get("radius", 9.0)), "owner": own, "captain": cap, "captain_alive": cap,
			"progress": 1.0 if own == "player" else 0.0, "contested": false, "lose_t": 0.0,
			"was_player": own == "player", "seen": false, "miss": 0, "officers": [], "active": true,
			"build": d.get("build", {}) if d.get("build", {}) is Dictionary else {}, "build_p": 0.0,
			"lose_time": float(d.get("lose_time", LOSE_BASE_TIME)), "needs": str(d.get("capture_needs", "officer")), "warn_t0": -1.0, "enemy_since": -1.0, "att": false, "att_msg_t": -100.0, "calm_t": 0.0}
		_bases.append(b)
	for od in _officers.values():
		var cof: String = str((od as Dictionary).get("captain_of", ""))
		if cof != "":
			for b in _bases:
				if b["id"] == cof:
					(b["officers"] as Array).append(str((od as Dictionary).get("id", "")))
					b["captain"] = true
					b["captain_alive"] = true


func _build_areas(map: Dictionary) -> void:
	for b in _bases:
		_areas[b["id"]] = {"pos": b["pos"], "r": b["radius"]}
	var al: Variant = map.get("areas", [])
	if al is Array:
		for ad in (al as Array):
			if ad is Dictionary:
				_add_area(ad)
	elif al is Dictionary:
		for k in (al as Dictionary).keys():
			var v: Variant = (al as Dictionary)[k]
			if v is Dictionary:
				var dd: Dictionary = (v as Dictionary).duplicate()
				dd["id"] = str(k)
				_add_area(dd)
	var zl: Variant = map.get("zones", [])
	if zl is Array:
		for zd in (zl as Array):
			if zd is Dictionary:
				_add_area(zd, true)
	var lm: Variant = map.get("landmarks", [])
	if lm is Array:
		for ld in (lm as Array):
			if ld is Dictionary and (ld as Dictionary).has("id") and not _areas.has(str((ld as Dictionary)["id"])):
				_add_area(ld)


func _add_area(d: Dictionary, is_zone: bool = false) -> void:
	var id: String = str(d.get("id", ""))
	if id == "":
		return
	var r: float = 6.0
	if d.has("radius"):
		r = float(d["radius"])
	elif d.has("r"):
		r = float(d["r"])
	var a: Dictionary = {"pos": _v2(d.get("pos", d.get("center", [0, 0]))), "r": r}
	if d.has("circle") and d["circle"] is Array:
		var c: Array = d["circle"]
		a["pos"] = _v2(c)
		if c.size() >= 3:
			a["r"] = float(c[2])
	if d.has("poly") and d["poly"] is Array:
		var pl: Array = []
		var cx := 0.0
		var cz := 0.0
		for pt in (d["poly"] as Array):
			var v: Vector2 = _v2(pt)
			pl.append(v)
			cx += v.x
			cz += v.y
		if pl.size() >= 3:
			var cen: Vector2 = Vector2(cx / float(pl.size()), cz / float(pl.size()))
			var rr := 0.0
			for v2 in pl:
				rr = maxf(rr, cen.distance_to(v2))
			a["poly"] = pl
			a["pos"] = cen
			a["r"] = rr
	if is_zone:
		a["zone"] = true
		a["data"] = d
	_areas[id] = a


func _build_lose(list: Variant) -> void:
	var has_pd := false
	if list is Array:
		for ld in (list as Array):
			if not (ld is Dictionary):
				continue
			var d: Dictionary = ld
			var t: String = str(d.get("type", ""))
			var lf: String = str(d.get("from", ""))
			var lu: String = str(d.get("until", ""))
			if t == "player_dead":
				has_pd = true
				_lose.append({"type": t, "ids": [], "from": lf, "until": lu})
			elif t == "timer":
				if float(d.get("time", 0.0)) > 0.0:
					_timers.append({"deadline": float(d.get("time", 0.0)), "label": "lose", "id": "", "text": "", "text_cn": "",
						"show": true, "then": "lose", "from": lf, "until": lu})
			elif t == "ally_dead" or t == "base_lost" or t == "objective_failed":
				_lose.append({"type": t, "ids": _ids(d.get("target", "")), "from": lf, "until": lu, "warn": bool(d.get("warn", true)),
					"hold": float(d.get("hold", 0.0)), "grace": float(d.get("grace", 0.0))})
			elif t == "reserve_empty":
				_lose.append({"type": t, "ids": [], "from": lf, "until": lu})
			else:
				_warn("unknown lose type: " + t)
	if not has_pd:
		_lose.append({"type": "player_dead", "ids": [], "from": "", "until": ""})


func _check_data() -> void:
	var ids: Dictionary = {}
	for o in _obj:
		ids[o["id"]] = true
	var adds: bool = false
	for e in _ev:
		for a in (e["do"] as Array):
			if a is Dictionary and str((a as Dictionary).get("type", "")) == "objective_add":
				adds = true
	for o in _obj:
		for a in (o["after"] as Array):
			if not ids.has(a) and not adds:
				_warn("objective %s: after unknown objective %s" % [o["id"], a])
		var t: String = str(o["type"])
		if t == "capture" or t == "defend_base":
			for id in _ids(o["target"]):
				if _find_base(id).is_empty():
					_warn("objective %s: unknown base %s" % [o["id"], id])
		elif t == "burn":
			if _fnodes.is_empty():
				_warn("objective %s: burn without fire nodes" % o["id"])
		elif t == "reach":
			if not bool(_area(o["target"])["ok"]):
				_warn("objective %s: unknown area" % o["id"])
		elif t == "defeat":
			if not (o["target"] is String and o["target"] == "all_officers"):
				for id in _ids(o["target"]):
					if not _officers.has(id):
						_warn("objective %s: unknown officer %s" % [o["id"], id])


# =====================================================================
# objectives
# =====================================================================

func _add_objective(d: Dictionary) -> void:
	var id: String = str(d.get("id", "obj%d" % _obj.size()))
	for o in _obj:
		if o["id"] == id:
			return
	var o2: Dictionary = {"id": id, "text": _tk(str(d.get("text", ""))), "text_cn": _tk_cn(str(d.get("text_cn", ""))), "type": str(d.get("type", "kos")),
		"target": d.get("target", ""), "count": int(d.get("count", 0)), "time": float(d.get("time", 0.0)),
		"main": bool(d.get("main", true)), "after": _ids(d.get("after", [])), "data": d,
		"active": false, "done": false, "failed": false, "progress": 0.0, "have": 0, "label": "",
		"pos": null, "t0": 0.0, "done_t": -100.0, "d0": -1.0, "hold": 0.0, "kos0": 0, "acc": 0.0, "hint_r": 0.0,
		"wp": 0, "ord": "", "ord_wp": -1, "retries": 0, "retry_at": -1.0, "plant": 0.0, "ally_cur": "", "last_hp": -1.0}
	_obj.append(o2)


func _update_activation(silent: bool) -> void:
	for o in _obj:
		if bool(o["active"]) or bool(o["done"]):
			continue
		var ready: bool = true
		if str(o["type"]) != "protect":
			for a in (o["after"] as Array):
				if not _objective_done(str(a)):
					ready = false
					break
		if ready:
			_activate(o, silent)


func _objective_done(id: String) -> bool:
	for o in _obj:
		if o["id"] == id:
			return bool(o["done"])
	return false


func _activate(o: Dictionary, silent: bool) -> void:
	o["active"] = true
	o["t0"] = _now_t
	var t: String = str(o["type"])
	if t == "kos" and str((o["data"] as Dictionary).get("since", "")) == "active":
		o["kos0"] = kos
	if t == "escort":
		var info: Dictionary = _escort_info(o)
		if str(info["ally"]) != "":
			var cmd: Dictionary = {"type": "ally_order", "id": info["ally"],
				"order": "goto" if str(info["mode"]) == "lead" else "follow", "time": 0.0}
			if bool((info["area"] as Dictionary)["ok"]):
				cmd["pos"] = (info["area"] as Dictionary)["pos"]
			_cmds.append(cmd)
	if not silent:
		var ocn := str(o.get("text_cn", ""))
		_cmds.append({"type": "message", "text": "Objective: " + str(o["text"]), "text_cn": ("新目標：" + ocn) if ocn != "" else "", "kind": "info"})


func _tick_objectives(step: float) -> void:
	_read_player()
	if _first_tick:
		_first_tick = false
		if free_mode:
			var wls: Variant = (_camp.get("map", {}) as Dictionary).get("walls", [])
			if wls is Array:
				for wl in (wls as Array):          # no story event opens a gate in a free battle: every closed gate is opened at the start
					if wl is Dictionary and (wl as Dictionary).get("gates", null) is Array:
						for gt in ((wl as Dictionary)["gates"] as Array):
							if gt is Dictionary and not bool((gt as Dictionary).get("open", true)) and str((gt as Dictionary).get("id", "")) != "":
								_cmds.append({"type": "open_gate", "id": str((gt as Dictionary)["id"]), "open": true})
			for fid in _free_clear:
				_cmds.append({"type": "officer_set", "id": fid, "set": {"hp_floor": 0.0, "shield": false, "protect": false}})
			for lid in _free_late:
				_do_spawn_officer({"officer": lid})
		for oid in _officers.keys():
			var od0: Dictionary = _officers[oid]
			if str(od0.get("arrive", "start")) == "start":
				var ex0: Dictionary = _officer_extras(od0)
				if not ex0.is_empty():
					_cmds.append({"type": "officer_set", "id": oid, "set": ex0})
				_goal_order(str(oid), ex0)
	_scan_fighters()
	if state != "playing":
		return
	_poll_events()
	for o in _obj:
		if bool(o["active"]) and not bool(o["done"]) and not bool(o["failed"]):
			_eval_objective(o, step)
			_check_fallback(o)
		if state != "playing":
			return
	_tick_extras(step)
	if state != "playing":
		return
	_flush_pending()
	_update_activation(false)
	_check_lose()
	if state == "playing":
		_check_victory()
	if state == "playing":
		_refresh_objs()
		_read_morale()
		_refresh_timers()


## Timed fallback: an objective with `fallback_after` (s since it became active) completes by itself when the time is over, so that a
## mechanic that fails (an officer that does not walk, a stuck escort) never blocks the campaign. A `reach` that waits for an officer
## (`who`) has a default of REACH_WHO_FALLBACK.
func _check_fallback(o: Dictionary) -> void:
	if bool(o["done"]) or bool(o["failed"]):
		return
	var d: Dictionary = o["data"]
	var fb: float = float(d.get("fallback_after", 0.0))
	if fb <= 0.0 and str(o["type"]) == "reach" and str(d.get("who", "")) != "":
		fb = REACH_WHO_FALLBACK
	if fb > 0.0 and _now_t - float(o["t0"]) >= fb:
		fallbacks_used.append(str(o["id"]))
		_complete(o)


## `goal` of an officer (a base, area or officer id, or [x, z]) becomes a walking order: ally_order goto, until replaced.
func _goal_order(id: String, st: Dictionary) -> void:
	if not st.has("goal"):
		return
	var g: Variant = st["goal"]
	if (g is String and (str(g) == "" or str(g) == "none")) or not (g is String or g is Array):
		return
	var gp: Variant = _pos_of(g)
	if gp == null:
		_warn("officer %s: unknown goal %s" % [id, str(g)])
		return
	_cmds.append({"type": "ally_order", "id": id, "order": "goto", "pos": gp, "time": 0.0})


func _complete(o: Dictionary) -> void:
	o["done"] = true
	o["progress"] = 1.0
	o["done_t"] = _now_t
	var ocn := str(o.get("text_cn", ""))
	_cmds.append({"type": "message", "text": "Objective complete: " + str(o["text"]), "text_cn": ("目標達成：" + ocn) if ocn != "" else "", "kind": "good"})
	_pending.append({"kind": "objective", "info": {"id": o["id"]}})
	for sid in _shields.keys():
		if str(_shields[sid]) == str(o["id"]):
			_cmds.append({"type": "officer_set", "id": sid, "set": {"shield": false}})


func _fail(o: Dictionary, why: String) -> void:
	o["failed"] = true
	o["done_t"] = _now_t
	if bool(o["main"]) and state == "playing":
		_end(false, why)


func _flush_pending() -> void:
	var guard := 0
	while _pending.size() > 0 and guard < 32:
		guard += 1
		var p: Dictionary = _pending.pop_front()
		_fire_trigger(str(p["kind"]), p["info"])


func _eval_objective(o: Dictionary, step: float) -> void:
	var t: String = str(o["type"])
	if t == "defeat":
		_eval_defeat(o)
	elif t == "capture":
		_eval_capture(o)
	elif t == "reach":
		_eval_reach(o)
	elif t == "survive":
		_eval_survive(o, step)
	elif t == "protect":
		_eval_protect(o)
	elif t == "kos":
		_eval_kos(o)
	elif t == "escort":
		_eval_escort(o, step)
	elif t == "defend_base":
		_eval_defend(o, step)
	elif t == "burn":
		_eval_burn(o)
	else:
		if not bool(o.get("warned", false)):
			o["warned"] = true
			_warn("objective %s: unknown type %s" % [o["id"], t])


func _defeat_ids(o: Dictionary) -> Array:
	var tg: Variant = o["target"]
	if tg is String and (tg == "all_officers" or tg == "all"):
		var out: Array = []
		for id in _officers.keys():
			if _team_of(_officers[id]) == 1:
				out.append(id)
		return out
	return _ids(tg)


func _eval_defeat(o: Dictionary) -> void:
	var ids: Array = _defeat_ids(o)
	var need: int = int(o["count"])
	if need <= 0:
		need = ids.size()
	need = maxi(1, need)
	var have: int = 0
	for id in ids:
		if _dead.has(id):
			have += 1
	o["have"] = have
	o["progress"] = clampf(float(have) / float(need), 0.0, 1.0)
	o["label"] = ("%d/%d" % [have, need]) if need > 1 else ""
	o["pos"] = null
	for id in ids:
		if not _dead.has(id):
			var p: Variant = _officer_pos(id)
			if p != null:
				o["pos"] = p
				break
	if have >= need:
		_complete(o)


func _eval_capture(o: Dictionary) -> void:
	var ids: Array = _ids(o["target"])
	var need: int = int(o["count"])
	if need <= 0:
		need = ids.size()
	need = maxi(1, need)
	var have: int = 0
	var part: float = 0.0
	o["pos"] = null
	for id in ids:
		var b: Dictionary = _find_base(id)
		if b.is_empty():
			continue
		if str(b["owner"]) == "player":
			have += 1
		else:
			part = maxf(part, float(b["progress"]))
			if o["pos"] == null:
				o["pos"] = b["pos"]
	o["have"] = have
	o["progress"] = clampf((float(have) + part) / float(need), 0.0, 1.0)
	o["label"] = ("%d/%d" % [have, need]) if need > 1 else ""
	if have >= need:
		_complete(o)


func _eval_reach(o: Dictionary) -> void:
	var aid: String = str(o["target"]) if o["target"] is String else ""
	var d: Dictionary = o["data"]
	var who: String = str(d.get("who", ""))
	if aid != "" and _entered.has(aid) and who == "":
		_complete(o)
		return
	var ar: Dictionary = _area(o["target"])
	if not bool(ar["ok"]):
		return
	var actor: Variant = null
	if who == "":
		if _palive:
			actor = _ppos
	else:
		actor = _officer_pos(who)
	var true_pos: Vector2 = ar["pos"]
	o["pos"] = true_pos
	o["hint_r"] = 0.0
	if d.has("hint_radius"):
		var rv: float = float(d.get("reveal", 25.0))
		if not _hints.has(o["id"]):
			var ang: float = _rr(0.0, TAU)
			_hints[o["id"]] = true_pos + Vector2(sin(ang), cos(ang)) * _rr(0.0, 12.0)
		if actor == null or (actor as Vector2).distance_to(true_pos) > rv:
			o["pos"] = _hints[o["id"]]
			o["hint_r"] = float(d["hint_radius"])
	if actor != null and _inside(ar, actor as Vector2):
		_complete(o)


func _eval_survive(o: Dictionary, step: float) -> void:
	var tm: float = float(o["time"])
	var el: float = _now_t - float(o["t0"])
	var sd: Dictionary = o["data"]
	if sd.has("area"):
		var sar: Dictionary = _area(sd["area"])
		if bool(sar["ok"]):
			o["pos"] = sar["pos"]
			if _palive and _inside(sar, _ppos):
				o["acc"] = float(o["acc"]) + step
		el = float(o["acc"])
	o["progress"] = clampf(el / maxf(tm, 0.001), 0.0, 1.0)
	o["label"] = _fmt_time(maxf(0.0, tm - el))
	if el >= tm:
		_complete(o)


func _eval_protect(o: Dictionary) -> void:
	var ally: String = str(o["target"])
	if _dead.has(ally):
		_fail(o, "ally_dead")
		return
	o["pos"] = _officer_pos(ally)
	var tm: float = float(o["time"])
	if tm > 0.0:
		var el: float = _now_t - float(o["t0"])
		o["progress"] = clampf(el / tm, 0.0, 1.0)
		o["label"] = _fmt_time(maxf(0.0, tm - el))
		if el >= tm:
			_complete(o)
			return
	var af: Array = o["after"]
	if af.size() > 0:
		var all: bool = true
		for a in af:
			if not _objective_done(str(a)):
				all = false
				break
		if all:
			_complete(o)


func _eval_kos(o: Dictionary) -> void:
	var need: int = maxi(1, int(o["count"]))
	var have: int = maxi(0, kos - int(o["kos0"]))
	o["have"] = have
	o["progress"] = clampf(float(have) / float(need), 0.0, 1.0)
	o["label"] = "%d/%d" % [mini(have, need), need]
	if have >= need:
		_complete(o)


func _escort_info(o: Dictionary) -> Dictionary:
	var d: Dictionary = o["data"]
	var ally: String = ""
	var dest: Variant = null
	for key in ["to", "pos", "area", "goal", "dest"]:
		if d.has(key):
			dest = d[key]
			break
	if d.has("ally"):
		ally = str(d["ally"])
	elif d.has("escort"):
		ally = str(d["escort"])
	elif d.has("who"):
		ally = str(d["who"])
	var tg: Variant = d.get("target", "")
	if dest == null:
		dest = tg
	elif ally == "" and tg is String:
		ally = str(tg)
	var ar: Dictionary = _area(dest)
	if ally == "" and tg is String and not bool(ar["ok"]):
		ally = str(tg)
	if str(o.get("ally_cur", "")) != "":
		ally = str(o["ally_cur"])
	return {"ally": ally, "area": ar, "mode": str(d.get("mode", "follow"))}


func _eval_escort(o: Dictionary, step: float) -> void:
	var info: Dictionary = _escort_info(o)
	var ally: String = str(info["ally"])
	var ar: Dictionary = info["area"]
	if ally == "" or not bool(ar["ok"]):
		return
	var ed: Dictionary = o["data"]
	if _dead.has(ally):
		var rty: Variant = ed.get("retry", null)
		if rty is Dictionary and int(o["retries"]) < int((rty as Dictionary).get("times", 2)):
			if float(o["retry_at"]) < 0.0:
				o["retry_at"] = _now_t + float((rty as Dictionary).get("after", 20.0))
				_morale_delta(0, float((rty as Dictionary).get("morale", -0.05)))      # the escorted ally fell: the player side loses heart
			elif _now_t >= float(o["retry_at"]):
				var nid: String = str((rty as Dictionary).get("officer", ""))
				_do_spawn_officer({"officer": nid})
				o["ally_cur"] = nid
				o["retries"] = int(o["retries"]) + 1
				o["retry_at"] = -1.0
				o["wp"] = 0
				o["ord"] = ""
				o["plant"] = 0.0
			return
		_fail(o, "ally_dead")
		return
	o["pos"] = ar["pos"]
	var p: Variant = _officer_pos(ally)
	if p == null or not _foff.has(ally):
		return
	var r: float = float(ed.get("radius", ar["r"]))
	var dist: float = (p as Vector2).distance_to(ar["pos"] as Vector2)
	if ed.get("route", null) is Array and (ed["route"] as Array).size() > 0:
		_escort_route(o, ally, p as Vector2, ar, dist, r, step)
		return
	if float(o["d0"]) < 0.0:
		o["d0"] = maxf(dist, r + 1.0)
	o["progress"] = clampf(1.0 - (dist - r) / maxf(float(o["d0"]) - r, 1.0), 0.0, 1.0)
	if dist <= r:
		_complete(o)


func _escort_route(o: Dictionary, ally: String, apos: Vector2, ar: Dictionary, dist: float, r: float, step: float) -> void:
	var d: Dictionary = o["data"]
	var route: Array = d["route"]
	var wp: int = int(o["wp"])
	while wp < route.size() and apos.distance_to(_v2(route[wp])) <= 3.0:
		wp += 1
	o["wp"] = wp
	var hold: bool = false
	if _palive and apos.distance_to(_ppos) > float(d.get("wait_player", 35.0)):
		hold = true
	if int(_sim.count_in_circle(1, apos, float(d.get("stop_enemy", 7.0)))) > 0:
		hold = true
	var tgt: Vector2 = ar["pos"]
	if wp < route.size():
		tgt = _v2(route[wp])
	var want: String = "hold" if hold else "goto"
	if want != str(o["ord"]) or wp != int(o["ord_wp"]):
		o["ord"] = want
		o["ord_wp"] = wp
		_cmds.append({"type": "ally_order", "id": ally, "order": want, "pos": apos if hold else tgt, "time": 0.0})
	var total: float = float(route.size() + 1)
	o["progress"] = clampf(float(wp) / total, 0.0, 0.99)
	if wp >= route.size() and dist <= r:
		var fa: Variant = _fighter_of(ally)
		var hp_now: float = float(fa.hp) if fa != null else 0.0
		if float(o["last_hp"]) >= 0.0 and hp_now < float(o["last_hp"]) - 0.01:
			o["plant"] = 0.0
		o["last_hp"] = hp_now
		o["plant"] = float(o["plant"]) + step
		if float(o["plant"]) >= float(d.get("plant", 0.0)):
			_complete(o)


func _fighter_of(id: String) -> Variant:
	if _foff.has(id):
		return _foff[id]
	return null


func _eval_defend(o: Dictionary, step: float) -> void:
	var b: Dictionary = _find_base(str(o["target"]) if o["target"] is String else "")
	if b.is_empty():
		return
	o["pos"] = b["pos"]
	var tm: float = float(o["time"])
	if str(b["owner"]) == "player":
		o["hold"] = float(o["hold"]) + step
	else:
		o["hold"] = 0.0
	var hold: float = float(o["hold"])
	o["progress"] = clampf(hold / maxf(tm, 0.001), 0.0, 1.0)
	o["label"] = _fmt_time(maxf(0.0, tm - hold))
	if hold >= tm:
		_complete(o)


func _is_constraint(o: Dictionary) -> bool:
	if str(o["type"]) != "protect":
		return false
	return float(o["time"]) <= 0.0 and (o["after"] as Array).size() == 0


func _check_victory() -> void:
	var has_real := false
	for o in _obj:
		if not bool(o["main"]):
			continue
		if _is_constraint(o):
			continue
		has_real = true
		if not bool(o["done"]):
			return
	if not has_real:
		return
	for o in _obj:
		if bool(o["main"]) and _is_constraint(o) and bool(o["active"]) and not bool(o["failed"]):
			o["done"] = true
			o["progress"] = 1.0
	if _delayed.size() > 0:
		if _vic_t0 < 0.0:
			_vic_t0 = _now_t
		if _now_t - _vic_t0 < 40.0:
			return
	_end(true, "objectives")


func _officer_pos(id: String) -> Variant:
	if _foff.has(id):
		var f = _foff[id]
		return f.pos2()
	if _dead.has(id):
		return null
	if _officers.has(id) and (_spawned_ids.has(id) or str((_officers[id] as Dictionary).get("arrive", "start")) == "start"):
		var d: Dictionary = _officers[id]
		if d.has("pos"):
			return _v2(d["pos"])
	return null


func _fmt_time(sec: float) -> String:
	var s: int = int(ceil(sec))
	return "%d:%02d" % [floori(float(s) / 60.0), s % 60]


func _refresh_hud() -> void:
	_refresh_objs()
	_refresh_bases()
	_read_morale()
	_refresh_timers()


func _refresh_objs() -> void:
	var out: Array = []
	for o in _obj:
		out.append({"id": o["id"], "text": o["text"], "done": o["done"], "main": o["main"],
			"progress": o["progress"], "count": o["count"], "active": o["active"], "failed": o["failed"],
			"label": o["label"], "pos": o["pos"], "have": o["have"], "hint_radius": o["hint_r"]})
	objectives = out


func _refresh_bases() -> void:
	var bs: Array = []
	for b in _bases:
		bs.append({"id": b["id"], "name": b["name"], "pos": b["pos"], "radius": b["radius"], "owner": b["owner"],
			"progress": b["progress"], "captain_alive": b["captain_alive"], "capture": _capture_of(b),
			"contested": b["contested"], "active": b["active"], "build": b["build_p"]})
	bases = bs


func _capture_of(b: Dictionary) -> float:
	if str(b["owner"]) == "player":
		return 1.0
	return float(b["progress"])


func _refresh_timers() -> void:
	var best := -1.0
	var kind := ""
	for t in _timers:
		var left: float = maxf(0.0, float(t["deadline"]) - _now_t)
		if best < 0.0 or left < best:
			best = left
			kind = "lose"
	for o in _obj:
		if not bool(o["active"]) or bool(o["done"]) or bool(o["failed"]):
			continue
		var ot: String = str(o["type"])
		if ot == "survive":
			var left2: float = maxf(0.0, float(o["time"]) - (_now_t - float(o["t0"])))
			if best < 0.0 or left2 < best:
				best = left2
				kind = "survive"
		elif ot == "defend_base":
			var left3: float = maxf(0.0, float(o["time"]) - float(o["hold"]))
			if best < 0.0 or left3 < best:
				best = left3
				kind = "defend"
	time_left = best
	time_kind = kind


# =====================================================================
# world reading
# =====================================================================

func _read_player() -> void:
	var p = _battle.player
	if p == null:
		_palive = false
		return
	_palive = bool(p.alive())
	_ppos = p.pos2()
	var hm: float = maxf(1.0, float(p.hp_max))
	_hp_ratio = clampf(float(p.hp) / hm, 0.0, 1.0)
	_hp_max = hm
	if _hurt:
		if _hp_ratio > 0.55:
			_hurt = false
	elif _hp_ratio < 0.4:
		_hurt = true


func _scan_fighters() -> void:
	_foff.clear()
	for f in _battle.fighters:
		if f == null or not is_instance_valid(f):
			continue
		var id: String = str(f.officer_id)
		if id == "" or bool(f.player):
			continue
		if f.alive():
			_foff[id] = f
			_officer_lines(id, f)
		elif not _dead.has(id):
			_officer_down(id, int(f.team), bool(_opt(f, "boss", false)))


func _officer_lines(id: String, f) -> void:
	if not _officers.has(id):
		return
	var lines: Variant = (_officers[id] as Dictionary).get("lines", null)
	if not (lines is Dictionary):
		return
	if _now_t - _last_say_t < 4.0:
		return
	var key := ""
	var ld: Dictionary = lines
	if not _said.has(id + ":taunt") and ld.has("taunt") and _palive and _ppos.distance_to(f.pos2()) < 22.0:
		key = "taunt"
	elif not _said.has(id + ":low") and ld.has("low") and float(f.hp) < 0.3 * maxf(1.0, float(f.hp_max)):
		key = "low"
	if key != "":
		_said[id + ":" + key] = true
		_last_say_t = _now_t
		var lcn_d: Dictionary = (_officers[id] as Dictionary).get("lines_cn", {}) if _officers.has(id) and (_officers[id] as Dictionary).get("lines_cn", null) is Dictionary else {}
		_say_line(id, str(ld[key]), 3.5, str(lcn_d.get(key, "")))


func _say_line(id: String, text: String, time: float, text_cn := "") -> void:
	if text == "":
		return
	_cmds.append({"type": "say", "speaker": _speaker(id), "text": _tk(text), "text_cn": _tk_cn(text_cn), "time": time})


func _speaker(sp: Variant) -> Dictionary:
	if sp is Dictionary:
		var d: Dictionary = (sp as Dictionary).duplicate()
		for k in ["name", "name_cn", "hero"]:
			if not d.has(k):
				d[k] = ""
		if not d.has("team"):
			d["team"] = 1
		return d
	var id: String = str(sp)
	if id == "player" or _skipped.has(id):
		return _player_speaker()
	if _officers.has(id):
		var od: Dictionary = _officers[id]
		var g: Dictionary = {}
		if od.get("generic", null) is Dictionary:
			g = od["generic"]
		var hero: String = str(od.get("hero", "")) if od.get("hero", null) != null else ""
		var nm: String = str(g.get("name", ""))
		if nm == "":
			nm = str(od.get("name", ""))
		return {"id": id, "name": nm, "name_cn": str(g.get("name_cn", "")), "hero": hero, "team": _team_of(od)}
	var is_id: bool = id != "" and id == id.to_lower() and not id.contains(" ")
	return {"id": id, "name": id, "name_cn": "", "hero": id if is_id else "", "team": 1}


func _player_hero_id() -> String:
	return str(_opt(_battle.player, "hero_id", ""))


## Texts of a campaign may contain {player} (name of the chosen hero) and {courtesy} (his courtesy name, Zilong for Zhao Yun; the name when
## the hero has none). Static, so that ui can fill intro, outro and briefing texts: Director.fill_text(text, hero_data).
static func fill_text(text: String, hero_data: Dictionary) -> String:
	if not text.contains("{"):
		return text
	var nm: String = str(hero_data.get("name", ""))
	var cy: String = str(hero_data.get("courtesy", ""))
	if cy == "":
		cy = nm
	return text.replace("{player}", nm).replace("{courtesy}", cy)


## Chinese text token fill: replaces {player} with Chinese name and {courtesy} with Chinese courtesy name when available.
static func fill_text_cn(text: String, hero_data: Dictionary) -> String:
	if not text.contains("{"):
		return text
	var nm: String = str(hero_data.get("name_cn", ""))
	if nm == "":
		nm = str(hero_data.get("name", ""))
	var cy: String = str(hero_data.get("courtesy_cn", ""))
	if cy == "":
		cy = nm
	return text.replace("{player}", nm).replace("{courtesy}", cy)


func _tk_cn(text: String) -> String:
	if not text.contains("{"):
		return text
	if not _tok_ready:
		_tok_ready = true
		var hid := _player_hero_id()
		if hid != "":
			_tok_hero = GameData.hero(hid)
	return fill_text_cn(text, _tok_hero)


func _tk(text: String) -> String:
	if not text.contains("{"):
		return text
	if not _tok_ready:
		_tok_ready = true
		var pd: Variant = _opt(_battle.player, "data", null)
		_tok_hero = (pd as Dictionary) if pd is Dictionary else {}
	return fill_text(text, _tok_hero)


func _fill_lines(lines: Variant) -> Variant:
	if not (lines is Dictionary):
		return lines
	var out: Dictionary = {}
	for k in (lines as Dictionary).keys():
		var v: Variant = (lines as Dictionary)[k]
		out[k] = _tk(str(v)) if v is String else v
	return out


func _player_speaker() -> Dictionary:
	var nm := ""
	var cn := ""
	var pd: Variant = _opt(_battle.player, "data", null)
	if pd is Dictionary:
		nm = str((pd as Dictionary).get("name", ""))
		cn = str((pd as Dictionary).get("name_cn", ""))
	return {"id": "player", "name": nm, "name_cn": cn, "hero": _player_hero_id(), "team": 0}


func _read_morale() -> void:
	var m0: float = float(_sim.morale[0])
	var m1: float = float(_sim.morale[1])
	morale = [m0, m1]


func _morale_delta(team: int, delta: float) -> void:
	if delta == 0.0:
		return
	_sim.notify("morale", {"team": team, "delta": delta})
	if delta < 0.0:
		_m_loss_t[team] = _now_t


func _morale_band(m: float, cur: String) -> String:
	if cur == "rout":
		if m >= 0.35:
			return "normal"
		return "rout"
	if m < ROUT:
		return "rout"
	if cur == "bold":
		if m < 0.7:
			return "normal"
		return "bold"
	if m > BOLD:
		return "bold"
	return "normal"


func _add_kills(n: int) -> void:
	for i in range(maxi(0, n)):
		_ko_times.append(_now_t)
	kos += maxi(0, n)


# =====================================================================
# officers
# =====================================================================

func _officer_down(id: String, team: int, boss_hint: bool) -> void:
	if id == "" or _dead.has(id) or state != "playing":
		return
	_dead[id] = true
	var d: Dictionary = {}
	if _officers.has(id):
		d = _officers[id]
	else:
		d = {"id": id, "team": "enemy" if team == 1 else "player"}
		_officers[id] = d
	var tm: int = _team_of(d)
	if team >= 0 and team <= 1:
		tm = team
	if tm == 1:
		_officers_down += 1
		if _st_cfg and _st_on:
			var oseen: bool = int(_sim.count_in_circle(1, _ppos, _st_num("seen_radius", 14.0))) >= 2
			_stealth_add(_st_num("officer_seen", 18.0) if oseen else _st_num("officer", 6.0))
	var boss: bool = boss_hint or bool(d.get("boss", false))
	var big: float = 0.3 if boss else 0.08
	_morale_delta(tm, -big)
	_morale_delta(1 - tm, big * 0.3)
	var lines: Variant = d.get("lines", null)
	if lines is Dictionary and (lines as Dictionary).has("defeat"):
		var lcn_d: Dictionary = d.get("lines_cn", {}) if d.get("lines_cn", null) is Dictionary else {}
		_say_line(id, str((lines as Dictionary)["defeat"]), 3.5, str(lcn_d.get("defeat", "")))
	_fire_trigger("officer_dead", {"id": id, "team": tm})
	_check_lose()


# =====================================================================
# bases
# =====================================================================

func _find_base(id: String) -> Dictionary:
	for b in _bases:
		if b["id"] == id:
			return b
	return {}


func _compute_base_gate() -> void:
	for o in _obj:
		var ot: String = str(o["type"])
		if ot == "capture" or ot == "defend_base":
			for bid in _ids(o["target"]):
				if not _base_gate.has(bid):
					_base_gate[bid] = []
				(_base_gate[bid] as Array).append(str(o["id"]))


func _base_active(b: Dictionary) -> bool:
	var bid: String = str(b["id"])
	if not _base_gate.has(bid):
		return true
	for oid in (_base_gate[bid] as Array):
		for o in _obj:
			if o["id"] == oid and (bool(o["active"]) or bool(o["done"])):
				return true
	return false


func _tick_build(b: Dictionary, step: float, ps: int, es: int, pin: bool) -> bool:
	var bd: Dictionary = b["build"]
	var nominal: float = maxf(1.0, float(bd.get("workers", 6)))
	var minw: float = float(bd.get("min_workers", 3))
	var rate: float = 0.0
	if float(ps) >= minw:
		rate = minf(1.0, float(ps) / nominal)
	elif pin:
		rate = float(bd.get("solo", 0.3))
	if pin:
		rate *= 1.0 + float(bd.get("player_bonus", 0.5))
	if es > ps:
		rate = 0.0
	var tm: float = maxf(1.0, float(bd.get("time", 30.0)))
	var bp: float = clampf(float(b["build_p"]) + rate * step / tm, 0.0, 1.0)
	b["build_p"] = bp
	b["progress"] = bp
	b["contested"] = rate <= 0.0 and (ps > 0 or pin)
	if bp >= 1.0:
		_set_base_owner(b, "player")
		var wall: String = str(bd.get("wall", ""))
		if wall != "":
			_cmds.append({"type": "raise_wall", "id": wall, "time": 2.5})
		return true
	return false


func _push_bases() -> void:
	var arr: Array = []
	for b in _bases:
		arr.append({"id": b["id"], "pos": b["pos"], "radius": b["radius"], "owner": _owner_int(str(b["owner"]))})
	_sim.set_bases(arr)


func _tick_bases(step: float) -> void:
	_read_player()
	var changed := false
	for b in _bases:
		var pos: Vector2 = b["pos"]
		var r: float = float(b["radius"])
		var own: String = str(b["owner"])
		b["active"] = _base_active(b)
		if not bool(b["active"]):
			continue
		var ps: int = int(_sim.count_in_circle(0, pos, r))
		var es: int = int(_sim.count_in_circle(1, pos, r))
		var pin: bool = _palive and _ppos.distance_to(pos) <= r
		if own != "player":
			if not (b["build"] as Dictionary).is_empty():
				if _tick_build(b, step, ps, es, pin):
					changed = true
				if state != "playing":
					return
				continue
			_update_captain(b)
			var free_of_captain: bool = not bool(b["captain_alive"])
			var lead: bool = pin or str(b.get("needs", "officer")) == "soldiers" or _ally_officer_inside(pos, r)
			var can: bool = free_of_captain and lead and (ps >= 3 or es <= 2)
			var prog: float = float(b["progress"])
			if can:
				prog += step / CAPTURE_TIME
			else:
				prog -= step / CAPTURE_TIME
			prog = clampf(prog, 0.0, 1.0)
			b["progress"] = prog
			b["contested"] = (ps >= 3 or pin) and not can
			if prog >= 1.0:
				_set_base_owner(b, "player")
				changed = true
		else:
			var side: int = ps + (3 if pin else 0)
			var lt: float = float(b["lose_t"])
			if es > side and es >= 1:
				lt += step
				if float(b["warn_t0"]) < 0.0:
					b["warn_t0"] = _now_t
				b["calm_t"] = 0.0
			else:
				lt = maxf(0.0, lt - step)
				if lt <= 0.0:
					b["calm_t"] = float(b["calm_t"]) + step
					if float(b["calm_t"]) >= 30.0:
						b["warn_t0"] = -1.0      # a new attack starts a new first warning
			b["lose_t"] = lt
			b["contested"] = lt > 0.0
			b["att"] = lt > 0.0
			if lt > 0.0 and _now_t - float(b["att_msg_t"]) >= 25.0 and _base_warns(b):
				b["att_msg_t"] = _now_t
				var bcn := str(b.get("name_cn", ""))
				_cmds.append({"type": "message", "text": str(b["name"]) + " is under attack!", "text_cn": (bcn if bcn != "" else str(b["name"])) + " 正在遭受攻擊！", "kind": "warn"})
			if lt >= float(b["lose_time"]):
				_set_base_owner(b, "enemy")
				changed = true
		if state != "playing":
			return
	if changed:
		_push_bases()
	_refresh_bases()


## True when a base_lost lose entry that watches this base wants the warning message (warn, default true).
## Seconds until the defeat of a base_lost rule when this base is in enemy hands (hold / grace running), else -1.
func _lost_left(b: Dictionary) -> float:
	if not bool(b["was_player"]) or str(b["owner"]) != "enemy" or float(b["enemy_since"]) < 0.0:
		return -1.0
	for l in _lose:
		if str(l["type"]) == "base_lost" and ((l["ids"] as Array).size() == 0 or _id_match(l["ids"], str(b["id"]))):
			var a: float = float(l["hold"]) - (_now_t - float(b["enemy_since"]))
			var g: float = 0.0
			if float(b["warn_t0"]) >= 0.0:
				g = float(l["grace"]) - (_now_t - float(b["warn_t0"]))
			return maxf(0.0, maxf(a, g))
	return -1.0


## A live officer of the player side (not the player) stands inside the circle.
func _ally_officer_inside(pos: Vector2, r: float) -> bool:
	for id in _foff.keys():
		var f = _foff[id]
		if int(f.team) == 0 and f.pos2().distance_to(pos) <= r:
			return true
	return false


func _base_warns(b: Dictionary) -> bool:
	for l in _lose:
		if str(l["type"]) == "base_lost" and bool(l["warn"]) and ((l["ids"] as Array).size() == 0 or _id_match(l["ids"], str(b["id"]))):
			return true
	return false


func _update_captain(b: Dictionary) -> void:
	if not bool(b["captain"]) or not bool(b["captain_alive"]):
		return
	var offs: Array = b["officers"]
	if offs.size() > 0:
		var any := false
		for id in offs:
			if not _dead.has(id):
				any = true
		b["captain_alive"] = any
		return
	var team: int = 1
	var n: int = int(_sim.count_in_circle(team, b["pos"], float(b["radius"]) * CAPTAIN_SCAN, K_CAPTAIN))
	if n > 0:
		b["seen"] = true
		b["miss"] = 0
		return
	b["miss"] = int(b["miss"]) + 1
	if bool(b["seen"]):
		if int(b["miss"]) >= 3:
			b["captain_alive"] = false
	elif _now_t >= 5.0:
		b["captain_alive"] = false


func _set_base_owner(b: Dictionary, new_owner: String) -> void:
	b["owner"] = new_owner
	b["lose_t"] = 0.0
	b["contested"] = false
	b["att"] = false
	b["miss"] = 0
	b["enemy_since"] = _now_t if new_owner == "enemy" else -1.0
	if new_owner == "player":
		b["warn_t0"] = -1.0
	var id: String = str(b["id"])
	if new_owner == "player":
		b["progress"] = 1.0
		b["was_player"] = true
		b["captain_alive"] = false
		_sim.notify("base_captured", {"id": id, "team": 0})
		_morale_delta(1, -0.12)
		_morale_delta(0, 0.05)
		var bcn_cap := str(b.get("name_cn", ""))
		_cmds.append({"type": "message", "text": str(b["name"]) + " captured", "text_cn": "已奪取 " + (bcn_cap if bcn_cap != "" else str(b["name"])), "kind": "good"})
		_push_bases()
		_fire_trigger("base_captured", {"id": id, "team": 0})
	else:
		b["progress"] = 0.0
		_sim.notify("base_captured", {"id": id, "team": 1})
		_morale_delta(0, -0.12)
		_morale_delta(1, 0.05)
		var bcn_fall := str(b.get("name_cn", ""))
		_cmds.append({"type": "message", "text": str(b["name"]) + " has fallen", "text_cn": (bcn_fall if bcn_fall != "" else str(b["name"])) + " 已失守！", "kind": "bad"})
		_push_bases()
		_fire_trigger("base_captured", {"id": id, "team": 1})
		_check_lose()


# =====================================================================
# lose and end
# =====================================================================

func _check_lose() -> void:
	if state != "playing":
		return
	if not _palive:
		_end(false, "player_dead")
		return
	for l in _lose:
		if not _lose_active(l):
			continue
		var t: String = str(l["type"])
		if t == "reserve_empty":
			if _res_on and _res_n <= 0 and int(_sim.count(0)) <= 0:
				_end(false, "reserve_empty")
				return
		elif t == "objective_failed":
			for o in _obj:
				if bool(o["failed"]) and (( l["ids"] as Array).size() == 0 or _id_match(l["ids"], str(o["id"]))):
					_end(false, "objective_failed")
					return
		if t == "ally_dead":
			for id in (l["ids"] as Array):
				if _dead.has(id):
					_end(false, "ally_dead")
					return
		elif t == "base_lost":
			for b in _bases:
				var any_base: bool = (l["ids"] as Array).size() == 0
				if bool(b["was_player"]) and str(b["owner"]) == "enemy" and (any_base or _id_match(l["ids"], str(b["id"]))):
					var held: bool = float(b["enemy_since"]) < 0.0 or _now_t - float(b["enemy_since"]) >= float(l["hold"])
					var graced: bool = float(b["warn_t0"]) < 0.0 or _now_t - float(b["warn_t0"]) >= float(l["grace"])
					if held and graced:
						_end(false, "base_lost")
						return
	for o in _obj:
		var ot: String = str(o["type"])
		if ot == "escort" and (o["data"] as Dictionary).get("retry", null) is Dictionary:
			if int(o["retries"]) < int(((o["data"] as Dictionary)["retry"] as Dictionary).get("times", 2)):
				continue
		if bool(o["main"]) and not bool(o["done"]) and bool(o["active"]) and (ot == "protect" or ot == "escort"):
			var ally: String = str(o["target"]) if ot == "protect" else str(_escort_info(o)["ally"])
			if ally != "" and _dead.has(ally):
				_end(false, "ally_dead")
				return
	var expired: Array = []
	for tm in _timers:
		if _lose_active(tm) and _now_t >= float(tm["deadline"]):
			expired.append(tm)
	for tm in expired:
		if str(tm["then"]) == "lose":
			_end(false, "timer")
			return
		_timers.erase(tm)
		_run_event_id(str(tm["then"]))


func _lose_active(l: Dictionary) -> bool:
	var f: String = str(l.get("from", ""))
	var u: String = str(l.get("until", ""))
	if f != "" and not _objective_done(f):
		return false
	if u != "" and _objective_done(u):
		return false
	return true


func _run_event_id(id: String) -> void:
	for e in _ev:
		if str(e["id"]) == id:
			_run_event(e)
			return


func _end(victory: bool, why: String) -> void:
	if state != "playing":
		return
	state = "victory" if victory else "defeat"
	reason = why
	_cmds.append({"type": "music", "track": "victory" if victory else "defeat"})
	_cmds.append({"type": "message", "text": "Victory!" if victory else "Defeat", "text_cn": "勝利！" if victory else "敗北", "kind": "good" if victory else "bad"})
	_cmds.append({"type": "intensity", "value": 0.0})
	intensity = 0.0
	_sim.set_pressure(0.0)
	if victory:
		_sim.order_team(1, "retreat", {})
	_refresh_hud()


# =====================================================================
# events
# =====================================================================

func _add_event(d: Dictionary) -> void:
	var w: Variant = d.get("when", {})
	var wd: Dictionary = w if w is Dictionary else {}
	var acts: Variant = d.get("do", [])
	var e: Dictionary = {"id": str(d.get("id", "ev%d" % _ev.size())), "when": wd, "once": bool(d.get("once", true)),
		"do": acts if acts is Array else [], "fired": false, "count": 0, "next_t": 0.0, "inside": false, "above": true}
	if str(wd.get("type", "")) == "time":
		e["next_t"] = float(wd.get("t", wd.get("time", 0.0)))
	_ev.append(e)


func _fire_trigger(kind: String, info: Dictionary) -> void:
	for e in _ev:
		if bool(e["once"]) and bool(e["fired"]):
			continue
		var w: Dictionary = e["when"]
		if str(w.get("type", "")) != kind:
			continue
		if _when_matches(w, kind, info):
			_run_event(e)


func _wid_match(w: Dictionary, id: String) -> bool:
	if w.has("id_prefix"):
		return id.begins_with(str(w["id_prefix"]))
	return _id_match(w.get("id", null), id)


func _cond_ok(c: Variant) -> bool:
	if c == null:
		return true
	var items: Array = []
	if c is String:
		items.append(c)
	elif c is Array:
		items = c
	for it in items:
		var s: String = str(it).strip_edges()
		var neg := false
		if s.begins_with("!"):
			neg = true
			s = s.substr(1)
		var parts: PackedStringArray = s.split(".")
		var ok := false
		if parts.size() == 2:
			var oid: String = parts[0]
			var st: String = parts[1]
			for o in _obj:
				if o["id"] == oid:
					if st == "done":
						ok = bool(o["done"])
					elif st == "failed":
						ok = bool(o["failed"])
					elif st == "active" or st == "open":
						ok = bool(o["active"]) and not bool(o["done"])
		if ok == neg:
			return false
	return true


func _when_matches(w: Dictionary, kind: String, info: Dictionary) -> bool:
	if not _cond_ok(w.get("cond", null)):
		return false
	if kind == "objective":
		if w.has("progress"):
			return false
		return _wid_match(w, str(info.get("id", "")))
	if kind == "officer_dead":
		if w.has("team") and int(w["team"]) != int(info.get("team", 1)):
			return false
		return _wid_match(w, str(info.get("id", "")))
	if kind == "base_captured":
		if int(w.get("team", 0)) != int(info.get("team", 0)):
			return false
		return _wid_match(w, str(info.get("id", "")))
	if kind == "enter":
		return w.has("area") and str(w["area"]) == str(info.get("area", ""))
	if kind == "fire":
		if w.has("state") and str(w["state"]) != str(info.get("state", "burning")):
			return false
		if not w.has("state") and str(info.get("state", "burning")) != "burning":
			return false
		return _wid_match(w, str(info.get("id", "")))
	if kind == "duel_end":
		return not w.has("result") or str(w["result"]) == "*" or str(w["result"]) == str(info.get("result", ""))
	if kind == "buff_end":
		return not w.has("name") or str(w["name"]) == str(info.get("name", ""))
	return false


func _poll_events() -> void:
	for e in _ev:
		var once: bool = bool(e["once"])
		if once and bool(e["fired"]):
			continue
		var w: Dictionary = e["when"]
		var wt: String = str(w.get("type", ""))
		if w.has("cond") and not _cond_ok(w["cond"]):
			continue
		if wt == "start":
			if not bool(e["fired"]):
				_run_event(e)
		elif wt == "time":
			if _now_t >= float(e["next_t"]):
				_run_event(e)
				if not once:
					var period: float = float(w.get("every", w.get("t", w.get("time", 1.0))))
					e["next_t"] = float(e["next_t"]) + maxf(1.0, period)
		elif wt == "kos":
			var need: int = maxi(1, int(w.get("count", 1)))
			if kos >= need * (int(e["count"]) + 1):
				_run_event(e)
		elif wt == "enter":
			var ar: Dictionary = _enter_area(w)
			if bool(ar["ok"]):
				var inside: bool = false
				var who: String = str(w.get("who", ""))
				if who == "":
					inside = _palive and _inside(ar, _ppos)
				else:
					var wp: Variant = _officer_pos(who)
					inside = wp != null and _inside(ar, wp as Vector2)
				if inside and not bool(e["inside"]):
					_run_event(e)
				e["inside"] = inside
		elif wt == "objective" and w.has("progress"):
			var need_p: int = int(w.get("progress", 1))
			var reached := false
			for o in _obj:
				if _wid_match(w, str(o["id"])) and int(o["have"]) >= need_p:
					reached = true
					break
			if reached:
				if bool(e["above"]):
					e["above"] = false
					_run_event(e)
			else:
				e["above"] = true
		elif wt == "alert_above":
			if _alert > float(w.get("value", 60.0)):
				if bool(e["above"]):
					e["above"] = false
					_run_event(e)
			else:
				e["above"] = true
		elif wt == "hp_below":
			var ratio: float = float(w.get("ratio", 0.5))
			var cur: float = _hp_of(str(w.get("target", "player")))
			if cur < 0.0:
				continue
			if cur < ratio:
				if bool(e["above"]):
					e["above"] = false
					_run_event(e)
			else:
				e["above"] = true


func _inside(ar: Dictionary, p: Vector2) -> bool:
	if ar.has("poly"):
		return _in_poly(p, ar["poly"] as Array)
	return p.distance_to(ar["pos"] as Vector2) <= float(ar["r"])


func _in_poly(p: Vector2, poly: Array) -> bool:
	var n: int = poly.size()
	var inside_p := false
	var j: int = n - 1
	for i in range(n):
		var a: Vector2 = poly[i]
		var b: Vector2 = poly[j]
		if (a.y > p.y) != (b.y > p.y):
			var xcross: float = (b.x - a.x) * (p.y - a.y) / (b.y - a.y) + a.x
			if p.x < xcross:
				inside_p = not inside_p
		j = i
	return inside_p


func zone_at(p: Vector2) -> String:
	for id in _areas.keys():
		var ar: Dictionary = _areas[id]
		if ar.has("zone") and _inside(ar, p):
			return str(id)
	return ""


func _enter_area(w: Dictionary) -> Dictionary:
	if w.has("area"):
		return _area(w["area"])
	var r: float = float(w.get("radius", w.get("r", 6.0)))
	if w.has("pos"):
		return {"ok": true, "pos": _v2(w["pos"]), "r": r}
	return {"ok": false, "pos": Vector2.ZERO, "r": 0.0}


func _hp_of(target: String) -> float:
	if target == "player" or target == "":
		return _hp_ratio if _palive else 0.0
	if _foff.has(target):
		var f = _foff[target]
		return clampf(float(f.hp) / maxf(1.0, float(f.hp_max)), 0.0, 1.0)
	return -1.0


func _run_event(e: Dictionary) -> void:
	e["fired"] = true
	e["count"] = int(e["count"]) + 1
	for a in (e["do"] as Array):
		if a is Dictionary:
			var dl: float = float((a as Dictionary).get("delay", 0.0))
			if dl > 0.0:
				_delayed.append({"t": _now_t + dl, "a": a})
			else:
				_do(a)


func _area(spec: Variant) -> Dictionary:
	var none: Dictionary = {"ok": false, "pos": Vector2.ZERO, "r": 0.0}
	if spec is Array:
		var arr: Array = spec
		if arr.size() >= 2:
			var r: float = float(arr[2]) if arr.size() >= 3 else 6.0
			return {"ok": true, "pos": _v2(arr), "r": r}
		return none
	if spec is Dictionary:
		var d: Dictionary = spec
		var rr: float = float(d.get("radius", d.get("r", 6.0)))
		return {"ok": d.has("pos"), "pos": _v2(d.get("pos", [0, 0])), "r": rr}
	if spec is String and _areas.has(spec):
		var a: Dictionary = _areas[spec]
		var out: Dictionary = {"ok": true, "pos": a["pos"], "r": a["r"]}
		if a.has("poly"):
			out["poly"] = a["poly"]
		return out
	return none


func _pos_of(v: Variant) -> Variant:
	if v is Array or v is Vector2:
		return _v2(v)
	if v is String:
		if _areas.has(v):
			return (_areas[v] as Dictionary)["pos"]
		var p: Variant = _officer_pos(str(v))
		if p != null:
			return p
	return null


# ---- do actions ----

func _do(a: Dictionary) -> void:
	var t: String = str(a.get("type", ""))
	if t == "say":
		if a.get("speaker", "") is String and str(a["speaker"]) == "hud":
			_cmds.append({"type": "message", "text": _tk(str(a.get("text", ""))), "text_cn": _tk_cn(str(a.get("text_cn", ""))), "kind": str(a.get("kind", "info"))})
		else:
			_cmds.append({"type": "say", "speaker": _speaker(a.get("speaker", "")), "text": _tk(str(a.get("text", ""))),
				"text_cn": _tk_cn(str(a.get("text_cn", ""))), "time": float(a.get("time", 4.0))})
	elif t == "message":
		_cmds.append({"type": "message", "text": _tk(str(a.get("text", ""))), "text_cn": _tk_cn(str(a.get("text_cn", ""))), "kind": str(a.get("kind", "info"))})
	elif t == "spawn_officer":
		_do_spawn_officer(a)
	elif t == "spawn_wave":
		_do_spawn_wave(a)
	elif t == "open_gate":
		var og: Dictionary = {"type": "open_gate", "id": str(a.get("id", a.get("gate", ""))),
			"open": bool(a.get("open", true)) and str(a.get("state", "open")) != "closed"}
		if a.has("style"):
			og["style"] = str(a["style"])
		if a.has("time"):
			og["time"] = float(a["time"])
		_cmds.append(og)
	elif t == "weather" or t == "light":
		_do_weather(a)
	elif t == "music":
		var mc: Dictionary = {"type": "music", "track": str(a.get("track", ""))}
		if a.has("intensity"):
			mc["intensity"] = float(a["intensity"])
		if a.has("fade"):
			mc["fade"] = float(a["fade"])
		_cmds.append(mc)
	elif t == "grant":
		_cmds.append({"type": "grant", "hp": float(a.get("hp", 0.0)), "gauge": float(a.get("gauge", 0.0))})
	elif t == "officer":
		var oset: Variant = a.get("set", {})
		if oset is Dictionary:
			_do_officer_set(str(a.get("id", "")), oset)
	elif t == "raise_wall":
		_cmds.append({"type": "raise_wall", "id": str(a.get("id", "")), "time": float(a.get("time", 2.5))})
	elif t == "objective_add":
		var ob: Variant = a.get("objective", a.get("objectives", null))
		if ob is Dictionary:
			_add_objective(ob)
		elif ob is Array:
			for x in (ob as Array):
				if x is Dictionary:
					_add_objective(x)
		_update_activation(false)
	elif t == "fire_attack":
		_do_fire_attack(a)
	elif t == "morale":
		if a.has("target"):
			_do_officer_set(str(a["target"]), {"waver": float(a.get("waver", 3.0))})
		elif a.has("squad") or a.has("group"):
			var msq: String = str(a.get("squad", a.get("group", "")))
			var md: float = float(a.get("delta", 0.0))
			if md < -1.0:
				md = md / 100.0     # old percent form (-100): the sim always gets 0..1 units
			if _sim.has_method("order_squad"):
				_sim.order_squad(msq, "abandon" if md <= -0.5 else "morale", {"delta": md})
		else:
			_morale_delta(int(a.get("team", 1)), float(a.get("delta", 0.0)))
	elif t == "camera":
		var cam: Dictionary = {"type": "camera", "time": float(a.get("time", 3.0))}
		var cpos: Variant = a.get("pos", a.get("at", null))
		var ctar: Variant = a.get("target", null)
		if cpos == null and ctar is Array:
			cpos = ctar
		if cpos != null:
			cam["pos"] = _v2(cpos)
		if a.has("focus"):
			cam["focus"] = str(a["focus"])
		elif ctar is String:
			cam["focus"] = str(ctar)
		if a.has("mode"):
			cam["mode"] = str(a["mode"])
		if a.has("lock_input"):
			cam["lock_input"] = bool(a["lock_input"])
		_cmds.append(cam)
	elif t == "retreat":
		_do_retreat(a)
	elif t == "carry":
		_do_carry(a)
	elif t == "buff":
		_do_buff(a)
	elif t == "duel":
		_do_duel(a)
	elif t == "reserve":
		_res_add(int(a.get("add", 0)))
	elif t == "stealth":
		_do_stealth(a)
	elif t == "alert":
		if a.has("set"):
			_alert = clampf(float(a["set"]), 0.0, 100.0)
			_st_update()
		else:
			_stealth_add(float(a.get("add", 0.0)))
	elif t == "timer":
		_do_timer(a)
	elif t == "order":
		var params: Dictionary = {}
		if a.has("pos"):
			params["pos"] = _v2(a["pos"])
		if a.has("base"):
			params["base"] = str(a["base"])
		if a.has("squad") and _sim.has_method("order_squad"):
			_sim.order_squad(str(a["squad"]), str(a.get("order", "hunt")), params)
		else:
			_sim.order_team(int(a.get("team", 1)), str(a.get("order", "hunt")), params)
	elif t == "ally_order":
		var cmd: Dictionary = {"type": "ally_order", "id": str(a.get("id", "")), "order": str(a.get("order", "follow")), "time": float(a.get("time", 0.0))}
		if a.has("pos"):
			cmd["pos"] = _v2(a["pos"])
		_cmds.append(cmd)
	else:
		_warn("unknown do type: " + t)


func _do_timer(a: Dictionary) -> void:
	var tid: String = str(a.get("id", ""))
	if bool(a.get("cancel", false)):
		if tid == "":
			_timers.clear()
		else:
			var keep: Array = []
			for t in _timers:
				if str(t["id"]) != tid:
					keep.append(t)
			_timers = keep
		_refresh_timers()
		return
	if bool(a.get("replace", false)):
		_timers.clear()
	elif tid != "":
		var keep2: Array = []
		for t2 in _timers:
			if str(t2["id"]) != tid:
				keep2.append(t2)
		_timers = keep2
	var tm: float = float(a.get("time", 0.0))
	if tm > 0.0:
		_timers.append({"deadline": _now_t + tm, "label": str(a.get("text", "lose")), "id": tid, "text": _tk(str(a.get("text", ""))), "text_cn": _tk_cn(str(a.get("text_cn", ""))),
			"show": bool(a.get("show", true)), "then": str(a.get("then", "lose")), "from": "", "until": ""})
	_refresh_timers()


func _do_spawn_officer(a: Dictionary) -> void:
	var odef: Dictionary = {}
	var src: Variant = a.get("officer", a.get("def", null))
	if src is Dictionary:
		odef = (src as Dictionary).duplicate(true)
	elif src is String and _officers.has(src):
		odef = (_officers[src] as Dictionary).duplicate(true)
	elif a.has("hero") or a.has("generic"):
		odef = a.duplicate(true)
		odef.erase("type")
	elif a.has("id") and _officers.has(str(a["id"])):
		odef = (_officers[str(a["id"])] as Dictionary).duplicate(true)
	if odef.is_empty() or str(odef.get("id", "")) == "":
		_warn("spawn_officer without a known officer")
		return
	if a.has("pos"):
		odef["pos"] = a["pos"]
	var id: String = str(odef["id"])
	var hid: String = str(odef.get("hero", "")) if odef.get("hero", null) != null else ""
	if (bool(a.get("skip_if_player", false)) or bool(odef.get("skip_if_player", false))) and hid != "" and hid == _player_hero_id():
		_skipped[id] = true
		return
	_officers[id] = odef
	_spawned_ids[id] = true
	_dead.erase(id)
	var hero: Variant = odef.get("hero", null)
	var cmd: Dictionary = {"type": "spawn_officer", "id": id, "hero": str(hero) if hero != null else "",
		"generic": odef.get("generic", {}), "team": _team_of(odef), "pos": _v2(odef.get("pos", [0, 0])),
		"level": float(odef.get("level", 1.0)), "ai": str(odef.get("ai", "charger")),
		"boss": bool(odef.get("boss", false)), "lines": _fill_lines(odef.get("lines", {}))}
	var ex: Dictionary = _officer_extras(odef)
	for k in ex.keys():
		cmd[k] = ex[k]
	_cmds.append(cmd)
	_goal_order(id, ex)


func _tick_delayed() -> void:
	if _delayed.size() == 0:
		return
	var due: Array = []
	var keep: Array = []
	for d in _delayed:
		if float(d["t"]) <= _now_t:
			due.append(d)
		else:
			keep.append(d)
	if due.size() == 0:
		return
	_delayed = keep
	for i in range(due.size()):
		for j in range(due.size() - 1 - i):
			if float(due[j]["t"]) > float(due[j + 1]["t"]):
				var tmp: Dictionary = due[j]
				due[j] = due[j + 1]
				due[j + 1] = tmp
	for d in due:
		_do(d["a"])


func _do_weather(a: Dictionary) -> void:
	var cmd: Dictionary = {"type": "weather"}
	if a.has("weather"):
		cmd["weather"] = str(a["weather"])
	elif a.has("kind"):
		cmd["weather"] = str(a["kind"])
	if a.has("intensity"):
		cmd["intensity"] = float(a["intensity"])
	elif a.has("rain_intensity"):
		cmd["intensity"] = float(a["rain_intensity"])
	if a.has("wind"):
		var wv: Variant = a["wind"]
		var dirv: Vector2 = _wind.normalized()
		var sp: float = _wind.length()
		if wv is Dictionary:
			dirv = _v2((wv as Dictionary).get("dir", [dirv.x, dirv.y])).normalized()
			sp = float((wv as Dictionary).get("speed", 1.0))
		elif wv is Array:
			var raw: Vector2 = _v2(wv)
			dirv = raw.normalized()
			sp = minf(raw.length(), 1.5)
		elif wv is float or wv is int:
			sp = float(wv)
		_wind = dirv * maxf(0.0, sp)
		cmd["wind"] = _wind
	if a.has("ramp"):
		cmd["ramp"] = float(a["ramp"])
	if a.has("time") and a["time"] is String:
		cmd["time"] = str(a["time"])
	if a.has("sun") and a["sun"] is Dictionary:
		cmd["sun"] = (a["sun"] as Dictionary).duplicate()
	if a.has("fog") and a["fog"] is Dictionary:
		cmd["fog"] = (a["fog"] as Dictionary).duplicate()
	if a.has("slick"):
		_slick = clampf(float(a["slick"]), 0.0, 1.0)
		cmd["slick"] = _slick
	_cmds.append(cmd)


func wind_vec() -> Vector2:
	return _wind


func _officer_extras(odef: Dictionary) -> Dictionary:
	var st: Dictionary = {}
	if odef.has("hp_floor"):
		st["hp_floor"] = float(odef["hp_floor"])
	elif odef.has("min_hp_pct"):
		st["hp_floor"] = float(odef["min_hp_pct"])
	if odef.has("shield"):
		var sh: Variant = odef["shield"]
		if sh is Dictionary and (sh as Dictionary).has("until"):
			_shields[str(odef.get("id", ""))] = str((sh as Dictionary)["until"])
			st["shield"] = not _objective_done(str((sh as Dictionary)["until"]))
		else:
			st["shield"] = bool(sh)
	for k in ["goal", "defeat_style", "elevation", "speed"]:
		if odef.has(k):
			st[k] = odef[k]
	return st


func _do_officer_set(id: String, st: Dictionary) -> void:
	var cp: Dictionary = st.duplicate()
	if cp.has("min_hp_pct"):
		cp["hp_floor"] = float(cp["min_hp_pct"])
		cp.erase("min_hp_pct")
	if cp.has("shield") and cp["shield"] is Dictionary and (cp["shield"] as Dictionary).has("until"):
		_shields[id] = str((cp["shield"] as Dictionary)["until"])
		cp["shield"] = true
	_cmds.append({"type": "officer_set", "id": id, "set": cp})
	_goal_order(id, cp)


func _norm_order(a: Dictionary, opts: Dictionary) -> String:
	var raw: String = str(a.get("order", a.get("ai", "hunt"))).strip_edges()
	var parts: PackedStringArray = raw.split(" ")
	var verb: String = parts[0]
	var arg: String = parts[1] if parts.size() > 1 else ""
	if verb == "attack":
		if arg != "":
			opts["base"] = arg
			return "base"
		return "hunt"
	if verb == "defend":
		return "hold"
	if verb == "follow":
		if arg != "":
			opts["follow"] = arg
		return "follow"
	if verb == "charge" or verb == "roam":
		return "hunt"
	return verb


func _do_spawn_wave(a: Dictionary) -> void:
	var team: int = int(a.get("team", 1))
	var count: int = int(a.get("count", 10))
	var pv: Variant = _pos_of(a.get("pos", a.get("at", null)))
	var pos: Vector2
	if pv != null:
		pos = pv as Vector2
	elif _pick_spawn():
		pos = _spawn_pt
	else:
		pos = _ppos
	var opts: Dictionary = {"mix": a.get("mix", _mix)}
	opts["order"] = _norm_order(a, opts)
	if a.has("base"):
		opts["base"] = str(a["base"])
	if a.has("spread"):
		opts["spread"] = float(a["spread"])
	for k in ["look", "kind", "squad", "formation", "goal", "speed", "avoid_fire", "tag", "follow", "torch", "retreat_at"]:
		if a.has(k):
			opts[k] = a[k]
	if a.has("goal") and a["goal"] is String:
		var gp: Variant = _pos_of(a["goal"])      # a base, area or officer id becomes a point; "player" stays a word
		if gp != null:
			opts["goal"] = gp
			opts["goal_id"] = str(a["goal"])
	if a.has("reserve"):
		_res_add(int(a["reserve"]))
	if str(opts["order"]) == "advance":
		var to: Variant = _pos_of(a.get("to", null))
		opts["pos"] = to if to != null else _ppos
	_spawn_wave(team, pos, count, opts)
	var rp: Variant = a.get("repeat", null)
	if rp is Dictionary:
		var every: float = maxf(1.0, float((rp as Dictionary).get("every", 15.0)))
		var times: int = int((rp as Dictionary).get("times", 1))
		var a2: Dictionary = a.duplicate()
		a2.erase("repeat")
		a2.erase("delay")
		for k2 in range(1, times):
			_delayed.append({"t": _now_t + every * float(k2), "a": a2})


func _spawn_wave(team: int, pos: Vector2, count: int, opts: Dictionary) -> int:
	var t0: int = Time.get_ticks_usec()
	var n: int = int(_sim.spawn_wave(team, pos, count, opts))
	var us: int = Time.get_ticks_usec() - t0
	if us > spawn_max_us:
		spawn_max_us = us
		spawn_max_n = count
	if n > 0:
		waves_spawned += 1
		wave_soldiers += n
		_spawned_since[team] = int(_spawned_since[team]) + n
		if team == 1:
			_enemy_spawned += n
	return n


# =====================================================================
# extras: reserve, carry, buffs, duel, retreat, ally rule (0.25 s)
# =====================================================================

func _tick_extras(step: float) -> void:
	_carry_regen(step)
	_tick_buffs()
	_tick_duel()
	_tick_retreating()
	_tick_returns()
	_tick_ally_rule()
	_tick_stealth(step)
	_tick_fire()


func _res_add(n: int) -> void:
	if n == 0:
		return
	_res_on = true
	_res_n = maxi(0, _res_n + n)
	_res_max = maxi(_res_max, _res_n)


func _reserve_point() -> Vector2:
	var i: int = _res_at.size() - 1
	while i >= 0:
		var b: Dictionary = _find_base(str(_res_at[i]))
		if not b.is_empty() and str(b["owner"]) == "player":
			return b["pos"]
		i -= 1
	if _res_at.size() > 0:
		var b0: Dictionary = _find_base(str(_res_at[0]))
		if not b0.is_empty():
			return b0["pos"]
	return _start_pos


func _reserve_tick(step: float) -> void:
	if not _res_on:
		return
	_res_acc += step
	if _res_acc < _res_every:
		return
	_res_acc = 0.0
	var field: int = int(_sim.count(0))
	var waiting: int = _res_n - field
	if field >= _res_cap or waiting <= 0:
		return
	var k: int = mini(_res_batch, mini(waiting, _res_cap - field))
	_spawn_wave(0, _reserve_point(), k, {"mix": _ally_mix, "order": "hunt"})


func _do_carry(a: Dictionary) -> void:
	var cid: String = str(a.get("id", "carried"))
	if bool(a.get("drop", false)):
		_carry.clear()
		return
	var hp: float = float(a.get("hp", 60.0))
	_carry = {"id": cid, "name": str(a.get("name", cid)), "name_cn": str(a.get("name_cn", "劉禪" if cid == "liu_shan" else str(a.get("name", cid)))), "hp": hp, "hp_max": hp, "share": float(a.get("share", 0.25)),
		"regen": float(a.get("regen", 1.0)), "regen_delay": float(a.get("regen_delay", 6.0)), "last": -100.0}
	_dead.erase(cid)


func _carry_hit(amount: float) -> void:
	if _carry.is_empty() or amount <= 0.0:
		return
	if str(_opt(_battle.player, "phase", "")) == "musou":
		return
	_carry["hp"] = float(_carry["hp"]) - amount * float(_carry["share"])
	_carry["last"] = _now_t
	if float(_carry["hp"]) <= 0.0:
		var cid: String = str(_carry["id"])
		var nm: String = str(_carry["name"])
		var nm_cn: String = str(_carry.get("name_cn", nm))
		_carry.clear()
		_cmds.append({"type": "message", "text": nm + " lost", "text_cn": nm_cn + " 失守！", "kind": "bad"})
		_officer_down(cid, 0, false)


func _carry_regen(step: float) -> void:
	if _carry.is_empty():
		return
	if _now_t - float(_carry["last"]) >= float(_carry["regen_delay"]):
		_carry["hp"] = minf(float(_carry["hp_max"]), float(_carry["hp"]) + float(_carry["regen"]) * step)


func _do_buff(a: Dictionary) -> void:
	var nm: String = str(a.get("name", "buff"))
	if bool(a.get("stop", false)):
		_buff_end(nm)
		return
	if a.has("extend") and not a.has("dur"):
		if _buffs.has(nm):
			var b: Dictionary = _buffs[nm]
			var cap: float = float(b["max"])
			var nu: float = float(b["until"]) + float(a["extend"])
			if cap > 0.0:
				nu = minf(nu, float(b["start"]) + cap)
			b["until"] = nu
			_cmds.append({"type": "buff", "name": nm, "on": true, "extend": float(a["extend"]), "time": maxf(0.0, nu - _now_t)})
		return
	var dur: float = float(a.get("dur", 60.0))
	var team: int = int(a.get("team", 0))
	_buffs[nm] = {"until": _now_t + dur, "start": _now_t, "max": float(a.get("max", 0.0)), "flag": bool(a.get("flag", false)), "team": team}
	var cmd: Dictionary = {"type": "buff", "name": nm, "on": true, "team": team, "time": dur}
	for k in ["zone", "speed", "dmg", "knock", "flat_speed", "flat_dmg", "bow_draw", "reach", "who", "fx"]:
		if a.has(k):
			cmd[k] = a[k]
	_cmds.append(cmd)


func _buff_end(nm: String) -> void:
	if not _buffs.has(nm):
		return
	_buffs.erase(nm)
	_cmds.append({"type": "buff", "name": nm, "on": false})
	_fire_trigger("buff_end", {"name": nm})


func _tick_buffs() -> void:
	for nm in _buffs.keys():
		if _now_t >= float((_buffs[nm] as Dictionary)["until"]):
			_buff_end(str(nm))


func _do_duel(a: Dictionary) -> void:
	var cen: Vector2 = _v2(a.get("center", a.get("pos", [0, 0])))
	_duel = {"a": str(a.get("a", "player")), "b": str(a.get("b", "")), "center": cen, "radius": float(a.get("radius", 14.0)),
		"end_hp": float(a.get("end_hp", a.get("end_hp_pct", 0.4))), "draw_hp": float(a.get("draw_hp", 0.25)),
		"time": float(a.get("time", 90.0)), "t0": _now_t, "bare": bool(a.get("bare", false)),
		"draw_counts": bool(a.get("draw_counts", true))}
	_cmds.append({"type": "duel", "on": true, "a": _duel["a"], "b": _duel["b"], "center": cen, "radius": _duel["radius"],
		"bare": _duel["bare"], "time": _duel["time"]})


func _tick_duel() -> void:
	if _duel.is_empty():
		return
	var b: String = str(_duel["b"])
	var res := ""
	var hpb: float = _hp_of(b)
	if hpb >= 0.0 and hpb <= float(_duel["end_hp"]):
		res = "win"
	elif _now_t - float(_duel["t0"]) >= float(_duel["time"]):
		res = "draw"
	elif str(_duel["a"]) == "player" and _hp_ratio <= float(_duel["draw_hp"]):
		res = "draw"
	elif hpb < 0.0 and _dead.has(b):
		res = "win"
	if res == "":
		return
	var counts: bool = res == "win" or bool(_duel["draw_counts"])
	_cmds.append({"type": "duel", "on": false, "a": _duel["a"], "b": b, "result": res})
	_duel = {}
	if not _dead.has(b):
		_do_retreat({"ids": [b], "team": 1, "leave": true, "counts_as_defeated": counts})
	_fire_trigger("duel_end", {"result": res})


func _do_retreat(a: Dictionary) -> void:
	var team: int = int(a.get("team", 1))
	var ids: Array = _ids(a.get("ids", []))
	if a.has("id"):
		ids.append(str(a["id"]))
	var squad: String = str(a.get("squad", ""))
	var cmd: Dictionary = {"type": "retreat", "team": team, "ids": ids}
	var params: Dictionary = {}
	if a.has("to"):
		cmd["to"] = _v2(a["to"])
		params["pos"] = cmd["to"]
	for k in ["speed", "leave", "leap", "protect", "return_after", "heal_to", "counts_as_defeated"]:
		if a.has(k):
			cmd[k] = a[k]
	if squad != "":
		cmd["squad"] = squad
		if _sim.has_method("order_squad"):
			_sim.order_squad(squad, "retreat", params)
	elif ids.size() == 0:
		_sim.order_team(team, "retreat", params)
	_cmds.append(cmd)
	var counts: bool = bool(a.get("counts_as_defeated", false))
	var leave: bool = bool(a.get("leave", false))
	for id in ids:
		if counts:
			_officer_down(str(id), team, false)
		elif leave:
			_retreating[str(id)] = {"to": cmd.get("to", null), "t0": _now_t, "team": team}
		if bool(a.get("protect", false)) and float(a.get("return_after", 0.0)) > 0.0:
			_returns.append({"id": str(id), "t": _now_t + float(a["return_after"]), "heal_to": float(a.get("heal_to", 0.7))})


func _tick_retreating() -> void:
	if _retreating.is_empty():
		return
	for id in _retreating.keys():
		var r: Dictionary = _retreating[id]
		var done_r := false
		if _now_t - float(r["t0"]) > 40.0:
			done_r = true
		elif not _foff.has(id):
			done_r = true
		elif r["to"] != null:
			var f = _foff[id]
			if (f.pos2() as Vector2).distance_to(r["to"] as Vector2) <= 4.0:
				done_r = true
		if done_r:
			_retreating.erase(id)
			_officer_down(str(id), int(r["team"]), false)
			if state != "playing":
				return


func _tick_returns() -> void:
	if _returns.size() == 0:
		return
	var keep: Array = []
	for r in _returns:
		if _now_t >= float(r["t"]):
			_cmds.append({"type": "return", "id": r["id"], "heal_to": r["heal_to"]})
			_away.erase(str(r["id"]))
		else:
			keep.append(r)
	_returns = keep


func _tick_ally_rule() -> void:
	if _ally_rule.is_empty():
		return
	for id in _foff.keys():
		if _away.has(id) or not _officers.has(id):
			continue
		var f = _foff[id]
		if int(f.team) != 0:
			continue
		var ratio: float = float(f.hp) / maxf(1.0, float(f.hp_max))
		if ratio < float(_ally_rule["retreat_at"]):
			_away[id] = true
			var to: Vector2 = _reserve_point() if _res_on else _start_pos
			_do_retreat({"ids": [id], "team": 0, "to": [to.x, to.y], "protect": true,
				"return_after": _ally_rule["return_after"], "heal_to": _ally_rule["heal_to"]})


# =====================================================================
# stealth and alert
# =====================================================================

func _st_num(key: String, default: float) -> float:
	return float(_st.get(key, default))


func _st_stages() -> Array:
	var st: Variant = _st.get("stages", [30, 60, 100])
	if st is Array and (st as Array).size() >= 3:
		return st
	return [30, 60, 100]


func _do_stealth(a: Dictionary) -> void:
	_st_cfg = true
	if a.has("on"):
		_st_on = bool(a["on"])
	if a.has("disguised"):
		_st_dis = bool(a["disguised"])
	_st_emit()


func _st_emit() -> void:
	var info: Dictionary = {"on": _st_on, "disguised": _st_dis, "alert": _alert, "stage": _st_stage}
	_cmds.append({"type": "stealth", "on": _st_on, "disguised": _st_dis, "alert": _alert, "stage": _st_stage})
	_sim.notify("stealth", info)


func _stealth_add(v: float) -> void:
	if not _st_cfg or not _st_on or v == 0.0:
		return
	_alert = clampf(_alert + v, 0.0, 100.0)
	_st_last = _now_t
	_st_update()


func _st_update() -> void:
	var sg: Array = _st_stages()
	var stage := 0
	if _alert >= float(sg[0]):
		stage = 1
	if _alert >= float(sg[1]):
		stage = 2
	if _alert >= float(sg[2]):
		stage = 3
	if stage != _st_stage:
		_st_stage = stage
		_st_emit()


func _burnt_count() -> int:
	var n := 0
	for id in _fnodes.keys():
		if str((_fnodes[id] as Dictionary)["state"]) != "idle":
			n += 1
	return n


func _say_dict(d: Variant) -> void:
	if d is Dictionary:
		_cmds.append({"type": "say", "speaker": _speaker((d as Dictionary).get("speaker", "")), "text": _tk(str((d as Dictionary).get("text", ""))),
			"text_cn": _tk_cn(str((d as Dictionary).get("text_cn", ""))), "time": float((d as Dictionary).get("time", 3.5))})


func _tick_stealth(step: float) -> void:
	if not _st_cfg or not _st_on:
		return
	var floor_v: float = _st_num("floor_per_burn", 8.0) * float(_burnt_count()) if _st.has("floor_per_burn") else 0.0
	if _alert > floor_v and _now_t - _st_last >= _st_num("decay_delay", 4.0):
		_alert = maxf(floor_v, _alert - _st_num("decay", 3.0) * step)
	elif _alert < floor_v:
		_alert = floor_v
	_st_update()
	var cps: Variant = _st.get("checkpoints", [])
	if not (cps is Array) or not _st_dis:
		return
	var sg: Array = _st_stages()
	for cp in (cps as Array):
		if not (cp is Dictionary):
			continue
		var cid: String = str((cp as Dictionary).get("id", ""))
		if not _cps.has(cid):
			_cps[cid] = {"prog": 0.0, "cleared": false, "in": false}
		var cs: Dictionary = _cps[cid]
		if bool(cs["cleared"]):
			continue
		var cpos: Vector2 = _v2((cp as Dictionary).get("pos", [0, 0]))
		var cr: float = float((cp as Dictionary).get("radius", 9.0))
		var inside: bool = _palive and _ppos.distance_to(cpos) <= cr
		if inside and _alert < float(sg[1]):
			if not bool(cs["in"]):
				cs["in"] = true
				cs["prog"] = 0.0
				_say_dict((cp as Dictionary).get("enter_line", null))
			var ph: String = str(_opt(_battle.player, "phase", ""))
			var spd: float = float(_opt(_battle.player, "speed", 0.0))
			var guarding: bool = bool(_opt(_battle.player, "guarding", false))
			if ph == "attack" or ph == "musou" or ph == "dodge" or ph == "air" or spd > 3.5:
				cs["cleared"] = true
				_stealth_add(35.0)
			elif guarding:
				var mult: float = 1.5 if _st_stage == 1 else 1.0
				cs["prog"] = float(cs["prog"]) + step / mult
				if float(cs["prog"]) >= float((cp as Dictionary).get("time", 2.5)):
					cs["cleared"] = true
					_say_dict((cp as Dictionary).get("pass_line", null))
		else:
			cs["in"] = false


# =====================================================================
# fire: circles, reed fields, decks and camps
# =====================================================================

func _build_fire(fb: Variant) -> void:
	_fcfg = {"cell": 10.0, "burn": 35.0, "dps": 8.0, "speed": {"down": 2.4, "side": 0.8, "up": 0.25}}
	if not (fb is Dictionary):
		return
	var f: Dictionary = fb
	_fcfg["cell"] = maxf(2.0, float(f.get("cell", 10.0)))
	_fcfg["burn"] = float(f.get("burn", 35.0))
	_fcfg["dps"] = float(f.get("dps", 8.0))
	if f.get("speed", null) is Dictionary:
		for k in ["down", "side", "up"]:
			if (f["speed"] as Dictionary).has(k):
				(_fcfg["speed"] as Dictionary)[k] = float((f["speed"] as Dictionary)[k])
	for nd in (f.get("nodes", []) as Array):
		if nd is Dictionary and str((nd as Dictionary).get("id", "")) != "":
			var d: Dictionary = nd
			var id: String = str(d["id"])
			_fnodes[id] = {"id": id, "group": str(d.get("group", "")), "pos": _v2(d.get("pos", [0, 0])),
				"radius": float(d.get("radius", 10.0)), "burn": float(d.get("burn", _fcfg["burn"])),
				"sink": float(d.get("sink", 0.0)), "base": str(d.get("base", "")), "burn_capture": bool(d.get("burn_capture", false)),
				"dps": float(d.get("dps", _fcfg["dps"])), "state": "idle", "t_ign": -1.0}
	for ld in (f.get("links", []) as Array):
		if ld is Dictionary:
			var l: Dictionary = (ld as Dictionary).duplicate()
			l["state"] = "open"
			l["cut_t"] = -1.0
			if not l.has("id"):
				l["id"] = str(l.get("a", "")) + "-" + str(l.get("b", ""))
			_flinks.append(l)
	for fd in (f.get("fields", []) as Array):
		if fd is Dictionary and str((fd as Dictionary).get("id", "")) != "":
			var pl: Array = []
			var cx := 0.0
			var cz := 0.0
			for pt in ((fd as Dictionary).get("poly", []) as Array):
				var v: Vector2 = _v2(pt)
				pl.append(v)
				cx += v.x
				cz += v.y
			if pl.size() >= 3:
				_ffields[str((fd as Dictionary)["id"])] = {"id": str((fd as Dictionary)["id"]), "poly": pl,
					"center": Vector2(cx / float(pl.size()), cz / float(pl.size())), "cells": [], "built": false}


func _wind_class(dirv: Vector2) -> String:
	if _wind.length() < 0.05 or dirv.length() < 0.001:
		return "calm"
	var c: float = dirv.normalized().dot(_wind.normalized())
	if c >= 0.5:
		return "down"
	if c <= -0.5:
		return "up"
	return "side"


func _link_delay(l: Dictionary, cls: String) -> Variant:
	if l.has(cls):
		return l[cls]
	var present: Array = []
	for k in ["down", "side", "up"]:
		if l.has(k) and l[k] != null:
			present.append(float(l[k]))
	if l.has("delay") and l["delay"] != null:
		return float(l["delay"])
	if present.size() > 0:
		var m: float = float(present[0])
		for v in present:
			m = maxf(m, float(v))
		return m
	return 60.0


func _aniso_time(o: Vector2, p: Vector2, wind: Vector2) -> float:
	var d: Vector2 = p - o
	var dist: float = d.length()
	if dist < 0.001:
		return 0.0
	var sp: Dictionary = _fcfg["speed"]
	var v: float = float(sp["side"])
	if wind.length() >= 0.05:
		var c: float = (d / dist).dot(wind.normalized())
		if c >= 0.0:
			v = float(sp["side"]) + (float(sp["down"]) - float(sp["side"])) * c
		else:
			v = float(sp["side"]) + (float(sp["up"]) - float(sp["side"])) * (-c)
		v *= clampf(wind.length(), 0.1, 2.0)
	return dist / maxf(0.05, v)


func _emit_fire(pos: Vector2, radius: float, time: float, dps: float, kind: String, id: String, credit: String, ash: bool) -> void:
	var cmd: Dictionary = {"type": "fire_attack", "pos": pos, "radius": radius, "time": time, "dps": dps, "kind": kind}
	if id != "":
		cmd["id"] = id
	if credit != "":
		cmd["credit"] = credit
	if ash:
		cmd["ash"] = true
	_cmds.append(cmd)
	_sim.notify("fire", {"pos": pos, "radius": radius, "time": time})


func _do_fire_attack(a: Dictionary) -> void:
	if a.has("stop"):
		_fire_stop(a["stop"])
		return
	var credit: String = str(a.get("credit", ""))
	var at: Variant = a.get("at", a.get("pos", null))
	var fid: String = str(a.get("field", ""))
	var nid: String = str(a.get("node", a.get("deck", "")))
	var bid: String = str(a.get("base", ""))
	if fid != "" and _ffields.has(fid):
		_ignite_field(fid, at, a, credit)
		return
	if nid == "" and bid != "":
		nid = _node_for_base(bid)
	if nid != "" and _fnodes.has(nid):
		_ignite_node(nid, credit)
		return
	var pos: Vector2 = _v2(at) if at != null else Vector2.ZERO
	var dps: float = float(a.get("dps", _fcfg.get("dps", 8.0)))
	_emit_fire(pos, float(a.get("radius", 8.0)), float(a.get("time", 10.0)), dps, "circle", "", credit, false)


func _node_for_base(bid: String) -> String:
	for id in _fnodes.keys():
		if str((_fnodes[id] as Dictionary)["base"]) == bid:
			return str(id)
	var b: Dictionary = _find_base(bid)
	if b.is_empty():
		return ""
	_fnodes[bid] = {"id": bid, "group": "", "pos": b["pos"], "radius": float(b["radius"]) + 2.0, "burn": 70.0, "sink": 0.0,
		"base": bid, "burn_capture": true, "dps": float(_fcfg["dps"]), "state": "idle", "t_ign": -1.0}
	return bid


func _node_state(n: Dictionary, st: String) -> void:
	n["state"] = st
	_cmds.append({"type": "fire_node", "id": n["id"], "state": st, "pos": n["pos"], "radius": n["radius"], "group": n["group"]})
	_fire_trigger("fire", {"id": n["id"], "state": st})


func _ignite_node(id: String, credit: String) -> void:
	var n: Dictionary = _fnodes[id]
	if str(n["state"]) != "idle":
		return
	n["t_ign"] = _now_t
	_emit_fire(n["pos"], float(n["radius"]), float(n["burn"]), float(n["dps"]), "node", id, credit, false)
	_node_state(n, "burning")
	if bool(n["burn_capture"]) and str(n["base"]) != "":
		var b: Dictionary = _find_base(str(n["base"]))
		if not b.is_empty() and str(b["owner"]) != "player":
			_set_base_owner(b, "player")
			_push_bases()
	for l in _flinks:
		var other := ""
		if str(l["a"]) == id:
			other = str(l["b"])
		elif str(l["b"]) == id:
			other = str(l["a"])
		else:
			continue
		if str(l.get("guard", "")) != "" and float(l["cut_t"]) < 0.0:
			l["cut_t"] = _now_t + float(l.get("cut_after", 30.0))
		if str(l["state"]) == "cut" or not _fnodes.has(other):
			continue
		if str((_fnodes[other] as Dictionary)["state"]) != "idle":
			continue
		var cls: String = _wind_class((_fnodes[other] as Dictionary)["pos"] - (n["pos"] as Vector2))
		var dl: Variant = _link_delay(l, cls)
		if dl == null:
			continue
		_fpend.append({"t": _now_t + float(dl), "id": other, "link": l, "credit": credit})


func _ignite_field(fid: String, at: Variant, a: Dictionary, credit: String) -> void:
	var f: Dictionary = _ffields[fid]
	var poly: Array = f["poly"]
	var cells: Array = f["cells"]
	if not bool(f["built"]):
		f["built"] = true
		var minx := 1.0e9
		var maxx := -1.0e9
		var minz := 1.0e9
		var maxz := -1.0e9
		for v in poly:
			minx = minf(minx, (v as Vector2).x)
			maxx = maxf(maxx, (v as Vector2).x)
			minz = minf(minz, (v as Vector2).y)
			maxz = maxf(maxz, (v as Vector2).y)
		var cs: float = float(_fcfg["cell"])
		while ((maxx - minx) / cs + 1.0) * ((maxz - minz) / cs + 1.0) > 400.0:
			cs *= 1.25
		f["cs"] = cs
		var x: float = minx + cs * 0.5
		while x < maxx:
			var z: float = minz + cs * 0.5
			while z < maxz:
				var cp: Vector2 = Vector2(x, z)
				if _in_poly(cp, poly):
					cells.append({"pos": cp, "t": 1.0e12, "done": false})
				z += cs
			x += cs
	var origin: Vector2 = _v2(at) if at != null else (f["center"] as Vector2)
	var wind: Vector2 = _wind
	for c in cells:
		if bool(c["done"]):
			continue
		var tt: float = _now_t + _aniso_time(origin, c["pos"], wind)
		if tt < float(c["t"]):
			c["t"] = tt
	f["credit"] = credit
	f["active"] = true
	f["dps"] = float(a.get("dps", _fcfg["dps"]))
	f["burn"] = float(a.get("time", _fcfg["burn"]))
	_tick_cells()


func _tick_cells() -> void:
	for fid in _ffields.keys():
		var f: Dictionary = _ffields[fid]
		if not bool(f.get("active", false)):
			continue
		var cs: float = float(f.get("cs", 10.0))
		var any := false
		for c in (f["cells"] as Array):
			if bool(c["done"]):
				continue
			any = true
			if float(c["t"]) <= _now_t:
				c["done"] = true
				_emit_fire(c["pos"], cs * 0.75, float(f["burn"]), float(f["dps"]), "field", str(fid), str(f.get("credit", "")), true)
		if not any:
			f["active"] = false
			_fire_trigger("fire", {"id": str(fid), "state": "burnt"})


func _fire_stop(which: Variant) -> void:
	var all: bool = which is bool or str(which) == "" or str(which) == "*"
	var wid: String = "" if all else str(which)
	_cmds.append({"type": "fire_stop", "id": "*" if all else wid})
	if all:
		_fpend.clear()
	for id in _fnodes.keys():
		var n: Dictionary = _fnodes[id]
		if (all or str(id) == wid) and str(n["state"]) == "burning":
			_node_state(n, "burnt")
	for fid in _ffields.keys():
		if all or str(fid) == wid:
			var f: Dictionary = _ffields[fid]
			for c in (f["cells"] as Array):
				c["done"] = true
			f["active"] = false


func _tick_fire() -> void:
	if _fnodes.is_empty() and _ffields.is_empty():
		return
	if _fpend.size() > 0:
		var keep: Array = []
		var due: Array = []
		for pn in _fpend:
			if _now_t >= float(pn["t"]):
				due.append(pn)
			else:
				keep.append(pn)
		_fpend = keep
		for pn in due:
			var l: Dictionary = pn["link"]
			if str(l["state"]) != "cut" and str((_fnodes[pn["id"]] as Dictionary)["state"]) == "idle":
				_ignite_node(str(pn["id"]), str(pn["credit"]))
	for l in _flinks:
		var g: String = str(l.get("guard", ""))
		if g == "" or str(l["state"]) == "cut" or str(l["state"]) == "locked":
			continue
		var gb: Dictionary = _find_base(g)
		if not gb.is_empty() and str(gb["owner"]) == "player":
			l["state"] = "locked"
			_cmds.append({"type": "link", "id": l["id"], "state": "locked"})
		elif float(l["cut_t"]) >= 0.0 and _now_t >= float(l["cut_t"]):
			l["state"] = "cut"
			_cmds.append({"type": "link", "id": l["id"], "state": "cut"})
			_fire_trigger("fire", {"id": str(l["id"]), "state": "cut"})
	for id in _fnodes.keys():
		var n: Dictionary = _fnodes[id]
		var stn: String = str(n["state"])
		if stn != "burning" and stn != "burnt":
			continue
		var age: float = _now_t - float(n["t_ign"])
		if float(n["sink"]) > 0.0 and age >= float(n["sink"]):
			_node_state(n, "sunk")
		elif stn == "burning" and age >= float(n["burn"]):
			_node_state(n, "burnt")
	_tick_cells()


func _eval_burn(o: Dictionary) -> void:
	var tg: Variant = o["target"]
	var want: Array = _ids(tg)
	var all: bool = want.size() == 0 or want.has("all")
	var total := 0
	var have := 0
	for id in _fnodes.keys():
		var n: Dictionary = _fnodes[id]
		if all or want.has(str(id)) or want.has(str(n["group"])):
			total += 1
			if str(n["state"]) != "idle":
				have += 1
	var need: int = int(o["count"])
	if need <= 0:
		need = total
	need = maxi(1, need)
	o["have"] = have
	o["progress"] = clampf(float(have) / float(need), 0.0, 1.0)
	o["label"] = "%d/%d" % [mini(have, need), need]
	if have >= need:
		_complete(o)


# =====================================================================
# reinforcements
# =====================================================================

func _budget_left() -> int:
	if free_mode:
		return 1000000
	for o in _obj:
		if str(o["type"]) == "survive" and bool(o["active"]) and not bool(o["done"]):
			return 1000000
	return maxi(0, _budget_total - _enemy0 - _enemy_spawned)


func _tick_reinforce(step: float) -> void:
	_wave_cd = maxf(0.0, _wave_cd - step)
	if _now_t < 6.0 or _phase == REST or not _palive:
		return
	if float(morale[1]) < ROUT:
		return
	if _wave_cd > 0.0:
		return
	_read_player()
	var near: int = int(_sim.count_in_circle(1, _ppos, NEAR_RADIUS))
	var adj: float = minf(_adj, 0.9) if _hurt else _adj
	var x_near: float = (30.0 if _phase == PEAK else 18.0) * _diff * clampf(adj, 0.7, 2.4)
	if _hurt:
		x_near *= 0.8
	if near >= roundi(x_near):
		return
	var size_f: float = (14.0 if _phase == PEAK else 9.0) * _diff * clampf(adj, 0.6, 2.4)
	if _hurt:
		size_f *= 0.65
	var size: int = clampi(roundi(size_f), 4, 36)
	var alive: int = int(_sim.count(0)) + int(_sim.count(1))
	size = mini(size, mini(_budget_left(), ALIVE_CAP - alive))
	if size < 4:
		_wave_cd = 3.0
		return
	if not _pick_spawn():
		return
	var opts: Dictionary = {"mix": _mix, "order": "hunt"}
	var op: Variant = _objective_pos()
	if op != null and _rnd() < 0.25 and (op as Vector2).distance_to(_spawn_pt) > 20.0:
		opts["order"] = "advance"
		opts["pos"] = op
	var n: int = _spawn_wave(1, _spawn_pt, size, opts)
	var base_cd: float = 3.2 if _phase == PEAK else 5.0
	_wave_cd = base_cd / clampf(_diff * adj, 0.5, 2.5) if n > 0 else 3.0


func _objective_pos() -> Variant:
	for o in _obj:
		if bool(o["active"]) and not bool(o["done"]) and bool(o["main"]) and o["pos"] != null:
			return o["pos"]
	return null


func _enemy_base_dir() -> Variant:
	var cands: Array = []
	for b in _bases:
		if str(b["owner"]) == "enemy":
			var d: Vector2 = (b["pos"] as Vector2) - _ppos
			if d.length() > SPAWN_MIN_DIST:
				cands.append(d)
	if cands.size() == 0:
		return null
	var pick: Vector2 = cands[int(_rnd() * float(cands.size())) % cands.size()]
	return atan2(pick.x, pick.y)


func _nav_free(p: Vector2) -> bool:
	if _nav == null:
		return true
	return bool(_nav.is_free(p, 1.5))


func _pick_spawn() -> bool:
	var fwd: Vector2 = _battle.player.forward2()
	var bang: Variant = _enemy_base_dir()
	for i in range(14):
		var dist: float = _rr(SPAWN_MIN_DIST + 2.0, SPAWN_MIN_DIST + 17.0)
		var ang: float = _rr(0.0, TAU)
		if i < 8 and bang != null and _rnd() < 0.7:
			ang = float(bang) + _rr(-0.7, 0.7)
		var dir: Vector2 = Vector2(sin(ang), cos(ang))
		var p: Vector2 = _ppos + dir * dist
		if absf(p.x) > _half.x - 4.0 or absf(p.y) > _half.y - 4.0:
			continue
		if i < 10 and fwd.dot(dir) > 0.55 and dist < 70.0:
			continue
		if not _nav_free(p):
			continue
		_spawn_pt = p
		return true
	return false


# =====================================================================
# stats: ko rate, morale, adjustment (1 s)
# =====================================================================

func _tick_stats(step: float) -> void:
	_read_player()
	var kb = _opt(_battle, "kos", null)
	if kb != null and int(kb) > kos:
		_add_kills(int(kb) - kos)
	while _ko_times.size() > 0 and float(_ko_times[0]) < _now_t - 60.0:
		_ko_times.pop_front()
	var window: float = clampf(_now_t, 20.0, 60.0)
	ko_rate = float(_ko_times.size()) * 60.0 / window
	var ctrl: float = ko_rate if _now_t >= 20.0 else KO_TARGET
	var err: float = clampf((KO_TARGET - ctrl) / KO_TARGET, -1.0, 1.0)
	_adj = clampf(_adj + 0.02 * err * step, 0.55, 2.4)
	if ctrl > KO_HIGH and _phase != REST and _now_t - _rest_end_t > 15.0:
		_start_phase(REST)
	_morale_tick(step)
	_reserve_tick(step)
	var near: int = int(_sim.count_in_circle(1, _ppos, NEAR_RADIUS))
	_density = minf(1.0, float(near) / 30.0)


func _morale_tick(step: float) -> void:
	var cur: Array = [int(_sim.count(0)), int(_sim.count(1))]
	for t in range(2):
		var died: int = maxi(0, int(_prev_count[t]) - int(cur[t]) + int(_spawned_since[t]))
		_prev_count[t] = cur[t]
		_spawned_since[t] = 0
		if t == 0 and _res_on:
			_res_n = maxi(0, _res_n - died)
		var hist: Array = _death_hist[t]
		if died > 0:
			hist.append([_now_t, died])
		var sum: int = 0
		var keep: Array = []
		for h in hist:
			if float(h[0]) >= _now_t - 10.0:
				keep.append(h)
				sum += int(h[1])
		_death_hist[t] = keep
		_loss10[t] = sum
		if sum > 20:
			_morale_delta(t, -0.0015 * float(sum - 20) * step)
	_read_morale()
	for t in range(2):
		var m: float = float(morale[t])
		if m >= 0.3 and m < 1.0 and _now_t - float(_m_loss_t[t]) > 15.0:
			_sim.notify("morale", {"team": t, "delta": 0.006 * step})
		if m < ROUT:
			_rout_t[t] = float(_rout_t[t]) + step
			if float(_rout_t[t]) >= 18.0:
				_rout_t[t] = 0.0
				_sim.notify("morale", {"team": t, "delta": 0.35})
				_cmds.append({"type": "message", "text": "The enemy regroups!" if t == 1 else "Our troops rally!",
					"text_cn": "敵軍重整陣勢！" if t == 1 else "我軍士氣重振！",
					"kind": "warn" if t == 1 else "good"})
		else:
			_rout_t[t] = 0.0
		var band: String = _morale_band(m, str(_m_state[t]))
		if band != str(_m_state[t]):
			_morale_message(t, band)
			_m_state[t] = band
	_read_morale()


func _morale_message(team: int, band: String) -> void:
	if band == "rout":
		if team == 1:
			_cmds.append({"type": "message", "text": "The enemy army is routed!", "text_cn": "敵軍大潰！", "kind": "good"})
		else:
			_cmds.append({"type": "message", "text": "Our troops are breaking!", "text_cn": "我軍陣線動搖！", "kind": "bad"})
	elif band == "bold":
		if team == 1:
			_cmds.append({"type": "message", "text": "The enemy fights with new courage!", "text_cn": "敵軍士氣高漲！", "kind": "warn"})
		else:
			_cmds.append({"type": "message", "text": "Our soldiers are inspired!", "text_cn": "我軍士氣大振！", "kind": "good"})


# =====================================================================
# pacing (every frame)
# =====================================================================

func _rest_scale() -> float:
	var m: float = clampf(ko_rate / KO_TARGET, 0.6, 1.8) if _now_t >= 20.0 else 1.0
	if _hurt:
		m = maxf(m, 1.0) * 1.6
	return m


func _start_phase(p: int) -> void:
	if _phase == REST and p != REST:
		_rest_end_t = _now_t
	_phase = p
	_phase_t = 0.0
	if p == RAMP:
		_phase_len = _rr(20.0, 30.0)
	elif p == PEAK:
		_phase_len = _rr(20.0, 30.0)
		if _now_t - _last_peak_msg > 70.0 and _now_t > 10.0:
			_last_peak_msg = _now_t
			var pi := _peak_msg_i % PEAK_MESSAGES.size()
			_cmds.append({"type": "message", "text": PEAK_MESSAGES[pi], "text_cn": PEAK_MESSAGES_CN[pi], "kind": "warn"})
			_peak_msg_i += 1
	else:
		_phase_len = _rr(6.0, 12.0) * _rest_scale()
	pace_phase = PHASE_NAMES[p]
	_wave_cd = minf(_wave_cd, 2.0) if p == PEAK else _wave_cd
	if p == REST:
		_supply()


## A short rest brings rations when the player is hurt: no healing item exists in a battle, so the pacing gives one now and then.
func _supply() -> void:
	_read_player()
	if not _palive or _hp_ratio >= 0.7 or _now_t - _last_supply < 35.0:
		return
	_last_supply = _now_t
	var amount: float = 0.30 if _hp_ratio < 0.4 else 0.2
	_cmds.append({"type": "grant", "hp": amount, "gauge": 0.0})
	_cmds.append({"type": "message", "text": "Field rations: health restored.", "text_cn": "行軍乾糧：體力恢復！", "kind": "good"})


func _tick_pacing(dt: float) -> void:
	_phase_t += dt
	if _phase_t >= _phase_len:
		if _phase == RAMP:
			_start_phase(PEAK)
		elif _phase == PEAK:
			_start_phase(REST)
		else:
			_start_phase(RAMP)
	var frac: float = clampf(_phase_t / maxf(_phase_len, 0.001), 0.0, 1.0)
	var top: float = 0.8 if _hurt else 1.0
	if _phase == RAMP:
		_target_pressure = lerpf(0.5, 0.9 * (0.85 if _hurt else 1.0), frac)
	elif _phase == PEAK:
		_target_pressure = top
	else:
		_target_pressure = 0.25
	var k: float = 1.0 - exp(-dt / 1.2)
	pressure += (_target_pressure - pressure) * k
	_sim.set_pressure(pressure)
	_update_intensity()


func _update_intensity() -> void:
	var v: float = 0.6 * pressure + 0.4 * _density
	if _phase == REST:
		v = minf(v, 0.4)
	v = clampf(v, 0.0, 1.0)
	intensity = v
	if absf(v - _last_int_v) >= 0.04 and _now_t - _last_int_t >= 0.4 and _cmds.size() < 300:
		_last_int_v = v
		_last_int_t = _now_t
		_cmds.append({"type": "intensity", "value": v})

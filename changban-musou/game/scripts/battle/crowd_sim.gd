class_name CrowdSim
extends RefCounted
## Soldiers of both teams in flat arrays. No nodes. Squads with orders, tactics, attack slots, morale.
## Contract: docs/reports/ai.md (sections 3 and 7) and docs/reports/crowd_sim.md.
## Everything near the player runs every frame; far soldiers run on a slower schedule and move by plain integration in between.

enum S {OFF, IDLE, MOVE, ENGAGE, WINDUP, STRIKE, RECOVER, BLOCK, DRAW, SHOOT, HIT, STAGGER, AIR, DOWN, GETUP, DEAD, PANIC, CHEER}
enum K {SPEAR, SWORD, ARCHER, CAPTAIN}
enum O {HOLD, PATROL, ADVANCE, HUNT, BASE, FOLLOW, RETREAT, REGROUP, CHEER}       # strategic order of a squad
enum M {HOLD, MARCH, ENGAGE, RETREAT, CHEER}                                      # what the squad does now
enum T {SURROUND, LINE, FLANK, WALL, THRUST, VOLLEY}                              # tactic while engaged

# ---- tuning -----------------------------------------------------------------------------------------
const MIN_WINDUP := 0.45
const GRAVITY := 20.0
const BODY := 0.45
const FBASE := 1000                        # tgt >= FBASE means soldier (tgt - FBASE); 0..FBASE-1 means fighter index
const MAX_SQUADS := 128
const MAX_FIGHTERS := 16
const SQUAD_MAX := 14
const CORPSE_T := 3.0
const HIT_T := 0.07                        # time inside STRIKE when the blow lands
const SECTORS := 8
const TGRID := 6.0                         # target grid cell (m)
const GRID := 1.0                          # separation grid cell (m)
const K_NAME := ["spear", "sword", "archer", "captain"]
const K_HP := [40.0, 46.0, 34.0, 110.0]
const K_WALK := [1.9, 1.7, 2.0, 2.1]
const K_RUN := [4.3, 3.9, 4.7, 4.9]
const K_REACH := [2.35, 1.75, 0.0, 2.3]
const K_ARC := [36.0, 62.0, 0.0, 78.0]
const K_WIND := [0.60, 0.54, 0.90, 0.58]
const K_STRIKE := [0.24, 0.26, 0.22, 0.30]
const K_RECOVER := [0.62, 0.58, 0.55, 0.50]
const K_DMG := [2.6, 2.3, 2.2, 5.0]
const K_KNOCK := [3.5, 3.0, 0.0, 6.0]
const K_CD := [[2.0, 4.2], [2.2, 4.6], [2.6, 5.0], [1.1, 2.4]]
const K_RING := [[3.4, 9.0], [3.0, 8.0], [8.5, 15.0], [3.6, 8.0]]
const DIFF := {
	"easy": {"slots": 3, "interval": 1.5, "wind": 1.25, "cd": 1.5, "off_cap": 1, "off_wind": 0.95, "arch": 1, "vol_cd": 16.0, "vol_r": 2.8, "thrust": 0.0, "feint": 0.04, "block": 0.35},
	"normal": {"slots": 6, "interval": 0.8, "wind": 1.0, "cd": 1.0, "off_cap": 2, "off_wind": 0.85, "arch": 2, "vol_cd": 11.0, "vol_r": 3.2, "thrust": 0.3, "feint": 0.08, "block": 0.5},
	"hard": {"slots": 9, "interval": 0.55, "wind": 0.9, "cd": 0.78, "off_cap": 2, "off_wind": 0.8, "arch": 3, "vol_cd": 8.0, "vol_r": 3.5, "thrust": 0.45, "feint": 0.12, "block": 0.62},
	"nightmare": {"slots": 12, "interval": 0.38, "wind": 0.8, "cd": 0.46, "off_cap": 3, "off_wind": 0.75, "arch": 4, "vol_cd": 6.0, "vol_r": 3.8, "thrust": 0.6, "feint": 0.16, "block": 0.75}}

# ---- soldiers (flat arrays) ---------------------------------------------------------------------------
var n := 0
var groups: Array[Dictionary] = []
var active := PackedByteArray()
var team := PackedByteArray()
var kind := PackedByteArray()
var look := PackedByteArray()
var state := PackedByteArray()
var act := PackedByteArray()
var px := PackedFloat32Array()
var pz := PackedFloat32Array()
var vx := PackedFloat32Array()
var vz := PackedFloat32Array()
var y := PackedFloat32Array()
var vy := PackedFloat32Array()
var yaw := PackedFloat32Array()
var pitch := PackedFloat32Array()
var hp := PackedFloat32Array()
var last_hit_id := PackedInt32Array()
var phase := PackedFloat32Array()
var flash := PackedFloat32Array()
var seed_v := PackedFloat32Array()
var shield := PackedFloat32Array()
var timer := PackedFloat32Array()
var dur := PackedFloat32Array()
var sq := PackedInt32Array()
var tgt := PackedInt32Array()
var cool := PackedFloat32Array()
var ring := PackedFloat32Array()
var cang := PackedFloat32Array()
var cdir := PackedFloat32Array()
var courage := PackedFloat32Array()
var commit := PackedByteArray()
var fired := PackedByteArray()
var chain := PackedByteArray()
var offs := PackedByteArray()
var blk := PackedByteArray()
var em := PackedByteArray()
var mt := PackedFloat32Array()
var sect := PackedByteArray()
var slot_f := PackedInt32Array()
var rank := PackedInt32Array()
var off_a := PackedFloat32Array()
var off_r := PackedFloat32Array()
var idle_t := PackedFloat32Array()
var stuck_t := PackedFloat32Array()
var lastx := PackedFloat32Array()
var lastz := PackedFloat32Array()
var think_t := PackedFloat32Array()
var upd := PackedByteArray()
var last_t := PackedFloat32Array()
var gx := PackedFloat32Array()
var gz := PackedFloat32Array()
var panx := PackedFloat32Array()
var panz := PackedFloat32Array()
var bold_t := PackedFloat32Array()
var block_cd := PackedFloat32Array()
var hitc := PackedByteArray()
var hit_t := PackedFloat32Array()
var sync_t := PackedFloat32Array()
var tagv := PackedInt32Array()
var speed_s := PackedFloat32Array()

var kos := 0
var morale := PackedFloat32Array([1.0, 1.0])
var pressure := 0.6
var difficulty := "normal"
var rng := RandomNumberGenerator.new()
var nav: NavMap = null
var campaign: Dictionary = {}

# ---- squads -------------------------------------------------------------------------------------------
var q_on := PackedByteArray()
var q_team := PackedByteArray()
var q_order := PackedByteArray()
var q_mode := PackedByteArray()
var q_tactic := PackedByteArray()
var q_name: Array[String] = []
var q_base: Array[String] = []
var q_follow: Array[String] = []
var q_gx := PackedFloat32Array()
var q_gz := PackedFloat32Array()
var q_ax := PackedFloat32Array()
var q_az := PackedFloat32Array()
var q_cx := PackedFloat32Array()
var q_cz := PackedFloat32Array()
var q_hr := PackedFloat32Array()
var q_dx := PackedFloat32Array()
var q_dz := PackedFloat32Array()
var q_n := PackedInt32Array()
var q_sx := PackedFloat32Array()
var q_sz := PackedFloat32Array()
var q_sn := PackedInt32Array()
var q_t := PackedFloat32Array()
var q_tact_t := PackedFloat32Array()
var q_vol_t := PackedFloat32Array()
var q_field := PackedInt32Array()
var q_gf := PackedInt32Array()
var q_phase := PackedFloat32Array()
var q_leader := PackedInt32Array()
var q_until := PackedFloat32Array()
var q_speed := PackedFloat32Array()
var q_formation := PackedByteArray()
var q_delay := PackedFloat32Array()
var q_kinds := PackedInt32Array()
var q_ka := PackedInt32Array()
var q_avoid := PackedByteArray()
var q_ex := PackedFloat32Array()
var q_ez := PackedFloat32Array()
var q_line_t := PackedFloat32Array()

# ---- state of the step -------------------------------------------------------------------------------
var _t := 0.0
var _frame := 0
var _diff: Dictionary = DIFF["normal"]
var _slots := 6
var _bases: Array = []
var _fires: Array = []
var _stealth := 1.0
var _view := Vector2.ZERO
var _vfwd := Vector2(0.0, 1.0)
var _vcos := 0.55
var _view_set := false
var _events: Array = []
var _free: Array[PackedInt32Array] = []
var _rout := PackedByteArray([0, 0])
var _tags := {}
var _head := PackedInt32Array()
var _next := PackedInt32Array()
var _gw := 1
var _gh := 1
var _thead := PackedInt32Array()
var _tnext := PackedInt32Array()
var _tw := 1
var _th := 1
var _min_x := -100.0
var _min_z := -80.0
var _max_x := 100.0
var _max_z := 80.0

# fighters of this step
var _nf := 0
var _fobj: Array = []
var _fx := PackedFloat32Array()
var _fz := PackedFloat32Array()
var _fvx := PackedFloat32Array()
var _fvz := PackedFloat32Array()
var _fr := PackedFloat32Array()
var _ft := PackedByteArray()
var _fa := PackedByteArray()
var _fp := PackedByteArray()
var _fatk := PackedByteArray()
var _fslot := PackedInt32Array()
var _fsect := PackedInt32Array()
var _foff := PackedInt32Array()
var _farch := PackedInt32Array()
var _fnext := PackedFloat32Array()
var _fnext_a := PackedFloat32Array()
var _fidle := PackedFloat32Array()          # seconds since an enemy soldier last went in against this fighter
var _focus := Vector2.ZERO
var _pi := -1                  # index of the player fighter or -1

# scratch results of target search
var _tx := 0.0
var _tz := 0.0
var _td := 0.0

# arrows and volleys
var _ar_t := PackedFloat32Array()
var _ar_x := PackedFloat32Array()
var _ar_z := PackedFloat32Array()
var _ar_team := PackedByteArray()
var _ar_dmg := PackedFloat32Array()
var _ar_tgt := PackedInt32Array()
var _ar_src := PackedInt32Array()
var _vo_t := PackedFloat32Array()
var _vo_x := PackedFloat32Array()
var _vo_z := PackedFloat32Array()
var _vo_r := PackedFloat32Array()
var _vo_team := PackedByteArray()
var _vo_n := PackedInt32Array()

# counts and telemetry
var _cnt := PackedInt32Array()
var _stats_t := 0.0
var _st := {}
var _ev_budget := 0
var _last_call_t := -99.0
var heat := 0.0                    # noise of the fight near the player: pulls in the squads that hold and patrol
var last_spawn := PackedInt32Array()        # slots made by the last spawn_wave call
var debug := false
var _dbg: Array = []
var thinks := 0
var updates := 0

# ---- setup -----------------------------------------------------------------------------------------------

func setup(cfg: Dictionary, nav_map: NavMap, seed_value: int) -> void:
	rng.seed = seed_value
	nav = nav_map
	campaign = cfg.get("campaign", {})
	difficulty = str(cfg.get("difficulty", "normal"))
	_diff = DIFF.get(difficulty, DIFF["normal"])
	_slots = int(_diff["slots"])
	var map: Dictionary = campaign.get("map", {})
	var size: Array = map.get("size", [200, 160])
	_min_x = -float(size[0]) * 0.5
	_max_x = float(size[0]) * 0.5
	_min_z = -float(size[1]) * 0.5
	_max_z = float(size[1]) * 0.5
	if nav != null:
		_min_x = nav.min_x
		_max_x = nav.max_x
		_min_z = nav.min_z
		_max_z = nav.max_z
	_gw = int(ceilf((_max_x - _min_x) / GRID)) + 3
	_gh = int(ceilf((_max_z - _min_z) / GRID)) + 3
	_head.resize(_gw * _gh)
	_tw = int(ceilf((_max_x - _min_x) / TGRID)) + 2
	_th = int(ceilf((_max_z - _min_z) / TGRID)) + 2
	_thead.resize(_tw * _th * 2)
	_cnt.resize(8)
	_set_bases_from(campaign.get("bases", []))
	_init_squads()
	_init_fighter_arrays()
	var sol: Dictionary = campaign.get("soldiers", {})
	var looks: Dictionary = cfg.get("looks", {})
	_allocate(sol, int(cfg.get("reserve", sol.get("reserve", 60))), looks)
	_place_initial(sol)
	_recount()

func _init_squads() -> void:
	for a in [q_on, q_team, q_order, q_mode, q_tactic, q_formation, q_avoid]:
		a.resize(MAX_SQUADS)
		a.fill(0)
	for a in [q_gx, q_gz, q_ax, q_az, q_cx, q_cz, q_hr, q_dx, q_dz, q_sx, q_sz, q_t, q_tact_t, q_vol_t, q_phase, q_until, q_speed, q_delay, q_ex, q_ez, q_line_t]:
		a.resize(MAX_SQUADS)
		a.fill(0.0)
	for a in [q_n, q_sn, q_field, q_gf, q_leader]:
		a.resize(MAX_SQUADS)
		a.fill(-1)
	q_kinds.resize(MAX_SQUADS * 4)
	q_ka.resize(MAX_SQUADS * 4)
	q_name.resize(MAX_SQUADS)
	q_base.resize(MAX_SQUADS)
	q_follow.resize(MAX_SQUADS)
	q_speed.fill(1.0)

func _init_fighter_arrays() -> void:
	for a in [_fx, _fz, _fvx, _fvz, _fr, _fnext, _fnext_a, _fidle]:
		a.resize(MAX_FIGHTERS)
		a.fill(0.0)
	for a in [_ft, _fa, _fp, _fatk]:
		a.resize(MAX_FIGHTERS)
		a.fill(0)
	_fslot.resize(MAX_FIGHTERS)
	_foff.resize(MAX_FIGHTERS)
	_farch.resize(MAX_FIGHTERS)
	_fsect.resize(MAX_FIGHTERS * SECTORS)

## Slots are fixed per group (team, kind). Reinforcements reuse free slots of the same group.
func _allocate(sol: Dictionary, reserve: int, looks: Dictionary) -> void:
	var mix_def: Dictionary = sol.get("mix", {"spear": 0.5, "sword": 0.27, "archer": 0.13, "captain": 0.1})
	var want := [[0.0, 0.0, 0.0, 0.0], [0.0, 0.0, 0.0, 0.0]]
	var n_enemy := float(sol.get("enemy", 100))
	var n_ally := float(sol.get("ally", 20))
	var field_ally := maxf(n_ally, float(sol.get("reserve_field", 0)))
	var garr_sum := [0.0, 0.0]
	for g in sol.get("garrisons", []):
		var gd: Dictionary = g
		var tm := int(gd.get("team", 1))
		var cnt := float(gd.get("count", 0))
		garr_sum[tm] = float(garr_sum[tm]) + cnt
		var mx: Dictionary = gd.get("mix", mix_def)
		var tot := _mix_total(mx)
		for k in 4:
			want[tm][k] += cnt * float(mx.get(K_NAME[k], 0.0)) / tot
	var tot_def := _mix_total(mix_def)
	var rest_e := maxf(0.0, n_enemy - float(garr_sum[1])) + float(reserve)
	var rest_a := maxf(0.0, field_ally - float(garr_sum[0])) + maxf(10.0, n_ally * 0.25)
	for k in 4:
		var r := float(mix_def.get(K_NAME[k], 0.0)) / tot_def
		want[1][k] += rest_e * r
		want[0][k] += rest_a * r
	var total := 0
	var counts: Array = [[0, 0, 0, 0], [0, 0, 0, 0]]
	for t in 2:
		for k in 4:
			var c := int(ceilf(float(want[t][k]) * 1.06))
			if float(want[t][k]) > 0.0:
				c += 2
			counts[t][k] = c
			total += c
	n = total
	for a in [active, team, kind, look, state, act, commit, fired, chain, offs, blk, em, sect, upd, hitc, last_hit_id]:
		a.resize(n)
		a.fill(0)
	for a in [px, pz, vx, vz, y, vy, yaw, pitch, hp, phase, flash, seed_v, shield, timer, dur, cool, ring, cang, cdir, courage, mt, off_a, off_r, idle_t, stuck_t,
			lastx, lastz, think_t, last_t, gx, gz, panx, panz, bold_t, block_cd, hit_t, sync_t, speed_s]:
		a.resize(n)
		a.fill(0.0)
	for a in [sq, tgt, slot_f, rank, tagv]:
		a.resize(n)
		a.fill(-1)
	_next.resize(n)
	_tnext.resize(n)
	_free.clear()
	for t in 2:
		for k in 4:
			_free.append(PackedInt32Array())
	var i := 0
	for t in 2:
		for k in 4:
			var slots := PackedInt32Array()
			for c in int(counts[t][k]):
				team[i] = t
				kind[i] = k
				look[i] = int(looks.get(str(t), looks.get(t, t)))
				seed_v[i] = rng.randf()
				slots.append(i)
				i += 1
			if slots.size() > 0:
				groups.append({"team": t, "look": int(looks.get(str(t), looks.get(t, t))), "kind": k, "slots": slots})
			var fr := PackedInt32Array()
			for j in range(slots.size() - 1, -1, -1):
				fr.append(slots[j])
			_free[t * 4 + k] = fr

func _mix_total(mx: Dictionary) -> float:
	var s := 0.0
	for k in 4:
		s += float(mx.get(K_NAME[k], 0.0))
	return maxf(s, 0.0001)

func _set_bases_from(arr: Array) -> void:
	_bases.clear()
	for b in arr:
		var bd: Dictionary = b
		var p: Variant = bd.get("pos", [0, 0])
		var pos2 := Vector2(float(p[0]), float(p[1])) if p is Array else (p as Vector2)
		var owner: Variant = bd.get("owner", -1)
		var ow := -1
		if owner is String:
			ow = 1 if owner == "enemy" else (0 if owner == "player" else -1)
		else:
			ow = int(owner)
		_bases.append({"id": str(bd.get("id", "")), "pos": pos2, "radius": float(bd.get("radius", 9.0)), "owner": ow})

func _base_of(id: String) -> int:
	for k in _bases.size():
		if _bases[k]["id"] == id:
			return k
	return -1

func set_bases(bases: Array) -> void:
	_bases.clear()
	for b in bases:
		var bd: Dictionary = b
		var p: Variant = bd.get("pos", Vector2.ZERO)
		var pos2 := Vector2(float(p[0]), float(p[1])) if p is Array else (p as Vector2)
		var ow: Variant = bd.get("owner", -1)
		var owner := -1
		if ow is String:
			owner = 1 if ow == "enemy" else (0 if ow == "player" else -1)
		else:
			owner = int(ow)
		_bases.append({"id": str(bd.get("id", "")), "pos": pos2, "radius": float(bd.get("radius", 9.0)), "owner": owner})

func _place_initial(sol: Dictionary) -> void:
	var start: Dictionary = campaign.get("start", {})
	var sp: Array = start.get("pos", [0.0, 0.0])
	var spos := Vector2(float(sp[0]), float(sp[1]))
	var mix_def: Dictionary = sol.get("mix", {"spear": 0.5, "sword": 0.27, "archer": 0.13, "captain": 0.1})
	var placed := [0, 0]
	for g in sol.get("garrisons", []):
		var gd: Dictionary = g
		var tm := int(gd.get("team", 1))
		var center := spos
		var base_id := str(gd.get("base", ""))
		var bi := _base_of(base_id) if base_id != "" else -1
		if bi >= 0:
			center = _bases[bi]["pos"]
		elif gd.has("pos"):
			var gp: Array = gd["pos"]
			center = Vector2(float(gp[0]), float(gp[1]))
		var spread := float(gd.get("spread", 8.0))
		var order := _order_id(str(gd.get("order", "hold")))
		var opts := {"mix": gd.get("mix", mix_def), "order": gd.get("order", "hold"), "spread": spread, "squad": str(gd.get("squad", "")), "base": base_id, "quiet": true}
		placed[tm] = int(placed[tm]) + _spawn_group(tm, center, int(gd.get("count", 10)), opts, order)
	# the rest: field armies
	var n_enemy := int(sol.get("enemy", 100))
	var n_ally := int(sol.get("ally", 20))
	var left_e := maxi(0, n_enemy - int(placed[1]))
	var left_a := maxi(0, n_ally - int(placed[0]))
	_place_field(1, left_e, spos, mix_def)
	_place_field(0, left_a, spos, mix_def)

func _place_field(tm: int, num: int, spos: Vector2, mix: Dictionary) -> void:
	if num <= 0:
		return
	# Enemy: a big share stands near the player's start in groups, the rest holds the map and the bases of their side.
	# Ally: stands around the start and follows.
	var mid := Vector2((_min_x + _max_x) * 0.5, (_min_z + _max_z) * 0.5)
	var done := 0
	var owned: Array = []
	for b in _bases:
		if int(b["owner"]) == tm:
			owned.append(b)
	if tm == 0:
		done += _spawn_group(0, spos, num, {"mix": mix, "order": "follow", "spread": 12.0, "follow": "player", "quiet": true}, O.FOLLOW)
		return
	var near_n := int(num * 0.55)
	var ring_squads := maxi(1, int(ceilf(float(near_n) / 10.0)))
	for s in ring_squads:
		var a := (float(s) / float(ring_squads)) * TAU + rng.randf_range(-0.3, 0.3)
		var d := rng.randf_range(24.0, 48.0)
		var c := spos + Vector2(cos(a), sin(a)) * d
		var cnt := mini(10, near_n - done)
		if cnt <= 0:
			break
		var q_delay_s := rng.randf_range(0.0, 8.0)
		done += _spawn_group(1, c, cnt, {"mix": mix, "order": "hunt", "spread": 7.0, "delay": q_delay_s, "quiet": true}, O.HUNT)
	var rest := num - done
	var k := 0
	while rest > 0:
		var cnt2 := mini(10, rest)
		var c2 := mid
		var order := O.PATROL
		var base_id := ""
		if not owned.is_empty():
			var ob: Dictionary = owned[k % owned.size()]
			c2 = (ob["pos"] as Vector2) + Vector2(rng.randf_range(-6.0, 6.0), rng.randf_range(-6.0, 6.0))
			order = O.HOLD
			base_id = str(ob["id"])
		else:
			c2 = Vector2(rng.randf_range(_min_x * 0.7, _max_x * 0.7), rng.randf_range(_min_z * 0.7, _max_z * 0.7))
		var got := _spawn_group(1, c2, cnt2, {"mix": mix, "order": "hold" if order == O.HOLD else "patrol", "spread": 7.0, "base": base_id, "quiet": true}, order)
		if got <= 0:
			break
		rest -= got
		k += 1

# ---- public API ------------------------------------------------------------------------------------------

func set_view(pos: Vector2, forward: Vector2, half_fov_deg := 42.0) -> void:
	_view = pos
	_vfwd = forward.normalized() if forward.length_squared() > 0.0001 else Vector2(0.0, 1.0)
	_vcos = cos(deg_to_rad(minf(half_fov_deg + 10.0, 80.0)))
	_view_set = true

func set_pressure(p: float) -> void:
	pressure = clampf(p, 0.0, 1.0)

func count(tm: int, kd := -1) -> int:
	var c := 0
	for k in 4:
		if kd < 0 or kd == k:
			c += _cnt[tm * 4 + k]
	return c

func count_in_circle(tm: int, c: Vector2, r: float, kd := -1) -> int:
	var r2 := r * r
	var k := 0
	for i in n:
		if active[i] == 0 or team[i] != tm or hp[i] <= 0.0 or state[i] == S.DEAD:
			continue
		if kd >= 0 and kind[i] != kd:
			continue
		var dx := px[i] - c.x
		var dz := pz[i] - c.y
		if dx * dx + dz * dz <= r2:
			k += 1
	return k

func nearest_soldier(tm: int, p: Vector2, r: float) -> int:
	var best := -1
	var bd := r * r
	for i in n:
		if active[i] == 0 or team[i] != tm or hp[i] <= 0.0 or state[i] >= S.AIR and state[i] != S.PANIC and state[i] != S.CHEER:
			continue
		var dx := px[i] - p.x
		var dz := pz[i] - p.y
		var d2 := dx * dx + dz * dz
		if d2 < bd:
			bd = d2
			best = i
	return best

func pos_of(i: int) -> Vector2:
	return Vector2(px[i], pz[i])

func vel_of(i: int) -> Vector2:
	return Vector2(vx[i], vz[i])

func speed_of(i: int) -> float:
	return sqrt(vx[i] * vx[i] + vz[i] * vz[i])

func tag_of(i: int) -> String:
	for k in _tags:
		if int(_tags[k]) == tagv[i]:
			return str(k)
	return ""

func alive_slot(i: int) -> bool:
	return i >= 0 and i < n and active[i] == 1 and hp[i] > 0.0 and state[i] != S.DEAD

func _recount() -> void:
	_cnt.fill(0)
	for i in n:
		if active[i] == 1 and hp[i] > 0.0 and state[i] != S.DEAD:
			_cnt[team[i] * 4 + kind[i]] += 1

func notify(event: String, info: Dictionary) -> void:
	match event:
		"musou":
			var c: Vector2 = info.get("pos", _focus)
			var r := float(info.get("radius", 14.0)) + 6.0
			var tm := 1 - int(info.get("team", 0))
			var r2 := r * r
			var pc := 0
			for i in n:
				if active[i] == 0 or team[i] != tm or hp[i] <= 0.0 or state[i] >= S.AIR and state[i] != S.CHEER and state[i] != S.PANIC:
					continue
				var dx := px[i] - c.x
				var dz := pz[i] - c.y
				if dx * dx + dz * dz < r2 and rng.randf() < 0.75 - courage[i] * 0.5 - (0.25 if kind[i] == K.CAPTAIN else 0.0):
					_panic(i, c.x, c.y, rng.randf_range(2.0, 3.6))
					pc += 1
			morale[tm] = clampf(morale[tm] - 0.03, 0.0, 1.0)
			if pc > 0:
				_ev({"type": "panic", "pos": c, "dir": Vector2.ZERO, "i": -1, "team": tm, "count": pc})
		"officer_defeated":
			var c2: Vector2 = info.get("pos", _focus)
			var tm2 := int(info.get("team", 1))
			var pc2 := 0
			for i in n:
				if active[i] == 0 or hp[i] <= 0.0 or state[i] >= S.AIR and state[i] != S.CHEER and state[i] != S.PANIC:
					continue
				var dx2 := px[i] - c2.x
				var dz2 := pz[i] - c2.y
				var d2 := dx2 * dx2 + dz2 * dz2
				if team[i] == tm2 and d2 < 900.0:
					if rng.randf() < 0.55 - courage[i] * 0.4 - (0.2 if kind[i] == K.CAPTAIN else 0.0):
						_panic(i, c2.x, c2.y, rng.randf_range(2.5, 4.5))
						pc2 += 1
				elif team[i] != tm2 and d2 < 625.0 and state[i] != S.PANIC and rng.randf() < 0.5:
					_set_state(i, S.CHEER, rng.randf_range(1.2, 2.2))
					act[i] = rng.randi() % 2
			morale[tm2] = clampf(morale[tm2] - 0.10, 0.0, 1.0)
			morale[1 - tm2] = clampf(morale[1 - tm2] + 0.05, 0.0, 1.0)
			if pc2 > 0:
				_ev({"type": "panic", "pos": c2, "dir": Vector2.ZERO, "i": -1, "team": tm2, "count": pc2})
		"base_captured":
			var tm3 := int(info.get("team", 0))
			morale[tm3] = clampf(morale[tm3] + 0.06, 0.0, 1.0)
			morale[1 - tm3] = clampf(morale[1 - tm3] - 0.06, 0.0, 1.0)
			var bi := _base_of(str(info.get("id", "")))
			if bi >= 0:
				_bases[bi]["owner"] = tm3
				var bp: Vector2 = _bases[bi]["pos"]
				var br: float = float(_bases[bi]["radius"]) + 10.0
				for q in MAX_SQUADS:
					if q_on[q] == 1 and q_team[q] != tm3 and Vector2(q_cx[q], q_cz[q]).distance_to(bp) < br:
						_order_squad_id(q, O.RETREAT, {"time": 20.0})
		"morale":
			var t4 := int(info.get("team", 1))
			morale[t4] = clampf(morale[t4] + float(info.get("delta", 0.0)), 0.0, 1.0)
		"call":
			_call_troops(info)
		"fire":
			_fires.append({"pos": info.get("pos", Vector2.ZERO), "r": float(info.get("radius", 6.0)), "end": _t + float(info.get("time", 10.0))})
		"stealth":
			if bool(info.get("on", false)) and bool(info.get("disguised", false)):
				_stealth = lerpf(0.2, 1.0, clampf(float(info.get("alert", 0.0)) / 100.0, 0.0, 1.0))
			else:
				_stealth = 1.0
		_:
			pass

func _call_troops(info: Dictionary) -> void:
	var tm := int(info.get("team", 1))
	var c: Vector2 = info.get("pos", _focus)
	var want := int(info.get("count", 12))
	var f_idx := -1
	var tf: Variant = info.get("target", null)
	if tf != null:
		for k in _nf:
			if _fobj[k] == tf:
				f_idx = k
	_ev({"type": "call", "pos": c, "dir": Vector2.ZERO, "i": -1, "team": tm})
	var got := 0
	for q in MAX_SQUADS:
		if got >= want:
			break
		if q_on[q] == 0 or q_team[q] != tm or q_mode[q] == M.RETREAT:
			continue
		if Vector2(q_cx[q], q_cz[q]).distance_to(c) > 45.0:
			continue
		q_order[q] = O.HUNT
		q_mode[q] = M.ENGAGE
		q_gf[q] = f_idx
		q_until[q] = _t + 14.0
		q_delay[q] = 0.0
		got += maxi(q_n[q], 1)

func order_team(tm: int, order: String, params := {}) -> void:
	if order == "cheer":
		_ev({"type": "cheer", "pos": _focus, "dir": Vector2.ZERO, "i": -1, "team": tm})
	for q in MAX_SQUADS:
		if q_on[q] == 1 and q_team[q] == tm:
			_order_squad_id(q, _order_id(order), params)

func order_squad(name: String, order: String, params := {}) -> void:
	for q in MAX_SQUADS:
		if q_on[q] == 1 and q_name[q] == name:
			if order == "morale":
				var delta := float(params.get("delta", 0.0))
				if delta < 0.0:
					_squad_fear(q, -delta)
			else:
				_order_squad_id(q, _order_id(order), params)

func _squad_fear(q: int, amount: float) -> void:
	for i in n:
		if active[i] == 1 and sq[i] == q and hp[i] > 0.0 and state[i] < S.AIR:
			if rng.randf() < clampf(amount * 0.02, 0.0, 1.0) * (1.2 - courage[i]):
				_panic(i, q_cx[q], q_cz[q], rng.randf_range(2.0, 4.0))

func _order_id(s: String) -> int:
	match s:
		"hold", "defend", "guard":
			return O.HOLD
		"patrol", "roam":
			return O.PATROL
		"advance", "goto", "march":
			return O.ADVANCE
		"hunt", "charge", "attack":
			return O.HUNT
		"base":
			return O.BASE
		"follow":
			return O.FOLLOW
		"retreat", "abandon", "flee":
			return O.RETREAT
		"regroup":
			return O.REGROUP
		"cheer":
			return O.CHEER
	return O.HUNT

func _order_squad_id(q: int, order: int, params: Dictionary) -> void:
	q_order[q] = order
	q_until[q] = 0.0
	q_gf[q] = -1
	q_delay[q] = 0.0
	if params.has("pos") and params["pos"] != null:
		var p: Variant = params["pos"]
		var v := Vector2(float(p[0]), float(p[1])) if p is Array else (p as Vector2)
		q_gx[q] = v.x
		q_gz[q] = v.y
		if order == O.HOLD:
			q_ax[q] = v.x
			q_az[q] = v.y
	if params.has("base") and str(params["base"]) != "":
		var bi := _base_of(str(params["base"]))
		q_base[q] = str(params["base"])
		if bi >= 0:
			var bp: Vector2 = _bases[bi]["pos"]
			q_gx[q] = bp.x
			q_gz[q] = bp.y
			if order == O.HOLD or order == O.BASE:
				q_ax[q] = bp.x
				q_az[q] = bp.y
				q_hr[q] = float(_bases[bi]["radius"]) * 0.8
	if params.has("follow"):
		q_follow[q] = str(params["follow"])
	if order == O.RETREAT:
		var away := Vector2(q_cx[q], q_cz[q]) - _focus
		if away.length_squared() < 1.0:
			away = Vector2(0.0, -1.0)
		var tp := Vector2(q_cx[q], q_cz[q]) + away.normalized() * 220.0
		q_gx[q] = clampf(tp.x, _min_x + 1.0, _max_x - 1.0)
		q_gz[q] = clampf(tp.y, _min_z + 1.0, _max_z - 1.0)
		q_mode[q] = M.RETREAT
		q_until[q] = _t + float(params.get("time", 60.0))
	elif order == O.CHEER:
		q_mode[q] = M.CHEER
	elif order == O.HOLD:
		q_mode[q] = M.HOLD
	elif order == O.REGROUP:
		q_order[q] = O.HOLD
		q_mode[q] = M.MARCH
	else:
		q_mode[q] = M.MARCH
	q_field[q] = -1

## Spawns soldiers of a wave. opts: mix, order, base, follow, pos (advance goal), spread, squad, kind, formation, speed, avoid_fire, tag.
func spawn_wave(tm: int, pos: Vector2, num: int, opts := {}) -> int:
	var order := _order_id(str(opts.get("order", "hunt")))
	return _spawn_group(tm, pos, num, opts, order)

func _spawn_group(tm: int, center: Vector2, num: int, opts: Dictionary, order: int) -> int:
	var mix: Dictionary = opts.get("mix", {"spear": 0.5, "sword": 0.27, "archer": 0.13, "captain": 0.1})
	if opts.has("kind"):
		var kn := str(opts["kind"])
		mix = {"spear": 1.0} if kn == "rider" else {kn: 1.0}
	var spread := float(opts.get("spread", 4.0 + sqrt(float(num)) * 1.4))
	var total := 0
	var guard := 0
	last_spawn = PackedInt32Array()
	while total < num and guard < 40:
		guard += 1
		var cnt := mini(SQUAD_MAX, num - total)
		var q := _new_squad(tm, order, opts)
		if q < 0:
			break
		# centre of this squad: the first one at the centre, others around it
		var cc := center
		if guard > 1:
			var a := rng.randf() * TAU
			cc = center + Vector2(cos(a), sin(a)) * rng.randf_range(spread * 0.5, spread * 1.2)
		var made := 0
		var kinds := _roll_kinds(mix, cnt)
		var leader := -1
		for k in kinds:
			var p := Vector2.ZERO
			if nav != null:
				p = nav.random_free(rng, cc, 0.0, spread, BODY + 0.5)
			else:
				var a2 := rng.randf() * TAU
				p = cc + Vector2(cos(a2), sin(a2)) * sqrt(rng.randf()) * spread
			var i := _take_slot(tm, int(k))
			if i < 0:
				continue
			_init_soldier(i, q, p, made)
			last_spawn.append(i)
			if opts.has("tag"):
				tagv[i] = _tag_id(str(opts["tag"]))
			if int(k) == K.CAPTAIN and leader < 0:
				leader = i
			made += 1
		if made <= 0:
			q_on[q] = 0
			break
		q_leader[q] = leader
		total += made
		_fill_squad(q, cc, opts, order)
	_recount()
	return total

func _tag_id(s: String) -> int:
	if not _tags.has(s):
		_tags[s] = _tags.size() + 1
	return int(_tags[s])

func _roll_kinds(mix: Dictionary, cnt: int) -> Array:
	var tot := _mix_total(mix)
	var out: Array = []
	var acc := [0.0, 0.0, 0.0, 0.0]
	for j in cnt:
		# systematic sampling keeps small squads close to the mix
		var best := 0
		var bv := -1.0e9
		for k in 4:
			acc[k] += float(mix.get(K_NAME[k], 0.0)) / tot
			if float(acc[k]) > bv:
				bv = float(acc[k])
				best = k
		acc[best] -= 1.0
		out.append(best)
	return out

func _take_slot(tm: int, kd: int) -> int:
	var order := [kd, K.SPEAR, K.SWORD, K.CAPTAIN, K.ARCHER]
	for k in order:
		var fr: PackedInt32Array = _free[tm * 4 + int(k)]
		if fr.size() > 0:
			var i := fr[fr.size() - 1]
			fr.resize(fr.size() - 1)
			return i
	# no free slot: recycle the oldest corpse of this team and kind
	var best := -1
	var bt := -1.0
	for i in n:
		if active[i] == 1 and team[i] == tm and kind[i] == kd and state[i] == S.DEAD and timer[i] > bt:
			bt = timer[i]
			best = i
	if best >= 0:
		active[best] = 0
	return best

func _new_squad(tm: int, order: int, opts: Dictionary) -> int:
	for q in MAX_SQUADS:
		if q_on[q] == 0:
			q_on[q] = 1
			q_team[q] = tm
			q_order[q] = order
			q_mode[q] = M.HOLD
			q_tactic[q] = T.SURROUND
			q_name[q] = str(opts.get("squad", ""))
			q_base[q] = str(opts.get("base", ""))
			q_follow[q] = str(opts.get("follow", ""))
			q_n[q] = 0
			q_sn[q] = 0
			q_sx[q] = 0.0
			q_sz[q] = 0.0
			q_t[q] = rng.randf() * 0.25
			q_tact_t[q] = 0.0
			q_vol_t[q] = rng.randf_range(3.0, 8.0)
			q_field[q] = -1
			q_gf[q] = -1
			q_leader[q] = -1
			q_until[q] = 0.0
			q_phase[q] = rng.randf() * TAU
			q_speed[q] = float(opts.get("speed", 1.0))
			q_formation[q] = 1 if str(opts.get("formation", "blob")) == "line" else 0
			q_delay[q] = float(opts.get("delay", 0.0))
			q_avoid[q] = 1 if bool(opts.get("avoid_fire", false)) else 0
			q_hr[q] = float(opts.get("spread", 8.0)) + 2.0
			for k in 4:
				q_kinds[q * 4 + k] = 0
			return q
	return -1

func _fill_squad(q: int, c: Vector2, opts: Dictionary, order: int) -> void:
	q_cx[q] = c.x
	q_cz[q] = c.y
	q_ax[q] = c.x
	q_az[q] = c.y
	q_gx[q] = c.x
	q_gz[q] = c.y
	var base_id := str(opts.get("base", ""))
	if base_id != "":
		var bi := _base_of(base_id)
		if bi >= 0:
			var bp: Vector2 = _bases[bi]["pos"]
			q_ax[q] = bp.x
			q_az[q] = bp.y
			q_gx[q] = bp.x
			q_gz[q] = bp.y
			q_hr[q] = maxf(float(opts.get("spread", 8.0)), float(_bases[bi]["radius"]) * 0.8)
	if opts.has("pos") and opts["pos"] != null:
		var gp: Variant = opts["pos"]
		var gv := Vector2(float(gp[0]), float(gp[1])) if gp is Array else (gp as Vector2)
		q_gx[q] = gv.x
		q_gz[q] = gv.y
	if opts.has("goal") and opts["goal"] is String and str(opts["goal"]) != "player" and _base_of(str(opts["goal"])) >= 0:
		var gb: Vector2 = _bases[_base_of(str(opts["goal"]))]["pos"]
		q_gx[q] = gb.x
		q_gz[q] = gb.y
	if opts.has("goal") and opts["goal"] != null:
		var gg: Variant = opts["goal"]
		if gg is Array or gg is Vector2:
			var gv2 := Vector2(float(gg[0]), float(gg[1])) if gg is Array else (gg as Vector2)
			q_gx[q] = gv2.x
			q_gz[q] = gv2.y
	var to := Vector2(q_gx[q], q_gz[q]) - c
	if to.length_squared() < 1.0:
		to = _focus - c
	if to.length_squared() < 1.0:
		to = Vector2(0.0, 1.0)
	to = to.normalized()
	q_dx[q] = to.x
	q_dz[q] = to.y
	q_n[q] = _count_squad(q)
	q_mode[q] = M.HOLD if order == O.HOLD else M.MARCH
	if order == O.RETREAT:
		_order_squad_id(q, O.RETREAT, {})
	for i in n:
		if sq[i] == q:
			yaw[i] = atan2(to.x, to.y)

func _count_squad(q: int) -> int:
	var c := 0
	for i in n:
		if sq[i] == q and active[i] == 1:
			c += 1
	return c

func _init_soldier(i: int, q: int, p: Vector2, r: int) -> void:
	var kd: int = kind[i]
	active[i] = 1
	state[i] = S.IDLE
	act[i] = 0
	px[i] = p.x
	pz[i] = p.y
	vx[i] = 0.0
	vz[i] = 0.0
	y[i] = 0.0
	vy[i] = 0.0
	pitch[i] = 0.0
	hp[i] = float(K_HP[kd])
	last_hit_id[i] = 0
	flash[i] = 0.0
	shield[i] = 0.0
	timer[i] = rng.randf() * 2.0
	dur[i] = 0.0
	sq[i] = q
	tgt[i] = -1
	var cd: Array = K_CD[kd]
	cool[i] = rng.randf_range(float(cd[0]), float(cd[1])) * 0.6
	var rg: Array = K_RING[kd]
	ring[i] = lerpf(float(rg[0]), float(rg[1]), sqrt(rng.randf()))
	cang[i] = rng.randf() * TAU
	cdir[i] = 1.0 if rng.randf() < 0.5 else -1.0
	courage[i] = 0.25 + rng.randf() * 0.7 + (0.25 if kd == K.CAPTAIN else 0.0)
	commit[i] = 0
	fired[i] = 0
	chain[i] = 0
	offs[i] = 0
	em[i] = 0
	mt[i] = 0.0
	sect[i] = 0
	slot_f[i] = -1
	rank[i] = r
	off_a[i] = rng.randf() * TAU
	off_r[i] = sqrt(rng.randf())
	idle_t[i] = rng.randf() * 1.5
	stuck_t[i] = 0.0
	lastx[i] = p.x
	lastz[i] = p.y
	think_t[i] = rng.randf() * 0.2
	upd[i] = 1
	last_t[i] = _t
	gx[i] = p.x
	gz[i] = p.y
	bold_t[i] = 0.0
	block_cd[i] = 0.0
	hitc[i] = 0
	hit_t[i] = -9.0
	sync_t[i] = 0.0
	tagv[i] = -1
	yaw[i] = rng.randf() * TAU
	speed_s[i] = 1.0 + (rng.randf() - 0.5) * 0.14
	q_kinds[q * 4 + kd] += 1

# ---- step ------------------------------------------------------------------------------------------------------

func step(dt: float, fighters: Array) -> Array:
	if dt <= 0.0:
		return []
	dt = minf(dt, 0.1)
	_t += dt
	_frame += 1
	_ev_budget = 10
	_cache_fighters(fighters)
	if nav != null:
		nav.pump(200)
	_build_grid()
	if _frame % 4 == 1:
		_build_tgrid()
	_count_slots(dt)
	_squads_tick(dt)
	_cnt.fill(0)
	var near2 := 40.0 * 40.0
	var mid2 := 75.0 * 75.0
	for i in n:
		if active[i] == 0:
			continue
		var st: int = state[i]
		timer[i] += dt
		var fl := flash[i]
		if fl > 0.0:
			flash[i] = maxf(0.0, fl - dt * 7.0)
		if st == S.DEAD:
			if timer[i] > CORPSE_T:
				_free_slot(i)
				continue
			_dead_step(i, dt)
			continue
		if hp[i] > 0.0:
			_cnt[team[i] * 4 + kind[i]] += 1
			var qq: int = sq[i]
			if qq >= 0:
				q_sx[qq] += px[i]
				q_sz[qq] += pz[i]
				q_sn[qq] += 1
				q_ka[qq * 4 + kind[i]] += 1
				if kind[i] == K.CAPTAIN and q_leader[qq] < 0:
					q_leader[qq] = i
		px[i] += vx[i] * dt
		pz[i] += vz[i] * dt
		var per: int = upd[i]
		if per > 1 and (i + _frame) % per != 0:
			continue
		var dti := dt if per == 1 else minf(_t - last_t[i], 0.25)
		last_t[i] = _t
		_update(i, dti)
		# schedule: distance class from the focus (cheap)
		if per > 1 or (i + _frame) % 8 == 0:
			var dx := px[i] - _focus.x
			var dz := pz[i] - _focus.y
			var d2 := dx * dx + dz * dz
			upd[i] = 1 if d2 < near2 else (3 if d2 < mid2 else 6)
	_step_arrows()
	_step_volleys()
	_morale_tick(dt)
	_stats_tick(dt)
	var out := _events
	_events = []
	return out

func _cache_fighters(fighters: Array) -> void:
	_nf = mini(fighters.size(), MAX_FIGHTERS)
	_fobj = fighters
	_pi = -1
	for k in _nf:
		var f: Variant = fighters[k]
		var p: Vector2 = f.pos2()
		var v: Vector2 = f.vel2() if f.has_method("vel2") else Vector2.ZERO
		_fx[k] = p.x
		_fz[k] = p.y
		_fvx[k] = v.x
		_fvz[k] = v.y
		_fr[k] = float(f.radius) if "radius" in f else 0.45
		_ft[k] = int(f.team)
		_fa[k] = 1 if f.alive() else 0
		_fp[k] = 1 if bool(f.player) else 0
		var ph := str(f.phase) if "phase" in f else "idle"
		_fatk[k] = 1 if ph == "attack" or ph == "musou" else 0
		if _fp[k] == 1 and _pi < 0:
			_pi = k
	if _pi >= 0:
		_focus = Vector2(_fx[_pi], _fz[_pi])
		if not _view_set:
			var fw: Vector2 = _fobj[_pi].forward2()
			_view = _focus - fw * 7.0
			_vfwd = fw
	elif _nf > 0:
		_focus = Vector2(_fx[0], _fz[0])

func _build_grid() -> void:
	_head.fill(-1)
	for i in n:
		if active[i] == 0:
			continue
		var st: int = state[i]
		if st == S.AIR or st == S.DEAD or st == S.DOWN:
			continue
		var c := _gcell(px[i], pz[i])
		_next[i] = _head[c]
		_head[c] = i

func _gcell(x: float, z: float) -> int:
	return clampi(int((x - _min_x) / GRID) + 1, 1, _gw - 2) + clampi(int((z - _min_z) / GRID) + 1, 1, _gh - 2) * _gw

func _build_tgrid() -> void:
	_thead.fill(-1)
	for i in n:
		if active[i] == 0:
			continue
		var st: int = state[i]
		if st == S.DEAD or hp[i] <= 0.0:
			continue
		var c := _tcell(px[i], pz[i]) + team[i] * _tw * _th
		_tnext[i] = _thead[c]
		_thead[c] = i

func _tcell(x: float, z: float) -> int:
	return clampi(int((x - _min_x) / TGRID), 0, _tw - 1) + clampi(int((z - _min_z) / TGRID), 0, _th - 1) * _tw

func _count_slots(dt: float) -> void:
	_fslot.fill(0)
	_fsect.fill(0)
	_foff.fill(0)
	_farch.fill(0)
	for i in n:
		if commit[i] == 1 and active[i] == 1:
			var f := slot_f[i]
			if f >= 0 and f < MAX_FIGHTERS:
				_fslot[f] += 1
				_fsect[f * SECTORS + sect[i]] += 1
				if offs[i] == 1:
					_foff[f] += 1
		var st: int = state[i]
		if (st == S.DRAW or st == S.SHOOT) and active[i] == 1:
			var f2 := tgt[i]
			if f2 >= 0 and f2 < MAX_FIGHTERS:
				_farch[f2] += 1
	for k in MAX_FIGHTERS:
		if _fslot[k] > 0 or _farch[k] > 0:
			_fidle[k] = 0.0
		else:
			_fidle[k] += dt

func _free_slot(i: int) -> void:
	_release(i)
	active[i] = 0
	state[i] = S.OFF
	_free[team[i] * 4 + kind[i]].append(i)

# ---- squads -------------------------------------------------------------------------------------------------------

func _squads_tick(dt: float) -> void:
	# the sums of the last frame become centroids and counts; squads think every 0.25 s
	for q in MAX_SQUADS:
		if q_on[q] == 0:
			continue
		var c: int = q_sn[q]
		q_n[q] = c
		if c > 0:
			q_cx[q] = q_sx[q] / float(c)
			q_cz[q] = q_sz[q] / float(c)
		for k in 4:
			q_kinds[q * 4 + k] = q_ka[q * 4 + k]
			q_ka[q * 4 + k] = 0
		q_sx[q] = 0.0
		q_sz[q] = 0.0
		q_sn[q] = 0
		q_t[q] -= dt
		if q_t[q] <= 0.0:
			q_t[q] = 0.25
			_squad_think(q)
		q_leader[q] = -1

func _squad_think(q: int) -> void:
	var c: int = q_n[q]
	if c == 0:
		if _t > 1.0:
			q_on[q] = 0
		return
	var tm: int = q_team[q]
	var cx := q_cx[q]
	var cz := q_cz[q]
	if q_delay[q] > 0.0:
		q_delay[q] -= 0.25
		return
	# nearest enemy fighter and nearest enemy squad
	var ef := -1
	var ed := 1.0e9
	for k in _nf:
		if _fa[k] == 1 and _ft[k] != tm:
			var dx := _fx[k] - cx
			var dz := _fz[k] - cz
			var d := sqrt(dx * dx + dz * dz)
			if _fp[k] == 1:
				d *= 0.85 * (1.0 if tm == 1 else 1.0)
			if d < ed:
				ed = d
				ef = k
	if tm == 1 and _stealth < 0.9 and ef >= 0 and _fp[ef] == 1:
		ed /= maxf(_stealth, 0.05)
	var order: int = q_order[q]
	var mode: int = q_mode[q]
	var trig := q_hr[q] + 14.0 + minf(heat * 2.0, 34.0)
	var es := -1
	var esd := 1.0e9
	if tm == 0 or order == O.HOLD or order == O.PATROL:
		# allies look for enemy soldiers; holders look for intruders of any kind
		var cs := _near_soldier_xz(cx, cz, 1 - tm, 18.0)
		if cs >= 0:
			es = cs
			esd = _td
	# fire avoidance
	if q_avoid[q] == 1:
		pass
	# time-limited override (call, retreat)
	if q_until[q] > 0.0 and _t > q_until[q]:
		q_until[q] = 0.0
		if order == O.RETREAT:
			q_order[q] = O.HOLD
			q_ax[q] = cx
			q_az[q] = cz
			order = O.HOLD
			mode = M.HOLD
		elif order == O.HUNT and q_gf[q] >= 0:
			q_gf[q] = -1
	if _rout[tm] == 1 and order != O.CHEER:
		mode = M.RETREAT
		var away := Vector2(cx, cz) - _focus
		if away.length_squared() < 1.0:
			away = Vector2(0.0, 1.0)
		var tp := Vector2(cx, cz) + away.normalized() * 220.0
		q_gx[q] = clampf(tp.x, _min_x + 1.0, _max_x - 1.0)
		q_gz[q] = clampf(tp.y, _min_z + 1.0, _max_z - 1.0)
		q_mode[q] = mode
		return
	match order:
		O.HOLD:
			if ef >= 0 and ed < trig or es >= 0 and esd < trig:
				mode = M.ENGAGE
			elif mode == M.ENGAGE and (ef < 0 or ed > trig * 1.4) and (es < 0 or esd > trig * 1.4):
				mode = M.MARCH
				q_gx[q] = q_ax[q]
				q_gz[q] = q_az[q]
			elif mode == M.MARCH and Vector2(cx, cz).distance_to(Vector2(q_ax[q], q_az[q])) < q_hr[q] * 0.5 + 2.0:
				mode = M.HOLD
		O.PATROL:
			if ef >= 0 and ed < trig or es >= 0 and esd < trig:
				mode = M.ENGAGE
			else:
				if mode == M.ENGAGE:
					mode = M.MARCH
				if mode == M.HOLD or mode == M.MARCH and Vector2(cx, cz).distance_to(Vector2(q_gx[q], q_gz[q])) < 3.0:
					var a := rng.randf() * TAU
					var r := rng.randf_range(10.0, 26.0)
					var np := Vector2(q_ax[q] + cos(a) * r, q_az[q] + sin(a) * r)
					np = nav.nearest_free(np, BODY) if nav != null else np
					q_gx[q] = np.x
					q_gz[q] = np.y
					mode = M.MARCH
		O.ADVANCE, O.BASE, O.REGROUP:
			var gd := Vector2(cx, cz).distance_to(Vector2(q_gx[q], q_gz[q]))
			if ef >= 0 and ed < 14.0 or es >= 0 and esd < 10.0:
				mode = M.ENGAGE
			elif gd < 3.0 + sqrt(float(c)):
				mode = M.HOLD
				if order != O.BASE:
					q_ax[q] = q_gx[q]
					q_az[q] = q_gz[q]
				else:
					q_ax[q] = q_gx[q]
					q_az[q] = q_gz[q]
			else:
				mode = M.MARCH
		O.HUNT:
			if ef >= 0:
				if q_gf[q] >= 0 and q_gf[q] < _nf and _fa[q_gf[q]] == 1:
					ef = q_gf[q]
				q_gx[q] = _fx[ef]
				q_gz[q] = _fz[ef]
				mode = M.ENGAGE if ed < 28.0 else M.MARCH
			elif es >= 0 or tm == 0:
				var sg := _nearest_enemy_squad(q)
				if sg >= 0:
					q_gx[q] = q_cx[sg]
					q_gz[q] = q_cz[sg]
				mode = M.MARCH
			else:
				mode = M.HOLD
		O.FOLLOW:
			var fi := _fighter_by_id(q_follow[q])
			if fi >= 0:
				q_gx[q] = _fx[fi] - _fvx[fi] * 0.3
				q_gz[q] = _fz[fi] - _fvz[fi] * 0.3
				q_ax[q] = q_gx[q]
				q_az[q] = q_gz[q]
			if ef >= 0 and ed < 16.0 or es >= 0 and esd < 10.0:
				mode = M.ENGAGE
			else:
				var gd2 := Vector2(cx, cz).distance_to(Vector2(q_gx[q], q_gz[q]))
				mode = M.MARCH if gd2 > q_hr[q] + 4.0 else M.HOLD
		O.RETREAT:
			mode = M.RETREAT
		O.CHEER:
			mode = M.CHEER
	q_mode[q] = mode
	if mode == M.ENGAGE:
		if ef >= 0 and (es < 0 or ed < esd + 8.0):
			q_ex[q] = _fx[ef]
			q_ez[q] = _fz[ef]
		elif es >= 0:
			q_ex[q] = px[es]
			q_ez[q] = pz[es]
		else:
			q_ex[q] = q_gx[q]
			q_ez[q] = q_gz[q]
	# heading for formations
	var to_x := q_gx[q] - cx
	var to_z := q_gz[q] - cz
	if mode == M.ENGAGE:
		to_x = q_ex[q] - cx
		to_z = q_ez[q] - cz
	var tl := sqrt(to_x * to_x + to_z * to_z)
	if tl > 1.0:
		q_dx[q] = to_x / tl
		q_dz[q] = to_z / tl
	q_gf[q] = ef if mode == M.ENGAGE and ef >= 0 else q_gf[q]
	# flow field when the straight way is blocked
	if nav != null and mode == M.MARCH:
		var gdist := Vector2(cx, cz).distance_to(Vector2(q_gx[q], q_gz[q]))
		if gdist > 6.0 and not nav.line_clear(Vector2(cx, cz), Vector2(q_gx[q], q_gz[q])):
			q_field[q] = nav.field_for(Vector2(q_gx[q], q_gz[q]))
		else:
			q_field[q] = -1
	else:
		q_field[q] = -1
	# tactics while engaged with a fighter
	if mode == M.ENGAGE and ef >= 0:
		q_tact_t[q] -= 0.25
		if q_tact_t[q] <= 0.0:
			_pick_tactic(q)
		if q_tactic[q] == T.VOLLEY or q_kinds[q * 4 + K.ARCHER] >= 3:
			_volley_think(q, ef, ed)
	q_phase[q] += 0.25 * 0.18 * (1.0 if q % 2 == 0 else -1.0)

func _fighter_by_id(id: String) -> int:
	if id == "":
		return -1
	for k in _nf:
		var f: Variant = _fobj[k]
		if id == "player":
			if _fp[k] == 1:
				return k
		elif "officer_id" in f and str(f.officer_id) == id:
			return k
	return -1

func _nearest_enemy_squad(q: int) -> int:
	var best := -1
	var bd := 1.0e12
	for o in MAX_SQUADS:
		if q_on[o] == 1 and q_team[o] != q_team[q] and q_n[o] > 0:
			var dx := q_cx[o] - q_cx[q]
			var dz := q_cz[o] - q_cz[q]
			var d := dx * dx + dz * dz
			if d < bd:
				bd = d
				best = o
	return best

func _pick_tactic(q: int) -> void:
	q_tact_t[q] = rng.randf_range(5.0, 10.0)
	var k_sw: int = q_kinds[q * 4 + K.SWORD]
	var k_sp: int = q_kinds[q * 4 + K.SPEAR]
	var k_ar: int = q_kinds[q * 4 + K.ARCHER]
	var tot := maxi(1, q_n[q])
	var w_surround := 3.0
	var w_line := 1.0 if tot >= 5 else 0.0
	var w_flank := 1.2 if tot >= 4 and q_team[q] == 1 else 0.0
	var w_wall := 2.5 if k_sw >= 3 else 0.0
	var w_thrust := 1.8 * float(_diff["thrust"]) * 3.0 if k_sp >= 2 else 0.0
	var w_volley := 3.0 if k_ar >= 3 else 0.0
	var total := w_surround + w_line + w_flank + w_wall + w_thrust + w_volley
	var r := rng.randf() * total
	var pick := T.SURROUND
	if r < w_surround:
		pick = T.SURROUND
	elif r < w_surround + w_line:
		pick = T.LINE
	elif r < w_surround + w_line + w_flank:
		pick = T.FLANK
	elif r < w_surround + w_line + w_flank + w_wall:
		pick = T.WALL
	elif r < w_surround + w_line + w_flank + w_wall + w_thrust:
		pick = T.THRUST
	else:
		pick = T.VOLLEY
	q_tactic[q] = pick
	if pick == T.LINE:
		q_line_t[q] = _t + rng.randf_range(2.2, 3.4)

func _volley_think(q: int, ef: int, ed: float) -> void:
	if _t < q_vol_t[q]:
		return
	if ed < 7.0 or ed > 24.0:
		return
	if _vo_t.size() >= 6:
		return
	# the archers of this squad that are free
	var cnt := 0
	for i in n:
		if sq[i] == q and kind[i] == K.ARCHER and active[i] == 1 and (state[i] == S.ENGAGE or state[i] == S.IDLE or state[i] == S.MOVE) and hp[i] > 0.0:
			cnt += 1
	if cnt < 3:
		return
	var vcap := int(_diff["arch"]) * 2
	var used := 0
	for k in _nf:
		used += _farch[k]
	if used + cnt > vcap + 3:
		return
	q_vol_t[q] = _t + float(_diff["vol_cd"]) * rng.randf_range(0.8, 1.3)
	var delay := rng.randf_range(1.25, 1.6) * (1.0 if difficulty != "nightmare" else 0.9)
	# aim at where the target stands now, with a little lead against a runner
	var tx := _fx[ef] + _fvx[ef] * 0.35
	var tz := _fz[ef] + _fvz[ef] * 0.35
	var r := float(_diff["vol_r"])
	var land_t := _t + delay
	_vo_t.append(land_t)
	_vo_x.append(tx)
	_vo_z.append(tz)
	_vo_r.append(r)
	_vo_team.append(q_team[q])
	_vo_n.append(cnt)
	var centre := Vector2(tx, tz)
	_ev({"type": "volley", "pos": centre, "dir": Vector2.ZERO, "i": -1, "radius": r, "delay": delay, "count": cnt * 3, "phase": "warn", "dmg": 5.0})
	var left := cnt
	for i in n:
		if left <= 0:
			break
		if sq[i] == q and kind[i] == K.ARCHER and active[i] == 1 and (state[i] == S.ENGAGE or state[i] == S.IDLE or state[i] == S.MOVE) and hp[i] > 0.0:
			_release(i)
			tgt[i] = ef
			_set_state(i, S.DRAW, delay)
			act[i] = 1
			sync_t[i] = land_t
			left -= 1

# ---- target search ----------------------------------------------------------------------------------------------------

## Nearest alive soldier of team `tm` around (x, z) within r (r <= TGRID). Sets _td; returns the index or -1.
func _near_soldier_xz(x: float, z: float, tm: int, r: float) -> int:
	var cx := clampi(int((x - _min_x) / TGRID), 0, _tw - 1)
	var cz := clampi(int((z - _min_z) / TGRID), 0, _th - 1)
	var base := tm * _tw * _th
	var best := -1
	var bd := r * r
	for gz2 in range(maxi(cz - 1, 0), mini(cz + 2, _th)):
		for gx2 in range(maxi(cx - 1, 0), mini(cx + 2, _tw)):
			var j := _thead[base + gx2 + gz2 * _tw]
			while j != -1:
				if active[j] == 1 and hp[j] > 0.0:
					var dx := px[j] - x
					var dz := pz[j] - z
					var d2 := dx * dx + dz * dz
					if d2 < bd:
						bd = d2
						best = j
				j = _tnext[j]
	_td = sqrt(bd) if best >= 0 else 1.0e9
	return best

func _offscreen(x: float, z: float) -> bool:
	var dx := x - _view.x
	var dz := z - _view.y
	var d2 := dx * dx + dz * dz
	if d2 < 0.5:
		return false
	var dotv := (dx * _vfwd.x + dz * _vfwd.y) / sqrt(d2)
	return dotv < _vcos or d2 > 55.0 * 55.0

# ---- per soldier ---------------------------------------------------------------------------------------------------------

func _set_state(i: int, st: int, d := 0.0) -> void:
	state[i] = st
	timer[i] = 0.0
	dur[i] = d
	fired[i] = 0

func _release(i: int) -> void:
	if commit[i] == 1:
		commit[i] = 0
		var f := slot_f[i]
		if f >= 0 and f < MAX_FIGHTERS:
			_fslot[f] = maxi(0, _fslot[f] - 1)
			var s := f * SECTORS + sect[i]
			_fsect[s] = maxi(0, _fsect[s] - 1)
			if offs[i] == 1:
				_foff[f] = maxi(0, _foff[f] - 1)
		slot_f[i] = -1
		offs[i] = 0

func _panic(i: int, fromx: float, fromz: float, secs: float) -> void:
	if state[i] >= S.AIR and state[i] != S.CHEER and state[i] != S.PANIC:
		return
	_release(i)
	tgt[i] = -1
	panx[i] = fromx
	panz[i] = fromz
	_set_state(i, S.PANIC, secs)
	act[i] = 0
	shield[i] = 0.0

func _update(i: int, dt: float) -> void:
	updates += 1
	var st: int = state[i]
	var kd: int = kind[i]
	var x := px[i]
	var z := pz[i]
	var wx := 0.0              # desired velocity
	var wz := 0.0
	var face := true           # turn toward movement or target
	var fx := 0.0              # facing direction wanted (0,0 = movement)
	var fz := 0.0
	var smooth := 8.0
	match st:
		S.IDLE, S.MOVE, S.ENGAGE:
			think_t[i] -= dt
			if think_t[i] <= 0.0:
				think_t[i] = rng.randf_range(0.12, 0.28) * (1.0 if upd[i] == 1 else 2.5)
				_think(i)
				if active[i] == 0:
					return
				st = state[i]
			if st == S.IDLE or st == S.MOVE or st == S.ENGAGE:
				_move_wish(i, dt)
				wx = _wx
				wz = _wz
				fx = _fx_face
				fz = _fz_face
		S.WINDUP:
			var tw := tgt[i]
			if tw >= 0 and _target_xz(tw):
				fx = _tx - x
				fz = _tz - z
			if timer[i] >= dur[i]:
				_begin_strike(i)
			smooth = 14.0
		S.STRIKE:
			if fired[i] == 0 and timer[i] >= HIT_T:
				fired[i] = 1
				_resolve_strike(i)
			if timer[i] >= dur[i]:
				_end_strike(i)
			smooth = 14.0
		S.RECOVER:
			if timer[i] >= dur[i]:
				_release(i)
				var cd: Array = K_CD[kd]
				cool[i] = rng.randf_range(float(cd[0]), float(cd[1])) * float(_diff["cd"]) * _cool_scale(i)
				_set_state(i, S.ENGAGE, 0.0)
			smooth = 14.0
		S.BLOCK:
			var tb := tgt[i]
			if tb >= 0 and _target_xz(tb):
				fx = _tx - x
				fz = _tz - z
			if timer[i] >= dur[i]:
				shield[i] = 0.0
				block_cd[i] = rng.randf_range(0.7, 1.6)
				_set_state(i, S.ENGAGE, 0.0)
			smooth = 14.0
		S.DRAW:
			var td := tgt[i]
			if td >= 0 and _target_xz(td):
				fx = _tx - x
				fz = _tz - z
			if timer[i] >= dur[i]:
				_shoot(i)
			smooth = 14.0
		S.SHOOT:
			if timer[i] >= dur[i]:
				var cda: Array = K_CD[K.ARCHER]
				cool[i] = rng.randf_range(float(cda[0]), float(cda[1])) * float(_diff["cd"]) * _cool_scale(i)
				_set_state(i, S.ENGAGE, 0.0)
			smooth = 14.0
		S.HIT:
			var f := exp(-5.0 * dt)
			vx[i] *= f
			vz[i] *= f
			if timer[i] >= dur[i]:
				_set_state(i, S.ENGAGE, 0.0)
				cool[i] = maxf(cool[i], 0.3)
			face = false
		S.STAGGER:
			var f2 := exp(-4.0 * dt)
			vx[i] *= f2
			vz[i] *= f2
			if timer[i] >= dur[i]:
				shield[i] = 1.0 if kd == K.SWORD else 0.0
				_set_state(i, S.ENGAGE, 0.0)
			face = false
		S.AIR:
			vy[i] -= GRAVITY * dt
			y[i] += vy[i] * dt
			if y[i] <= 0.0 and vy[i] < 0.0:
				y[i] = 0.0
				vy[i] = 0.0
				if hp[i] <= 0.0:
					_die(i)
				else:
					_set_state(i, S.DOWN, rng.randf_range(0.7, 1.1))
			face = false
		S.DOWN:
			var f3 := exp(-6.0 * dt)
			vx[i] *= f3
			vz[i] *= f3
			if timer[i] >= dur[i]:
				_set_state(i, S.GETUP, 0.75)
			face = false
		S.GETUP:
			vx[i] = 0.0
			vz[i] = 0.0
			if timer[i] >= dur[i]:
				_set_state(i, S.ENGAGE, 0.0)
				cool[i] = maxf(cool[i], 0.4)
				hitc[i] = 0
			face = false
		S.PANIC:
			var dx := x - panx[i]
			var dz := z - panz[i]
			var l := sqrt(dx * dx + dz * dz)
			if l < 0.01:
				dx = 1.0
				dz = 0.0
				l = 1.0
			wx = dx / l * 5.2
			wz = dz / l * 5.2
			if timer[i] >= dur[i]:
				_set_state(i, S.MOVE, 0.0)
				hitc[i] = 0
				if _rout[team[i]] == 1:
					_panic(i, _focus.x, _focus.y, rng.randf_range(2.5, 4.0))
		S.CHEER:
			vx[i] *= 0.9
			vz[i] *= 0.9
			if timer[i] >= dur[i]:
				if q_mode[sq[i]] == M.CHEER:
					_set_state(i, S.CHEER, rng.randf_range(2.0, 3.5))
					act[i] = rng.randi() % 2
				else:
					_set_state(i, S.IDLE, 0.0)
			face = false
	# velocity and facing
	var grounded := st < S.HIT or st == S.PANIC or st == S.CHEER
	if grounded:
		var k := 1.0 - exp(-smooth * dt)
		vx[i] += (wx - vx[i]) * k
		vz[i] += (wz - vz[i]) * k
		var sp2 := vx[i] * vx[i] + vz[i] * vz[i]
		var want_yaw := yaw[i]
		var have := false
		if fx * fx + fz * fz > 0.0001:
			want_yaw = atan2(fx, fz)
			have = true
		elif sp2 > 0.09 and face:
			want_yaw = atan2(vx[i], vz[i])
			have = true
		if have:
			var turn := 1.0 - exp(-(11.0 if st == S.WINDUP or st == S.DRAW else 8.0) * dt)
			yaw[i] = lerp_angle(yaw[i], want_yaw, turn)
		var sp := sqrt(sp2)
		var cycle := 2.86 if sp > 2.6 else (1.2 if sp > 0.75 else 0.55)
		phase[i] = fmod(phase[i] + TAU * dt * (sp / cycle if sp > 0.2 else 0.0), TAU)
		_collide(i)
	elif st != S.DEAD:
		var p2 := px[i]
		var p3 := pz[i]
		if nav != null and (_frame + i) % 2 == 0:
			var q2 := nav.clamp_pos(Vector2(p2, p3), BODY)
			px[i] = q2.x
			pz[i] = q2.y
		else:
			px[i] = clampf(p2, _min_x + 0.5, _max_x - 0.5)
			pz[i] = clampf(p3, _min_z + 0.5, _max_z - 0.5)

func _cool_scale(i: int) -> float:
	# the pressure of the Director shortens or lengthens the pause; a captain nearby makes soldiers bolder
	var s := lerpf(1.55, 0.62, pressure)
	if bold_t[i] > _t:
		s *= 0.55
	var tm: int = team[i]
	if morale[tm] > 0.8:
		s *= 0.85
	return s

func _collide(i: int) -> void:
	var x := px[i]
	var z := pz[i]
	var pushx := 0.0
	var pushz := 0.0
	# other soldiers (half of them each frame)
	if (i + _frame) & 1 == 0:
		var c := _gcell(x, z)
		for oz in range(-1, 2):
			for ox in range(-1, 2):
				var j := _head[c + ox + oz * _gw]
				while j != -1:
					if j != i:
						var dx := x - px[j]
						var dz := z - pz[j]
						var l2 := dx * dx + dz * dz
						if l2 < 0.81:
							if l2 > 0.0001:
								var l := sqrt(l2)
								var pu := (0.9 - l) / l
								pushx += dx * pu
								pushz += dz * pu
							else:
								pushx += 0.4
								pushz += 0.3
					j = _next[j]
		x += pushx * 0.5
		z += pushz * 0.5
	# fighters
	for k in _nf:
		if _fa[k] == 0:
			continue
		var fdx := x - _fx[k]
		var fdz := z - _fz[k]
		var r := _fr[k] + 0.42
		var fl2 := fdx * fdx + fdz * fdz
		if fl2 < r * r:
			var fl := sqrt(fl2)
			if fl > 0.001:
				x = _fx[k] + fdx / fl * r
				z = _fz[k] + fdz / fl * r
			else:
				x += r
	# obstacles
	if nav != null:
		var q := nav.clamp_pos(Vector2(x, z), BODY)
		x = q.x
		z = q.y
	else:
		x = clampf(x, _min_x + 0.5, _max_x - 0.5)
		z = clampf(z, _min_z + 0.5, _max_z - 0.5)
	px[i] = x
	pz[i] = z

func _target_xz(t: int) -> bool:
	if t >= FBASE:
		var j := t - FBASE
		if j >= n or active[j] == 0 or hp[j] <= 0.0:
			return false
		_tx = px[j]
		_tz = pz[j]
		return true
	if t < 0 or t >= _nf or _fa[t] == 0:
		return false
	_tx = _fx[t]
	_tz = _fz[t]
	return true

var _wx := 0.0
var _wz := 0.0
var _fx_face := 0.0
var _fz_face := 0.0

# Chooses a target and the high level behaviour. Called 4 to 8 times per second per soldier.
func _think(i: int) -> void:
	thinks += 1
	var tm: int = team[i]
	var kd: int = kind[i]
	var q: int = sq[i]
	var x := px[i]
	var z := pz[i]
	var mode: int = q_mode[q]
	cool[i] -= 0.2 if upd[i] == 1 else 0.5
	block_cd[i] = maxf(0.0, block_cd[i] - 0.2)
	if kd == K.ARCHER:
		pass
	# fire zones: step out
	if not _fires.is_empty():
		for fz_ in _fires:
			var fp: Vector2 = fz_["pos"]
			var fr: float = float(fz_["r"])
			if _t < float(fz_["end"]) and (fp.x - x) * (fp.x - x) + (fp.y - z) * (fp.y - z) < fr * fr and state[i] < S.HIT:
				_panic(i, fp.x, fp.y, 1.4)
				return
	# --- target
	var t := -1
	if mode == M.CHEER:
		tgt[i] = -1
		_release(i)
		_set_state(i, S.CHEER, rng.randf_range(1.8, 3.2))
		act[i] = rng.randi() % 2
		return
	if mode == M.RETREAT:
		tgt[i] = -1
		_release(i)
		gx[i] = q_gx[q]
		gz[i] = q_gz[q]
		state[i] = S.MOVE
		act[i] = 0
		if nav != null and nav.edge_dist(Vector2(x, z)) < 2.5:
			_free_slot(i)
		return
	var fb := -1
	var fd := 1.0e9
	for k in _nf:
		if _fa[k] == 1 and _ft[k] != tm:
			var dx := _fx[k] - x
			var dz := _fz[k] - z
			var d := sqrt(dx * dx + dz * dz)
			if tm == 1 and _fp[k] == 1:
				d *= 0.8
				if _stealth < 0.9:
					d /= maxf(_stealth, 0.05)
			if d < fd:
				fd = d
				fb = k
	var sj := _near_soldier_xz(x, z, 1 - tm, TGRID)
	var sd := _td
	var engage_r := 30.0 if tm == 1 else 14.0
	if mode == M.ENGAGE:
		engage_r += 12.0
	if fb >= 0 and fd < engage_r and mode != M.HOLD:
		t = fb
		if tm == 0 and sj >= 0 and sd < 4.0:
			t = FBASE + sj
		elif tm == 1 and sj >= 0 and sd < 2.2 and fd > 9.0:
			t = FBASE + sj
	elif sj >= 0 and (mode != M.HOLD or sd < 5.5):
		t = FBASE + sj
	elif fb >= 0 and fd < engage_r:
		t = fb
	if t >= 0:
		# a soldier keeps its attacking target
		if commit[i] == 1 and tgt[i] >= 0 and tgt[i] < FBASE and _target_xz(tgt[i]):
			t = tgt[i]
		tgt[i] = t
		if state[i] != S.ENGAGE:
			state[i] = S.ENGAGE
			timer[i] = 0.0
		_decide_engage(i, t)
	else:
		tgt[i] = -1
		_release(i)
		_goal_from_squad(i, q, mode)
		if state[i] == S.ENGAGE:
			state[i] = S.MOVE
	# near the player nobody stands still for long: a small shuffle
	if state[i] == S.IDLE:
		idle_t[i] += 0.2
		if idle_t[i] > 1.0 + seed_v[i] * 0.8:
			idle_t[i] = 0.0
			var a := rng.randf() * TAU
			var r := rng.randf_range(0.7, 1.6)
			gx[i] = x + cos(a) * r
			gz[i] = z + sin(a) * r
			mt[i] = rng.randf_range(0.7, 1.1)
			state[i] = S.MOVE
			act[i] = 0
	else:
		idle_t[i] = 0.0

func _goal_from_squad(i: int, q: int, mode: int) -> void:
	var order: int = q_order[q]
	var x := px[i]
	var z := pz[i]
	match mode:
		M.HOLD:
			if state[i] == S.MOVE and mt[i] > 0.0:
				return        # a shuffle step in progress
			var r: float = q_hr[q] * off_r[i] + 0.5
			gx[i] = q_ax[q] + cos(off_a[i]) * r
			gz[i] = q_az[q] + sin(off_a[i]) * r
			if state[i] != S.MOVE or mt[i] <= 0.0:
				var dx := gx[i] - x
				var dz := gz[i] - z
				if dx * dx + dz * dz < 1.5:
					if state[i] != S.IDLE:
						state[i] = S.IDLE
						timer[i] = 0.0
				else:
					state[i] = S.MOVE
					act[i] = 0
		M.MARCH:
			# formation slot behind or beside the squad goal
			var ux: float = q_dx[q]
			var uz: float = q_dz[q]
			var cols := maxi(3, int(sqrt(float(maxi(q_n[q], 1)) * 1.6)))
			var rk := rank[i]
			var lat := (float(rk % cols) - float(cols - 1) * 0.5) * 1.35
			var depth := -float(int(rk / float(cols))) * 1.4
			if q_formation[q] == 1:
				cols = maxi(q_n[q], 1)
				lat = (float(rk % cols) - float(cols - 1) * 0.5) * 1.5
				depth = 0.0
			var cx: float = q_cx[q]
			var cz: float = q_cz[q]
			var gox: float = q_gx[q]
			var goz: float = q_gz[q]
			var gd := sqrt((gox - cx) * (gox - cx) + (goz - cz) * (goz - cz))
			# soldiers walk toward the goal with their own offset; far from it they follow the squad centroid
			var fx_ := gox + (-uz) * lat + ux * depth
			var fz_ := goz + ux * lat + uz * depth
			if gd > 12.0:
				fx_ = cx + ux * 6.0 + (-uz) * lat + ux * depth
				fz_ = cz + uz * 6.0 + ux * lat + uz * depth
			gx[i] = fx_
			gz[i] = fz_
			if state[i] == S.IDLE or state[i] == S.ENGAGE:
				state[i] = S.MOVE
				act[i] = 0
		M.ENGAGE:
			gx[i] = q_ex[q]
			gz[i] = q_ez[q]
			if state[i] == S.IDLE or state[i] == S.ENGAGE:
				state[i] = S.MOVE
				act[i] = 0
		_:
			gx[i] = q_gx[q]
			gz[i] = q_gz[q]
			if state[i] == S.IDLE or state[i] == S.ENGAGE:
				state[i] = S.MOVE
	if order == O.HOLD and mode == M.HOLD:
		pass

## Chooses what an engaged soldier does with target t: approach, ring, feint, request an attack slot, block, shoot.
func _decide_engage(i: int, t: int) -> void:
	if not _target_xz(t):
		tgt[i] = -1
		return
	var kd: int = kind[i]
	var x := px[i]
	var z := pz[i]
	var d := sqrt((_tx - x) * (_tx - x) + (_tz - z) * (_tz - z))
	if state[i] >= S.WINDUP and state[i] <= S.SHOOT:
		return
	# a wall between the soldier and its target: walk the flow field instead of pressing against it
	blk[i] = 0
	if nav != null and d > 3.0 and not nav.line_clear(Vector2(x, z), Vector2(_tx, _tz)):
		blk[i] = 1
		if commit[i] == 1:
			_release(i)
			cool[i] = rng.randf_range(0.6, 1.2)
		return
	if kd == K.ARCHER:
		_decide_archer(i, t, d)
		return
	var vs_soldier := t >= FBASE
	var is_player := (not vs_soldier) and t < _nf and _fp[t] == 1
	# shield: react to an attack that is about to land
	if kd == K.SWORD and not vs_soldier and block_cd[i] <= 0.0 and d < K_REACH[kd] + 2.4 and _fatk[t] == 1 and commit[i] == 0:
		if rng.randf() < float(_diff["block"]):
			var fwd := Vector2(sin(yaw[i]), cos(yaw[i]))
			var to := Vector2(_tx - x, _tz - z) / maxf(d, 0.01)
			if fwd.dot(to) > 0.2:
				_release(i)
				_set_state(i, S.BLOCK, rng.randf_range(0.5, 0.85))
				shield[i] = 1.0
				return
	if commit[i] == 1:
		# approach of an attack run: windup when in reach
		var reach := float(K_REACH[kd])
		if d <= reach + 0.7:
			_start_windup(i, t, d)
		elif timer[i] > 3.2 or d > 22.0:
			_release(i)
			cool[i] = rng.randf_range(0.8, 1.6)
		return
	var starving := (not vs_soldier) and t < MAX_FIGHTERS and _fidle[t] > 1.8 and pressure > 0.35 and d < 8.5
	if cool[i] > 0.0 and not starving:
		return
	if vs_soldier:
		# soldier against soldier: go in and hit
		if d < float(K_REACH[kd]) + 1.8 and rng.randf() < 0.5:
			commit[i] = 1
			slot_f[i] = -1
			timer[i] = 0.0
		else:
			cool[i] = rng.randf_range(0.3, 0.8)
		return
	_try_acquire(i, t, d, is_player, starving)

func _try_acquire(i: int, f: int, d: float, is_player: bool, force := false) -> void:
	var kd: int = kind[i]
	var cap := _slots if is_player else maxi(2, _slots >> 1)
	if _t < _fnext[f] and not force:
		cool[i] = rng.randf_range(0.1, 0.35)
		return
	var maxd := 9.5 if kd != K.CAPTAIN else 13.0
	if d > maxd:
		return
	if _fslot[f] >= cap:
		cool[i] = rng.randf_range(0.25, 0.6)
		return
	# pressure gate: in a rest phase soldiers hold back
	if rng.randf() > 0.25 + pressure * 0.85 and not force:
		cool[i] = rng.randf_range(0.4, 1.0)
		return
	var ang := atan2(pz[i] - _fz[f], px[i] - _fx[f])
	var s := int(((ang + PI) / TAU) * float(SECTORS)) % SECTORS
	var scap := maxi(1, int(ceilf(float(cap) / 3.0)))
	var qq: int = sq[i]
	if q_tactic[qq] == T.LINE and _t >= q_line_t[qq] and _t < q_line_t[qq] + 3.0:
		scap += 1
	if _fsect[f * SECTORS + s] >= scap:
		cool[i] = rng.randf_range(0.2, 0.5)
		return
	var off := _offscreen(px[i], pz[i])
	if off and _foff[f] >= int(_diff["off_cap"]):
		cool[i] = rng.randf_range(0.3, 0.7)
		return
	commit[i] = 1
	slot_f[i] = f
	sect[i] = s
	offs[i] = 1 if off else 0
	timer[i] = 0.0
	_fslot[f] += 1
	_fsect[f * SECTORS + s] += 1
	if off:
		_foff[f] += 1
	_fnext[f] = _t + float(_diff["interval"]) * rng.randf_range(0.7, 1.3) / (0.55 + pressure * 0.9)
	# combined spear thrust: two or three spears strike on the same beat
	if kd == K.SPEAR and rng.randf() < float(_diff["thrust"]) * (0.6 + pressure * 0.6):
		_sync_thrust(i, f, d)

func _sync_thrust(i: int, f: int, d: float) -> void:
	var q: int = sq[i]
	var t_hit := _t + d / 4.3 + 0.62
	sync_t[i] = t_hit
	var got := 1
	var want := 2 if rng.randf() < 0.6 else 3
	for j in n:
		if got >= want:
			break
		if j == i or sq[j] != q or kind[j] != K.SPEAR or active[j] == 0 or commit[j] == 1 or hp[j] <= 0.0 or state[j] != S.ENGAGE:
			continue
		if tgt[j] != f or cool[j] > 1.0:
			continue
		var dj := sqrt((_fx[f] - px[j]) * (_fx[f] - px[j]) + (_fz[f] - pz[j]) * (_fz[f] - pz[j]))
		if dj > 8.5 or _fslot[f] >= _slots:
			continue
		commit[j] = 1
		slot_f[j] = f
		sect[j] = sect[i]
		timer[j] = 0.0
		sync_t[j] = _t + dj / 4.3 + 0.62
		var tt := maxf(sync_t[i], sync_t[j])
		sync_t[i] = tt
		sync_t[j] = tt
		_fslot[f] += 1
		got += 1

func _start_windup(i: int, t: int, d: float) -> void:
	var kd: int = kind[i]
	var base := float(K_WIND[kd]) * float(_diff["wind"]) * rng.randf_range(0.92, 1.12)
	var off := _offscreen(px[i], pz[i])
	var vs_f := t < FBASE
	if vs_f and off:
		base = maxf(base, base + float(_diff["off_wind"]) * 0.35)
		base = maxf(base, 0.7)
		_ev({"type": "warn", "pos": Vector2(px[i], pz[i]), "dir": Vector2.ZERO, "i": i, "kind": K_NAME[kd]})
	var w := maxf(base, MIN_WINDUP)
	if sync_t[i] > _t:
		w = maxf(sync_t[i] - _t, MIN_WINDUP)
		sync_t[i] = 0.0
	if not vs_f:
		w = maxf(w * 0.85, MIN_WINDUP)
	# the attack variant
	var a := 0
	match kd:
		K.SPEAR:
			a = 0 if rng.randf() < 0.75 else 1
		K.SWORD:
			a = rng.randi() % 3
			if d < 1.2 and rng.randf() < 0.4:
				a = 3
		K.CAPTAIN:
			var r := rng.randf()
			a = 0 if r < 0.35 else (1 if r < 0.6 else (2 if r < 0.82 else 3))
	act[i] = a
	chain[i] = 1 if kd == K.CAPTAIN and a != 3 and vs_f and rng.randf() < 0.3 + 0.12 * float(_slots / 3.0) else 0
	_set_state(i, S.WINDUP, w)
	vx[i] *= 0.3
	vz[i] *= 0.3
	if vs_f and kd == K.CAPTAIN and rng.randf() < 0.5:
		_bolden(i)
	if vs_f and _ev_budget > 0 and not off:
		_ev_budget -= 1
		_ev({"type": "windup", "pos": Vector2(px[i], pz[i]), "dir": Vector2(sin(yaw[i]), cos(yaw[i])), "i": i, "kind": K_NAME[kd], "dur": w, "target": _fobj[t]})

## A captain leading an attack makes the soldiers around it bolder for a few seconds.
func _bolden(c: int) -> void:
	var q: int = sq[c]
	for j in n:
		if sq[j] == q and active[j] == 1 and j != c:
			bold_t[j] = _t + 4.0
	if _t - _last_call_t > 6.0 and Vector2(px[c], pz[c]).distance_squared_to(_focus) < 900.0:
		_last_call_t = _t
		_ev({"type": "call", "pos": Vector2(px[c], pz[c]), "dir": Vector2.ZERO, "i": c, "team": team[c]})

func _begin_strike(i: int) -> void:
	var kd: int = kind[i]
	var a: int = act[i]
	var sd := float(K_STRIKE[kd]) * (1.25 if a == 3 and kd == K.CAPTAIN else 1.0)
	_set_state(i, S.STRIKE, sd)
	act[i] = a
	# a short step into the blow
	vx[i] = sin(yaw[i]) * 3.0
	vz[i] = cos(yaw[i]) * 3.0

func _resolve_strike(i: int) -> void:
	var kd: int = kind[i]
	var a: int = act[i]
	var t := tgt[i]
	var reach := float(K_REACH[kd]) + (0.5 if a == 3 and kd == K.CAPTAIN else 0.0)
	var arc := float(K_ARC[kd]) * (1.6 if a == 3 and kd == K.CAPTAIN else 1.0)
	if kd == K.SWORD and a == 3:
		arc = 80.0
		reach = 1.5
	var fwd := Vector2(sin(yaw[i]), cos(yaw[i]))
	var dmg := float(K_DMG[kd]) * rng.randf_range(0.92, 1.08)
	var knock := float(K_KNOCK[kd])
	var launch := 0.0
	var stun := 0.42
	if kd == K.CAPTAIN:
		if a == 1:
			dmg *= 1.3
		elif a == 3:
			knock = 8.0
			stun = 0.6
		elif a == 2:
			dmg *= 1.1
	if kd == K.SWORD and a == 3:
		dmg *= 0.7
		knock = 5.5
	# a soldier hits whichever enemy fighter stands in the arc, the chosen target first
	if t < FBASE:
		var hit_any := false
		for k in _nf:
			if _fa[k] == 0 or _ft[k] == team[i]:
				continue
			var dx := _fx[k] - px[i]
			var dz := _fz[k] - pz[i]
			var d := sqrt(dx * dx + dz * dz)
			if d > reach + _fr[k] + 0.2:
				continue
			if d > 0.8 and (dx * fwd.x + dz * fwd.y) / d < cos(deg_to_rad(arc)):
				continue
			hit_any = true
			_ev({"type": "strike", "pos": Vector2(px[i], pz[i]), "dir": fwd, "i": i, "target": _fobj[k], "dmg": dmg, "knock": knock, "launch": launch,
				"stun": stun, "kind": K_NAME[kd], "reach": reach, "arc": arc, "guard_break": kd == K.CAPTAIN and a == 1, "unblockable": false})
			_st_inc("strikes_landed")
		_st_inc("strikes")
		if not hit_any:
			_st_inc("strikes_missed")
	else:
		var j := t - FBASE
		if j < n and active[j] == 1 and hp[j] > 0.0:
			var dx2 := px[j] - px[i]
			var dz2 := pz[j] - pz[i]
			var d2 := sqrt(dx2 * dx2 + dz2 * dz2)
			if d2 <= reach + 0.4 and (d2 < 0.8 or (dx2 * fwd.x + dz2 * fwd.y) / d2 >= cos(deg_to_rad(arc))):
				_hurt_soldier(j, dmg * 1.4, dx2 / maxf(d2, 0.01), dz2 / maxf(d2, 0.01), knock, 0.0, false, false)

func _end_strike(i: int) -> void:
	var kd: int = kind[i]
	if chain[i] == 1 and tgt[i] >= 0 and tgt[i] < FBASE and _target_xz(tgt[i]):
		var d := sqrt((_tx - px[i]) * (_tx - px[i]) + (_tz - pz[i]) * (_tz - pz[i]))
		if d < float(K_REACH[kd]) + 1.2:
			chain[i] = 0
			act[i] = 1 if act[i] != 1 else 0
			_set_state(i, S.WINDUP, maxf(MIN_WINDUP, 0.5 * float(_diff["wind"])))
			return
	chain[i] = 0
	_set_state(i, S.RECOVER, float(K_RECOVER[kd]) * rng.randf_range(0.9, 1.2))

# ---- archers --------------------------------------------------------------------------------------------------------------------

func _decide_archer(i: int, t: int, d: float) -> void:
	if t >= FBASE:
		# shoot soldiers that come close
		if cool[i] <= 0.0 and d > 4.0 and d < 20.0:
			tgt[i] = t
			_set_state(i, S.DRAW, rng.randf_range(0.8, 1.0) * float(_diff["wind"]))
			act[i] = 0
		return
	if cool[i] > 0.0:
		return
	if d > 22.0 or d < 3.0:
		return
	if _t < _fnext_a[t]:
		cool[i] = rng.randf_range(0.3, 0.8)
		return
	if _farch[t] >= int(_diff["arch"]):
		cool[i] = rng.randf_range(0.4, 1.0)
		return
	if rng.randf() > 0.25 + pressure * 0.8:
		cool[i] = rng.randf_range(0.5, 1.2)
		return
	if nav != null and not nav.line_clear(Vector2(px[i], pz[i]), Vector2(_tx, _tz)):
		cool[i] = rng.randf_range(0.5, 1.0)
		return
	var w := maxf(0.9 * float(_diff["wind"]) * rng.randf_range(0.95, 1.15), MIN_WINDUP)
	if _offscreen(px[i], pz[i]):
		w = maxf(w, 1.0)
		_ev({"type": "warn", "pos": Vector2(px[i], pz[i]), "dir": Vector2.ZERO, "i": i, "kind": "archer"})
	_farch[t] += 1
	_fnext_a[t] = _t + float(_diff["interval"]) * 1.8 * rng.randf_range(0.8, 1.2) / (0.55 + pressure * 0.9)
	tgt[i] = t
	_set_state(i, S.DRAW, w)
	act[i] = 0
	if _ev_budget > 0:
		_ev_budget -= 1
		_ev({"type": "windup", "pos": Vector2(px[i], pz[i]), "dir": Vector2(sin(yaw[i]), cos(yaw[i])), "i": i, "kind": "archer", "dur": w, "target": _fobj[t]})

func _shoot(i: int) -> void:
	var t := tgt[i]
	var a: int = act[i]
	if a == 1:
		# volley arrows leave when the volley lands (the sim resolves it); the archer only plays the release
		_set_state(i, S.SHOOT, 0.35)
		act[i] = 1
		return
	if not _target_xz(t):
		_set_state(i, S.ENGAGE, 0.0)
		return
	var from := Vector2(px[i], pz[i])
	var vtx := 0.0
	var vtz := 0.0
	if t < FBASE:
		vtx = _fvx[t]
		vtz = _fvz[t]
	else:
		vtx = vx[t - FBASE]
		vtz = vz[t - FBASE]
	var d := sqrt((_tx - from.x) * (_tx - from.x) + (_tz - from.y) * (_tz - from.y))
	var flight := clampf(d / 24.0, 0.25, 1.1)
	# only part of the lead is used: a runner is hard to hit, a walker is not
	var to := Vector2(_tx + vtx * flight * 0.55, _tz + vtz * flight * 0.55)
	_set_state(i, S.SHOOT, 0.3)
	act[i] = 0
	_ar_t.append(_t + flight)
	_ar_x.append(to.x)
	_ar_z.append(to.y)
	_ar_team.append(team[i])
	_ar_dmg.append(float(K_DMG[K.ARCHER]) * rng.randf_range(0.9, 1.1))
	_ar_tgt.append(t)
	_ar_src.append(i)
	var near := t < FBASE or _focus.distance_squared_to(from) < 3000.0
	if near:
		_ev({"type": "shot", "pos": from, "dir": (to - from).normalized(), "i": i, "target": _fobj[t] if t < FBASE else null, "dmg": _ar_dmg[_ar_dmg.size() - 1],
			"to": to, "flight": flight, "speed": d / maxf(flight, 0.01)})
	_st_inc("arrows")

func _step_arrows() -> void:
	var k := 0
	while k < _ar_t.size():
		if _t < _ar_t[k]:
			k += 1
			continue
		var tm: int = _ar_team[k]
		var ax := _ar_x[k]
		var az := _ar_z[k]
		var dmg := _ar_dmg[k]
		for f in _nf:
			if _fa[f] == 0 or _ft[f] == tm:
				continue
			var dx := _fx[f] - ax
			var dz := _fz[f] - az
			var r := _fr[f] + 0.7
			if dx * dx + dz * dz < r * r:
				_ev({"type": "strike", "pos": Vector2(ax, az), "dir": Vector2(0.0, 1.0), "i": _ar_src[k], "target": _fobj[f], "dmg": dmg, "knock": 2.0, "launch": 0.0,
					"stun": 0.35, "kind": "arrow", "reach": 0.7, "arc": 360.0, "guard_break": false, "unblockable": false})
				_st_inc("arrows_hit")
		if _ar_tgt[k] >= FBASE:
			var j := _ar_tgt[k] - FBASE
			if j < n and active[j] == 1 and hp[j] > 0.0:
				var ddx := px[j] - ax
				var ddz := pz[j] - az
				if ddx * ddx + ddz * ddz < 1.2:
					_hurt_soldier(j, dmg * 1.5, 0.0, 1.0, 0.5, 0.0, false, false)
		_ar_t.remove_at(k)
		_ar_x.remove_at(k)
		_ar_z.remove_at(k)
		_ar_team.remove_at(k)
		_ar_dmg.remove_at(k)
		_ar_tgt.remove_at(k)
		_ar_src.remove_at(k)

func _step_volleys() -> void:
	var k := 0
	while k < _vo_t.size():
		if _t < _vo_t[k]:
			k += 1
			continue
		var tm: int = _vo_team[k]
		var cx := _vo_x[k]
		var cz := _vo_z[k]
		var r := _vo_r[k]
		var centre := Vector2(cx, cz)
		_ev({"type": "volley", "pos": centre, "dir": Vector2.ZERO, "i": -1, "radius": r, "delay": 0.0, "count": _vo_n[k] * 3, "phase": "land", "dmg": 5.0})
		for f in _nf:
			if _fa[f] == 0 or _ft[f] == tm:
				continue
			var dx := _fx[f] - cx
			var dz := _fz[f] - cz
			var rr := r + _fr[f] * 0.5
			if dx * dx + dz * dz < rr * rr:
				_ev({"type": "strike", "pos": centre, "dir": Vector2(0.0, 1.0), "i": -1, "target": _fobj[f], "dmg": 3.2, "knock": 2.5, "launch": 0.0,
					"stun": 0.4, "kind": "volley", "reach": r, "arc": 360.0, "guard_break": false, "unblockable": false})
				_st_inc("volley_hit")
		# soldiers of the other team in the circle take damage too
		for j in n:
			if active[j] == 1 and team[j] != tm and hp[j] > 0.0 and state[j] != S.DEAD and y[j] < 1.0:
				var ddx := px[j] - cx
				var ddz := pz[j] - cz
				if ddx * ddx + ddz * ddz < r * r:
					_hurt_soldier(j, 12.0, ddx, ddz, 1.5, 0.0, false, false)
		_vo_t.remove_at(k)
		_vo_x.remove_at(k)
		_vo_z.remove_at(k)
		_vo_r.remove_at(k)
		_vo_team.remove_at(k)
		_vo_n.remove_at(k)

# ---- movement wish (what a soldier wants to do when it is not in an attack animation) ----------------------------------

func _move_wish(i: int, dt: float) -> void:
	var st: int = state[i]
	var kd: int = kind[i]
	var q: int = sq[i]
	var x := px[i]
	var z := pz[i]
	_wx = 0.0
	_wz = 0.0
	_fx_face = 0.0
	_fz_face = 0.0
	var run := float(K_RUN[kd]) * speed_s[i] * q_speed[q]
	var walk := float(K_WALK[kd]) * speed_s[i] * q_speed[q]
	if st == S.IDLE:
		# small weight shifts only; face the squad heading
		_fx_face = q_dx[q]
		_fz_face = q_dz[q]
		return
	var t := tgt[i]
	if st == S.ENGAGE and t >= 0 and _target_xz(t):
		_engage_wish(i, t, run, walk, dt)
		return
	# MOVE: toward gx, gz
	if mt[i] > 0.0:
		mt[i] -= dt
		if mt[i] <= 0.0 and q_mode[q] == M.HOLD:
			state[i] = S.IDLE
			timer[i] = 0.0
			act[i] = 0
			return
	var dx := gx[i] - x
	var dz := gz[i] - z
	var d := sqrt(dx * dx + dz * dz)
	if d < 0.4:
		if q_mode[q] == M.HOLD or q_mode[q] == M.CHEER:
			state[i] = S.IDLE
			timer[i] = 0.0
		return
	var ux := dx / d
	var uz := dz / d
	# flow field of the squad when the straight way is blocked
	var fld: int = q_field[q]
	if fld >= 0 and nav != null:
		var fd := nav.field_dir(fld, Vector2(x, z))
		if fd != Vector2.ZERO:
			ux = fd.x
			uz = fd.y
	var spd := walk
	var mode: int = q_mode[q]
	if mode == M.MARCH or mode == M.ENGAGE:
		var dgx := q_gx[q] - x
		var dgz := q_gz[q] - z
		var dg := sqrt(dgx * dgx + dgz * dgz)
		spd = lerpf(walk * 1.25, run * 0.85, clampf((dg - 6.0) / 18.0, 0.0, 1.0))
		if d > 4.0:
			spd = maxf(spd, lerpf(spd, run, clampf((d - 4.0) / 6.0, 0.0, 1.0)))
	if mode == M.RETREAT:
		spd = run * 1.05
	if mt[i] > 0.0:
		spd = walk * 0.55
	# soldiers that fell behind the squad catch up
	spd *= clampf(0.75 + d * 0.06, 0.75, 1.0) if mode == M.HOLD else 1.0
	if nav != null:
		spd *= nav.speed_at(Vector2(x, z))
	_wx = ux * spd
	_wz = uz * spd
	# shield wall march: slow, shield up
	act[i] = 0
	if kd == K.SWORD and q_tactic[q] == T.WALL and mode == M.ENGAGE:
		act[i] = 1
	if kd == K.CAPTAIN and spd > run * 0.9 and mode == M.ENGAGE:
		act[i] = 3
	if st == S.MOVE and mode == M.RETREAT:
		act[i] = 0
	_stuck_check(i, spd)

func _engage_wish(i: int, t: int, run: float, walk: float, dt: float) -> void:
	var kd: int = kind[i]
	var q: int = sq[i]
	var x := px[i]
	var z := pz[i]
	var dx := _tx - x
	var dz := _tz - z
	var d := sqrt(dx * dx + dz * dz)
	if d < 0.01:
		d = 0.01
	var ux := dx / d
	var uz := dz / d
	var tx := -uz * cdir[i]          # tangent
	var tz := ux * cdir[i]
	_fx_face = ux
	_fz_face = uz
	if blk[i] == 1 and nav != null and d > 2.5 and commit[i] == 0:
		var fd := nav.field_dir(nav.field_for(Vector2(_tx, _tz)), Vector2(x, z))
		if fd != Vector2.ZERO:
			_wx = fd.x * run * 0.9
			_wz = fd.y * run * 0.9
			_fx_face = fd.x
			_fz_face = fd.y
			return
	var wr := 0.0
	var wt := 0.0
	var vs_soldier := t >= FBASE
	act[i] = 0
	if commit[i] == 1:
		# attack run
		var spd := run * (1.0 if kd != K.CAPTAIN else 1.05)
		var reach := float(K_REACH[kd])
		if d < reach + 1.4:
			spd = lerpf(spd, 1.2, clampf((reach + 1.4 - d) / 1.4, 0.0, 1.0))
		_wx = ux * spd
		_wz = uz * spd
		if kd == K.CAPTAIN:
			act[i] = 3
		_avoid_fighters(i)
		return
	if em[i] != 0:
		mt[i] -= dt
		if mt[i] <= 0.0:
			if em[i] == 1:
				em[i] = 2
				mt[i] = 0.45
			else:
				em[i] = 0
		elif em[i] == 1:
			wr = run * 0.95
		elif em[i] == 2:
			wr = -walk * 1.0
		_wx = ux * wr
		_wz = uz * wr
		return
	# ring maneuver
	var R := ring[i]
	if kd == K.ARCHER:
		_archer_wish(i, d, ux, uz, tx, tz, run, walk)
		return
	var tactic: int = q_tactic[q]
	# pressure pulls the ring in, a rest pushes it out
	R = lerpf(R * 1.35, R * 0.72, pressure)
	if vs_soldier:
		R = float(K_REACH[kd]) * 0.85
	var ang_target := false
	if not vs_soldier and tactic == T.SURROUND and q_n[q] > 2 and q_mode[q] == M.ENGAGE:
		# spread around the target by angle, the whole circle turns slowly
		var members := maxi(q_n[q], 3)
		var a := q_phase[q] + (float(rank[i]) / float(members)) * TAU
		var gxp := _tx + cos(a) * R
		var gzp := _tz + sin(a) * R
		var ex := gxp - x
		var ez := gzp - z
		var el := sqrt(ex * ex + ez * ez)
		if el > 0.3:
			var sp := clampf(el * 1.1, 0.6, run * 0.8)
			if d > R + 6.0:
				sp = run
			_wx = ex / el * sp
			_wz = ez / el * sp
			ang_target = true
	elif not vs_soldier and tactic == T.WALL and kd == K.SWORD:
		# shield wall: line up facing the target and creep forward
		var lat := (float(rank[i] % 8) - 3.5) * 1.2
		var gxw := _tx - ux * maxf(R * 0.6, 2.4) + (-uz) * lat
		var gzw := _tz - uz * maxf(R * 0.6, 2.4) + ux * lat
		var ex2 := gxw - x
		var ez2 := gzw - z
		var el2 := sqrt(ex2 * ex2 + ez2 * ez2)
		if el2 > 0.3:
			var sp2 := clampf(el2, 0.5, walk * 1.0)
			if d > R + 8.0:
				sp2 = run * 0.8
			_wx = ex2 / el2 * sp2
			_wz = ez2 / el2 * sp2
			act[i] = 1 if d < R + 8.0 else 0
		ang_target = true
	elif not vs_soldier and tactic == T.LINE and q_n[q] >= 4:
		# a line across the approach, then everybody goes in at once
		var lat2 := (float(rank[i] % 10) - 4.5) * 1.5
		var gxl := _tx - q_dx[q] * 7.5 - q_dz[q] * lat2
		var gzl := _tz - q_dz[q] * 7.5 + q_dx[q] * lat2
		var ex4 := gxl - x
		var ez4 := gzl - z
		var el4 := sqrt(ex4 * ex4 + ez4 * ez4)
		if _t < q_line_t[q]:
			cool[i] = maxf(cool[i], 0.4)
			if el4 > 0.4:
				var sp4 := clampf(el4, 0.5, run * 0.8)
				_wx = ex4 / el4 * sp4
				_wz = ez4 / el4 * sp4
		elif _t < q_line_t[q] + 0.8:
			cool[i] = minf(cool[i], 0.05)
		ang_target = _t < q_line_t[q] and el4 > 0.4
	elif not vs_soldier and tactic == T.FLANK and q_n[q] >= 4:
		# half of the squad circles to the back of the target
		var pf: Vector2 = Vector2(sin(_target_yaw(t)), cos(_target_yaw(t)))
		var side := 1.0 if rank[i] % 2 == 0 else -1.0
		var back := Vector2(-pf.x, -pf.y)
		var dirv := back.rotated(side * 0.5)
		var gxf := _tx + dirv.x * R
		var gzf := _tz + dirv.y * R
		if rank[i] % 3 != 0:
			var ex3 := gxf - x
			var ez3 := gzf - z
			var el3 := sqrt(ex3 * ex3 + ez3 * ez3)
			if el3 > 0.5:
				var sp3 := clampf(el3, 0.8, run * 0.9)
				_wx = ex3 / el3 * sp3
				_wz = ez3 / el3 * sp3
				ang_target = true
	if not ang_target:
		if d > R + 1.2:
			wr = run if d > R + 5.0 else walk * 1.3
		elif d < R - 1.2:
			wr = -walk * 0.7
		else:
			wr = 0.0
		wt = 1.05 if d < R + 1.5 else 0.5
		if kd == K.CAPTAIN:
			wt *= 1.2
		_wx = ux * wr + tx * wt * speed_s[i]
		_wz = uz * wr + tz * wt * speed_s[i]
	# never a statue: a minimum speed unless in contact
	var l2 := _wx * _wx + _wz * _wz
	if l2 < 0.16:
		_wx += tx * 0.55
		_wz += tz * 0.55
	# random changes: circle direction, a feint, a quick side step
	if rng.randf() < dt * 0.35:
		cdir[i] = -cdir[i]
	if not vs_soldier and rng.randf() < dt * float(_diff["feint"]) * 1.4 and d < R + 4.0 and d > 2.5 and kd != K.ARCHER:
		em[i] = 1
		mt[i] = 0.35
	_avoid_fighters(i)
	if nav != null:
		var sf := nav.speed_at(Vector2(x, z))
		_wx *= sf
		_wz *= sf
	_stuck_check(i, sqrt(_wx * _wx + _wz * _wz))

func _target_yaw(t: int) -> float:
	if t >= 0 and t < _nf:
		var f: Variant = _fobj[t]
		return float(f.yaw) if "yaw" in f else 0.0
	return 0.0

func _archer_wish(i: int, d: float, ux: float, uz: float, tx: float, tz: float, run: float, walk: float) -> void:
	var R := 10.5
	act[i] = 0
	if d < 5.5:
		# back away, crouching
		_wx = -ux * run * 0.75 + tx * 0.8
		_wz = -uz * run * 0.75 + tz * 0.8
		act[i] = 2
	elif d > R + 6.0:
		_wx = ux * run * 0.9
		_wz = uz * run * 0.9
	elif d > R + 1.5:
		_wx = ux * walk * 0.8 + tx * 0.5
		_wz = uz * walk * 0.8 + tz * 0.5
	else:
		_wx = tx * 0.8 + ux * (d - R) * 0.3
		_wz = tz * 0.8 + uz * (d - R) * 0.3
	if rng.randf() < 0.01:
		cdir[i] = -cdir[i]

func _avoid_fighters(i: int) -> void:
	# keep one body length from every fighter: add a push away from them
	var x := px[i]
	var z := pz[i]
	for k in _nf:
		if _fa[k] == 0:
			continue
		var dx := x - _fx[k]
		var dz := z - _fz[k]
		var d2 := dx * dx + dz * dz
		var r := _fr[k] + 1.1
		if d2 < r * r and d2 > 0.0001 and not (commit[i] == 1 and slot_f[i] == k and d2 > (_fr[k] + 0.9) * (_fr[k] + 0.9)):
			var d := sqrt(d2)
			var s := (r - d) / r * 3.0
			_wx += dx / d * s
			_wz += dz / d * s

func _stuck_check(i: int, want_speed: float) -> void:
	if want_speed < 0.6:
		stuck_t[i] = 0.0
		return
	if (_frame + i) % 20 != 0:
		return
	var dx := px[i] - lastx[i]
	var dz := pz[i] - lastz[i]
	lastx[i] = px[i]
	lastz[i] = pz[i]
	if dx * dx + dz * dz < 0.04:
		stuck_t[i] += 0.33
		if stuck_t[i] > 1.2:
			# sidestep along the wall, and after a while nudge to free ground
			stuck_t[i] = 0.5
			cdir[i] = -cdir[i]
			if nav != null:
				var q := nav.nearest_free(Vector2(px[i] + rng.randf_range(-1.5, 1.5), pz[i] + rng.randf_range(-1.5, 1.5)), BODY + 0.1)
				px[i] = q.x
				pz[i] = q.y
			_st_inc("unstuck")
			if debug:
				_dbg.append("stuck i=%d st=%d kind=%d team=%d pos=(%.1f,%.1f) v=(%.1f,%.1f) goal=(%.1f,%.1f) sq=%d mode=%d" % [i, state[i], kind[i], team[i], px[i], pz[i], vx[i], vz[i], gx[i], gz[i], sq[i], q_mode[sq[i]]])
	else:
		stuck_t[i] = 0.0

# ---- damage -------------------------------------------------------------------------------------------------------------------

func _hurt_soldier(j: int, dmg: float, dirx: float, dirz: float, knock: float, launch: float, heavy: bool, by_fighter: bool) -> void:
	if active[j] == 0 or hp[j] <= 0.0 or state[j] == S.DEAD:
		return
	var kd: int = kind[j]
	hp[j] -= dmg
	flash[j] = 1.0
	hit_t[j] = _t
	_release(j)
	var kk := knock * rng.randf_range(0.85, 1.15)
	vx[j] = dirx * kk
	vz[j] = dirz * kk
	if hp[j] <= 0.0:
		_kill(j, dirx, dirz, heavy, by_fighter)
		return
	if state[j] == S.AIR:
		vy[j] = maxf(vy[j], 3.0 + launch * 0.3)
		dur[j] = 2.0 * vy[j] / GRAVITY
		return
	if launch > 0.0:
		vy[j] = maxf(launch, 3.0) * rng.randf_range(0.9, 1.1)
		y[j] = maxf(y[j], 0.05)
		act[j] = rng.randi() % 4
		_set_state(j, S.AIR, 2.0 * vy[j] / GRAVITY)
		return
	if kd == K.CAPTAIN and dmg < 14.0 and not heavy:
		return           # armour: no flinch from light blows
	hitc[j] = mini(hitc[j] + 1, 250)
	var side := 0
	var fwd := Vector2(sin(yaw[j]), cos(yaw[j]))
	var from := Vector2(-dirx, -dirz)
	var dp := fwd.dot(from)
	var cr := fwd.x * from.y - fwd.y * from.x
	if dp > 0.5:
		side = 0
	elif dp < -0.5:
		side = 1
	elif cr > 0.0:
		side = 3
	else:
		side = 2
	act[j] = 4 if heavy else side
	if state[j] == S.HIT and _t - hit_t[j] < 0.0:
		pass
	_set_state(j, S.HIT, rng.randf_range(0.32, 0.46) if not heavy else 0.7)
	# a squad that sees its men fall may break
	if rng.randf() < 0.012 * (1.2 - courage[j]):
		_panic(j, px[j] - dirx * 2.0, pz[j] - dirz * 2.0, rng.randf_range(1.6, 2.8))

func _kill(j: int, dirx: float, dirz: float, heavy: bool, by_fighter: bool) -> void:
	var tm: int = team[j]
	morale[tm] = clampf(morale[tm] - 0.0025, 0.0, 1.0)
	_release(j)
	tgt[j] = -1
	shield[j] = 0.0
	if by_fighter and tm == 1:
		kos += 1
		heat = minf(heat + 1.0, 40.0)
	var lv := 0.0
	var a := rng.randi() % 4
	if heavy:
		a = 3
	lv = maxf(3.5, vy[j])
	vx[j] += dirx * 2.0
	vz[j] += dirz * 2.0
	vy[j] = lv * rng.randf_range(0.85, 1.15)
	y[j] = maxf(y[j], 0.05)
	act[j] = a
	_set_state(j, S.AIR, 2.0 * vy[j] / GRAVITY)
	_ev({"type": "death", "pos": Vector2(px[j], pz[j]), "dir": Vector2(dirx, dirz), "i": j, "team": tm, "kind": K_NAME[kind[j]], "by_player": by_fighter and tm == 1, "launch": lv})
	# a captain's death shakes the soldiers around it
	if kind[j] == K.CAPTAIN:
		for o in n:
			if o != j and active[o] == 1 and team[o] == tm and sq[o] == sq[j] and hp[o] > 0.0 and state[o] < S.AIR:
				if rng.randf() < 0.45 - courage[o] * 0.3:
					_panic(o, px[j], pz[j], rng.randf_range(2.0, 3.6))
		morale[tm] = clampf(morale[tm] - 0.03, 0.0, 1.0)

func _die(i: int) -> void:
	_set_state(i, S.DEAD, 0.0)
	vx[i] = 0.0
	vz[i] = 0.0
	_release(i)

func _dead_step(i: int, dt: float) -> void:
	var f := exp(-6.0 * dt)
	vx[i] *= f
	vz[i] *= f

## Applies one hit of a fighter or a projectile. Returns the 3D positions of the soldiers it struck.
func apply_hit(atk_team: int, origin: Vector2, forward: Vector2, h: Dictionary) -> PackedVector3Array:
	var out := PackedVector3Array()
	var bound := HitShape.bound(h, 0.4)
	var b2 := bound * bound
	var ground: bool = bool(h.get("ground", false))
	var dmg := float(h.get("dmg", 10.0))
	var knock := float(h.get("knock", 3.0))
	var launch := float(h.get("launch", 0.0))
	var heavy := bool(h.get("heavy", false)) or dmg >= 17.0 or float(h.get("break", 0.0)) > 0.0 or bool(h.get("guard_break", false))
	var musou := bool(h.get("musou", false))
	var unblock := bool(h.get("unblockable", false))
	var hard := heavy or musou or launch > 0.0 or unblock
	var hit_id := int(h.get("hit_id", 0))
	for i in n:
		if active[i] == 0 or team[i] == atk_team:
			continue
		if hit_id > 0 and last_hit_id[i] == hit_id:
			continue
		var st: int = state[i]
		if st == S.DEAD or st == S.OFF or hp[i] <= 0.0:
			continue
		var dx := px[i] - origin.x
		var dz := pz[i] - origin.y
		if dx * dx + dz * dz > b2:
			continue
		if y[i] > 3.4:
			continue
		if (st == S.DOWN or st == S.GETUP) and not ground:
			continue
		if not HitShape.hits(h, origin, forward, Vector2(px[i], pz[i]), 0.35):
			continue
		if hit_id > 0:
			last_hit_id[i] = hit_id
		var d := sqrt(dx * dx + dz * dz)
		var ux := dx / d if d > 0.001 else forward.x
		var uz := dz / d if d > 0.001 else forward.y
		var kn := knock
		if kn < 0.0:
			# a pull toward the origin must not carry the soldier past it
			kn = -minf(-kn, maxf(0.0, d - 0.8) * 5.0)
		# shield
		if kind[i] == K.SWORD and (shield[i] > 0.5 or _shield_ready(i, st)):
			var fwd := Vector2(sin(yaw[i]), cos(yaw[i]))
			var from := Vector2(-ux, -uz)
			if fwd.dot(from) > 0.15 and not unblock:
				if hard:
					# a heavy blow breaks the shield and staggers
					shield[i] = 0.0
					block_cd[i] = 3.5
					flash[i] = 1.0
					hit_t[i] = _t
					hp[i] -= dmg * 0.5
					_release(i)
					if hp[i] <= 0.0:
						_kill(i, ux, uz, true, true)
						out.append(Vector3(px[i], y[i] + 1.1, pz[i]))
						continue
					vx[i] = ux * maxf(kn, 1.0)
					vz[i] = uz * maxf(kn, 1.0)
					_set_state(i, S.STAGGER, 1.1)
					act[i] = 4
					_ev({"type": "shield_break", "pos": Vector2(px[i], pz[i]), "dir": Vector2(ux, uz), "i": i})
					out.append(Vector3(px[i], y[i] + 1.1, pz[i]))
					continue
				else:
					flash[i] = 0.6
					hit_t[i] = _t
					vx[i] = ux * minf(kn, 1.6) * 0.5
					vz[i] = uz * minf(kn, 1.6) * 0.5
					if st != S.BLOCK:
						_release(i)
						_set_state(i, S.BLOCK, 0.5)
						shield[i] = 1.0
					else:
						timer[i] = 0.0
					_ev({"type": "block", "pos": Vector2(px[i], pz[i]), "dir": Vector2(ux, uz), "i": i, "kind": "sword"})
					continue
		_hurt_soldier(i, dmg, ux, uz, kn, launch, heavy, true)
		out.append(Vector3(px[i], y[i] + 1.1, pz[i]))
		if st == S.AIR and hp[i] > 0.0:
			vy[i] = maxf(vy[i], 3.0)
	return out

## True when this swordsman's shield is up for a hit now: it carries it forward while it walks, circles or stands.
func _shield_ready(i: int, st: int) -> bool:
	if st == S.BLOCK:
		return true
	if (st == S.ENGAGE or st == S.MOVE or st == S.IDLE) and block_cd[i] <= 0.0:
		return rng.randf() < float(_diff["block"]) * 0.7
	return false

# ---- morale and telemetry --------------------------------------------------------------------------------------------------------

func _morale_tick(dt: float) -> void:
	heat *= exp(-0.1 * dt)
	for tm in 2:
		var m := morale[tm]
		# slow recovery toward the calm level, faster when the side is winning
		var rate := 0.006 if m < 0.7 else 0.0015
		var mine := _cnt[tm * 4] + _cnt[tm * 4 + 1] + _cnt[tm * 4 + 2] + _cnt[tm * 4 + 3]
		var theirs := _cnt[(1 - tm) * 4] + _cnt[(1 - tm) * 4 + 1] + _cnt[(1 - tm) * 4 + 2] + _cnt[(1 - tm) * 4 + 3]
		if mine > theirs * 1.3:
			rate *= 2.0
		m = minf(1.0, m + rate * dt) if m < 0.9 else m
		morale[tm] = m
		var was := _rout[tm]
		if was == 0 and m < 0.25:
			_rout[tm] = 1
			_ev({"type": "panic", "pos": _focus, "dir": Vector2.ZERO, "i": -1, "team": tm, "count": mine})
		elif was == 1 and m > 0.4:
			_rout[tm] = 0
	# fires burn out
	var k := 0
	while k < _fires.size():
		if _t > float(_fires[k]["end"]):
			_fires.remove_at(k)
		else:
			k += 1

func _ev(e: Dictionary) -> void:
	_events.append(e)

func _st_inc(key: String) -> void:
	_st[key] = int(_st.get(key, 0)) + 1

func stats_reset() -> void:
	_st = {}

## Telemetry for gdsim: counters and a snapshot of the soldiers around the player.
func stats() -> Dictionary:
	var s := _st.duplicate()
	s["time"] = _t
	s["alive_0"] = count(0)
	s["alive_1"] = count(1)
	s["morale_0"] = morale[0]
	s["morale_1"] = morale[1]
	return s

func _stats_tick(dt: float) -> void:
	_stats_t -= dt
	if _stats_t > 0.0:
		return
	_stats_t = 0.25
	if _pi < 0:
		return
	var near := 0
	var moving := 0
	var threat := 0
	var close := 0
	for i in n:
		if active[i] == 0 or team[i] != 1 or hp[i] <= 0.0:
			continue
		var dx := px[i] - _fx[_pi]
		var dz := pz[i] - _fz[_pi]
		var d2 := dx * dx + dz * dz
		if d2 > 15.0 * 15.0:
			continue
		var st: int = state[i]
		if st >= S.HIT and st != S.PANIC:
			continue
		near += 1
		if d2 < 144.0:
			close += 1
		var sp := vx[i] * vx[i] + vz[i] * vz[i]
		if sp > 0.25 or (st >= S.WINDUP and st <= S.SHOOT):
			moving += 1
		if (st == S.WINDUP or st == S.STRIKE or st == S.DRAW or commit[i] == 1) and tgt[i] == _pi:
			threat += 1
	_st["near_samples"] = int(_st.get("near_samples", 0)) + near
	_st["near_moving"] = int(_st.get("near_moving", 0)) + moving
	_st["samples"] = int(_st.get("samples", 0)) + 1
	if threat > 0:
		_st["threat_samples"] = int(_st.get("threat_samples", 0)) + 1
		_st["no_threat_run"] = 0.0
	else:
		_st["no_threat_run"] = float(_st.get("no_threat_run", 0.0)) + 0.25
		_st["no_threat_max"] = maxf(float(_st.get("no_threat_max", 0.0)), float(_st["no_threat_run"]))
		_st["no_threat_time"] = float(_st.get("no_threat_time", 0.0)) + 0.25
	_st["attackers_max"] = maxi(int(_st.get("attackers_max", 0)), _fslot[_pi])
	# a crowd stands around the player: how long until somebody goes in?
	if close >= 5 and threat == 0:
		_st["crowd_gap_run"] = float(_st.get("crowd_gap_run", 0.0)) + 0.25
		_st["crowd_gap_time"] = float(_st.get("crowd_gap_time", 0.0)) + 0.25
		_st["crowd_gap_max"] = maxf(float(_st.get("crowd_gap_max", 0.0)), float(_st["crowd_gap_run"]))
	else:
		_st["crowd_gap_run"] = 0.0
	if close >= 5:
		_st["crowd_time"] = float(_st.get("crowd_time", 0.0)) + 0.25

## Writes the 12 transform floats of soldier i into a MultiMesh buffer.
func write_transform(i: int, b: PackedFloat32Array, o: int) -> void:
	var cy := cos(yaw[i])
	var sy := sin(yaw[i])
	var s := 0.95 + seed_v[i] * 0.09
	b[o] = cy * s
	b[o + 1] = 0.0
	b[o + 2] = sy * s
	b[o + 3] = px[i]
	b[o + 4] = 0.0
	b[o + 5] = s
	b[o + 6] = 0.0
	b[o + 7] = y[i]
	b[o + 8] = -sy * s
	b[o + 9] = 0.0
	b[o + 10] = cy * s
	b[o + 11] = pz[i]

## Recently attacked living soldiers within max_dist of origin, for overhead troop HP bars.
func hurt_bars(origin: Vector2, max_dist := 34.0, window := 2.6, limit := 24) -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	var max2 := max_dist * max_dist
	for i in n:
		if active[i] == 0 or hp[i] <= 0.0 or state[i] == S.DEAD or state[i] == S.OFF:
			continue
		if hit_t[i] < 0.0:
			continue
		var age := _t - hit_t[i]
		if age < 0.0 or age > window:
			continue
		var dx := px[i] - origin.x
		var dz := pz[i] - origin.y
		var d2 := dx * dx + dz * dz
		if d2 > max2:
			continue
		var kd: int = kind[i]
		var hp_max := float(K_HP[kd]) if kd >= 0 and kd < K_HP.size() else 40.0
		out.append({
			"id": i,
			"pos": Vector3(px[i], y[i] + (2.15 if kd == K.CAPTAIN else 1.85), pz[i]),
			"hp": clampf(hp[i] / maxf(hp_max, 1.0), 0.0, 1.0),
			"team": int(team[i]),
			"kind": kd,
			"age": age,
			"dist": sqrt(d2),
		})
	if out.size() > limit:
		for a in range(1, out.size()):
			var item := out[a]
			var dv := float(item["dist"])
			var b := a - 1
			while b >= 0 and float(out[b]["dist"]) > dv:
				out[b + 1] = out[b]
				b -= 1
			out[b + 1] = item
		out.resize(limit)
	return out

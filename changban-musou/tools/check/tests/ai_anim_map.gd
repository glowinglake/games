extends RefCounted
## gdsim test for scripts/battle/crowd_anim.gd (class CrowdAnim): the clip tables and the mapping from sim state to clip (pick()).
## Covers every state x kind x act of ai.md section 7 and many velocities. No engine: CrowdAnim.new(false) builds the tables without baking.
## Run: python3 tools/check/gdsim.py tools/check/tests/ai_anim_map.gd

var fails := 0
var checks := 0
var anim: CrowdAnim

func ck(name: String, ok: bool, detail := "") -> void:
	checks += 1
	if not ok:
		fails += 1
		print("FAIL ", name, " ", detail)

## True when the last pick() gave a valid clip and a time inside the clip's texture rows.
func valid(tag: String) -> bool:
	var id := anim.out_clip
	if id < 0 or id >= anim.names.size():
		ck(tag + " clip id", false, str(id))
		return false
	var l := anim.length_id(id)
	var r := anim.row_id(id, anim.out_t)
	var ok := l > 0.0 and r >= anim.first_row_id(id) and r <= anim.last_row_id(id) and r < anim.rows
	ck(tag + " row", ok, "%s t=%.3f row=%.2f of %d..%d" % [anim.names[id], anim.out_t, r, anim.first_row_id(id), anim.last_row_id(id)])
	ck(tag + " mode", anim.out_mode >= 0 and anim.out_mode <= 2)
	if anim.out_mode == 1:
		ck(tag + " cycle", anim.out_cycle > 0.0 and anim.out_dir != 0.0, anim.names[id])
	return ok

func name_of() -> String:
	return anim.names[anim.out_clip]

func t_tables() -> void:
	ck("clip count", anim.names.size() == CrowdAnim.CLIPS.size())
	ck("rows <= 8192", anim.rows <= 8192, str(anim.rows))
	ck("action names match enum", CrowdAnim.ACTION_NAMES.size() == CrowdAnim.A.ATK, "%d vs %d" % [CrowdAnim.ACTION_NAMES.size(), CrowdAnim.A.ATK])
	for c in CrowdAnim.CLIPS:
		ck("has " + c, anim.has(c))
		var l: float = CrowdAnim.CLIPS[c][0]
		ck("length " + c, absf(anim.length(c) - l) < 0.0001 and l > 0.0)
		var id := anim.id_of(c)
		var lo := anim.first_row_id(id)
		var hi := anim.last_row_id(id)
		for t in [-1.0, 0.0, l * 0.37, l, l * 2.6, 99.0]:
			var r := anim.row(c, t)
			ck("row range " + c, r >= lo and r <= hi, "%.2f not in %d..%d" % [r, lo, hi])
		ck("rows end inside texture " + c, hi < anim.rows)
	# shared clips answer to every family prefix
	for f in ["spear_", "blade_", "blade_cap_", "bow_"]:
		for a in CrowdAnim.SHARED:
			ck("shared " + f + a, anim.has(f + a))
	# every action of every style resolves to a clip, or to a documented fallback in pick()
	for s in 4:
		for a in CrowdAnim.A.ATK:
			var nm: String = CrowdAnim.PREFIX[s] + CrowdAnim.ACTION_NAMES[a]
			if not anim.has(nm):
				continue
			ck("lookup " + nm, anim._lut[s * CrowdAnim.NA + a] >= 0)

## Every state x kind x act. MOVE and ENGAGE also get many speeds and headings, the other states several timers and durations.
func t_cover() -> int:
	var n := 0
	var S := CrowdSim.S
	var speeds := [0.0, 0.1, 0.5, 1.0, 2.0, 3.5]
	var heads := [0.0, 45.0, 90.0, 135.0, 180.0, 225.0, 270.0, 315.0]
	for st in range(0, 18):
		for kind in 4:
			for act in range(0, 8):
				if st == S.MOVE or st == S.ENGAGE:
					for sp in speeds:
						for h in heads:
							anim.pick(kind, st, act, 0.3, 0.0, sp * cos(deg_to_rad(h)), sp * sin(deg_to_rad(h)), -1)
							valid("s%d k%d a%d v%.1f h%d" % [st, kind, act, sp, int(h)])
							n += 1
				else:
					# timers: start, middle, past the clip; durations: none, short, long
					for td in [[0.0, 0.0], [0.2, 0.5], [0.9, 0.5], [0.3, 1.8], [2.5, 0.0]]:
						for lying in [false, true]:
							anim.lying = lying
							anim.impact = -1.0 if td[0] < 0.25 else 0.1
							anim.pick(kind, st, act, td[0], td[1], 0.0, 0.0, -1)
							valid("s%d k%d a%d t%.1f d%.1f" % [st, kind, act, td[0], td[1]])
							n += 1
	anim.lying = false
	anim.impact = -1.0
	return n

## Expected clips for the cases that decide how the army looks.
func t_semantics() -> void:
	var S := CrowdSim.S
	var K := CrowdSim.K
	anim.lying = false
	anim.impact = -1.0
	# Attacks of every kind and act.
	var want := [
		[K.SPEAR, 0, "spear_thrust"], [K.SPEAR, 1, "spear_sweep"],
		[K.SWORD, 0, "blade_cut_r"], [K.SWORD, 1, "blade_cut_l"], [K.SWORD, 2, "blade_over"], [K.SWORD, 3, "blade_bash"],
		[K.CAPTAIN, 0, "blade_cap_cut_r"], [K.CAPTAIN, 1, "blade_cap_over"], [K.CAPTAIN, 2, "blade_cap_lunge"], [K.CAPTAIN, 3, "blade_cap_spin"],
		[K.CAPTAIN, 4, "blade_cap_cmd"]]
	for w in want:
		for ph in 3:
			anim.pick(w[0], S.WINDUP + ph, w[1], 0.3, 0.6, 0.0, 0.0, -1)
			var expect: String = w[2] + "_" + ["windup", "strike", "recover"][ph]
			ck("attack " + expect, name_of() == expect, name_of())
			ck("attack scaled to dur " + expect, absf(anim.out_t - 0.3 / 0.6 * anim.length_id(anim.out_clip)) < 0.0001)
	# Archer: draw, volley draw, shoot, recoil.
	anim.pick(K.ARCHER, S.DRAW, 0, 0.3, 0.9, 0.0, 0.0, -1)
	ck("archer draw", name_of() == "bow_draw", name_of())
	anim.pick(K.ARCHER, S.DRAW, 1, 0.3, 0.9, 0.0, 0.0, -1)
	ck("archer volley draw", name_of() == "bow_volley_draw", name_of())
	anim.pick(K.ARCHER, S.DRAW, 0, 2.0, 3.0, 0.0, 0.0, -1)
	ck("archer long aim holds", name_of() == "bow_hold" and anim.out_mode == 2, name_of())
	anim.pick(K.ARCHER, S.SHOOT, 1, 0.1, 0.2, 0.0, 0.0, -1)
	ck("archer volley shoot", name_of() == "bow_volley_shoot", name_of())
	anim.pick(K.ARCHER, S.RECOVER, 0, 0.1, 0.5, 0.0, 0.0, -1)
	ck("archer recoil", name_of() == "bow_recoil", name_of())
	# Shield: raise, hold, impact; other kinds have no shield.
	anim.pick(K.SWORD, S.BLOCK, 0, 0.05, 0.0, 0.0, 0.0, -1)
	ck("shield raise", name_of() == "blade_shield_raise", name_of())
	anim.pick(K.SWORD, S.BLOCK, 0, 1.0, 0.0, 0.0, 0.0, -1)
	ck("shield hold", name_of() == "blade_shield_hold" and anim.out_mode == 2, name_of())
	anim.impact = 0.05
	anim.pick(K.SWORD, S.BLOCK, 0, 1.0, 0.0, 0.0, 0.0, -1)
	ck("shield impact", name_of() == "blade_shield_impact" and absf(anim.out_t - 0.05) < 0.0001, name_of())
	anim.impact = -1.0
	anim.pick(K.SPEAR, S.BLOCK, 0, 1.0, 0.0, 0.0, 0.0, -1)
	ck("spear block falls back to the combat stance", name_of() == "spear_engage", name_of())
	# Hits.
	for a in 5:
		anim.pick(K.SWORD, S.HIT, a, 0.1, 0.4, 0.0, 0.0, -1)
		var expect: String = ["blade_hit_f", "blade_hit_b", "blade_hit_l", "blade_hit_r", "blade_stagger"][a]
		ck("hit act %d" % a, name_of() == expect, name_of())
	anim.pick(K.CAPTAIN, S.HIT, 1, 0.1, 0.4, 0.0, 0.0, -1)
	ck("captain shares the blade hit clips", name_of() == "blade_hit_b", name_of())
	anim.pick(K.ARCHER, S.STAGGER, 0, 0.1, 1.1, 0.0, 0.0, -1)
	ck("stagger", name_of() == "bow_stagger", name_of())
	# Falls, lying, get up, death: shared clips, variants by act.
	for a in 4:
		anim.pick(K.SPEAR, S.AIR, a, 0.2, 0.8, 0.0, 0.0, -1)
		ck("air %d" % a, name_of() == "any_air_%d" % a, name_of())
		anim.pick(K.SPEAR, S.DOWN, a, 0.2, 0.8, 0.0, 0.0, -1)
		ck("down %d" % a, name_of() == "any_down_%d" % a and anim.out_mode == 2, name_of())
		anim.lying = false
		anim.pick(K.SPEAR, S.DEAD, a, 0.5, 0.0, 0.0, 0.0, -1)
		ck("death %d" % a, name_of() == "any_death_%d" % a and absf(anim.out_t - 0.5) < 0.0001, name_of())
		anim.lying = true
		anim.pick(K.SPEAR, S.DEAD, a, 0.5, 0.0, 0.0, 0.0, -1)
		ck("death from the ground %d lies at once" % a, absf(anim.out_t - anim.length_id(anim.out_clip)) < 0.0001)
		anim.lying = false
	anim.pick(K.SWORD, S.GETUP, 0, 0.3, 0.9, 0.0, 0.0, -1)
	ck("getup roll", name_of() == "any_getup_0", name_of())
	anim.pick(K.SWORD, S.GETUP, 1, 0.3, 0.9, 0.0, 0.0, -1)
	ck("getup push", name_of() == "any_getup_1", name_of())
	anim.pick(K.CAPTAIN, S.PANIC, 0, 0.3, 0.0, 0.0, 0.0, -1)
	ck("panic runs with min speed", name_of() == "any_panic" and anim.out_mode == 1 and anim.out_min_speed > 0.0, name_of())
	anim.pick(K.CAPTAIN, S.CHEER, 1, 0.3, 0.0, 0.0, 0.0, -1)
	ck("captain cheer shout", name_of() == "blade_cheer_1", name_of())
	# Locomotion: idle, walk, run, strafe, backwards, combat steps.
	anim.pick(K.SPEAR, S.IDLE, 0, 0.0, 0.0, 0.0, 0.0, -1)
	ck("idle", name_of() == "spear_idle" and anim.out_mode == 2, name_of())
	anim.pick(K.SPEAR, S.MOVE, 0, 0.0, 0.0, 1.5, 0.0, -1)
	ck("walk", name_of() == "spear_walk" and anim.out_mode == 1 and anim.out_dir > 0.0, name_of())
	anim.pick(K.SPEAR, S.MOVE, 0, 0.0, 0.0, 4.0, 0.0, -1)
	ck("run", name_of() == "spear_run", name_of())
	anim.pick(K.SPEAR, S.MOVE, 0, 0.0, 0.0, 0.0, 1.5, -1)
	ck("strafe left", name_of() == "spear_side_l", name_of())
	anim.pick(K.SPEAR, S.MOVE, 0, 0.0, 0.0, 0.0, -1.5, -1)
	ck("strafe right", name_of() == "spear_side_r", name_of())
	anim.pick(K.SPEAR, S.MOVE, 0, 0.0, 0.0, -1.5, 0.0, -1)
	ck("backwards walk plays reversed", name_of() == "spear_walk" and anim.out_dir < 0.0, name_of())
	anim.pick(K.SWORD, S.ENGAGE, 0, 0.0, 0.0, 0.0, 0.0, -1)
	ck("engage in place", name_of() == "blade_engage" and anim.out_mode == 2, name_of())
	anim.pick(K.SWORD, S.ENGAGE, 0, 0.0, 0.0, 0.0, 0.5, -1)
	ck("engage sidestep left", name_of() == "blade_engage_l", name_of())
	anim.pick(K.SWORD, S.ENGAGE, 0, 0.0, 0.0, 0.5, 0.0, -1)
	ck("engage step forward", name_of() == "blade_engage_f", name_of())
	anim.pick(K.SWORD, S.MOVE, 1, 0.0, 0.0, 0.6, 0.0, -1)
	ck("shield wall advance", name_of() == "blade_shield_walk", name_of())
	anim.pick(K.ARCHER, S.MOVE, 2, 0.0, 0.0, -0.8, 0.0, -1)
	ck("archer crouch retreat", name_of() == "bow_crouch" and anim.out_dir < 0.0, name_of())
	anim.pick(K.CAPTAIN, S.MOVE, 3, 0.0, 0.0, 4.0, 0.0, -1)
	ck("captain charge", name_of() == "blade_cap_charge", name_of())
	anim.pick(K.CAPTAIN, S.MOVE, 0, 0.0, 0.0, 4.0, 0.0, -1)
	ck("captain run", name_of() == "blade_cap_run", name_of())
	# Hysteresis: a runner at 2.5 m/s keeps running, a walker at 2.5 m/s keeps walking.
	var run_id := anim.id_of("spear_run")
	var walk_id := anim.id_of("spear_walk")
	anim.pick(K.SPEAR, S.MOVE, 0, 0.0, 0.0, 2.5, 0.0, run_id)
	ck("run holds at 2.5", name_of() == "spear_run", name_of())
	anim.pick(K.SPEAR, S.MOVE, 0, 0.0, 0.0, 2.5, 0.0, walk_id)
	ck("walk holds at 2.5", name_of() == "spear_walk", name_of())

func run() -> int:
	anim = CrowdAnim.new(false)
	t_tables()
	var n := t_cover()
	print("mapping: %d pick() calls (18 states x 4 kinds x 8 acts x speeds x headings x timers)" % n)
	t_semantics()
	print("")
	print("clips: %d  rows: %d  checks: %d  failed: %d" % [anim.names.size(), anim.rows, checks, fails])
	return fails

func _init() -> void:
	pass

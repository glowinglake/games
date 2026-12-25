extends RefCounted
## gdsim test (engine lead): MoveSet, HitShape and the data of Zhao Yun.
## Run: python3 tools/check/gdsim.py tools/check/tests/engine_moveset.gd
## The old table (OLD) is the ATTACKS constant of the game the user played (backups/good-user-ok/scripts/combo.gd):
## the new data must give the same times and numbers. One change by design (docs/HEROES.md): L4 now continues to the new L5 (pickup).

const OLD := {
	"L1": {"dur": 0.46, "hits": [0.16], "cancel": 0.27, "range": 2.7, "arc": 80.0, "dmg": 12.0, "knock": 3.0, "launch": 0.0, "lunge": 3.0, "stop": 0.035, "light": "L2", "heavy": "H2"},
	"L2": {"dur": 0.46, "hits": [0.15], "cancel": 0.27, "range": 2.7, "arc": 80.0, "dmg": 12.0, "knock": 3.0, "launch": 0.0, "lunge": 3.0, "stop": 0.035, "light": "L3", "heavy": "H3"},
	"L3": {"dur": 0.52, "hits": [0.20], "cancel": 0.32, "range": 2.9, "arc": 60.0, "dmg": 16.0, "knock": 4.0, "launch": 0.0, "lunge": 4.0, "stop": 0.045, "light": "L4", "heavy": "H4"},
	"L4": {"dur": 0.62, "hits": [0.18, 0.34], "cancel": 0.46, "range": 3.0, "arc": 180.0, "dmg": 14.0, "knock": 6.0, "launch": 3.5, "lunge": 2.0, "stop": 0.05, "light": "L5", "heavy": "H5"},
	"H1": {"dur": 0.66, "hits": [0.26], "cancel": 0.50, "range": 3.8, "arc": 28.0, "dmg": 30.0, "knock": 11.0, "launch": 2.5, "lunge": 10.0, "stop": 0.07, "light": "L1", "heavy": ""},
	"H2": {"dur": 0.64, "hits": [0.24], "cancel": 0.44, "range": 3.0, "arc": 75.0, "dmg": 18.0, "knock": 1.2, "launch": 8.5, "lunge": 3.0, "stop": 0.07, "light": "L1", "heavy": ""},
	"H3": {"dur": 0.90, "hits": [0.16, 0.34, 0.52, 0.70], "cancel": 0.78, "range": 3.1, "arc": 180.0, "dmg": 10.0, "knock": 2.0, "launch": 1.5, "lunge": 4.0, "stop": 0.025, "light": "L1", "heavy": ""},
	"H4": {"dur": 0.80, "hits": [0.34], "cancel": 0.62, "range": 5.2, "arc": 70.0, "dmg": 34.0, "knock": 10.0, "launch": 5.0, "lunge": 2.0, "stop": 0.09, "light": "L1", "heavy": ""},
	"H5": {"dur": 1.05, "hits": [0.52], "cancel": 0.86, "range": 5.6, "arc": 180.0, "dmg": 45.0, "knock": 9.0, "launch": 8.0, "lunge": 3.0, "stop": 0.12, "light": "L1", "heavy": ""},
	"JL": {"dur": 0.42, "hits": [0.14], "cancel": 0.40, "range": 3.0, "arc": 100.0, "dmg": 16.0, "knock": 4.0, "launch": 3.0, "lunge": 2.0, "stop": 0.045, "light": "", "heavy": ""},
	"JH": {"dur": 0.95, "hits": [0.42], "cancel": 0.80, "range": 4.6, "arc": 180.0, "dmg": 34.0, "knock": 8.0, "launch": 7.0, "lunge": 2.0, "stop": 0.10, "light": "L1", "heavy": ""},
}

var fails := 0
var total := 0

func ck(name: String, ok: bool, info := "") -> void:
	total += 1
	if not ok:
		fails += 1
		print("FAIL  %s  %s" % [name, info])

func near(a: float, b: float, eps := 0.0001) -> bool:
	return absf(a - b) <= eps

func new_set(scale := 1.0) -> MoveSet:
	var ms := MoveSet.new()
	ms.setup(GameData.hero("zhao_yun"))
	ms.time_scale = scale
	return ms

## Runs a move from its start to its end with a fixed step. Returns {"hits": [real times], "events": n, "end": time}.
func play(id: String, dt: float, scale := 1.0) -> Dictionary:
	var ms := new_set(scale)
	var out := {"hits": [], "idx": [], "events": 0, "end": -1.0, "fx": 0, "sfx": 0}
	var ev: Array = ms.start(id)
	var clock := 0.0
	var n := 0
	while true:
		for e in ev:
			out["events"] += 1
			match str(e["type"]):
				"hit":
					out["hits"].append(clock)
					out["idx"].append(int(e["index"]))
				"fx":
					out["fx"] += 1
				"sfx":
					out["sfx"] += 1
				"end":
					out["end"] = clock
		if out["end"] >= 0.0 or n > 100000:
			break
		clock += dt
		n += 1
		ev = ms.advance(dt)
	return out

# ---------------------------------------------------------------- data

func t_data() -> void:
	var hero := GameData.hero("zhao_yun")
	ck("hero data loaded", not hero.is_empty())
	var moves: Dictionary = hero.get("moves", {})
	for id in ["L1", "L2", "L3", "L4", "L5", "H1", "H2", "H3", "H4", "H5", "JL", "JH", "DA", "MU", "MF"]:
		ck("move exists " + id, moves.has(id))
	var ms := new_set()
	for id in moves:
		var m: Dictionary = ms.move(id)
		var dur: float = m["dur"]
		var keys: Array = m["keys"]
		ck("%s: keys exist" % id, keys.size() >= 2)
		var last_t := -1.0
		var sorted := true
		var finite := true
		for k in keys:
			if float(k["t"]) < last_t:
				sorted = false
			last_t = float(k["t"])
			for jn in k["pose"]:
				for c in k["pose"][jn]:
					if not is_finite(float(c)) or absf(float(c)) > 400.0:
						finite = false
			if not is_finite(float(k["lift"])) or not is_finite(float(k["spin"])):
				finite = false
		ck("%s: keys sorted" % id, sorted)
		ck("%s: pose numbers finite" % id, finite)
		ck("%s: first key at 0" % id, near(float(keys[0]["t"]), 0.0))
		ck("%s: last key at dur" % id, near(float(keys[keys.size() - 1]["t"]), dur), "%s vs %s" % [keys[keys.size() - 1]["t"], dur])
		var hits: Array = m["hits"]
		var ordered := true
		var inside := true
		for i in hits.size():
			if i > 0 and float(hits[i]["t"]) < float(hits[i - 1]["t"]):
				ordered = false
			if float(hits[i]["t"]) <= 0.0 or float(hits[i]["t"]) > dur + 0.0001:
				inside = false
		ck("%s: hits ordered" % id, ordered)
		ck("%s: hits inside the move" % id, inside)
		ck("%s: at least one hit" % id, hits.size() >= 1)
		ck("%s: cancel <= dur (99 = no cancel)" % id, float(m["cancel"]) <= dur + 0.0001 or float(m["cancel"]) >= 90.0)
	var l1 := ms.info("L1")
	ck("L1 first hit 0.10..0.24", float(l1["first_hit"]) >= 0.10 and float(l1["first_hit"]) <= 0.24, str(l1["first_hit"]))
	# MU loop: spin at both ends of the loop equal modulo 360
	var mu: Dictionary = ms.move("MU")
	ck("MU has a loop", bool(mu["has_loop"]))
	var spin_a := -1.0
	var spin_b := -1.0
	for k in mu["keys"]:
		if near(float(k["t"]), float(mu["loop_start"])):
			spin_a = float(k["spin"])
		if near(float(k["t"]), float(mu["loop_end"])):
			spin_b = float(k["spin"])
	ck("MU loop spin equal modulo 360", near(fposmod(spin_a, 360.0), fposmod(spin_b, 360.0)), "%s %s" % [spin_a, spin_b])
	var mf: Dictionary = ms.move("MF")
	ck("MF finisher hit 60..90 damage", float(mf["hits"][0]["dmg"]) >= 60.0 and float(mf["hits"][0]["dmg"]) <= 90.0)
	ck("MU hits 14..20 each", float(mu["hits"][0]["dmg"]) >= 14.0 and float(mu["hits"][0]["dmg"]) <= 20.0)

func t_parity() -> void:
	var ms := new_set()
	for id in OLD:
		var o: Dictionary = OLD[id]
		var m: Dictionary = ms.move(id)
		ck("%s dur" % id, near(float(m["dur"]), float(o["dur"])))
		ck("%s cancel" % id, near(float(m["cancel"]), float(o["cancel"])))
		ck("%s light" % id, str(m["light"]) == str(o["light"]), str(m["light"]))
		ck("%s heavy" % id, str(m["heavy"]) == str(o["heavy"]), str(m["heavy"]))
		ck("%s lunge" % id, near(float(m["lunge"]), float(o["lunge"])))
		var times: Array = o["hits"]
		ck("%s hit count" % id, m["hits"].size() == times.size(), str(m["hits"].size()))
		for i in mini(times.size(), m["hits"].size()):
			var h: Dictionary = m["hits"][i]
			ck("%s hit %d time" % [id, i], near(float(h["t"]), float(times[i])))
			for k in ["range", "arc", "dmg", "knock", "launch", "stop"]:
				ck("%s hit %d %s" % [id, i, k], near(float(h[k]), float(o[k])), "%s vs %s" % [h[k], o[k]])
			ck("%s hit %d ground" % [id, i], bool(h["ground"]) == (id == "H5" or id == "JH"))
	# MU: 11 hits in the old table up to 2.25, the slam at 2.80 became the finisher at 0.55
	var mu: Dictionary = ms.move("MU")
	var mf: Dictionary = ms.move("MF")
	# The author of the hero may tune MU and MF (docs/HERO_AUTHOR.md): check the rules, not the numbers.
	ck("MU has hits, all inside the move", mu["hits"].size() >= 1 and float(mu["hits"][mu["hits"].size() - 1]["t"]) <= float(mu["dur"]) + 0.0001)
	ck("MF has a slam with launch", mf["hits"].size() >= 1 and float(mf["hits"][0]["launch"]) >= 5.0 and float(mf["hits"][0]["dmg"]) >= 30.0)
	ck("MU loop is inside the move", bool(mu["has_loop"]) and float(mu["loop_start"]) < float(mu["loop_end"]) and float(mu["loop_end"]) <= float(mu["dur"]) + 0.0001)
	ck("H5 armor", int(ms.move("H5")["armor"]) == 1 and int(ms.move("L1")["armor"]) == 0)

# ---------------------------------------------------------------- state machine

func t_hits_once() -> void:
	for id in ["L1", "L2", "L3", "L4", "L5", "H1", "H2", "H3", "H4", "H5", "JL", "JH", "DA", "MF"]:
		var want: int = new_set().move(id)["hits"].size()
		for dt in [1.0 / 30.0, 1.0 / 60.0, 1.0 / 144.0, 0.05]:
			var r := play(id, dt)
			ck("%s: %d hits at dt %.4f" % [id, want, dt], r["hits"].size() == want, str(r["hits"].size()))
			var in_order := true
			for i in r["idx"].size():
				if int(r["idx"][i]) != i:
					in_order = false
			ck("%s: hit indices in order at dt %.4f" % [id, dt], in_order)
			ck("%s: move ends at dur at dt %.4f" % [id, dt], absf(float(r["end"]) - float(new_set().move(id)["dur"])) <= dt + 0.0001, str(r["end"]))
	# hit times come at the right instant (one frame of error at most)
	var r2 := play("L1", 1.0 / 60.0)
	ck("L1 hit at 0.16 s", absf(float(r2["hits"][0]) - 0.16) <= 1.0 / 60.0 + 0.0001, str(r2["hits"]))
	var r3 := play("H3", 1.0 / 60.0)
	ck("H3 four hits 0.18 apart", r3["hits"].size() == 4 and absf(float(r3["hits"][3]) - 0.70) <= 1.0 / 60.0 + 0.0001, str(r3["hits"]))
	# a faster weapon plays the same move in less time
	var r4 := play("L1", 1.0 / 60.0, 1.5)
	ck("speed 1.5: L1 hit at 0.107 s", absf(float(r4["hits"][0]) - 0.16 / 1.5) <= 1.0 / 60.0 + 0.0001, str(r4["hits"]))

## Plays n light moves (L1 .. Ln), then presses heavy; returns the id of the move that follows.
func heavy_after(n: int) -> String:
	var ms := new_set()
	if n == 0:
		ms.press("heavy")
		return ms.cur
	ms.press("light")
	var made := 1
	var guard := 0
	while made < n and guard < 3000:
		ms.press("light")
		for e in ms.advance(1.0 / 60.0):
			if str(e["type"]) == "chain":
				made += 1
		guard += 1
	ms.queued = ""
	ms.press("heavy")
	var got := ""
	guard = 0
	while got == "" and guard < 300:
		for e in ms.advance(1.0 / 60.0):
			if str(e["type"]) == "chain":
				got = str(e["move"])
		guard += 1
	return got

func t_chain() -> void:
	var ms := new_set()
	var seq: Array = []
	var ev: Array = ms.press("light")
	seq.append(ms.cur)
	var frames := 0
	while frames < 400 and seq.size() < 7:
		for e in ms.advance(1.0 / 60.0):
			if str(e["type"]) == "chain":
				seq.append(str(e["move"]))
		ms.press("light")
		frames += 1
	ck("light chain L1 L2 L3 L4 L5 L1 L2", seq == ["L1", "L2", "L3", "L4", "L5", "L1", "L2"], str(seq))
	# heavy after n lights is H(n+1)
	for n in [0, 1, 2, 3, 4]:
		var want := "H%d" % (n + 1)
		ck("heavy after %d lights is %s" % [n, want], heavy_after(n) == want, heavy_after(n))
	# the press of a move that is idle in the air
	var air := new_set()
	air.press_air("light")
	ck("air light is JL", air.cur == "JL")
	air.press_air("heavy")
	ck("air heavy from JL is JH", air.cur == "JH")
	air.press_air("light")
	ck("air light does not interrupt JH", air.cur == "JH")

func t_musou() -> void:
	var ms := new_set()
	var ev: Array = ms.musou_begin()
	var clock := 0.0
	var hits := 0
	var mf_started := -1.0
	var mf_hits := 0
	var ended := -1.0
	var mu_end := float(ms.move("MU")["loop_end"])
	var wraps_ok := true
	var last_t := 0.0
	while clock < 8.0 and ended < 0.0:
		for e in ev:
			if str(e["type"]) == "hit":
				if str(e["move"]) == "MU":
					hits += 1
				else:
					mf_hits += 1
			elif str(e["type"]) == "chain" and str(e["move"]) == "MF":
				mf_started = clock
			elif str(e["type"]) == "end":
				ended = clock
		if ms.cur == "MU" and ms.t > mu_end + 0.0001:
			wraps_ok = false
		clock += 1.0 / 60.0
		if clock > 3.0:
			ms.mu_hold = false      # release at 3 s
		ev = ms.advance(1.0 / 60.0)
	ck("MU keeps looping while held (t stays in the loop)", wraps_ok)
	ck("MU: more hits than one pass", hits > ms.move("MU")["hits"].size(), str(hits))
	ck("MU: release at 3 s starts MF at once", mf_started > 2.9 and mf_started < 3.1, str(mf_started))
	ck("MF hits once each", mf_hits == ms.move("MF")["hits"].size(), str(mf_hits))
	ck("MF ends at its dur after it starts", absf(ended - mf_started - float(ms.move("MF")["dur"])) <= 0.05, "%s %s" % [ended, mf_started])
	# release at once: the cast lasts at least 1.0 s
	var m2 := new_set()
	m2.musou_begin()
	m2.mu_hold = false
	var t_chain := -1.0
	var c2 := 0.0
	while c2 < 3.0 and t_chain < 0.0:
		for e in m2.advance(1.0 / 60.0):
			if str(e["type"]) == "chain":
				t_chain = c2
		c2 += 1.0 / 60.0
	ck("MU minimum 1.0 s", t_chain >= 0.98 and t_chain <= 1.05, str(t_chain))

func t_hold() -> void:
	var ms := new_set()
	ms.tele_scale = 1.0
	var ev: Array = ms.press("light")
	var tele := -1.0
	for e in ev:
		if str(e["type"]) == "telegraph":
			tele = float(e["time"])
	ck("AI light gets a 0.30 s wind-up hold", near(tele, 0.30), str(tele))
	var clock := 0.0
	var first_hit := -1.0
	while clock < 1.0 and first_hit < 0.0:
		for e in ms.advance(1.0 / 60.0):
			if str(e["type"]) == "hit":
				first_hit = clock
		clock += 1.0 / 60.0
		if clock < 0.29:
			ck("no move time before the hold ends", near(ms.t, 0.0) or clock >= 0.29)
	ck("AI L1 hits at hold + 0.16 s", absf(first_hit - 0.46) <= 0.03, str(first_hit))
	var h := new_set()
	h.tele_scale = 1.0
	var ev2: Array = h.press("heavy")
	var t2 := -1.0
	for e in ev2:
		if str(e["type"]) == "telegraph":
			t2 = float(e["time"])
	ck("AI heavy gets a 0.45 s hold", near(t2, 0.45), str(t2))
	var p := new_set()
	var ev3: Array = p.press("light")
	var any_tele := false
	for e in ev3:
		if str(e["type"]) == "telegraph":
			any_tele = true
	ck("the player has no hold", not any_tele)

# ---------------------------------------------------------------- charge (hold the heavy key, zhang_fei H1)

func charge_set() -> MoveSet:
	var ms := MoveSet.new()
	ms.setup(GameData.hero("zhang_fei"))
	return ms

func run_charge(ms: MoveSet, secs: float, held: bool) -> Array:
	var out: Array = []
	var clock := 0.0
	ms.heavy_held = held
	while clock < secs - 0.0001:
		out.append_array(ms.advance(1.0 / 60.0))
		clock += 1.0 / 60.0
	return out

func t_charge() -> void:
	var ms := charge_set()
	ck("zhang_fei H1 has a charge", not ms.move("H1").is_empty() and not (ms.move("H1")["charge"] as Dictionary).is_empty())
	var tc := float((ms.move("H1")["charge"] as Dictionary)["t"])
	ms.heavy_held = true
	ms.start("H1")
	run_charge(ms, 0.5, true)
	ck("held key: the pose waits at charge.t", ms.charging and near(ms.t, tc, 0.001), "%s %s" % [ms.charging, ms.t])
	var evs := run_charge(ms, 0.8, true)         # held 0.8 s in total after the freeze: stage 1 (0.5) only
	var stage1_fx := 0
	for e in evs:
		if str(e["type"]) == "fx" and int(e["e"].get("stage", 0)) == 1:
			stage1_fx += 1
	ck("stage 1 is reached once and plays its fx once", ms.charge_stage == 1 and stage1_fx == 3, "%d %d" % [ms.charge_stage, stage1_fx])
	var rel := run_charge(ms, 0.05, false)
	var started := ""
	for e in rel:
		if str(e["type"]) == "chain":
			started = str(e["move"])
	ck("release at stage 1 starts H1_1", started == "H1_1" and ms.cur == "H1_1" and not ms.charging, started)
	var ms3 := charge_set()
	ms3.start("H1")
	run_charge(ms3, 0.3, true)
	run_charge(ms3, 2.0, true)
	ck("held 2 s: stage 3", ms3.charge_stage == 3, str(ms3.charge_stage))
	run_charge(ms3, 0.05, false)
	ck("release at stage 3 starts H1_3", ms3.cur == "H1_3")
	var tap := charge_set()
	tap.start("H1")
	run_charge(tap, 0.1, true)
	run_charge(tap, 0.5, false)
	var hit := false
	var tap2 := charge_set()
	tap2.start("H1")
	var evs2 := run_charge(tap2, 0.1, true)
	evs2.append_array(run_charge(tap2, 1.0, false))
	for e in evs2:
		if str(e["type"]) == "hit":
			hit = true
	ck("a tap is the normal H1 (key up before charge.t)", hit and not tap2.charging)
	var early := charge_set()
	early.start("H1")
	run_charge(early, 0.5, true)
	run_charge(early, 0.1, false)
	ck("release at stage 0 goes on with H1", early.cur == "H1" and not early.charging)
	var ai := charge_set()
	ai.press("heavy")
	run_charge(ai, 0.6, false)
	ck("a fighter that never holds never charges", not ai.charging)

# ---------------------------------------------------------------- shapes

func t_shapes() -> void:
	var o := Vector2.ZERO
	var f := Vector2(0.0, 1.0)
	var arc := {"shape": "arc", "range": 2.7, "arc": 80.0}
	ck("arc: ahead", HitShape.hits(arc, o, f, Vector2(0.0, 2.0)))
	ck("arc: too far", not HitShape.hits(arc, o, f, Vector2(0.0, 3.2)))
	ck("arc: edge of range counts with the body radius", HitShape.hits(arc, o, f, Vector2(0.0, 2.9)))
	ck("arc: at 70 degrees", HitShape.hits(arc, o, f, Vector2(sin(deg_to_rad(70.0)) * 2.0, cos(deg_to_rad(70.0)) * 2.0)))
	ck("arc: at 100 degrees", not HitShape.hits(arc, o, f, Vector2(sin(deg_to_rad(100.0)) * 2.0, cos(deg_to_rad(100.0)) * 2.0)))
	ck("arc: behind but close (inside 0.9 m)", HitShape.hits(arc, o, f, Vector2(0.0, -0.5)))
	ck("arc 180: all around", HitShape.hits({"shape": "arc", "range": 3.0, "arc": 180.0}, o, f, Vector2(0.0, -2.5)))
	var circle := {"shape": "circle", "range": 1.5, "offset": 3.0}
	ck("circle: at the centre", HitShape.hits(circle, o, f, Vector2(0.0, 3.0)))
	ck("circle: at the attacker", not HitShape.hits(circle, o, f, Vector2(0.0, 0.0)))
	var line := {"shape": "line", "range": 8.0, "width": 2.0}
	ck("line: ahead inside width", HitShape.hits(line, o, f, Vector2(0.8, 6.0)))
	ck("line: outside width", not HitShape.hits(line, o, f, Vector2(1.6, 6.0)))
	ck("line: beyond range", not HitShape.hits(line, o, f, Vector2(0.0, 9.0)))
	ck("line: behind", not HitShape.hits(line, o, f, Vector2(0.0, -2.0)))
	var ring := {"shape": "ring", "range": 6.0, "inner": 3.0}
	ck("ring: inside the ring", HitShape.hits(ring, o, f, Vector2(4.0, 0.0)))
	ck("ring: in the hole", not HitShape.hits(ring, o, f, Vector2(1.0, 0.0)))
	ck("ring: outside", not HitShape.hits(ring, o, f, Vector2(7.0, 0.0)))
	var cone := {"shape": "cone_far", "from": 4.0, "range": 10.0, "arc": 30.0}
	ck("cone_far: far ahead", HitShape.hits(cone, o, f, Vector2(0.0, 7.0)))
	ck("cone_far: too close", not HitShape.hits(cone, o, f, Vector2(0.0, 2.0)))
	ck("cone_far: wide angle", not HitShape.hits(cone, o, f, Vector2(6.0, 4.0)))
	ck("bound covers the shapes", HitShape.bound(arc) >= 2.7 and HitShape.bound(circle) >= 4.5 and HitShape.bound(line) >= 8.0)

func run() -> int:
	t_data()
	t_parity()
	t_hits_once()
	t_chain()
	t_musou()
	t_hold()
	t_charge()
	t_shapes()
	print("engine_moveset: %d checks, %d failed" % [total, fails])
	return fails

func _init() -> void:
	pass

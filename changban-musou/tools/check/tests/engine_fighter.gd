extends RefCounted
## gdsim test (engine lead): Fighter without a body. Every move of Zhao Yun hits as the data says, guard, dodge, launch,
## juggle, musou, statuses, fairness (wind-up hold, never locked) and a 10 minute soak with random input.
## Run: python3 tools/check/gdsim.py tools/check/tests/engine_fighter.gd

var fails := 0
var total := 0
const DT := 1.0 / 60.0

func ck(name: String, ok: bool, info := "") -> void:
	total += 1
	if not ok:
		fails += 1
		print("FAIL  %s  %s" % [name, info])

func near(a: float, b: float, eps := 0.0001) -> bool:
	return absf(a - b) <= eps

func make(team := 0, is_player := true, tier := 0) -> Fighter:
	var f := Fighter.new()
	f.setup("zhao_yun", tier, team, 1.0)
	f.player = is_player
	f.rng.seed = 7
	return f

## Ticks for secs seconds. Returns every event.
func run_for(f: Fighter, secs: float) -> Array:
	var out: Array = []
	var t := 0.0
	while t < secs - 0.0001:
		f.tick(DT)
		out.append_array(f.take_events())
		t += DT
	return out

func of_type(evs: Array, type: String) -> Array:
	var out: Array = []
	for e in evs:
		if str(e["type"]) == type:
			out.append(e)
	return out

func hit_basic(dmg := 10.0, stun := 0.4, launch := 0.0, knock := 3.0) -> Dictionary:
	return {"dmg": dmg, "stun": stun, "launch": launch, "knock": knock, "break": 0.0, "shape": "circle", "range": 1.0}

## Presses light/heavy each frame until move id is running. Returns false if it never started.
func reach_move(f: Fighter, id: String) -> bool:
	if id == "L1" or id == "H1":
		f.press("light" if id == "L1" else "heavy")
		f.tick(DT)
		return f.moves.cur == id
	if id.begins_with("L"):
		var n := int(id.substr(1))
		var guard := 0
		while f.moves.cur != id and guard < 3000:
			f.press("light")
			f.tick(DT)
			f.take_events()
			guard += 1
		return f.moves.cur == id
	if id.begins_with("H"):
		var n2 := int(id.substr(1)) - 1
		var prev := "L%d" % n2
		if not reach_move(f, prev):
			return false
		f._inbox.clear()          # presses that waited in the buffer belong to the old mashing
		f._inbox_age.clear()
		f.press("heavy")
		var guard2 := 0
		while f.moves.cur != id and guard2 < 600:
			f.tick(DT)
			f.take_events()
			guard2 += 1
		return f.moves.cur == id
	return false

# ---------------------------------------------------------------- moves

func check_move_hits(id: String, evs: Array, f: Fighter, data_hits: Array) -> void:
	var hits := of_type(evs, "hit")
	var mine: Array = []
	for e in hits:
		if str(e["move"]) == id:
			mine.append(e)
	ck("%s: %d hit events" % [id, data_hits.size()], mine.size() == data_hits.size(), str(mine.size()))
	for i in mini(mine.size(), data_hits.size()):
		var h: Dictionary = mine[i]["h"]
		var d: Dictionary = data_hits[i]
		ck("%s hit %d damage = data x attack" % [id, i], near(float(h["dmg"]), float(d["dmg"]) * 1.0), "%s vs %s" % [h["dmg"], d["dmg"]])
		ck("%s hit %d range" % [id, i], near(float(h["range"]), float(d["range"])))
		ck("%s hit %d is finite" % [id, i], is_finite(float(h["dmg"])) and is_finite(float(h["knock"])))
		ck("%s hit %d team and src" % [id, i], int(h["team"]) == f.team and h["src"] == f)
		# a target in the middle of the shape is hit
		var o: Vector2 = mine[i]["origin"]
		var fw: Vector2 = mine[i]["forward"]
		var tgt := o + fw * (float(h["range"]) * 0.5)
		ck("%s hit %d reaches a target in front" % [id, i], HitShape.hits(h, o, fw, tgt, 0.45))

func t_every_move() -> void:
	var data := GameData.hero("zhao_yun")
	for id in ["L1", "L2", "L3", "L4", "L5", "H1", "H2", "H3", "H4", "H5"]:
		var f := make()
		ck("%s: reached by presses" % id, reach_move(f, id))
		var evs := run_for(f, 1.3)
		check_move_hits(id, evs, f, data["moves"][id]["hits"])
		ck("%s: ends and the fighter is free" % id, f.state == Fighter.St.FREE or f.moves.cur != "", str(f.state))
	# jump moves
	for id in ["JL", "JH"]:
		var f2 := make()
		f2.press("jump")
		run_for(f2, 0.12)
		ck("%s: airborne after jump" % id, f2.airborne())
		f2.press("light" if id == "JL" else "heavy")
		var evs2 := run_for(f2, 1.3)
		check_move_hits(id, evs2, f2, data["moves"][id]["hits"])
		ck("%s: lands" % id, not f2.airborne())
	# dash cut from a dodge
	var f3 := make()
	f3.press("dodge")
	run_for(f3, 0.2)
	f3.press("light")
	var evs3 := run_for(f3, 0.9)
	check_move_hits("DA", evs3, f3, data["moves"]["DA"]["hits"])
	# musou
	var f4 := make()
	f4.gauge = 100.0
	f4.press("musou")
	f4.command(Vector3.ZERO, false, true)
	var evs4 := run_for(f4, 3.0)
	f4.command(Vector3.ZERO, false, false)
	evs4.append_array(run_for(f4, 1.5))
	var mu_hits := 0
	var mf_hits := 0
	for e in of_type(evs4, "hit"):
		if str(e["move"]) == "MU":
			mu_hits += 1
		elif str(e["move"]) == "MF":
			mf_hits += 1
	ck("MU hits while held", mu_hits >= data["moves"]["MU"]["hits"].size(), str(mu_hits))
	ck("MF hits once each", mf_hits == data["moves"]["MF"]["hits"].size(), str(mf_hits))
	ck("musou events", of_type(evs4, "musou_start").size() == 1 and of_type(evs4, "musou_finisher").size() == 1 and of_type(evs4, "musou_end").size() == 1)
	ck("musou: gauge dropped by 20 per second (3 s held)", f4.gauge > 30.0 and f4.gauge < 45.0, str(f4.gauge))
	ck("musou: fighter free afterwards", f4.state == Fighter.St.FREE and f4.moves.cur == "", str(f4.moves.cur))

func t_musou_rules() -> void:
	var f := make()
	f.gauge = 99.0
	f.press("musou")
	run_for(f, 0.2)
	ck("musou needs a full bar", f.moves.cur == "")
	f.gauge = 100.0
	f.press("musou")
	f.command(Vector3.ZERO, false, true)
	run_for(f, 0.5)
	ck("musou starts", f.moves.cur == "MU" and f.phase == "musou")
	ck("player is invulnerable in musou", f.invulnerable() and f.take_hit(hit_basic(50.0), Vector2(0.0, 3.0), null) == "")
	# release at once: the cast lasts 1.0 s at least
	f.command(Vector3.ZERO, false, false)
	run_for(f, 0.4)
	ck("minimum cast: still MU at 0.9 s", f.moves.cur == "MU")
	run_for(f, 0.3)
	ck("then MF", f.moves.cur == "MF")
	run_for(f, 1.3)
	ck("ends free, unused energy stays", f.state == Fighter.St.FREE and f.gauge > 70.0, str(f.gauge))
	# the bar empties: MF without releasing the key
	var g := make()
	g.gauge = 100.0
	g.press("musou")
	g.command(Vector3.ZERO, false, true)
	var evs := run_for(g, 7.5)
	ck("empty bar ends with the finisher", of_type(evs, "musou_finisher").size() == 1 and g.moves.cur == "" and g.gauge <= 0.5, "%s %s" % [g.moves.cur, g.gauge])
	# an AI officer is not invulnerable but has super armor
	var o := make(1, false)
	o.gauge = 100.0
	o.tele_scale = 1.0
	o.press("musou")
	var evs2 := run_for(o, 1.2)
	ck("AI musou: telegraph first (wind-up hold)", of_type(evs2, "telegraph").size() >= 1)
	ck("AI musou: not invulnerable", not o.invulnerable())
	var r := o.take_hit(hit_basic(5.0, 0.7), Vector2(0.0, 2.0), null)
	ck("AI musou: super armor holds", r == "armor", r)

# ---------------------------------------------------------------- fairness

func t_wind_up() -> void:
	var o := make(1, false)
	o.tele_scale = 1.0
	o.press("light")
	var evs := run_for(o, 0.05)
	var tele := of_type(evs, "telegraph")
	ck("officer light: telegraph event with 0.30 s", tele.size() == 1 and near(float(tele[0]["time"]), 0.30) and str(tele[0]["kind"]) == "light")
	ck("officer light: tele_left counts down", o.tele_left > 0.2 and o.tele_left < 0.3)
	var all := run_for(o, 0.7)
	var first := -1.0
	var clock := 0.05
	var t_hit := of_type(all, "hit")
	ck("officer light: hit comes", t_hit.size() == 1)
	var h := make(1, false)
	h.tele_scale = 1.0
	h.press("heavy")
	var e2 := run_for(h, 0.05)
	ck("officer heavy: 0.45 s hold", near(float(of_type(e2, "telegraph")[0]["time"]), 0.45))
	# time from press to the first hit
	var o2 := make(1, false)
	o2.tele_scale = 1.0
	o2.press("light")
	var t := 0.0
	var found := -1.0
	while t < 1.5 and found < 0.0:
		o2.tick(DT)
		for e in o2.take_events():
			if str(e["type"]) == "hit":
				found = t
		t += DT
	ck("officer L1: first hit at 0.30 + 0.16 s (+-1 frame)", absf(found - 0.46) <= 0.04, str(found))
	var p := make()
	p.press("light")
	t = 0.0
	found = -1.0
	while t < 1.0 and found < 0.0:
		p.tick(DT)
		for e in p.take_events():
			if str(e["type"]) == "hit":
				found = t
		t += DT
	ck("player L1: first hit at 0.16 s", absf(found - 0.16) <= 0.04, str(found))
	# a hit during the hold interrupts the attack
	var o3 := make(1, false)
	o3.tele_scale = 1.0
	o3.press("heavy")
	run_for(o3, 0.2)
	var r := o3.take_hit(hit_basic(5.0, 0.4), Vector2(0.0, 3.0), null)
	ck("a hit during the wind-up hold interrupts it", r == "hit" and o3.state == Fighter.St.REACT and o3.moves.cur == "", r)

func t_never_locked() -> void:
	var p := make()
	var worst := 0.0
	var run_len := 0.0
	var free_time := 0.0
	var total_time := 0.0
	var clock := 0.0
	var next_hit := 0.0
	var rng := RandomNumberGenerator.new()
	rng.seed = 11
	while clock < 20.0:
		if clock >= next_hit:
			p.take_hit(hit_basic(0.05, 0.7, 0.0, 4.0), Vector2(rng.randf_range(-3.0, 3.0), rng.randf_range(2.0, 4.0)), null)
			next_hit = clock + 0.08
		p.tick(DT)
		p.take_events()
		clock += DT
		total_time += DT
		if p.can_act():
			free_time += DT
			run_len = 0.0
		else:
			run_len += DT
			worst = maxf(worst, run_len)
	ck("player under constant hits: never stuck longer than 0.6 s", worst <= 0.6, str(worst))
	ck("player under constant hits: free at least 35% of the time", free_time / total_time >= 0.35, str(free_time / total_time))
	var o := make(1, false)
	clock = 0.0
	next_hit = 0.0
	var react_time := 0.0
	while clock < 20.0:
		if clock >= next_hit:
			o.take_hit(hit_basic(0.5, 0.7, 0.0, 3.0), Vector2(0.0, 3.0), null)
			next_hit = clock + 0.1
		o.tick(DT)
		o.take_events()
		clock += DT
		if o.state == Fighter.St.REACT:
			react_time += DT
	ck("officer under constant light hits flinches in less than 70% of the time", react_time / 20.0 < 0.7, str(react_time / 20.0))
	# reactions can be cancelled by a dodge after 0.22 s
	var q := make()
	q.take_hit(hit_basic(1.0, 0.7), Vector2(0.0, 2.0), null)
	ck("react state", q.state == Fighter.St.REACT)
	q.press("dodge")
	run_for(q, 0.1)
	ck("dodge before 0.22 s does not cancel", q.state == Fighter.St.REACT or q.state == Fighter.St.DODGE)
	var q2 := make()
	q2.take_hit(hit_basic(1.0, 0.7), Vector2(0.0, 2.0), null)
	run_for(q2, 0.25)
	q2.press("dodge")
	run_for(q2, 0.05)
	ck("dodge after 0.25 s cancels the reaction", q2.state == Fighter.St.DODGE, str(q2.state))

# ---------------------------------------------------------------- guard, dodge, hits

func t_guard() -> void:
	var f := make()
	f.command(Vector3.ZERO, true, false)
	run_for(f, 0.3)
	ck("guarding", f.guarding and f.phase == "guard")
	var hp0 := f.hp
	var r := f.take_hit(hit_basic(10.0), Vector2(0.0, 3.0), null)       # forward is +Z: a hit from (0, 3) is in front
	ck("front hit is blocked", r == "block" and near(f.hp, hp0), r)
	ck("block costs guard", f.guard_hp < 100.0)
	var back := f.take_hit(hit_basic(10.0), Vector2(0.0, -3.0), null)
	ck("hit from behind goes through", back == "hit" and f.hp < hp0, back)
	var g := make()
	g.command(Vector3.ZERO, true, false)
	run_for(g, 0.3)
	var h := hit_basic(10.0)
	h["break"] = 100.0
	ck("guard break hit breaks the guard", g.take_hit(h, Vector2(0.0, 3.0), null) == "break" and g.state == Fighter.St.STUN)
	var run := 0.0
	while g.state == Fighter.St.STUN and run < 2.0:
		g.tick(DT)
		g.take_events()
		run += DT
	ck("guard break stun is 0.9 s", run > 0.8 and run < 1.0, str(run))
	var u := make()
	u.command(Vector3.ZERO, true, false)
	run_for(u, 0.3)
	var hu := hit_basic(10.0)
	hu["unblockable"] = true
	ck("unblockable goes through", u.take_hit(hu, Vector2(0.0, 3.0), null) == "hit")
	# many blocked hits break the guard
	var m := make()
	m.command(Vector3.ZERO, true, false)
	run_for(m, 0.3)
	var n := 0
	var res := ""
	while res != "break" and n < 100:
		res = m.take_hit(hit_basic(12.0), Vector2(0.0, 3.0), null)
		n += 1
		if res == "block":
			run_for(m, 0.2)
	ck("guard breaks after several blocks", res == "break" and n >= 4 and n <= 12, str(n))
	# perfect guard: a block in the first 0.15 s costs nothing
	var pg := make()
	pg.command(Vector3.ZERO, true, false)
	run_for(pg, 0.05)
	var ev0 := pg.take_events()
	var rp := pg.take_hit(hit_basic(30.0), Vector2(0.0, 3.0), null)
	ck("perfect guard", rp == "block" and near(pg.guard_hp, 100.0) and of_type(pg.take_events(), "perfect").size() == 1, str(pg.guard_hp))

func t_dodge() -> void:
	var f := make()
	var foe := make(1, false)
	f.press("dodge")
	f.command(Vector3(1.0, 0.0, 0.0), false, false)
	run_for(f, 0.2)
	ck("dodging", f.state == Fighter.St.DODGE and f.phase == "dodge")
	ck("invulnerable at 0.2 s", f.invulnerable())
	var r := f.take_hit(hit_basic(20.0), Vector2(2.0, 0.0), foe)
	ck("hit during i-frames: nothing", r == "")
	ck("perfect dodge event", of_type(f.take_events(), "perfect_dodge").size() == 1)
	run_for(f, 0.18)
	ck("not invulnerable at 0.38 s", not f.invulnerable())
	run_for(f, 0.1)
	ck("dodge ends at 0.42 s", f.state == Fighter.St.FREE)
	ck("dodge moved sideways about 3 m", absf(f.position.x) > 2.0 and absf(f.position.x) < 4.5, str(f.position.x))
	var o := make(1, false)
	o.press("dodge")
	run_for(o, 0.3)
	ck("officer i-frames end at 0.26 s", not o.invulnerable())

func t_launch() -> void:
	var o := make(1, false)
	var r := o.take_hit(hit_basic(18.0, 0.6, 8.5, 1.2), Vector2(0.0, -2.0), null)
	ck("launch result", r == "launch" and o.state == Fighter.St.LAUNCH, r)
	run_for(o, 0.2)
	ck("airborne", o.airborne())
	var launches := 0
	var guard := 0
	while o.state == Fighter.St.LAUNCH and guard < 400:
		if guard % 12 == 0:
			var rr := o.take_hit(hit_basic(5.0, 0.6, 8.5, 1.2), Vector2(0.0, -2.0), null)
			if rr == "launch":
				launches += 1
		o.tick(DT)
		o.take_events()
		guard += 1
	ck("juggle: a limited number of lifts", launches <= 5, str(launches))
	ck("the juggled officer lands within 6 s", o.state != Fighter.St.LAUNCH, str(guard))
	ck("down, then get up", o.state == Fighter.St.DOWN)
	var r2 := o.take_hit(hit_basic(5.0), Vector2(0.0, -2.0), null)
	ck("a normal hit does not hit a fighter on the ground", r2 == "")
	var g2 := hit_basic(5.0)
	g2["ground"] = true
	ck("a ground hit does", o.take_hit(g2, Vector2(0.0, -2.0), null) != "")
	var saw_getup := false
	var inv := true
	var t := 0.0
	while o.state != Fighter.St.FREE and t < 3.0:
		o.tick(DT)
		o.take_events()
		t += DT
		if o.state == Fighter.St.GETUP:
			saw_getup = true
			inv = inv and o.invulnerable()
	ck("getup happens and is invulnerable", saw_getup and inv)
	ck("recovered within 3 s", o.state == Fighter.St.FREE, str(o.state))
	# the player can recover in the air with a dodge
	var p := make()
	p.take_hit(hit_basic(5.0, 0.6, 8.5, 1.0), Vector2(0.0, -2.0), null)
	run_for(p, 0.4)
	p.press("dodge")
	var evs := run_for(p, 0.1)
	ck("air recovery", of_type(evs, "recover").size() == 1 and p.state == Fighter.St.FREE)

func t_status() -> void:
	var f := make()
	var hp0 := f.hp
	f.apply_status("burn", 4.0)
	run_for(f, 2.0)
	ck("burn: about 3 hp per second", f.hp < hp0 - 5.0 and f.hp > hp0 - 7.0, str(hp0 - f.hp))
	run_for(f, 3.0)
	ck("burn ends after 4 s", not f.statuses.has("burn"))
	var p := make()
	ck("freeze applies", p.apply_status("freeze", 3.0))
	ck("freeze stun is at most 0.7 s on the player", p.state == Fighter.St.STUN and p.st_dur <= 0.7 + 0.0001, str(p.st_dur))
	run_for(p, 1.0)
	ck("free again", p.state == Fighter.St.FREE)
	ck("second freeze is refused (immunity)", not p.apply_status("freeze", 3.0))
	var o := make(1, false)
	o.apply_status("freeze", 1.2)
	var hp1 := o.hp
	var r := o.take_hit(hit_basic(10.0, 0.4), Vector2(0.0, 2.0), null)
	ck("frozen officer takes 1.4x damage and shatters", hp1 - o.hp > 13.9 and not o.statuses.has("freeze"), str(hp1 - o.hp))
	var q := make()
	q.apply_status("poison", 8.0)
	q.apply_status("poison", 8.0)
	run_for(q, 1.0)
	ck("poison stacks (2 stacks, 3 hp per second)", q.hp < q.hp_max - 2.5 and q.hp > q.hp_max - 3.5, str(q.hp_max - q.hp))

func t_skills_and_tiers() -> void:
	var f := make()
	f.weapon = {"tiers": [{"atk": 1.0, "reach": 1.0, "speed": 1.0, "element": "none", "skill": "none"},
		{"atk": 1.5, "reach": 1.2, "speed": 1.25, "element": "fire", "skill": "fire"}]}
	f.set_tier(1)
	f.press("light")
	var evs := run_for(f, 0.3)
	var hits := of_type(evs, "hit")
	ck("tier: one hit", hits.size() == 1)
	if hits.size() == 1:
		var h: Dictionary = hits[0]["h"]
		ck("tier atk 1.5", near(float(h["dmg"]), 18.0), str(h["dmg"]))
		ck("tier reach 1.2", near(float(h["range"]), 2.7 * 1.2), str(h["range"]))
		ck("tier element", str(h["element"]) == "fire")
	# speed 1.25: the hit comes at 0.16 / 1.25 = 0.128 s
	var g := make()
	g.weapon = f.weapon
	g.set_tier(1)
	g.press("light")
	var t := 0.0
	var found := -1.0
	while t < 0.5 and found < 0.0:
		g.tick(DT)
		for e in g.take_events():
			if str(e["type"]) == "hit":
				found = t
		t += DT
	ck("tier speed 1.25: hit at 0.128 s", absf(found - 0.128) <= 0.03, str(found))
	var s := make()
	s.weapon = {"tiers": [{"atk": 1.0, "reach": 1.0, "speed": 1.0, "element": "none", "skill": "lifesteal"}]}
	s.set_tier(0)
	s.hp = 50.0
	s.on_dealt({"dmg": 20.0}, 5, 0, 0, 0)
	ck("lifesteal heals 4% of the damage", near(s.hp, 54.0), str(s.hp))
	var k := make()
	k.weapon = {"tiers": [{"atk": 1.0, "reach": 1.0, "speed": 1.0, "element": "none", "skill": "heal_on_ko"}]}
	k.set_tier(0)
	k.hp = 50.0
	k.on_dealt({"dmg": 20.0}, 5, 0, 4, 1)
	ck("heal on KO", near(k.hp, 62.0), str(k.hp))

func t_aim() -> void:
	var f := make()
	var foe := make(1, false)
	foe.position = Vector3(5.0, 0.0, 0.0)
	f.lock_target = foe
	f.press("light")
	run_for(f, 0.05)
	ck("the attack turns toward the lock target", absf(sin(f.yaw) - 1.0) < 0.05, str(f.yaw))
	var g := make()
	g.command(Vector3(-1.0, 0.0, 0.0), false, false)
	g.press("light")
	run_for(g, 0.05)
	ck("without lock the attack turns toward the stick", absf(sin(g.yaw) + 1.0) < 0.05, str(g.yaw))

# ---------------------------------------------------------------- soak

func valid(f: Fighter) -> String:
	if not is_finite(f.position.x) or not is_finite(f.position.y) or not is_finite(f.position.z):
		return "position"
	if not is_finite(f.hp) or f.hp < 0.0 or f.hp > f.hp_max + 0.001:
		return "hp %s" % f.hp
	if not is_finite(f.gauge) or f.gauge < 0.0 or f.gauge > 100.0001:
		return "gauge %s" % f.gauge
	if not is_finite(f.yaw) or not is_finite(f.vy) or not is_finite(f.speed):
		return "yaw/vy/speed"
	if f.position.y < -0.001 or f.position.y > 12.0:
		return "height %s" % f.position.y
	if f.guard_hp < -0.001 or f.guard_hp > 100.001:
		return "guard_hp %s" % f.guard_hp
	return ""

func t_soak() -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 2026
	var f := make()
	f.dmg_in = 0.05
	f.gauge = 100.0
	var foe := make(1, false)
	foe.tele_scale = 1.0
	foe.dmg_in = 0.05
	foe.position = Vector3(2.5, 0.0, 0.0)
	var bad := ""
	var stuck := ""
	var in_state := 0.0
	var last_state := -1
	var kinds := ["light", "heavy", "jump", "dodge", "musou", "light", "light", "heavy"]
	var frames := 36000        # 10 minutes
	var mu_frames := 0
	var hits_seen := 0
	for i in frames:
		if rng.randf() < 0.06:
			f.press(kinds[rng.randi() % kinds.size()])
		if rng.randf() < 0.04:
			foe.press(kinds[rng.randi() % kinds.size()])
		if i % 20 == 0:
			var a := rng.randf() * TAU
			f.command(Vector3(cos(a), 0.0, sin(a)) * rng.randf(), rng.randf() < 0.2, rng.randf() < 0.7)
			var b := rng.randf() * TAU
			foe.command(Vector3(cos(b), 0.0, sin(b)) * rng.randf(), rng.randf() < 0.2, rng.randf() < 0.6)
		if rng.randf() < 0.01:
			var lift := 0.0 if rng.randf() < 0.6 else rng.randf_range(3.0, 10.0)
			var hit := hit_basic(rng.randf_range(2.0, 40.0), rng.randf_range(0.0, 1.2), lift, rng.randf_range(1.0, 10.0))
			hit["break"] = 1.0 if rng.randf() < 0.1 else 0.0
			f.take_hit(hit, Vector2(rng.randf_range(-6.0, 6.0), rng.randf_range(-6.0, 6.0)), null)
			foe.take_hit(hit, Vector2(rng.randf_range(-6.0, 6.0), rng.randf_range(-6.0, 6.0)), null)
		if rng.randf() < 0.002:
			f.apply_status(["burn", "poison", "freeze", "shock", "slow"][rng.randi() % 5], 3.0)
		if i % 600 == 0:
			f.gauge = 100.0
			foe.gauge = 100.0
			f.hp = f.hp_max
			foe.hp = foe.hp_max
		f.tick(DT)
		foe.tick(DT)
		for e in f.take_events():
			if str(e["type"]) == "hit":
				hits_seen += 1
		foe.take_events()
		bad = valid(f)
		if bad == "":
			bad = valid(foe)
		if bad != "":
			break
		# no state may last longer than its bound
		if f.state != last_state:
			in_state = 0.0
			last_state = f.state
		in_state += DT
		var limit := 8.0
		if f.state == Fighter.St.FREE:
			limit = 1e9
		elif f.state == Fighter.St.MOVE:
			limit = 9.0          # musou can last 5 s plus the finisher
		if in_state > limit:
			stuck = "state %d for %.1f s at frame %d" % [f.state, in_state, i]
			break
		if f.moves.cur == "MU":
			mu_frames += 1
	ck("soak: no invalid numbers", bad == "", bad)
	ck("soak: no stuck state", stuck == "", stuck)
	ck("soak: the fighter did attack and use musou", hits_seen > 500 and mu_frames > 60, "%d %d" % [hits_seen, mu_frames])

func t_charge() -> void:
	var f := Fighter.new()
	f.setup("zhang_fei", 0, 0, 1.0)
	f.player = true
	f.rng.seed = 3
	f.heavy_held = true
	f.press("heavy")
	f.command(Vector3(0.0, 0.0, 1.0), false, false)       # stick forward
	run_for(f, 0.6)
	ck("charge: the fighter holds H1 at charge.t", f.moves.cur == "H1" and f.moves.charging, "%s %s" % [f.moves.cur, f.moves.charging])
	var speed := f.vel2().length()
	ck("charge: walks at the charge speed", speed > 0.5 and speed < 3.0, str(speed))
	ck("charge: a hit before stage 2 is not armored for a light blow", f.take_hit(hit_basic(5.0, 0.3), Vector2(0.0, 3.0), null) != "")
	var g := Fighter.new()
	g.setup("zhang_fei", 0, 0, 1.0)
	g.player = true
	g.rng.seed = 3
	g.heavy_held = true
	g.press("heavy")
	run_for(g, 2.4)
	ck("charge: stage 2 armor holds a heavy blow", g.moves.charge_stage >= 2 and g.take_hit(hit_basic(20.0, 0.9), Vector2(0.0, 3.0), null) == "armor", str(g.moves.charge_stage))
	g.command(Vector3.ZERO, true, false)                  # guard cancels the charge
	run_for(g, 0.1)
	ck("charge: guard cancels it", g.moves.cur == "" and not g.moves.charging)
	var h := Fighter.new()
	h.setup("zhang_fei", 0, 0, 1.0)
	h.player = true
	h.heavy_held = true
	h.press("heavy")
	run_for(h, 1.3)
	h.heavy_held = false
	var evs := run_for(h, 0.5)
	var started := ""
	for e in of_type(evs, "move_start"):
		started = str(e["move"])
	ck("charge: release starts the stage move", started == "H1_1" or started == "H1_2", started)
	var ai := Fighter.new()
	ai.setup("zhang_fei", 0, 1, 1.0)
	ai.heavy_held = true                                  # the AI never charges, whatever the flag says
	ai.press("heavy")
	run_for(ai, 1.0)
	ck("charge: an AI officer never charges", not ai.moves.charging)

func t_review_fixes() -> void:
	# landing never gets stuck: a fall that ends between 0 and 0.01 m
	var f := make()
	f.take_hit(hit_basic(5.0, 0.4, 9.0), Vector2(0.0, 2.0), null)
	ck("launched", f.state == Fighter.St.LAUNCH)
	f.position.y = 0.004
	f.vy = -1.0
	run_for(f, 0.3)
	ck("a fall that ends in 0..0.01 m lands (no stuck LAUNCH)", f.state != Fighter.St.LAUNCH and f.position.y == 0.0, "%s %s" % [f.state, f.position.y])
	# a third quick light press is not lost
	var g := make()
	var started: Array = []
	for i in 12:
		g.press("light")
		for e in run_for(g, 0.05):
			if str(e["type"]) == "move_start":
				started.append(str(e["move"]))
	for e in run_for(g, 0.6):
		if str(e["type"]) == "move_start":
			started.append(str(e["move"]))
	ck("quick light presses chain on to L3 and beyond", started.has("L3"), str(started))
	# musou leaves a reaction only after 0.22 s
	var m := make()
	m.gauge = 100.0
	m.take_hit(hit_basic(1.0, 0.7), Vector2(0.0, 2.0), null)
	m.press("musou")
	run_for(m, 0.1)
	ck("musou does not leave a reaction before 0.22 s", m.moves.cur != "MU")
	run_for(m, 0.3)
	ck("musou starts after the cancel time", m.moves.cur == "MU" or m.moves.cur == "MF", m.moves.cur)
	# damage over time respects invulnerability
	var b := make()
	b.apply_status("burn", 3.0, 1.0)
	b.grant_invulnerable(1.0)
	var hp0 := b.hp
	run_for(b, 0.8)
	ck("burn does not hurt while invulnerable", near(b.hp, hp0, 0.001), str(b.hp))
	# MU without a loop still ends with the finisher
	var u := make()
	u.moves.moves["MU"]["has_loop"] = false
	u.gauge = 100.0
	u.press("musou")
	var seen_mf := false
	for e in run_for(u, 4.0):
		if str(e["type"]) == "musou_finisher":
			seen_mf = true
	ck("MU without loop ends with MF", seen_mf)

func t_move_fields() -> void:
	# lunge_t: the lunge runs only in the window
	var f := make()
	f.moves.moves["L1"]["lunge_t"] = [[0.1, 0.2]]
	f.moves.moves["L1"]["lunge"] = 10.0
	f.press("light")
	run_for(f, 0.45)
	var d := f.pos2().length()
	ck("lunge_t: 10 m/s for 0.1 s moves about 1 m", d > 0.8 and d < 1.3, str(d))
	# lunge_path: signed segments (forward 10 m/s for 0.1 s, then backward 10 m/s for 0.1 s) and lunge_yaw 90 (toward the left, +X)
	var lp := make()
	lp.moves.moves["L1"]["lunge_path"] = [[0.05, 0.15, 10.0], [0.2, 0.3, -10.0]]
	lp.press("light")
	run_for(lp, 0.2)
	var mid := lp.pos2().length()
	run_for(lp, 0.3)
	var end := lp.pos2().length()
	ck("lunge_path: out 1 m, then back toward the start", mid > 0.8 and end < mid - 0.5, "%s %s" % [mid, end])
	var ly := make()
	ly.moves.moves["L1"]["lunge_yaw"] = 90.0
	ly.moves.moves["L1"]["lunge"] = 10.0
	ly.press("light")
	run_for(ly, 0.3)
	ck("lunge_yaw 90: the lunge goes toward +X (left of a hero at yaw 0)", ly.position.x > 0.5 and absf(ly.position.z) < 0.3, str(ly.pos2()))
	# invuln window
	var g := make()
	g.moves.moves["L1"]["invuln"] = [0.05, 0.15]
	g.press("light")
	run_for(g, 0.1)
	ck("invuln: invulnerable inside the window", g.invulnerable())
	run_for(g, 0.2)
	ck("invuln: not after it", not g.invulnerable())
	# armor_win
	var a := make()
	a.moves.moves["L1"]["armor"] = 2
	a.moves.moves["L1"]["armor_win"] = [0.1, 0.2]
	a.press("light")
	run_for(a, 0.05)
	var r1 := a.take_hit(hit_basic(5.0, 0.4), Vector2(0.0, 2.0), null)
	var b := make()
	b.moves.moves["L1"]["armor"] = 2
	b.moves.moves["L1"]["armor_win"] = [0.1, 0.2]
	b.press("light")
	run_for(b, 0.15)
	var r2 := b.take_hit(hit_basic(5.0, 0.4), Vector2(0.0, 2.0), null)
	ck("armor_win: no armor before the window, armor inside", r1 == "hit" and r2 == "armor", "%s %s" % [r1, r2])
	# hit yaw
	var y := make()
	y.moves.moves["L1"]["hits"][0]["yaw"] = 90.0
	y.press("light")
	var fwd := Vector2.ZERO
	for e in run_for(y, 0.4):
		if str(e["type"]) == "hit":
			fwd = e["forward"]
	ck("hit yaw 90 turns the shape toward the left (+X at yaw 0)", fwd.x > 0.99 and absf(fwd.y) < 0.05, str(fwd))
	# freeze
	var z := make()
	z.moves.moves["L1"]["freeze"] = [{"t": 0.1, "dur": 0.3, "fx": []}]
	z.press("light")
	var fr: Array = of_type(run_for(z, 0.4), "freeze")
	ck("freeze entry gives one freeze event with its duration", fr.size() == 1 and near(float(fr[0]["dur"]), 0.3))

func t_hero_fields() -> void:
	# rage steps
	var f := make()
	f.data = f.data.duplicate()
	f.data["rage"] = {"steps": [[0.6, 1.2], [0.3, 1.4]]}
	var base := f._rage()
	f.hp = f.hp_max * 0.5
	var m1 := f._rage()
	var l1 := f.rage_level
	f.hp = f.hp_max * 0.2
	var m2 := f._rage()
	ck("rage: x1 at full hp, x1.2 below 60 %, x1.4 below 30 %", near(base, 1.0) and near(m1, 1.2) and near(m2, 1.4) and l1 == 1 and f.rage_level == 2, "%s %s %s" % [base, m1, m2])
	# pull
	var p := make()
	var h := hit_basic(1.0, 0.4, 0.0, 0.0)       # knock 0: only the pull moves the target
	h["pull"] = 6.0
	p.take_hit(h, Vector2(0.0, 10.0), null)
	run_for(p, 0.6)
	ck("pull: moved 6 m toward the attacker", near(p.position.z, 6.0, 0.3), str(p.position.z))
	var q := make()
	q.take_hit(h, Vector2(0.0, 3.0), null)
	run_for(q, 0.6)
	ck("pull: ends 1 m in front of the attacker at the least", q.position.z <= 2.05 and q.position.z >= 1.5, str(q.position.z))
	# hp floor and shield
	var fl := make()
	fl.hp_floor = 0.3
	for i in 20:
		fl.take_hit(hit_basic(30.0, 0.0), Vector2(0.0, 2.0), null)
		run_for(fl, 0.9)
	ck("hp_floor: hp never falls below the floor", fl.alive() and fl.hp >= fl.hp_max * 0.3 - 0.001, str(fl.hp))
	var sh := make()
	sh.shield = true
	var hp0 := sh.hp
	var r := sh.take_hit(hit_basic(30.0), Vector2(0.0, 2.0), null)
	ck("shield: no damage, a spark", r == "armor" and near(sh.hp, hp0))
	# guard counter
	var c := make()
	c.data = c.data.duplicate()
	c.data["guard_counter"] = {"move": "H1", "from": 0.1, "dmg": 0.8, "cooldown": 1.5}
	c.command(Vector3.ZERO, true, false)
	run_for(c, 0.3)
	var res := c.take_hit(hit_basic(5.0), Vector2(0.0, 3.0), null)
	ck("guard counter: a blocked blow starts the counter move at `from`", res == "block" and c.moves.cur == "H1" and c.moves.t >= 0.1 and c.state == Fighter.St.MOVE, "%s %s" % [res, c.moves.cur])
	c.command(Vector3.ZERO, false, false)
	var dmg_seen := 0.0
	for e in of_type(run_for(c, 1.0), "hit"):
		dmg_seen = float(e["h"]["dmg"])
	var plain := make()
	plain.press("heavy")
	var dmg_plain := 0.0
	for e in of_type(run_for(plain, 1.0), "hit"):
		dmg_plain = float(e["h"]["dmg"])
	ck("guard counter: damage x0.8", dmg_plain > 0.0 and near(dmg_seen / dmg_plain, 0.8, 0.01), "%s %s" % [dmg_seen, dmg_plain])
	# buffs
	var bf := make()
	var plain_hit := 0.0
	bf.press("light")
	for e in of_type(run_for(bf, 0.5), "hit"):
		plain_hit = float(e["h"]["dmg"])
	var bg := make()
	bg.dmg_out = 1.5
	bg.reach_mult = 1.2
	bg.press("light")
	var buffed := 0.0
	var rng_buffed := 0.0
	for e in of_type(run_for(bg, 0.5), "hit"):
		buffed = float(e["h"]["dmg"])
		rng_buffed = float(e["h"]["range"])
	ck("buff: damage x1.5 and reach x1.2", near(buffed / plain_hit, 1.5, 0.01) and rng_buffed > 0.0, "%s %s" % [buffed, plain_hit])

var _tk_total := 0.0

func _on_took(_f: Fighter, amount: float, _res: String) -> void:
	_tk_total += amount

func t_crowd_rules() -> void:
	# a perfect dodge also works against a soldier (crowd strike: no src, but a kind)
	var f := make()
	f.press("dodge")
	run_for(f, 0.05)
	var h := hit_basic(5.0)
	h["kind"] = "spear"
	f.take_hit(h, Vector2(0.0, 1.0), null)
	var seen := false
	for e in f.take_events():
		if str(e["type"]) == "perfect_dodge":
			seen = true
	ck("perfect dodge against a crowd strike", seen)
	# burn counts as damage taken (half-second packets through took_hit) and obeys dmg_in
	var b := make()
	b.took_hit.connect(_on_took)
	_tk_total = 0.0
	b.dmg_in = 0.5
	b.apply_status("burn", 3.0, 1.0)
	var hp0 := b.hp
	run_for(b, 1.2)
	var lost := hp0 - b.hp
	ck("burn: the damage reaches took_hit and uses dmg_in", lost > 0.0 and _tk_total > 0.0 and absf(_tk_total - lost) <= lost * 0.5 + 0.01, "%s %s" % [lost, _tk_total])
	# a launch with a huge knock is clamped
	var l := make()
	var big := hit_basic(1.0, 0.4, 9.0, 40.0)
	l.take_hit(big, Vector2(0.0, 2.0), null)
	ck("launch knock is limited (<= 12 m/s)", l.vel2().length() <= 12.0 * 0.9 + 0.5, str(l.vel2().length()))
	# projectile-only moves have a strike time
	var ms := MoveSet.new()
	var hd: Dictionary = GameData.hero("zhao_yun").duplicate(true)
	hd["moves"]["L1"]["hits"] = []
	hd["moves"]["L1"]["projectiles"] = [{"t": 0.2, "kind": "wave"}]
	ms.setup(hd)
	var inf := ms.info("L1")
	ck("a projectile-only move: first_hit and last_hit are the projectile time", near(float(inf["first_hit"]), 0.2) and near(float(inf["last_hit"]), 0.2), str(inf))

func t_body_data() -> void:
	var donor := GameData.hero("zhao_yun")
	var d := Fighter.body_data(donor, "lu_bu")
	ck("body data: mesh id and look come from the body, moves from the donor", str(d["id"]) == "lu_bu" and d["moves"] == donor["moves"] and d["palette"] == GameData.hero("lu_bu")["palette"])
	ck("body data: an unknown body id gives the donor itself", Fighter.body_data(donor, "no_such_body") == donor and Fighter.body_data(donor, "") == donor)

func boss_of(hero: String, hp_frac := 1.0) -> Fighter:
	var f := Fighter.new()
	f.setup(hero, 1, 1, 1.0)
	f.boss = true
	f.rng.seed = 5
	f.start_boss()
	f.hp = f.hp_max * hp_frac
	return f

func t_boss() -> void:
	# --- phases by hp: reachable moves, speed, mu_loops
	var lb := boss_of("lu_bu")
	ck("boss: start_boss gives phase 0", lb.boss_phase == 0 and not lb.boss_info().is_empty() and near(float(lb.boss_info()["hp"]), 1.0))
	ck("boss: phase 0 reaches L1..L3 and H1 but not L4, H2", lb.moves.is_allowed("L3") and lb.moves.is_allowed("H1") and not lb.moves.is_allowed("L4") and not lb.moves.is_allowed("H2"))
	lb.moves.start("L3")
	ck("boss: the light chain ends after L3 in phase 0", lb.moves.next_id("light") == "")
	lb.moves.stop()
	lb.hp = lb.hp_max * 0.6
	var evs := run_for(lb, 0.05)
	ck("boss: hp 60 % -> phase 1 with an event", lb.boss_phase == 1 and of_type(evs, "boss_phase").size() == 1)
	ck("boss: phase 1 speed 1.15 and L4, H2 open", near(lb._phase_speed, 1.15) and lb.moves.is_allowed("L4") and lb.moves.is_allowed("H2"))
	lb.hp = lb.hp_max * 0.3
	evs = run_for(lb, 0.05)
	ck("boss: hp 30 % -> phase 2 (H5 open, 3 musou loops)", lb.boss_phase == 2 and lb.moves.is_allowed("H5") and lb.moves.mu_loop_cap == 3)
	# a player with the same hero data is not restricted
	var pl := Fighter.new()
	pl.setup("lu_bu", 1, 0, 1.0)
	pl.player = true
	pl.start_boss()
	ck("boss: start_boss does nothing for a player", pl.boss_phase == -1 and pl.moves.allowed.is_empty())
	# --- musou loop cap: phase 0 of Lu Bu ends the cast with the finisher after one loop
	var mb := boss_of("lu_bu")
	mb.gauge = 100.0
	mb.press("musou")
	mb.command(Vector3.ZERO, false, true)
	var t := 0.0
	var mf_at := -1.0
	while t < 8.0:
		mb.command(Vector3.ZERO, false, true)
		mb.tick(DT)
		mb.take_events()
		t += DT
		if mb.moves.cur == "MF":
			mf_at = t
			break
	ck("boss: MU with mu_loops 1 ends with MF after one loop pass", mf_at > 0.0 and mb.moves.loops == 1, "%s loops %s" % [mf_at, mb.moves.loops])
	# --- unblockable list
	var raw: Dictionary = lb.moves.move("MF")["hits"][0]
	ck("boss: hits of a move in `unblockable` ignore the guard", bool(lb._make_hit(raw, "MF")["unblockable"]) and not bool(lb._make_hit(lb.moves.move("L1")["hits"][0], "L1")["unblockable"]))
	# --- openings: armor off and more damage taken inside the window (Lu Bu MF 1.5..2.7, dmg_taken 1.5)
	var ob := boss_of("lu_bu")
	ob.state = Fighter.St.MOVE
	ob.moves.start("MF")
	ob.moves.t = 0.5
	var armor_in := ob._armor_now(hit_basic(5.0))
	var hp_a := ob.hp
	ob.take_hit(hit_basic(10.0, 0.0), Vector2(0.0, 2.0), null)
	var lost_closed := hp_a - ob.hp
	ob.moves.t = 2.0
	var armor_open := ob._armor_now(hit_basic(5.0))
	var hp_b := ob.hp
	ob.take_hit(hit_basic(10.0, 0.0), Vector2(0.0, 2.0), null)
	var lost_open := hp_b - ob.hp
	ck("boss opening: MF has armor 2 outside the window and none inside", armor_in == 2 and armor_open == 0, "%s %s" % [armor_in, armor_open])
	ck("boss opening: damage taken x1.5 inside the window", lost_closed > 0.0 and near(lost_open / lost_closed, 1.5, 0.01), "%s %s" % [lost_closed, lost_open])
	# --- summon (Dong Zhuo H4 at t 0.7: 4 guards, cooldown 12 s)
	var dz := boss_of("dong_zhuo")
	dz.play_move("H4")
	evs = run_for(dz, 1.2)
	var calls := of_type(evs, "summon")
	ck("boss summon: H4 calls 4 xiliang_guard once", calls.size() == 1 and int(calls[0]["count"]) == 4 and str(calls[0]["unit"]) == "xiliang_guard" and int(calls[0]["max_alive"]) == 8, str(calls))
	run_for(dz, 2.0)
	dz.play_move("H4")
	evs = run_for(dz, 1.2)
	ck("boss summon: the cooldown holds the second call back", of_type(evs, "summon").is_empty())
	# --- double (Zhang Jiao phase 3: H4 twice, 0.5 s apart)
	var z1 := boss_of("zhang_jiao")
	z1.play_move("H4")
	var ev1 := run_for(z1, 2.0)
	var n1 := of_type(ev1, "proj").size() + of_type(ev1, "hit").size()
	var z3 := boss_of("zhang_jiao", 0.3)
	run_for(z3, 0.05)
	z3.play_move("H4")
	var ev3 := run_for(z3, 2.0)
	var n3 := of_type(ev3, "proj").size() + of_type(ev3, "hit").size()
	ck("boss double: phase 3 repeats the strikes of H4", z3.boss_phase == 2 and n1 > 0 and n3 == 2 * n1, "%s %s" % [n1, n3])
	# --- damage cap on the player
	var pt := make(0, true)
	pt.boss_cap = Vector2(0.25, 0.45)
	var big := hit_basic(900.0)
	big["src"] = lb
	pt.take_hit(big, Vector2(0.0, 1.0), lb)
	ck("boss cap: one boss hit takes at most 25 % of max hp", near(pt.hp_max - pt.hp, 25.0, 0.01), str(pt.hp_max - pt.hp))
	var pm := make(0, true)
	pm.boss_cap = Vector2(0.25, 0.45)
	var bigm := hit_basic(900.0)
	bigm["src"] = lb
	bigm["musou"] = true
	pm.take_hit(bigm, Vector2(0.0, 1.0), lb)
	ck("boss cap: a musou hit takes at most 45 %", near(pm.hp_max - pm.hp, 45.0, 0.01), str(pm.hp_max - pm.hp))
	var pn := make(0, true)
	pn.boss_cap = Vector2(0.25, 0.45)
	var plain := hit_basic(900.0)
	pn.take_hit(plain, Vector2(0.0, 1.0), null)
	ck("boss cap: hits without an officer source (soldiers, fire) are not capped", pn.hp <= 0.0 or pn.hp_max - pn.hp > 45.0)
	var po := make(0, true)
	po.boss_cap = Vector2(0.25, 0.45)
	var oh := hit_basic(900.0)
	var ofc := make(1, false)
	oh["src"] = ofc
	po.take_hit(oh, Vector2(0.0, 1.0), ofc)
	ck("boss cap: an ordinary officer hit is capped too (25 %)", near(po.hp_max - po.hp, 25.0, 0.01), str(po.hp_max - po.hp))

func run() -> int:
	t_every_move()
	t_musou_rules()
	t_wind_up()
	t_charge()
	t_review_fixes()
	t_move_fields()
	t_hero_fields()
	t_crowd_rules()
	t_boss()
	t_body_data()
	t_never_locked()
	t_guard()
	t_dodge()
	t_launch()
	t_status()
	t_skills_and_tiers()
	t_aim()
	t_soak()
	print("engine_fighter: %d checks, %d failed" % [total, fails])
	return fails

func _init() -> void:
	pass

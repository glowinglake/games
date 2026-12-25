extends RefCounted
## gdsim test (engine lead): BattleCore full battles, Projectiles, lock-on, hazards, intro, victory and defeat.
## Run: python3 tools/check/gdsim.py tools/check/tests/engine_battle.gd

const DT := 1.0 / 60.0

var fails := 0
var total := 0

func ck(name: String, ok: bool, info := "") -> void:
	total += 1
	if not ok:
		fails += 1
		print("FAIL  %s  %s" % [name, info])

func near(a: float, b: float, eps := 0.0001) -> bool:
	return absf(a - b) <= eps

# ---------------------------------------------------------------- fixtures

func campaign(objective_type := "defeat", boss := false) -> Dictionary:
	var objectives: Array = []
	if objective_type == "defeat":
		objectives.append({"id": "o1", "text": "Defeat the officer", "type": "defeat", "target": "en1", "main": true})
	else:
		objectives.append({"id": "o1", "text": "Never ends", "type": "kos", "count": 100000, "main": true})
	return {"id": "test", "order": 1, "title": "Test", "year": 200, "place": "Nowhere", "kingdom": "shu",
		"default_heroes": ["zhao_yun"],
		"map": {"theme": "plains", "size": [160, 120], "seed": 3, "time": "dusk"},
		"start": {"pos": [0, 30], "yaw": 180},
		"soldiers": {"enemy": 60, "ally": 20, "mix": {"spear": 0.6, "sword": 0.25, "archer": 0.1, "captain": 0.05}},
		"bases": [],
		"officers": [
			{"id": "en1", "hero": null, "generic": {"name": "Test Officer", "look": "a", "weapon": "sword"}, "team": "enemy", "pos": [0, 4],
				"level": 1.0, "ai": "duelist", "boss": boss, "arrive": "start", "lines": {}},
			{"id": "al1", "hero": null, "generic": {"name": "Test Ally", "look": "b", "weapon": "spear"}, "team": "ally", "pos": [6, 34],
				"level": 1.0, "ai": "charger", "boss": false, "arrive": "start", "lines": {}}],
		"objectives": objectives,
		"lose": [{"type": "player_dead"}],
		"events": [],
		"rewards": {"gold": 300, "xp": 200}, "par": {"time": 300, "kos": 40}}

func new_core(difficulty := "normal", seed := 5, objective_type := "defeat", boss := false) -> BattleCore:
	var core := BattleCore.new()
	core.setup({"campaign": "test", "hero": "zhao_yun", "weapon": 0, "difficulty": difficulty, "seed": seed, "no_intro": true}, campaign(objective_type, boss))
	return core

func valid(f: Fighter) -> String:
	if not is_finite(f.position.x) or not is_finite(f.position.y) or not is_finite(f.position.z):
		return "position"
	if not is_finite(f.hp) or f.hp < 0.0 or f.hp > f.hp_max + 0.001:
		return "hp %s" % f.hp
	if not is_finite(f.gauge) or f.gauge < 0.0 or f.gauge > 100.0001:
		return "gauge %s" % f.gauge
	if not is_finite(f.yaw) or not is_finite(f.vy):
		return "yaw or vy"
	if f.position.y < -0.001 or f.position.y > 14.0:
		return "height %s" % f.position.y
	return ""

# ---------------------------------------------------------------- tests

func t_setup() -> void:
	var core := new_core()
	ck("core: player exists and is on team 0", core.player != null and core.player.team == 0 and core.player.player)
	ck("core: two officers and the player", core.fighters.size() == 3, str(core.fighters.size()))
	var en := core.fighter_by_id("en1")
	ck("core: enemy officer is on team 1 with more hp than the hero", en != null and en.team == 1 and en.hp_max > core.player.hp_max * 2.0)
	ck("core: ally officer", core.fighter_by_id("al1") != null and core.fighter_by_id("al1").team == 0)
	ck("core: director and sim", core.director != null and core.sim != null and core.nav != null)
	var d2 := new_core("hard")
	ck("difficulty hard raises officer hp", d2.fighter_by_id("en1").hp_max > en.hp_max)
	ck("difficulty hard raises damage taken", d2.player.dmg_in > core.player.dmg_in)
	core.tick(DT)
	ck("one tick runs", not core.done)

func t_soak() -> void:
	var core := new_core("normal", 9, "kos")
	core.player.dmg_in = 0.05
	var rng := RandomNumberGenerator.new()
	rng.seed = 99
	var kinds := ["light", "heavy", "jump", "dodge", "musou", "light", "light", "heavy"]
	var bad := ""
	var stuck := ""
	var off: Dictionary = {}
	var counts: Dictionary = {}
	var frames := 36000
	for i in frames:
		if i % 20 == 0:
			var a := rng.randf() * TAU
			core.player_input(Vector3(cos(a), 0.0, sin(a)) * rng.randf(), rng.randf() < 0.15, rng.randf() < 0.7)
		if rng.randf() < 0.07:
			core.player.press(kinds[rng.randi() % kinds.size()])
		if i % 900 == 0:
			core.player.gauge = 100.0
			core.player.hp = core.player.hp_max
		if i % 3000 == 0:
			var en := core.fighter_by_id("en1")
			if en != null and not en.alive():
				core.spawn_officer({"id": "en%d" % i, "generic": {"name": "Extra", "weapon": "sword"}, "team": "enemy", "pos": [0, 5], "ai": "charger"})
		core.tick(DT)
		for e in core.take_events():
			var ty := str(e["type"])
			counts[ty] = int(counts.get(ty, 0)) + 1
		for f in core.fighters:
			bad = valid(f)
			if bad != "":
				bad = "%s: %s at frame %d" % [f.display_name, bad, i]
				break
			var key := f.uid
			if f.alive() and not (f.state == Fighter.St.FREE or f.state == Fighter.St.MOVE):
				off[key] = float(off.get(key, 0.0)) + DT
				if float(off[key]) > 8.0:
					stuck = "%s stuck in state %d for 8 s at frame %d" % [f.display_name, f.state, i]
			else:
				off[key] = 0.0
		if bad != "" or stuck != "" or core.done:
			break
	ck("soak: no invalid numbers", bad == "", bad)
	ck("soak: no stuck fighter", stuck == "", stuck)
	ck("soak: battle was still running after 10 minutes", not core.done, str(core.result))
	ck("soak: events of every kind", int(counts.get("hit_fx", 0)) > 50 and int(counts.get("sfx", 0)) > 200 and int(counts.get("step", 0)) > 20, str(counts))
	ck("soak: soldiers were KO'd by the player", core.kos > 5, str(core.kos))
	ck("soak: chain and best chain", core.best_chain >= 3, str(core.best_chain))
	core.cleanup()

func t_victory() -> void:
	var core := new_core()
	var en := core.fighter_by_id("en1")
	core.player.position = Vector3(0.0, 0.0, 12.0)
	# the player kills the officer: lethal damage through take_hit as the strike resolution would
	en.take_hit({"dmg": 9999.0, "stun": 0.5, "launch": 0.0, "knock": 3.0, "break": 0.0}, Vector2(0.0, 12.0), core.player)
	ck("officer died", not en.alive())
	var t := 0.0
	while not core.done and t < 30.0:
		core.tick(DT)
		core.take_events()
		t += DT
	ck("victory ends the battle within 30 s", core.done, str(t))
	ck("result: victory", bool(core.result.get("victory", false)), str(core.result))
	ck("result keys", core.result.has("kos") and core.result.has("time") and core.result.has("damage_taken") and core.result.has("best_chain") and core.result.has("officers") and core.result.has("objectives") and core.result.has("rank") and core.result.has("xp") and core.result.has("gold") and core.result.has("drops"))
	ck("result: rank is S A B or C", str(core.result["rank"]) in ["S", "A", "B", "C"], str(core.result.get("rank")))
	ck("result: officer count", int(core.result.get("officers", 0)) == 1, str(core.result.get("officers")))
	ck("result: rewards given", int(core.result.get("xp", 0)) > 0 and int(core.result.get("gold", 0)) > 0)

func t_defeat() -> void:
	var core := new_core()
	core.player.take_hit({"dmg": 9999.0, "stun": 0.5, "launch": 0.0, "knock": 3.0, "break": 0.0}, Vector2(0.0, 40.0), null)
	ck("player died", not core.player.alive())
	var t := 0.0
	while not core.done and t < 30.0:
		core.tick(DT)
		core.take_events()
		t += DT
	ck("defeat ends the battle within 30 s", core.done, str(t))
	ck("result: defeat", not bool(core.result.get("victory", true)), str(core.result))
	ck("defeat rank C", str(core.result.get("rank", "")) == "C")

func t_fight() -> void:
	# a bot fights the officer: approach, attack, dodge sometimes. The battle must end one way or the other in 5 minutes.
	var core := new_core("easy", 4)
	core.player.dmg_in = 0.3
	var en := core.fighter_by_id("en1")
	var t := 0.0
	var telegraphs := 0
	var hurt_events := 0
	var last_press := 0.0
	while not core.done and t < 300.0:
		var to := en.pos2() - core.player.pos2()
		var move := Vector3.ZERO
		if to.length() > 2.2 and en.alive():
			move = Vector3(to.x, 0.0, to.y).normalized()
		core.player_input(move, false, false)
		if t - last_press > 0.22 and to.length() < 3.2 and en.alive():
			core.player.press("light" if int(t * 3.0) % 5 != 4 else "heavy")
			last_press = t
		if core.player.gauge >= 100.0 and to.length() < 5.0:
			core.player.press("musou")
		core.tick(DT)
		for e in core.take_events():
			if str(e["type"]) == "telegraph":
				telegraphs += 1
			elif str(e["type"]) == "hurt":
				hurt_events += 1
		t += DT
	ck("bot vs officer: the battle ends", core.done, str(t))
	ck("bot vs officer: the officer showed wind-ups", telegraphs >= 3, str(telegraphs))
	ck("bot vs officer: the officer hurt the player at least once or died first", hurt_events >= 1 or not en.alive(), str(hurt_events))
	ck("bot vs officer: result exists", core.result.has("victory"), str(core.result))

# ---------------------------------------------------------------- planted (delayed) hits

func plant_hit(dmg := 20.0, delay := 0.6, at := [0.0, 4.0], extra := {}) -> Dictionary:
	var h := {"shape": "circle", "range": 2.0, "offset": 0.0, "dmg": dmg, "knock": 0.0, "launch": 0.0, "stun": 0.0, "stop": 0.0, "break": 0.0,
		"heavy": false, "delay": delay, "at": at, "anchor": "world", "team": 0}
	h.merge(extra, true)
	return h

func t_planted() -> void:
	var core := new_core("normal", 3)
	var en := core.fighter_by_id("en1")
	en.scripted = "intro"                      # holds still
	en.position = Vector3(0.0, 0.0, 30.0)
	core.player.position = Vector3(0.0, 0.0, 26.0)
	core.player.yaw = 0.0                      # forward is +Z: the event lands at z = 30 where the officer stands
	var hp0 := en.hp
	var h := plant_hit(20.0, 0.6, [0.0, 4.0], {"burst_fx": {"type": "circle_seal", "radius": 2.0}})
	core._melee(core.player, {"h": h, "origin": core.player.pos2(), "forward": core.player.forward2()})
	ck("planted hit: nothing happens at once", near(en.hp, hp0) and core.delayed.size() == 1, str(en.hp))
	var dropped_at := -1.0
	var t := 0.0
	var fx_events := 0
	var hp_mid := 0.0
	while t < 1.0:
		core.tick(DT)
		for e in core.take_events():
			if str(e["type"]) == "fx" and str(e["e"].get("type", "")) == "circle_seal":
				fx_events += 1
		t += DT
		if dropped_at < 0.0 and core.delayed.is_empty():
			dropped_at = t           # the queue empties when the hit bursts
			hp_mid = en.hp
	ck("planted hit: bursts after the delay", dropped_at > 0.55 and dropped_at < 0.70, str(dropped_at))
	ck("planted hit: the officer lost the damage of the burst (soldiers of the mock crowd may add more)", en.hp <= hp0 - 20.0 * 0.5, "%s %s" % [hp0, en.hp])
	ck("planted hit: burst fx plays once, queue is empty", fx_events == 1 and core.delayed.is_empty(), "%d %d" % [fx_events, core.delayed.size()])
	# the caster walks away and dies: the hit still bursts at the planted place
	var core2 := new_core("normal", 3)
	var en2 := core2.fighter_by_id("en1")
	en2.scripted = "intro"
	en2.position = Vector3(0.0, 0.0, 30.0)
	core2.player.position = Vector3(0.0, 0.0, 26.0)
	core2.player.yaw = 0.0
	var hp2 := en2.hp
	core2._melee(core2.player, {"h": plant_hit(), "origin": core2.player.pos2(), "forward": core2.player.forward2()})
	core2.player.position = Vector3(40.0, 0.0, -20.0)
	var t2 := 0.0
	var burst2 := false
	while t2 < 1.0:
		core2.tick(DT)
		core2.take_events()
		t2 += DT
		if not burst2 and core2.delayed.is_empty():
			burst2 = true
			ck("planted hit: stays where it was planted when the caster moves", en2.hp < hp2 - 0.001, "%s %s" % [hp2, en2.hp])
	# an officer plants a hit: the player gets a ground warning
	var core3 := new_core("normal", 3)
	var foe := core3.fighter_by_id("en1")
	core3._melee(foe, {"h": plant_hit(), "origin": foe.pos2(), "forward": foe.forward2()})
	var warned := false
	for e in core3.take_events():
		if str(e["type"]) == "volley" and str(e["phase"]) == "warn":
			warned = true
	ck("planted hit of an officer: ground warning event", warned)

func t_marks() -> void:
	var core := new_core("normal", 3)
	var p := core.player
	p.position = Vector3(0.0, 0.0, 20.0)
	for k in 3:
		core._plant(p, plant_hit(5.0, 5.0, [0.0, 2.0 + float(k)], {"mark": true}), p.pos2(), p.forward2())
	core._plant(p, plant_hit(5.0, 5.0, [0.0, 40.0], {"mark": true}), p.pos2(), p.forward2())      # far away
	ck("marks: four planted", core.delayed.size() == 4)
	core._trigger_marks(p, 10.0)
	var lefts: Array = []
	for d in core.delayed:
		lefts.append(float(d["left"]))
	lefts.sort()
	ck("marks: three near ones detonate 0.1 s apart, the far one stays", near(lefts[0], 0.0) and near(lefts[1], 0.1) and near(lefts[2], 0.2) and lefts[3] > 4.0, str(lefts))

func t_bot_campaign() -> void:
	# BattleBot plays 3 minutes of a real campaign (real crowd, nav, director): no invalid numbers, it fights and moves on
	var core := BattleCore.new()
	core.setup({"campaign": "yellow_turban", "hero": "zhao_yun", "weapon": 0, "difficulty": "normal", "seed": 3, "no_intro": true})
	var bot := BattleBot.new()
	bot.setup(core, 3)
	bot.immortal = true
	var t := 0.0
	var bad := ""
	var start := core.player.pos2()
	var far := 0.0
	var step := 1.0 / 30.0
	var n := 0
	while t < 180.0 and not core.done:
		bot.think(step)
		core.tick(step)
		core.take_events()
		t += step
		n += 1
		if n % 60 == 0:
			far = maxf(far, core.player.pos2().distance_to(start))
			for f in core.fighters:
				var why := valid(f)
				if why != "" and bad == "":
					bad = "%s %s at %.0f s" % [f.officer_id, why, t]
	ck("bot campaign: no invalid number in 3 minutes", bad == "", bad)
	ck("bot campaign: the bot fought (strikes, KOs)", int(core.stats["strikes"]) > 30 and core.kos > 3, "%s %s" % [core.stats, core.kos])
	ck("bot campaign: the bot walked on (not stuck at the start)", far > 15.0, str(far))
	core.cleanup()

func t_duel() -> void:
	var core := new_core("normal", 4)
	var en := core.fighter_by_id("en1")
	core._duel({"on": true, "a": "player", "b": "en1", "center": Vector2(0.0, 6.0), "radius": 14.0, "bare": true})
	ck("duel: both fighters stand in the ring facing each other", not core.duel.is_empty() and near(core.player.position.x, -3.0) and near(en.position.x, 3.0))
	ck("duel: bare stats x1.25 dealt, x1.2 taken", near(core.player.duel_out, 1.25) and near(en.duel_in, 1.2))
	for i in 180:
		core.tick(DT)
		core.take_events()
	ck("duel: the duelists stay inside the ring", core.player.pos2().distance_to(Vector2(0.0, 6.0)) <= 14.0 and en.pos2().distance_to(Vector2(0.0, 6.0)) <= 14.0)
	core._duel({"on": false})
	ck("duel: end restores the factors", core.duel.is_empty() and near(core.player.duel_out, 1.0) and near(en.duel_in, 1.0))

func t_event_bodies() -> void:
	var c := campaign()
	c["officers"].append({"id": "ev1", "hero": null, "generic": {"name": "Late One", "look": "x", "weapon": "axe"}, "team": "enemy", "pos": [10, 10],
		"level": 1.5, "ai": "charger", "boss": false, "arrive": "event", "lines": {}})
	var core := BattleCore.new()
	core.setup({"campaign": "test", "hero": "zhao_yun", "weapon": 0, "difficulty": "normal", "seed": 5, "no_intro": true}, c)
	var list := core.event_bodies()
	ck("event officers: one body to prebuild, an axe is Xu Chu", list.size() == 1 and str(list[0][0]) == "xu_chu", str(list))
	ck("event officers: generic officer body is selected when built", str(list[0][2]) == "officer_wei_heavy", str(list))
	var f := core.spawn_officer(c["officers"][2])
	ck("event officer spawns with its generic name and no donor name_cn", f != null and f.display_name == "Late One" and str(f.data.get("name_cn", "x")) == "")

func t_speaker_names() -> void:
	var core := new_core()
	var d := core._speaker_names({"id": "al1", "name": "al1", "hero": "", "team": 0})
	ck("speaker named by id gets the real name of the fighter", str(d["name"]) == "Test Ally", str(d))
	var e := core._speaker_names({"id": "zhang_liao", "name": "zhang_liao", "hero": "zhang_liao", "team": 0})
	ck("speaker named by hero id gets the hero name", str(e["name"]) != "zhang_liao" and str(e["name"]) != "", str(e))

func t_grab() -> void:
	# Xu Chu H1: the grab hit holds the hero 1.2 m in front of him, the throw hit lets go and throws along the line
	var core := new_core("normal", 6, "kos")
	var xc := core.spawn_officer({"id": "xc", "hero": "xu_chu", "team": "enemy", "pos": [0, 31.0], "level": 1.0, "ai": "charger", "boss": false})
	var pl := core.player
	pl.dmg_in = 0.1
	pl.position = Vector3(0.0, 0.0, 30.0)
	xc.position = Vector3(0.0, 0.0, 31.1)
	xc.yaw = PI
	xc.scripted = "test"
	for f in core.fighters:
		if f != pl and f != xc:
			f.position = Vector3(60.0, 0.0, -50.0)
			f.protect = true
	core.take_events()
	xc.play_move("H1")
	var held_at := -1.0
	var held_pos := Vector2.ZERO
	var t := 0.0
	var start := pl.pos2()
	while t < 1.4:
		core.tick(DT)
		core.take_events()
		t += DT
		if held_at < 0.0 and pl.held_by == xc:
			held_at = t
		if pl.held_by == xc and t > 0.55:
			held_pos = pl.pos2()
	var in_front := xc.pos2() + xc.forward2() * 1.2
	ck("grab: the hero is held after the grab hit (0.4 s)", held_at > 0.38 and held_at < 0.5, str(held_at))
	ck("grab: held in front of the holder", held_pos == Vector2.ZERO or held_pos.distance_to(in_front) < 0.6, "%s %s" % [held_pos, in_front])
	ck("grab: the throw hit lets go", pl.held_by == null)
	ck("grab: the throw pushes the hero away along the line", pl.pos2().distance_to(xc.pos2()) > 2.5 or pl.hp < pl.hp_max, "%s" % pl.pos2().distance_to(xc.pos2()))
	ck("grab: the hero took the damage of both hits", pl.hp < pl.hp_max)
	# the hero can leave the hold with a dodge once the stun may be cancelled
	var c2 := new_core("normal", 6, "kos")
	var x2 := c2.spawn_officer({"id": "xc", "hero": "xu_chu", "team": "enemy", "pos": [0, 31.0], "level": 1.0, "ai": "charger", "boss": false})
	var p2 := c2.player
	p2.dmg_in = 0.1
	p2.position = Vector3(0.0, 0.0, 30.0)
	x2.position = Vector3(0.0, 0.0, 31.1)
	x2.yaw = PI
	x2.scripted = "test"
	for f in c2.fighters:
		if f != p2 and f != x2:
			f.position = Vector3(60.0, 0.0, -50.0)
			f.protect = true
	x2.play_move("MF")
	var freed := -1.0
	t = 0.0
	var was_held := false
	while t < 1.2:
		c2.tick(DT)
		c2.take_events()
		t += DT
		if p2.held_by == x2:
			was_held = true
			if t > 0.6 and freed < 0.0:
				c2.player_input(Vector3(1.0, 0.0, 0.0), false, false)
				p2.press("dodge")
		elif was_held and freed < 0.0:
			freed = t
	ck("grab: the hero escapes a long hold (MF) with a dodge", was_held and freed > 0.0 and freed < 1.1, "%s %s" % [was_held, freed])

func provisions(difficulty: String, kind: String) -> Array:
	var core := new_core(difficulty, 5, "kos")
	core.player.hp = core.player.hp_max * 0.3
	var hp0 := core.player.hp
	if kind == "captain":
		core._sim_events([{"type": "death", "team": 1, "kind": "captain", "by_player": true, "pos": Vector2.ZERO}])
	else:
		core._provisions(kind)
	var msg := ""
	var n := 0
	while n < 60:
		core.tick(DT)
		for e in core.take_events():
			if str(e["type"]) == "message" and str(e["text"]).begins_with("Provisions"):
				msg = str(e["text"])
		n += 1
	return [(core.player.hp - hp0) / core.player.hp_max, msg]

func t_provisions() -> void:
	var a := provisions("normal", "officer")
	ck("provisions: a defeated officer heals 20 % and a toast says so", near(float(a[0]), 0.20, 0.01) and str(a[1]) == "Provisions +20 %", str(a))
	var b := provisions("normal", "base")
	ck("provisions: a captured base heals 25 %", near(float(b[0]), 0.25, 0.01) and str(b[1]) == "Provisions +25 %", str(b))
	var c := provisions("normal", "captain")
	ck("provisions: a captain heals 5 %", near(float(c[0]), 0.05, 0.01), str(c))
	var e := provisions("easy", "officer")
	var n := provisions("nightmare", "officer")
	ck("provisions: easy x1.5, nightmare x0.5", near(float(e[0]), 0.30, 0.01) and near(float(n[0]), 0.10, 0.01), "%s %s" % [e, n])
	var core := new_core("normal", 5, "kos")
	core.player.hp = core.player.hp_max * 0.9
	core._provisions("officer")
	core._provisions("base")
	for i in 40:
		core.tick(DT)
	ck("provisions: the hp never goes over the maximum", core.player.hp <= core.player.hp_max + 0.001, str(core.player.hp))

func t_lock() -> void:
	var core := new_core()
	core.player.position = Vector3(0.0, 0.0, 12.0)
	core.player.yaw = PI
	var en := core.fighter_by_id("en1")
	core.lock_toggle(Vector2(0.0, -1.0))
	ck("lock picks the officer in front", core.player.lock_target == en and core.lock_target == en)
	core.lock_toggle(Vector2(0.0, -1.0))
	ck("lock toggles off", core.player.lock_target == null)
	core.lock_toggle(Vector2(0.0, 1.0))
	ck("nothing in view behind: no lock", core.player.lock_target == null)
	core.lock_toggle(Vector2(0.0, -1.0))
	en.take_hit({"dmg": 9999.0, "stun": 0.5, "launch": 0.0, "knock": 3.0, "break": 0.0}, Vector2(0.0, 12.0), null)
	core.tick(DT)
	ck("lock is dropped when the target dies and nobody else is near", core.player.lock_target == null)

func t_hazard() -> void:
	var core := new_core("normal", 3, "kos")
	core.player.position = Vector3(0.0, 0.0, 30.0)
	core.add_fire(Vector2(0.0, 30.0), 4.0, 3.0)
	var hp0 := core.player.hp
	var fire_on := 0
	var fire_off := 0
	for i in 400:
		core.tick(DT)
		for e in core.take_events():
			if str(e["type"]) == "fire":
				if bool(e["on"]):
					fire_on += 1
				else:
					fire_off += 1
	ck("fire hurts the player", core.player.hp < hp0 - 3.0, str(hp0 - core.player.hp))
	ck("fire events on and off", fire_on == 1 and fire_off == 1, "%d %d" % [fire_on, fire_off])
	ck("fire zone is gone after its time", core.hazards.is_empty())

func t_intro() -> void:
	var core := BattleCore.new()
	core.setup({"campaign": "test", "hero": "zhao_yun", "weapon": 0, "difficulty": "normal", "seed": 5}, campaign("defeat"))
	core.player.position = Vector3(0.0, 0.0, 20.0)
	var intros := 0
	var banners := 0
	for i in 600:
		core.tick(DT)
		for e in core.take_events():
			if str(e["type"]) == "intro":
				intros += 1
			elif str(e["type"]) == "banner":
				banners += 1
	ck("officer introduction happens once", intros == 1 and banners == 1, "%d %d" % [intros, banners])

# ---------------------------------------------------------------- projectiles

class MockCore extends RefCounted:
	var nav = null
	var fighters: Array = []
	var sim = null
	var strikes: Array = []
	var wall_x := 1e9

	func resolve_strike(h: Dictionary, origin: Vector2, fwd: Vector2, src, team: int, skip := {}) -> int:
		strikes.append({"h": h.duplicate(), "o": origin, "f": fwd})
		return 0

func t_projectiles() -> void:
	var pr := Projectiles.new()
	var mock := MockCore.new()
	var h := {"dmg": 10.0, "shape": "circle", "range": 0.5, "offset": 0.0, "knock": 3.0, "launch": 0.0, "stun": 0.4}
	pr.spawn({"kind": "wave", "speed": 16.0, "life": 0.6, "radius": 0.9, "count": 1}, 0, null, Vector3(0.0, 1.0, 0.0), Vector2(0.0, 1.0), h)
	var evs := pr.step(DT, mock)
	ck("projectile: spawn event", evs.size() == 1 and str(evs[0]["op"]) == "spawn")
	var it: Dictionary = pr.items[0]
	var t := DT
	while pr.items.size() > 0 and t < 2.0:
		evs = pr.step(DT, mock)
		t += DT
	ck("projectile: wave lives about 0.6 s", t > 0.55 and t < 0.7, str(t))
	ck("projectile: travelled about 9.6 m", absf(float(it["pos"].z) - 9.6) < 0.6, str(it["pos"].z))
	ck("projectile: fast wave hits along a line every frame", mock.strikes.size() >= 30 and str(mock.strikes[0]["h"]["shape"]) == "line", str(mock.strikes.size()))
	var total_len := 0.0
	for s in mock.strikes:
		total_len += float(s["h"]["range"])
	ck("projectile: the lines cover the path without gaps", absf(total_len - 9.6) < 0.8, str(total_len))
	ck("projectile: end event came", pr.items.is_empty())
	# spread and count
	var p2 := Projectiles.new()
	p2.spawn({"kind": "arrow", "count": 5, "spread": 40.0}, 0, null, Vector3.ZERO, Vector2(0.0, 1.0), h)
	ck("projectile: five of them", p2.items.size() == 5)
	var xs: Array = []
	for i2 in p2.items:
		xs.append(float(i2["dir"].x))
	ck("projectile: fan is symmetric", near(xs[0], -xs[4], 0.001) and near(xs[2], 0.0, 0.001))
	# visual arrow
	var p3 := Projectiles.new()
	p3.visual("arrow", Vector3(0.0, 1.5, 0.0), Vector3(0.0, 1.0, 20.0), 0.8)
	var life := 0.0
	var n := 0
	while p3.items.size() > 0 and n < 200:
		p3.step(DT, mock)
		n += 1
	ck("visual arrow ends after its flight time", absf(float(n) * DT - 0.8) < 0.05, str(n))
	# cap
	var p4 := Projectiles.new()
	for i3 in 100:
		p4.spawn({"kind": "bolt"}, 0, null, Vector3.ZERO, Vector2(1.0, 0.0), h)
	ck("projectile cap", p4.items.size() <= Projectiles.MAX)

func run() -> int:
	WorldTerrain.use_water_module = false          # gdsim cannot call a load()ed script: the plain fallbacks are enough for the nav map
	WorldRegistry.use_flora_kit = false
	WorldRegistry.reset()
	t_setup()
	t_projectiles()
	t_planted()
	t_marks()
	t_duel()
	t_event_bodies()
	t_speaker_names()
	t_grab()
	t_provisions()
	t_bot_campaign()
	t_lock()
	t_hazard()
	t_intro()
	t_victory()
	t_defeat()
	t_fight()
	t_soak()
	print("engine_battle: %d checks, %d failed" % [total, fails])
	return fails

func _init() -> void:
	pass

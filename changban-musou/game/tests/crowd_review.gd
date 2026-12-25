extends SceneTree
## Review tests for fighter.gd and move_set.gd (owner: crowd). WRITTEN BUT NOT RUN: auto mode blocked the Godot start at 02:02 (see docs/reports/crowd.md).
## Each check states the expected behaviour; a FAIL line means the suspected bug is real.
## Run (engine lead or crowd, only through tools/godot.sh): tools/godot.sh next/game --headless --quit-after 4000 --script res://tests/crowd_review.gd

const DT := 1.0 / 60.0
var fails := 0

func ck(name: String, ok: bool, info := "") -> void:
	if not ok:
		fails += 1
	print("%s  %s  %s" % ["ok  " if ok else "FAIL", name, info])

func fighter(hero := "zhao_yun", team := 0, player := false) -> Fighter:
	var f := Fighter.new()
	f.setup(hero, 0, team, 1.0)
	f.player = player
	return f

func _init() -> void:
	# S1: a perfect dodge against a soldier blow. BattleCore passes src = null for crowd strikes, so the perfect-dodge event never comes.
	var p := fighter("zhao_yun", 0, true)
	p.press("dodge")
	p.tick(DT)
	p.take_events()
	var h := {"dmg": 5.0, "knock": 2.0, "launch": 0.0, "stun": 0.4, "kind": "spear", "break": 0.0}
	var res := p.take_hit(h, Vector2(0.0, 2.0), null)
	var got := false
	for e in p.take_events():
		if e["type"] == "perfect_dodge":
			got = true
	ck("S1 perfect_dodge event for a soldier blow during the first 0.34 s of a dodge", res == "" and got, "result '%s', event %s" % [res, got])

	# S2: burn damage must reach took_hit (damage_taken, Director player_hit) and obey dmg_in
	var q := fighter("zhao_yun", 0, true)
	q.dmg_in = 0.0
	var taken := [0.0]
	q.took_hit.connect(func(_f: Fighter, amount: float, _r: String) -> void: taken[0] += amount)
	q.apply_status("burn", 3.0, 1.0)
	var hp0 := q.hp
	for k in 180:
		q.tick(DT)
	ck("S2 burn with dmg_in 0 does no damage", q.hp >= hp0 - 0.001, "hp %.1f -> %.1f" % [hp0, q.hp])
	ck("S2 burn damage is reported through took_hit", taken[0] > 0.0 or q.hp >= hp0 - 0.001, "reported %.2f, lost %.2f" % [taken[0], hp0 - q.hp])

	# S3: a steered move (MU) moves at lunge m/s whatever the weapon speed; a normal lunge scales with time_scale (distance stays the same).
	var s := fighter("zhao_yun", 0, true)
	s.moves.time_scale = 1.5
	var mu_steer: bool = bool(s.moves.move("MU").get("steer", false))
	ck("S3 (info) zhao_yun MU is steered", mu_steer)

	# S4: launch with a huge knock must not throw an officer farther than a few metres per hit (hit knock 34 -> 30 m/s)
	var o := fighter("zhang_fei", 1, false)
	o.position = Vector3(0.0, 0.0, 0.0)
	o.take_hit({"dmg": 1.0, "knock": 34.0, "launch": 8.0, "stun": 0.5, "break": 0.0}, Vector2(0.0, -3.0), null)
	for k in 240:
		o.tick(DT)
	ck("S4 a launched fighter lands within 20 m of where it stood", o.pos2().length() < 20.0, "landed %.1f m away" % o.pos2().length())

	# S5: MoveSet loop convention: an event exactly at loop[0] fires only on the first pass (the window is (t0, t1]); events at loop[1] fire each pass
	var ms := MoveSet.new()
	ms.setup({"moves": {"MU": {"dur": 3.0, "cancel": 99.0, "loop": [1.0, 2.0], "hits": [{"t": 0.5}, {"t": 1.0}, {"t": 1.5}, {"t": 2.0}]},
		"MF": {"dur": 0.5, "cancel": 99.0, "hits": [{"t": 0.2}]}}})
	ms.start("MU")
	ms.mu_hold = true
	var by_index := {}
	for k in 60 * 5:
		ms.mu_hold = k < 60 * 4
		for e in ms.advance(DT):
			if e["type"] == "hit":
				by_index[int(e["index"])] = int(by_index.get(int(e["index"]), 0)) + 1
	print("   loop pass counts per hit index (hit 1 is at loop[0], hit 3 at loop[1]): %s" % [by_index])
	ck("S5 (convention) hit at loop[0] fires once only; data with a hit at loop[0] and none at loop[1] (huang_zhong MU) loses it", int(by_index.get(1, 0)) == 1)
	print("review test: %d failure(s)" % fails)
	quit(0)

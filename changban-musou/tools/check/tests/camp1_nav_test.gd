extends SceneTree
## Walks a point along NavMap.dir_to between the key points of a campaign: proves that the real nav can lead a body from A to B.
## Author camp-1. tools/godot.sh next/game --headless --quit-after 100000 --script $PWD/tools/check/tests/camp1_nav_test.gd -- yellow_turban|hulao_gate
## (pairs of points are the key places of campaigns 1 and 2; add your own pairs for other maps)

func walk(nav: NavMap, a: Vector2, b: Vector2, label: String) -> void:
	var p: Vector2 = a
	var kf: int = nav.field_for(b)
	var guard := 0
	while not nav.field_ready(kf) and guard < 400:
		nav.pump(5000)
		guard += 1
	var t := 0.0
	var best := a.distance_to(b)
	var stall := 0.0
	var dt := 0.05
	while t < 150.0:
		if p.distance_to(b) < 3.0:
			print("  OK    %-34s %5.1f s  (%.0f,%.0f) -> (%.0f,%.0f)" % [label, t, a.x, a.y, b.x, b.y])
			return
		var d: Vector2 = nav.dir_to(p, b)
		if d.length() < 0.05:
			d = (b - p).normalized()
		p = nav.clamp_pos(p + d.normalized() * 7.0 * dt, 0.5)
		t += dt
		var rem := p.distance_to(b)
		if rem < best - 0.5:
			best = rem
			stall = 0.0
		else:
			stall += dt
		if stall > 8.0:
			print("  STUCK %-34s at (%.1f,%.1f) %.1f m from the goal after %.0f s  (%.0f,%.0f) -> (%.0f,%.0f)" % [label, p.x, p.y, rem, t, a.x, a.y, b.x, b.y])
			return
	print("  SLOW  %-34s not there after 150 s" % label)


func _init() -> void:
	var args := OS.get_cmdline_user_args()
	var cid: String = args[0] if args.size() > 0 else "yellow_turban"
	var camp: Dictionary = GameData.campaign(cid)
	var nav := NavMap.new()
	nav.build(camp["map"])
	print("== nav test ", cid)
	var pairs: Array = []
	if cid == "yellow_turban":
		pairs = [[[-110, 5], [-85, 0], "start > torch_mid"], [[-85, 0], [-85, -56], "torch_mid > torch_north"], [[-85, -56], [-85, 56], "torch_north > torch_south"],
			[[-85, 56], [92, 10], "torch_south > stockade"], [[-85, 56], [10, 0], "torch_south > central camp"], [[-85, -56], [10, 0], "torch_north > central camp"],
			[[92, 10], [94, -30], "stockade > altar_3"], [[94, -30], [76, -66], "altar_3 > altar_1"], [[76, -66], [112, -66], "altar_1 > altar_2"],
			[[-85, 56], [76, -66], "torch_south > altar_1"], [[-72, 33], [76, -66], "south causeway mouth > altar_1"], [[-70, 36], [-70, 24], "cross south causeway W"],
			[[0, 36], [0, 24], "cross south causeway C"], [[58, 36], [58, 24], "cross south causeway E"], [[-70, -24], [-70, -36], "cross north causeway W"],
			[[0, -24], [0, -36], "cross north causeway C"], [[58, -24], [58, -36], "cross north causeway E"], [[118, -10], [95, -44], "brothers > Zhang Jiao"], [[104, 52], [92, 10], "Zhu Jun > stockade"]]
	else:
		for g in ["g_lad_1", "g_lad_2", "g_lad_3", "gate_outer"]:
			pass
		pairs = [[[-4, 84], [0, 50], "start > duel ring"], [[0, 50], [-64, 18], "ring > ladder_1"], [[0, 50], [64, 18], "ring > ladder_2"], [[0, 50], [102, 18], "ring > ladder_3"],
			[[0, 58], [0, 18], "ram staging > gate_ram"], [[-70, 58], [-64, 18], "west post > ladder_1"], [[70, 58], [64, 18], "east post > ladder_2"]]
	for pr in pairs:
		walk(nav, Vector2(pr[0][0], pr[0][1]), Vector2(pr[1][0], pr[1][1]), str(pr[2]))
	if cid == "hulao_gate":
		for g in ["g_lad_1", "g_lad_2", "g_lad_3", "gate_outer"]:
			nav.set_gate(g, true)
		print("  (all outer gates open)")
		var inner: Array = [[[0, 18], [-20, -30], "gate > duel ground"], [[-64, 18], [-20, -30], "ladder_1 > duel ground"], [[102, 18], [-20, -30], "ladder_3 > duel ground"],
			[[-20, -30], [56, -36], "duel ground > stockade"], [[-20, -30], [0, -62], "duel ground > inner gate"], [[56, -36], [0, -62], "stockade > inner gate"],
			[[-50, -8], [-20, -30], "Zhang Fei spawn > duel ground"], [[-62, -20], [-20, -30], "Liu Bei spawn > duel ground"], [[-40, -4], [-20, -30], "Guan Yu spawn > duel ground"], [[-30, -14], [0, 18], "Gongsun spawn > gate"]]
		for pr2 in inner:
			walk(nav, Vector2(pr2[0][0], pr2[0][1]), Vector2(pr2[1][0], pr2[1][1]), str(pr2[2]))
	quit()

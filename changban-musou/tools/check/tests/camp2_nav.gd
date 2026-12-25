extends SceneTree
## Walks a point along NavMap.dir_to between places of a campaign (real NavMap, headless) and reports steps and where it stops. Author: camp-2.
## tools/godot.sh next/game --headless --quit-after 100000 --script <abs path>/camp2_nav.gd -- guandu
func _init() -> void:
	var args: PackedStringArray = OS.get_cmdline_user_args()
	var id: String = args[0] if args.size() > 0 else "guandu"
	var core := BattleCore.new()
	var camp: Dictionary = GameData.campaign(id)
	core.setup({"campaign": id, "hero": str((camp["default_heroes"] as Array)[0]), "weapon": 0, "difficulty": "normal", "seed": 7, "no_intro": true})
	for gid in ["wuchao_gate", "wuchao_east", "north_postern", "guandu_east", "guandu_west", "baima_gate"]:
		core.nav.set_gate(gid, true)
	var trace: bool = args.size() > 1 and args[1] == "trace"
	var pairs: Array = []
	if id == "guandu" and trace:
		pairs = [[[66, -52], [104, -80]]]
	elif id == "guandu":
		pairs = [[[100, 30], [46, 78]], [[46, 78], [100, 30]], [[66, -52], [104, -80]], [[104, -80], [100, 30]], [[72, 0], [46, 78]], [[-66, 74], [-88, 30]], [[-88, 30], [-4, 52]], [[-4, 52], [72, 0]]]
	else:
		pairs = [[[0, 0], [1, 58]], [[0, 0], [-84, 34]], [[-84, 34], [-86, -44]], [[-86, -44], [72, 19]], [[72, 19], [111, 27]], [[0, 0], [8, 83]], [[111, 27], [0, 0]]]
	for pr in pairs:
		var p := Vector2(float(pr[0][0]), float(pr[0][1]))
		var goal := Vector2(float(pr[1][0]), float(pr[1][1]))
		var steps := 0
		var path := 0.0
		var stuck := 0
		# build the goal's flow field completely first (dir_to builds it lazily in the background)
		var fk: int = core.nav.field_for(goal)
		var guard := 0
		while not core.nav.field_ready(fk) and guard < 4000:
			core.nav.pump(2000)
			guard += 1
		while steps < 4000 and p.distance_to(goal) > 3.0:
			# a few ticks so that lazily built flow fields get their slices
			var d: Vector2 = core.nav.dir_to(p, goal)
			if d.length() < 0.05:
				d = (goal - p).normalized()
			var q: Vector2 = core.nav.clamp_pos(p + d.normalized() * 0.35, 0.45)
			if q.distance_to(p) < 0.05:
				stuck += 1
				if stuck > 40:
					break
			else:
				stuck = 0
			path += q.distance_to(p)
			p = q
			if trace and steps % 40 == 0:
				print("   at %s" % str(p.snapped(Vector2(0.1, 0.1))))
			steps += 1
			if steps % 8 == 0:
				core.tick(1.0 / 20.0)
		print("%s %s -> %s: %s after %d steps, path %.0f m, ended at %s (%.0f m from goal)" % [id, str(pr[0]), str(pr[1]), "REACHED" if p.distance_to(goal) <= 3.0 else "STUCK", steps, path, str(p.snapped(Vector2(0.1, 0.1))), p.distance_to(goal)])
	quit(0)

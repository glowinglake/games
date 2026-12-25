extends SceneTree
## Smoke test of the REAL BattleCore (CrowdSim, NavMap, Director, OfficerAI, Fighter) on guandu and changban, headless. Author: camp-2.
## tools/godot.sh next/game --headless --quit-after 200000 --script <abs path>/camp2_core.gd -- [campaign id] [hero id] [seconds]
## It sets up the campaign, runs the battle for N seconds with an idle player who guards, and prints soldiers, officers, warnings and engine errors.
func _init() -> void:
	var args: PackedStringArray = OS.get_cmdline_user_args()
	var ids: Array = ["changban", "guandu"]
	var hero_of := {"changban": "zhao_yun", "guandu": "cao_cao"}
	var secs := 20.0
	if args.size() > 0 and args[0] != "all":
		ids = [args[0]]
	var hero_override := ""
	if args.size() > 1:
		hero_override = args[1]
	if args.size() > 2:
		secs = float(args[2])
	var fails := 0
	for id in ids:
		var hero: String = hero_override if hero_override != "" else str(hero_of[id])
		var t0 := Time.get_ticks_msec()
		var core := BattleCore.new()
		core.setup({"campaign": id, "hero": hero, "weapon": 0, "difficulty": "normal", "seed": 7, "no_intro": true, "mode": "campaign"})
		var t1 := Time.get_ticks_msec()
		var off: Array = []
		for f in core.fighters:
			off.append("%s(t%d)" % [f.officer_id if f.officer_id != "" else "PLAYER", f.team])
		print("== %s with %s: setup %d ms; fighters %s" % [id, hero, t1 - t0, str(off)])
		print("   soldiers team0 %d team1 %d; player at %s hp %d" % [core.sim.count(0), core.sim.count(1), str(core.player.pos2()), int(core.player.hp)])
		var camp: Dictionary = core.campaign
		var objs: Array = camp.get("objectives", [])
		print("   objectives %d, events %d, bases %d" % [objs.size(), (camp.get("events", []) as Array).size(), (camp.get("bases", []) as Array).size()])
		var n := int(secs * 60.0)
		var ev_types := {}
		var max_ms := 0.0
		for i in range(n):
			var a := Time.get_ticks_usec()
			core.player_input(Vector3.ZERO, true, false)
			core.tick(1.0 / 60.0)
			for e in core.take_events():
				var tp := str(e.get("type", ""))
				ev_types[tp] = int(ev_types.get(tp, 0)) + 1
			max_ms = maxf(max_ms, float(Time.get_ticks_usec() - a) / 1000.0)
			if core.done:
				break
		var t2 := Time.get_ticks_msec()
		print("   ran %.1f s of battle in %d ms (slowest tick %.1f ms); state %s; kos %d; soldiers team0 %d team1 %d; player hp %d" % [core.time, t2 - t1, max_ms, core.director.state, core.kos, core.sim.count(0), core.sim.count(1), int(core.player.hp)])
		print("   director warnings: ", core.director.warnings)
		print("   event types: ", ev_types)
		if core.director.warnings.size() > 0:
			fails += 1
		var hud: Dictionary = core.director.hud_state()
		print("   hud objectives: ", (hud["objectives"] as Array).size(), " bases ", (hud["bases"] as Array).size())
		core.cleanup()
	quit(1 if fails > 0 else 0)

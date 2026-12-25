extends SceneTree
## Review test of Projectiles with the real CrowdSim (owner: crowd): a piercing fast projectile against soldiers that stand still.
## Run: python3 tools/check/gdsim.py next/game/tests/crowd_review2.gd   (or tools/godot.sh when the user allows it)

const DT := 1.0 / 60.0

func campaign() -> Dictionary:
	return {"id": "test", "order": 1, "title": "Test", "year": 200, "place": "Nowhere", "kingdom": "shu", "default_heroes": ["zhao_yun"],
		"map": {"theme": "plains", "size": [160, 120], "seed": 3, "time": "dusk"}, "start": {"pos": [0, 40], "yaw": 180},
		"soldiers": {"enemy": 0, "ally": 0, "reserve": 60, "mix": {"spear": 1.0}}, "bases": [], "officers": [],
		"objectives": [{"id": "o1", "text": "x", "type": "kos", "count": 100000, "main": true}],
		"lose": [{"type": "player_dead"}], "events": [], "rewards": {"gold": 1, "xp": 1}, "par": {"time": 300, "kos": 40}}

func _init() -> void:
	for kind in ["wave", "bolt", "blade", "arrow"]:
		var core := BattleCore.new()
		core.setup({"campaign": "test", "hero": "zhao_yun", "weapon": 0, "difficulty": "normal", "seed": 5, "no_intro": true, "mode": "campaign"}, campaign())
		core.player.position = Vector3(0.0, 0.0, 40.0)
		var sim := core.sim
		# 10 soldiers in a row along the line of flight, far from the player, holding their place
		sim.spawn_wave(1, Vector2(0.0, 0.0), 10, {"order": "hold", "spread": 0.1})
		for i in sim.n:
			if sim.active[i] != 0:
				sim.px[i] = 0.0
				sim.pz[i] = -float(sim.count(1)) * 0.0
		var k := 0
		for i in sim.n:
			if sim.active[i] != 0:
				sim.px[i] = 0.0
				sim.pz[i] = 6.0 + float(k) * 4.0        # 4 m apart so that one projectile reaches them one after another
				k += 1
		var hp0 := 0.0
		for i in sim.n:
			if sim.active[i] != 0:
				hp0 += sim.hp[i]
		var dmg := 8.0
		var h := {"shape": "circle", "range": 0.5, "offset": 0.0, "dmg": dmg, "knock": 0.0, "launch": 0.0, "stun": 0.2, "stop": 0.0, "break": 0.0,
			"element": "none", "status": "", "heavy": false, "team": 0, "src": core.player, "ground": false}
		core.projectiles.spawn({"kind": kind, "speed": 40.0 if kind == "bolt" else 20.0, "life": 2.5, "radius": 0.6, "pierce": kind != "arrow", "count": 1}, 0, core.player,
			Vector3(0.0, 1.2, 40.0), Vector2(0.0, -1.0), h)
		for f in 150:
			core.sim.step(DT, core.fighters)
			core.projectiles.step(DT, core)
		var hp1 := 0.0
		var hit_soldiers := 0
		for i in sim.n:
			if sim.active[i] != 0:
				hp1 += maxf(sim.hp[i], 0.0)
				if sim.hp[i] < 39.9:
					hit_soldiers += 1
		var lost := hp0 - hp1
		print("%s: %d soldiers hit, damage dealt %.0f, per hit soldier %.1f (hit dmg %.0f, times that: %.1f)" % [kind, hit_soldiers, lost, lost / maxf(hit_soldiers, 1), dmg, lost / maxf(hit_soldiers, 1) / dmg])
		core.cleanup()
	officer_corpse()
	quit(0)

## S7: an officer keeps a dead soldier as its target (OfficerAI._refresh_target checks sim.active, not hp). How long does it stay on a corpse?
func officer_corpse() -> void:
	var camp := campaign()
	camp["start"] = {"pos": [0, 60], "yaw": 180}
	var core := BattleCore.new()
	core.setup({"campaign": "test", "hero": "zhao_yun", "weapon": 0, "difficulty": "normal", "seed": 5, "no_intro": true, "mode": "campaign"}, camp)
	var of := core.spawn_officer({"id": "al1", "hero": "zhang_fei", "team": 0, "pos": [0.0, 20.0], "level": 1.0, "ai": "duelist", "boss": false})
	var ai: OfficerAI = core._ais[core._ai_f.find(of)]
	var sim := core.sim
	sim.spawn_wave(1, Vector2(0.0, 12.0), 3, {"order": "hold", "spread": 0.5})
	var victim := -1
	for f in 300:
		core.tick(DT)
		core.take_events()
		if ai._tkind == 2:
			victim = ai._tsol
			break
	print("S7 officer targets soldier %d after %d frames (tkind %d)" % [victim, 0, ai._tkind])
	if victim < 0:
		print("S7 not reached: the officer never took a soldier as target")
		return
	sim.apply_hit(0, sim.pos_of(victim) + Vector2(0.0, -0.5), Vector2(0.0, 1.0), {"shape": "circle", "range": 0.6, "offset": 0.0, "dmg": 500.0, "knock": 1.0, "launch": 0.0, "src": core.player})
	var frames_on_corpse := 0
	for f in 300:
		core.tick(DT)
		core.take_events()
		if ai._tkind == 2 and ai._tsol == victim and sim.hp[victim] <= 0.0:
			frames_on_corpse += 1
	print("S7 victim hp %.0f, the officer kept the dead soldier as target for %.2f s of the next 5 s (expected 0 s) -> %s" % [sim.hp[victim], frames_on_corpse * DT, "FAIL" if frames_on_corpse > 6 else "ok"])

extends RefCounted
## ai lead: quick smoke run of CrowdSim and NavMap (setup, 30 s of fighting, hits). python3 tools/check/gdsim.py tools/check/tests/ai_sim_smoke.gd

const DT := 1.0 / 60.0

class MockFighter extends RefCounted:
	var position := Vector3.ZERO
	var team := 0
	var radius := 0.45
	var player := false
	var officer_id := ""
	var phase := "idle"
	var yaw := 0.0
	var hp := 100.0
	var vel := Vector2.ZERO
	func alive() -> bool:
		return hp > 0.0
	func vel2() -> Vector2:
		return vel
	func pos2() -> Vector2:
		return Vector2(position.x, position.z)
	func forward2() -> Vector2:
		return Vector2(sin(yaw), cos(yaw))

func obstacles() -> Dictionary:
	return {"bounds": [-100.0, -80.0, 100.0, 80.0],
		"circles": [[0.0, -30.0, 3.0], [40.0, 20.0, 1.0], [-40.0, 20.0, 1.0]],
		"segments": [[-30.0, 0.0, 30.0, 0.0, 1.0]],
		"water": [], "gates": {}}

func run() -> int:
	var nav := NavMap.new()
	nav.build({"size": [200.0, 160.0]}, obstacles())
	var camp := {"start": {"pos": [0.0, 30.0]}, "map": {"size": [200.0, 160.0]},
		"soldiers": {"enemy": 120, "ally": 40, "reserve": 40, "mix": {"spear": 0.5, "sword": 0.27, "archer": 0.13, "captain": 0.1}},
		"bases": [{"id": "b1", "pos": [60.0, -50.0], "radius": 9.0, "owner": "enemy"}]}
	var sim := CrowdSim.new()
	sim.debug = true
	sim.setup({"campaign": camp, "difficulty": "normal", "reserve": 40, "looks": {"0": 0, "1": 1}}, nav, 7)
	print("slots %d groups %d alive %d/%d" % [sim.n, sim.groups.size(), sim.count(0), sim.count(1)])
	var pl := MockFighter.new()
	pl.player = true
	pl.position = Vector3(0.0, 0.0, 30.0)
	var fighters := [pl]
	var counts := {}
	var strikes := 0
	for f in 60 * 30:
		sim.set_view(pl.pos2() + Vector2(0.0, 8.0), Vector2(0.0, -1.0))
		for e in sim.step(DT, fighters):
			var t := str(e["type"])
			counts[t] = int(counts.get(t, 0)) + 1
	print("events %s" % [counts])
	print("stats %s" % [sim.stats()])
	for k in mini(25, sim._dbg.size()):
		print(sim._dbg[k])
	print("thinks %d updates %d" % [sim.thinks, sim.updates])
	return 0

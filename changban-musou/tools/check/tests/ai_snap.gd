extends RefCounted
## ai lead: prints soldier positions of a fight as lines "SNAP t i team kind state x z yaw" for a top-down picture (tools/check/ai_plot.py).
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

func run() -> int:
	var nav := NavMap.new()
	nav.build({"size": [240.0, 200.0]}, {"bounds": [-120.0, -100.0, 120.0, 100.0], "circles": [[30.0, -20.0, 2.5], [-40.0, 10.0, 3.0], [10.0, 40.0, 2.0]],
		"segments": [[-60.0, -35.0, -20.0, -35.0, 1.0]]})
	var sim := CrowdSim.new()
	var camp := {"start": {"pos": [0.0, 40.0]}, "map": {"size": [240.0, 200.0]},
		"soldiers": {"enemy": 260, "ally": 40, "reserve": 80, "mix": {"spear": 0.5, "sword": 0.27, "archer": 0.13, "captain": 0.1}}, "bases": []}
	sim.setup({"campaign": camp, "difficulty": "normal", "reserve": 80, "looks": {"0": 0, "1": 1}}, nav, 11)
	var pl := MockFighter.new()
	pl.player = true
	pl.position = Vector3(0.0, 0.0, 40.0)
	for f in 60 * 40:
		pl.position = Vector3(6.0 * sin(f * DT * 0.3), 0.0, 40.0 + 4.0 * cos(f * DT * 0.3))
		sim.set_view(pl.pos2() + Vector2(0.0, 7.0), Vector2(0.0, -1.0))
		sim.step(DT, [pl])
		if f == 60 * 8 or f == 60 * 20 or f == 60 * 40 - 1:
			for i in sim.n:
				if sim.active[i] == 1:
					print("SNAP %d %d %d %d %d %.2f %.2f %.2f" % [f / 60, i, sim.team[i], sim.kind[i], sim.state[i], sim.px[i], sim.pz[i], sim.yaw[i]])
			print("SNAP %d P 0 9 0 %.2f %.2f 0" % [f / 60, pl.position.x, pl.position.z])
	return 0

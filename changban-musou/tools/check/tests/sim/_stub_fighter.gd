extends RefCounted
## Fighter stand-in for CrowdSim benchmarks (duck typed: see docs/reports/ai.md section 2).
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

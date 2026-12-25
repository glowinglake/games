class_name Ok032Vectors
extends RefCounted

func run(a: Vector2, b: Vector3) -> float:
	var z := Vector2.ZERO
	var up := Vector3.UP
	var d := a.distance_to(z)
	var n := b.normalized().dot(up)
	var m := a.lerp(Vector2.ONE, 0.5)
	return d + n + m.length() + b.length()

class_name Cb101Mix
extends RefCounted

func mix(a: Vector2, b: Vector3) -> Vector3:
	var m: Vector3 = a * b  # EXPECT: error operator
	return m

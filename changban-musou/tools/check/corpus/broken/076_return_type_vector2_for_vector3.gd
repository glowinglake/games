class_name Cb076Lift
extends RefCounted

func lift(v: Vector2) -> Vector3:
	return v  # EXPECT: error return-type

class_name Cb061Origin
extends RefCounted

func origin() -> Vector3:
	var v: Vector3 = Vector2()  # EXPECT: error assign-type
	return v

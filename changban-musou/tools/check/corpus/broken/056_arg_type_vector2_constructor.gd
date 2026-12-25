class_name Cb056Spot
extends RefCounted

func origin() -> Vector2:
	return Vector2(1, "a")  # EXPECT: error arg-type

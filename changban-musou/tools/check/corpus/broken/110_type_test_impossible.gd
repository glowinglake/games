class_name Cb110Check
extends RefCounted

func check(v: Vector2) -> bool:
	return v is Node  # EXPECT: error type-test

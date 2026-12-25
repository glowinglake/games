class_name Cb042Flat
extends RefCounted

func depth_of(v: Vector2) -> float:
	var d: float = v.z  # EXPECT: error unknown-member
	return d

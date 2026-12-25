class_name Cb054Clamp
extends RefCounted

func limit(x: float) -> float:
	return clamp(x, 1.0)  # EXPECT: error arg-count

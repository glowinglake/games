class_name Cb166Half
extends RefCounted

func half(total: int) -> int:
	return total / 2  # EXPECT: warning integer-division

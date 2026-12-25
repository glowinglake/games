class_name Cb026Scope
extends RefCounted

func twice_if_positive(a: int) -> int:
	if a > 0:
		var doubled := a * 2
		print(doubled)
	return doubled  # EXPECT: error undefined-identifier

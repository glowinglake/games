class_name Cb006Clamp
extends RefCounted

func floor_at_zero(x: int) -> int:
	var y := x
	else:  # EXPECT: error syntax
		y = 0
	return y

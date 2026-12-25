class_name Cb104Neg
extends RefCounted

func negate(s: String) -> String:
	var t: String = -s  # EXPECT: error operator
	return t

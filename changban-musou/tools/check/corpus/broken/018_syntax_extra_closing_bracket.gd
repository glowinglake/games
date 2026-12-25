class_name Cb018Tuple
extends RefCounted

func make() -> Array:
	var a := [1, 2, 3]]  # EXPECT: error syntax
	return a

class_name Cb016Sum
extends RefCounted

func total(values: Array[int]) -> int:
	var s := 0
	for v values:  # EXPECT: error syntax
		s += v
	return s

class_name Cb031Totals
extends RefCounted

func sum_two() -> int:
	var total := 1
	var total := 2  # EXPECT: error dup-decl
	return total

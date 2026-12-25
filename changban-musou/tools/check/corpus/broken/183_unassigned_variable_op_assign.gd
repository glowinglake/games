class_name Cb183Total
extends RefCounted

func run() -> int:
	var total: int
	total += 1  # EXPECT: warning unassigned-variable-op-assign
	return total

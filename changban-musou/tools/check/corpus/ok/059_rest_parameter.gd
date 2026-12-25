class_name Ok059Rest
extends RefCounted

func sum_all(first: int, ...rest: Array) -> int:
	var total := first
	for x in rest:
		total += x
	return total

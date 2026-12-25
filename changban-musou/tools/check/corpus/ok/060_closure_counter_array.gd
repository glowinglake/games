class_name Ok060Closure
extends RefCounted

func make_counter() -> Callable:
	var count := [0]
	return func() -> int:
		count[0] += 1
		return count[0]

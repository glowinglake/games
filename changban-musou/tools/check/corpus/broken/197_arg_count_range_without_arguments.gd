class_name Cb197Range
extends RefCounted

func run() -> int:
	var n := 0
	for i in range():  # EXPECT: error arg-count
		n += i
	return n

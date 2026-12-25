class_name Cb196Abs
extends RefCounted

func run() -> int:
	var x := abs()  # EXPECT: error arg-count
	return x

class_name Cb050Math
extends RefCounted

func add(a: int, b: int) -> int:
	return a + b

func run() -> int:
	return add(1)  # EXPECT: error arg-count

class_name Cb051Math
extends RefCounted

func square(a: int) -> int:
	return a * a

func run() -> int:
	return square(1, 2)  # EXPECT: error arg-count

class_name Ok029Assert
extends RefCounted

func divide(a: float, b: float) -> float:
	assert(b != 0.0, "b must not be zero")
	assert(a >= 0.0)
	return a / b

class_name Ok025Half
extends RefCounted

func half(total: int) -> int:
	@warning_ignore("integer_division")
	return total / 2

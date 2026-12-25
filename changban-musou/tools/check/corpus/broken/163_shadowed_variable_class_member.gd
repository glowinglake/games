class_name Cb163Counter
extends RefCounted

var count: int = 0

func bump() -> void:
	var count := 5  # EXPECT: warning shadow
	print(count)

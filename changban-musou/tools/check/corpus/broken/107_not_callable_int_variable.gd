class_name Cb107Count
extends RefCounted

var count: int = 0

func run() -> void:
	count()  # EXPECT: error not-callable

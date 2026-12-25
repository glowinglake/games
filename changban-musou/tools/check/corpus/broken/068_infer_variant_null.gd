class_name Cb068Slot
extends RefCounted

func open() -> void:
	var n := null  # EXPECT: error infer-variant
	print(n)

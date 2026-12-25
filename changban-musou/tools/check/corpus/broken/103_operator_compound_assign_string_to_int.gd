class_name Cb103Total
extends RefCounted

var total: int = 0

func add_label() -> void:
	total += "x"  # EXPECT: error operator

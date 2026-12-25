class_name Cb041Stack
extends RefCounted

var items: Array = []

func add(v: int) -> void:
	items.push(v)  # EXPECT: error unknown-member

class_name Cb116Cache
extends RefCounted

@onready var data: Dictionary = {}  # EXPECT: error annotation-misuse

func size_of_cache() -> int:
	return data.size()

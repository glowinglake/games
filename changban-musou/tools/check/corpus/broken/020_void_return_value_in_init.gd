class_name Cb020Box
extends RefCounted

var size: int = 0

func _init(s: int) -> void:
	size = s
	return s  # EXPECT: error void-return-value

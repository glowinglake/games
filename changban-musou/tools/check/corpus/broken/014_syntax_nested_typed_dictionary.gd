class_name Cb014Index
extends RefCounted

var buckets: Dictionary[String, Array[int]] = {}  # EXPECT: error syntax

func reset() -> void:
	buckets.clear()

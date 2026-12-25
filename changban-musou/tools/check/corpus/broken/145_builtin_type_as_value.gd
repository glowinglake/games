class_name Cb145Kind
extends RefCounted

func kind() -> void:
	var t = Vector2  # EXPECT: error builtin-as-value
	print(t)

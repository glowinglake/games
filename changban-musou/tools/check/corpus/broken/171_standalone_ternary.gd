class_name Cb171Tern
extends RefCounted

func run(flag: bool) -> void:
	1 if flag else 2  # EXPECT: warning standalone-ternary

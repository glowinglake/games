class_name Cb172Tern
extends RefCounted

func run(flag: bool) -> void:
	var x = 1 if flag else "one"  # EXPECT: warning incompatible-ternary
	print(x)

class_name Cr006Append
extends RefCounted

func run() -> void:
	var ints: Array[int] = [1, 2]
	ints.append("x")  # EXPECT: runtime typed-array

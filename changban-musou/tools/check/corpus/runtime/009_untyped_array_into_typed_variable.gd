class_name Cr009Convert
extends RefCounted

func make() -> Array:
	return [1, 2]

func run() -> void:
	var names: Array[String] = make()  # EXPECT: runtime typed-array
	print(names)

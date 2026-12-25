class_name Cb067Raw
extends RefCounted

func raw():
	return 5

func run() -> int:
	var x := raw()  # EXPECT: error infer-variant
	return x

class_name Cr007Plus
extends RefCounted

func run() -> Variant:
	var a = "x"
	var b = 1
	return a + b  # EXPECT: runtime operator

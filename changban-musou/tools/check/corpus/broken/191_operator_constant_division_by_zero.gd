class_name Cb191Zero
extends RefCounted

func run() -> int:
	var x := 10 / 0  # EXPECT: error operator
	return x

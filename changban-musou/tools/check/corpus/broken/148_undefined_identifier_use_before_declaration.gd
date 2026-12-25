class_name Cb148Order
extends RefCounted

func run() -> int:
	print(x)  # EXPECT: error undefined-identifier
	var x := 1
	return x

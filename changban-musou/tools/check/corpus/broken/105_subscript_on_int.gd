class_name Cb105Digit
extends RefCounted

func digit(n: int) -> int:
	return n[0]  # EXPECT: error subscript

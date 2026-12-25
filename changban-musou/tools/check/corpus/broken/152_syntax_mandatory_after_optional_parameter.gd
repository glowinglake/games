class_name Cb152Params
extends RefCounted

func make(a: int = 1, b: int) -> int:  # EXPECT: error syntax
	return a + b

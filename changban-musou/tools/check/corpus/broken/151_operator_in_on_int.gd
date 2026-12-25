class_name Cb151In
extends RefCounted

func test(a: int, b: int) -> bool:
	return a in b  # EXPECT: error operator

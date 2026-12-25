class_name Cb019Check
extends RefCounted

func test(a: int) -> bool:
	if (a = 3):  # EXPECT: error syntax
		return true
	return false

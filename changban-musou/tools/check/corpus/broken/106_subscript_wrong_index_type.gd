class_name Cb106Pick
extends RefCounted

var ids: Array[int] = [1, 2, 3]

func pick() -> int:
	return ids["first"]  # EXPECT: error subscript

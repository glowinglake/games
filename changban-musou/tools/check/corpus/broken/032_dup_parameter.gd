class_name Cb032Combine
extends RefCounted

func combine(a: int, a: int) -> int:  # EXPECT: error dup-decl
	return a

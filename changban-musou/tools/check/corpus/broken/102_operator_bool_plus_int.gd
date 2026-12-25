class_name Cb102Score
extends RefCounted

func score(done: bool, base: int) -> int:
	return done + base  # EXPECT: error operator

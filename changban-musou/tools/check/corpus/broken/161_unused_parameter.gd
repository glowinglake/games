class_name Cb161Pick
extends RefCounted

func pick(a: int, spare: int) -> int:  # EXPECT: warning unused-param
	return a

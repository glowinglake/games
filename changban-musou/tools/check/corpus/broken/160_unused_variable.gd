class_name Cb160Temp
extends RefCounted

func run(a: int) -> int:
	var temp := a * 2  # EXPECT: warning unused-var
	return a

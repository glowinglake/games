class_name Cb167Narrow
extends RefCounted

func run() -> int:
	var n: int = 2.5  # EXPECT: warning narrowing
	return n

class_name Cb165Min
extends RefCounted

func run(a: int) -> int:
	var min := a  # EXPECT: warning shadow
	return min

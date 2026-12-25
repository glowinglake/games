class_name Cb010Pick
extends RefCounted

func pick(flag: bool) -> int:
	var v := 0
	v = flag ? 1 : 2  # EXPECT: error syntax
	return v

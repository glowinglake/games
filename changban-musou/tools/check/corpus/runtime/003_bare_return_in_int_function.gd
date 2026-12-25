class_name Cr003Bare
extends RefCounted

func level(flag: bool) -> int:
	if flag:
		return 1
	return  # EXPECT: runtime return-type

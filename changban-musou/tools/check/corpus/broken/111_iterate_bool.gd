class_name Cb111Loop
extends RefCounted

func run(flag: bool) -> int:
	var n := 0
	for x in flag:  # EXPECT: error iterate
		n += 1
	return n

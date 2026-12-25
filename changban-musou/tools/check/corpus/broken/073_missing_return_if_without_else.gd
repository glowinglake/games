class_name Cb073Sign
extends RefCounted

func sign_of(x: int) -> int:  # EXPECT: error missing-return
	if x > 0:
		return 1
	elif x < 0:
		return -1

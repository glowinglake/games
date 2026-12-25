class_name Cb100Join
extends RefCounted

func bad() -> String:
	return "a" + 1  # EXPECT: error operator

class_name Cb091Maker
extends RefCounted

func helper() -> int:
	return 3

static func make() -> int:
	return helper()  # EXPECT: error static-instance

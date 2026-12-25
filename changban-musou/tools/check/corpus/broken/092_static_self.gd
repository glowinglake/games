class_name Cb092Me
extends RefCounted

static func me() -> Object:
	return self  # EXPECT: error static-instance

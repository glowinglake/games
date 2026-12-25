class_name Cb046Outer
extends RefCounted

class Inner:
	static func make() -> int:
		return 1

func build() -> int:
	return Inner.create()  # EXPECT: error unknown-function

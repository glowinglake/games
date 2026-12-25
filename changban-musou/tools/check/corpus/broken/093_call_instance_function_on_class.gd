class_name Cb093Outer
extends RefCounted

class Stats:
	func total() -> int:
		return 3

func run() -> int:
	return Stats.total()  # EXPECT: error static-instance

class_name Cb090Boost
extends RefCounted

var speed: float = 3.0

static func boosted() -> float:
	return speed * 2.0  # EXPECT: error static-instance

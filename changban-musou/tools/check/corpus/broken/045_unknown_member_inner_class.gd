class_name Cb045Outer
extends RefCounted

class Inner:
	const A: int = 1

func read() -> int:
	return Inner.B  # EXPECT: error unknown-member

class_name Cb149Match
extends RefCounted

func other() -> int:
	return 3

func test(v: int) -> bool:
	match v:
		other():  # EXPECT: error match-pattern
			return true
		_:
			return false

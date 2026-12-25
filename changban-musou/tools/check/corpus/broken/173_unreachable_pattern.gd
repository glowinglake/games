class_name Cb173Match
extends RefCounted

func run(v: int) -> String:
	match v:
		_:
			return "any"
		1:  # EXPECT: warning unreachable-pattern
			return "one"

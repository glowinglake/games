class_name Cb124Pick
extends RefCounted

func pick(v: int) -> String:
	match v:
		1, var x:  # EXPECT: error match-pattern
			return str(x)
		_:
			return "other"

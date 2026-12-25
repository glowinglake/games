class_name Cb178Util
extends RefCounted

class Util:
	static func twice(x: int) -> int:
		return x * 2

func run() -> int:
	var u := Util.new()
	return u.twice(3)  # EXPECT: warning static-called-on-instance

class_name Ok003Match
extends RefCounted

func describe(v: Variant) -> String:
	match v:
		0:
			return "zero"
		1, 2, 3:
			return "small"
		"a":
			return "letter"
		[1, 2]:
			return "pair"
		[var first, var second]:
			return str(first) + str(second)
		{"key": var val}:
			return str(val)
		var n when n is float and n > 1.5:
			return "big float"
		null:
			return "null"
		_:
			return "other"

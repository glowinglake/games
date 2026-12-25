class_name Ok072Numbers
extends RefCounted

func run(i: int) -> float:
	var f: float = i
	var g: float = 3
	var h: bool = i
	var s: String = &"name"
	var n: StringName = "name"
	var c: Color = Color.RED
	return f + g + float(h) + s.length() + str(n).length() + c.r

class_name Ok044DotAccess
extends RefCounted

func run() -> int:
	var d := {"a": 1}
	var v = d.a
	d.b = 2
	return v + d.b

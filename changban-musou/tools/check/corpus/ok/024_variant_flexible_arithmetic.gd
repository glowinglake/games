class_name Ok024Variant
extends RefCounted

func run() -> String:
	var v: Variant = 1
	v += 2
	var x = 5
	x = "now a string"
	var s: Variant = "a" + str(v)
	return str(x) + str(s)

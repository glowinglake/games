class_name Ok017Ternary
extends RefCounted

func label(x: int) -> String:
	var s := "neg" if x < 0 else ("zero" if x == 0 else "pos")
	return s

func pick(flag: bool) -> int:
	var v = 1 if flag else 2
	return v

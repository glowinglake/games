class_name Cb072Ratio
extends RefCounted

func ratio(a: float, b: float) -> float:  # EXPECT: error missing-return
	var r := a / b
	print(r)

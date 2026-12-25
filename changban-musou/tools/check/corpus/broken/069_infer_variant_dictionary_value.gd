class_name Cb069Table
extends RefCounted

var table: Dictionary = {"a": 1}

func read() -> int:
	var x := table["a"]  # EXPECT: error infer-variant
	return x

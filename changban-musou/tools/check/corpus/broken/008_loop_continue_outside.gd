class_name Cb008Filter
extends Node

var seen: int = 0

func visit(v: int) -> void:
	if v < 0:
		continue  # EXPECT: error loop-control
	seen += v

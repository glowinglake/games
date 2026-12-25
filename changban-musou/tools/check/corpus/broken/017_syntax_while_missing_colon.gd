class_name Cb017Drain
extends Node

var water: int = 5

func drain() -> void:
	while water > 0  # EXPECT: error syntax
		water -= 1

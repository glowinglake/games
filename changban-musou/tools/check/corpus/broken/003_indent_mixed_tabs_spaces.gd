class_name Cb003Counter
extends Node

var count: int = 0

func bump() -> void:
	count += 1
	 count += 1  # EXPECT: error indent

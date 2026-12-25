class_name Cb004Counter
extends Node

var count: int = 0

func bump() -> void:
	count += 1
    count += 1  # EXPECT: error indent

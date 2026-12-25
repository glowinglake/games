class_name Cb080Ticker
extends Node

var elapsed: float = 0.0

func _process() -> void:  # EXPECT: error override-sig
	elapsed += 1.0

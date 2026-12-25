class_name Cb081Boot
extends Node

func _ready(count: int) -> void:  # EXPECT: error override-sig
	print(count)

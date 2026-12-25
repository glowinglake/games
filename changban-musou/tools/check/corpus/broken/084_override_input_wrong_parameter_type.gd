class_name Cb084Keys
extends Node

func _input(event: Node) -> void:  # EXPECT: error override-sig
	print(event.get_path())

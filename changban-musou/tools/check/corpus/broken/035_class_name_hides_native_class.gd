class_name Timer  # EXPECT: error class-name-clash
extends Node

func tick() -> void:
	print("tick")

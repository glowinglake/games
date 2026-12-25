class_name Cb117Shared
extends Node

@onready static var shared: int = 0  # EXPECT: error annotation-misuse

func bump() -> void:
	shared += 1

class_name Cb113Die
extends Node

func die() -> void:
	self.free()  # EXPECT: error self-free

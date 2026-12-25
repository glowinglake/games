class_name Cb058Mark
extends Node3D

func place_at(p: Vector3) -> void:
	global_position = p

func run(target: Node3D) -> void:
	place_at(target)  # EXPECT: error arg-type

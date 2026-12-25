class_name Cb038Prop
extends Node3D

var position: Vector3 = Vector3.ZERO  # EXPECT: error member-redefined

func reset() -> void:
	print(position)

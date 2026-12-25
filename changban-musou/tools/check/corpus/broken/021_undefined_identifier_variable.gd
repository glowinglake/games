class_name Cb021Mover
extends Node3D

var speed: float = 3.0

func step(delta: float) -> void:
	global_position.x += speed * delta
	global_position.z += strafe * delta  # EXPECT: error undefined-identifier

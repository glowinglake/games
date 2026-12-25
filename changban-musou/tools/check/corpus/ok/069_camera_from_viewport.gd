class_name Ok069Cam
extends Node

func cam_position() -> Vector3:
	var c := get_viewport().get_camera_3d()
	if c == null:
		return Vector3.ZERO
	return c.global_position

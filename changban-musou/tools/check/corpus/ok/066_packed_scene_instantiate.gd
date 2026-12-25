class_name Ok066Spawner
extends Node3D

@export var scene: PackedScene

func spawn(at: Vector3) -> Node3D:
	var n := scene.instantiate() as Node3D
	add_child(n)
	n.global_position = at
	return n

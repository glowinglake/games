class_name Ok030Names
extends Node

func run() -> void:
	var action: StringName = &"jump"
	var path: NodePath = ^"Rig/Arm"
	var arm := get_node_or_null(path)
	if Input.is_action_just_pressed(action) and arm != null:
		print("jump with arm")

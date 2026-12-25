class_name Cr001Typed
extends Node

func run() -> void:
	var n: Node3D = Node3D.new()
	n.set_position2(Vector3.ZERO)  # EXPECT: runtime unknown-member

class_name Cr002Typed
extends Node

func run() -> void:
	var n: Node3D = Node3D.new()
	n.nonexistent_thing = 1  # EXPECT: runtime unknown-member

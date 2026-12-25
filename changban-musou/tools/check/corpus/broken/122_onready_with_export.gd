class_name Cb122Both
extends Node

@export @onready var target: Node = null  # EXPECT: error onready-with-export

func get_target() -> Node:
	return target

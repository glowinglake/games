class_name Cb039Owned
extends Node

var owner: Node = null  # EXPECT: error member-redefined

func adopt(n: Node) -> void:
	owner = n

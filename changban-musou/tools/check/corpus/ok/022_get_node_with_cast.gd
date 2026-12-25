class_name Ok022Nodes
extends Node

func mover() -> Node3D:
	var n := get_node("Mover") as Node3D
	return n

func maybe() -> Node:
	return get_node_or_null("Optional")

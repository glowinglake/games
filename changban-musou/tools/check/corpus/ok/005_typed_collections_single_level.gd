class_name Ok005Typed
extends Node

var points: Array[Vector2] = []
var counts: Dictionary[String, int] = {}
var buckets: Dictionary[StringName, Array] = {}
var nodes: Array[Node] = []
var handlers: Array[Callable] = []

func add_point(p: Vector2) -> void:
	points.append(p)
	counts["points"] = points.size()
	buckets[&"all"] = points
	handlers.append(func() -> void: print("point added"))

func first_node() -> Node:
	if nodes.is_empty():
		return null
	return nodes[0]

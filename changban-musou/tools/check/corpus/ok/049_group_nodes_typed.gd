class_name Ok049Groups
extends Node

func enemies() -> Array[Node]:
	var found: Array[Node] = get_tree().get_nodes_in_group("enemy")
	return found

func first_enemy() -> Node:
	var all := enemies()
	return all[0] if not all.is_empty() else null

class_name Cb052Finder
extends Node

func find_it() -> Node:
	return get_node("A", "B")  # EXPECT: error arg-count

class_name Cb094Finder
extends Node

static func find_child_node() -> Node:
	return $Child  # EXPECT: error static-instance

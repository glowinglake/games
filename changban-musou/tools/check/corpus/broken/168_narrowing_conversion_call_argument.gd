class_name Cb168Narrow
extends Node

func run() -> Node:
	return get_child(1.5)  # EXPECT: warning narrowing

class_name Cb055Kids
extends Node

func first() -> Node:
	return get_child("Player")  # EXPECT: error arg-type

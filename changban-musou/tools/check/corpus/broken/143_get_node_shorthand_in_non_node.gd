class_name Cb143Plain
extends RefCounted

func child() -> Node:
	return $Child  # EXPECT: error get-node-misuse

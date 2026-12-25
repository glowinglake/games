class_name Cr008Null
extends Node

func run() -> void:
	var n: Node = null
	n.queue_free()  # EXPECT: runtime null-call

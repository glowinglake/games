class_name Cb011Delay
extends Node

func wait_a_bit() -> void:
	yield(get_tree().create_timer(1.0), "timeout")  # EXPECT: error syntax
	print("done")

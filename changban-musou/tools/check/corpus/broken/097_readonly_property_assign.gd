class_name Cb097Stop
extends Node

func stop(t: Timer) -> void:
	t.time_left = 0.0  # EXPECT: error readonly-prop

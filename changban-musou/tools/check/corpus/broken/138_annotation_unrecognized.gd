class_name Cb138Ann
extends Node

@exports var speed: float = 1.0  # EXPECT: error annotation-misuse

func get_speed() -> float:
	return speed

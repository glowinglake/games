class_name Cb154Old
extends Node

export var speed: float = 1.0  # EXPECT: error syntax

func get_speed() -> float:
	return speed

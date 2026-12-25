class_name Cb192Range
extends Node

@export_range("low", "high") var amount: float = 1.0  # EXPECT: error annotation-misuse

func get_amount() -> float:
	return amount

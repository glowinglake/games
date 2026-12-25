class_name Cb139Range
extends Node

@export_range(0) var amount: int = 1  # EXPECT: error annotation-misuse

func get_amount() -> int:
	return amount

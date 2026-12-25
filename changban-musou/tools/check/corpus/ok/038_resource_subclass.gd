class_name Ok038Stats
extends Resource

@export var hp: int = 100
@export var atk: float = 1.0
@export var tags: PackedStringArray = PackedStringArray()

func power() -> float:
	return hp * atk

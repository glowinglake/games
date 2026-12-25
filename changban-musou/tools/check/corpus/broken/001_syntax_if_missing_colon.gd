class_name Cb001HealthBar
extends Node

var hp: int = 10

func damage(amount: int) -> void:
	if amount > hp  # EXPECT: error syntax
		hp = 0
	else:
		hp -= amount

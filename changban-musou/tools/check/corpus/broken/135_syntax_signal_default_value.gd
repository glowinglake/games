class_name Cb135Sig
extends Node

signal hit(amount: int = 1)  # EXPECT: error syntax

func strike() -> void:
	hit.emit(2)

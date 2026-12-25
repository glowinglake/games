class_name Cb120Anything
extends Node

@export var anything  # EXPECT: error export-type

func get_anything() -> Variant:
	return anything

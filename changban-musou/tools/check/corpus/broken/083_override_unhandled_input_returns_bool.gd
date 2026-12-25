class_name Cb083Keys
extends Node

func _unhandled_input(event: InputEvent) -> bool:  # EXPECT: error override-sig
	return event.is_pressed()

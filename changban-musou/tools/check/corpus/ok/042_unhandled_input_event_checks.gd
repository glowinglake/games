class_name Ok042Input
extends Node

signal quit_requested

func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and event.keycode == KEY_ESCAPE:
		quit_requested.emit()

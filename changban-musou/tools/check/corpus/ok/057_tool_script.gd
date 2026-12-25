@tool
class_name Ok057Tool
extends Node

func _ready() -> void:
	if Engine.is_editor_hint():
		print("in editor")

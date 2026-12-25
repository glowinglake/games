class_name Ok043Actions
extends Node

func _process(_delta: float) -> void:
	if Input.is_action_just_pressed(&"jump"):
		print("jump")
	var v := Input.get_vector("a", "d", "w", "s")
	if v != Vector2.ZERO:
		print(v)

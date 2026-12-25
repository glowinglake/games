class_name Ok067Zone
extends Area3D

signal entered(who: Node3D)

func _ready() -> void:
	body_entered.connect(_on_body_entered)

func _on_body_entered(body: Node3D) -> void:
	entered.emit(body)

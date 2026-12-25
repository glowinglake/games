class_name Ok034Connect
extends Node

signal changed(value: int)

func _ready() -> void:
	changed.connect(_on_changed, CONNECT_DEFERRED)
	var c := Callable(self, "_on_changed")
	c.call(1)
	changed.emit(2)

func _on_changed(value: int) -> void:
	print(value)

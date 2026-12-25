class_name Ok010Signals
extends Node

signal hit(damage: int, source: Node)
signal finished

func _ready() -> void:
	hit.connect(_on_hit)
	finished.connect(func() -> void: print("finished"), CONNECT_ONE_SHOT)

func fire() -> void:
	hit.emit(5, self)
	finished.emit()

func wait_for_hit() -> void:
	await hit

func _on_hit(damage: int, source: Node) -> void:
	print(damage, source)

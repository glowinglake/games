class_name Ok014Static
extends RefCounted

static var counter: int = 0

static func next_id() -> int:
	counter += 1
	return counter

static func _static_init() -> void:
	counter = 100

class_name Cr005Emit
extends Node

signal real_one

func run() -> void:
	real_one.emit()
	emit_signal("no_such_signal")  # EXPECT: runtime unknown-signal

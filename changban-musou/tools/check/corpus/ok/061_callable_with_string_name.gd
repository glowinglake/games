class_name Ok061Deferred
extends Node

func go() -> void:
	call_deferred("_late")
	set_deferred("process_mode", Node.PROCESS_MODE_DISABLED)
	var c := Callable(self, &"_late")
	c.call_deferred()

func _late() -> void:
	print("late")

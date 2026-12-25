class_name Ok039Notify
extends Node

func _notification(what: int) -> void:
	if what == NOTIFICATION_READY:
		print("ready")

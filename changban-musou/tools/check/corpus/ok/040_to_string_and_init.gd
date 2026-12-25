class_name Ok040Named
extends RefCounted

var label: String

func _init(text: String = "none") -> void:
	label = text

func _to_string() -> String:
	return "Named(%s)" % label

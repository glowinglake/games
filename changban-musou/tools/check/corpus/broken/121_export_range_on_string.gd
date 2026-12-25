class_name Cb121Label
extends Node

@export_range(0, 10) var label_text: String = ""  # EXPECT: error export-type

func get_label() -> String:
	return label_text

class_name Cb123Hud
extends Node

var label: Label = $Label  # EXPECT: error get-node-default-without-onready

func show_it() -> void:
	label.text = "hi"

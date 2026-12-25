class_name Cb009Label
extends Node

var title: String = "Chang\qban"  # EXPECT: error syntax

func show_title() -> void:
	print(title)

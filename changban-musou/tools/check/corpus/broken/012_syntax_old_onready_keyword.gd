class_name Cb012Hud
extends Node

onready var label: Label = null  # EXPECT: error syntax

func _ready() -> void:
	print(label)

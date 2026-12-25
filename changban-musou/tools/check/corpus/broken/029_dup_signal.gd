class_name Cb029Unit
extends Node

signal died
signal died  # EXPECT: error dup-decl

func kill() -> void:
	died.emit()

class_name Cb013Grid
extends RefCounted

var cells: Array[Array[int]] = []  # EXPECT: error syntax

func clear() -> void:
	cells.clear()

class_name Cb164Vis
extends Node3D

func run() -> void:
	var visible := true  # EXPECT: warning shadow
	print(visible)

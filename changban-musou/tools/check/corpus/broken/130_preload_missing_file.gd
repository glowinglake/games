class_name Cb130Assets
extends RefCounted

const Missing = preload("res://scripts/nope/missing_script.gd")  # EXPECT: error bad-path

func make() -> int:
	return 1

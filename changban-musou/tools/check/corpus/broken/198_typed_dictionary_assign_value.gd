class_name Cb198Scores
extends RefCounted

var scores: Dictionary[String, int] = {}

func set_it() -> void:
	scores["a"] = "x"  # EXPECT: error typed-dict

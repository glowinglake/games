class_name Cb066Tags
extends Node

func read_tag() -> String:
	var tag := get_meta("tag")  # EXPECT: error infer-variant
	return str(tag)

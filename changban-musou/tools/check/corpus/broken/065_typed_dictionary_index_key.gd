class_name Cb065Lookup
extends RefCounted

var scores: Dictionary[String, int] = {}

func get_score(id: int) -> int:
	return scores[id]  # EXPECT: error typed-dict

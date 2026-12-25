class_name Cb064Scores
extends RefCounted

var scores: Dictionary[String, int] = {"a": "x"}  # EXPECT: error typed-dict

func total() -> int:
	return scores.size()

class_name Ok062TypedDict
extends RefCounted

var scores: Dictionary[String, int] = {}

func add(id: String, v: int) -> void:
	scores[id] = scores.get(id, 0) + v

func best() -> int:
	var top := 0
	for k in scores:
		top = maxi(top, scores[k])
	return top

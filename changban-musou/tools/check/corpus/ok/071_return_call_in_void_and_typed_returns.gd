class_name Ok071Returns
extends RefCounted

func pick(flag: bool) -> Array[int]:
	if flag:
		return [1, 2]
	return []

func lookup() -> Dictionary[String, int]:
	return {"a": 1}

func maybe() -> Node:
	return null

func vec() -> Vector2:
	return Vector2(1, 2)

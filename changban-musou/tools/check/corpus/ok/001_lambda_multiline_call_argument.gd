class_name Ok001Lambda
extends Node

var results: Array[int] = []

func collect() -> void:
	var values: Array[int] = [3, 1, 2]
	values.sort_custom(func(a: int, b: int) -> bool:
		return a < b
	)
	results.append_array(values)

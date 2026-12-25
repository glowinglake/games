class_name Cb007Search
extends Node

var items: Array[int] = [3, 5, 8]

func find_first_even() -> int:
	var found := -1
	if items.size() > 0:
		found = items[0]
		break  # EXPECT: error loop-control
	return found

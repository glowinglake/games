class_name Cb082Bag
extends Object

var data: Dictionary = {}

func _set(property: StringName) -> bool:  # EXPECT: error override-sig
	return data.has(property)

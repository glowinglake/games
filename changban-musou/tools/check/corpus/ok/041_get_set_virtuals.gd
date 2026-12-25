class_name Ok041Bag
extends Object

var data: Dictionary = {}

func _get(property: StringName) -> Variant:
	if data.has(property):
		return data[property]
	return null

func _set(property: StringName, value: Variant) -> bool:
	data[property] = value
	return true

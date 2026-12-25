class_name Cb119Holder
extends Node

@export var thing: Object = null  # EXPECT: error export-type

func get_thing() -> Object:
	return thing

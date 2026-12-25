class_name Ok009Props
extends RefCounted

var max_hp: int = 20
var hp: int = 10:
	set(value):
		hp = clampi(value, 0, max_hp)
	get:
		return hp

var level: int = 1:
	get = get_level, set = set_level

var mana: int = 1: get = get_level, set = set_level

func get_level() -> int:
	return level

func set_level(v: int) -> void:
	level = maxi(v, 1)

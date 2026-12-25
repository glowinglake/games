class_name Ok023Point
extends RefCounted

class Point:
	var x: int
	var y: int
	func _init(px: int, py: int) -> void:
		x = px
		y = py
	func sum() -> int:
		return x + y

func run() -> int:
	var p := Point.new(1, 2)
	return p.sum()

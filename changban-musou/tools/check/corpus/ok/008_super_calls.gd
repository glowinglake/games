class_name Ok008Super
extends RefCounted

class Base:
	var hp: int
	func _init(h: int = 10) -> void:
		hp = h
	func describe() -> String:
		return "base %d" % hp

class Derived extends Base:
	func _init() -> void:
		super(20)
	func describe() -> String:
		return "derived " + super()

func run() -> String:
	return Derived.new().describe()

@abstract
class_name Ok058Shape
extends Node3D

@abstract func area() -> float

func describe() -> String:
	return "area %.2f" % area()

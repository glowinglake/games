class_name Cb075Run
extends RefCounted

var hp: int = 10

func reset() -> void:
	hp = 0

func run() -> int:
	var r = reset()  # EXPECT: error void-value-use
	print(r)
	return hp

class_name Cb170Noop
extends RefCounted

var hp: int = 5

func run() -> void:
	hp + 1  # EXPECT: warning standalone-expression

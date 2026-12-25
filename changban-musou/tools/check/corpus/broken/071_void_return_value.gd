class_name Cb071Reset
extends RefCounted

var hp: int = 10

func reset() -> void:
	hp = 0
	return hp  # EXPECT: error void-return-value

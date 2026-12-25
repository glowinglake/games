class_name Cb096Cheat
extends RefCounted

const MAX_HP: int = 100

func cheat() -> void:
	MAX_HP = 999  # EXPECT: error const-assign

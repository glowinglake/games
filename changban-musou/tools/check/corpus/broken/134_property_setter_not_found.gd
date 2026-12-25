class_name Cb134Prop
extends RefCounted

var hp: int = 0: set = set_hp  # EXPECT: error property-accessor

func heal() -> void:
	hp += 1

class_name Cb147Speed
extends RefCounted

const SPEED: float = "fast"  # EXPECT: error assign-type

func speed() -> float:
	return SPEED

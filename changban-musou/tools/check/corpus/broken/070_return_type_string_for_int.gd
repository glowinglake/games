class_name Cb070Level
extends RefCounted

func level() -> int:
	return "high"  # EXPECT: error return-type

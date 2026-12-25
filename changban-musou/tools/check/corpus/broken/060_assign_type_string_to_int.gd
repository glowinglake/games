class_name Cb060Config
extends RefCounted

var retries: int = "three"  # EXPECT: error assign-type

func describe() -> String:
	return str(retries)

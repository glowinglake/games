class_name Cb193Image
extends RefCounted

var Image: int = 0  # EXPECT: error member-redefined

func get_image() -> int:
	return Image

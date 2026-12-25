class_name Cb190Items
extends RefCounted

const ITEMS: Array = [10, 20, 30]

func last() -> int:
	return ITEMS[5]  # EXPECT: error subscript

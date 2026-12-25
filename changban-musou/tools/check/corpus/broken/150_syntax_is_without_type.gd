class_name Cb150Is
extends RefCounted

func check(v: Variant) -> bool:
	if v is 5:  # EXPECT: error syntax
		return true
	return false

class_name Cb043Text
extends RefCounted

func count_chars(s: String) -> int:
	return s.size()  # EXPECT: error unknown-member

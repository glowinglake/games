class_name Cb077Maybe
extends RefCounted

func maybe(flag: bool) -> int:
	if flag:
		return 1
	return null  # EXPECT: error return-type

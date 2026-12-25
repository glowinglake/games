class_name Cb028Fighter
extends RefCounted

func attack() -> int:
	return 1

func attack() -> int:  # EXPECT: error dup-decl
	return 2

class_name Cb142Keys
extends RefCounted

var table: Dictionary = {
	"a": 1,
	"b": 2,
	"a": 3,  # EXPECT: error dup-key
}

func size_of() -> int:
	return table.size()

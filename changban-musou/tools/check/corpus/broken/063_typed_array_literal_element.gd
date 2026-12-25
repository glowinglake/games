class_name Cb063Names
extends RefCounted

var names: Array[String] = [1, 2, 3]  # EXPECT: error typed-array

func count() -> int:
	return names.size()

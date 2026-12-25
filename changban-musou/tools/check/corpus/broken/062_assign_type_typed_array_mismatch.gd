class_name Cb062Widen
extends RefCounted

func widen() -> float:
	var ints: Array[int] = [1, 2, 3]
	var floats: Array[float] = ints  # EXPECT: error assign-type
	return floats[0]

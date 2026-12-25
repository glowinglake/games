class_name Cb144Obj
extends RefCounted

func make() -> Object:
	var o: Object = Object()  # EXPECT: error abstract-new
	return o

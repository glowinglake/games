class_name Cb114Make
extends RefCounted

func make() -> void:
	var i := Input.new()  # EXPECT: error abstract-new
	print(i)

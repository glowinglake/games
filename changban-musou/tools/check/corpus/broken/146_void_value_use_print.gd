class_name Cb146Echo
extends RefCounted

func echo() -> void:
	var r = print("hi")  # EXPECT: error void-value-use
	print(r)

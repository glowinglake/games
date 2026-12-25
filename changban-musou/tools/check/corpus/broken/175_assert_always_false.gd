class_name Cb175Assert
extends RefCounted

func run() -> void:
	assert(1 == 2)  # EXPECT: warning assert-always-false

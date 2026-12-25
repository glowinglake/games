class_name Cb174Assert
extends RefCounted

func run() -> void:
	assert(true)  # EXPECT: warning assert-always-true

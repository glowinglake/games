class_name Cb125Lazy
extends RefCounted

func run() -> void:
	func(): print("never called")  # EXPECT: error lambda

class_name Cb115Make
extends RefCounted

func make() -> void:
	var body := CollisionObject3D.new()  # EXPECT: error abstract-new
	print(body)

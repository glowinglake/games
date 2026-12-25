class_name Cb109Conv
extends RefCounted

func conv(n: Node) -> void:
	var v := n as Vector2  # EXPECT: error cast
	print(v)

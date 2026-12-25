class_name Cb108Fire
extends RefCounted

var handler: Callable = Callable()

func fire() -> void:
	handler()  # EXPECT: error not-callable

class_name Ok064Variant
extends RefCounted

func echo(v: Variant) -> Variant:
	return v

func noop() -> void:
	pass

func forward() -> void:
	return noop()

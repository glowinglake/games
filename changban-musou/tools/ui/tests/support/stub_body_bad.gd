class_name StubBodyBad
extends Node3D
## A body with setup() but no pose(): HeroView3D must refuse it.

func setup(_hero: Dictionary, _weapon: Dictionary, _tier: int) -> void:
	pass

class_name Cb023Holder
extends Node

var held: Wibble = null  # EXPECT: error unknown-type

func release() -> void:
	held = null

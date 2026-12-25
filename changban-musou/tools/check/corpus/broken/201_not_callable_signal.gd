class_name Cb201Sig
extends Node

signal died

func kill() -> void:
	died()  # EXPECT: error not-callable

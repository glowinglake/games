class_name Cb179Await
extends Node

func helper() -> int:
	return 1

func run() -> void:
	var v: int = await helper()  # EXPECT: warning redundant-await
	print(v)
